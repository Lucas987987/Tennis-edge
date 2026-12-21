# -*- coding: utf-8 -*-
"""Paquet 1103 (21/12/2026, Lucas : « Oui pour les trois ») — le radar foot du paquet 1102, affichage regroupé :
  a) les cartes déjà jugées restent visibles EN ENTIER pour tous (décision écrite dans la règle de foot/radar_foot.py) ;
  b) un match n'apparaît qu'UNE fois : ses cartes verrouillées en une seule ligne (« 🔒 2 cartes réservées à Plus »),
     ses cartes visibles (résultat + buts) dans un même bloc ; le décompte gratuit compte toujours des CARTES.
Le rendu est vérifié côté serveur (foot/pages_foot.py) et côté script (RADAR_JS exécuté sous node avec des bouchons).
Données synthétiques ; tmp_path ; aucun réseau ; rien n'est écrit dans le dépôt."""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "foot"))
import radar_foot as RF  # noqa: E402

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 21, 7, 41, tzinfo=UTC)
NV = {"1": 0.45, "N": 0.27, "2": 0.28, "plus1.5": 0.75, "plus2.5": 0.52, "plus3.5": 0.27, "btts": 0.5}
NOMS = [("Lens", "Nantes"), ("Rennes", "Lyon"), ("Brest", "Metz"), ("Nice", "Lille")]


def _bonnes(n=400, pc=0.75, taux=0.75):
    k = round(n * taux)
    return [{"b": 0.15, "bn": 0.25, "pc": pc, "ok": i < k, "base": 0.45} for i in range(n)]


def _monde(tmp_path):
    """Quatre matchs de Ligue 1 ; trois ont DEUX cartes (vainqueur + moins de 2,5 buts), mêlées dans le classement."""
    cf = RF.Dossier(str(tmp_path / "coffre"))
    docs = tmp_path / "docs"
    docs.mkdir()
    ms = [{"id": f"F1:2026-12-21:{d}:{x}", "div": "F1", "date": "2026-12-21", "debut": f"2026-12-21T{15 + i}:00Z", "dom": d,
           "ext": x, "p": {"1n2": {"1": 0.70 + i / 100, "N": 0.18, "2": 0.12 - i / 100}, "plus2.5": 0.25 - i / 100}}
          for i, (d, x) in enumerate(NOMS)]
    champs = {"F1": {"nom": "Ligue 1", "publiables": ["1n2", "plus2.5"], "nouveaux": [], "retires": []}}
    plus = {"maj": "x", "acces": "plus", "championnats": champs, "matchs": ms}
    for k, d in (("plus", plus), ("compte", dict(plus, acces="compte", matchs=[])), ("libre", dict(plus, acces="libre", matchs=[]))):
        (docs / RF.FICHIERS[k]).write_text(json.dumps(d), encoding="utf-8")
    cf.put(RF.CLE_SUIVI, json.dumps({m["id"]: {"div": "F1", "nv": NV, "p": m["p"], "debut": m["debut"]} for m in ms}).encode())
    return cf, docs, ms


def _construire(tmp_path):
    cf, docs, ms = _monde(tmp_path)
    RF.construire(cf, str(docs), T0, rejeu={"F1": {"1n2": _bonnes(), "plus2.5": _bonnes()}}, journal=lambda *_: None, tirages=50)
    return cf, docs, ms, {k: json.loads((docs / f).read_text(encoding="utf-8")) for k, f in RF.FICHIERS.items()}


