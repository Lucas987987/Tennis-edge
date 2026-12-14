# -*- coding: utf-8 -*-
"""Paquet 971 : la grande liste des domaines jetables (scripts/jetables.py) et son workflow."""
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "scripts"))
import jetables as J  # noqa: E402


def test_construire():
    L = J.construire(["yopmail.com", "gmail.com", "edu.pl", "x.y", "Bad Domain", "nodot"], ["x.y"], ["securemail.edu.pl"])
    assert L == ["securemail.edu.pl", "yopmail.com"]                     # jamais gmail ni tout « .edu.pl »
    assert "securemail.edu.pl" in J.maison()
    assert {"gmail.com", "orange.fr", "outlook.com", "edu.pl"} <= J.JAMAIS


def test_workflow_et_textes():
    y = open(os.path.join(R, ".github", "workflows", "comptes_jetables.yml"), encoding="utf-8").read()
    assert "python scripts/jetables.py" in y and "/scripts/jetables_maison.txt" in y and "workflow_dispatch" in y
    i = open(os.path.join(R, "algo", "index.html"), encoding="utf-8").read()
    assert "'email_jetable', 'desactive'].includes(Q.get('google'))" in i
    assert i.count("gg_err_desactive:") == 2 and i.count(", desactive:'") == 2
    w = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
    assert "balayageQuotidien(env).catch(() => null)" in w
