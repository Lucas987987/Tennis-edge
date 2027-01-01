"""Paquet 1106 (21/12/2026) — foot.

1. Lucas : « oui active la sonde » (sans avoir à cliquer) : la sonde, les lots et l'étude de l'historique des compositions
   (foot/rattrapage_compositions_foot.py, foot/etude_compositions_foot.py) écrivent au coffre un petit fichier
   d'avancement (sonde_ok, saisons, reste à lire, terminé, couverture xG, texte du Telegram privé) que lit le worker
   (rattrapageComposAuto) ; le workflow accepte l'entrée « auto ».
2. Lucas : « Je veux les xg » : foot/absents_foot.py lit les statistiques de 10 matchs terminés par jour au plus (au lieu
   de 4), sur 5 jours (au lieu de 30 h), les 7 championnats d'abord, le plus ancien d'abord, toujours après les absents
   des matchs à venir et dans la seule part du foot du budget partagé ; lecteur défensif des xG ; les statistiques vont
   dans l'archive sans fuite (« après match »), jamais purgées.

Tout est isolé : réponses ESPN et du fournisseur FABRIQUÉES ici, coffre de fichiers et foot/brut dans tmp_path, aucune
lecture réseau, aucun fichier du dépôt écrit, aucune pause réelle."""
import collections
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
import allsports as AS  # noqa: E402
import allsports_budget as BU  # noqa: E402
import archive_donnees_match_foot as AR  # noqa: E402
import collecte_foot as CO  # noqa: E402
import equipes_foot as EQ  # noqa: E402
import espn_foot as ES  # noqa: E402
import etude_compositions_foot as ET  # noqa: E402
import rattrapage_compositions_foot as RA  # noqa: E402

UTC = dt.timezone.utc
NOMS_SECRETS = ("Joueur", "Remplacant", "Equipe Rouge", "Equipe Bleue")
INTERDITS = ("cote", "marché", "marche", "pinnacle", "value", "clôture", "closing", "oddspapi", "bookmaker")


def lire(*p):
    with open(os.path.join(R, *p), encoding="utf-8") as f:
        return f.read()


@pytest.fixture()
def coffre(tmp_path):
    return AR.CoffreLocal(str(tmp_path / "coffre"))


# ------------------------------------------------------------------ un faux ESPN (formes du paquet 1105)
def _onze(prefixe):
    L = [{"starter": True, "jersey": str(i + 1), "formationPlace": str(i + 1), "position": {"abbreviation": "M"},
          "athlete": {"displayName": f"{prefixe} {i}", "id": str(1000 * len(prefixe) + i)}} for i in range(11)]
    return L + [{"starter": False, "jersey": "20", "subbedIn": True, "athlete": {"displayName": f"Remplacant {prefixe}", "id": "9"}}]


def _resume(xg=False, vide=False, autre_expected=False):
    if vide:
        return {"header": {}, "rosters": []}
    st = lambda a, b: ([{"name": "totalShots", "displayValue": a}, {"name": "possessionPct", "displayValue": "50"}]  # noqa: E731
                       + ([{"name": "expectedAssists", "displayValue": "9.9"}] if autre_expected else [])
                       + ([{"name": "expectedGoals", "displayValue": b}] if xg else []))
    return {"header": {"competitions": [{"status": {"type": {"completed": True}},
                                          "competitors": [{"homeAway": "home", "id": "1", "team": {"id": "1"}},
                                                          {"homeAway": "away", "id": "2", "team": {"id": "2"}}]}]},
            "rosters": [{"homeAway": "home", "formation": "4-3-3", "team": {"id": "1"}, "roster": _onze("Joueur Rouge")},
                        {"homeAway": "away", "formation": "4-4-2", "team": {"id": "2"}, "roster": _onze("Joueur Bleu")}],
            "boxscore": {"teams": [{"team": {"id": "1"}, "homeAway": "home", "statistics": st("12", "1.73")},
                                   {"team": {"id": "2"}, "homeAway": "away", "statistics": st("7", "0.61")}]}}