def _js(doc, tmp_path, lang="fr"):
    """Exécute RADAR_JS sous node (document, window et fetch bouchonnés) → le HTML écrit dans .radar-l."""
    import pages_foot as PF
    if not shutil.which("node"):
        pytest.skip("node absent")
    src = ("const D=" + json.dumps(doc, ensure_ascii=False) + ";const q={innerHTML:''};"
           "const z={querySelector:(s)=>s==='.radar-l'?q:null};"
           "globalThis.document={documentElement:{lang:" + json.dumps(lang) + "},querySelector:(s)=>s==='.panel.radar-f'?z:null};"
           "globalThis.window={fetch:true};globalThis.fetch=async()=>({ok:true,json:async()=>D});\n"
           + PF.RADAR_JS + "\nsetTimeout(()=>process.stdout.write(q.innerHTML),50);")
    f = tmp_path / f"radar_{lang}.cjs"
    f.write_text(src, encoding="utf-8")
    r = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout


# ------------------------------------------------------------------------------------------------ la règle
def test_decision_du_21_12_dans_la_regle():
    src = open(os.path.join(R, "foot", "radar_foot.py"), encoding="utf-8").read()
    regle = src[src.index("RÈGLE DU RADAR — ÉCRITE LE 21/12/2026 AVANT LE CODE"):src.index("CLV PRIVÉE")]
    assert "DÉCISION DU 21/12/2026 (paquet 1103" in regle and "DÉJÀ JUGÉES" in regle and "EN ENTIER pour tous" in regle
    assert "CARTES, pas des matchs" in regle and "🔒 2 cartes réservées à Plus" in regle
    assert RF.GRATUIT == {"libre": 1, "compte": 2}                                     # la logique du décompte ne change pas


def test_groupes_un_match_une_fois():
    C = [{"m": "a", "p": 0.8}, {"m": "b", "verrou": True}, {"m": "a", "verrou": True}, {"m": "b", "verrou": True},
         {"m": "c", "p": 0.7}, {"m": "c", "p": 0.72}]
    import pages_foot as PF
    for G in (RF.groupes(C), PF.groupes_radar(C)):
        assert [g["m"] for g in G] == ["a", "b", "c"]                                    # ordre de la première carte
        assert [(len(g["visibles"]), g["verrous"]) for g in G] == [(1, 1), (0, 2), (2, 0)]
    assert RF.groupes([]) == [] and PF.groupes_radar(None) == []


# ------------------------------------------------------------------------------------------------ le décompte gratuit
def test_le_decompte_gratuit_compte_des_cartes(tmp_path):
    _, _, _, D = _construire(tmp_path)
    for k, libres in (("libre", 1), ("compte", 2), ("plus", None)):
        C = D[k]["radar"]["cartes"]
        assert len(C) == 6                                                               # 3 matchs × 2 cartes
        vis = [c for c in C if not c.get("verrou")]
        assert len(vis) == (libres if libres is not None else 6), k
        assert [c["rang"] for c in vis] == list(range(1, len(vis) + 1))                  # les premières CARTES du classement
    # le classement mêle les cartes d'un même match : sans regroupement, un match apparaîtrait deux fois
    ms = [c["m"] for c in D["libre"]["radar"]["cartes"]]
    assert len(set(ms)) == 3 and len(ms) == 6
    G = RF.groupes(D["libre"]["radar"]["cartes"])
    assert len(G) == 3 and sum(len(g["visibles"]) + g["verrous"] for g in G) == 6


# ------------------------------------------------------------------------------------------------ rendu côté script
def test_script_sans_compte_un_match_une_seule_fois(tmp_path):
    _, _, ms, D = _construire(tmp_path)
    h = _js(D["libre"], tmp_path)
    for d, x in NOMS[1:]:
        assert h.count(f"{d} – {x}") == 1, (d, h)                                        # aucun doublon visuel
    assert h.count('class="rc') == 3
    assert "🔒 2 cartes réservées à Plus" in h and "🔒 1 carte réservée à Plus" in h
    assert h.count("%</b>") == 1 and "Voir toutes les cartes avec Plus" in h            # une seule carte visible
    # la ligne verrouillée : match · compétition · heure · 🔒 n cartes, ni critère ni %
    ligne = re.search(r'<div class="rc rv">(.*?)</div>', h).group(1)
    assert "Ligue 1 · " in ligne and "🔒 2 cartes réservées à Plus" in ligne and "%" not in ligne


