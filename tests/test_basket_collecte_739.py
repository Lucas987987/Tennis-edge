"""739 : collecteur basket (EuroLeague + EuroCup) — hors réseau, avec de fausses réponses."""
import datetime as dt
import gzip
import json
import os
import sys
import time

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket'))
import collecte as C  # noqa: E402

XML = """<results><game><round>RS</round><gameday>1</gameday><date>Oct 03, 2024</date><gamecode>E2024_1</gamecode>
<hometeam>A</hometeam><homecode>AAA</homecode><homescore>80</homescore><awayteam>B</awayteam><awaycode>BBB</awaycode>
<awayscore>75</awayscore><played>true</played></game><game><gamecode>E2024_2</gamecode><played>true</played></game>
<game><gamecode>E2024_3</gamecode><played>false</played></game></results>"""


def faux_get(feuilles):
    def get(url):
        if 'results' in url:
            return (200, XML) if 'E2024' in url else (404, '')
        g = int(url.split('gamecode=')[1].split('&')[0])
        return (200, json.dumps({'Stats': [{'Team': 'A'}], 'n': g})) if g in feuilles else (404, '')
    return get


def test_lecture_resultats():
    L = C.lire_resultats(XML)
    assert len(L) == 3 and L[0]['homecode'] == 'AAA'
    assert [C.numero(g) for g in L] == [1, 2, 3] and [C.joue(g) for g in L] == [True, True, False]
    assert C.lire_resultats('<pas du xml') == [] and C.numero({'gamecode': ''}) is None
    assert C.feuille_valide('') is None and C.feuille_valide('{}') is None and C.feuille_valide('{"a":1}') == {'a': 1}


def test_collecte_reprenable(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    n, etat = C.collecter_saison('E2024', False, time.time() + 60, get=faux_get({1, 2}), journal=lambda *_: None)
    assert n == 2 and 'complète' in etat
    doc = json.load(gzip.open(tmp_path / 'E2024.json.gz', 'rt'))
    assert sorted(doc['feuilles']) == ['1', '2'] and doc['complet'] is True and len(doc['resultats']) == 3
    assert C.collecter_saison('E2024', False, time.time() + 60, get=faux_get(set()))[1] == 'déjà complète'


def test_boucle_de_secours_et_saison_en_cours(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    n, etat = C.collecter_saison('U2010', True, time.time() + 60, get=faux_get({1, 2, 5}), journal=lambda *_: None)
    assert n == 3 and 'boucle' in etat and 'complète' not in etat        # en cours : jamais « complète »
    n2, _ = C.collecter_saison('U2010', True, time.time() + 60, get=faux_get({1, 2, 5, 6}), journal=lambda *_: None)
    assert n2 == 1                                                         # seules les nouvelles feuilles


def test_temps_ecoule(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    n, etat = C.collecter_saison('E2024', False, time.time() - 1, get=faux_get({1, 2}), journal=lambda *_: None)
    assert n == 0 and 'reprise' in etat


def test_saison_en_cours_et_garde_fous():
    assert C.saison_en_cours(dt.date(2026, 12, 7)) == 2026 and C.saison_en_cours(dt.date(2027, 5, 1)) == 2026
    s = open(os.path.join(R, 'basket/collecte.py'), encoding='utf-8').read().lower()
    for mot in ('rapidapi', 'odds', 'pinnacle', 'token', 'secret'):
        assert mot not in s
    w = open(os.path.join(R, '.github/workflows/basket_collecte.yml'), encoding='utf-8').read()
    assert 'secrets.' not in w and 'upload-artifact' in w and 'timeout-minutes: 330' in w


def test_rien_de_neuf_rien_de_reecrit_762(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    C.collecter_saison('E2024', True, time.time() + 60, get=faux_get({1, 2}), journal=lambda *_: None)
    f = tmp_path / 'E2024.json.gz'
    octets = f.read_bytes()
    n, _ = C.collecter_saison('E2024', True, time.time() + 60, get=faux_get({1, 2}), journal=lambda *_: None)
    assert n == 0 and f.read_bytes() == octets                             # plusieurs passages par jour : aucun commit vide
