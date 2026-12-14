"""977 (14/12/2026, Lucas : « quand telle équipe a tel % de chances de gagner, ça se produit réellement ? ») — les décalages
du jour du foot, règle : foot/decalages_foot.py. Un décalage : au moins 30 matchs et un écart d'au moins 2 fois
l'incertitude ; figé avant le coup d'envoi, jamais réécrit ; jugé après ; bilan par sens et par situation ; rejeu
historique avec les seules données antérieures ; aucun prix ni probabilité du moment dans ce qui est servi ou publié."""
import datetime as dt
import json
import math
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "foot"))
import decalages_foot as D  # noqa: E402

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 14, 7, 0, tzinfo=UTC)
ENTETE = "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,PSCH,PSCD,PSCA,PC>2.5,PC<2.5"
INTERDITS = ("marché", "marche", "Pinnacle", "pinnacle", "value", "à jouer", "mise", "mises", "gain", "gains")


def _present(mot, texte):
    """Le mot entier (« Promise » ou « again » ne comptent pas)."""
    return re.search(r"(?<![\wé])" + re.escape(mot) + r"(?![\wé])", texte) is not None


def _prix(p, marge=1.04):
    return f"{1 / (p * marge):.3f}"


def _ligne(div, jour, dom, ext, bd, be, p=(0.5, 0.26, 0.24), plus=0.5):
    return ",".join([div, jour.strftime("%d/%m/%Y"), "20:00", dom, ext, str(bd), str(be), _prix(p[0]), _prix(p[1]), _prix(p[2]),
                     _prix(plus), _prix(1 - plus)])


def _saison(div, saison, an, n=20, forte="Forte", score=(2, 1), p=(0.5, 0.26, 0.24)):
    """n matchs à domicile et n à l'extérieur de « forte », toujours annoncée à 50 %, qui gagne toujours 2-1."""
    L, j = [ENTETE], dt.date(an, 8, 10)
    for i in range(n):
        L.append(_ligne(div, j + dt.timedelta(days=7 * i), forte, f"Adv{i % 5}", score[0], score[1], p))
        L.append(_ligne(div, j + dt.timedelta(days=7 * i + 3), f"Adv{i % 5}", forte, score[1], score[0], (p[2], p[1], p[0])))
    return [r for _, r in D.lire_cotes("\n".join(L))], saison


def _cotes():
    """Forte : en Ligue 2 en 2024-25, montée en Ligue 1 ensuite (elle garde ses matchs de l'autre division)."""
    out = {}
    for div, s, an in (("F2", "2425", 2024), ("F1", "2526", 2025)):
        rows, _ = _saison(div, s, an)
        out[f"{div}_{s}"] = rows
    return out


def _a_venir(p=(0.52, 0.25, 0.23), jour="15/12/2026", plus=True):
    c = "Div,Date,Time,HomeTeam,AwayTeam,PSH,PSD,PSA" + (",P>2.5,P<2.5" if plus else "")
    l = f"F1,{jour},19:45,Forte,Adv1,{_prix(p[0])},{_prix(p[1])},{_prix(p[2])}" + (f",{_prix(0.5)},{_prix(0.5)}" if plus else "")
    return D.lire_cotes(c + "\n" + l + "\nB1,15/12/2026,19:45,Bruges,Gand,1.80,3.60,4.50")


# ------------------------------------------------------------------------------------------------ la règle
def test_regle_ecrite_avant_le_code():
    doc = D.__doc__
    assert "RÈGLE ÉCRITE AVANT LE CODE" in doc and "z = (réalisés − Σ a) / √Σ a(1 − a)" in doc and "REJEU HISTORIQUE" in doc
    assert (D.MIN_N, D.MIN_Z, D.PAR_EQUIPE, D.SAISONS_AVANT, D.FENETRE_H) == (30, 2.0, 2, 3, 48)
    assert D.saisons_fenetre("2627") == ("2324", "2425", "2526", "2627") and D.saisons_fenetre("0001")[0] == "9798"
    assert [D.tranche(x) for x in (0.1, 0.2, 0.55, 0.7, 0.95)] == [0, 1, 4, 6, 6] and len(D.NOMS_TRANCHES) == len(D.BORNES) + 1


