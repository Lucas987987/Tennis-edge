"""973 : menu et carte d'accueil avec tous les championnats ; molette plus/moins de buts ; note de fiabilité lisible en clair."""
import pathlib
import re
import subprocess

R = pathlib.Path(__file__).resolve().parents[1]
IDX = (R / "algo/index.html").read_text(encoding="utf-8")
FOOT = (R / "algo/foot.html").read_text(encoding="utf-8")


def test_menu_tous_les_championnats():
    assert "⚽ Foot · Ligue 1, Premier League</a>" not in IDX
    assert 'data-t="mn_foot">⚽ Foot · championnats et Coupes d’Europe</a>' in IDX
    assert "mn_foot:'⚽ Football · leagues and European cups'" in IDX
    assert 'data-t="mn_basket">🏀 Basket · EuroLeague, EuroCup, NBA</a>' in IDX
    assert "et 5 autres championnats" not in IDX and "and 5 more leagues" not in IDX
    for c in ("Liga", "Serie A", "Bundesliga", "Ligue 2", "Championship"):
        assert IDX.count(c) >= 2


def test_molette():
    assert "if (m.buts && m.rho != null) d += molette(m);" in FOOT
    assert 'type="range" min="0" max="5"' in FOOT
    assert "'plus' + x + '.5'" in FOOT and "1 - v.p" in FOOT
    assert "html[data-theme=\"light\"] .fiab.h{color:#fff}" in FOOT


def test_molette_calcul_node(tmp_path):
    js = [j for j in re.findall(r"<script(?:[^>]*)>(.*?)</script>", FOOT, re.S) if "function moletteVal" in j][0]
    a = js.index("function grille(")
    b = js.index("function demande(")
    c = js.index("function moletteVal(")
    d = js.index("function moletteHtml(")
    code = ("const tx=(f,e)=>f;\n" + js[a:b] + js[c:d] +
            "const m={buts:[1.04,1.2],rho:-0.05,p:{'plus3.5':0.19}};"
            "const v3=moletteVal(m,3),v2=moletteVal(m,2),v0=moletteVal(m,0),v5=moletteVal(m,5);"
            "if(!(v3.juge&&v3.p===0.19))throw 'publie';"
            "if(v2.juge||!(v2.p>0.3&&v2.p<0.5))throw 'grille '+v2.p;"
            "if(!(v0.p>v2.p&&v2.p>v5.p&&v5.p>0))throw 'ordre';console.log('ok');")
    f = tmp_path / "m.js"
    f.write_text(code, encoding="utf-8")
    assert subprocess.run(["node", str(f)], capture_output=True, text=True).stdout.strip() == "ok"


def test_cartes_bas_sans_chevauchement():
    assert ".cartes-bas .hero-carte{min-width:0;overflow:hidden}" in IDX
    assert "@media (max-width:440px){.cartes-bas .hero-cartes{gap:6px}" in IDX
