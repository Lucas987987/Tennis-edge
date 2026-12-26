"""1033 — les tests ne dépendent pas de la date du jour : la bascule d'AllSportsApi en formule gratuite (scripts/
allsports.py, FIN_PRO) est repoussée au loin pendant les tests ; ceux qui la vérifient fixent leur propre date."""
import os

os.environ['ALLSPORTS_FIN_PRO'] = '9999-12-31'

import pytest as _pytest_1125  # noqa: E402


# 1125 (26/12/2026) : le grand tri (scripts/seo_qualite.py, R8) relève les seuils pour Google. Ces tests plus anciens
# vérifient la MÉCANIQUE des pages et des plans sur de toutes petites saisons (1 à 6 matchs) : ils gardent les seuils du
# 17/12/2026. Les seuils eux-mêmes sont vérifiés par test_seo_qualite_1065.py et test_grand_tri_1125.py.
_SEUILS_1065 = {'test_basket_pages_en_777', 'test_basket_nba_pages_806', 'test_basket_pages_766', 'test_basket_seo_775',
                'test_face_a_face_550', 'test_face_complet_1049', 'test_pages_seo'}


@_pytest_1125.fixture(autouse=True)
def _seuils_google_d_avant_1125(request, monkeypatch):
    if request.module.__name__.rsplit('.', 1)[-1] in _SEUILS_1065:
        import seo_qualite as SQ
        for k, v in {'MATCH_FINI_J': 10 ** 6, 'FACE_MIN': 3, 'BASKET_JOUEUR_MIN': 5, 'TENNIS_JOUEUR_GOOGLE': 2}.items():
            monkeypatch.setattr(SQ, k, v)