def _faux_espn(n=6, **k):
    appels = []

    def get(u):
        appels.append(u)
        m = re.search(r"/soccer/([^/]+)/scoreboard\?dates=(\d{6})$", u)
        if m:
            a, mo = int(m.group(2)[:4]), int(m.group(2)[4:])
            evs = []
            for i in range(n):
                jour = dt.date(a, mo, 1 + (i % 27))
                evs.append({"id": f"{m.group(1).replace('.', '')}{a}{mo:02d}{i:02d}", "date": f"{jour}T15:00Z", "competitions": [{
                    "date": f"{jour}T15:00Z", "status": {"type": {"state": "post", "completed": True}},
                    "competitors": [{"homeAway": "home", "score": "1", "team": {"displayName": f"Equipe Rouge {i}"}},
                                    {"homeAway": "away", "score": "0", "team": {"displayName": f"Equipe Bleue {i}"}}]}]})
            return {"events": evs}
        if "scoreboard" in u:
            return None
        if "summary?event=" in u:
            return _resume(**k)
        return None
    return get, appels


# ------------------------------------------------------------------ 1. l'avancement lu par le worker
def test_sonde_ecrit_l_avancement_et_le_message(coffre):
    get, _ = _faux_espn(n=27, xg=True, autre_expected=True)
    v = RA.sonde(coffre, get, ecrire=lambda t: None, dormir=lambda s: None, auto=True)
    assert v["xg"] is True and "expectedGoals" in v["xg_noms"]
    a = AR.lire_avancement(coffre)["sonde"]
    assert a["ok"] is True and a["auto"] is True and a["xg"] is True and a["identifiants"] is True
    assert set(a["saisons_ok"]) == {"2526", "2324", "2223", "1920", "1617"} and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\dZ", a["fin"])
    m = a["message"]
    assert "5/5 saisons testées" in m and "2016-17" in m and "xG chez ESPN : oui (expectedAssists, expectedGoals)" in m
    assert "sans requête de plus" in m and "starter" in m and "athlete.id" in m and "système de jeu oui" in m
    assert not any(n in m for n in NOMS_SECRETS) and not any(w in m.lower() for w in INTERDITS)
    # l'état du script (1105) garde son verdict ; l'avancement ne contient aucun nom
    assert RA.charger_etat(coffre)["sonde"]["saisons_ok"]
    assert not any(n in json.dumps(AR.lire_avancement(coffre), ensure_ascii=False) for n in NOMS_SECRETS)


def test_sonde_sans_compositions_et_sans_xg(coffre):
    get, _ = _faux_espn(vide=True)
    v = RA.sonde(coffre, get, ecrire=lambda t: None, dormir=lambda s: None)
    a = AR.lire_avancement(coffre)["sonde"]
    assert v["saisons_ok"] == [] and a["ok"] is False and a["auto"] is False and "AUCUNE composition complète" in a["message"]
    assert "Rien d'autre ne part" in a["message"]
    get, _ = _faux_espn(n=27, xg=False, autre_expected=True)                # « expectedAssists » n'est PAS un xG
    v = RA.sonde(coffre, get, ecrire=lambda t: None, dormir=lambda s: None)
    a = AR.lire_avancement(coffre)["sonde"]
    assert v["xg"] is False and a["ok"] is True and "xG chez ESPN : non" in a["message"]
    assert RA.sonde_ok(["1920", "1617"]) is False and RA.sonde_ok(["2223"]) is True and RA.sonde_ok([]) is False


def test_xg_au_sens_strict():
    for n in ("expectedGoals", "Expected goals", "expected_goals", "xG", "XG", "xgoals", "Expected Goals (xG)"):
        assert AR.RE_XG_CLE.search(n), n
    for n in ("expectedAssists", "expectedGoalsOnTarget", "expectedGoalsAgainst", "xGOT", "totalShots"):
        assert not AR.RE_XG_CLE.search(n), n
    assert AR.lire_stats_espn(_resume(xg=True, autre_expected=True))["xg"] == [1.73, 0.61]
    assert "xg" not in AR.lire_stats_espn(_resume(xg=False, autre_expected=True))


