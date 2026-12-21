# -*- coding: utf-8 -*-
"""Paquet 1103 (21/12/2026, Lucas : « Il faut que ça se fasse automatiquement mais ça peut s'arrêter du jour au
lendemain ») — l'étude payante Kalshi / Polymarket mise à jour chaque semaine par le worker, et son garde-fou :
  • scripts/etude_kalshi_pinnacle_complete.py : source arrêtée (≥ 7 jours sans données) → édition précédente gardée,
    marquée « arret_collecte » ; changement de verdict ou de titre ; court résumé ; envoi.txt ; --auto ;
  • .github/workflows/etude_kalshi_complete.yml : entrée « auto », court résumé seul en automatique sans changement ;
  • worker (déclenchement du lundi) et déploiement ; page de vente et CGV (article 13) : promesses honnêtes.
Données synthétiques ; tmp_path ; aucun réseau ; rien n'est écrit dans le dépôt."""
import datetime as dt
import json
import os
import re
import sys

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "scripts"))
import etude_kalshi_pinnacle_complete as E  # noqa: E402

LUNDI = dt.date(2026, 12, 21)


def lire(p):
    with open(os.path.join(R, p), encoding="utf-8") as f:
        return f.read()


def rap(cle, dernier, code="meme_prix", titre=None, n=500, date="21/12/2026"):
    S = E.SUJETS[cle]
    r = {"etude": S["etude"], "date_etude": date, "global": {"n_matchs": n, "fav": {"moyen": 0.01}} if n else {"n_matchs": 0},
         "verdict": {"code": code, "titre": titre or f"Tennis : {S['a']} et {S['b']} donnent le même prix"}}
    r["donnees"] = {"dernier_jour": dernier} if cle == "polymarket_kalshi" else {"dernier_jour_kalshi": dernier}
    return r


def trois(dk="2026-12-20", dp="2026-12-20", **kw):
    return {"kalshi": rap("kalshi", dk, **kw), "polymarket": rap("polymarket", dp, **kw),
            "polymarket_kalshi": rap("polymarket_kalshi", min(dk, dp), **kw)}


# ------------------------------------------------------------------------------------------------ le garde-fou
def test_sources_actives_rien_n_est_garde_et_pas_de_changement():
    prec = trois(date="14/12/2026")
    final, etat, change = E.edition_auto(trois(), prec, LUNDI)
    assert not change and all(not e["arretee"] and not e["garde_precedente"] for e in etat.values())
    assert final["kalshi"]["date_etude"] == "21/12/2026" and "arret_collecte" not in final["kalshi"]


def test_source_arretee_depuis_7_jours_garde_l_edition_precedente():
    prec = trois(dk="2026-12-12", date="14/12/2026", n=400)
    neuf = trois(dk="2026-12-14", dp="2026-12-20", code="ecart", titre="Tennis : Kalshi et Pinnacle ne donnent pas le même prix")
    final, etat, change = E.edition_auto(neuf, prec, LUNDI)                # 21/12 − 14/12 = 7 jours : arrêtée
    k = final["kalshi"]
    assert etat["kalshi"]["arretee"] and etat["kalshi"]["garde_precedente"]
    assert k["date_etude"] == "14/12/2026" and k["global"]["n_matchs"] == 400 and k["verdict"]["code"] == "meme_prix"
    assert k["arret_collecte"] == {"dernier_jour": "2026-12-14", "constate_le": "2026-12-21"}
    # la comparaison directe s'arrête avec Kalshi ; Polymarket continue (son titre a changé : changement)
    assert etat["polymarket_kalshi"]["garde_precedente"] and final["polymarket_kalshi"]["arret_collecte"]["dernier_jour"] == "2026-12-14"
    assert not etat["polymarket"]["arretee"] and final["polymarket"]["verdict"]["code"] == "ecart" and change
    assert "arret_collecte" not in prec["kalshi"]                                       # l'édition lue n'est pas modifiée
    # 6 jours : pas encore arrêtée
    _, etat6, _ = E.edition_auto(trois(dk="2026-12-15"), prec, LUNDI)
    assert not etat6["kalshi"]["arretee"]


