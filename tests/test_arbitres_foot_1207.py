"""1207 : les arbitres des matchs de foot (championnats anglais), gardés à part ; le format des championnats ne change pas."""
import gzip
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'foot'))

CSV = ('Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,HTHG,HTAG,HS,AS,HST,AST,HC,AC,HY,AY,HR,AR,Referee,B365H\n'
       'E0,16/08/2025,15:00,Arsenal,Chelsea,1,0,0,0,10,8,4,3,5,2,1,2,0,0, M  Oliver ,1.9\n'
       'E0,17/08/2025,15:00,Leeds,Spurs,2,2,1,1,9,9,5,5,4,4,2,3,0,1,,2.5\n')


def test_lecture_des_arbitres():
    import collecte_foot as C
    assert C.lire_arbitres(CSV) == {'2025-08-16|Arsenal|Chelsea': 'M Oliver'}
    L = [l for _, l in C.lire_csv(CSV)]
    assert len(L) == 2 and all(len(l) == 18 for l in L)            # le format des championnats ne bouge pas


def test_poser_arbitres_sans_effacer(tmp_path, monkeypatch):
    import collecte_foot as C
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    monkeypatch.setattr(C, 'ARBITRES', str(tmp_path / 'arbitres.json.gz'))
    assert C.poser_arbitres('E0', '2526', {'a|b|c': 'X'}) is True
    assert C.poser_arbitres('E0', '2526', {'a|b|c': 'X'}) is False
    assert C.poser_arbitres('E0', '2526', {'d|e|f': 'Y'}) is True
    doc = json.load(gzip.open(tmp_path / 'arbitres.json.gz', 'rt'))
    assert doc['divs']['E0']['2526'] == {'a|b|c': 'X', 'd|e|f': 'Y'}


def test_workflow():
    src = open(os.path.join(R, '.github', 'workflows', 'foot_quotidien.yml'), encoding='utf-8').read()
    assert 'python foot/collecte_foot.py --arbitres-historique' in src