def test_lots_avancement_termine_et_xg_espn_sans_requete_de_plus(coffre, monkeypatch, tmp_path):
    monkeypatch.setattr(RA, "ORDRE", ("E0",))
    monkeypatch.setattr(ES, "charger_noms", lambda: {})
    get, appels = _faux_espn(n=4, xg=True)
    auj = dt.date(2023, 9, 15)
    RA.sauver_etat(coffre, {"sonde": {"saisons_ok": ["2223"]}, "saisons": {}})
    RA.main(["--lot", "30", "--depuis", "2022", "--auto", "--bilan", str(tmp_path / "b.txt")], get=get, cf=coffre, auj=auj,
            dormir=lambda s: None)
    a1 = AR.lire_avancement(coffre)["lot"]
    assert a1["n"] == 1 and a1["auto"] is True and a1["resumes"] == 30 and a1["avec_xg"] == 30 and a1["termine"] is False
    assert a1["reste_a_lire"] > 0 and a1["cumul"]["lus"] == 30 and a1["depuis"] == 2022 and "couverture_xg_7j" in a1
    n_resumes = len([u for u in appels if "summary" in u])
    assert n_resumes == 30                                                 # les xG viennent du MÊME résumé : aucune requête de plus
    RA.main(["--lot", "100000", "--depuis", "2022"], get=get, cf=coffre, auj=auj, dormir=lambda s: None)
    a2 = AR.lire_avancement(coffre)["lot"]
    assert a2["n"] == 2 and a2["reste_a_lire"] == 0 and a2["termine"] is True and a2["auto"] is False
    assert a2["cumul"]["lus"] == len([u for u in appels if "summary" in u])
    # l'archive garde les xG d'ESPN (src espn_hist, après match)
    docs = [AR._json(coffre.get(k), {}) for k, _ in coffre.list(AR.PREFIXE) if AR.RE_JOUR.fullmatch(os.path.basename(k)[:-5])]
    ms = [m for d in docs for m in d["matchs"].values()]
    assert ms and all(m["stats"][0]["st"]["xg"] == [1.73, 0.61] and m["stats"][0]["src"] == "espn_hist" for m in ms)
    # le bilan public (1105) n'a pas changé de vocabulaire : des nombres seulement
    assert "xG" not in (tmp_path / "b.txt").read_text()
    # la sonde et l'étude gardent leurs sections : une écriture ne remplace que la sienne
    AR.ecrire_avancement(coffre, "sonde", {"fin": "2026-12-21T13:05Z", "ok": True})
    assert AR.lire_avancement(coffre)["lot"]["n"] == 2 and AR.lire_avancement(coffre)["v"] == 1106


def test_lot_refuse_sans_sonde_est_dit_au_worker(coffre):
    get, appels = _faux_espn()
    RA.main(["--lot", "10"], get=get, cf=coffre, auj=dt.date(2023, 9, 15), dormir=lambda s: None)
    a = AR.lire_avancement(coffre)["lot"]
    assert a["refus"] == "sonde" and a["termine"] is False and a["n"] == 0 and appels == []


def test_fini_saison_par_saison():
    auj = dt.date(2023, 9, 15)
    vide = {"saisons": {}}
    assert RA.fini(vide, 2022, auj) is False
    ok = {"saisons": {f"{d}:{s}": {"jusqua": "2099-01-01", "a_lire": []} for d in RA.ORDRE for s in ("2324", "2223")}}
    assert RA.fini(ok, 2022, auj) is True
    ok["saisons"]["F1:2324"]["a_lire"] = [["1", "x", "", "", 0, 0]]
    assert RA.fini(ok, 2022, auj) is False
    ok["saisons"]["F1:2324"] = {"abandon": True, "a_lire": []}
    assert RA.fini(ok, 2022, auj) is True
    ok["saisons"]["D1:2223"]["jusqua"] = "2023-06-30"                    # liste pas allée au bout de la saison
    assert RA.fini(ok, 2022, auj) is False
    # le 1er juillet, la saison qui commence n'a encore aucun jour à lister
    juillet = {"saisons": {f"{d}:{s}": {"jusqua": "2099-01-01", "a_lire": []} for d in RA.ORDRE for s in ("2223",)}}
    juillet["saisons"].update({f"{d}:2324": {"jusqua": "", "a_lire": []} for d in RA.ORDRE})
    assert RA.fini(juillet, 2022, dt.date(2023, 7, 1)) is True


