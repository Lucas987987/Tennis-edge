"""1243 : « Derniers matchs contre ce style » plus large (15 / 8), avec niveau, tour, classement à la date et cote juste."""
import datetime as dt
import json
import os
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'simulateur'))
import styles_descriptifs as SD  # noqa: E402
import feuilles as FE  # noqa: E402
import donnees  # noqa: E402


def test_niveau_et_tour():
    assert SD.niveau({'niveau': 'G'}) == 'GC' and SD.niveau({'gc': True, 'circuit': 'ATP'}) == 'GC'
    assert SD.niveau({'circuit': 'CH', 'tournoi': 'Bergame'}) == 'CH' and SD.niveau({'niveau': 'M', 'circuit': 'ATP'}) == '1000'
    assert SD.niveau({'circuit': 'ATP', 'tournoi': 'ATP 250 Chengdu'}) == '250' and SD.niveau({'circuit': 'WTA', 'tournoi': 'Linz'}) == 'WTA'
    assert FE.code_tour('Quarterfinals') == 'QF' and FE.code_tour('Round of 32') == 'R32' and FE.code_tour('') == '' and FE.code_tour('bizarre') == ''


def test_rang_a_la_date(tmp_path):
    d = tmp_path / 'feuilles' / 'classements'
    d.mkdir(parents=True)
    (d / '2026-12-01.json').write_text(json.dumps({'ATP': {SD.E.cle('Jean Dupont'): [47, 900, 'Jean Dupont']}, 'WTA': {}}))
    assert SD.charger_classements(str(tmp_path)) == 1
    assert SD.rang_a(dt.date(2026, 12, 5), 'Jean Dupont', 'CH') == 47          # le relevé d'avant, à moins de 8 jours
    assert SD.rang_a(dt.date(2026, 12, 20), 'Jean Dupont', 'ATP') is None       # trop ancien
    assert SD.rang_a(dt.date(2026, 11, 30), 'Jean Dupont', 'ATP') is None       # jamais un relevé d'après
    assert SD.rang_a(dt.date(2026, 12, 5), 'Jean Dupont', 'WTA') is None
    m = {'date': dt.date(2026, 12, 5), 'sets': [(6, 4), (6, 4)], 'surface': 'Hard', 'tournoi': 'Bergame', 'circuit': 'CH', 'tour_code': 'R16'}
    ev = SD._evenement(m, 'a', 'b', 'Jean Dupont', True, 'x', 0.7)
    assert ev['niveau'] == 'CH' and ev['tour'] == 'R16' and ev['rang'] == 47 and ev['attendu_pct'] == 70.0
    SD.CLASSEMENTS.clear()
    assert 'rang' not in SD._evenement(m, 'a', 'b', 'Jean Dupont', True, 'x')


def test_echantillon_plus_large():
    ligne = {'n': 30, 'v': 20, 'derniers': [{'i': i} for i in range(30)], 'stats_n': 0, 'sommes': {k: 0 for k in SD.SOMMES_STATS}}
    assert [x['i'] for x in SD.resume(ligne)['derniers']] == list(range(29, 14, -1))      # les 15 plus récents d'abord
    assert len(SD.resume(ligne, None, SD.N_DERNIERS_SURFACE)['derniers']) == 8
    assert 'tour_code' in open(R / 'simulateur' / 'donnees.py', encoding='utf-8').read()


def test_page():
    s = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    f = s[s.index('function rendDerniersStyle('):s.index("// 22/11/2026 (paquet 356")]
    assert 'i >= 8' in f and 'data-sm43="1"' in f and 'r.rang' in f and 'r.niveau' in f and 'TOUR[r.tour]' in f
    # 1244 : notre mise en page (bilan réel contre attendu, frise, exploits / contre-perfs, jauge de la chance d'avant-match)
    assert 'victoires attendues' in f and 'sm44-frise' in f and "'exploit'" in f and "'contre'" in f and 'sm44-j' in f
    assert 'p < 40' in f and 'p > 60' in f
    assert 'onclick="' not in s and '.sm44-l li[hidden]{display:none}' in s and "closest('[data-sm43]')" in s
    assert not __import__('re').search(r'(?i)bookmaker|pinnacle|marché', f)
