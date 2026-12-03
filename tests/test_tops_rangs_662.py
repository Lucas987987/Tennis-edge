"""662 : rang de chaque joueur dans chaque catégorie des tops (algo/tops_rangs.json) sur sa page joueur ;
étude du circuit habituel et de l'expérience par circuit (étude seule)."""
import datetime as dt
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import tops as TP  # noqa: E402
import pages_seo as PS  # noqa: E402
import etude_profil_circuit as EPC  # noqa: E402


def test_rangs_joueurs():
    complets = {'CH': {'ret': [{'nom': 'Dalibor Svrčina', 'val': 6.6}, {'nom': 'Autre Joueur', 'val': 1.0}],
                       'victoires': [{'nom': 'Dalibor Svrčina', 'val': 18}, {'nom': 'Autre Joueur', 'val': 3},
                                     {'nom': 'Double', 'val': 2}, {'nom': 'Double', 'val': 1}]},
                'ATP': {}, 'WTA': {}}
    r = TP.rangs_joueurs(complets)
    assert r['dalibor svrcina']['CH']['ret'] == [1, 2, 6.6]
    assert r['autre joueur']['CH']['victoires'] == [2, 4, 3]
    assert 'double' not in r                                       # un nom porté par deux joueurs : écarté
    assert TP.cle_nom('Dalibor Svrčina') == PS.PSA.cle('Dalibor Svrčina')


def test_bloc_page_joueur():
    rangs = {'saison': 2026, 'joueurs': {'dalibor svrcina': {'CH': {
        'ret': [2, 252, 6.6], 'breaks_pm': [2, 252, 1.6], 'df_pm': [8, 252, 4.74], 'victoires': [163, 1032, 18],
        'aces': [240, 1031, 93], 'pct_v': [84, 253, 58.1], 'js': [208, 252, -3.2]}}}}
    h = PS.bloc_tops_joueur('Dalibor Svrčina', 'fr', rangs)
    assert 'Ses classements de la saison 2026' in h and 'Challenger' in h
    assert '🧲 Points gagnés au retour <small>· +6,6 pts</small></span><b class="fj-top">2e / 252</b>' in h
    assert '+1,60/match' in h and '<b>8e / 252</b>' in h               # doubles fautes : rang sans mise en avant
    assert h.index('Points gagnés au retour') < h.index('Jeux de service gagnés')   # le meilleur rang d'abord
    assert 'Toutes ses catégories' in h and 'href="/top"' in h
    en = PS.bloc_tops_joueur('Dalibor Svrčina', 'en', rangs)
    assert '2nd / 252' in en and 'Season 2026 rankings' in en
    assert PS.bloc_tops_joueur('Inconnu', 'fr', rangs) == ''
    assert PS.rang_txt(1, 'fr') == '1er' and PS.rang_txt(11, 'en') == '11th' and PS.rang_txt(23, 'en') == '23rd'
    s = open(os.path.join(R, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
    assert '{bloc_tops_joueur(nom, L)}' in s and "'algo', 'tops_rangs.json'" in s
    w = open(os.path.join(R, '.github', 'workflows', 'tops.yml'), encoding='utf-8').read()
    assert 'cp /tmp/tops_rangs.json algo/tops_rangs.json' in w and 'algo/tops_rangs.json' in w
    doc = json.load(open(os.path.join(R, 'algo', 'tops_rangs.json'), encoding='utf-8'))
    assert doc['joueurs'] and all(len(v) == 3 for x in list(doc['joueurs'].values())[:50] for c in x.values() for v in c.values())


def test_etude_profil_circuit():
    assert EPC.niveau({'circuit': 'ATP', 'niveau': 'A'}) == 2 and EPC.niveau({'circuit': 'CH', 'niveau': 'C'}) == 1
    assert EPC.niveau({'circuit': 'ITF', 'niveau': 'C'}) == 1 and EPC.niveau({'circuit': 'ITFH'}) == 0
    assert EPC.niveau({'circuit': 'ATP', 'niveau': 'D'}) is None
    P = EPC.Profil()
    d0 = dt.date(2025, 1, 1)
    for i in range(4):
        P.jouer('x', d0 + dt.timedelta(days=i), 1)
    assert P.habitude('x', d0 + dt.timedelta(days=5)) is None        # moins de 5 matchs
    P.jouer('x', d0 + dt.timedelta(days=5), 2)
    assert abs(P.habitude('x', d0 + dt.timedelta(days=6)) - 1.2) < 1e-9
    assert P.habitude('x', d0 + dt.timedelta(days=368)) is None      # sortis de la fenêtre de 365 jours
    assert P.experience('x') == (0, 4, 1)
    assert EPC.decider(0.1, {'matchs': 2000, 'gain': 0.002, 'erreur_type': 0.0005}, 0.1, {'gain': 0.001}) == []
    assert EPC.decider(0.1, {'matchs': 2000, 'gain': 0.002, 'erreur_type': 0.0005}, -0.1, {'gain': 0.001})
    rap = json.load(open(os.path.join(R, 'simulateur', 'rapport_profil_circuit.json'), encoding='utf-8'))
    assert rap['paquet'] == 662 and 'rien n' in rap['nature']
    t = json.dumps(rap, ensure_ascii=False)
    for mot in ('Sinner', 'Svr', 'marché', 'Pinnacle'):
        assert mot not in t