def test_etude_ecrit_son_verdict_pour_le_worker(tmp_path, coffre):
    ET.main(["--sortie", str(tmp_path / "s"), "--coffre", "--auto"], cf=coffre)
    a = AR.lire_avancement(coffre)["etude"]
    assert a["verdict"] == "pas_assez_de_donnees" and a["auto"] is True and "pas encore assez de données" in a["message"]
    assert not any(w in a["message"].lower() for w in INTERDITS)
    r = ET.noter_etude({"verdict": "non_retenue", "matchs_archives": 9000, "couverture": {"app": 4000, "ev": 3000},
                        "brier_1n2": {"diff": -0.0004, "ic95": [-0.0011, 0.0003]},
                        "regle": {"b_championnats_favorables": 4, "c_plus25_non_degrade": True}})
    assert "non retenue" in r["message"] and "IC95 [-0,0011 ; +0,0003]" in r["message"] and "4/7" in r["message"]
    assert "Rien n'est branché" in r["message"] and not any(w in r["message"].lower() for w in INTERDITS)
    # sans --coffre : rien dans l'avancement
    c2 = AR.CoffreLocal(str(tmp_path / "c2"))
    ET.main(["--sortie", str(tmp_path / "s2")], cf=c2)
    assert AR.lire_avancement(c2) == {}


def test_couverture_xg_des_7_derniers_jours(coffre):
    maint = dt.datetime(2026, 12, 21, 20, 0, tzinfo=UTC)
    st = lambda xg: [{"lue_a": "2026-12-20T20:00Z", "src": "f", "apres_match": True, "st": {"tirs": [3, 4], **({"xg": [1.1, 0.2]} if xg else {})}}]  # noqa: E731
    ajouts = {"2026-12-20": {"F1:2026-12-20:A:B": {"div": "F1", "dom": "A", "ext": "B", "coup_envoi": "2026-12-20T14:00Z", "stats": st(True)},
                             "F1:2026-12-20:C:D": {"div": "F1", "dom": "C", "ext": "D", "coup_envoi": "2026-12-20T16:00Z", "stats": st(False)},
                             "F1:2026-12-20:espn123": {"div": "F1", "coup_envoi": "2026-12-20T14:00Z", "stats": st(True)}},   # pas un match du site
              "2026-12-21": {"E0:2026-12-21:E:F": {"div": "E0", "dom": "E", "ext": "F", "coup_envoi": "2026-12-21T19:00Z"}},     # pas fini
              "2026-12-10": {"E0:2026-12-10:G:H": {"div": "E0", "dom": "G", "ext": "H", "coup_envoi": "2026-12-10T19:00Z", "stats": st(True)}}}
    AR.ecrire_jours(coffre, {j: {i: AR.fusionner(None, m) for i, m in mm.items()} for j, mm in ajouts.items()})
    c = AR.couverture_xg(coffre, maint)
    assert c == {"jours": 7, "termines": 2, "avec_xg": 1, "par_src": {"f": 1}}


def test_workflow_entree_auto_et_toujours_discret():
    y = lire(".github", "workflows", "foot_rattrapage_compos.yml")
    assert "      auto:\n" in y and "AUTO: ${{ inputs.auto }}" in y and "A='--auto'" in y
    assert y.count("scripts/discret.py -- python foot/") == 5 and y.count(" $A") == 3   # 1257 : + le mode suivi, sans $A
    assert "workflow_dispatch:" in y and "schedule:" not in y                # aucun cron GitHub : c'est le worker qui lance
    nom = re.search(r"^name: (.*)$", y, re.M).group(1)
    assert ": " not in nom and "rapidapi" not in y.lower()
    w = lire("workers", "algo", "worker.js")
    assert "rattrapageComposAuto(env" in w and "foot_rattrapage_compos.yml/dispatches" in w
    assert "prive/foot/archive/rattrapage_auto.json" in w and "prive/foot/archive/rattrapage_avancement.json" in w
    assert AR.CLE_AVANCEMENT == "prive/foot/archive/rattrapage_avancement.json"
    assert 'FOOT_RATTRAPAGE_AUTO = "1"' in lire("workers", "algo", "wrangler.toml")
    d = lire(".github", "workflows", "deploy_algo.yml")
    assert "workers/algo/test_rattrapage_auto_1106.mjs" in d
    t = lire("workers", "algo", "test_rattrapage_auto_1106.mjs")
    assert "new URL(" not in t and "readFile" not in t                       # le test du déploiement ne lit aucun fichier en plus