def test_z_probabilites_variables():
    m = D.mesure([(0.5, 1)] * 60 + [(0.5, 0)] * 40)
    assert m["n"] == 100 and m["v"] == 60 and m["z"] == 2.0 and m["pts"] == 10.0
    cas = [(0.8, 1)] * 30 + [(0.2, 0)] * 30 + [(0.5, 1)] * 10
    z = (40 - (24 + 6 + 5)) / math.sqrt(60 * 0.16 + 10 * 0.25)
    assert D.mesure(cas)["z"] == round(z, 2)
    assert D.mesure([]) is None and D.mesure([(1.0, 1)])["z"] > 0          # % borné : jamais de division par zéro


def test_lecteur_tolerant():
    assert D.justes(("2.00", "4.00", "4.00")) == [0.5, 0.25, 0.25]
    assert D.justes(("2.00", "", "4.00")) is None and D.justes(("abc", "3", "3")) is None and D.justes(("1.0", "3", "3")) is None
    assert D.justes(("9", "9", "9")) is None                               # somme incohérente : écarté
    t = "﻿" + "\n".join([
        "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,PSCH,PSCD,PSCA,AvgCH,AvgCD,AvgCA,B365H,B365D,B365A,PC>2.5,PC<2.5,Avg>2.5,Avg<2.5",
        "F1,14/08/2025,20:00,Lens,Lyon,2,1,2.00,4.00,4.00,,,,,,,1.90,1.90,,",          # clôture de la référence
        "F1,15/08/2025,,Nice,Brest,0,0,,,,2.00,4.00,4.00,,,,,,2.00,2.00",               # sinon la moyenne de clôture
        "F1,16/08/2025,20:00,Metz,Paris SG,1,3,,x,,,,,5.00,4.00,1.60,,,,",              # sinon l'avant-match
        "F1,17/08/2025,20:00,Nantes,Lille,1,1,,,,,,,,,,,,,",                             # aucun prix : ignoré
        "P1,17/08/2025,20:00,Porto,Benfica,1,1,2.00,4.00,4.00,,,,,,,,,,",               # championnat non publié
        "F1,pas une date,20:00,A,B,1,1,2.00,4.00,4.00,,,,,,,,,,", ""])
    L = D.lire_cotes(t)
    assert [(d, r[2], r[10]) for d, r in L] == [("F1", "Lens", "c"), ("F1", "Nice", "c"), ("F1", "Metz", "o")]
    assert L[0][1][:10] == ["2025-08-14", "20:00", "Lens", "Lyon", 2, 1, 0.5, 0.25, 0.25, 0.5]
    assert L[1][1][9] == 0.5 and L[2][1][9] is None and abs(sum(L[2][1][6:9]) - 1) < 1e-3
    assert D.lire_cotes("") == [] and D.lire_cotes("Div,Date,HomeTeam,AwayTeam\nF1,14/08/2025,Lens,Lyon") == []
    assert D.lire_cotes("n'importe quoi\n<html>") == []
    av = _a_venir()
    assert len(av) == 1 and av[0][1][4] is None and av[0][1][5] is None    # à venir : pas de score ; Belgique ignorée
    for _, r in L + av:                                                    # aucun prix gardé : des probabilités seulement
        assert all(x is None or isinstance(x, str) or 0 <= x <= 1 or isinstance(x, int) for x in r)
        assert all(0 < x < 1 for x in r[6:9])


