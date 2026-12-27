"""905 (12/12/2026, audit du site + Lucas : « on doit retrouver tous nos avantages ») — corrections de l'audit :
chiffres de la carte « preuve » écrits dans la page publiée (période comprise), sections internes absentes du code public
(construites pour l'administrateur), cote juste expliquée ; section Plus : les 18 avantages en 5 groupes, le tableau
Gratuit / Plus plié dessous, à jour (« Pourquoi ce % ? », décalages du jour)."""
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'scripts'))
import pre_rendu_preuve as PR  # noqa: E402

I = (R / 'algo/index.html').read_text(encoding='utf-8')
STATIQUE = I[:I.index('<script>\n(function(){')]


def test_preuve_pre_remplie():
    page = '<b id="pv-pct">— %</b><span id="pv-pct-l">vainqueurs trouvés sur … matchs</span><b id="pv-top">— %</b>'
    assert all(x in I for x in (PR.VIDE_PCT, PR.VIDE_TOP, PR.VIDE_L))          # la page publiée a bien ces places
    r = PR.pre_rendre(page, {'depuis': '2026-10-21', 'global': {'n': 2373, 'pct': 68.4}, 'top_confiance': {'haut': {'n': 700, 'pct': 77.1}}})
    assert '68,4 %' in r and '77,1 %' in r and 'sur 2 373 matchs, depuis le 21 oct.' in r
    assert PR.pre_rendre(page, None) == page and PR.pre_rendre(page, {'global': {'n': 10}}) == page
    w = (R / '.github/workflows/pages.yml').read_text(encoding='utf-8')
    assert 'python3 scripts/pre_rendu_preuve.py _site/algo' in w and 'scripts/pre_rendu_preuve.py\n' in w
    import site_leger as SL
    doc = {'matchs': [], 'bilan': {'depuis': '2026-10-21', 'global': {'n': 30, 'pct': 60.0}, 'top_confiance': {'haut': {'n': 30, 'pct': 70.0}}}}
    assert SL.decouper(doc)[0]['bilan_resume']['depuis'] == '2026-10-21'


def test_internes_hors_du_code_public():
    for mot in ('Confiance du jour', 'Journal des changements', 'Pourquoi le favori a perdu', 'class="interne"'):
        assert mot not in STATIQUE, mot
    assert '<div id="internes-haut"></div>' in STATIQUE and '<div id="internes-bas"></div>' in STATIQUE
    assert 'Object.assign(D, INTERNE); poserInternes();' in I and I.count('class="interne" hidden') == 5   # dans le script


def test_cote_juste_expliquee():
    assert '<p class="cj-note">' in I and 'pas la cote d’un opérateur' in I and 'not an operator’s price' in I


def test_plus_18_avantages():
    m = re.search(r'const PLUS_AV = (\[.*?\]);\n', I)
    G = json.loads(m.group(1))
    assert len(G) == 5 and sum(len(g[2]) for g in G) == 18
    assert all(len(it) == 6 and it[1] and it[2] and it[3] and it[4] for g in G for it in g[2])
    ic = json.loads(re.search(r'const PLUS_IC = (\{.*?\});\n', I).group(1))
    assert all(it[0] in ic for g in G for it in g[2])
    txt = json.dumps(G, ensure_ascii=False).lower()
    for mot in ('cote', 'marché', 'pari', 'value', 'odds', 'bet', 'gain'):
        assert not re.search(r'\b' + mot + r'\w{0,2}\b', txt), mot
    assert '<div class="plus-av" id="plus-av"></div>' in I and '<details class="plus-comp-det">' in I
    assert "['« Pourquoi ce % ? » : les raisons de l’algo', false, true], ['« Passe ton ticket à l’algo »', ['1 par jour'], ['100 par jour']]" in I   # 1135 : les décalages, retirés du site au 982, ne sont plus vendus
    assert 'rendAvantages();                                                      // 905' in I


def test_grille_907():
    """907 (Lucas : « comme l'image du post, plus lisible ») : grille de cartes, 2 colonnes puis 4 ; un appui déplie."""
    assert '.pav-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}' in I
    assert '@media (min-width:760px){.pav-grid{grid-template-columns:repeat(4,minmax(0,1fr))}}' in I
    assert '<details class="pav-i"><summary>' in I and 'PLUS_AV_OUVERT' not in I


def test_bilan_sans_sections_internes_908():
    """908 (Lucas : « je n'ai plus rien dans bilan ») : sans les sections internes (visiteur, abonné), leurs fonctions
    sortent sans erreur ; sinon l'erreur coupait le chargement du bas de page (bilan vide)."""
    assert "el = document.getElementById('journal'); if (!el) return;" in I
    assert "if (!document.getElementById('suivi-sous')) return;" in I
    assert "el = document.getElementById('qualite-donnees'); if (!el) return;" in I
    assert "el = document.getElementById('defaites-favoris'); if (!el) return;" in I
