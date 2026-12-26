# -*- coding: utf-8 -*-
"""Paquet 1103 (21/12/2026, Lucas : « Oui pour les trois ») — la ligne « 🎯 Radar de l'algo » du brouillon X foot du
matin (foot/post_foot.py) : au plus 2 cartes du jour, les plus sûres, une par match, critère + % + preuve courte ;
≤ 280 caractères par post (longueur X : un lien vaut 23, un émoji 2), dans le post s'il y tient sinon en 2e post du fil ;
aucun mot interdit ; rien sans carte ; le lien gamesetalgo.com/foot/radar dans la réponse. Données synthétiques ; aucun
réseau ; rien n'est écrit dans le dépôt."""
import datetime as dt
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, "foot"))
sys.path.insert(0, os.path.join(R, "basket"))
import post_foot as PF  # noqa: E402
import post_offerts as PO  # noqa: E402

UTC = dt.timezone.utc
MAINTENANT = dt.datetime(2026, 12, 21, 8, 23, tzinfo=UTC)          # 9 h 23 à Paris
JOUR, HIER = "2026-12-21", "2026-12-20"
INTERDITS = r"(?i)\b(cotes?|pari|parier|pariez|march[ée]s?|pinnacle|value|mises?|miser|misez|bookmakers?)\b"


def carte(m, dom, ext, h, lib, p, avance=0.2, tranche="70-80", n=1240, realise=74.2, verrou=False, jour="2026-12-21"):
    c = {"id": f"{m}|x{p}", "m": m, "div": "D1", "debut": f"{jour}T{h}:00Z", "dom": dom, "ext": ext, "p": p, "avance": avance,
         "lib": {"fr": lib, "en": lib}, "preuve": {"tranche": tranche, "n": n, "realise": realise}}
    if verrou:
        c = {"m": m, "div": "D1", "debut": c["debut"], "dom": dom, "ext": ext, "verrou": True}
    return c


def doc(offerts=("F1:a", "F1:b"), cartes=None):
    ms = [{"id": "F1:a", "div": "F1", "comp": "Ligue 1", "debut": "2026-12-21T20:00Z", "dom": "Lens", "ext": "Nantes",
           "p": {"1n2": {"1": 0.58, "N": 0.25, "2": 0.17}}},
          {"id": "F1:b", "div": "F1", "comp": "Ligue 1", "debut": "2026-12-21T18:00Z", "dom": "Rennes", "ext": "Lyon",
           "p": {"1n2": {"1": 0.48, "N": 0.25, "2": 0.27}}}]
    C = cartes if cartes is not None else [
        carte("D1:h", "Hoffenheim", "Bayern Munich", "20", "Victoire de Bayern Munich", 0.78, 0.30),
        carte("D1:h", "Hoffenheim", "Bayern Munich", "20", "Plus de 2,5 buts", 0.80, 0.20, "80-90", 900, 81.0),   # même match
        carte("F1:c", "Brest", "Metz", "19", "Brest ou nul", 0.70, 0.15, "70-80", 2210, 71.4),
        carte("F1:d", "Nice", "Lille", "09", "Victoire de Nice", 0.90, 0.30),                 # 10 h à Paris : pas encore commencé à 9 h 23
        carte("F1:e", "Lorient", "Caen", "19", "Victoire de Lorient", 0.95, 0.40, jour="2026-12-22"),   # demain : pas du jour
        carte("F1:f", "Metz", "Brest", "19", "", 0.99, verrou=True)]                          # verrouillée : ignorée
    return {"matchs": ms, "offerts": list(offerts), "radar": {"cartes": C}}


def posts(brouillon):
    """Les posts d'un brouillon (sans la réponse) : 1 ou 2 (fil)."""
    corps = brouillon.split("↪️")[0]
    if "— Post 2/2" in corps:
        a, b = corps.split("— Post 2/2 (en fil sous le premier) —\n")
        return [a.replace("— Post 1/2 —\n", "").strip(), b.strip()]
    return [corps.strip()]


def test_cartes_du_jour_les_plus_sures_une_par_match():
    C = PF.cartes_radar(doc(), JOUR, MAINTENANT)
    assert [c["m"] for c in C] == ["F1:d", "D1:h", "F1:c"]                                   # Nice 90 %, puis Hoffenheim
    assert C[1]["lib"]["fr"] == "Plus de 2,5 buts"                                          # la plus sûre du match
    C2 = PF.cartes_radar(doc(), JOUR, dt.datetime(2026, 12, 21, 9, 30, tzinfo=UTC))
    assert [c["m"] for c in C2] == ["D1:h", "F1:c"]                                          # commencé : plus là
    assert PF.preuve_courte(C[1]) == "81 % de réussite sur 900 matchs à 80–90 %"
    assert PF.preuve_courte({"preuve": {}}) == ""