def test_sans_edition_precedente_le_rapport_neuf_marque():
    final, etat, change = E.edition_auto(trois(dk="2026-12-01"), {}, LUNDI)
    assert etat["kalshi"]["arretee"] and not etat["kalshi"]["garde_precedente"]
    assert final["kalshi"]["date_etude"] == "21/12/2026" and final["kalshi"]["arret_collecte"]["dernier_jour"] == "2026-12-01"
    assert change                                                                        # Polymarket : première édition


def test_aucune_donnee_n_est_pas_un_arret_et_changements():
    neuf = {"kalshi": rap("kalshi", "2026-12-20"), "polymarket": rap("polymarket", None, code="trop_peu", n=0)}
    final, etat, change = E.edition_auto(neuf, {}, LUNDI)
    assert not etat["polymarket"]["arretee"] and "arret_collecte" not in final["polymarket"]   # section « bientôt »
    assert etat["kalshi"]["change"] and not etat["polymarket"]["change"]
    # même verdict, titre différent : changement ; repli sur le dernier jour de l'édition précédente
    prec = {"kalshi": rap("kalshi", "2026-12-01")}
    _, e2, c2 = E.edition_auto({"kalshi": rap("kalshi", None, n=0)}, prec, LUNDI)
    assert e2["kalshi"]["arretee"] and e2["kalshi"]["garde_precedente"] and not c2
    _, e3, c3 = E.edition_auto({"kalshi": rap("kalshi", "2026-12-20", titre="Autre titre")}, {"kalshi": rap("kalshi", "2026-12-13")}, LUNDI)
    assert c3 and e3["kalshi"]["change"]


def test_resume_court_signale_la_collecte_arretee():
    prec = trois(dk="2026-12-10", date="14/12/2026")
    final, etat, change = E.edition_auto(trois(dk="2026-12-10"), prec, LUNDI)
    t = E.resume_court(final, etat, change, "21/12/2026", auto=True)
    assert t.startswith("🔁 Étude complète Kalshi / Polymarket — édition automatique du 21/12/2026")
    assert "⚠️ collecte Kalshi sans données nouvelles depuis le 10/12/2026" in t and "Données arrêtées au 10/12/2026" in t
    assert t.count("collecte Kalshi") == 1 and "collecte Polymarket" not in t
    assert "édition précédente gardée" in t and "rien d'autre n'est envoyé" in t
    t2 = E.resume_court(*E.edition_auto(trois(code="ecart"), trois(), LUNDI), "21/12/2026", auto=True)
    assert "tout est envoyé" in t2 and "⚠️" not in t2
    assert "édition automatique" not in E.resume_court(final, etat, change, "21/12/2026")


def test_lire_precedents_coffre_absent_ou_illisible():
    class Coffre:
        def get(self, cle):
            return {E.CLE_COFFRE: json.dumps({"global": {}}).encode(), E.CLE_COFFRE_POLY: b"{abime"}.get(cle)
    P = E.lire_precedents(["kalshi", "polymarket", "polymarket_kalshi"], client=Coffre())
    assert P == {"kalshi": {"global": {}}, "polymarket": None, "polymarket_kalshi": None}
    assert E.jour_edition("21/12/2026") == LUNDI and E.jour_edition("x") is None


