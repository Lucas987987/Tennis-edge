"""1010 : un book qui donne plusieurs prix pour la même issue n'est plus lu (le radar a vu « Unibet 2,10 » quand l'appli
affichait 1,83) ; l'heure du dernier changement de prix du book arrive dans le message privé."""
import datetime as dt
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "scripts"))
sys.path.insert(0, os.path.join(R, "simulateur"))
import cotes_basket as CB  # noqa: E402

CONF = {"marche": {"id": 101, "home": 1, "away": 2}, "book": "unibet.fr"}


def _fx(prix_h, prix_a, extra=()):
    L = [{"marketId": 101, "outcomeId": 1, "price": prix_h, "changedAt": 1765780000000},
         {"marketId": 101, "outcomeId": 2, "price": prix_a, "changedAt": 1765781000000}] + list(extra)
    return {"odds": {"unibet.fr": L}}


def test_un_prix_par_issue():
    d = {}
    assert CB.cotes_match(_fx(1.83, 1.78), CONF, d) == (1.83, 1.78)
    assert d["n"] == [1, 1] and d["chg"].startswith("2025-12-15T")


def test_deux_prix_differents_pour_la_meme_issue():
    fx = _fx(1.83, 1.78, [{"marketId": 101, "outcomeId": 1, "price": 2.10}])
    assert CB.cotes_match(fx, CONF) is None
    fx = _fx(1.83, 1.78, [{"marketId": 101, "outcomeId": 1, "price": 1.83}])     # le même prix deux fois : sans ambiguïté
    assert CB.cotes_match(fx, CONF) == (1.83, 1.78)
    fx = _fx(1.83, 1.78, [{"marketId": 101, "outcomeId": 1, "price": 2.10, "mainLine": False}])   # ligne secondaire ignorée
    assert CB.cotes_match(fx, CONF) == (1.83, 1.78)


def test_message_age_du_prix():
    import radar_valeur as RV
    t = dt.datetime(2026, 12, 15, 8, 28)
    s = {"id": "basket|9|home", "sport": "basket", "comp": "euroleague", "tournoi": "EuroLeague", "match": "9",
         "debut": "2026-12-15T17:00:00Z", "issue": "home", "nom": "Maccabi", "contre": "Zalgiris", "book": "unibet.fr",
         "prix": 2.10, "p": 0.5025, "pin": 1.95, "valeur": 0.055, "t": "2026-12-15T08:28:00Z"}
    M = {"9": {"diag": {"unibet.fr": {"chg": "2026-12-14T20:00:00Z", "t": "2026-12-15T08:28:00Z"}}}}
    B = {"figes": 1, "juges": 0, "en_attente": 1, "ecartes": 0, "sports": {}, "temoin": None}
    txt = RV.message([s], B, t, M)
    assert "inchangé depuis 12 h 28" in txt and "vieux prix" in txt
    assert "inchangé" not in (RV.message([s], B, t) or "")
