"""1015 (15/12/2026, Lucas : « je veux tout pour l'Open ») — le tableau des qualifications de l'Open d'Australie et les
Français en qualifications :
  1. la lecture du tableau des qualifications (16 sections de 8, trois tours, scores) — simulateur/tableau_tournoi.py ;
  2. les chances de chaque section (réservées), la version libre, le passage au coffre et le journal public « _qualifs » ;
  3. la page des qualifications : le tableau dessiné, le texte d'attente, jamais le % d'un match à venir ;
  4. les Français des qualifications sur la page « Les Français » ;
  5. « un qualifié » remplacé par son nom dans le tableau final dès qu'il est connu.
Données fabriquées, aucun réseau, aucun fichier du dépôt écrit (tmp_path, monkeypatch) ; pas de yaml / PIL / sklearn / scipy."""
import datetime as dt
import io
import json
import os
import re
import sys
from contextlib import redirect_stdout

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('scripts', 'simulateur'):
    sys.path.insert(0, os.path.join(R, d))
import actus_gc as AG  # noqa: E402
import open_pages as OP  # noqa: E402
import pages_seo as PS  # noqa: E402
import pronostics_du_jour as PJ  # noqa: E402
import tableau_tournoi as TT  # noqa: E402

G = next(g for g in PS.GRANDS_CHELEMS if g['slug'] == 'open-australie-2027')
H, F = 'Australian Open Men Singles', 'Australian Open Women Singles'
INTERDITS = ('marché', 'pinnacle', 'value', 'bookmaker', 'parie ', 'pariez', 'mise sur', 'bet on', ' itf', ' odds')
ORD = ['First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth', 'Seventh', 'Eighth', 'Ninth', 'Tenth', 'Eleventh', 'Twelfth',
       'Thirteenth', 'Fourteenth', 'Fifteenth', 'Sixteenth']
G3 = "'''"


def _lire(*chemin):
    with open(os.path.join(R, *chemin), encoding='utf-8') as f:
        return f.read()


def _texte(html):
    corps = re.sub(r'<script.*?</script>', '', html[html.index('<body'):], flags=re.S)
    # 1049 (16/12/2026, Lucas : « ITF : résultats et calendrier, sans aucun % ») : toutes les pages ont en pied de page le
    # lien vers les pages ITF (résultats seulement) ; « itf » reste interdit partout ailleurs sur les pages de l'Open
    corps = re.sub(r'<a href="(?:/en)?/itf">[^<]*</a>', '', corps)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', corps))


def nom(i, c='H'):
    return f"{'Joueur' if c == 'H' else 'Joueuse'} {chr(65 + i // 26)}{chr(65 + i % 26)}"


def pays(i):
    return 'FRA' if i % 8 == 5 or i == 0 else 'AUS'


def eq(i, c, gras=False):
    n = nom(i, c)
    lien = f"[[{n} (tennis)|{n[0]} {n.split()[-1]}]]" if i % 7 == 0 else f"[[{n}]]"        # lien abrégé : la cible fait foi
    return "{{flagicon|" + pays(i) + "}} " + (f"{G3}{lien}{G3}" if gras else lien)


