"""992 : la barre du bas de la page foot prend autant de colonnes que de boutons (5 depuis « Classements ») : plus de trou."""
import pathlib
import re

F = (pathlib.Path(__file__).resolve().parents[1] / "algo/foot.html").read_text(encoding="utf-8")


def test_une_seule_ligne():
    css = re.search(r"\.nav-bas\{[^}]*\}", F).group(0)
    assert "grid-auto-flow:column" in css and "repeat(4,1fr)" not in css and "repeat(5,1fr)" not in css
    nav = F.split('<nav class="nav-bas"')[1].split("</nav>")[0]
    nav = re.sub(r"<!--.*?-->", "", nav, flags=re.S)
    assert len(re.findall(r"<(?:button|a)\b", nav)) == 5


def test_994_coupe_choisie_en_surbrillance():
    assert ".coupe-c.actif{" in F and ".coupe-c.cl{" not in F
    assert "const actif = ORDRE_COUPES.includes(E.comp) ? E.comp === k : k === 'CL';" in F