# ------------------------------------------------------------------ 2. les xG du second fournisseur
@pytest.fixture()
def brut(tmp_path, monkeypatch):
    monkeypatch.setattr(CO, "BRUT", str(tmp_path / "brut"))
    os.makedirs(str(tmp_path / "brut"))
    monkeypatch.setattr(AB, "TOURNOIS", {})
    monkeypatch.delenv("FOOT_ARCHIVE_TAMPON", raising=False)
    for k in ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_ENDPOINT"):
        monkeypatch.delenv(k, raising=False)
    return tmp_path / "brut"


class Faux:
    """Un client fabriqué (mêmes attributs que scripts/allsports.Client), aucune lecture réseau."""

    def __init__(self, reponses):
        self.reponses, self.n, self.restant, self.codes, self.chemins = reponses, 0, 500, {}, []

    def get(self, chemin):
        self.n += 1
        self.chemins.append(chemin)
        for motif, rep in self.reponses.items():
            if motif in chemin:
                return rep(chemin) if callable(rep) else rep
        return 404, None


def _stats(cle="expectedGoals", nom="Expected goals"):
    return (200, {"statistics": [{"period": "ALL", "groups": [{"statisticsItems": [
        {"key": cle, "name": nom, "homeValue": 1.234, "awayValue": 0.5},
        {"key": "expectedAssists", "name": "Expected assists", "homeValue": 9, "awayValue": 9},
        {"key": "totalShotsOnGoal", "name": "Total shots", "homeValue": 12, "awayValue": 7}]}]}]})


def test_reglages_xg_par_defaut():
    if "FOOT_SOFA_STATS_JOUR" not in os.environ:
        assert AB.STATS_JOUR == 10                                            # 1106 : 4 → 10
    assert AB.STATS_APRES_H == 2.5 and AB.STATS_AVANT_H == 120.0              # 2 h 30 → 5 jours
    src = lire("foot", "absents_foot.py")
    assert 'STATS_JOUR = _env_int("FOOT_SOFA_STATS_JOUR", 10)' in src
    assert "FOOT_SOFA_STATS_JOUR" not in lire(".github", "workflows", "foot_quotidien.yml")   # le défaut du code s'applique
    # la part du foot dans le budget partagé n'a pas bougé : le tennis de table et le badminton passent avant
    assert BU.PARTS["foot_absents"] == (3, 30) and BU.PARTS["tt_pronostics"][0] == 1 and BU.PARTS["bad_pronostics"][0] == 1
    assert sum(p for _, p in BU.PARTS.values()) + BU.RESERVE_PCT == 100


def test_lecteur_defensif_des_xg():
    for cle, nom in (("expectedGoals", None), (None, "Expected goals"), ("expected_goals", None), (None, "Expected goals (xG)"),
                     ("xG", None), ("", "XG")):
        assert AB.cle_stat(cle, nom) == "xg", (cle, nom)
    assert AB.cle_stat("expectedGoalsOnTarget", None) == "xgot" and AB.cle_stat(None, "xGOT") == "xgot"
    for cle, nom in (("expectedAssists", "Expected assists"), ("goalsPrevented", "Goals prevented"), ("", ""), (None, None)):
        assert AB.cle_stat(cle, nom) is None
    st = AB.lire_stats(_stats(nom="Expected goals (xG)", cle="xgNouveauNom")[1])
    assert st == {"xg": [1.23, 0.5], "tirs": [12, 7]}
    assert AB.noms_stats(_stats()[1]) == ["expectedAssists", "expectedGoals", "totalShotsOnGoal"]
    assert AB.noms_stats(None) == [] and AB.lire_stats({"statistics": "x"}) == {}


