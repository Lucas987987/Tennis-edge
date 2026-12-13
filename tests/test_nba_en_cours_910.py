"""910 (12/12/2026, Lucas : « je n'ai pas le match en direct ») — un match NBA commencé, ni « à venir » ni « joué »
pour la collecte, reste affiché (depuis le document déjà publié, % figé) 6 h au plus : le direct le retrouve."""
import datetime as dt
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'basket'))
import previsions_nba as PN  # noqa: E402

UTC = dt.timezone.utc


def test_garder_en_cours():
    maint = dt.datetime(2026, 12, 12, 22, 54, tzinfo=UTC)
    ancien = {'matchs': [
        {'id': 'N2026_401910090', 'statut': 'a_venir', 'debut': '2026-12-12T22:00Z', 'p_dom': 74.0},   # en cours : gardé
        {'id': 'N2026_1', 'statut': 'a_venir', 'debut': '2026-12-12T12:00Z', 'p_dom': 60.0},          # plus de 6 h : non
        {'id': 'N2026_2', 'statut': 'a_venir', 'debut': '2026-12-13T01:00Z', 'p_dom': 55.0},          # à venir : déjà là
        {'id': 'N2026_3', 'statut': 'termine', 'debut': '2026-12-12T20:00Z', 'p_dom': 50.0}]}         # joué : non
    doc = {'matchs': [{'id': 'N2026_2', 'statut': 'a_venir', 'debut': '2026-12-13T01:00Z', 'p_dom': 56.0}]}
    assert PN.garder_en_cours(doc, ancien, maint) == 1
    assert [m['id'] for m in doc['matchs']] == ['N2026_401910090', 'N2026_2']
    assert doc['matchs'][0]['p_dom'] == 74.0 and doc['matchs'][1]['p_dom'] == 56.0       # rien n'est recalculé ni écrasé
    assert PN.garder_en_cours(doc, ancien, maint) == 0                                    # pas de doublon
    assert PN.garder_en_cours({'matchs': []}, {}, maint) == 0


def test_branche_dans_main():
    s = (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')
    assert "g_ = garder_en_cours(doc, F.lire_json(r2, cle, loc[cle]), maintenant)" in s
    assert s.index('garder_en_cours(doc, F.lire_json') < s.index('suivi = suivre(doc,')