def test_main_auto_court_ou_tout_et_images(tmp_path, monkeypatch):
    """main() : garde-fou appliqué, envoi.txt (« court » / « tout »), resume_court.txt, images seulement si rien n'est gardé."""
    import types
    monkeypatch.chdir(tmp_path)                                                         # main() change de dossier
    for n in ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_ENDPOINT"):
        monkeypatch.delenv(n, raising=False)
    ov = types.ModuleType("oddspapi_v5")
    ov.load_partitions = lambda motif: []
    monkeypatch.setitem(sys.modules, "oddspapi_v5", ov)
    monkeypatch.setattr(E, "lignes_courbes", lambda racine: [])
    appels, envois = [], []
    monkeypatch.setattr(E, "ecrire", lambda r, s, rac, avec_images=True: appels.append((r["etude"], avec_images, r.get("arret_collecte"))) or [])
    monkeypatch.setattr(E, "resume_texte", lambda r: "")
    monkeypatch.setattr(E, "inf_n", lambda r: "")
    monkeypatch.setattr(E, "vers_coffre", lambda ch: envois.append([os.path.basename(p) for p in ch]) or 0)
    precedents = trois(date="14/12/2026")
    monkeypatch.setattr(E, "lire_precedents", lambda cles, client=None: {k: precedents.get(k) for k in cles})
    monkeypatch.setattr(E, "etudier_sources", lambda *a, **k: trois(dk="2026-12-12"))
    sortie = tmp_path / "out"
    assert E.main(["--racine", str(tmp_path), "--sortie", str(sortie), "--date", "21/12/2026", "--source", "les_deux",
                   "--coffre", "--auto"]) == 0
    assert (sortie / "envoi.txt").read_text(encoding="utf-8").strip() == "court"
    court = (sortie / "resume_court.txt").read_text(encoding="utf-8")
    assert "collecte Kalshi sans données nouvelles depuis le 12/12/2026" in court
    A = {e: (img, arr) for e, img, arr in appels}
    assert A["kalshi_pinnacle_complete"][0] is False and A["kalshi_pinnacle_complete"][1]["dernier_jour"] == "2026-12-12"
    assert A["polymarket_pinnacle_complete"] == (True, None)
    assert envois and "resume_court.txt" in envois[0]
    # un verdict change : « tout »
    appels.clear()
    monkeypatch.setattr(E, "etudier_sources", lambda *a, **k: trois(code="ecart"))
    assert E.main(["--racine", str(tmp_path), "--sortie", str(sortie), "--date", "21/12/2026", "--source", "les_deux",
                   "--coffre", "--auto"]) == 0
    assert (sortie / "envoi.txt").read_text(encoding="utf-8").strip() == "tout"
    assert all(img for _, img, _ in appels)
    # lancement à la main : toujours « tout »
    monkeypatch.setattr(E, "etudier_sources", lambda *a, **k: trois())
    assert E.main(["--racine", str(tmp_path), "--sortie", str(sortie), "--date", "21/12/2026", "--source", "les_deux", "--coffre"]) == 0
    assert (sortie / "envoi.txt").read_text(encoding="utf-8").strip() == "tout"


def test_regle_ecrite_dans_le_script():
    s = lire("scripts/etude_kalshi_pinnacle_complete.py")
    assert "MISE À JOUR AUTOMATIQUE CHAQUE SEMAINE" in s and "ARRET_JOURS = 7" in s and "ap.add_argument('--auto'" in s
    assert "RÈGLE DU TITRE — ÉCRITE LE 20/12/2026 AVANT LE CODE" in s


# ------------------------------------------------------------------------------------------------ workflow
def test_workflow_entree_auto_et_court_resume():
    w = lire(".github/workflows/etude_kalshi_complete.yml")
    for l in w.splitlines():
        m = re.match(r"\s*(?:- )?name: (.*)$", l)
        if m:
            assert ": " not in m.group(1), l
    assert "schedule" not in w and "cron" not in w and "rapidapi" not in w.lower() and "git push" not in w
    entree = w[w.index("inputs:"):w.index("permissions:")]
    assert "auto:" in entree and "type: boolean" in entree and "default: false" in entree and "default: les_deux" in entree
    assert w.count("AUTO_ETUDE: ${{ inputs.auto && 'true' || 'false' }}") == 2
    assert '--rapatrier --coffre ${ARG_AUTO}' in w and 'ARG_AUTO="--auto"' in w
    tg = w[w.index("- name: Telegram privé"):]
    assert "resume_court.txt" in tg and "envoi.txt" in tg and '[ "${ENVOI}" != "tout" ]' in tg and "exit 0" in tg
    assert tg.index("resume_court.txt") < tg.index("sendPhoto")                         # le court résumé d'abord
    for l in w.splitlines():
        if l.strip().startswith("echo "):
            assert "cat " not in l and "resume" not in l


