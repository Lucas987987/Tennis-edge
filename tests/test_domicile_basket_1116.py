"""1116 : la fiche basket écrit « à domicile » sous la 1re équipe, sauf sur terrain neutre."""
import pathlib

S = (pathlib.Path(__file__).resolve().parents[1] / 'algo' / 'basket.html').read_text(encoding='utf-8')


def test_domicile_sur_les_deux_fiches():
    assert S.count('${esc(nq(m.dom.nom))}${lieuEq1116(m)}</span>') == 2      # fiche verrouillée et fiche complète
    assert S.count('</span></div>${lieuNeutre1116(m)}') == 2


def test_terrain_neutre():
    assert "m.neutre === true || (m.comp === 'E' && m.tour === 'FF')" in S
