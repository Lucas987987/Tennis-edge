"""631 (Lucas, 02/12/2026 : « Grands Chelems + 1000 ») — le tableau simulé pour les tableaux à 96 et à 56 (exemptés au
1er tour), les surfaces et formats de chaque tournoi, et la sonde de lecture (comptes seulement)."""
import datetime as dt
import io
import os
import sys
from contextlib import redirect_stdout

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'simulateur'))
import tableau_tournoi as TT  # noqa: E402


def nom(i):
    return f"Joueur {chr(65 + i // 26)}{chr(65 + i % 26)}"


def eq(i):
    return "{{flagicon|FRA}} [[" + nom(i) + "]]"


def page(n_places, exemptes, style='absent', r2=True):
    """Page factice : phase finale à 8, puis n_places/16 sections de 16. Dans chaque section, les premières places
    impaires de chaque groupe de 4 sont exemptées (tête de série), jusqu'à « exemptes » en tout."""
    L = ["{{8TeamBracket-Tennis3", "| RD1=Quarterfinals"] + [f"| RD1-team{n}=" for n in range(1, 9)] + ["}}"]
    reste = exemptes
    par_section = exemptes // (n_places // 16)
    for s in range(n_places // 16):
        L += ["{{16TeamBracket-Compact-Tennis3-Byes", "| RD1=First round"]
        exempt_ici = set(range(0, 16, 16 // par_section * 1)[:par_section]) if par_section else set()
        for t in range(16):
            i = 16 * s + t
            if t in exempt_ici:                                     # tête de série : seule dans son match
                if style == 'absent':
                    L += [f"| RD2-seed{t // 2 + 1:02d}={s + 1}", f"| RD2-team{t // 2 + 1:02d}={eq(i)}"]
                else:
                    L += [f"| RD1-seed{t + 1:02d}={s + 1}", f"| RD1-team{t + 1:02d}={eq(i)}", f"| RD1-team{t + 2:02d}=''Bye''"]
                    if r2:
                        L += [f"| RD2-team{t // 2 + 1:02d}={eq(i)}"]
                reste -= 1
            elif t - 1 in exempt_ici:
                continue
            else:
                L += [f"| RD1-team{t + 1:02d}={eq(i)}"]
        L.append("}}")
    return '\n'.join(L)


def test_noms_des_tours():
    assert TT.tours_de(128) == (['Round of 128', 'Round of 64', 'Round of 32', 'Round of 16', 'Quarterfinals', 'Semifinals', 'Final'],
                                ['t2', 't3', 'h8', 'qf', 'df', 'f', 'titre'])
    assert TT.tours_de(64) == (['Round of 64', 'Round of 32', 'Round of 16', 'Quarterfinals', 'Semifinals', 'Final'],
                               ['t2', 'h8', 'qf', 'df', 'f', 'titre'])
    assert (TT.places(96), TT.places(56), TT.places(128)) == (128, 64, 128)


def test_96_exemptes_absents_au_premier_tour():
    tab = TT.lire_wikitext(page(128, 32, 'absent'), 128)
    assert len(tab['joueurs']) == 128 and len(tab['byes']) == 32
    assert tab['joueurs'][0][0] == nom(0) and tab['joueurs'][1] == (None, None) and 1 in tab['byes']
    assert sum(1 for i, (n, _) in enumerate(tab['joueurs']) if n and i not in tab['byes']) == 96
    g = TT.gagnants_par_place(tab)
    assert g[(0, 0)] == 0 and len([k for k in g if k[0] == 0]) == 32


def test_56_bye_ecrit():
    tab = TT.lire_wikitext(page(64, 8, 'ecrit'), 64)
    assert len(tab['joueurs']) == 64 and len(tab['byes']) == 8
    assert TT.lire_wikitext(page(64, 8, 'ecrit'), 128) is None          # 4 sections : pas un tableau à 128


def test_calcul_avec_exemptes():
    P = TT.calculer(4, lambda i, j: .5, {}, byes=[1])
    assert P[1] == [0.0, 0.0, 0.0] and P[0][1] == 1.0                 # l'exempté passe ; personne en place 1
    assert abs(sum(x[2] for x in P) - 1) < 1e-9 and abs(P[0][2] - .5) < 1e-9
    assert all(1 not in k for k in TT.pre_selection(4, lambda i, j: .5, {}, byes=[1]))


def test_un_tableau_a_96_complet():
    cache = {}
    bloc, n = TT.un_circuit(RACINE, 'ATP', {'tournoi': 'Indian Wells Men Singles', 'taille': 96}, page(128, 32), cache,
                            dt.datetime(2027, 3, 3), 100_000, p_elo=lambda a, b: .5,
                            algo=lambda r, dem, t, m: {(a, b): .5 for a, b, _, _ in dem})
    assert bloc['statut'] == 'pret' and len(bloc['joueurs']) == 96 and bloc['taille'] == 96
    assert bloc['tours'][-1] == 'titre' and len(bloc['joueurs'][0]['p']) == 7
    assert abs(sum(j["p"][-1] for j in bloc["joueurs"]) - 100) < 3            # arrondis au dixième
    assert all(j['p'][0] == 100 for j in bloc['joueurs'] if j['n'] == nom(0))           # exempté : 2e tour assuré
    faux, _ = TT.un_circuit(RACINE, 'ATP', {'tournoi': 'X', 'taille': 96}, page(128, 16), {}, dt.datetime(2027, 3, 3), 10,
                            p_elo=lambda a, b: .5, algo=lambda *a: {})
    assert faux['statut'] == 'incomplet'                                                # 16 exemptés au lieu de 32


def test_calendrier_2027():
    cles = [t['cle'] for t in TT.TOURNOIS]
    for k in ('ao-2027', 'roland-garros-2027', 'wimbledon-2027', 'us-open-2027', 'indian-wells-2027', 'miami-2027',
              'monte-carlo-2027', 'madrid-2027', 'rome-2027', 'canada-2027', 'cincinnati-2027', 'shanghai-2027', 'paris-2027',
              'doha-2027', 'dubai-2027', 'pekin-2027', 'wuhan-2027'):
        assert k in cles, k
    T = {t['cle']: t for t in TT.TOURNOIS}
    assert T['monte-carlo-2027']['surface'] == 'Clay' and T['wimbledon-2027']['surface'] == 'Grass'
    assert T['monte-carlo-2027']['circuits']['ATP']['taille'] == 56 and T['indian-wells-2027']['circuits']['WTA']['taille'] == 96
    assert TT.conf_circuit(T['roland-garros-2027'], 'ATP')['cinq_sets'] and not TT.conf_circuit(T['madrid-2027'], 'ATP')['cinq_sets']
    assert TT.conf_circuit(TT.TOURNOIS[0], 'ATP')['cinq_sets'] and TT.conf_circuit(TT.TOURNOIS[0], 'ATP')['taille'] == 128
    for t in TT.TOURNOIS:
        assert t['du'] < t['au'] and t['fichier'].startswith('tableau_')
        for c, x in t['circuits'].items():
            assert ('women' in x['tournoi'].lower()) == (c == 'WTA'), x['tournoi']


def test_sonde_comptes_seulement():
    vieux = TT.lire_tableau
    try:
        TT.lire_tableau = lambda titre: page(128, 32) if 'BNP' in titre and "Men's" in titre and '2026' in titre else None
        f = io.StringIO()
        with redirect_stdout(f):
            TT.sonde(RACINE, '2026', [t for t in TT.TOURNOIS if t['cle'] in ('indian-wells-2027', 'miami-2027')])
    finally:
        TT.lire_tableau = vieux
    out = f.getvalue()
    assert 'SONDE indian-wells-2027 ATP : OK · 128 places · joueurs lus 96/96 · exemptés 32/32' in out
    assert 'SONDE miami-2027 ATP : page introuvable' in out
    assert 'Joueur' not in out                                                          # jamais un nom dans le journal


def test_workflow_de_la_sonde():
    y = open(os.path.join(RACINE, '.github', 'workflows', 'sonde_tableaux.yml'), encoding='utf-8').read()
    assert 'python simulateur/tableau_tournoi.py . --sonde "${ANNEE}"' in y and 'workflow_dispatch' in y
    assert 'contents: read' in y and 'secrets.' not in y


def page_complete(n_places):
    """636 : tableau entièrement joué (la place la plus haute gagne chaque match), sans exempté, champion en gras."""
    L, R = [], n_places.bit_length() - 1
    gagne = lambda r, m: nom(m << (r + 1))                                         # noqa: E731
    for s in range(n_places // 16):
        L += ["{{16TeamBracket-Compact-Tennis3", "| RD1=First round"] + [f"| RD1-team{t + 1:02d}={eq(16 * s + t)}" for t in range(16)]
        for q in (2, 3, 4):
            r, ps = q - 2, 16 >> (q - 1)
            L += [f"| RD{q}-team{k + 1:02d}=" + "{{flagicon|FRA}} [[" + gagne(r, s * ps + k) + "]]" for k in range(ps)]
        L.append("}}")
    F = ["{{8TeamBracket-Tennis3"]
    for q in (1, 2, 3):
        r = q + R - 5
        F += [f"| RD{q}-team{k + 1}=" + ("'''" if q == 3 and k == 0 else '') + "[[" + gagne(r, k) + "]]" + ("'''" if q == 3 and k == 0 else '')
              for k in range(8 >> (q - 1))]
    return '\n'.join(F + ["}}"] + L)


def test_phase_finale_bien_placee_636():
    for n in (128, 64):
        tab = TT.lire_wikitext(page_complete(n), n)
        g = TT.gagnants_par_place(tab)
        R = n.bit_length() - 1
        assert g[(R - 1, 0)] == 0, n                                                  # champion : la place 0
        assert len(g) == n - 1, (n, len(g))                                           # tous les matchs, aucun rejeté
        P = TT.calculer(n, lambda i, j: .5, g)
        assert P[0][R] == 1.0 and sum(x[R] for x in P) == 1.0


def test_sonde_ne_plante_jamais_636():
    vieux = TT.lire_tableau
    try:
        TT.lire_tableau = lambda titre: page_complete(128) if 'French Open' in titre and "Men's" in titre else ("{{8TeamBracket}}" if 'US Open' in titre else None)
        f = io.StringIO()
        with redirect_stdout(f):
            TT.sonde(RACINE, '2026', [t for t in TT.TOURNOIS if t['cle'] in ('roland-garros-2027', 'us-open-2027')])
    finally:
        TT.lire_tableau = vieux
    out = f.getvalue()
    assert 'SONDE roland-garros-2027 ATP : OK · 128 places · joueurs lus 128/128 · exemptés 0/0 · vainqueurs lus 127 (cohérents 127) · champion trouvé' in out
    assert 'SONDE us-open-2027 ATP : page trouvée, tableau NON LU' in out


def test_nom_complet_lu_dans_le_lien_637():
    assert TT.nom_equipe("{{flagicon|ITA}} [[Jannik Sinner|J Sinner]]") == ('Jannik Sinner', False)
    assert TT.nom_equipe("{{flagicon|ITA}} '''[[Jannik Sinner]]'''") == ('Jannik Sinner', True)
    assert TT.nom_equipe("[[Holger Rune (tennis)|H Rune]]")[0] == 'Holger Rune'
    # sections en noms abrégés, phase finale en noms complets : tout est cohérent
    t = page_complete(128)
    i0 = t.index('{{16TeamBracket')
    tete, corps = t[:i0], t[i0:]
    for i in range(128):
        corps = corps.replace("[[" + nom(i) + "]]", "[[" + nom(i) + "|" + nom(i)[-2:] + "]]")
    tab = TT.lire_wikitext(tete + corps, 128)
    g = TT.gagnants_par_place(tab)
    assert len(g) == 127 and g[(6, 0)] == 0


def test_redirection_suivie_638():
    assert TT.redirection("#REDIRECT [[2026 Mutua Madrid Open – Men's singles]]\n{{R from move}}") == "2026 Mutua Madrid Open – Men's singles"
    assert TT.redirection("#redirect [[2026 National Bank Open – Men's singles#Draw|x]]") == "2026 National Bank Open – Men's singles"
    assert TT.redirection("{{8TeamBracket}}") is None
    vieux = TT._brut
    try:
        pages = {"2026 Madrid Open – Men's singles": "#REDIRECT [[2026 Mutua Madrid Open – Men's singles]]",
                 "2026 Mutua Madrid Open – Men's singles": page(128, 32)}
        TT._brut = lambda titre, timeout: pages[titre]
        assert TT.lire_tableau("2026 Madrid Open – Men's singles") == pages["2026 Mutua Madrid Open – Men's singles"]
        pages["a"] = "#REDIRECT [[b]]"; pages["b"] = "#REDIRECT [[a]]"
        assert TT.lire_tableau("a") is None                                           # boucle : rien
    finally:
        TT._brut = vieux
