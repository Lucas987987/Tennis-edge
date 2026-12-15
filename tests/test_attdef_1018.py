"""1018 : le nuage « attaque contre défense » de la page basket (mêmes chiffres que le tableau Efficacité)."""
import os
import subprocess

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = open(os.path.join(R, "algo", "basket.html"), encoding="utf-8").read()


def test_branche_et_style():
    assert "${nuageAttDef(comp, A)}" in S and ".nuage{" in S
    i = S.index("function nuageAttDef")
    f = S[i:S.index("function vueAvancees")]
    assert "x.av.off" in f and "x.av.def" in f and "P.length < 4" in f       # rien sous 4 équipes
    for mot in ("cote", "marché", "Pinnacle"):
        assert mot not in f


def test_rendu_node():
    i = S.index("function nuageAttDef")
    f = S[i:S.index("function vueAvancees")]
    eq = {f"E:T{k}": {"nom": f"T{k}", "av": {"off": 108 + k, "def": 125 - k * 1.5, "net": 2.5 * k - 17}, "tendance": 6 if k == 2 else None} for k in range(8)}
    js = ("const tx=(a,b)=>a, esc=x=>String(x), dec=x=>(+x).toFixed(1), nq=x=>x, COMP={E:'EuroLeague'};\n"
          f"const D={{equipes:{__import__('json').dumps(eq)}}};\n{f}\n"
          "const A=Object.entries(D.equipes); const h=nuageAttDef('E',A);"
          "if(!h.includes('<svg')||(h.match(/<circle/g)||[]).length!==8||!h.includes('ng-top')||!h.includes('ng-bas')||!h.includes('T2 ▲'))process.exit(1);"
          "if(nuageAttDef('E',A.slice(0,3))!=='')process.exit(2);")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
