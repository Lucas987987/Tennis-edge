"""854 : suivre ses équipes et ses joueurs au basket (☆ Suivre) et l'alerte du jour où ils jouent.

Règle : mêmes favoris que le tennis (compte), préfixe « bk: » ; sans compte, l'invitation au compte gratuit ; le
téléphone s'active depuis la page ; le worker envoie (notifs.js : notifsBasket, cron horaire) ; le nom usuel des
équipes est dans les prévisions pour le message."""
import os
import re
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'basket'))
PAGE = open(os.path.join(RACINE, 'algo', 'basket.html'), encoding='utf-8').read()
W = open(os.path.join(RACINE, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
N = open(os.path.join(RACINE, 'workers', 'algo', 'notifs.js'), encoding='utf-8').read()


def test_page():
    bloc = PAGE[PAGE.index('const FAV = {'):PAGE.index("// Réservé à l'administrateur (/compte/api/moi → admin)")]
    assert "const cleEq = (comp, code) => `bk:eq:${comp}:${code}`, cleJ = id => `bk:j:${id}`;" in bloc
    assert "fetch('/compte/api/favoris'" in bloc and "type: 'joueur', cle, actif" in bloc
    assert "fetch('/compte/api/push/cle'" in bloc and "fetch('/compte/api/push'" in bloc and "register('/sw.js')" in bloc
    assert '${LIEN_INSCR}' in bloc                                             # sans compte : le compte gratuit
    assert "favLire(o); if (o && o.admin) { ADMIN = true; }" in PAGE
    assert "favBouton(cleEq(comp, code), nq(x.nom))" in PAGE and "favBouton(cleJ(E.joueur)" in PAGE
    assert "${etoileEq(m, 'dom')}" in PAGE and "${etoileEq(m, 'ext')}" in PAGE
    assert '${tete}${ytEp15()}${puceStats(compJ)}' in PAGE                    # 829 inchangé


def test_worker():
    assert 'notifsBasket(env).catch(() => null)' in W and "import { notifsBasket, notifsBasketMatchs, notifsProjections } from './notifs.js';" in W   # 925 ; 1239 : + notifsBasketMatchs
    assert "export const ETAT_BASKET_R2 = 'notifs/etat_basket.json'" in N and "libre: true" in N[N.index('export async function notifsBasket'):]
    assert re.search(r"if \(h < 9 \|\| h > 14\)", N)


def test_nom_usuel_dans_les_previsions():
    import previsions as P
    assert P.nom_usuel('CRVENA ZVEZDA MERIDIANBET BELGRADE') == 'Crvena Zvezda'
    src = open(os.path.join(RACINE, 'basket', 'previsions.py'), encoding='utf-8').read()
    assert "bloc[c]['usuel'] = nom_usuel(bloc[c]['nom'])" in src
