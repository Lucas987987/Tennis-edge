"""Paquet 1105 (21/12/2026, Lucas : « Creuse ces pistes ») — foot : l'archive SANS FUITE des données de match
(foot/archive_donnees_match_foot.py), le rattrapage de l'historique des compositions (foot/rattrapage_compositions_foot.py),
la « force de l'équipe alignée » (foot/force_alignee_foot.py) et son étude (foot/etude_compositions_foot.py).

Tout est isolé : réponses ESPN et du second fournisseur FABRIQUÉES ici, coffre de fichiers dans tmp_path, foot/brut
remplacé par un dossier temporaire, aucune lecture réseau, aucun fichier du dépôt écrit, aucune pause réelle."""
import datetime as dt
import json
import os
import re
import sys

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))
sys.path.insert(0, os.path.join(R, "scripts"))

import absents_foot as AB  # noqa: E402
import archive_donnees_match_foot as AR  # noqa: E402
import collecte_foot as CO  # noqa: E402
import equipes_foot as EQ  # noqa: E402
import espn_foot as ES  # noqa: E402
import etude_compositions_foot as ET  # noqa: E402
import force_alignee_foot as FA  # noqa: E402
import rattrapage_compositions_foot as RA  # noqa: E402

UTC = dt.timezone.utc
NOMS_SECRETS = ("Joueur", "Gardien", "Remplacant", "Absent Secret", "Equipe Rouge", "Equipe Bleue")


# ------------------------------------------------------------------ fabriques
def _onze(prefixe, ids=True, n=11, banc=3, entres=()):
    L = [{"starter": True, "jersey": str(i + 1), "formationPlace": str(i + 1), "position": {"abbreviation": "M"},
          "athlete": {"displayName": f"{prefixe} {i}", **({"id": str(1000 * len(prefixe) + i)} if ids else {})}}
         for i in range(n)]
    L += [{"starter": False, "jersey": str(20 + i), "subbedIn": i in entres,
           "athlete": {"displayName": f"Remplacant {prefixe} {i}", **({"id": str(9000 + 100 * len(prefixe) + i)} if ids else {})}}
          for i in range(banc)]
    return L


def _resume(fini=True, dom="Joueur Rouge", ext="Joueur Bleu", n_dom=11, stats=True, xg=False):
    st = [{"name": "totalShots", "displayValue": "14"}, {"name": "shotsOnTarget", "displayValue": "5"},
          {"name": "possessionPct", "displayValue": "55.5"}]
    if xg:
        st.append({"name": "expectedGoals", "displayValue": "1.73"})
    st2 = [{"name": "totalShots", "displayValue": "7"}, {"name": "shotsOnTarget", "displayValue": "2"},
           {"name": "possessionPct", "displayValue": "44.5"}] + ([{"name": "expectedGoals", "displayValue": "0.61"}] if xg else [])
    return {"header": {"competitions": [{"status": {"type": {"completed": fini}},
                                          "competitors": [{"homeAway": "home", "id": "1", "team": {"id": "1"}},
                                                          {"homeAway": "away", "id": "2", "team": {"id": "2"}}]}]},
            "rosters": [{"homeAway": "home", "formation": "4-3-3", "team": {"id": "1"}, "roster": _onze(dom, n=n_dom)},
                        {"homeAway": "away", "formation": "4-2-3-1", "team": {"id": "2"}, "roster": _onze(ext)}],
            "boxscore": {"teams": ([{"team": {"id": "1"}, "homeAway": "home", "statistics": st},
                                    {"team": {"id": "2"}, "homeAway": "away", "statistics": st2}] if stats else [])}}


def _lineups_f(confirme=False):
    joueurs = lambda p: [{"player": {"name": f"{p} {i}", "id": 50 + i, "position": "M"}, "shirtNumber": i + 1,  # noqa: E731
                          "substitute": i >= 11} for i in range(14)]
    return {"confirmed": confirme, "home": {"formation": "4-4-2", "players": joueurs("Joueur Rouge"),
                                            "missingPlayers": [{"player": {"name": "Absent Secret"}, "type": "missing"}]},
            "away": {"formation": "3-5-2", "players": joueurs("Joueur Bleu")}}


@pytest.fixture()
def coffre(tmp_path):
    return AR.CoffreLocal(str(tmp_path / "coffre"))