def test_fenetre_5_jours_et_priorite():
    maint = dt.datetime(2026, 12, 21, 18, 41, tzinfo=UTC)
    m = lambda i, div, h: {"id": i, "div": div, "debut": maint - dt.timedelta(hours=h), "dom": "A", "ext": "B"}  # noqa: E731
    nos = [m("cl_vieux", "CL", 100), m("f1_recent", "F1", 20), m("e0_vieux", "E0", 110), m("trop_vieux", "F1", 121),
           m("pas_fini", "F1", 2), m("el", "EL", 30), m("i1_milieu", "I1", 60), m("non_relie", "F1", 40), m("deja", "SP1", 50)]
    ids = {x["id"]: ["9", 0] for x in nos if x["id"] != "non_relie"}
    L = [x["id"] for x in AB.termines(nos, ids, {"deja": {}}, maint)]
    assert L == ["e0_vieux", "i1_milieu", "f1_recent", "cl_vieux", "el"]      # championnats d'abord, le plus ancien d'abord


def _ecrire_ids(ids):
    etat = AB.charger_etat()
    etat["ids"].update(ids)
    EQ._ecrire(AB.f_etat(), etat)


def test_stats_avec_le_reste_du_budget_seulement(brut, monkeypatch):
    soir = dt.datetime(2026, 12, 21, 18, 41, tzinfo=UTC)                     # dernier passage du jour (18 h 41 UTC)
    monkeypatch.setattr(AB, "STATS_JOUR", 10)
    monkeypatch.setattr(AB, "BUDGET_JOUR", 30)
    monkeypatch.setattr(AB, "BUDGET_PASSAGE", 30)
    finis = [{"id": f"F1:2026-12-{16 + k % 5:02d}:A{k}:B{k}", "div": "F1", "debut": soir - dt.timedelta(hours=10 + 9 * k),
              "dom": f"A{k}", "ext": f"B{k}"} for k in range(13)]           # 10 h à 118 h : tous dans la fenêtre
    _ecrire_ids({x["id"]: [str(500 + k), int(x["debut"].timestamp())] for k, x in enumerate(finis)})
    # 1. rien à servir : 10 statistiques au plus, les plus anciennes d'abord, une requête par match
    c = Faux({"/statistics": _stats()})
    b = AB.collecter(c, soir, nos=finis, noms={})
    assert b["stats"] == 10 and b["avec_xg"] == 10 and c.n == 10
    assert c.chemins == [f"/api/match/{500 + k}/statistics" for k in range(12, 2, -1)]
    assert b["noms_stats"] == collections.Counter({"expectedAssists": 10, "expectedGoals": 10, "totalShotsOnGoal": 10})
    c = Faux({"/statistics": _stats()})
    # le calendrier du site ne garde que les matchs du jour et à venir : les matchs déjà reliés sont lus quand même
    b = AB.collecter(c, soir + dt.timedelta(minutes=20), nos=[], noms={})
    assert c.n == 3 and b["stats"] == 3                                       # les 3 restants, jamais deux fois
    assert c.chemins == [f"/api/match/{500 + k}/statistics" for k in range(2, -1, -1)]
    assert AB.charger_etat()["n"] == 13 <= 30


def test_relies_hors_calendrier():
    maint = dt.datetime(2026, 12, 21, 18, 41, tzinfo=UTC)
    t = int((maint - dt.timedelta(days=2)).timestamp())
    nos = [{"id": "F1:2026-12-21:A:B", "div": "F1", "debut": maint, "dom": "A", "ext": "B"}]
    L = AB.avec_relies(nos, {"F1:2026-12-21:A:B": ["1", t], "CL:2026-12-19:C:D": ["2", t], "XX:2026-12-19:E:F": ["3", t],
                             "E0:2026-12-19:G:H": ["4", None], "E0:2026-12-19:I:J": ["5"]})
    assert [m["id"] for m in L] == ["F1:2026-12-21:A:B", "CL:2026-12-19:C:D"]
    assert L[1]["div"] == "CL" and L[1]["debut"] == dt.datetime.fromtimestamp(t, UTC)


