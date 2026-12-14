#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
images_partage.py — IMAGE DE PARTAGE PAR MATCH (28/11/2026, paquet 537, Lucas : « plus de visibilité »).

Quand un lien de match est partagé (X, WhatsApp, SMS…), l'aperçu montre une carte au style du site au lieu de l'image
générique : les deux joueurs, le tournoi et la date ; et le % de l'algo SEULEMENT s'il est déjà public (match terminé :
il est dans le bilan). Un match à venir n'a jamais de % sur sa carte (même règle que sa page) : « Qui va gagner ? Le % de l'algo
est sur le site ». Format 1200 × 630 (le format des grands aperçus). Même entrée, même image (rien n'est renvoyé à R2
si rien n'a changé). Sans Pillow : aucune image, les pages gardent l'image générique.
"""
import os

L_W, L_H = 1200, 630
FOND_HAUT, FOND_BAS = (34, 20, 92), (14, 10, 36)
ENCRE, GRIS, BALLE = (244, 241, 255), (171, 163, 214), (212, 255, 58)
P1, P2 = (46, 230, 255), (255, 79, 174)
TEXTES = {
    'fr': {'verrou': "Qui va gagner ? Le % de l'algo est sur le site", 'gagne': '{n} a gagné', 'juste': "l'algo avait vu juste",
           'surprise': 'surprise', 'algo': "% de l'algo avant le match"},
    'en': {'verrou': "Who wins? The algorithm's % is on the site", 'gagne': '{n} won', 'juste': 'the algorithm called it',
           'surprise': 'upset', 'algo': "algorithm's % before the match"},
}
_POLICES = {}


def _police(racine, nom, taille):
    cle = (nom, taille)
    if cle in _POLICES:
        return _POLICES[cle]
    from PIL import ImageFont
    for p in (os.path.join(racine, 'algo', 'polices', nom + '.woff2'),
              '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        try:
            _POLICES[cle] = ImageFont.truetype(p, taille)
            return _POLICES[cle]
        except (OSError, ValueError):
            continue
    _POLICES[cle] = ImageFont.load_default()
    return _POLICES[cle]


def _ajuste(d, racine, nom, texte, taille, largeur):
    """La plus grande police (par pas de 4) qui fait tenir le texte dans la largeur."""
    while taille > 28:
        f = _police(racine, nom, taille)
        if d.textlength(texte, font=f) <= largeur:
            return f
        taille -= 4
    return _police(racine, nom, 28)


def disponible():
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False


def carte(chemin, racine, home, away, sous_titre, L='fr', p_home=None, gagnant=None, etiquette='TENNIS', texte_bas=None):
    """Écrit la carte PNG. p_home : % public seulement (None = à venir, aucun chiffre). gagnant : 'home' | 'away'.
    970 : texte_bas remplace la phrase du bas d'une carte sans % (foot : le résultat d'un match joué)."""
    from PIL import Image, ImageDraw
    t = TEXTES.get(L, TEXTES['fr'])
    if 'fond' not in _POLICES:
        f0 = Image.new('RGB', (L_W, L_H), FOND_BAS)
        d0 = ImageDraw.Draw(f0)
        for y in range(L_H):                                   # dégradé vertical, comme le haut de la page
            k = y / (L_H - 1)
            d0.line([(0, y), (L_W, y)], fill=tuple(round(a + (b - a) * k) for a, b in zip(FOND_HAUT, FOND_BAS)))
        _POLICES['fond'] = f0
    im = _POLICES['fond'].copy()
    d = ImageDraw.Draw(im)
    d.ellipse((60, 52, 92, 84), fill=BALLE)
    d.text((110, 46), 'GAME SET ALGO', font=_police(racine, 'bungee-400', 34), fill=ENCRE)
    f_et = _police(racine, 'barlow-600', 26)
    d.text((L_W - 60 - d.textlength(etiquette, font=f_et), 54), etiquette, font=f_et, fill=GRIS)
    d.text((60, 118), sous_titre, font=_ajuste(d, racine, 'barlow-600', sous_titre, 32, L_W - 120), fill=GRIS)
    avec_pc = isinstance(p_home, (int, float))
    larg_nom = (L_W - 120 - 260) if avec_pc else (L_W - 120)
    for i, (nom, coul) in enumerate(((home, P1), (away, P2))):
        y = 190 + i * 130
        f = _ajuste(d, racine, 'barlow-condensed-700', nom, 92, larg_nom)
        d.text((60, y), nom, font=f, fill=coul)
        if avec_pc:
            v = f"{round(100 * (p_home if i == 0 else 1 - p_home))} %" if L == 'fr' else f"{round(100 * (p_home if i == 0 else 1 - p_home))}%"
            fp = _police(racine, 'bungee-400', 80)
            d.text((L_W - 60 - d.textlength(v, font=fp), y + 4), v, font=fp, fill=coul)
    if avec_pc:
        x0, x1, y0 = 60, L_W - 60, 462
        xm = x0 + round((x1 - x0) * max(0.0, min(1.0, p_home)))
        d.rounded_rectangle((x0, y0, x1, y0 + 18), radius=9, fill=P2)
        d.rounded_rectangle((x0, y0, max(xm, x0 + 18), y0 + 18), radius=9, fill=P1)
        bas = t['algo']
        if gagnant in ('home', 'away'):
            n = home if gagnant == 'home' else away
            juste = (gagnant == 'home') == (p_home >= 0.5)
            bas = t['gagne'].format(n=n) + ' · ' + (t['juste'] if juste else t['surprise'])
        d.text((60, 500), bas, font=_ajuste(d, racine, 'barlow-600', bas, 34, L_W - 120), fill=ENCRE)
    else:
        bas = texte_bas or t['verrou']
        d.text((60, 470), bas, font=_ajuste(d, racine, 'barlow-600', bas, 40, L_W - 120), fill=BALLE)
    f_pied = _police(racine, 'barlow-600', 30)
    d.text((L_W - 60 - d.textlength('gamesetalgo.com', font=f_pied), 566), 'gamesetalgo.com', font=f_pied, fill=BALLE)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    # palette fixe (~15 Ko au lieu de ~45) : le fond en 48 teintes + les couleurs du site, sans tramage
    if 'palette' not in _POLICES:
        cols = [tuple(round(a + (b - a) * k / 47) for a, b in zip(FOND_HAUT, FOND_BAS)) for k in range(48)]
        cols += [ENCRE, GRIS, BALLE, P1, P2]
        for c in (ENCRE, GRIS, BALLE, P1, P2):                 # bords adoucis du texte : mélanges avec le fond
            for k in (1, 2, 3):
                for f in (FOND_HAUT, FOND_BAS, (24, 15, 64)):
                    cols.append(tuple(round(x + (y - x) * k / 4) for x, y in zip(f, c)))
        pal = Image.new('P', (1, 1))
        flat = [v for c in cols[:256] for v in c]
        pal.putpalette(flat + flat[-3:] * (256 - len(flat) // 3))
        _POLICES['palette'] = pal
    im.quantize(palette=_POLICES['palette'], dither=Image.Dither.NONE).save(chemin, 'PNG', compress_level=9)
    return chemin
