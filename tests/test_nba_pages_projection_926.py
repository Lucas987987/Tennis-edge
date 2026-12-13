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


def test_932_bilan_seulement_apres_30_jours_et_30_cas():
    import datetime as dt
    B = {'depuis': '2026-12-14', 'N': {'points': {'n': 412, 'dedans_pct': 79.4, 'dessous_pct': 51.2},
                                        'rebonds': {'n': 20, 'dedans_pct': 90.0, 'dessous_pct': 40.0}}, 'E': {}}
    assert PN.bilan_visible(B, dt.date(2027, 1, 12)) == {}                                        # 29 jours
    V = PN.bilan_visible(B, dt.date(2027, 1, 13))
    assert set(V) == {'points'}
    p = PN.page_bilan_projections(B, dt.date(2027, 1, 13))
    assert p and '79,4 %' in p and 'Rebonds' not in p.split('<table')[1]
    low = p.lower().split('aucun conseil de pari')[0]                        # le pied de page commun dit « aucun conseil de pari »
    assert not any(w in low for w in ('cote', ' pari ', 'marché', 'odds', 'value'))
    assert PN.page_bilan_projections(B, dt.date(2026, 12, 20)) is None
    PN.BILAN_PROJ.clear(); PN.BILAN_PROJ.update(B)
    l = PN.ligne_bilan_joueur(dt.date(2027, 1, 13))
    assert '79,4 %' in l and '/nba/bilan-projections' in l and PN.ligne_bilan_joueur(dt.date(2026, 12, 20)) == ''
    PN.BILAN_PROJ.clear()