def test_stats_jamais_au_detriment_des_absents(brut, monkeypatch):
    soir = dt.datetime(2026, 12, 21, 18, 41, tzinfo=UTC)
    monkeypatch.setattr(AB, "STATS_JOUR", 10)
    monkeypatch.setattr(AB, "BUDGET_JOUR", 2)
    monkeypatch.setattr(AB, "BUDGET_PASSAGE", 2)
    finis = [{"id": f"F1:2026-12-19:A{k}:B{k}", "div": "F1", "debut": soir - dt.timedelta(hours=50), "dom": f"A{k}", "ext": f"B{k}"}
             for k in range(3)]
    proche = {"id": "F1:2026-12-21:X:Y", "div": "F1", "debut": soir + dt.timedelta(hours=2), "dom": "X", "ext": "Y"}
    _ecrire_ids({**{x["id"]: [str(700 + k), int(x["debut"].timestamp())] for k, x in enumerate(finis)},
                 proche["id"]: ["800", int(proche["debut"].timestamp())]})
    c = Faux({"/statistics": _stats(), "/match/800/lineups": (404, None)})
    b = AB.collecter(c, soir, nos=finis + [proche], noms={})
    # le match à venir d'abord (404 : un second essai plus tard) ; tant qu'il n'est pas lu, aucune statistique
    assert c.chemins == ["/api/match/800/lineups"] and b["stats"] == 0
    # budget épuisé : rien
    c = Faux({"/statistics": _stats(), "/match/800/lineups": (200, {"home": {}, "away": {}})})
    monkeypatch.setattr(AB, "BUDGET_JOUR", 1)
    b = AB.collecter(c, soir + dt.timedelta(minutes=10), nos=finis + [proche], noms={})
    assert c.n == 0 and b["budget"] == 0
    # compteur du jour remis à zéro : la composition d'abord, puis le reste du budget pour les statistiques
    monkeypatch.setattr(AB, "BUDGET_JOUR", 3)
    monkeypatch.setattr(AB, "BUDGET_PASSAGE", 3)
    lendemain = soir + dt.timedelta(minutes=30)
    etat = AB.charger_etat()
    etat["n"] = 0
    EQ._ecrire(AB.f_etat(), etat)
    c = Faux({"/statistics": _stats(), "/match/800/lineups": (200, {"home": {}, "away": {}})})
    b = AB.collecter(c, lendemain, nos=finis + [proche], noms={})
    assert c.chemins[0] == "/api/match/800/lineups" and c.n == 3 and b["stats"] == 2


def test_part_du_foot_dans_le_budget_partage(monkeypatch):
    """La part « foot_absents » (30 sur 100, priorité 3) : jamais au détriment du tennis de table ni du badminton."""
    monkeypatch.setattr(AS, "DETECTION", dict(AS.DETECTION))                  # rien ne fuit vers les autres tests
    class Store:
        def __init__(self):
            self.d = {}

        def get(self, k):
            return self.d.get(k)

        def put(self, k, v, **kw):
            self.d[k] = v
    s = Store()
    t = dt.datetime(2026, 12, 27, 18, 41, tzinfo=UTC)
    foot = BU.Budget("foot_absents", store=s, maintenant=lambda: t, envoyer=lambda x: True, journal=lambda x: None, formule="basic")
    n = 0
    while foot.autoriser()[0]:
        foot.noter({})
        n += 1
        assert n <= 100
    assert n == 30                                                            # sa part, pas plus
    tt = BU.Budget("tt_pronostics", store=s, maintenant=lambda: t, envoyer=lambda x: True, journal=lambda x: None, formule="basic")
    k = 0
    while tt.autoriser()[0]:
        tt.noter({})
        k += 1
    assert k == 31                                                            # la part du tennis de table reste entière


