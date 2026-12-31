#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
carte_saison.py — paquet 1236 (31/12/2026, Lucas : « regarde TennisStack… qu'est-ce que l'on loupe ? », d'après la carte
« season review » de PBTennis). La CARTE « SAISON » d'un joueur, à partager sur X : bilan, salle / extérieur, après avoir
gagné ou perdu le 1er set, sets décisifs, contre les tranches du classement ACTUEL de l'adversaire, titres, et ce que l'algo
annonçait sur ses matchs (vainqueurs trouvés, bilan public).
JAMAIS de ROI, de cote ni de conseil (règle du site) : des faits seulement. Format 1080 × 1350 (portrait, X / Instagram).
Écrite par scripts/pages_seo.py dans partage/saison/<slug>.png pour les joueurs classés (top 50 ATP et WTA) qui ont au
moins 15 matchs dans la saison ; sans Pillow : aucune image.
"""
import os

import images_partage as IP

W, H = 1080, 1350
TX = {
    'fr': {'saison': 'SAISON {a}', 'bilan': 'BILAN', 'victoires': 'de victoires', 'rang': 'N° {r} mondial', 'salle': 'EN SALLE',
           'ext': 'EN EXTÉRIEUR', 'set1g': 'APRÈS AVOIR GAGNÉ LE 1ER SET', 'set1p': 'APRÈS AVOIR PERDU LE 1ER SET', 'dec': 'SETS DÉCISIFS',
           'contre': 'CONTRE {t}', 'titres': 'TITRES', 'algo': "L'ALGO SUR SES MATCHS", 'algo_v': '{k} vainqueurs trouvés sur {n}',
           'pied': 'gamesetalgo.com · des faits, pas de conseil', 'tr': {'1-10': 'LE TOP 10', '11-50': 'LES N° 11 À 50', '51-100': 'LES N° 51 À 100'}},
    'en': {'saison': '{a} SEASON', 'bilan': 'RECORD', 'victoires': 'win rate', 'rang': 'World No. {r}', 'salle': 'INDOOR',
           'ext': 'OUTDOOR', 'set1g': 'AFTER WINNING SET 1', 'set1p': 'AFTER LOSING SET 1', 'dec': 'DECIDING SETS',
           'contre': 'VS {t}', 'titres': 'TITLES', 'algo': 'THE ALGO ON HIS MATCHES', 'algo_v': '{k} winners called out of {n}',
           'pied': 'gamesetalgo.com · facts, not advice', 'tr': {'1-10': 'TOP 10', '11-50': 'NO. 11-50', '51-100': 'NO. 51-100'}},
}


def lignes(S, L='fr'):
    """Les cases de la carte (texte du titre, valeur) à partir de outils_tennis.saison : testable sans Pillow."""
    t = TX[L]
    vd = lambda x: f'{x[0]}–{x[1]}'  # noqa: E731
    out = []
    for cle, tit in (('salle', t['salle']), ('exterieur', t['ext']), ('apres_set1_gagne', t['set1g']),
                     ('apres_set1_perdu', t['set1p']), ('sets_decisifs', t['dec'])):
        if sum(S[cle]):
            out.append((tit, vd(S[cle])))
    for tr, x in S['contre'].items():
        if tr in t['tr'] and sum(x):
            out.append((t['contre'].format(t=t['tr'][tr]), vd(x)))
    if S.get('titres'):
        out.append((t['titres'], str(S['titres'])))
    return out


def carte(chemin, racine, nom, S, L='fr', rang=None, algo=None):
    """Écrit la carte PNG. algo : (trouvés, n) sur ses matchs analysés de la saison (bilan public) ou None."""
    from PIL import Image, ImageDraw
    t = TX[L]
    im = Image.new('RGB', (W, H), IP.FOND_BAS)
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * k) for a, b in zip(IP.FOND_HAUT, IP.FOND_BAS)))
    d.ellipse((60, 58, 96, 94), fill=IP.BALLE)
    d.text((112, 56), 'GAME SET ALGO', font=IP._police(racine, 'bungee-400', 36), fill=IP.ENCRE)
    d.text((60, 130), nom.upper(), font=IP._ajuste(d, racine, 'bungee-400', nom.upper(), 84, W - 120), fill=IP.ENCRE)
    d.text((60, 240), t['saison'].format(a=S['annee']) + (f'  ·  {t["rang"].format(r=rang)}' if rang else ''),
           font=IP._police(racine, 'barlow-600', 36), fill=IP.BALLE)
    f_big, f_lab = IP._police(racine, 'bungee-400', 96), IP._police(racine, 'barlow-600', 30)
    d.text((60, 310), f'{S["v"]}–{S["d"]}', font=f_big, fill=IP.P1)
    d.text((60, 425), t['bilan'], font=f_lab, fill=IP.GRIS)
    if S.get('pct') is not None:
        d.text((560, 310), f'{S["pct"]} %' if L == 'fr' else f'{S["pct"]}%', font=f_big, fill=IP.P2)
        d.text((560, 425), t['victoires'], font=f_lab, fill=IP.GRIS)
    y = 500
    f_t, f_v = IP._police(racine, 'barlow-600', 30), IP._police(racine, 'bungee-400', 54)
    cases = lignes(S, L)
    for i, (tit, val) in enumerate(cases[:8]):
        x0, y0 = (60 if i % 2 == 0 else 560), y + (i // 2) * 150
        d.rounded_rectangle((x0, y0, x0 + 460, y0 + 128), radius=22, outline=IP.GRIS, width=2)
        d.text((x0 + 22, y0 + 14), tit, font=IP._ajuste(d, racine, 'barlow-600', tit, 30, 420), fill=IP.GRIS)
        d.text((x0 + 22, y0 + 54), val, font=f_v, fill=IP.ENCRE)
    if algo and algo[1]:
        ya = y + ((min(len(cases), 8) + 1) // 2) * 150 + 10
        d.text((60, ya), t['algo'], font=f_t, fill=IP.BALLE)
        d.text((60, ya + 40), t['algo_v'].format(k=algo[0], n=algo[1]), font=IP._police(racine, 'barlow-600', 40), fill=IP.ENCRE)
    d.text((60, H - 70), t['pied'], font=IP._police(racine, 'barlow-600', 28), fill=IP.GRIS)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    im.save(chemin, 'PNG', optimize=True)
