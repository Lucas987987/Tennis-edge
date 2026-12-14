# -*- coding: utf-8 -*-
"""Paquet 970 : foot — images de partage par match et pages « statistiques » par championnat."""
import datetime as dt
import os
import re
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))
import cartes_foot as CF  # noqa: E402
import pages_foot as PF  # noqa: E402

AUJ = dt.date.today()
M = [{"id": "F1:a", "div": "F1", "comp": "Ligue 1", "date": AUJ.isoformat(), "heure": "", "debut": AUJ.isoformat() + "T20:00Z",
      "dom": "Paris SG", "ext": "Lens", "fini": True, "score": [2, 2], "p": {"1n2": {"1": .6, "N": .25, "2": .15}}},
     {"id": "F1:b", "div": "F1", "comp": "Ligue 1", "date": AUJ.isoformat(), "heure": "", "debut": "2099-01-01T20:00Z",
      "dom": "Lyon", "ext": "Nice", "p": {"1n2": {"1": .5, "N": .3, "2": .2}}},
     {"id": "F1:c", "div": "F1", "comp": "Ligue 1", "date": "2000-01-01", "heure": "", "debut": "2000-01-01T20:00Z",
      "dom": "A", "ext": "B", "fini": True, "score": [1, 0]}]


def test_cartes_sans_pourcentage():
    S = CF.specs(M, PF.chemin_match, PF.quand, AUJ)
    assert len(S) == 4                                                    # 2 matchs récents × 2 langues (l'ancien : non)
    fr = {p: x for (L, p), x in S.items() if L == "fr"}
    joue = fr[PF.chemin_match(M[0])]
    assert joue["bas"] == "Match nul 2-2 · surprise" and joue["chemin"].startswith("partage/foot/ligue-1-")
    assert fr[PF.chemin_match(M[1])]["bas"] is None                       # à venir : la phrase « Qui va gagner ? »
    assert all("%" not in (x["bas"] or "") for x in S.values())          # jamais de %
    assert CF.bas_resultat({**M[0], "score": [1, 0]}, "en") == "Paris SG won 1-0 · the algorithm called it"


def test_pages_statistiques():
    pages = PF.construire({"matchs": [], "championnats": {"F1": {"publiables": ["1n2"]}}})
    t = pages["foot/ligue-1/statistiques.html"]
    assert "Les deux marquent" in t and "Corners pour" in t and "/foot/equipe/ligue-1-" in t
    assert "en/foot/ligue-1/statistiques.html" in pages
    assert "/foot/ligue-1/statistiques" in pages["foot/ligue-1.html"]
    w = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
    rx = re.search(r"export const PAGES_FOOT = /(.+)/;", w).group(1).replace("\\/", "/")
    assert re.fullmatch(rx, "/foot/ligue-1/statistiques") and re.fullmatch(rx, "/en/foot/liga/statistiques")
    assert "|basket|nba|foot)" in w                                       # /partage/foot/…png servi


def test_workflow_970():
    y = open(os.path.join(R, ".github", "workflows", "foot_quotidien.yml"), encoding="utf-8").read()
    assert "pip install --quiet numpy pillow" in y and "/scripts/images_partage.py" in y and "/basket/cartes_basket.py" in y
    assert "/algo/polices/" in y