# ------------------------------------------------------------------ 1. horodatage (H1-H3)
def test_horodatage_lue_a_strictement_avant_le_coup_d_envoi():
    ko = "2026-12-21T15:00Z"
    assert AR.utilisable({"lue_a": "2026-12-21T14:59Z"}, ko)
    assert not AR.utilisable({"lue_a": "2026-12-21T15:00Z"}, ko)          # au coup d'envoi : trop tard
    assert not AR.utilisable({"lue_a": "2026-12-21T16:00Z"}, ko)
    assert not AR.utilisable({"lue_a": ""}, ko) and not AR.utilisable({"lue_a": "x"}, ko) and not AR.utilisable({}, ko)
    assert not AR.utilisable({"lue_a": "2026-12-21T14:00Z"}, "") and not AR.utilisable(None, ko)
    # H1 : arrondi VERS LE HAUT ; foot/brut : heure du passage + 10 min
    assert AR.iso_haut(dt.datetime(2026, 12, 21, 14, 59, 1, tzinfo=UTC)) == "2026-12-21T15:00Z"
    assert AR.iso_haut(dt.datetime(2026, 12, 21, 14, 59, 0, tzinfo=UTC)) == "2026-12-21T14:59Z"
    assert AR.lue_brut("2026-12-21T14:41Z") == "2026-12-21T14:51Z"
    assert not AR.utilisable({"lue_a": AR.lue_brut("2026-12-21T14:55Z")}, ko)   # passage à 14:55 : peut-être lu après 15:00
    # H2 : le plus tôt des horaires connus
    assert AR.plus_tot("2026-12-21T15:00Z", "2026-12-21T14:30:00+00:00", "", None, "x") == "2026-12-21T14:30Z"


def test_statut_des_compositions():
    c = AR.lire_compos_espn(_resume())
    ko = "2026-12-21T15:00Z"
    assert AR.statut_compo({"lue_a": "2026-12-21T14:10Z", "src": "espn", **c}, ko) == "officielle"
    assert AR.statut_compo({"lue_a": "2026-12-21T15:10Z", "src": "espn", **c}, ko) == "apres_coup"
    assert AR.statut_compo({"lue_a": "2026-12-21T14:10Z", "src": "espn_hist", **c}, ko) == "apres_coup"
    assert AR.statut_compo({"lue_a": "2026-12-21T09:10Z", "src": "f", "confirme": False, **c}, ko) == "probable"
    assert AR.statut_compo({"lue_a": "2026-12-21T14:20Z", "src": "f", "confirme": True, **c}, ko) == "officielle"
    assert AR.statut_compo({"lue_a": "2026-12-21T14:20Z", "src": "espn"}, ko) == "incomplete"


def test_fusion_idempotente_et_lecture_la_plus_tot():
    c = AR.lire_compos_espn(_resume())
    a = {"div": "F1", "dom": "Equipe Rouge", "ext": "Equipe Bleue", "coup_envoi": "2026-12-21T15:00Z",
         "compos": [{"lue_a": "2026-12-21T15:20Z", "src": "espn", **c}]}
    b = {"coup_envoi": "2026-12-21T14:55Z", "compos": [{"lue_a": "2026-12-21T14:58Z", "src": "espn", **c}]}
    m = AR.fusionner(a, b)
    assert m["coup_envoi"] == "2026-12-21T14:55Z"                          # H2
    assert len(m["compos"]) == 1 and m["compos"][0]["lue_a"] == "2026-12-21T14:58Z"   # même contenu : la plus tôt
    assert m["compos"][0]["statut"] == "apres_coup"                        # 14:58 ≥ 14:55 : pas officielle
    assert AR.fusionner(m, m) == m and AR.fusionner(m, {}) == m
    # la copie de foot/brut (sans identifiants) disparaît derrière une lecture ESPN exacte plus tôt ; gardée si elle est antérieure
    sans_id = {k: {**v, "onze": [["", *x[1:]] for x in v["onze"]]} for k, v in c.items()}
    m2 = AR.fusionner(m, {"compos": [{"lue_a": "2026-12-21T15:08Z", "src": "espn_brut", **sans_id}]})
    assert [r["src"] for r in m2["compos"]] == ["espn"]
    m3 = AR.fusionner(m, {"compos": [{"lue_a": "2026-12-21T14:40Z", "src": "espn_brut", **sans_id}]})
    assert [r["src"] for r in m3["compos"]] == ["espn_brut", "espn"] and m3["compos"][0]["statut"] == "officielle"
    # au plus MAX_RELEVES relevés : le premier et les plus récents
    beaucoup = {"coup_envoi": "2026-12-21T15:00Z", "absents": [{"lue_a": f"2026-12-21T{h:02d}:00Z", "src": "f", "connu": True,
                                                                "dom": [[f"A{h}", "absent", "", "", ""]]} for h in range(15)]}
    L = AR.fusionner(None, beaucoup)["absents"]
    assert len(L) == AR.MAX_RELEVES and L[0]["lue_a"] == "2026-12-21T00:00Z" and L[-1]["lue_a"] == "2026-12-21T14:00Z"