def test_situations_et_du_jour():
    H = D.histoire(_cotes())
    assert len(H["Forte"]) == 80 and {f[1] for f in H["Forte"]} == {"2425", "2526"}
    L = D.du_jour(H, _a_venir(), T0, "2627")
    forte = [e for e in L if e["equipe"] == "Forte"]
    assert len(forte) == D.PAR_EQUIPE and all(e["n"] >= 30 and abs(e["z"]) >= 2 for e in L)
    assert [abs(e["z"]) for e in L] == sorted((abs(e["z"]) for e in L), reverse=True)
    tr = next(e for e in forte if e["type"] == "tr")                       # 80 matchs à 50 % (deux divisions)
    assert tr["q"] == "50–60" and tr["n"] == 80 and tr["v"] == 80 and tr["sens"] == "+" and tr["reel"] == 100.0 and tr["ann"] == 50.0
    assert tr["p0"] == 0.52 and tr["id"] == "F1:2026-12-15:Forte:Adv1|Forte|tr|50–60" and tr["debut"] == "2026-12-15T19:45Z"
    S = {t: (q, len(c)) for t, q, c in D.situations(D.passe(H["Forte"], "2627", "2026-12-15"), "dom", 0.52, 0.23, 0.5)}
    assert S == {"tr": ("50–60", 80), "lieu": ("favori|dom", 40), "nul": ("dom", 40), "plus25": ("", 80)}
    S2 = dict((t, q) for t, q, _ in D.situations([], "ext", 0.2, 0.6, None))
    assert S2 == {"tr": "20–30", "lieu": "outsider|ext", "nul": "ext"}     # sans % du moment de buts : pas de plus25
    assert not any(e["type"] == "plus25" for e in D.du_jour(H, _a_venir(plus=False), T0, "2627"))
    # sous 30 matchs : rien ; hors fenêtre de 48 h : rien ; historique trop ancien (4 saisons avant) : rien
    court = {"F1_2526": _saison("F1", "2526", 2025, n=14)[0]}
    assert D.du_jour(D.histoire(court), _a_venir(), T0, "2627") == []
    assert D.du_jour(H, _a_venir(jour="18/12/2026"), T0, "2627") == []
    assert D.du_jour(H, _a_venir(jour="14/12/2030"), dt.datetime(2030, 12, 13, 7, 0, tzinfo=UTC), "3031") == []
    # un écart trop petit n'est pas un décalage
    plat = [(0.5, i % 2) for i in range(60)]
    assert D.mesure(plat)["z"] == 0 and D.decalages_equipe([["2026-01-01", "2526", "dom", 0.5, 0.25, 0.25, 0.5, i % 2, int(i % 4 == 1), i % 2]
                                                             for i in range(60)], "dom", 0.52, 0.2, 0.5) == []


def test_figer_juger_bilan_libre():
    L = D.du_jour(D.histoire(_cotes()), _a_venir(), T0, "2627")
    J = {}
    assert D.figer(J, L, T0) == len(L) > 0
    avant = json.dumps(J, sort_keys=True)
    assert D.figer(J, [dict(e, reel=1.0, p0=0.9) for e in L], T0 + dt.timedelta(hours=1)) == 0
    assert json.dumps(J, sort_keys=True) == avant                                             # jamais réécrit
    assert D.figer({}, L, dt.datetime(2026, 12, 15, 20, 0, tzinfo=UTC)) == 0                  # commencé : pas figé
    assert D.juger(J, {"F1:2026-12-15:Forte:Adv1": [1, 1]}, T0 + dt.timedelta(hours=30)) == 0   # trop tôt
    n = D.juger(J, {"F1:2026-12-16:Forte:Adv1": [1, 1]}, T0 + dt.timedelta(hours=60))         # résultat daté du lendemain
    assert n == len(L)
    for e in J["entrees"].values():
        attendu = {"tr": 0, "lieu": 0, "nul": 1, "plus25": 0}[e["type"]]
        assert e["res"] == {"r": attendu, "p": e["p0"]} and e["fige"] == "2026-12-14T07:00Z"
    assert D.issue({"type": "tr", "lieu": "ext"}, (0, 2)) == 1 and D.issue({"type": "plus25", "lieu": "dom"}, (2, 1)) == 1
    B = D.bilan(J)
    assert B["n"] == len(L) and B["depuis"] == "2026-12-14" and B["plus"]["peu"] is True and B["plus"]["v"] == 0
    assert len(B["groupes"]) == 8 and sum(g["n"] for g in B["groupes"]) == B["n"]
    lib = D.libre(L)
    assert lib["offert"]["id"] == L[0]["id"] and lib["total"] == len(L)
    assert all(set(a) == {"debut", "div", "comp", "sens", "pts"} for a in lib["autres"]) and len(lib["autres"]) == len(L) - 1
    # reporté : écarté au bout de 7 jours, pas avant
    J2 = {}
    D.figer(J2, L, T0)
    assert D.juger(J2, {}, T0 + dt.timedelta(days=3)) == 0
    assert D.juger(J2, {}, T0 + dt.timedelta(days=9)) == len(L)
    assert all(e["res"] == {"void": "introuvable"} for e in J2["entrees"].values()) and D.bilan(J2)["n"] == 0


