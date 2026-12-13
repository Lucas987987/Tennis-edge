"""926 : la projection d'un joueur sur sa page Google NBA, seulement pour un match offert de la version libre."""
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'basket'))
import pages_nba as PN  # noqa: E402

LIBRE = {'matchs': [
    {'id': 'N1', 'statut': 'a_venir', 'debut': '2026-12-15T00:30Z', 'dom': {'nom': 'Boston Celtics'}, 'ext': {'nom': 'Miami Heat'},
     'joueurs': {'dom': [{'id': 'N:123', 's': {'points': [24.3, 15, 34, 1], 'rebonds': [8.1, 4, 13], 'passes': [4.6, 2, 8]}}], 'ext': []}},
    {'id': 'N2', 'statut': 'a_venir', 'debut': '2026-12-15T01:00Z', 'verrou': True, 'joueurs': {'dom': [], 'ext': []}},
    {'id': 'N3', 'statut': 'a_venir', 'debut': '2026-12-17T01:00Z', 'dom': {'nom': 'A'}, 'ext': {'nom': 'B'},
     'joueurs': {'dom': [{'id': 'N:123', 's': {'points': [20.0, 12, 30]}}], 'ext': []}},
    {'id': 'N4', 'statut': 'termine', 'debut': '2026-12-12T01:00Z', 'joueurs': {'dom': [{'id': 'N:9', 's': {'points': [1, 0, 3]}}], 'ext': []}}]}


def test_offertes():
    O = PN.projections_offertes(LIBRE)
    assert set(O) == {'123'} and O['123'][1]['id'] == 'N1'                     # le plus proche ; ni verrou ni terminé
    assert PN.projections_offertes(None) == {} and PN.projections_offertes({}) == {}


def test_bloc():
    PN.PROJ_JOUEURS.clear()
    assert PN.bloc_projection_joueur('123') == ''
    PN.PROJ_JOUEURS.update(PN.projections_offertes(LIBRE))
    b, en = PN.bloc_projection_joueur('123'), PN.bloc_projection_joueur('123', 'en')
    assert 'La projection de l&#x27;algo' in b or "La projection de l'algo" in b
    assert '24,3' in b and '15 – 34' in b and 'Boston Celtics – Miami Heat' in b and '24.3' in en
    for t in (b, en):
        low = t.lower()
        assert '%' not in t and not any(w in low for w in ('cote', 'pari', 'marché', 'odds', 'bet ', 'value'))
    PN.PROJ_JOUEURS.clear()