# ------------------------------------------------------------------ 2. statistiques d'après match (H5)
def test_stats_jamais_pour_le_match_lui_meme():
    st = {"xg": [1.2, 0.4], "tirs": [12, 6]}
    m = AR.fusionner(None, {"div": "F1", "dom": "Equipe Rouge", "ext": "Equipe Bleue", "coup_envoi": "2026-12-21T15:00Z",
                            "stats": [{"lue_a": "2026-12-21T15:30Z", "src": "f", "st": st},          # pendant le match : écarté
                                      {"lue_a": "2026-12-21T18:00Z", "src": "f", "st": st, "x": 1}]})
    assert [r["lue_a"] for r in m["stats"]] == ["2026-12-21T18:00Z"] and m["stats"][0]["apres_match"] is True
    assert set(AR.avant_match(m)) == {"absents", "compo"}                  # jamais de statistiques avant le match
    autre = AR.fusionner(None, {"div": "F1", "dom": "Equipe Bleue", "ext": "Equipe Rouge", "coup_envoi": "2026-12-28T15:00Z",
                                "stats": [{"lue_a": "2026-12-28T18:00Z", "src": "f", "st": {"xg": [2.0, 1.0]}}]})
    matchs = {"a": m, "b": autre}
    assert AR.stats_anterieures(matchs, "Equipe Rouge", "2026-12-21T15:00Z") == []                 # le match lui-même : non
    assert AR.stats_anterieures(matchs, "Equipe Rouge", "2026-12-21T17:00Z") == []                 # lues après : non
    r = AR.stats_anterieures(matchs, "Equipe Rouge", "2026-12-27T20:00Z")
    assert r == [["2026-12-21T15:00Z", "dom", st]]
    assert [x[1] for x in AR.stats_anterieures(matchs, "Equipe Rouge", "2027-01-05T20:00Z")] == ["dom", "ext"]


def test_avant_match_prefere_l_officielle_utilisable():
    c = AR.lire_compos_espn(_resume())
    cf = AR.lire_compos_fournisseur(_lineups_f(False))
    m = AR.fusionner(None, {"div": "F1", "dom": "Equipe Rouge", "ext": "Equipe Bleue", "coup_envoi": "2026-12-21T15:00Z",
                            "compos": [{"lue_a": "2026-12-21T09:00Z", "src": "f", **cf},
                                       {"lue_a": "2026-12-21T14:10Z", "src": "espn", **c},
                                       {"lue_a": "2026-12-21T17:00Z", "src": "espn_hist", **AR.lire_compos_espn(_resume(dom="Joueur Vert"))}],
                            "absents": [{"lue_a": "2026-12-21T09:00Z", "src": "f", "connu": True, "dom": [["Absent Secret", "absent", "", "", ""]]},
                                        {"lue_a": "2026-12-21T16:00Z", "src": "f", "connu": True}]})
    a = AR.avant_match(m)
    assert a["compo"]["src"] == "espn" and a["compo"]["statut"] == "officielle"
    assert a["absents"]["lue_a"] == "2026-12-21T09:00Z"
    sans = AR.fusionner(None, {**m, "compos": [r for r in m["compos"] if r["src"] != "espn"]})
    assert AR.avant_match(sans)["compo"]["statut"] == "probable"


# ------------------------------------------------------------------ 3. lecteurs défensifs
def test_lecteur_espn_defensif():
    c = AR.lire_compos_espn(_resume())
    assert sorted(c) == ["dom", "ext"] and c["dom"]["sys"] == "4-3-3" and len(c["dom"]["onze"]) == 11
    assert c["dom"]["onze"][0][0].isdigit() and c["dom"]["onze"][0][4] == 1 and len(c["dom"]["banc"]) == 3
    assert sorted(AR.lire_compos_espn(_resume(n_dom=10))) == ["ext"]       # 10 titulaires : rien pour ce côté
    for brut in (None, {}, [], "x", 3, {"rosters": "x"}, {"rosters": [None, 4, {"homeAway": "home", "roster": "x"}]},
                 {"rosters": [{"homeAway": "home", "roster": [{"starter": True, "athlete": "x"}] * 11}]}):
        assert AR.lire_compos_espn(brut) == {}
    bad = _resume()
    bad["rosters"][0]["formation"] = "<script>"
    assert AR.lire_compos_espn(bad)["dom"]["sys"] == ""
    # statistiques : seulement un match fini ; une statistique « expected… » devient xg
    assert AR.lire_stats_espn(_resume(fini=False)) == {}
    s = AR.lire_stats_espn(_resume(xg=True))
    assert s["tirs"] == [14, 7] and s["cadres"] == [5, 2] and s["possession"] == [55.5, 44.5] and s["xg"] == [1.73, 0.61]
    assert "xg" not in AR.lire_stats_espn(_resume())
    for brut in (None, {}, "x", {"header": "x", "boxscore": {"teams": "y"}}):
        assert AR.lire_stats_espn(brut) == {}


def test_lecteur_fournisseur_defensif():
    c = AR.lire_compos_fournisseur(_lineups_f(True))
    assert c["confirme"] is True and c["dom"]["sys"] == "4-4-2" and len(c["dom"]["onze"]) == 11 and len(c["ext"]["banc"]) == 3
    assert AR.lire_compos_fournisseur(_lineups_f(False))["confirme"] is False
    for brut in (None, {}, "x", {"home": {"players": "x"}}, {"home": {"players": [{"player": {"name": "A"}}] * 5}}):
        assert AR.lire_compos_fournisseur(brut) == {}


