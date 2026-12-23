"""1115 : un bouton « Partager » sous chaque match offert de l'accueil ; le paquet passe sans parts/ (sparse-checkout)."""
import pathlib

S = (pathlib.Path(__file__).resolve().parents[1] / 'algo' / 'index.html').read_text(encoding='utf-8')


def test_partage_des_trois_sports():
    assert "'t:' + m.uid, i ? null : ojScenario(m))" in S and "ojPartage('f:' + m.id" in S and "ojPartage('b:' + m.id" in S
    assert 'data-oj-p=' in S and "closest('[data-oj-p]')" in S and "+ '&source=partage'" in S


def test_un_seul_partage_compte_s_il_aboutit():
    i = S.index('async function partagerLien')
    assert S[i:i + 700].count("stat('partage')") == 2 and 'return partagerLien(titre, url, b);' in S
