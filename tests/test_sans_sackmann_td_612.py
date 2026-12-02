"""612 : étude « Elo sans Sackmann, avec tennis-data » (règle écrite avant, Elo résultats ATP/WTA, colonnes de prix
jamais lues) et réserve de quota de l'historique ATP/WTA ramenée à 7 000 (point par point ITF fini)."""
import datetime as dt
import gzip
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_sans_sackmann_td as T  # noqa: E402


def test_lire_td_avant_2023_sans_prix(tmp_path):
    f = tmp_path / 'td.csv.gz'
    with gzip.open(f, 'wt', encoding='utf-8') as fh:
        fh.write('date,circuit,vainqueur,perdant,psw,psl,tournoi,surface\n'
                 '2019-01-14,ATP,Nadal R.,Ebden M.,1.01,25,Australian Open,Hard\n'
                 '2019-05-01,WTA,Halep S.,Kvitova P.,1.8,2.0,Madrid Open,Clay\n'
                 '2023-01-02,ATP,Djokovic N.,Halys Q.,1.01,30,Adelaide,Hard\n'
                 '2019-05-01,CH,X Y.,Z W.,1.5,2.5,Rome,Clay\n')
    L = T.lire_td(str(f))
    assert [(x['circuit'], x['surface'], x['gc']) for x in L] == [('ATP', 'Hard', True), ('WTA', 'Clay', False)]
    assert all('psw' not in x and 'psl' not in x for x in L)


def test_decision():
    v = lambda e: {'n': 2000, 'll_B': 0.6, 'll_C': 0.6 + e, 'ecart': e, 'erreur_type': 0.002}  # noqa: E731
    ok = {'P1': {'ATP': v(0.0005), 'WTA': v(-0.001), 'CH': v(0.003)}, 'P2': {'ATP': v(0.0), 'WTA': v(0.0009), 'CH': v(0.002)}}
    assert T.decider(ok)[0] == "tennis-data remplace l'archive pour l'Elo résultats ATP/WTA"
    ko = {'P1': {'ATP': v(0.0005), 'WTA': v(0.004)}, 'P2': {'ATP': v(0.0), 'WTA': v(0.0)}}
    assert T.decider(ko)[0].startswith("garder l'archive (C' pire : WTA")


def test_regle_workflow_et_quota():
    src = open(os.path.join(R, 'simulateur', 'etude_sans_sackmann_td.py'), encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 01/12/2026, AVANT TOUT CALCUL' in src and "FIN_TD = dt.date(2023, 1, 1)" in src
    w = open(os.path.join(R, '.github', 'workflows', 'etude_sans_sackmann_td.yml'), encoding='utf-8').read()
    assert 'workflow_dispatch' in w and '/historique/tennis_data.csv.gz' in w and '/Tennis_Edge_Lab/books.py' in w
    assert 'python simulateur/etude_sans_sackmann_td.py /tmp/sackmann .' in w
    h = open(os.path.join(R, '.github', 'workflows', 'historique_feuilles.yml'), encoding='utf-8').read()
    assert h.count("FEUILLES_RESERVE: '4000'") == 1 and h.count("FEUILLES_RESERVE: '9000'") == 1   # 633 : 7 000 → 4 000