def test_script_plus_deux_cartes_dans_un_meme_bloc(tmp_path):
    _, _, _, D = _construire(tmp_path)
    h = _js(D["plus"], tmp_path)
    blocs = re.findall(r'<div class="rc">(.*?)</div>', h)
    assert len(blocs) == 3 and "🔒" not in h and "Voir toutes les cartes" not in h
    for b in blocs:
        assert b.count('<p class="vs">') == 2 and "Victoire de" in b and "Moins de 2,5 buts" in b   # résultat + buts
    en = _js(D["compte"], tmp_path, "en")
    assert "Plus-only card" in en and en.count('class="rc') == 3


def test_script_controle_des_mots():
    import pages_foot as PF
    assert not RF.interdit(re.sub(r"<[^>]+>", " ", PF.RADAR_JS))
    assert "1103" in open(os.path.join(R, "foot", "pages_foot.py"), encoding="utf-8").read()


# ------------------------------------------------------------------------------------------------ rendu côté serveur
def test_page_une_ligne_par_match_et_jugees_en_entier(tmp_path):
    import pages_foot as PF
    _, _, _, D = _construire(tmp_path)
    doc = D["libre"]
    juge = dict(D["plus"]["radar"]["cartes"][0], resultat="ok", score=[0, 1])           # une carte complète, jugée
    doc["radar"]["historique"] = [juge]
    try:
        fr = PF.construire(doc, dt.date(2026, 12, 21))["foot/radar.html"]
        liste = fr.split('<div class="radar-l">')[1].split("<p><small>")[0]
        for d, x in NOMS[1:]:
            assert liste.count(f"{d} – {x}") == 1, d                                     # une ligne par match
        assert liste.count("2 cartes") == 3                                              # le nombre de cartes du match
        assert not re.search(r"\d+ %", liste)                                            # aucun % d'un match à venir
        # la carte jugée : visible EN ENTIER pour tous (libellé, %, preuve, score), même dans la version sans compte
        hist = fr.split("Les dernières cartes jugées")[1]
        assert "✅" in hist and f"{round(100 * juge['p'])} %" in hist and juge["preuve_txt"]["fr"].split(" où ")[0] in hist
        assert juge["lib"]["fr"] in hist
    finally:
        PF.RADAR_PAGE[:] = []
        PF.COMPETITIONS.clear()


def test_historique_public_en_entier_pour_tous(tmp_path):
    """Après le match, chaque version du document (sans compte, compte, Plus) porte la carte jugée complète."""
    cf, docs, ms, _ = _construire(tmp_path)
    suivi = json.loads(cf.get(RF.CLE_SUIVI))
    for m in ms:
        suivi[m["id"]]["score"] = [0, 1]
    cf.put(RF.CLE_SUIVI, json.dumps(suivi).encode())
    RF.construire(cf, str(docs), dt.datetime(2026, 12, 22, 7, 41, tzinfo=UTC), rejeu={"F1": {"1n2": _bonnes(), "plus2.5": _bonnes()}},
                  journal=lambda *_: None, tirages=50)
    H = {k: json.loads((docs / f).read_text(encoding="utf-8"))["radar"]["historique"] for k, f in RF.FICHIERS.items()}
    assert len(H["libre"]) == 6 and H["libre"] == H["compte"] == H["plus"]
    for c in H["libre"]:
        assert {"p", "lib", "preuve_txt", "taux_txt", "issue", "critere", "resultat", "score"} <= set(c) and not c.get("verrou")


def test_contraintes_du_fichier():
    src = open(os.path.join(R, "tests", "test_radar_foot_1103.py"), encoding="utf-8").read()
    for lib in ("yaml", "PIL", "sklearn", "scipy"):
        assert not re.search(rf"^\s*(?:import|from)\s+{lib}\b", src, flags=re.M), lib