# ------------------------------------------------------------------ 4. coffre : contrôle de version, jamais le dépôt
def test_coffre_local_refuse_le_depot_et_ecritures_concurrentes(coffre, tmp_path):
    with pytest.raises(ValueError):
        AR.CoffreLocal(R)
    with pytest.raises(ValueError):
        AR.CoffreLocal(os.path.join(R, "foot", "brut"))
    m = {"div": "F1", "dom": "Equipe Rouge", "ext": "Equipe Bleue", "coup_envoi": "2026-12-21T15:00Z",
         "absents": [{"lue_a": "2026-12-21T09:00Z", "src": "f", "connu": True}]}
    ident = "F1:2026-12-21:Equipe Rouge:Equipe Bleue"
    b = AR.ecrire_jours(coffre, {"2026-12-21": {ident: m}})
    assert b["ecrits"] == 1 and os.path.exists(tmp_path / "coffre" / "prive" / "foot" / "archive" / "2026-12" / "2026-12-21.json")
    assert AR.ecrire_jours(coffre, {"2026-12-21": {ident: m}})["inchanges"] == 1
    # un autre passage écrit entre la lecture et l'écriture : nouvel essai, rien n'est perdu
    vrai_put, n = coffre.put, {"k": 0}

    def put_concurrent(cle, data, **k):
        if n["k"] == 0:
            n["k"] += 1
            g = coffre.get_with_etag(cle)
            doc = json.loads(g[0])
            doc["matchs"]["F1:2026-12-21:Autre:Encore"] = AR.fusionner(None, {**m, "dom": "Autre", "ext": "Encore"})
            vrai_put(cle, json.dumps(doc).encode("utf-8"), if_match=g[1])
        return vrai_put(cle, data, **k)
    coffre.put = put_concurrent
    m2 = {**m, "absents": [{"lue_a": "2026-12-21T12:00Z", "src": "f", "connu": True, "dom": [["X", "absent", "", "", ""]]}]}
    b = AR.ecrire_jours(coffre, {"2026-12-21": {ident: m2}})
    coffre.put = vrai_put
    assert b["conflits"] == 1 and b["ecrits"] == 1
    doc = AR.lire_jour(coffre, "2026-12-21")
    assert "F1:2026-12-21:Autre:Encore" in doc["matchs"] and len(doc["matchs"][ident]["absents"]) == 2
    # un fichier illisible n'est jamais réécrit
    f = tmp_path / "coffre" / "prive" / "foot" / "archive" / "2026-12" / "2026-12-22.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("pas du json", encoding="utf-8")
    assert AR.ecrire_jours(coffre, {"2026-12-22": {"F1:2026-12-22:A:B": m}})["illisibles"] == 1
    assert f.read_text(encoding="utf-8") == "pas du json"


# ------------------------------------------------------------------ 5. --depuis-brut : aucune requête, tampon des lectures
def test_depuis_brut_et_tampon_sans_requete(tmp_path, monkeypatch, coffre):
    brut, tampon = tmp_path / "brut", tmp_path / "tampon"
    brut.mkdir()
    monkeypatch.setattr(CO, "BRUT", str(brut))
    ident = "F1:2026-12-21:Equipe Rouge:Equipe Bleue"
    (brut / "absents_sofa.json").write_text(json.dumps({"matchs": {ident: {"lu": "2026-12-21T06:41Z", "debut": "2026-12-21T15:00Z",
                                                                           "connu": True, "dom": [["Absent Secret", "absent", "", "", ""]]}},
                                                        "stats": {}}), encoding="utf-8")
    (brut / "compositions_espn.json").write_text(json.dumps({"ids": {ident: ["fra.1", "777", "2026-12-21T14:59Z"]},
                                                             "compos": {}}), encoding="utf-8")
    # le tampon : ce qu'equipes_foot écrit pendant sa propre lecture (heure exacte de réception)
    monkeypatch.setenv("FOOT_ARCHIVE_TAMPON", str(tampon))
    EQ._archiver(ident, ["fra.1", "777", "2026-12-21T14:59Z"], _resume(fini=False))
    recs = AR.tampon_lire(str(tampon))
    assert len(recs) == 1 and recs[0]["t"] == "espn" and len(recs[0]["compo"]["dom"]["onze"]) == 11
    recs[0]["lue_a"] = "2026-12-21T14:05Z"
    (tampon / AR.F_TAMPON).write_text(json.dumps(recs[0]) + "\n", encoding="utf-8")
    appels = []
    AR.main(["--depuis-brut"], get=lambda u: appels.append(u), cf=coffre, maintenant=dt.datetime(2026, 12, 21, 12, 50, tzinfo=UTC))
    assert appels == []                                                    # H8 : aucune requête
    m = AR.lire_jour(coffre, "2026-12-21")["matchs"][ident]
    assert m["coup_envoi"] == "2026-12-21T14:59Z" and m["espn"] == ["fra.1", "777"]
    assert m["absents"][0]["lue_a"] == "2026-12-21T06:51Z"                 # heure du passage + 10 min
    assert m["compos"][0]["statut"] == "officielle" and m["compos"][0]["src"] == "espn"
    deb = json.loads(coffre.get(AR.CLE_DEBUTS))
    assert deb["debuts"] == ["2026-12-21T14:59:00Z"] and deb["matchs"][ident] == ["fra.1", "777", "2026-12-21T14:59Z"]