def test_documents_servis_sans_prix_ni_probabilite_du_moment():
    L = D.du_jour(D.histoire(_cotes()), _a_venir(), T0, "2627")
    J = {}
    D.figer(J, L, T0)
    docs = D.documents(L, J, T0, rejeu={"plus": {"n": 1}})
    assert set(docs) == {"jour.json", "libre.json", "journal.json"}
    assert "liste" not in docs["libre.json"] and len(docs["jour.json"]["liste"]) == len(L)
    for nom in ("jour.json", "libre.json"):
        t = json.dumps(docs[nom], ensure_ascii=False)
        assert '"p0"' not in t and '"prix"' not in t and "cote" not in t.lower() and "PSH" not in t
        for mot in INTERDITS:
            assert not _present(mot, t), mot
        assert docs[nom]["bilan"]["n"] == 0 and docs[nom]["rejeu"] == {"plus": {"n": 1}} and docs[nom]["fenetre_h"] == 48
    assert all(e["p0"] is not None for e in docs["journal.json"]["entrees"].values())        # privé : la probabilité figée


# ------------------------------------------------------------------------------------------------ le rejeu
def _cotes_rejeu():
    out = {}
    for s, an in (("2223", 2022), ("2324", 2023), ("2425", 2024)):
        out[f"F1_{s}"] = _saison("F1", s, an)[0]
    return out


def test_rejeu_seulement_les_donnees_anterieures():
    C = _cotes_rejeu()
    E = D.rejeu(C, ("2324", "2425"))
    assert E["saisons"] == ["2324", "2425"] and E["matchs"] == 80 and E["reference"] == {"cloture": 80, "avant_match": 0}
    assert E["plus"]["n"] > 0 and E["plus"]["reel"] == 100.0 and E["plus"]["verdict"] == "tient" and E["plus"]["z"] >= 2
    assert set(E["par_saison"]) == {"2324", "2425"} and len(E["groupes"]) == 8
    # la première saison jugée seule, sans aucun passé : rien ne peut être signalé avant 30 matchs d'une même situation
    seul = D.rejeu({"F1_2324": C["F1_2324"]}, ("2324",))
    assert seul["decalages"] < E["par_saison"]["2324"]["n"]
    # changer la FIN de la dernière saison ne change rien à ce qui était signalé avant (aucune donnée du futur)
    C2 = dict(C)
    C2["F1_2425"] = C["F1_2425"][:20] + [r[:4] + [0, 0] + r[6:] for r in C["F1_2425"][20:]]
    E2 = D.rejeu(C2, ("2324", "2425"))
    assert E2["par_saison"]["2324"] == E["par_saison"]["2324"]
    assert E2["par_saison"]["2425"]["plus"]["verdict"] in ("pas_net", "inverse", "tient")
    assert E2["plus"]["v"] < E["plus"]["v"]
    # une équipe annoncée à sa valeur pour la victoire, mais qui fait toujours match nul : seuls les nuls ressortent
    plat = {f"F1_{s}": _saison("F1", s, an, score=(1, 1), p=(0.37, 0.26, 0.37))[0] for s, an in (("2223", 2022), ("2324", 2023))}
    Ep = D.rejeu(plat, ("2324",))
    g = {x["g"]: x for x in Ep["groupes"]}
    assert g["nul+"]["n"] > 0 and g["nul+"]["reel"] == 100.0 and g["nul+"]["verdict"] == ("peu" if g["nul+"]["n"] < 30 else "tient")
    assert g["tr+"]["n"] == 0 and g["lieu+"]["n"] == 0