def test_post_du_matin_avec_le_radar():
    titre, b = PF.brouillon_matin(doc(), JOUR, HIER, MAINTENANT)
    P = posts(b)
    for p in P:
        assert PO.longueur_x(p) <= 280, (PO.longueur_x(p), p)
        assert "gamesetalgo.com" not in p                                                    # les liens dans la réponse
    tout = "\n".join(P)
    assert "🎯 Radar de l'algo" in tout and tout.count("• ") <= 2
    assert "Nice – Lille" in tout and "Plus de 2,5 buts, 80 %" in tout and "Victoire de Bayern Munich" not in tout
    assert "(preuve : 81 % de réussite sur 900 matchs à 80–90 %)" in tout
    assert "Lens – Nantes" in P[0]                                                           # le post de toujours, en tête
    rep = b.split("↪️")[1]
    assert "https://gamesetalgo.com/foot/radar" in rep and "https://gamesetalgo.com/foot\n" in rep and PO.ESSAI_X in rep
    assert not re.search(INTERDITS, b.replace("sans aucune cote", "")), b
    assert not PO.mots_interdits(b.replace("sans aucune cote", ""))


def test_dans_le_post_s_il_y_tient_sinon_second_post():
    # un seul match offert : le radar complet tient dans le post
    titre, b = PF.brouillon_matin(doc(offerts=("F1:a",), cartes=[carte("F1:c", "Brest", "Metz", "19", "Brest ou nul", 0.7)]),
                                  JOUR, HIER, MAINTENANT)
    P = posts(b)
    assert len(P) == 1 and "🎯 Radar de l'algo" in P[0] and PO.longueur_x(P[0]) <= 280 and "fil" not in titre
    # deux matchs offerts + deux cartes avec preuve : trop long pour un post → 2e post du fil, jamais amputé
    titre, b = PF.brouillon_matin(doc(), JOUR, HIER, MAINTENANT)
    P = posts(b)
    assert len(P) == 2 and "fil de 2 posts" in titre and P[1].startswith("🎯 Radar de l'algo")
    assert P[1].count("(preuve :") == 2 and all(PO.longueur_x(p) <= 280 for p in P)


def test_rien_sans_carte_et_post_inchange():
    sans = doc(cartes=[])
    titre, b = PF.brouillon_matin(sans, JOUR, HIER, MAINTENANT)
    assert "Radar" not in b and "/foot/radar" not in b
    assert b == PO.brouillon_x(PF.post(sans, JOUR, HIER), "Et vous, vous voyez quoi ce soir ?")   # le post du 958, tel quel
    d = doc(cartes=[])
    del d["radar"]
    assert "Radar" not in PF.brouillon_matin(d, JOUR, HIER, MAINTENANT)[1]
    assert PF.brouillon_matin({"matchs": [], "offerts": []}, JOUR, HIER, MAINTENANT) is None
    # aucune carte du jour (demain seulement) : rien
    assert PF.bloc_radar(doc(cartes=[carte("F1:e", "A", "B", "19", "Victoire de A", 0.9, jour="2026-12-22")]), JOUR, MAINTENANT) is None


def test_radar_seul_sans_match_offert():
    titre, b = PF.brouillon_matin(doc(offerts=()), JOUR, HIER, MAINTENANT)
    P = posts(b)
    assert len(P) == 1 and P[0].startswith("🎯 Radar de l'algo") and PO.longueur_x(P[0]) <= 280
    assert "https://gamesetalgo.com/foot/radar" in b.split("↪️")[1]


def test_mot_interdit_carte_ecartee_et_longueur_bornee():
    C = [carte("F1:v", "Value FC", "Mise United", "19", "Victoire de Value FC", 0.95),
         carte("F1:c", "Brest", "Metz", "19", "Brest ou nul", 0.70)]
    t = PF.bloc_radar(doc(cartes=C), JOUR, MAINTENANT)
    assert "Value" not in t and "Brest – Metz" in t
    # des noms très longs : une seule carte, puis sans preuve, toujours ≤ 280
    L = "Équipe au nom vraiment très long"
    C = [carte(f"F1:{i}", L + str(i), L, "19", "Victoire de " + L, 0.9 - i / 100) for i in range(2)]
    t = PF.bloc_radar(doc(cartes=C), JOUR, MAINTENANT)
    assert t and PO.longueur_x(t) <= 280 and t.count("• ") == 1


def test_regle_ecrite_et_branchement():
    src = open(os.path.join(R, "foot", "post_foot.py"), encoding="utf-8").read()
    assert "1103 (21/12/2026" in src and "RADAR_X = 2" in src and 'LIEN_RADAR = "https://gamesetalgo.com/foot/radar"' in src
    assert "B = brouillons_du_matin(doc, jour, hier)" in src          # 1123 : le radar part dans un second message
    assert not re.search(r"march[ée]|pin[n]acle|\bva[l]ue\b", src, re.I)
    for lib in ("yaml", "PIL", "sklearn", "scipy"):
        assert not re.search(rf"^\s*(?:import|from)\s+{lib}\b", src, flags=re.M), lib