def test_absents_foot_ecrit_le_tampon_seulement_si_demande(tmp_path, monkeypatch):
    monkeypatch.delenv("FOOT_ARCHIVE_TAMPON", raising=False)
    AB._archiver(lambda AR_: {"t": "f", "id": "x"})
    assert not os.path.exists(tmp_path / "t")
    monkeypatch.setenv("FOOT_ARCHIVE_TAMPON", str(tmp_path / "t"))
    AB._archiver(lambda AR_: {"t": "f", "id": "F1:2026-12-21:A:B", "lue_a": "2026-12-21T09:00Z",
                              "compo": AR_.lire_compos_fournisseur(_lineups_f(False))})
    AB._archiver(lambda AR_: 1 / 0)                                        # jamais bloquant
    recs = AR.tampon_lire(str(tmp_path / "t"))
    assert len(recs) == 1 and recs[0]["compo"]["confirme"] is False
    m = AR.match_depuis_rec({**recs[0], "debut": "2026-12-21T15:00Z"}, "f")
    assert AR.statut_compo(m["compos"][0], m["coup_envoi"]) == "probable"


# ------------------------------------------------------------------ 6. --avant / --apres : heure de réception
def test_avant_lit_les_matchs_proches_et_horodate_a_la_reception(coffre, capsys):
    ident = "F1:2026-12-21:Equipe Rouge:Equipe Bleue"
    loin = "F1:2026-12-21:Equipe Verte:Equipe Noire"
    coffre.put(AR.CLE_DEBUTS, json.dumps({"matchs": {ident: ["fra.1", "777", "2026-12-21T15:00Z"],
                                                     loin: ["fra.1", "778", "2026-12-21T20:00Z"]}}).encode())
    t = {"v": dt.datetime(2026, 12, 21, 14, 9, 30, tzinfo=UTC)}
    appels = []

    def get(u):
        appels.append(u)
        t["v"] += dt.timedelta(seconds=20)
        return _resume(fini=False, stats=False)
    AR.main(["--avant"], get=get, cf=coffre, horloge=lambda: t["v"], dormir=lambda s: None)
    assert appels == [ES.RESUME.format(slug="fra.1", id="777")]
    m = AR.lire_jour(coffre, "2026-12-21")["matchs"][ident]
    assert m["compos"][0]["lue_a"] == "2026-12-21T14:10Z" and m["compos"][0]["statut"] == "officielle"
    # relancé : la composition officielle est déjà là → aucune lecture
    appels.clear()
    AR.main(["--avant"], get=get, cf=coffre, horloge=lambda: t["v"], dormir=lambda s: None)
    assert appels == []
    # après le match : feuille ESPN (statistiques + XI constaté)
    t["v"] = dt.datetime(2026, 12, 21, 18, 0, tzinfo=UTC)
    AR.main(["--apres"], get=lambda u: (appels.append(u), _resume(xg=True))[1], cf=coffre, horloge=lambda: t["v"], dormir=lambda s: None)
    m = AR.lire_jour(coffre, "2026-12-21")["matchs"][ident]
    assert appels == [ES.RESUME.format(slug="fra.1", id="777")] and m["stats"][0]["st"]["xg"] == [1.73, 0.61]
    assert AR.avant_match(m)["compo"]["lue_a"] == "2026-12-21T14:10Z"
    out = capsys.readouterr().out
    assert not any(n in out for n in NOMS_SECRETS)


# ------------------------------------------------------------------ 7. rattrapage par lots, avec reprise
def _faux_espn(n_matchs=12, sans_compo_saison=None):
    """Un faux ESPN : tableau au mois (n_matchs terminés par mois et par championnat), résumés complets (sauf la
    saison `sans_compo_saison`, où les feuilles sont vides)."""
    appels = []

    def get(u):
        appels.append(u)
        m = re.search(r"/soccer/([^/]+)/scoreboard\?dates=(\d{6})$", u)
        if m:
            a, mo = int(m.group(2)[:4]), int(m.group(2)[4:])
            evs = []
            for k in range(n_matchs):
                jour = dt.date(a, mo, 1 + (k % 27))
                eid = f"{m.group(1).replace('.', '')}{a}{mo:02d}{k:02d}"
                evs.append({"id": eid, "date": f"{jour.isoformat()}T15:00Z", "competitions": [{
                    "date": f"{jour.isoformat()}T15:00Z", "status": {"type": {"state": "post", "completed": True}},
                    "competitors": [{"homeAway": "home", "score": "1", "team": {"displayName": f"Equipe Rouge {k}"}},
                                    {"homeAway": "away", "score": "0", "team": {"displayName": f"Equipe Bleue {k}"}}]}]})
            return {"events": evs}
        if "scoreboard" in u:
            return None                                                    # plage et jour refusés : le mois seul répond
        m = re.search(r"summary\?event=(\w+)$", u)
        if m:
            eid = m.group(1)
            if sans_compo_saison and sans_compo_saison(eid):
                return {"header": {}, "rosters": []}
            return _resume(dom=f"Joueur {eid[-4:]}", ext="Joueur Bleu")
        return None
    return get, appels