def test_etude_publiee_sans_prix_ni_equipe(tmp_path):
    E = D.rejeu(_cotes_rejeu(), ("2324", "2425"))
    t = json.dumps(E, ensure_ascii=False)
    for mot in ("Forte", "Adv0", "Adv1", "PSCH", "p0", "cote", "Pinnacle", "pinnacle", "marché", "value"):
        assert mot not in t
    def feuilles(x):
        if isinstance(x, dict):
            for v in x.values():
                yield from feuilles(v)
        elif isinstance(x, list):
            for v in x:
                yield from feuilles(v)
        else:
            yield x
    assert all(not isinstance(v, float) or v == round(v, 2) for v in feuilles(E))             # des agrégats arrondis
    assert set(E) == {"paquet", "maj", "regle", "saisons", "championnats", "matchs", "reference", "decalages", "plus", "moins",
                      "groupes", "par_saison", "note"}
    r = D.resume(E)
    assert "Signalés « plus souvent »" in r and "TIENT" in r and "z=" in r and "Forte" not in r
    p = tmp_path / "etude.json"
    p.write_text(t, encoding="utf-8")
    pub = D.rejeu_public(str(p))
    assert set(pub) == {"maj", "saisons", "matchs", "plus", "moins", "groupes", "par_saison"}
    assert D.rejeu_public(str(tmp_path / "absent.json")) is None
    # si l'étude est déjà publiée dans le dépôt : toujours des agrégats seulement
    e = R / "foot" / "etude_decalages_foot.json"
    if e.exists():
        brut = e.read_text(encoding="utf-8")
        assert set(json.loads(brut)) <= set(E) | {"fichiers"}
        for mot in ("PSCH", "Pinnacle", "marché", '"p0"'):
            assert mot not in brut


def test_telechargements_caches_et_secours():
    appels = []

    def tel(url):
        appels.append(url)
        if "/F2.csv" in url:
            raise RuntimeError("panne")
        return ENTETE + "\n" + _ligne(url.split("/")[-1][:-4], dt.date(2025, 9, 1), "A", "B", 1, 0)
    doc = {"F1_2526": [["déjà"]]}
    n = D.charger_passees(doc, ["2526"], telecharger=tel, pause=0, journal=lambda *_: None)
    assert n == len(D.CO.DIVS) - 2 and doc["F1_2526"] == [["déjà"]] and "F2_2526" not in doc   # déjà au coffre : pas relu
    assert not any("/F1.csv" in u for u in appels) and all("football-data.co.uk/mmz4281/2526/" in u for u in appels)

    def panne(url):
        appels.append(url)
        raise RuntimeError("panne")
    appels.clear()
    assert D.charger_passees({}, ["2324", "2425"], telecharger=panne, pause=0, journal=lambda *_: None) == 0
    assert len(appels) == D.MAX_ECHECS                                                         # on n'insiste pas
    sec = {"F1_2627": [["copie"]], "E0_2627": [["copie"]]}
    cur = D.charger_en_cours("2627", sec, telecharger=panne, pause=0, journal=lambda *_: None)
    assert cur == sec                                                                          # la copie du coffre
    cur = D.charger_en_cours("2627", {"F1_2627": [[1], [2], [3]]}, telecharger=tel, pause=0, journal=lambda *_: None)
    assert cur["F1_2627"] == [[1], [2], [3]] and len(cur["E0_2627"]) == 1                      # fichier tronqué : la copie


# ------------------------------------------------------------------------------------------------ branchements
def test_rien_dans_le_depot_ni_dans_l_algo():
    code = (R / "foot" / "decalages_foot.py").read_text(encoding="utf-8")
    assert "import numpy" not in code and "scipy" not in code and "sklearn" not in code and "yaml" not in code
    assert "CO.BRUT, \"rapides.json\"" in code and "CO.ecrire" not in code and "CO.poser" not in code   # foot/brut : lu, jamais écrit
    assert 'CLE_PASSEES = "prive/foot/cotes/passees.json"' in code and 'DOSSIER_R2 = "prive/foot/decalages/"' in code
    for f in ("previsions_foot.py", "modele_foot.py", "modele_foot_v2.py", "pages_foot.py", "collecte_foot.py"):
        assert "decalages_foot" not in (R / "foot" / f).read_text(encoding="utf-8")            # l'algo n'est pas touché
    assert "lire_csv" in (R / "foot" / "collecte_foot.py").read_text(encoding="utf-8")
    assert not any("PSCH" in str(x) for x in D.CO.COLS)


