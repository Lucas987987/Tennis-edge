"""1042 (Lucas : « fais 1-2-3-4 ») — 1 : mesurer l'usage de la carte « Son passé à ce prix » et de la courbe de la page
joueur (événements anonymes de l'admin) ; 2 : l'étude 226 relancée sur l'archive complète (workflow) ; sonde 3."""
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]


def lire(*c):
    return (R.joinpath(*c)).read_text(encoding='utf-8')


def test_evenements():
    v = lire('workers', 'algo', 'ventes.js')
    assert "'pdx_vu', 'pdx_cta', 'pdx_joueur'," in v and "pdx_vu: 'carte « Son passé à ce prix » vue (Plus)'" in v
    i = lire('algo', 'index.html')
    assert "stat('pdx_vu'); }" in i and "if (a) stat('pdx_cta');" in i and 'data-pdx-cta' in i
    sys.path.insert(0, str(R / 'scripts'))
    sys.path.insert(0, str(R / 'simulateur'))
    import pages_seo as P
    assert '{e:{pdx_joueur:1},h:1}' in P.PDX_JS and "navigator.sendBeacon('/stats/evt'" in P.PDX_JS


def test_etude_sur_archive():
    y = lire('.github', 'workflows', 'etude_derive_etalonnage_226.yml')
    assert "paths: ['.github/workflows/etude_derive_etalonnage_226.yml']" in y and 'workflow_dispatch' in y
    assert 'python simulateur/etude_derive_etalonnage_226.py /tmp/sackmann .' in y and 'tennis-sackmann-archive.git' in y
    assert 'git add -- simulateur/rapport_derive_etalonnage_226.json' in y and 'journal_changements' not in y.split('Publier')[1]
    assert 'name: Étude - dérive' in y and ': ' not in y.splitlines()[0][len('name: '):]


def test_sonde3_branchee():
    y = lire('.github', 'workflows', 'basket_cotes.yml')
    assert '          - sonde_joueurs3\n' in y