def test_rattrapage_refuse_sans_sonde_puis_lots_avec_reprise(coffre, monkeypatch):
    monkeypatch.setattr(RA, "ORDRE", ("E0",))
    get, appels = _faux_espn()
    auj = dt.date(2023, 9, 15)
    b = RA.lot(coffre, get, auj, n_max=50, depuis=2022, dormir=lambda s: None)
    assert b["refus"] == "sonde" and appels == []
    etat = RA.charger_etat(coffre)
    etat["sonde"] = {"saisons_ok": ["2223"]}
    RA.sauver_etat(coffre, etat)
    pauses = []
    b1 = RA.lot(coffre, get, auj, n_max=50, depuis=2022, dormir=pauses.append, pause=1.5)
    assert b1["refus"] == "" and b1["resumes"] == 50 and b1["avec_compo"] == 50 and set(pauses) == {1.5}
    lus1 = [u for u in appels if "summary" in u]
    b2 = RA.lot(coffre, get, auj, n_max=10 ** 6, depuis=2022, dormir=lambda s: None)
    lus = [u for u in appels if "summary" in u]
    assert len(lus) == len(set(lus))                                       # un match lu n'est JAMAIS relu
    assert b2["reste_a_lire"] == 0 and len(lus) == b1["matchs_listes"] + b2["matchs_listes"] > 50
    assert set(lus1) < set(lus)
    # l'archive : relevés « espn_hist », statut après coup, identifiant ESPN quand les noms ne sont pas reliés
    docs = [AR._json(coffre.get(k), {}) for k, _ in coffre.list(AR.PREFIXE) if AR.RE_JOUR.fullmatch(os.path.basename(k)[:-5])]
    ms = [m for d in docs for m in d["matchs"].values()]
    assert len(ms) == len(lus) and all(m["compos"][0]["statut"] == "apres_coup" and m["compos"][0]["src"] == "espn_hist" for m in ms)
    assert all(":espn" in k for d in docs for k in d["matchs"])
    assert all(m["score"] == [1, 0] and m["stats"][0]["apres_match"] for m in ms)
    # relancé : plus rien à lire, aucun résumé
    n = len(lus)
    RA.lot(coffre, get, auj, n_max=10 ** 6, depuis=2022, dormir=lambda s: None)
    assert len([u for u in appels if "summary" in u]) == n


def test_rattrapage_coupe_par_le_temps_puis_reprend(coffre, monkeypatch):
    monkeypatch.setattr(RA, "ORDRE", ("E0",))
    get, appels = _faux_espn()
    RA.sauver_etat(coffre, {"sonde": {"saisons_ok": ["2223"]}, "saisons": {}})
    t = {"v": dt.datetime(2026, 12, 21, 10, 0, tzinfo=UTC)}

    def horloge():
        t["v"] += dt.timedelta(seconds=30)
        return t["v"]
    b = RA.lot(coffre, get, dt.date(2023, 9, 15), n_max=10 ** 6, minutes=5, horloge=horloge, dormir=lambda s: None)
    assert 0 < b["resumes"] < 20 and b["reste_a_lire"] > 0                # coupé par le temps, état sauvé
    b2 = RA.lot(coffre, get, dt.date(2023, 9, 15), n_max=10 ** 6, dormir=lambda s: None)
    lus = [u for u in appels if "summary" in u]
    assert b2["reste_a_lire"] == 0 and len(lus) == len(set(lus))


def test_rattrapage_abandonne_une_saison_sans_compositions(coffre, monkeypatch):
    monkeypatch.setattr(RA, "ORDRE", ("E0",))
    monkeypatch.setattr(RA, "PROFONDEUR_N", 5)
    get, appels = _faux_espn(sans_compo_saison=lambda eid: int(eid[4:10]) < 202307)
    RA.sauver_etat(coffre, {"sonde": {"saisons_ok": ["2324"]}, "saisons": {}})
    b = RA.lot(coffre, get, dt.date(2023, 9, 15), n_max=10 ** 6, depuis=2022, dormir=lambda s: None)
    S = RA.charger_etat(coffre)["saisons"]
    assert S["E0:2223"]["abandon"] is True and S["E0:2223"]["lus"] == 5 and b["abandonnees"] == 1
    assert S["E0:2324"]["avec"] > 0 and not S["E0:2324"].get("abandon")


def test_sonde_rapport_des_champs_sans_nom(coffre, capsys):
    get, appels = _faux_espn(n_matchs=27)
    lignes = []
    v = RA.sonde(coffre, get, ecrire=lignes.append, dormir=lambda s: None)
    assert len(appels) <= RA.BUDGET_SONDE and v["cibles"] == 5 and v["identifiants"] is True
    assert set(v["saisons_ok"]) == {"2526", "2324", "2223", "1920", "1617"}
    texte = "\n".join(lignes)
    assert "titulaires [11, 11]" in texte and "rosters" in texte
    assert not any(n in texte for n in NOMS_SECRETS)
    assert RA.charger_etat(coffre)["sonde"]["saisons_ok"]


# ------------------------------------------------------------------ 8. force alignée sans fuite
def _match_force(i, t, dom, ext, xi_dom, xi_ext, statut="apres_coup"):
    return {"id": f"m{i}", "div": "F1", "t": t, "dom": dom, "ext": ext,
            "xi": {"dom": (xi_dom, statut), "ext": (xi_ext, statut)}}


