# -*- coding: utf-8 -*-
"""1101 (20/12/2026, Lucas : « Je veux la possibilité d'avoir les posts X résultats du foot et d'avoir le taux de
réussite ») — le brouillon X des résultats du foot (foot/brouillon_resultats_x.py), le taux de réussite du jour et
cumulé, la règle n < 30, les matchs reportés exclus, le fil de posts de 280 caractères, les mots interdits, aucun nom de
book ; le taux sur le bilan public (foot/pages_foot.py, /foot/bilan) ; le workflow. Données synthétiques ; sans
réseau ; tmp_path ; rien n'est écrit dans le dépôt."""
import datetime as dt
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'foot'))
import pages_foot as PG  # noqa: E402


def _charger_brouillon_foot():
    """basket/brouillon_resultats_x.py porte le même nom de module : le script du foot est chargé par son chemin, sous
    un nom à part, pour ne jamais remplacer celui du basket (tests/test_basket_resultats_1073.py) ni être remplacé."""
    spec = importlib.util.spec_from_file_location('brouillon_resultats_x_foot_1101', R / 'foot' / 'brouillon_resultats_x.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BR = _charger_brouillon_foot()
import post_offerts as PO  # noqa: E402

INTERDITS = r'(?i)\b(cotes?|pari|parier|pariez|march[ée]s?|pinnacle|value|mises?|miser|bookmakers?|odds|bet)\b'
BOOKS = r'(?i)\b(winamax|betclic|unibet|bet365|pmu|parions|zebet|bwin|betsson|pinnacle|1xbet|kalshi|polymarket)\b'
PARIS_MIDI = dt.datetime(2026, 12, 20, 11, 0, tzinfo=dt.timezone.utc)


# ------------------------------------------------------------------------------------------------ données d'essai
def ent(div, date, h, dom, ext, p, score=None, **kw):
    """Une entrée du suivi privé (prive/foot/suivi.json) : le % figé avant le coup d'envoi, puis le score."""
    v = {'div': div, 'date': date, 'heure': h, 'debut': f'{date}T{h}Z', 'dom': dom, 'ext': ext, 'buts': [1.4, 1.1],
         'p': {'1n2': {'1': p[0], 'N': p[1], '2': p[2]}, 'plus2.5': 0.52} if p else {'plus2.5': 0.52}, 'nv': {}}
    if score is not None:
        v['score'] = score
    v.update(kw)
    return f'{div}:{date}:{dom}:{ext}', v


def suivi_base():
    return dict([
        ent('F1', '2026-12-19', '16:00', 'Lens', 'Nantes', (0.58, 0.25, 0.17), [2, 0]),            # ✅ 1
        ent('F1', '2026-12-19', '18:00', 'Rennes', 'Lyon', (0.61, 0.22, 0.17), [1, 1]),            # ❌ (nul)
        ent('F1', '2026-12-19', '20:05', 'Brest', 'Metz', (0.26, 0.34, 0.40), [0, 1]),             # ✅ 2
        ent('F1', '2026-12-19', '21:00', 'Nice', 'Lille', (0.40, 0.30, 0.30)),                     # reporté : pas de score
        ent('F1', '2026-12-19', '14:00', 'Angers', 'Auxerre', None, [1, 0]),                       # pas de 1N2 figé
        ent('E0', '2026-12-19', '15:00', 'Arsenal', 'Everton', (0.66, 0.20, 0.14), [3, 1]),         # ✅
        ent('CL', '2026-12-19', '20:00', 'Real Madrid', 'Inter', (0.45, 0.25, 0.30), [2, 1],
            details={'fin': 'ap', 's90': [1, 1]}),                                                   # jugé à 90 min : ❌
        ent('CL', '2026-12-19', '20:00', 'Bayern', 'Benfica', (0.62, 0.20, 0.18), [3, 2],
            details={'fin': 'ap'}),                                                                  # prolongation sans s90 : non jugé
        ent('F1', '2026-12-13', '20:00', 'Monaco', 'Toulouse', (0.50, 0.30, 0.20), [2, 1]),        # cumul : ✅
        ent('F1', '2026-12-20', '20:00', 'Lorient', 'Metz', (0.50, 0.30, 0.20), [0, 0]),           # après la date : hors cumul
    ])


def gros_suivi(n=40, div='E0', jour='2026-12-19'):
    s = suivi_base()
    for i in range(n):
        k, v = ent(div, jour, f'{12 + i // 30:02d}:{i % 60:02d}', f'Equipe Domicile {i}', f'Equipe Exterieur {i}',
                   (0.50, 0.30, 0.20), [1, 0] if i % 3 else [0, 2])
        s[k] = v
    return s


# ------------------------------------------------------------------------------------------------ la règle et le jugement
def test_regle_ecrite_avant_le_code():
    src = (R / 'foot/brouillon_resultats_x.py').read_text(encoding='utf-8')
    i = src.index('RÈGLE (écrite le 20/12/2026, AVANT le code)')
    assert i < src.index('\ndef ') and i < src.index('\nimport ')
    for mot in ('RÉUSSI', 'temps réglementaire'.upper(), 'n < 30', 'RÉFÉRENCE NAÏVE', "toujours l'équipe à domicile",
                'prive/foot/suivi.json', 'reporté', '280'):
        assert mot.lower() in src[:src.index('\nimport ')].lower(), mot


def test_jugement_issue_la_plus_probable_au_temps_reglementaire():
    assert BR.favori({'1': 0.4, 'N': 0.4, '2': 0.2}) == '1'          # égalité : ordre 1, N, 2 (comme bilan_direct)
    assert BR.favori({'1': 0.2, 'N': 0.4, '2': 0.4}) == 'N'
    assert BR.favori({'1': 0.2, 'N': 0.4}) is None and BR.favori(None) is None
    s = suivi_base()
    assert BR.juge(s['F1:2026-12-19:Lens:Nantes']) == (True, '1')
    assert BR.juge(s['F1:2026-12-19:Rennes:Lyon']) == (False, '1')
    assert BR.juge(s['F1:2026-12-19:Brest:Metz']) == (True, '2')
    assert BR.juge(s['F1:2026-12-19:Nice:Lille']) == ('attente', '1')                    # reporté / annulé : exclu
    assert BR.juge(s['F1:2026-12-19:Angers:Auxerre']) == (None, None)                    # rien de figé : n'apparaît pas
    assert BR.juge(s['CL:2026-12-19:Real Madrid:Inter']) == (False, '1')                 # 2-1 a.p., mais 1-1 à 90 min
    assert BR.juge(s['CL:2026-12-19:Bayern:Benfica']) == ('ecarte', '1')


def test_meme_compte_que_le_bilan_public():
    """Le cumul du brouillon = previsions_foot.bilan_direct (favori_ok / n_1n2), source du bilan public."""
    import previsions_foot as PV
    s = gros_suivi(37)
    bd = PV.bilan_direct({k: v for k, v in s.items() if v['date'] <= '2026-12-19'})
    cum = BR.cumuls(s, 'tout', '2026-12-19')
    for div, c in cum['par_comp'].items():
        assert (c['ok'], c['n']) == (bd[div]['favori_ok'], bd[div]['n_1n2']), div
    assert cum['lancement'][1]['n'] == sum(b['n_1n2'] for b in bd.values())


# ------------------------------------------------------------------------------------------------ le brouillon
def test_brouillon_ligue1_resultats_verdicts_taux():
    msg, statut, r = BR.message(suivi_base(), 'F1', '2026-12-19')
    assert statut == 'ok'
    pub = '\n'.join(r['posts'])
    assert '✅ Lens 2-0 Nantes · Lens 58 %' in pub
    assert '❌ Rennes 1-1 Lyon · Rennes 61 %' in pub
    assert '✅ Brest 0-1 Metz · Metz 40 %' in pub
    assert 'Nice' not in pub and 'Angers' not in pub and 'Arsenal' not in pub          # reporté, rien de figé, autre zone
    assert '🎯 Taux de réussite du jour : 2/3' in pub
    assert 'Depuis le lancement (13/12, saison 2026-27) : 3/4 (n < 30)' in pub        # le 20/12 n'entre pas dans le cumul
    assert not re.search(r'\d+/\d+ \(\d+ %\)', pub)                                   # aucun % de réussite sous 30
    assert r['attente'] == 1 and '⏳ 1 match de cette date sans score' in msg
    assert msg.startswith('📝 Brouillon X foot (Ligue 1, résultats du 19/12)')
    # le message privé : la référence naïve (toujours le domicile), jamais dans les posts
    assert "référence naïve « toujours l'équipe à domicile »" in msg and 'jour 1/3 (algo 2/3)' in msg
    assert 'naïve' not in pub and 'domicile' not in pub
    assert '🇫🇷 Ligue 1, samedi 19/12' in pub


def test_coupes_prolongation_et_non_juge():
    msg, statut, r = BR.message(suivi_base(), 'coupes', '2026-12-19')
    pub = '\n'.join(r['posts'])
    assert '❌ Real Madrid 2-1 Inter a.p. (1-1 à 90 min) · Real Madrid 45 %' in pub
    assert '• Bayern 3-2 Benfica a.p. · non jugé (score à 90 min inconnu)' in pub
    assert 'Taux de réussite du jour : 0/1' in pub and r['ecartes'] == 1
    assert '⭐ Ligue des champions' in pub


def test_zone_tout_par_competition_et_seuil_30():
    s = gros_suivi(40)
    _, statut, r = BR.message(s, 'tout', '2026-12-19')
    assert statut == 'ok'
    pub = '\n'.join(r['posts'])
    pl = r['cumul']['par_comp']['E0']
    assert pl['n'] == 41 and f"Premier League {round(100 * pl['ok'] / pl['n'])} % ({pl['ok']}/41)" in pub   # ≥ 30 : un %
    assert 'Encore n < 30 : Ligue des champions, Ligue 1' in pub
    cl = r['cumul']['lancement'][1]
    assert f"{cl['ok']}/{cl['n']} ({round(100 * cl['ok'] / cl['n'])} %)" in pub
    assert r['jour']['n'] == 45 and f"Taux de réussite du jour : {r['jour']['ok']}/45 ({round(100 * r['jour']['ok'] / 45)} %)" in pub


def test_saison_et_lancement_separes():
    s = suivi_base()
    k, v = ent('F1', '2026-05-10', '19:00', 'Lens', 'Lyon', (0.5, 0.3, 0.2), [0, 1])         # saison 2025-26
    s[k] = v
    _, _, r = BR.message(s, 'F1', '2026-12-19')
    pub = '\n'.join(r['posts'])
    assert '📊 Saison 2026-27 : 3/4 (n < 30)' in pub and '📊 Depuis le lancement (10/05/2026) : 3/5 (n < 30)' in pub


def test_fil_280_caracteres_numerote_et_version_courte():
    s = gros_suivi(25)
    _, _, r = BR.message(s, 'tout', '2026-12-19')
    assert len(r['posts']) > 1
    for i, p in enumerate(r['posts'], 1):
        assert PO.longueur_x(p) <= 280, (i, PO.longueur_x(p))
        assert p.endswith(f"\n\n{i}/{len(r['posts'])}")
        assert not PO.URL.search(p)                                                   # aucun lien dans le fil
    assert 'gamesetalgo.com/foot/bilan' in r['reponse'] and PO.ESSAI_X in r['reponse']
    # beaucoup de matchs : seulement les ratés, le taux restant calculé sur tous
    s = gros_suivi(120)
    msg, _, r = BR.message(s, 'tout', '2026-12-19')
    assert r['abrege'] and 'version courte' in msg and 'autres pronostics réussis ✅' in '\n'.join(r['posts'])
    assert r['jour']['n'] == 125 and f"Taux de réussite du jour : {r['jour']['ok']}/125" in '\n'.join(r['posts'])
    assert all(PO.longueur_x(p) <= 280 for p in r['posts'])
    # une ligne trop longue est coupée entre deux mots, jamais au-delà de 280
    long = [['mot ' * 120]]
    assert all(PO.longueur_x(p) <= 280 for p in BR.fil(long))
    # un post seul : pas de numéro, la question au bout s'il reste la place
    seul = BR.fil([['⚽ Court'], ['✅ A 1-0 B · A 50 %']])
    assert seul == ['⚽ Court\n\n✅ A 1-0 B · A 50 %\n\n' + BR.QUESTION]


def test_mots_interdits_et_noms_de_book_absents():
    for z in ('F1', 'tout', 'coupes', 'E0'):
        msg, statut, r = BR.message(gros_suivi(40), z, '2026-12-19')
        public = '\n'.join(r['posts']) + '\n' + r['reponse']
        assert not re.search(INTERDITS, public), z
        assert not re.search(BOOKS, msg), z
        assert '%' in public                                                          # les % de l'algo, comme post_foot
    s = suivi_base()
    k, v = ent('F1', '2026-12-19', '17:00', 'Winamax FC', 'Pariez United', (0.5, 0.3, 0.2), [1, 0])
    s[k] = v
    assert BR.message(s, 'F1', '2026-12-19')[:2] == (None, 'interdit')                   # rien ne part
    assert BR.interdits('Paris SG 2-0 Lens') == [] and BR.interdits('la cote du book') == ['book', 'cote']


def test_aucun_match_juge():
    msg, statut, r = BR.message(suivi_base(), 'D1', '2026-12-19')
    assert statut == 'rien' and r['posts'] == [] and 'aucun match jugé' in msg


# ------------------------------------------------------------------------------------------------ validation et envoi
def test_valider_date_par_defaut_la_veille_heure_de_paris():
    tard = dt.datetime(2026, 12, 19, 23, 30, tzinfo=dt.timezone.utc)                  # déjà le 20 à Paris
    assert BR.valider('F1', '', tard) == ('F1', '2026-12-19')
    assert BR.valider('tout', None, PARIS_MIDI) == ('tout', '2026-12-19')
    assert BR.valider('f1', '2026-12-18', PARIS_MIDI) == ('F1', '2026-12-18')
    assert BR.valider('TOUT', '2026-12-18', PARIS_MIDI) == ('tout', '2026-12-18')
    for z, j in (('nba', ''), ('F1', '18/12/2026'), ('F1', '2026-13-01'), ('F1', '2026-11-01'), ('F1', '2026-12-21'),
                 ('F1;x', ''), ('', '')):
        assert BR.valider(z, j, PARIS_MIDI) == (None, None), (z, j)
    assert BR.valider('F1', '2026-11-01', PARIS_MIDI, borne=False) == ('F1', '2026-11-01')


class FauxCoffre:
    def __init__(self, objets):
        self.o, self.ecrits = objets, []

    def get(self, k):
        return self.o.get(k)

    def put(self, k, v, **kw):
        self.ecrits.append(k)


def test_passage_envoie_au_telegram_prive_journal_en_nombres():
    cf = FauxCoffre({BR.CLE_SUIVI: json.dumps(suivi_base()).encode('utf-8')})
    envois, journal = [], []
    assert BR.passage(cf, 'F1', '2026-12-19', PARIS_MIDI, envoyer=lambda t: envois.append(t) or True, journal=journal.append) == 'envoye'
    assert len(envois) == 1 and 'Lens 2-0 Nantes' in envois[0]
    assert cf.ecrits == []                                                            # rien n'est écrit au coffre
    j = '\n'.join(journal)
    assert not re.search(r'Lens|Nantes|Rennes|Lyon|Brest|Metz|Nice|Lille|%', j) and re.search(r'\d+ matchs jugés', j)
    assert BR.passage(cf, 'nba', '', PARIS_MIDI, envoyer=lambda t: True, journal=journal.append) == 'invalide'
    assert BR.passage(FauxCoffre({}), 'F1', '', PARIS_MIDI, envoyer=lambda t: True, journal=journal.append) == 'sans_suivi'
    assert BR.passage(cf, 'F1', '2026-12-19', PARIS_MIDI, envoyer=lambda t: False, journal=journal.append) == 'echec'
    assert BR.passage(cf, 'D1', '2026-12-19', PARIS_MIDI, envoyer=lambda t: True, journal=journal.append) == 'rien'
    s = suivi_base()
    k, v = ent('F1', '2026-12-19', '17:00', 'Winamax FC', 'B', (0.5, 0.3, 0.2), [1, 0])
    s[k] = v
    envois.clear()
    assert BR.passage(FauxCoffre({BR.CLE_SUIVI: json.dumps(s).encode()}), 'F1', '2026-12-19', PARIS_MIDI,
                      envoyer=lambda t: envois.append(t) or True, journal=journal.append) == 'interdit'
    assert envois == []


def test_essai_en_ligne_de_commande(tmp_path):
    f = tmp_path / 'suivi.json'
    f.write_text(json.dumps(suivi_base()), encoding='utf-8')
    env = {k: v for k, v in os.environ.items() if not k.startswith(('R2_', 'TELEGRAM_'))}
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    o = subprocess.run([sys.executable, '-I', str(R / 'foot/brouillon_resultats_x.py'), '--zone', 'F1', '--date', '2026-12-19',
                        '--essai', str(f)], capture_output=True, text=True, env=env, cwd=str(tmp_path))
    assert o.returncode == 0 and 'Taux de réussite du jour : 2/3' in o.stdout


# ------------------------------------------------------------------------------------------------ le bilan public
def test_taux_sur_le_bilan_public():
    hist = {'saisons': '2022-23 → 2025-26', 'n': 1298, 'favori_gagne': 52.3, 'brier_1n2': 0.59, 'brier_1n2_naif': 0.64, 'calibration_1n2': []}
    champs = {'F1': {'nom': 'Ligue 1', 'publiables': ['1n2'], 'historique': hist,
                     'direct': {'n': 25, 'rodage': True, 'n_1n2': 25, 'favori_gagne': 52.0, 'favori_ok': 13}},
              'E0': {'nom': 'Premier League', 'publiables': ['1n2'], 'historique': hist,
                     'direct': {'n': 40, 'rodage': False, 'n_1n2': 40, 'favori_gagne': 55.0}},          # sans favori_ok : depuis le %
              'D1': {'nom': 'Bundesliga', 'publiables': ['1n2'], 'historique': hist, 'direct': {'n': 0, 'rodage': True}}}
    fr, en = PG.page_bilan(champs, 'fr')[1], PG.page_bilan(champs, 'en')[1]
    assert 'Taux de réussite depuis le lancement' in fr and 'Toutes compétitions réunies : <b>35 sur 65 (54 %)</b>' in fr
    assert "Taux de réussite : 13 sur 25 (n &lt; 30 : rien n'est conclu)" in fr
    assert 'Taux de réussite : 22 sur 40 (55 %)' in fr
    assert fr.count('Taux de réussite :') == 2                                       # rien pour la Bundesliga (aucun match jugé)
    assert 'reportés ou annulés ne comptent pas' in fr
    assert 'Success rate since launch' in en and '35 out of 65 (54%)' in en and '13 out of 25 (n &lt; 30: nothing is concluded)' in en
    for L in ('fr', 'en'):                                                          # ce qui est ajouté : aucun mot interdit
        assert not re.search(INTERDITS, PG.panneau_taux(champs, L) + PG.texte_taux(13, 25, L) + PG.texte_taux(22, 40, L))
    vide = {'F1': {**champs['F1'], 'direct': {'n': 0, 'rodage': True}}}
    assert 'Taux de réussite' not in PG.page_bilan(vide, 'fr')[1]
    assert PG.comptes_taux({'n_1n2': 'x'}) == (0, 0) and PG.comptes_taux({'n_1n2': 10, 'favori_ok': 12}) == (10, 10)


# ------------------------------------------------------------------------------------------------ workflow, déploiement
def test_workflow_discret_et_extraction():
    Y = (R / '.github/workflows/foot_brouillon_resultats.yml').read_text(encoding='utf-8')
    assert Y.startswith('name: ') and ': ' not in Y.split('\n')[0][6:]
    for f in ('/foot/brouillon_resultats_x.py', '/foot/post_foot.py', '/foot/collecte_foot.py', '/foot/reglementaire_foot.py',
              '/basket/post_offerts.py', '/scripts/r2_io.py', '/scripts/discret.py', '/simulateur/telegram_envoi.py'):
        assert f in Y, f
    assert 'run: python scripts/discret.py -- python foot/brouillon_resultats_x.py' in Y
    assert 'ZONE: ${{ inputs.zone }}' in Y and 'DATE_BROUILLON: ${{ inputs.date }}' in Y
    assert not re.search(r'run:[^\n]*\$\{\{', Y) and 'rapidapi' not in Y.lower() and 'schedule:' not in Y   # à la demande seulement
    assert 'foot/brouillon_resultats_x.py' in (R / 'scripts/discret_scripts.txt').read_text(encoding='utf-8').split()
    D = (R / '.github/workflows/deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_brouillon_foot_1101.mjs' in re.search(r'node --test ([^#\n]+)', D).group(1)
    assert '            .github/workflows/foot_brouillon_resultats.yml\n' in D
    # les modules lus par le script sont tous dans l'extraction partielle (imports du dépôt)
    src = (R / 'foot/brouillon_resultats_x.py').read_text(encoding='utf-8')
    for mod in ('collecte_foot', 'post_foot', 'post_offerts', 'reglementaire_foot'):
        assert re.search(rf'^import {mod} as \w+', src, re.M), mod
        assert any(x.endswith(f'/{mod}.py') for x in Y.split()), mod
