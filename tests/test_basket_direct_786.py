"""786 : le direct détaillé (feuille de match, score attendu en fin de match, repère historique), Demande en direct
« en test », repères descriptifs (784) ; étude du % en direct (non retenu) ; collecte du jeu par jeu."""
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
B = (R / 'algo/basket.html').read_text(encoding='utf-8')
P = (R / 'basket/previsions.py').read_text(encoding='utf-8')
EDJ = json.loads((R / 'basket/etude_direct.json').read_text(encoding='utf-8'))


def test_etude_direct_verdict():
    import etude_direct as ED
    assert ED.APPRENDRE == (2008, 2019) and ED.JUGER == (2020, 2025) and ED.SEUIL_ET == 3 and ED.SEUIL_CALIB == 0.05
    for c in ('E', 'U'):
        x = EDJ['competitions'][c]
        assert x['retenu'] is False                       # le % en direct n'est PAS affiché
        assert x['n_juge'] >= 1000
        assert set(x['historique']) == {'1', '2', '3'} and all(len(v) == 5 for v in x['historique'].values())
    assert EDJ['competitions']['U']['score']['retenu'] is True and EDJ['competitions']['U']['score']['k_appris'] == 0.25
    assert EDJ['competitions']['E']['score']['retenu'] is False
    assert 'NON RETENU' in ED.__doc__


def test_p_direct_redonne_le_pourcentage_avant_match():
    import etude_direct as ED
    for p in (0.2, 0.5, 0.73):
        assert abs(ED.p_direct(p, 0, 0, 12.0, 0.5) - p) < 1e-6
    assert ED.p_direct(0.5, 20, 0.75, 12.0, 0.5) > 0.95


def test_fins_de_quart():
    import etude_direct as ED
    fe = {'EndOfQuarter': [{'Quarter1': 20, 'Quarter2': 40, 'Quarter3': 60, 'Quarter4': 80}, {'Quarter1': 22, 'Quarter2': 41, 'Quarter3': 59, 'Quarter4': 85}]}
    assert ED.fins_de_quart(fe, 85, 80) == ([22, 41, 59], [20, 40, 60])     # domicile = l'équipe à 85
    assert ED.fins_de_quart(fe, 90, 80) is None


def test_page_direct():
    assert 'function tempsDirect(d)' in B and 'function scoreFin(m, d)' in B and 'function ligneHistorique(m, d)' in B
    assert 'function tableQuarts(m, d)' in B and 'function carteDirectEquipes(m, d)' in B and 'function bonASavoir(m, d)' in B
    assert "carteDirectEquipes(m, dir || dirF) + vueEquipes(m)" in B   # 798 : aussi le match fini and "${fini ? '' : bonASavoir(m, dir)}" in B
    assert "% de l'algo avant le match · score attendu en fin de match" in B
    assert "estimation en direct · vérifié sur 2021-2026" in B and "Pas de % en direct ici" in B   # 809 : plus de % « en test »
    assert "notre estimation en direct annonçait trop haut" in B   # 809
    assert "(etat(m) === 'avenir' || etat(m) === 'live')" in B                # Demande : les matchs en direct aussi


def test_page_pas_de_pourcentage_en_direct_ni_de_pari():
    corps = B[B.index('const REP = c =>'):B.index('const court = n =>')]
    for mot in ('cote', 'pari', 'marché', 'value', 'odds', 'bet'):
        assert f' {mot} ' not in corps.lower(), mot
    # l'estimation en direct n'affiche pas de cote juste
    live = B[B.index('if (jl) {'):B.index('} else if (Q) {')]
    assert 'cj(' not in live and 'CJ' not in live


def test_temps_direct_js():
    import subprocess
    code = B[B.index('function tempsDirect(d)'):B.index('function scoreFin(m, d)')]
    out = subprocess.run(['node', '-e', code + "console.log(JSON.stringify([tempsDirect({q:3,t:'05:57'}),tempsDirect({q:2,t:'00:00'}),tempsDirect({q:1,t:'10:00'}),tempsDirect({q:5,t:'02:30'})]))"],
                         capture_output=True, text=True, check=True).stdout
    v = json.loads(out)
    assert v[0][0] == 2 and abs(v[0][1] - (10 + 5.95) / 40) < 0.001
    assert v[1] == [2, 0.5] and v[2] == [0, 1] and v[3][0] == 4


def test_previsions_reperes():
    assert "'reperes': reperes_contexte(statuts_clubs(M, saison))}" in P
    import previsions as PV
    r = PV.reperes_contexte({'E': {'MAD': 'gros'}})
    assert r['E']['statut'] == {'MAD': 'gros'}
    assert set(r['E']['ecart']) == {'serre_moins_de_3', '3_a_6', '6_a_10', 'desequilibre_10_et_plus'}
    assert r['U']['direct']['k_score'] == 0.25 and r['E']['direct']['k_score'] == 0.0
    M = [{'comp': 'E', 'saison': s, 'dom': 'A', 'ext': 'B', 'pd': 80, 'pe': 70} for s in range(2021, 2026)] + \
        [{'comp': 'E', 'saison': 2026, 'dom': d, 'ext': e, 'pd': 80, 'pe': 70} for d, e in (('A', 'B'), ('C', 'D'), ('E', 'F'))]
    st = PV.statuts_clubs(M, 2026)['E']
    assert st['A'] == 'gros' and st['B'] == 'petit'


def test_collecte_pbp_reduire():
    import collecte_pbp as CP
    j = {'FirstQuarter': [{'MARKERTIME': '09:41', 'CODETEAM': 'MAD ', 'PLAYER_ID': 'P003 ', 'PLAYTYPE': '2FGM', 'POINTS_A': '2', 'POINTS_B': '0'}],
         'ForthQuarter': [{'MARKERTIME': '00:01', 'CODETEAM': 'BAR', 'PLAYER_ID': '', 'PLAYTYPE': 'EG', 'POINTS_A': 80, 'POINTS_B': 78}]}
    assert CP.reduire(j) == [[1, '09:41', 'MAD', 'P003', '2FGM', 2, 0], [4, '00:01', 'BAR', '', 'EG', 80, 78]]
    assert CP.reduire({}) is None and CP.reduire(None) is None
    assert CP.chemin('E2025').endswith('pbp_E2025.json.gz')


def test_workflow_jeu_par_jeu():
    w = (R / '.github/workflows/basket_collecte.yml').read_text(encoding='utf-8')
    assert 'options: [sonde, collecte, sonde_jeu_par_jeu, jeu_par_jeu]' in w
    assert 'python basket/collecte_pbp.py --minutes 300' in w and 'python basket/collecte_pbp.py --sonde /tmp/echantillon_basket' in w
    assert "(inputs.mode == 'collecte' || inputs.mode == 'jeu_par_jeu') && always()" in w