def test_stats_vers_l_archive_apres_match_jamais_purgees(brut, monkeypatch, tmp_path, coffre):
    tampon = str(tmp_path / "tampon")
    os.makedirs(tampon)
    monkeypatch.setenv("FOOT_ARCHIVE_TAMPON", tampon)
    soir = dt.datetime(2026, 12, 21, 18, 41, tzinfo=UTC)
    monkeypatch.setattr(AB, "STATS_JOUR", 10)
    monkeypatch.setattr(AB, "BUDGET_JOUR", 30)
    monkeypatch.setattr(AB, "BUDGET_PASSAGE", 30)
    m = {"id": "E0:2026-12-18:Arsenal:Spurs", "div": "E0", "debut": dt.datetime(2026, 12, 18, 20, 0, tzinfo=UTC), "dom": "Arsenal", "ext": "Spurs"}
    _ecrire_ids({m["id"]: ["901", int(m["debut"].timestamp())]})
    AB.collecter(Faux({"/statistics": _stats()}), soir, nos=[m], noms={})
    recs = AR.tampon_lire(tampon)
    assert [r["t"] for r in recs] == ["stats_f"] and recs[0]["st"]["xg"] == [1.23, 0.5]
    ajouts, n = AR.depuis_brut(str(brut), tampon)
    AR.ecrire_jours(coffre, ajouts)
    a = AR.lire_jour(coffre, "2026-12-18")["matchs"][m["id"]]
    assert a["stats"][0]["apres_match"] is True and a["stats"][0]["st"]["xg"] == [1.23, 0.5] and a["stats"][0]["src"] == "f"
    # un passage bien plus tard (foot/brut purgé au bout de 15 jours) ne retire rien de l'archive
    AR.ecrire_jours(coffre, {"2026-12-18": {m["id"]: AR.fusionner(None, {"div": "E0", "dom": "Arsenal", "ext": "Spurs",
                                                                           "coup_envoi": "2026-12-18T20:00Z"})}})
    assert AR.lire_jour(coffre, "2026-12-18")["matchs"][m["id"]]["stats"][0]["st"]["xg"] == [1.23, 0.5]
    assert AR.couverture_xg(coffre, soir) == {"jours": 7, "termines": 1, "avec_xg": 1, "par_src": {"f": 1}}


def test_noms_des_statistiques_au_coffre_prive(coffre, monkeypatch):
    for k in ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_ENDPOINT"):
        monkeypatch.delenv(k, raising=False)
    t = dt.datetime(2026, 12, 21, 18, 41, tzinfo=UTC)
    assert AB.noter_noms_stats(collections.Counter(), t, store=coffre) is False
    assert AB.noter_noms_stats(collections.Counter({"expectedGoals": 2, "totalShotsOnGoal": 2}), t, store=coffre) is True
    assert AB.noter_noms_stats(collections.Counter({"expectedGoals": 1}), t + dt.timedelta(days=1), store=coffre) is True
    d = json.loads(coffre.get(AB.CLE_NOMS_STATS))
    assert d["noms"]["expectedGoals"] == [3, "2026-12-22"] and d["xg"] == ["expectedGoals"]
    assert AB.CLE_NOMS_STATS.startswith("prive/")
    # le compte rendu du lot (lu par le worker) cite le champ xG du fournisseur
    RA.noter_lot(coffre, {"resumes": 1}, dt.date(2026, 12, 21), 2022, maintenant=t)
    assert AR.lire_avancement(coffre)["lot"]["couverture_xg_7j"]["xg_noms_f"] == ["expectedGoals"]
    # sans coffre (secrets R2 absents) : rien, jamais d'erreur
    assert AB.noter_noms_stats(collections.Counter({"x": 1}), t) is False


def test_journal_public_des_absents():
    """Le journal public ne montre que les 3 dernières lignes (« | tail -n 3 ») : les noms des statistiques sont écrits
    AVANT, et ce sont des noms de champs."""
    src = lire("foot", "absents_foot.py")
    i, j = src.index('print(f"statistiques 1106 : noms rencontrés'), src.index('print(f"absents 1012 : budget du passage')
    assert i < j
    assert "python foot/absents_foot.py --collecte 2>&1 | tail -n 3" in lire(".github", "workflows", "foot_quotidien.yml")
