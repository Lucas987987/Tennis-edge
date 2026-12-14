"""982 : rejeu historique des décalages du tennis — seulement les données d'avant, agrégats sans nom ni prix."""
import gzip
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "scripts"))
import rejeu_decalages_tennis as RJ  # noqa: E402


def test_regle_et_rejeu(tmp_path):
    src = (R / "scripts" / "rejeu_decalages_tennis.py").read_text(encoding="utf-8")
    assert src.index("RÈGLE ÉCRITE AVANT TOUT CALCUL") < src.index("def rejouer")
    f = tmp_path / "td.csv.gz"
    lignes = ["date,circuit,vainqueur,perdant,psw,psl,tournoi,surface"]
    for i in range(60):                                    # « Fort A. » gagne tout à 1,40 de 2010 à 2014 : décalage « plus »
        lignes.append(f"201{i // 12}-0{1 + i % 9}-{10 + i % 18:02d},ATP,Fort A.,Adv{i} B.,1.40,3.00,Open,Hard")
    lignes.append("2015-03-01,ATP,Adv99 B.,Fort A.,3.00,1.40,Open,Hard")         # jugé : il perd
    with gzip.open(f, "wt", encoding="utf-8") as g:
        g.write("\n".join(lignes) + "\n")
    M = RJ.lire(str(f))
    out = RJ.rejouer(M)
    assert out["matchs"] == 1 and out["sens"]["+"]["n"] >= 1 and out["sens"]["+"]["reel"] == 0.0
    t = json.dumps(out, ensure_ascii=False)
    assert "Fort A." not in t and "Adv" not in t and "psw" not in t and "3.00" not in t