# ------------------------------------------------------------------------------------------------ worker et déploiement
def test_worker_declenchement_du_lundi_et_deploiement():
    w = lire("workers/algo/worker.js")
    assert "export async function etudeAutoHebdo(env, maintenant = Date.now())" in w
    assert "etudeAutoHebdo(env, (event && event.scheduledTime) || Date.now()).catch(() => null)" in w
    assert "etude_kalshi_complete.yml/dispatches" in w and "inputs: { source: 'les_deux', auto: 'true' }" in w
    assert "export const ETUDE_AUTO = 'prive/etudes/auto_hebdo.json';" in w
    d = lire(".github/workflows/deploy_algo.yml")
    assert "workers/algo/test_etude_auto_1103.mjs" in re.search(r"node --test ([^#\n]+)", d).group(1)
    t = lire("workers/algo/test_etude_auto_1103.mjs")
    assert "readFileSync" not in t and "new URL(" not in t and "node:fs" not in t       # ne lit aucun fichier (copie partielle)


# ------------------------------------------------------------------------------------------------ page et CGV
def test_promesses_honnetes_page_mail_et_cgv():
    e = lire("workers/algo/etudes.js")
    assert "Mise à jour automatique chaque semaine tant que les données sont collectées (date de la dernière édition affichée)" in e
    assert "Updated automatically every week while the data is being collected (date of the latest edition shown)" in e
    assert "La section Polymarket s’ajoute automatiquement dès que l’étude est disponible" in e
    assert "The Polymarket section is added automatically as soon as the study is available" in e
    assert "arret: (d) => `Données arrêtées au ${d}`" in e
    for f in ("workers/algo/etudes.js", "workers/algo/ventes.js", "algo/index.html"):
        t = lire(f)
        assert "chaque nouvelle édition" not in t and "each new edition" not in t and "mises à jour du rapport comprises" not in t, f
    p = lire("algo/index.html")
    i = p.index("function texteCgv")
    cgv = p[i:p.index("function ouvrirLegal", i)]
    assert "const CGV_VERSION = '21/12/2026 (2)'" in p              # 1107 : + article 5 bis, renouvellement automatique (avant : 21/12/2026)
    assert ("Le rapport est fourni tel qu'il est à la date de l'achat. Les mises à jour suivantes, automatiques, sont un plus, "
            "sans garantie de durée : elles peuvent cesser si une source de données s'arrête, et cela ne donne droit à aucun "
            "remboursement.") in cgv
    assert ("The report is supplied as it stands on the date of purchase. Later automatic updates are a bonus, with no "
            "guaranteed duration: they may stop if a data source stops, and this gives no right to any refund.") in cgv
    assert cgv.count("L221-28 13°") == 2
    for mot in ("marché", "cote", "Pinnacle", "market", "odds", "value"):
        assert mot not in cgv, mot
    assert p.count('href="methode.html"') == 2 and "capture" not in p


def test_contraintes_du_fichier():
    src = lire("tests/test_etude_auto_1103.py")
    for lib in ("yaml", "PIL", "sklearn", "scipy"):
        assert not re.search(rf"^\s*(?:import|from)\s+{lib}\b", src, flags=re.M), lib


@pytest.mark.parametrize("f", ["scripts/etude_kalshi_pinnacle_complete.py", "workers/algo/worker.js", "workers/algo/etudes.js"])
def test_commentaires_1103(f):
    assert "1103 (21/12/2026" in lire(f)
