"""1017 : un bouton de partage bien visible sous les % de la fiche, et un message qui dit le favori et son %."""
import os

S = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "algo", "index.html"), encoding="utf-8").read()


def test_bouton_et_textes():
    assert 'id="b-partager-haut"' in S and "bPh.onclick = () => partagerMatch(m, bPh)" in S
    assert "partage_pct:(h,a,f,p)" in S and "partage_bon:(h,a,f,p)" in S and S.count("partage_haut:") == 2
    assert "const url = lienMatch(m), titre = textePartage(m);" in S
    i = S.index("function textePartage")
    corps = S[i:S.index("}", S.index("return issueAlgo", i)) + 1]
    assert "Math.max(m.p_home, 1 - m.p_home)" in corps         # le % du favori, jamais celui de l'outsider


def test_compte_seulement_si_abouti():
    i = S.index("async function partagerMatch")
    corps = S[i:i + 900]
    assert corps.count("stat('partage')") == 2 and "AbortError" in corps
