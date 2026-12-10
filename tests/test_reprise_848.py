"""848 (10/12/2026, Lucas : « 1-2 » ; « pour le format de qualification de l'EuroCup, fais la réalité » ; « pour le
Partizan, mets le vrai nom ») : l'actu « dates et horaires » de l'Open d'Australie, le suivi des inscriptions, le format
réel de l'EuroCup 2026-27 (4 groupes de 8, les 4 premiers en huitièmes) et le nom du Partizan dans les posts."""
import json
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
sys.path.insert(0, os.path.join(R, 'basket'))
import actus_gc as AG  # noqa: E402
import pages_seo as PS  # noqa: E402
import previsions as PV  # noqa: E402

H = open(os.path.join(R, 'algo', 'basket.html'), encoding='utf-8').read()
I = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def test_actu_dates_horaires_le_28_decembre():
    g = PS.GRANDS_CHELEMS[0]
    cfg = AG.ACTUS[g['slug']]
    histo = json.load(open(os.path.join(R, 'algo', 'actus', 'ao_histoire.json'), encoding='utf-8'))
    avant = [a['slug'] for a in AG.actus_histoire(g, cfg, histo, '2026-12-27')]
    apres = {a['slug']: a for a in AG.actus_histoire(g, cfg, histo, '2026-12-28')}
    assert 'open-australie-2027-dates-horaires' not in avant and 'open-australie-2027-dates-horaires' in apres
    a = apres['open-australie-2027-dates-horaires']
    fr = PS.rendre_blocs(a['blocs']['fr'], 'fr')
    assert 'du 17 janvier au 31 janvier' in fr and '1 h du matin' in fr and 'Rod Laver Arena' in fr
    for mot in ('cote', 'pari ', 'marché', 'pinnacle'):
        assert mot not in fr.lower() + PS.rendre_blocs(a['blocs']['en'], 'en').lower()
    assert 'top 3 pour tous' in fr                              # le tableau complet reste à Plus


def test_eurocup_2026_quatre_premiers():
    assert PV.lignes_qualif('U', 2026, 8) == [4] and PV.lignes_qualif('U', 2025, 10) == [2, 6]
    assert "if (comp === 'U' && n === 8) return [[4, tx('huitièmes de finale (au meilleur des 3 matchs)'" in H
    assert "if (comp === 'E' && n >= 16) return [[6, tx('playoffs', 'playoffs')], [10, tx('play-in', 'play-in')]];" in H
    assert '${legQualif(comp, g.lignes.length)}' in H


def test_partizan_et_origine():
    assert "[/^PARTIZAN/, 'Partizan Belgrade']" in H
    for page in (H, I):
        assert "localStorage.setItem('gsa_origine',s+':'+l)" in page
    assert "origine: (() => { try { return localStorage.getItem('gsa_origine') || ''; }" in I
    assert "'&origine=' + encodeURIComponent(o)" in I