def test_force_alignee_sans_fuite():
    base = [f"e:{k}" for k in range(11)]
    autre = [f"e:{100 + k}" for k in range(11)]
    t0 = dt.datetime(2024, 8, 1, 15, tzinfo=UTC)
    ms = [_match_force(i, t0 + dt.timedelta(days=7 * i), "A", f"X{i}", base, autre) for i in range(10)]
    remanie = base[:6] + [f"e:{200 + k}" for k in range(5)]
    cible = _match_force(10, t0 + dt.timedelta(days=70), "A", "B", remanie, autre)
    f = FA.forces_matchs(ms + [cible], mode="etude")
    assert f["m10"]["f_dom"] == pytest.approx(6 / 11, abs=1e-3) and f["m10"]["h_dom"] == pytest.approx(6 / 11, abs=1e-3)
    assert f["m9"]["f_dom"] == 1.0 and f["m4"]["f_dom"] is None            # moins de 5 matchs avant : pas de force
    # des matchs FUTURS (même le même jour, plus tard) ne changent rien
    futurs = [_match_force(20 + i, t0 + dt.timedelta(days=71 + i), "A", "C", remanie, autre) for i in range(10)]
    meme_jour = [_match_force(99, cible["t"] + dt.timedelta(hours=3), "A", "D", [f"e:{300 + k}" for k in range(11)], autre)]
    f2 = FA.forces_matchs(ms + [cible] + futurs + meme_jour, mode="etude")
    assert f2["m10"] == f["m10"]
    # le XI du match lui-même n'entre pas dans ses poids
    w, k = FA.poids(FA.historiques(ms + [cible])["A"], cible["t"])
    assert k == 10 and not any(p.startswith("e:20") for p in w)
    # en direct : seul un XI « officielle » du match compte
    assert FA.forces_matchs(ms + [cible], mode="direct")["m10"]["f_dom"] is None
    off = dict(cible, xi={"dom": (remanie, "officielle"), "ext": (autre, "officielle")})
    assert FA.forces_matchs(ms + [off], mode="direct")["m10"]["f_dom"] == pytest.approx(6 / 11, abs=1e-3)
    assert FA.cle_joueur(["", "Élodie  Dupont."]) == "n:elodie dupont" and FA.cle_joueur(["123", "x"]) == "e:123"


def test_force_depuis_archive_choisit_l_officielle():
    c = AR.lire_compos_espn(_resume())
    doc = {"matchs": {"F1:2026-12-21:Equipe Rouge:Equipe Bleue": AR.fusionner(None, {
        "div": "F1", "dom": "Equipe Rouge", "ext": "Equipe Bleue", "coup_envoi": "2026-12-21T15:00Z",
        "compos": [{"lue_a": "2026-12-21T14:10Z", "src": "espn", **c},
                   {"lue_a": "2026-12-21T17:00Z", "src": "espn_hist", **AR.lire_compos_espn(_resume(dom="Joueur Vert"))}]})}}
    ms = FA.matchs_depuis_archive([doc])
    assert len(ms) == 1 and ms[0]["xi"]["dom"][1] == "officielle" and ms[0]["xi"]["dom"][0][0].startswith("e:")


# ------------------------------------------------------------------ 9. étude : « pas encore assez de données »
def test_etude_pas_encore_assez_de_donnees(tmp_path, coffre, monkeypatch):
    r = ET.etudier([])
    assert r["verdict"] == "pas_assez_de_donnees" and len(r["raisons"]) == 3
    # quelques matchs : toujours pas assez, et le modèle n'est JAMAIS rejoué
    monkeypatch.setattr(ET, "mesurer", lambda *a, **k: pytest.fail("le modèle ne doit pas être rejoué"))
    base = [f"{k}" for k in range(11)]
    docs = [{"matchs": {}}]
    t0 = dt.datetime(2024, 8, 10, 15, tzinfo=UTC)
    c = {"dom": {"sys": "", "onze": [[k, "N", "M", "", None] for k in base], "banc": []},
         "ext": {"sys": "", "onze": [[str(100 + int(k)), "N", "M", "", None] for k in base], "banc": []}}
    for i in range(30):
        t = t0 + dt.timedelta(days=7 * i)
        docs[0]["matchs"][f"F1:{t.date()}:A:B{i}"] = AR.fusionner(None, {"div": "F1", "dom": "A", "ext": f"B{i % 3}",
                                                                          "coup_envoi": t.strftime("%Y-%m-%dT%H:%MZ"),
                                                                          "compos": [{"lue_a": "2027-01-01T00:00Z", "src": "espn_hist", **c}]})
    r = ET.etudier(docs)
    assert r["verdict"] == "pas_assez_de_donnees" and r["couverture"]["ev"] > 0 and r["couverture"]["app"] == 0
    # le lanceur : sortie hors du dépôt seulement, verdict en nombres, rien au coffre sans --coffre
    ET.main(["--sortie", str(tmp_path / "sortie")], cf=coffre)
    assert json.loads((tmp_path / "sortie" / "etude_compositions_foot.json").read_text())["verdict"] == "pas_assez_de_donnees"
    assert coffre.get(ET.CLE_COFFRE + "rapport.json") is None
    ET.main(["--sortie", os.path.join(R, "foot")], cf=coffre)              # dans le dépôt : refusé, rien écrit
    assert not os.path.exists(os.path.join(R, "foot", "etude_compositions_foot.json"))


