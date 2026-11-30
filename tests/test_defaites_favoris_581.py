"""Paquet 581 — pourquoi le favori a perdu : causes mesurées, section interne, absente de la copie publique."""
import datetime as dt
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))

import defaites_favoris as DF  # noqa: E402
import site_leger as SL  # noqa: E402

NOW = dt.datetime(2026, 11, 30, 12, tzinfo=dt.timezone.utc)


def _st(prevu, bas, haut, reel):
    return {'prevu': prevu, 'bas': bas, 'haut': haut, 'reel': reel, 'dans': bas <= reel <= haut}


def _match(p=0.7, gagnant='away', **kw):
    m = {'uid': 'u', 'debut': '2026-11-29T18:00', 'circuit': 'CH', 'tournoi': 'T', 'home': 'Ana Fav', 'away': 'Bob Out',
         'p_affiche': p, 'matchs_joues': [120, 12], 'p_simulation': 0.45, 'fiabilite': {'niveau': 'fragile'},
         'reel': {'gagnant': gagnant, 'score': '6-7 6-4 3-6', 'interrompu': None,
                  'feuille': [{'points_gagnes': 100, 'breaks': 1, 'balles_break_obtenues': 8},
                              {'points_gagnes': 98, 'breaks': 3, 'balles_break_obtenues': 4}]},
         'diagnostic': {'stats': {'gagnes_1re_pct': {'home': _st(70, 60, 80, 55), 'away': _st(60, 50, 70, 75)},
                                  'doubles_fautes': {'home': _st(3, 1, 6, 9), 'away': _st(3, 1, 6, 2)}}}}
    m.update(kw)
    return m


def test_causes_d_une_defaite():
    m = _match()
    pm = DF.pendant_match(m, 'home')
    assert pm['plus_de_points'] == {'favori': 100, 'adversaire': 98}
    assert pm['tie_breaks'] == {'perdus': 1}
    assert pm['balles_break'] == {'favori': [1, 8], 'adversaire': [3, 4]}
    assert {x['stat'] for x in pm['service_favori']} == {'gagnes_1re_pct', 'doubles_fautes'}
    assert [x['stat'] for x in pm['adversaire_haut']] == ['gagnes_1re_pct']
    av = DF.avant_match(m, 'home', 0.7)
    assert av['outsider_peu_documente'] == {'matchs': 12} and 'fiabilite_fragile' in av
    assert av['simulation_contre'] == {'favori': 0.45} and 'stats_contre' not in av and 'annonce_serre' not in av   # 590


def test_abandon_et_rien_d_anormal():
    m = _match(reel={'gagnant': 'away', 'score': '6-2 1-0', 'interrompu': 'abandon_probable', 'feuille': []})
    assert list(DF.pendant_match(m, 'home')) == ['abandon']
    m = _match(reel={'gagnant': 'away', 'score': '4-6 4-6', 'interrompu': None, 'feuille': []}, diagnostic={})
    assert DF.pendant_match(m, 'home') == {'rien_d_anormal': {}}


def test_fatigue_trois_jours_avant():
    import elo as E
    mins = {('2026-11-28', E.cle('Ana Fav')): 150, ('2026-11-27', E.cle('Ana Fav')): 60, ('2026-11-28', E.cle('Bob Out')): 80,
            ('2026-11-29', E.cle('Ana Fav')): 500}                                  # le jour même : pas compté
    assert DF.avant_match(_match(), 'home', 0.7, mins)['fatigue'] == {'favori_min': 210, 'adversaire_min': 80}


def test_analyse_compte_defaites_victoires_et_reperes():
    gagne = _match(uid='v', gagnant='home')
    perdu = _match(uid='d')
    vieux = _match(uid='x', debut='2026-09-01T10:00')                              # hors des 30 jours, compté dans les repères
    egal = _match(uid='e', p_affiche=0.5)
    doc = DF.analyser({'matchs': [gagne, perdu, vieux, egal]}, None, NOW)
    assert doc['resume']['TOUS'] == {'favoris': 2, 'defaites': 1, 'attendues': 0.6}
    assert [m['uid'] for m in doc['matchs']] == ['d'] and doc['matchs'][0]['favori'] == 'Ana Fav'
    assert doc['causes']['tie_breaks'] == 1 and doc['causes_victoires']['tie_breaks'] == 1
    r = doc['reperes_avant_match']['fiabilite_fragile']
    assert r['n'] == 3 and r['gagne_pct'] == 33.3 and r['jugeable'] is False


def test_section_interne_jamais_publique():
    assert 'defaites_favoris' in SL.INTERNES
    doc = {'matchs': [], 'defaites_favoris': {'x': 1}, 'desaccords': {}}
    site, plus = SL.decouper(doc)
    assert 'defaites_favoris' not in site and 'defaites_favoris' not in plus
    assert SL.interne(doc)['defaites_favoris'] == {'x': 1}
    assert 'defaites_favoris' not in SL.libre(doc, NOW)                           # copie publique du dépôt


def test_page_section_reservee_a_l_administrateur():
    h = open(os.path.join(ICI, '..', 'algo', 'index.html'), encoding='utf-8').read()
    assert '<section aria-labelledby="df-h" class="interne" hidden>' in h
    assert 'rendDefaites(); };' in h and 'D.defaites_favoris' in h
    src = open(os.path.join(ICI, '..', 'simulateur', 'defaites_favoris.py'), encoding='utf-8').read().lower()
    for mot in ('pinnacle', 'odds', 'book', 'closing', 'kalshi'):
        assert mot not in src
