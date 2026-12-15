"""1016 : passeurs (et buteurs) de la saison d'après les statistiques des effectifs ESPN."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "foot"))
import equipes_foot as EQ  # noqa: E402


def _joueur(nom, b=None, pd=None, forme="splits"):
    stats = [{"name": "totalGoals", "value": b}] if b is not None else []
    stats += [{"name": "goalAssists", "displayValue": str(pd)}] if pd is not None else []
    st = {"splits": {"categories": [{"name": "offensive", "stats": stats}]}} if forme == "splits" else stats
    return {"displayName": nom, "position": {"abbreviation": "F"}, "jersey": "9", "age": 25, "statistics": st}


def test_stats_saison_formes():
    assert EQ.stats_saison({"splits": {"categories": [{"stats": [{"name": "goalAssists", "value": 4}, {"name": "appearances", "value": 12}]}]}}) == {"pd": 4, "m": 12}
    assert EQ.stats_saison([{"name": "totalGoals", "displayValue": "7"}]) == {"b": 7}
    assert EQ.stats_saison(None) == {} and EQ.stats_saison({"name": "goalAssists", "value": -1}) == {}


def test_effectif_et_classement():
    r = EQ.lire_effectif({"athletes": [_joueur("Alpha", 5, 3), _joueur("Bravo", 2, 6, forme="plat"), _joueur("Charlie")]})
    rows = {x[0]: x for x in r["joueurs"]}
    assert rows["Alpha"][5] == {"b": 5, "pd": 3} and rows["Bravo"][5] == {"b": 2, "pd": 6} and len(rows["Charlie"]) == 5
    doc = {"equipes": {"F1:1": {"div": "F1", "nom": "Club A", "joueurs": r["joueurs"]},
                       "F1:2": {"div": "F1", "nom": "Club B", "joueurs": [["Delta", "A", "10", 30, "", {"pd": 6, "b": 1}]]},
                       "E0:3": {"div": "E0", "nom": "Autre", "joueurs": [["Echo", "A", "7", 22, "", {"pd": 9}]]}}}
    m = EQ.meilleurs_saison(doc, "F1", lambda n: n.upper())
    assert m["passeurs"] == [["Bravo", "CLUB A", 6], ["Delta", "CLUB B", 6], ["Alpha", "CLUB A", 3]]
    assert m["buteurs"][0] == ["Alpha", "CLUB A", 5] and m["equipes"] == 2


def test_document_public_inchange():
    doc = {"equipes": {"F1:1": {"div": "F1", "nom": "Club A", "lu": "2026-12-15", "joueurs": [["Alpha", "A", "9", 25, "FRA", {"pd": 3}]]}}}
    import datetime as dt
    d = EQ.document_equipes(doc, {}, {}, {}, dt.date(2026, 12, 15))
    assert list(d["equipes"].values())[0]["effectif"] == [["Alpha", "A", "9", 25, "FRA"]]   # le document public garde ses 5 colonnes


def test_page_passeurs_officiels():
    s = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
    assert "joueurs_off" in s and "totaux ESPN" in s
