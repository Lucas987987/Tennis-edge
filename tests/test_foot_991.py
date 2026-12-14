"""991 : codes ESPN dont le tableau au mois est vide (Suisse, Roumanie, Irlande, Finlande) — lus jour par jour, seulement
les jours de match connus de football-data ; un code découvert ainsi est retenu."""
import datetime as dt
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "foot"))
import espn_foot as ES  # noqa: E402


def _ev(i, jour):
    return {"id": str(i), "competitions": [{"date": f"{jour}T18:00Z", "status": {"type": {"state": "post", "completed": True}},
            "competitors": [{"homeAway": "home", "score": "1", "team": {"displayName": "A"}},
                            {"homeAway": "away", "score": "0", "team": {"displayName": "B"}}]}]}


def _get(urls):
    def g(u):
        urls.append(u)
        q = u.split("dates=")[-1]
        if "-" in q:
            return None
        if len(q) == 6:
            return {"events": []}                               # au mois : vide
        return {"events": [_ev(int(q), f"{q[:4]}-{q[4:6]}-{q[6:]}")]}
    return g


def test_mode_jour_par_defaut_seulement_les_jours_connus(monkeypatch):
    monkeypatch.setattr(ES, "MODE_JOUR", set(ES.MODE_JOUR_DEFAUT))
    urls = []
    ES.reinitialiser()
    ev = ES.evenements("sui.1", dt.date(2026, 11, 1), dt.date(2026, 11, 30), _get(urls), jours={"2026-11-08", "2026-11-22"})
    assert sorted(e["id"] for e in ev) == ["20261108", "20261122"] and len(urls) == 2


def test_mois_vide_mais_football_data_a_des_matchs(tmp_path, monkeypatch):
    monkeypatch.setattr(ES, "MODE_JOUR", set(ES.MODE_JOUR_DEFAUT))
    monkeypatch.setattr(ES, "F_FORMATS", str(tmp_path / "f.json"))
    urls = []
    ES.reinitialiser()
    ev = ES.evenements("aut.1", dt.date(2026, 11, 1), dt.date(2026, 11, 30), _get(urls), jours={"2026-11-01", "2026-11-08", "2026-11-15"})
    assert len(ev) == 3 and "aut.1" in ES.MODE_JOUR
    assert json.load(open(tmp_path / "f.json"))["jour"] == ["aut.1"]
    urls.clear()                                               # mois vide sans jours connus : pas de bascule (trêve)
    ES.reinitialiser()
    assert ES.evenements("den.1", dt.date(2026, 1, 1), dt.date(2026, 1, 30), _get(urls), jours=set()) == []
    assert "den.1" not in ES.MODE_JOUR
