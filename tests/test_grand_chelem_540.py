"""540 : page Grand Chelem (Open d'Australie 2027) — en ligne 60 jours avant, jamais de % pour un match à venir."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as PS  # noqa: E402


def test_dates_verifiees_et_ouverture():
    g = PS.GRANDS_CHELEMS[0]
    assert (g['qualifs'], g['debut'], g['fin']) == ('2027-01-11', '2027-01-17', '2027-01-31')
    assert PS.grands_chelems_ouverts('2026-11-11') == [] and PS.grands_chelems_ouverts('2026-11-12') == [g]


def test_page_sans_pourcentage_a_venir():
    S = PS.Site([])
    S.a_venir = [{'uid': '2027-01-18_aa_bb', 'home': 'A A', 'away': 'B B', 'tournoi': 'Australian Open', 'circuit': 'ATP',
                  'debut': '2027-01-18T00:00', 'p_home': 0.71}]
    h = PS.page_grand_chelem(PS.GRANDS_CHELEMS[0], S, 'fr', '2027-01-18')
    assert 'A A – B B' in h and '71' not in h and 'compte=inscription' in h and 'data-partage' in h
    assert '/grand-chelem/open-australie-2027' in h and "Open d'Australie 2027" in h.replace('&#x27;', "'")
    avant = PS.page_grand_chelem(PS.GRANDS_CHELEMS[0], PS.Site([]), 'en', '2026-12-01')
    assert 'starts in 41 days' in avant


def test_lien_sur_l_accueil_et_route():
    i = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    assert 'id="gc-lien" hidden' in i and "d >= '2026-11-28' && d <= '2027-02-07'" in i
    w = open(os.path.join(R, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    assert 'grand-chelem\\/[a-z0-9-]{3,80}' in w
