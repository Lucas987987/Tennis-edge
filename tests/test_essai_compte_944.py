"""944 : l'offre du compte gratuit (3 jours d'accès Plus à la confirmation de l'adresse, sans carte ni abonnement à activer)
dite partout où un visiteur sans compte rencontre un verrou."""
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
lire = lambda p: (R / p).read_text(encoding='utf-8')   # noqa: E731


def test_page_basket():
    B = lire('algo/basket.html')
    assert 'function bandeauEssai()' in B and '${bandeauEssai()}${carteTuto()}' in B and '${puceStats(compJ)}${bandeauEssai()}${vedette}' in B
    assert "if (!LIBRE() || (FAV && FAV.connecte)) return '';" in B and "localStorage.setItem('gsa_essai_ferme'" in B
    assert "Compte gratuit : 3 jours d'accès Plus offerts" in B and 'Sans carte bancaire, sans abonnement à activer' in B
    assert "3 jours offerts avec un compte gratuit" in B


def test_textes_partout():
    for p in ('algo/arena.html', 'algo/badminton.html', 'algo/tennis-de-table.html', 'algo/plus-ou-moins.html', 'algo/algo-smash.html',
              'scripts/pages_seo.py', 'basket/pages_basket.py', 'basket/nba/pages_nba.py', 'algo/index.html'):
        t = lire(p)
        assert re.search(r"3 jours d\\?.accès Plus offerts", t) and re.search(r'3 days (of Plus access|free)', t), p
        assert 'abonnement à activer' in t, p


def test_brouillons_x():
    import post_offerts as PO
    t = PO.brouillon_x('Titre\n\nLien : https://gamesetalgo.com/basket', 'Q ?')
    assert t.endswith(PO.ESSAI_X) and not PO.mots_interdits(PO.ESSAI_X)
    assert PO.brouillon_x('Sans lien', None) == 'Sans lien'


def test_le_mecanisme_existe():
    C = lire('workers/algo/comptes.js')
    T = lire('workers/algo/wrangler.toml')
    assert 'const essai = deja ? false : offrirEssai(u, joursEssai(env));' in C and 'ESSAI_JOURS = "3"' in T   # 1010
