"""894 (12/12/2026, Lucas : « 1-2-3-4-5 ») :
1. NBA : l'heure (Paris) du rapport des blessures utilisé par le % (rapport_pct), affichée sous le % d'un match à
   venir ; les heures de début à venir écrites au coffre privé (prive/nba/debuts.json) pour le passage d'avant-match
   du worker (workers/algo/test_nba_avant_match_894.mjs).
2. NBA : juillet 2021 (jusqu'au 22) n'est plus sauté par la collecte : la finale 2020-21 MIL-PHX y manquait."""
import datetime as dt
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import collecte_nba as C  # noqa: E402
import previsions_nba as PN  # noqa: E402


def test_heure_rapport():
    assert PN.heure_rapport_paris('2026-12-12', 17 * 60 + 30) == '23:30'      # hiver : New York + 6 h
    assert PN.heure_rapport_paris('2026-03-10', 18 * 60) == '23:00'           # heure d'été aux États-Unis seulement : + 5 h
    assert PN.heure_rapport_paris('x', 10) is None and PN.heure_rapport_paris('2026-12-12', None) is None


def test_debuts():
    doc = {'matchs': [{'statut': 'a_venir', 'debut': '2026-12-13T00:30Z'}, {'statut': 'a_venir', 'debut': '2026-12-13T00:30Z'},
                      {'statut': 'a_venir', 'debut': '2026-12-12T00:30Z'}, {'statut': 'termine', 'debut': '2026-12-13T03:00Z'},
                      {'statut': 'a_venir', 'debut': '2026-12-13T03:00Z'}]}
    assert PN.debuts_a_venir(doc, '2026-12-12T12:00Z') == ['2026-12-13T00:30Z', '2026-12-13T03:00Z']
    assert PN.CLE_DEBUTS.startswith('prive/')


def test_rapport_pct_retire_si_verrou():
    s = (R / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')
    assert "('absents', 'incertains', 'rapport', 'avec_absences', 'rapport_pct')" in s
    h = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
    assert 'rapportPct894(m)' in h and "m.comp !== 'N' || m.statut !== 'a_venir' || m.verrou" in h


def test_juillet_2021():
    J = C.jours_a_parcourir(dt.date(2021, 8, 30), [], depuis=dt.date(2021, 6, 25))
    assert dt.date(2021, 7, 6) in J and dt.date(2021, 7, 20) in J and dt.date(2021, 7, 22) in J
    assert dt.date(2021, 7, 23) not in J and dt.date(2021, 8, 1) not in J
    J2 = C.jours_a_parcourir(dt.date(2022, 8, 30), [], depuis=dt.date(2022, 6, 25))
    assert dt.date(2022, 7, 6) not in J2
