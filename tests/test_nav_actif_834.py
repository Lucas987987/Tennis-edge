# -*- coding: utf-8 -*-
"""Paquet 834 — la rubrique où l'on est, en surbrillance dans la barre du bas (tennis et basket)."""
import pathlib

R = pathlib.Path(__file__).resolve().parent.parent
I = (R / 'algo/index.html').read_text(encoding='utf-8')
B = (R / 'algo/basket.html').read_text(encoding='utf-8')


def test_tennis():
    assert 'function navActive(k)' in I and ".nav-bas a.actif{" in I and ".nav-bas a.actif:not(.centre) .i{" in I
    assert "addEventListener('scroll', () => { if (!att)" in I and "navActive(k); NAV_FIGE = Date.now() + 1200;" in I
    for k in ("y('plus') < h * 0.45", "y('bilan-h') < h * 0.45", "document.querySelector('.fiche .qa')"):
        assert k in I


def test_basket():
    assert '.nav-bas [aria-current="page"]:not(.centre) .i{' in B and '.nav-bas .centre[aria-current="page"] .i{' in B