def test_workflows():
    q = (R / ".github" / "workflows" / "foot_quotidien.yml").read_text(encoding="utf-8")
    i, j, k = q.index("- name: Prévisions (coffre R2)"), q.index("- name: Décalages du jour (coffre R2)"), q.index("- name: Pages Google du foot")
    assert i < j < k
    etape = q[j:k]
    assert "continue-on-error: true" in etape and "timeout-minutes: 8" in etape and "python foot/decalages_foot.py --r2" in etape
    for sct in ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_ENDPOINT"):
        assert f"{sct}: ${{{{ secrets.{sct} }}}}" in etape
    assert "git " not in etape and "/foot/" in q and "/scripts/r2_io.py" in q
    w = (R / ".github" / "workflows" / "foot_etude_decalages.yml").read_text(encoding="utf-8")
    nom = re.search(r"^name: (.+)$", w, re.M).group(1)
    assert ": " not in nom and "977" in nom
    assert "workflow_dispatch:" in w and "schedule:" not in w and "secrets." not in w
    assert "python foot/decalages_foot.py --rejeu" in w and "GITHUB_STEP_SUMMARY" in w
    assert "git fetch -q origin main" in w and "git reset -q --hard origin/main" in w and "git push origin HEAD:main" in w
    assert re.findall(r"git add -- (.+)", w) == ["foot/etude_decalages_foot.json"]              # rien d'autre n'est publié
    assert ".csv" not in w
    for t in (q, w):
        for l in re.findall(r"^\s*-? ?name: (.+)$", t, re.M):
            assert ": " not in l


def test_worker_et_page():
    k = (R / "workers" / "algo" / "worker.js").read_text(encoding="utf-8")
    assert "export const FOOT_DECALAGES = '/foot/decalages.json';" in k
    assert "if (chemin === FOOT_DECALAGES) return FOOT_DECALAGES_PUBLIC ? footDecalages(req, env)" in k   # 981 : retirée du site
    assert "export const FOOT_DECALAGES_PUBLIC = false;" in k
    assert "decalagesJour(req, env, 'prive/foot/decalages/')" in k
    assert "export const DECALAGES = '/dc/jour.json'" in k and "if (chemin === DECALAGES) return DECALAGES_PUBLIC ? decalagesJour(req, env)" in k   # 982
    f = (R / "algo" / "foot.html").read_text(encoding="utf-8")
    assert "fetch('/foot/decalages.json'" in f and "E.vue === 'decal' && DC_PUBLIC ? vueDecalages()" in f   # 981
    assert "const DC_PUBLIC = false;" in f and "grid-auto-flow:column;grid-auto-columns:minmax(0,1fr)" in f and '<button type="button" data-v="decal">' not in f.split('<nav class="nav-bas"')[1].split('</nav>')[0].replace('<!--', '\x00').split('\x00')[0]
    bloc = f[f.index("977 : les décalages du jour */\n//"):f.index("\nfunction rend() {")]
    for t in ("Les décalages du jour", "Today's gaps", "Les décalages tiennent-ils ?", "Do the gaps hold?", "Une information, pas un conseil",
              "Information, not advice", "Rien n'est conclu avant 30 cas.", "Un décalage offert chaque jour", "des fois au lieu de", "que leur cote ne l'annonce"):
        assert t in bloc, t
    for mot in INTERDITS + ("market", "markets", "stake", "bet", "parier", "pari"):
        assert not _present(mot, bloc), mot
    assert bloc.count("cote") == 3                    # la phrase d'explication, « sans aucune cote » et son commentaire


