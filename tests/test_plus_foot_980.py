"""980 : Plus parle du foot (offre, e-mails, lettre du lundi) ; les décalages du foot sur l'accueil ; brouillon X du
décalage foot offert."""
import datetime as dt
import os
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "foot"))
IDX = (R / "algo/index.html").read_text(encoding="utf-8")
CPT = (R / "workers/algo/comptes.js").read_text(encoding="utf-8")
VTE = (R / "workers/algo/ventes.js").read_text(encoding="utf-8")
HEB = (R / "workers/algo/hebdo.js").read_text(encoding="utf-8")


def test_plus_parle_du_foot():
    assert '"Cinq sports"' in IDX and "foot (Ligue des champions, Ligue Europa, Conference League" in IDX
    assert "export const PLUS_FOOT" in CPT and CPT.count("PLUS_FOOT.fr") == 2 and CPT.count("PLUS_FOOT.en") == 2
    assert "PLUS_FOOT.fr" in HEB and "PLUS_FOOT.en" in HEB
    assert "et au foot (Coupes d’Europe et 7 championnats)." in VTE and "'⚽ Le foot : Ligue des champions" in VTE
    assert "au tennis, au basket et au foot" in CPT and "comme au basket" not in CPT


def test_accueil_decalages_foot():
    assert "fetch('/foot/decalages.json'" in IDX and "h += dcFoot(fr);" in IDX and 'href="/foot#decalages"' in IDX
    assert "const DCF_PUBLIC = false;" in IDX and "if (DCF_PUBLIC) fetch('/foot/decalages.json'" in IDX   # 981 : retiré
    import post_foot as PF
    assert PF.DECALAGE_X is False and "décalages du jour" not in IDX.split('"Cinq sports"')[1][:400]
    assert "'dc_foot'" in VTE


def test_brouillon_decalage_foot():
    import post_foot as PF
    m = dt.datetime(2026, 12, 15, 9, 0, tzinfo=dt.timezone.utc)
    e = {"equipe": "Lens", "dom": "Lens", "ext": "Lyon", "comp": "Ligue 1", "debut": "2026-12-15T19:45Z", "type": "lieu",
         "q": "favori|dom", "n": 41, "reel": 71.2, "ann": 52.4, "sens": "+"}
    t = PF.post_decalage({"offert": e}, m)
    assert "Lens, favori à domicile, gagne 71 % de ses matchs. La cote n'en annonce que 52 %. 41 matchs." in t
    assert "Aujourd'hui, 20 h 45 : Lens – Lyon (Ligue 1)" in t and "gamesetalgo.com/foot?source=x#decalages" in t
    assert PF.post_decalage({"offert": e}, m + dt.timedelta(hours=12)) is None          # commencé
    assert "fait match nul dans 40 % de ses matchs à l’extérieur" in PF.phrase_decalage(dict(e, type="nul", q="ext", reel=40))
    assert PF.phrase_decalage(dict(e, type="tr", q="50–60")).startswith("Lens, donnée entre 50 et 60 % de chances de gagner")
    assert PF.phrase_decalage(dict(e, type="plus25", q="")).startswith("Plus de 2,5 buts dans 71 % des matchs de Lens")