def wikitext(c='H', tours=0, finies=(), connus=128, abandon=None):
    """La page d'un tableau de qualifications : 16 modèles de 8. tours : tours entièrement joués (dans chaque match le
    joueur du haut gagne) ; finies : sections jouées jusqu'au bout ; connus : places déjà tirées ; abandon : (tour, match)."""
    L = ["==Seeds==", "# {{flagicon|FRA}} [[" + nom(0, c) + "]] ''(qualified)''", "==Draw=="]
    for s in range(16):
        n_t = 3 if s in finies else tours
        L += [f"===={ORD[s]} qualifier====", "{{8TeamBracket-Tennis3", "| RD1=First round", "| RD2=Second round", "| RD3=Qualifying competition"]
        vivants = list(range(8 * s, 8 * s + 8))
        for q in (1, 2, 3):
            for k, i in enumerate(vivants, 1):
                if i >= connus:
                    L += [f"| RD{q}-seed{k}=", f"| RD{q}-team{k}="]
                    continue
                joue = n_t >= q
                gagne = joue and k % 2 == 1
                L += [f"| RD{q}-seed{k}={(s + 1) if i % 8 == 0 else ('WC' if i % 8 == 3 else '')}", f"| RD{q}-team{k}={eq(i, c, gagne)}"]
                if joue and abandon == (q - 1, i // (2 << (q - 1))):
                    L += [f"| RD{q}-score{k}-1={G3 + '6' + G3 if gagne else '2'}", f"| RD{q}-score{k}-2={'3' if gagne else '0r'}", f"| RD{q}-score{k}-3="]
                elif joue:
                    L += [f"| RD{q}-score{k}-1={G3 + '6' + G3 if gagne else '4'}",
                          f"| RD{q}-score{k}-2={'6<sup>5</sup>' if gagne else G3 + '7' + G3 + '<sup>7</sup>'}",
                          f"| RD{q}-score{k}-3={G3 + '7' + G3 if gagne else '5'}"]
            if n_t < q:
                break
            vivants = vivants[::2]
        L.append("}}")
    return '\n'.join(L)


def _algo(appels=None):
    def f(racine, demandes, tournoi, maintenant, tours):
        if appels is not None:
            appels.append((tournoi, list(tours), len(demandes)))
        return {(a, b): 0.7 if a < b else 0.3 for a, b, _, _ in demandes}
    return f


ELO = lambda a, b: 0.6 if a < b else 0.4  # noqa: E731
T0 = dt.datetime(2027, 1, 12, 10)


# ------------------------------------------------------------------ 1. la lecture du tableau des qualifications
def test_lecture_du_tableau_des_qualifications():
    tx = wikitext(tours=1, finies=(2,), abandon=(0, 1))
    t = TT.lire_qualifs(tx)
    assert len(t['joueurs']) == 128 and t['joueurs'][0] == (nom(0), '1') and t['joueurs'][3] == (nom(3), 'WC') and t['joueurs'][1] == (nom(1), None)
    assert len(t['gagnants']) == 64 + 2 + 1                                     # le 1er tour partout, la section 3 jusqu'au bout
    assert t['gagnants'][(0, 0)] == nom(0) and t['gagnants'][(2, 2)] == nom(16)
    assert t['scores'][(0, 0)] == '6-4 6-7(5) 7-5' and t['scores'][(0, 1)] == '6-2 3-0 ab.'
    places, avance, scores, gag = TT.qualifs_publiques(t, tx)
    assert places[0] == [nom(0), '1', 'FRA'] and places[5] == [nom(5), None, 'FRA'] and places[1][2] == 'AUS'
    assert avance[:4] == [1, 0, 1, 0] and avance[16] == 3 and avance[20] == 2 and sum(1 for v in avance if v == 3) == 1
    assert scores['2-2'] == '6-4 6-7(5) 7-5' and len(gag) == 67
    brut = json.dumps([places, avance, scores])
    assert '0.' not in brut                                                     # le tirage public : aucun %
    # une page qui n'est pas un tableau de qualifications (ou pas encore) : rien
    assert TT.lire_qualifs('') is None and TT.lire_qualifs(None) is None and TT.lire_qualifs('{{8TeamBracket-Tennis3\n| RD1-team1=[[A B]]\n}}') is None
    assert TT.lire_wikitext(tx, 128) is None                                    # et jamais prise pour un tableau final


def test_scores_lus_ou_laisses_vides():
    assert TT.score_du_match({1: "'''6'''", 2: "'''6'''"}, {1: '3', 2: '2'}) == '6-3 6-2'
    assert TT.score_du_match({1: '6{{sup|4}}', 2: '1'}, {1: "'''7'''{{sup|7}}", 2: "'''6'''"}, a_gagne=False) == '7-6(4) 6-1'
    assert TT.score_du_match({1: 'w/o'}, {1: ''}) == 'w/o'
    assert TT.score_du_match({}, {}) == '' and TT.score_du_match({1: '?'}, {1: None}) == ''


def test_sonde_des_qualifications_sans_aucun_nom(monkeypatch):
    monkeypatch.setattr(TT, 'lire_tableau', lambda titre, *a, **k: wikitext(tours=3) if 'qualifying' in titre else None)
    t = next(x for x in TT.TOURNOIS if x['cle'] == 'ao-2027')
    s = io.StringIO()
    with redirect_stdout(s):
        TT.sonde(R, '2026', [t])
    out = s.getvalue()
    assert out.count('qualifications : OK · joueurs lus 128/128') == 2 and 'qualifiés 16/16' in out and 'cohérents 112/112' in out
    assert 'Joueur' not in out


# ------------------------------------------------------------------ 2. les chances de chaque section, l'accès, le passage
def test_attente_tant_que_le_tirage_n_est_pas_sur_la_page():
    appels = []
    for tx in (None, 'page sans tableau', wikitext(connus=40)):
        bloc, n = TT.circuit_qualifs(R, 'ATP', {'tournoi': H}, tx, {}, T0, 1000, p_elo=ELO, algo=_algo(appels))
        assert bloc == {'statut': 'attente'} and n == 0
    assert not appels


def test_chances_par_section_au_format_des_qualifications():
    appels, cache = [], {}
    tx = wikitext(tours=1, finies=(2,))
    bloc, n = TT.circuit_qualifs(R, 'ATP', {'tournoi': H}, tx, cache, T0, 10_000, p_elo=ELO, algo=_algo(appels))
    assert bloc['statut'] == 'pret' and bloc['qualifies'] == 1 and len(bloc['sections']) == 16 and n == bloc['calcul']['ce_passage'] > 0
    # même chaîne que les pages de match, au format des qualifications : 2 sets gagnants, même chez les messieurs
    assert appels[0][0] == H and appels[0][1] == TT.QUALIFS_TOURS
    assert all(PJ.sets_gagnants(H, tour) == 2 and PJ.qualification_gc(H, tour) for tour in TT.QUALIFS_TOURS)
    s0 = bloc['sections'][0]['joueurs']
    assert s0[0] == {'n': nom(0), 't': '1', 'i': 0, 'p': [100.0, 70.0, 49.0], 'e': False}
    assert abs(sum(j['p'][2] for j in s0) - 100) < 0.2 and sum(1 for j in s0 if j['e']) == 4
    s2 = bloc['sections'][2]['joueurs']
    assert s2[0]['n'] == nom(16) and s2[0]['p'] == [100.0, 100.0, 100.0]
    # une rencontre n'est calculée qu'une fois
    _, n2 = TT.circuit_qualifs(R, 'ATP', {'tournoi': H}, tx, cache, T0 + dt.timedelta(days=2), 10_000, p_elo=ELO, algo=_algo(appels))
    assert n2 == 0 and len(appels) == 1
    # la version libre : le tirage, les résultats, les trois plus proches de se qualifier — jamais les sections
    lib = TT.libre_qualifs({'circuits': {'ATP': bloc}, 'complet': True})
    b = lib['circuits']['ATP']
    assert set(b) == {'statut', 'places', 'avance', 'scores', 'qualifies', 'top'} and lib['complet'] is False
    assert len(b['top']) == 3 and set(b['top'][0]) == {'n', 't', 'q'} and all(x['q'] < 100 for x in b['top'])


def test_budget_borne_et_section_incomplete():
    cache = {}
    tx = wikitext(connus=124)                                                    # la dernière section attend 4 noms
    bloc, n = TT.circuit_qualifs(R, 'WTA', {'tournoi': F}, tx, cache, T0, 70, p_elo=ELO, algo=_algo())
    assert n == 70 and bloc['statut'] == 'partiel' and bloc['places'][127] is None and bloc['places'][0][0] == nom(0)
    assert bloc['sections'][15] == {'s': 15, 'attente': True}
    assert all(s.get('attente') for s in bloc['sections'][8:])                   # pas encore calculées : aucune chance publiée
    assert TT.QUALIFS_PAIRES_MAX <= 300 <= TT.PAIRES_MAX
    bloc, n = TT.circuit_qualifs(R, 'WTA', {'tournoi': F}, tx, cache, T0, 10_000, p_elo=ELO, algo=_algo())
    assert n == TT.QUALIFS_PAIRES_MAX


def test_passage_au_coffre_et_journal_public(tmp_path, monkeypatch):
    t = next(x for x in TT.TOURNOIS if x['cle'] == 'ao-2027')
    q = TT.QUALIFS['ao-2027']
    textes = {'ATP': wikitext('H', tours=1), 'WTA': wikitext('F', tours=2)}
    monkeypatch.delenv('TABLEAU_QUALIFS_FORCER', raising=False)
    monkeypatch.setattr(TT, 'JOURNAL', 'tableau_journal.json')
    monkeypatch.setattr(TT, 'texte_du_tableau', lambda conf: textes['WTA' if 'Women' in conf['pages'][0] else 'ATP'])
    monkeypatch.setattr(TT, 'pourcentages_algo', _algo())
    monkeypatch.setattr(TT, 'elo_rapide', lambda *a, **k: ELO)
    monkeypatch.setattr(TT, 'QUALIFS_PAIRES_MAX', 10_000)
    cf, racine = TT.CoffreLocal(str(tmp_path / 'coffre')), str(tmp_path / 'depot')
    os.makedirs(racine)
    # hors des dates des qualifications : rien n'est lu, rien n'est écrit
    assert TT.passer_qualifs(racine, t, cf, dt.datetime(2026, 12, 15, 9), 10_000) == 0 and not os.path.exists(tmp_path / 'coffre')
    assert not TT.qualifs_actives(q, dt.datetime(2027, 1, 8)) and TT.qualifs_actives(q, T0) and not TT.qualifs_actives(q, dt.datetime(2027, 1, 20))
    with redirect_stdout(io.StringIO()) as s:
        n = TT.passer_qualifs(racine, t, cf, T0, 10_000)
    assert n > 0 and 'Joueu' not in s.getvalue()                                 # le journal du run : des comptes seulement
    complet = json.loads(cf.get('site/algo/tableau_ao-qualifs.json'))
    libre = json.loads(cf.get('site/algo/tableau_ao-qualifs_libre.json'))
    assert complet['complet'] is True and len(complet['circuits']['ATP']['sections']) == 16
    assert 'sections' not in libre['circuits']['WTA'] and '"p"' not in json.dumps(libre)
    assert cf.get('prive/tableau/ao-2027_qualifs_rencontres.json') and cf.get('site/algo/tableau_ao.json') is None
    J = json.load(open(os.path.join(racine, 'tableau_journal.json'), encoding='utf-8'))
    assert set(J) == {'_qualifs'} and set(J['_qualifs']['ao-2027']) == {'ATP', 'WTA'}
    assert set(J['_qualifs']['ao-2027']['ATP']) == {'places', 'avance', 'scores', 'statut'}
    assert OP.qualifs(J, G)['WTA']['avance'][0] == 2
    # rien de nouveau : rien n'est réécrit
    avant = cf.get('site/algo/tableau_ao-qualifs.json')
    with redirect_stdout(io.StringIO()) as s:
        assert TT.passer_qualifs(racine, t, cf, T0 + dt.timedelta(hours=1), 10_000) == 0
    assert 'publication inchangée' in s.getvalue() and cf.get('site/algo/tableau_ao-qualifs.json') == avant
    # tirage pas encore sur la page : rien de publié
    textes.update(ATP='', WTA='')
    cf2 = TT.CoffreLocal(str(tmp_path / 'coffre2'))
    with redirect_stdout(io.StringIO()):
        assert TT.passer_qualifs(str(tmp_path / 'depot2'), t, cf2, T0, 10_000) == 0
    assert cf2.get('site/algo/tableau_ao-qualifs.json') is None and not os.path.exists(tmp_path / 'depot2')
    # le journal public : jamais hors des dates (essai forcé)
    assert not TT.noter_journal_qualifs(racine, 'ao-2027', libre, dt.datetime(2026, 12, 15), (q['du'], q['au']))


def test_route_du_worker_et_regles_ecrites():
    w = _lire('workers', 'algo', 'worker.js')
    motif = r'/^\/tableau_[a-z0-9]+(?:-[a-z0-9]+)*\.json$/'
    assert motif in w and "chemin.slice(1, -5) + '_libre.json'" in w and "(tableau ? chemin.slice(1) : null)" in w
    chemin = '/' + TT.QUALIFS['ao-2027']['fichier'] + '.json'
    assert chemin == '/tableau_ao-qualifs.json' and re.fullmatch(r'/tableau_[a-z0-9]+(?:-[a-z0-9]+)*\.json', chemin)
    assert (G.get('tableau') or '/tableau_ao.json')[:-5] + '-qualifs.json' == chemin
    src = _lire('simulateur', 'tableau_tournoi.py')
    assert 'AUCUN\n     appel à TennisApi' in src and 'passer_qualifs(racine, t, cf, maintenant, budget)' in src
    for mot in ('marché', 'pinnacle', 'cote', 'workers.dev'):
        assert mot not in src.lower()
    q, t = TT.QUALIFS['ao-2027'], next(x for x in TT.TOURNOIS if x['cle'] == 'ao-2027')
    assert t['du'] <= q['du'] <= G['qualifs'] and G['debut'] <= q['au'] <= t['au']
    for c in ('ATP', 'WTA'):
        assert q['circuits'][c]['tournoi'] == t['circuits'][c]['tournoi'] and q['circuits'][c]['pages'][0].endswith("singles qualifying")


# ------------------------------------------------------------------ 3. la page des qualifications
def _journal(tours=1, finies=(2, 5), final=None):
    Q = {}
    for c, k in (('ATP', 'H'), ('WTA', 'F')):
        tx = wikitext(k, tours=tours, finies=finies)
        pl, av, sc, _ = TT.qualifs_publiques(TT.lire_qualifs(tx), tx)
        Q[c] = {'places': pl, 'avance': av, 'scores': sc, 'statut': 'pret'}
    J = {'_qualifs': {'ao-2027': Q}}
    if final:
        J['_tableaux'] = {'ao-2027': final}
    return J


def _site():
    S = PS.Site([{'uid': '2027-01-11_aa_ab', 'debut': '2027-01-11T00:30', 'home': nom(0), 'away': nom(1), 'circuit': 'ATP', 'tournoi': H,
                  'p_affiche': .72, 'reel': {'gagnant': 'home', 'score': '6-4 6-7 7-5'}},
                 # joué, connu du site, pas encore recopié sur la page du tableau (2e tour de la section 1)
                 {'uid': '2027-01-12_ac_aa', 'debut': '2027-01-12T23:30', 'home': nom(2), 'away': nom(0), 'circuit': 'ATP', 'tournoi': H,
                  'p_affiche': .66, 'reel': {'gagnant': 'away', 'score': '3-6 4-6'}}])
    S.a_venir = [{'uid': '2027-01-13_ai_ak', 'home': nom(8), 'away': nom(10), 'tournoi': H, 'circuit': 'ATP', 'debut': '2027-01-13T00:00', 'p_home': 0.61},
                 {'uid': '2027-01-13_af_ax', 'home': nom(5, 'F'), 'away': nom(99, 'F'), 'tournoi': F, 'circuit': 'WTA', 'debut': '2027-01-13T02:00', 'p_home': 0.58}]
    return S


def _pages(J, S=None, maintenant='2027-01-12T12:30'):
    S = S or _site()
    return {L: {rel.split('/')[-1]: html for rel, html, _ in OP.pages(PS, AG, G, S, L, maintenant, J, {}, None)} for L in ('fr', 'en')}


def test_avant_le_tirage_un_texte_d_attente_pas_de_tableau_vide():
    for J in ({}, {'_qualifs': {}}, {'_qualifs': {'ao-2027': {'ATP': {'places': [None] * 128, 'avance': [0] * 128}}}}):
        assert OP.qualifs(J, G) == {}
        P = _pages(J, PS.Site([]), '2027-01-05T10:00')
        h = P['fr']['qualifications']
        t = _texte(h)
        assert 'Le tableau des qualifications' in t and "s'affiche ici dès qu'il est connu" in t
        assert 'oq-s' not in h and 'id="oq"' not in h and '<details' not in h and 'tableau_ao-qualifs' not in h
        assert 'The qualifying draw' in _texte(P['en']['qualifications']) and len(P['fr']) == 5
        assert 'Le tableau sort vers le 14 janvier' in _texte(P['fr']['francais']) and 'En qualifications' not in _texte(P['fr']['francais'])


def test_le_tableau_des_qualifications_dessine():
    P = _pages(_journal())
    for L in ('fr', 'en'):
        h = P[L]['qualifications']
        assert h.startswith('<!doctype html>') and h.count('<details class="oq-s"') == 32 and h.count('class="oq-m"') == 2 * 16 * 7
        assert h.count('<h4>') == 2 * 16 * 3 and '.oq-b{display:flex;gap:10px;overflow-x:auto' in h.split('</head>')[0]   # trois tours, défilement horizontal
        assert 'data-src="/tableau_ao-qualifs.json"' in h and "fetch('/site.json'" in h and 'id="oq-compte"' in h
        bas = _texte(h).lower()
        for mot in INTERDITS:
            assert mot not in bas, (L, mot)
        assert 'cote' not in bas
        # jamais le % d'un match à venir : ni dans le texte ni ailleurs dans la page (0,61 et 0,58)
        assert '61 %' not in bas and '61%' not in bas and '58 %' not in bas and '58%' not in bas and '0.61' not in h and '0.58' not in h
        assert f'data-u="2027-01-13_ai_ak"' in h and '/match/2027-01-13_ai_ak"' in h
    t = _texte(P['fr']['qualifications'])
    assert 'Tableau Messieurs' in t and 'Tableau Dames' in t and 'Les qualifiés (2 sur 16)' in t and 'Les qualifiées (2 sur 16)' in t
    assert f'Section 3 · ✓ Qualifié : {nom(16)}' in t and f'Section 3 · ✓ Qualifiée : {nom(16, "F")}' in t
    assert 'Section 2 · en cours · 2e tour' in t and '13 janv. · 01:00' in t                # heure de Paris
    assert '6-4 6-7(5) 7-5' in t and f'algo : 72 % pour {nom(0)}' in t                       # match joué : ce que l'algo avait annoncé
    # le résultat connu du site fait avancer le joueur avant la page du tableau (2e tour de la section 1 : vainqueur en gras)
    assert f'algo : 66 % pour {nom(2)}' in t and '3-6 4-6' in t and 'Section 1 · en cours · 2e tour' in t
    tours, A = OP.matchs_qualifs(PS, OP.qualifs(_journal(), G)['ATP'], *OP._paires_qualifs(PS, G, _site()))
    assert tours[1][0]['g'] == 0 and A[0] == 2 and tours[2][0]['a'] == 0 and tours[1][2]['venir']['uid'] == '2027-01-13_ai_ak'
    en = _texte(P['en']['qualifications'])
    assert f'Section 3 · ✓ Qualified: {nom(16)}'.replace('Qualified:', 'Qualified :') in en and 'Final round' in en and '13 Jan · 11:00 (00:00 GMT)' in en   # 1157 : Melbourne (GMT)
    h = P['fr']['qualifications']
    assert f'<details class="oq-s" id="q-atp-1" open>' in h and '<details class="oq-s" id="q-atp-3" open>' in h    # sections avec un Français : ouvertes
    assert h.count('<details class="oq-s" id="q-atp-') == 16
    assert set(OP.TX['fr']['qb_x']) == set(OP.TX['en']['qb_x']) and set(OP.TX['fr']) == set(OP.TX['en'])


def test_matchs_du_tableau_tour_par_tour():
    Q = OP.qualifs(_journal(tours=1, finies=(2,)), G)
    tours, A = OP.matchs_qualifs(PS, Q['ATP'])
    assert [len(x) for x in tours] == [64, 32, 16]
    assert tours[0][0]['g'] == 0 and (tours[1][0]['a'], tours[1][0]['b'], tours[1][0]['g']) == (0, 2, None)
    assert tours[2][0]['a'] is None and tours[2][2]['g'] == 16 and A[16] == 3
    assert A == Q['ATP']['avance']                                               # sans résultat du site : la page du tableau fait foi


# ------------------------------------------------------------------ 4. les Français en qualifications
def test_les_francais_en_qualifications():
    P = _pages(_journal())
    t = _texte(P['fr']['francais'])
    assert 'En qualifications' in t and '34 au départ · 2 encore en course · 0 dans le tableau final' in t
    assert 'Messieurs (17)' in t and 'Dames (17)' in t
    assert f'{nom(0)} (1) en course (3e tour)' in t                              # le résultat du site compte tout de suite
    assert f'{nom(0, "F")} (1) en course (2e tour) contre {nom(2, "F")}' in t
    assert f'{nom(5)} éliminé (1er tour)' in t and f'{nom(5, "F")} éliminée (1er tour)' in t
    assert 'Leurs résultats en qualifications' in t and 'Annoncé à 72 %' in t
    assert 'Dans le tableau final' in t and 'Le tableau sort vers le 14 janvier' in t          # le tableau final n'est pas encore sorti
    assert '/grand-chelem/open-australie-2027/qualifications#tableau"' in P['fr']['francais']
    assert '61 %' not in t and '58 %' not in t
    en = _texte(P['en']['francais'])
    assert 'In qualifying' in en and '34 at the start · 2 still in · 0 into the main draw' in en
    for L in ('fr', 'en'):
        bas = _texte(P[L]['francais']).lower()
        for mot in INTERDITS:
            assert mot not in bas, (L, mot)


def test_les_francais_qualifies_rejoignent_le_tableau_final():
    # qualifications finies ; le tableau final est sorti, la place 3 attend encore son qualifié, la place 5 l'a reçu
    final = [[f'Tete {i}', str(i // 4 + 1) if i % 4 == 0 else None, 'AUS'] for i in range(128)]
    final[3] = None
    final[5] = [nom(0), 'Q', 'FRA']
    T = {c: {'places': [x and list(x) for x in final], 'avance': [0] * 128, 'taille': 128} for c in ('ATP', 'WTA')}
    P = _pages(_journal(tours=3, final=T), PS.Site([]), '2027-01-15T12:00')
    h = P['fr']['francais']
    t = _texte(h)
    assert 'Qualifiés pour le tableau final' in t and f'{nom(0)} (1) ✓ qualifié pour le tableau final' in t
    assert '34 au départ · 0 encore en course · 2 dans le tableau final' in t
    assert f'/grand-chelem/open-australie-2027/{PS.slug(nom(0))}"' in h           # son parcours dans le tableau final
    assert '2 en lice au départ · 2 encore en course' in t                       # et il compte parmi les Français du tableau final
    q = _texte(P['fr']['qualifications'])
    assert 'Les qualifiés (16 sur 16)' in q and f'/grand-chelem/open-australie-2027/{PS.slug(nom(0))}"' in P['fr']['qualifications']


# ------------------------------------------------------------------ 5. « un qualifié » → son nom dès qu'il est connu
def test_un_qualifie_devient_un_nom_dans_le_tableau_final():
    def tableau(qualifie):
        tab = {'joueurs': [(f'Tete {i}', '1' if i == 0 else None) for i in range(128)], 'gagnants': {}}
        tab['joueurs'][3] = (qualifie, 'Q' if qualifie else None)
        pl, av = TT.places_publiques(tab, set(), {}, {nom(9): 'FRA'}, 128)
        return {'_tableaux': {'ao-2027': {'ATP': {'places': pl, 'avance': av, 'taille': 128}}}}
    avant, apres = tableau(None), tableau(nom(9))
    assert OP.tirage(avant, G)['ATP']['places'][3] is None and OP.tirage(apres, G)['ATP']['places'][3] == [nom(9), 'Q', 'FRA']
    Pa, Pb = _pages(avant, PS.Site([]), '2027-01-14T12:00')['fr'], _pages(apres, PS.Site([]), '2027-01-15T12:00')['fr']
    assert '1er tour 17–19 janvier un qualifié' in _texte(Pa['tete-2']) and PS.slug(nom(9)) not in Pa
    assert f'1er tour 17–19 janvier contre {nom(9)} (Q)' in _texte(Pb['tete-2']) and 'un qualifié' not in _texte(Pb['tete-2'])
    assert PS.slug(nom(9)) in Pb and f'{nom(9)} à l\'Open d\'Australie 2027' in _texte(Pb[PS.slug(nom(9))])
    assert len(Pb) == len(Pa) + 1
    assert f'{nom(9)} (Q)' in _texte(Pb['francais'])                              # et il rejoint les Français du tableau final
    w = _lire('workers', 'algo', 'open.js')                                      # mon tableau à remplir : relu à chaque demande
    assert 'attente: !!S && S.some((s) => s.some((x) => !x))' in w


# ------------------------------------------------------------------ le dépôt
def test_journal_public_du_depot_intact_et_entree_du_journal():
    assert json.loads(_lire('algo', 'tableau_journal.json')) == {}
    J = json.loads(_lire('simulateur', 'journal_changements.json'))
    x = [c for c in J['changements'] if str(c.get('paquet')) == '1015']
    assert len(x) == 1 and x[0]['date'] == '2026-12-15' and x[0]['statut'] == 'site'
    for mot in ('cote', 'marché', 'marche', 'pinnacle', 'value', 'clôture', 'closing', 'oddspapi'):
        assert mot not in x[0]['quoi'].lower(), mot