def test_page_rendue_node(tmp_path):
    f = (R / "algo" / "foot.html").read_text(encoding="utf-8")
    js = f[f.index("let DC, DC_CHARGE = false;"):f.index("\nfunction rend() {")]
    e = {"mid": "F1:2026-12-15:Forte:Adv1", "div": "F1", "comp": "Ligue 1", "debut": "2026-12-15T19:45Z", "dom": "Forte", "ext": "Adv1",
         "equipe": "Forte", "adv": "Adv1", "lieu": "dom", "role": "favori", "type": "tr", "q": "50–60", "n": 48, "v": 30, "reel": 62.5,
         "ann": 54.2, "pts": 8.3, "z": 2.4, "sens": "+"}
    lg = {"n": 40, "v": 22, "reel": 55.0, "ann": 48.0, "peu": False, "verdict": "tient", "pts": 7.0, "z": 2.1}
    bilan = {"depuis": "2026-12-14", "n": 3, "plus": {"n": 3, "v": 2, "reel": 66.7, "ann": 50.0, "peu": True}, "moins": None,
             "groupes": [{"g": "tr+", "fr": "Selon son % · plus souvent", "en": "x", "n": 3, "v": 2, "reel": 66.7, "ann": 50.0, "peu": True}]}
    rejeu = {"saisons": ["2324", "2627"], "matchs": 9000, "plus": lg, "moins": dict(lg, verdict="pas_net"), "groupes": [dict(lg, g="nul-", fr="Matchs nuls · moins souvent", en="x", verdict="inverse")]}
    autres = [{"debut": "2026-12-15T14:00Z", "div": "E0", "comp": "Premier League", "sens": "-", "pts": -9.1}]
    code = ("const EN=false,LOC='fr-FR',tx=(a,b)=>EN?b:a,esc=s=>String(s==null?'':s),LIEN_INSCR='/i',LIEN_CX='/c';"
            "const jourTxt=j=>j;let D={matchs:[{id:'F1:2026-12-15:Forte:Adv1'}]};const E={vue:'decal'};function rend(){}\n" + js +
            "\nconst e=" + json.dumps(e) + ",B=" + json.dumps(bilan) + ",R=" + json.dumps(rejeu) + ",A=" + json.dumps(autres) + ";"
            "const out={};"
            "DC={acces:'plus',liste:[e,Object.assign({},e,{type:'nul',q:'ext',sens:'-'}),Object.assign({},e,{type:'plus25',q:''}),Object.assign({},e,{type:'lieu',q:'outsider|ext'})],bilan:B,rejeu:R};out.plus=vueDecalages();"
            "DC={acces:'compte',offert:e,total:2,autres:A,bilan:B,rejeu:null};out.compte=vueDecalages();"
            "DC={compte:false};out.visiteur=vueDecalages();DC={vide:true};out.vide=vueDecalages();"
            "DC={acces:'plus',liste:[],bilan:{n:0,groupes:[]},rejeu:null};out.rien=vueDecalages();"
            "console.log(JSON.stringify(out));")
    p = tmp_path / "dc.js"
    p.write_text(code, encoding="utf-8")
    r = subprocess.run(["node", str(p)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert "Gagne <b>63 %</b> des fois au lieu de <b>54 %</b> annoncés, sur 48 matchs." in o["plus"]
    assert "Donnée entre 50 et 60 % de chances de gagner" in o["plus"] and "Fait match nul" in o["plus"] and "Plus de 2,5 buts" in o["plus"]
    assert "Outsider à l'extérieur" in o["plus"] and "Ses matchs à l'extérieur" in o["plus"] and 'data-match="F1:2026-12-15:Forte:Adv1"' in o["plus"]
    assert "peu de cas" in o["plus"] and "Saisons 2023-24 à 2026-27, 9000 matchs" in o["plus"]
    assert ">tient<" in o["plus"] and ">s'inverse<" in o["plus"] and ">pas d'écart net<" in o["plus"]
    assert "🎁 Offert" in o["compte"] and "1 autre décalage" in o["compte"] and "Premier League" in o["compte"] and 'href="/#plus"' in o["compte"]
    assert "Le rejeu historique" not in o["compte"] and "Les décalages tiennent-ils ?" in o["compte"]
    assert "Créer mon compte gratuit" in o["visiteur"] and "Forte" not in o["visiteur"] and 'href="/i"' in o["visiteur"]
    assert "Pas de décalage solide pour les matchs des prochaines 48 heures" in o["vide"]
    assert "Pas de décalage solide" in o["rien"] and "Le suivi en direct commence" in o["rien"]
    for v in o.values():
        assert "Une information, pas un conseil" in v and "undefined" not in v and "NaN" not in v
        for mot in INTERDITS:
            assert not _present(mot, v), mot


def test_journal_des_changements():
    J = json.loads((R / "simulateur" / "journal_changements.json").read_text(encoding="utf-8"))["changements"]
    e = [x for x in J if x.get("paquet") == "977"]
    assert len(e) == 1 and e[0]["date"] == "2026-12-14" and e[0]["statut"] == "site"
    q = e[0]["quoi"].lower()
    for mot in ("cote", "marché", "marche", "pinnacle", "value", "clôture", "closing", "oddspapi", "à jouer", "mise", "gain"):
        assert mot not in q, mot
    assert "une information, pas un conseil" in q and "30 matchs" in q