def test_regle_de_retenue():
    ok = ET.juger({"diff": -0.002, "ic95": [-0.003, -0.001]}, {d: -0.001 for d in ET.CHAMPIONNATS}, {"diff": 0.0, "ic95": [-0.001, 0.001]})
    assert ok["retenue"] is True
    assert not ET.juger({"diff": -0.002, "ic95": [-0.003, 0.0001]}, {d: -0.001 for d in ET.CHAMPIONNATS}, {"diff": 0.0, "ic95": [-0.001, 0.001]})["retenue"]
    quatre = {d: (-0.001 if i < 4 else 0.001) for i, d in enumerate(ET.CHAMPIONNATS)}
    assert not ET.juger({"diff": -0.002, "ic95": [-0.003, -0.001]}, quatre, {"diff": 0.0, "ic95": [-0.001, 0.001]})["retenue"]
    assert not ET.juger({"diff": -0.002, "ic95": [-0.003, -0.001]}, {d: -0.001 for d in ET.CHAMPIONNATS}, {"diff": 0.0003, "ic95": [-0.001, 0.001]})["retenue"]
    assert not ET.juger({"diff": -0.002, "ic95": [-0.003, -0.001]}, {d: -0.001 for d in ET.CHAMPIONNATS}, {"diff": 0.0001, "ic95": [0.00005, 0.0002]})["retenue"]


# ------------------------------------------------------------------ 10. journaux sans noms, workflows
def test_journaux_sans_noms(coffre, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(RA, "ORDRE", ("E0",))
    monkeypatch.setattr(ES, "charger_noms", lambda: {})
    get, _ = _faux_espn(n_matchs=3)
    RA.main(["--sonde", "--rapport", str(tmp_path / "r.txt")], get=get, cf=coffre, dormir=lambda s: None)
    RA.main(["--lot", "20", "--depuis", "2022", "--bilan", str(tmp_path / "b.txt")], get=get, cf=coffre,
            auj=dt.date(2023, 9, 15), dormir=lambda s: None)
    out = capsys.readouterr().out + (tmp_path / "r.txt").read_text() + (tmp_path / "b.txt").read_text()
    assert "rattrapage 1105" in out and "sonde 1105" in out
    assert not any(n in out for n in NOMS_SECRETS)
    vocabulaire = {"rattrapage", "requêtes", "tableaux", "matchs", "listés", "résumés", "avec", "composition", "sans",
                   "illisibles", "saisons", "compositions", "encore", "à", "lire", "fichiers", "écrits"}
    assert set(re.findall(r"[^\W\d_]+", (tmp_path / "b.txt").read_text())) <= vocabulaire      # des nombres seulement


def test_workflows_et_lanceur_discret():
    lire = lambda n: open(os.path.join(R, ".github", "workflows", n), encoding="utf-8").read()  # noqa: E731
    fc, fr, fq = lire("foot_compos.yml"), lire("foot_rattrapage_compos.yml"), lire("foot_quotidien.yml")
    for y in (fc, fr):
        assert "workflow_dispatch:" in y and "schedule:" not in y          # aucun cron GitHub
        nom = re.search(r"^name: (.*)$", y, re.M).group(1)
        assert ": " not in nom
        assert "rapidapi" not in y.lower() and "RAPIDAPI_KEY" not in y
    assert "scripts/discret.py -- python foot/archive_donnees_match_foot.py" in fc
    assert fr.count("scripts/discret.py -- python foot/") == 5   # 1257 : + le mode suivi (un lot puis le suivi)
    assert "scripts/discret.py -- python foot/archive_donnees_match_foot.py --depuis-brut --apres" in fq
    assert fq.count("FOOT_ARCHIVE_TAMPON: '/tmp/foot_archive_tampon'") == 3
    prives = open(os.path.join(R, "scripts", "discret_scripts.txt"), encoding="utf-8").read().split()
    for s in ("foot/archive_donnees_match_foot.py", "foot/rattrapage_compositions_foot.py", "foot/etude_compositions_foot.py"):
        assert s in prives
    w = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
    assert "foot_compos.yml/dispatches" in w and "footComposAvant(env" in w
    assert "test_foot_compos_1105.mjs" in lire("deploy_algo.yml")


def test_rien_dans_le_depot():
    """L'archive n'écrit jamais dans le dépôt : préfixe du coffre privé seulement, aucun chemin foot/brut."""
    assert AR.PREFIXE.startswith("prive/") and AR.cle_jour("2026-12-21") == "prive/foot/archive/2026-12/2026-12-21.json"
    assert RA.CLE_ETAT.startswith("prive/") and ET.CLE_COFFRE.startswith("prive/")
    assert AR.jour_de("F1:2026-12-21:A:B") == "2026-12-21" and AR.jour_de("x", "2026-12-21T23:30Z") == "2026-12-21"
