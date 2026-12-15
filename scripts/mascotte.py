#!/usr/bin/env python3
"""Mascotte « Algo » — version e-sport (paquet 563, 29/11/2026). Lucas : « percutant et classe », « moins enfantin »,
puis « ça ça me plaît, on fait ça ». Emblème façon équipe e-sport : aplats francs et ombre en deux tons, contour épais
bleu nuit + liseré blanc, yeux-lames lumineux sous l'ombre du bandeau (couleur = humeur : cyan, or en victoire, rose en
revanche), bandeau sombre au liseré vert et emblème au double chevron, raquette en sautoir. Lettrage « ALGO » dessiné
en polygones (aucune police). Aucune image extérieure ni script ; ce script écrit les poses dans algo/mascotte/.

Usage : python3 scripts/mascotte.py [dossier]   (par défaut algo/mascotte)
"""
import math
import os
import sys

VIOLET = '#3B2BB8'
NAVY, LIME, LIME2, LIME3, PINK, CYAN, GOLD = '#0E0A24', '#D4FF3A', '#A6CC14', '#7A9A00', '#FF3D9A', '#2EE6FF', '#FFC93C'

DEFS = f'''<defs>
<filter id="contour" x="-20%" y="-20%" width="140%" height="140%">
 <feMorphology in="SourceAlpha" operator="dilate" radius="5" result="a"/><feFlood flood-color="{NAVY}"/><feComposite in2="a" operator="in" result="n"/>
 <feMorphology in="SourceAlpha" operator="dilate" radius="10" result="b"/><feFlood flood-color="#FFFFFF"/><feComposite in2="b" operator="in" result="w"/>
 <feMerge><feMergeNode in="w"/><feMergeNode in="n"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<filter id="lueur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<clipPath id="boule"><circle cx="200" cy="200" r="112"/></clipPath>
<clipPath id="oeilg"><path d="M120 188 L180 198 Q172 218 150 218 Q126 214 120 188 Z"/></clipPath>
<clipPath id="oeild"><path d="M280 188 L220 198 Q228 218 250 218 Q274 214 280 188 Z"/></clipPath>
</defs>'''

def bandeau_pans():
    return (f'<path d="M100 148 C76 132 58 116 30 116 L48 134 L20 142 C50 150 74 164 96 172 Z" fill="#1E1747" stroke="{NAVY}" stroke-width="6" stroke-linejoin="round"/>'
            f'<path d="M92 140 C72 132 60 126 44 124" fill="none" stroke="{LIME}" stroke-width="3" stroke-linecap="round"/>'
            f'<path d="M98 164 C76 172 54 186 24 186 L42 198 L18 212 C54 210 80 196 104 184 Z" fill="#2B2163" stroke="{NAVY}" stroke-width="6" stroke-linejoin="round"/>')

def tete(yeux=CYAN, bouche='coin', regard=(0, 0)):
    """v12 : moins enfantin — l'ombre du bandeau tombe sur les yeux, des yeux-lames lumineux sans pupille ronde,
    une bouche courte et ferme ; bandeau sombre au liseré vert, l'éclat de rose réservé aux accessoires."""
    coutures = ''.join(f'<path d="{d}" fill="none" stroke="{NAVY}" stroke-width="17" stroke-linecap="round"/><path d="{d}" fill="none" stroke="#F2F4E8" stroke-width="9" stroke-linecap="round"/>'
                       for d in ('M92 110 C152 152 152 250 94 292', 'M308 110 C248 152 248 250 306 292'))
    balle = (f'<circle cx="200" cy="200" r="112" fill="{LIME2}"/>'
             f'<g clip-path="url(#boule)"><circle cx="184" cy="182" r="110" fill="{LIME}"/>'
             f'<path d="M86 240 A118 118 0 0 0 300 292 A112 112 0 0 1 86 240 Z" fill="{LIME3}" opacity=".6"/>'
             f'<g stroke="{LIME3}" stroke-width="3" stroke-linecap="round" opacity=".7">' + ''.join(f'<line x1="{240+i*12}" y1="{300-i*6}" x2="{262+i*12}" y2="{282-i*6}"/>' for i in range(5)) + '</g>'
             f'{coutures}'
             f'<path d="M84 160 Q200 128 316 160 L316 214 Q200 192 84 214 Z" fill="#4E6400" opacity=".55"/>'
             f'<path d="M300 150 A112 112 0 0 1 296 252" fill="none" stroke="{CYAN}" stroke-width="5" stroke-linecap="round" opacity=".85"/>'
             f'<path d="M124 120 Q146 100 176 96 Q150 112 136 132 Z" fill="#FFFFFF" opacity=".85"/></g>')
    bandeau = (f'<path d="M90 142 Q200 104 310 142 L312 174 Q200 136 88 174 Z" fill="#1E1747" stroke="{NAVY}" stroke-width="6" stroke-linejoin="round"/>'
               f'<path d="M92 160 Q200 122 310 160" fill="none" stroke="{LIME}" stroke-width="4"/>'
               f'<path d="M108 146 Q200 116 292 146" fill="none" stroke="#4A3F8A" stroke-width="3" stroke-linecap="round"/>'
               f'<g transform="translate(200 132)"><path d="M0 -14 L12 -7 L12 7 L0 14 L-12 7 L-12 -7 Z" fill="{LIME}"/>'
               f'<path d="M-6 5 L0 -3 L6 5" fill="none" stroke="{NAVY}" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></g>')
    gx, gy = regard
    yg = f'M118 {194+gy} L186 {202+gy} L178 {214+gy} L130 {212+gy} Z'
    yd = f'M282 {194+gy} L214 {202+gy} L222 {214+gy} L270 {212+gy} Z'
    oeils = (f'<g fill="{NAVY}" stroke="{NAVY}" stroke-width="12" stroke-linejoin="round"><path d="{yg}"/><path d="{yd}"/></g>'
             f'<g fill="{yeux}" filter="url(#lueur)"><path d="{yg}"/><path d="{yd}"/></g>'
             f'<g fill="#FFFFFF"><path d="M134 {203+gy} L176 {207+gy} L172 {210+gy} L138 {209+gy} Z"/><path d="M266 {203+gy} L224 {207+gy} L228 {210+gy} L262 {209+gy} Z"/></g>')
    sourcils = (f'<path d="M108 172 L192 194 L186 204 L112 186 Z" fill="{NAVY}" stroke="{NAVY}" stroke-width="4" stroke-linejoin="round"/>'
                f'<path d="M292 172 L208 194 L214 204 L288 186 Z" fill="{NAVY}" stroke="{NAVY}" stroke-width="4" stroke-linejoin="round"/>')
    if bouche == 'coin':     # trait court, assuré, relevé d'un côté
        b = f'<path d="M184 254 L222 250 Q232 248 238 240" fill="none" stroke="{NAVY}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
    elif bouche == 'cri':    # rugissement à l'impact, mâchoire anguleuse
        b = (f'<path d="M168 240 L244 236 L232 284 L182 286 Z" fill="{NAVY}" stroke="{NAVY}" stroke-width="5" stroke-linejoin="round"/>'
             f'<path d="M174 244 L238 240 L236 250 L176 253 Z" fill="#F2F4E8"/><path d="M186 278 L228 276 L227 281 L187 282 Z" fill="#F2F4E8"/>')
    else:                    # mâchoire serrée
        b = (f'<path d="M176 248 L236 244 L234 262 L178 264 Z" fill="#F2F4E8" stroke="{NAVY}" stroke-width="5" stroke-linejoin="round"/>'
             f'<path d="M177 255 L235 253" stroke="{NAVY}" stroke-width="3"/><g stroke="{NAVY}" stroke-width="2.5"><line x1="196" y1="247" x2="196" y2="262"/><line x1="216" y1="246" x2="216" y2="262"/></g>')
    return bandeau_pans() + balle + bandeau + oeils + sourcils + b

def raquette(ang=38, cx=200, cy=200, coul=PINK):
    cordes = ''.join(f'<line x1="{cx-40+i*10}" y1="{cy-170}" x2="{cx-40+i*10}" y2="{cy-30}"/>' for i in range(9)) + \
             ''.join(f'<line x1="{cx-50}" y1="{cy-160+i*12}" x2="{cx+50}" y2="{cy-160+i*12}"/>' for i in range(12))
    return (f'<g transform="rotate({ang} {cx} {cy})"><clipPath id="tamis{ang}"><ellipse cx="{cx}" cy="{cy-100}" rx="46" ry="64"/></clipPath>'
            f'<rect x="{cx-11}" y="{cy-36}" width="22" height="200" rx="9" fill="{NAVY}"/><rect x="{cx-11}" y="{cy+70}" width="22" height="90" rx="9" fill="{coul}" stroke="{NAVY}" stroke-width="5"/>'
            f'<path d="M{cx-14} {cy-40} L{cx} {cy-10} L{cx+14} {cy-40}" fill="none" stroke="{NAVY}" stroke-width="10" stroke-linejoin="round"/>'
            f'<ellipse cx="{cx}" cy="{cy-100}" rx="50" ry="68" fill="{NAVY}" opacity=".55"/><g clip-path="url(#tamis{ang})" stroke="#FFFFFF" stroke-width="1.6" opacity=".75">{cordes}</g>'
            f'<ellipse cx="{cx}" cy="{cy-100}" rx="54" ry="72" fill="none" stroke="{NAVY}" stroke-width="20"/>'
            f'<ellipse cx="{cx}" cy="{cy-100}" rx="54" ry="72" fill="none" stroke="{coul}" stroke-width="10"/>'
            f'<path d="M{cx-40} {cy-140} Q{cx-20} {cy-176} {cx+16} {cy-170}" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round" opacity=".8"/></g>')

LETTRES = {
    'A': 'M0 60 L16 0 L32 0 L48 60 L33 60 L30 48 L18 48 L15 60 Z M21 36 L27 36 L24 22 Z',
    'L': 'M0 0 L14 0 L14 46 L40 46 L40 60 L0 60 Z',
    'G': 'M8 0 L44 0 L44 14 L15 14 L15 46 L30 46 L30 38 L23 38 L23 26 L44 26 L44 52 L36 60 L8 60 L0 52 L0 8 Z',
    'O': 'M8 0 L38 0 L46 8 L46 52 L38 60 L8 60 L0 52 L0 8 Z M15 14 L15 46 L31 46 L31 14 Z',
}

def lettrage(mot='ALGO', x=200, y=300, h=60):
    larg = {'A': 48, 'L': 40, 'G': 44, 'O': 46}
    total = sum(larg[c] for c in mot) + 8 * (len(mot) - 1)
    cur, out = -total / 2, ''
    for c in mot:
        out += f'<path d="{LETTRES[c]}" transform="translate({cur:.1f} 0)" fill-rule="evenodd"/>'
        cur += larg[c] + 8
    k = h / 60
    plaque = (f'<path d="M{-total/2-34} 6 L{total/2+44} 6 L{total/2+30} 72 L{-total/2-48} 72 Z" fill="#1E1747" stroke="{NAVY}" stroke-width="6" stroke-linejoin="round"/>'
              f'<path d="M{-total/2-30} 64 L{total/2+32} 64" stroke="{LIME}" stroke-width="4"/>')
    return (f'<g transform="translate({x} {y}) scale({k}) skewX(-12)">{plaque}'
            f'<g transform="translate(0 9)" fill="{NAVY}" stroke="{NAVY}" stroke-width="10" stroke-linejoin="round">{out}</g>'
            f'<g transform="translate(0 9)" fill="#FFFFFF">{out}</g></g>')

def entaille(x, y, l, ang, coul=CYAN, ep=9):
    a = math.radians(ang)
    return (f'<path d="M{x:.1f} {y:.1f} L{x + l*math.cos(a):.1f} {y + l*math.sin(a):.1f}" stroke="{coul}" stroke-width="{ep}" stroke-linecap="round"/>')

def place(t, x=200, y=200, s=1.0, rot=0):
    return f'<g transform="translate({x} {y}) rotate({rot}) scale({s}) translate(-200 -200)">{t}</g>'

def embleme():
    traits = entaille(30, 300, 80, -32, CYAN) + entaille(40, 330, 60, -32, LIME) + entaille(318, 96, 56, -32, CYAN, 7)
    return place(f'<g filter="url(#contour)">{raquette(38, 222, 232, VIOLET)}{traits}{place(tete(), 196, 206, 1.08)}</g>', 206, 200, .84)

def smash():
    traits = (entaille(10, 150, 110, 0, CYAN) + entaille(0, 200, 90, 0, LIME) + entaille(16, 250, 100, 0, CYAN) + entaille(40, 290, 60, 0, PINK, 7))
    impact = ''.join(entaille(318 + 12*math.cos(math.radians(a)), 96 + 12*math.sin(math.radians(a)), 30, a, GOLD, 7) for a in (-70, -30, 10))
    return place(f'<g filter="url(#contour)">{traits}{raquette(48, 262, 246, PINK)}{place(tete(bouche="cri", regard=(5, -3)), 186, 212, 1.05, -10)}{impact}</g>', 214, 206, .82)

def victoire():
    couronne = (f'<path d="M150 72 L162 30 L184 58 L200 20 L216 58 L238 30 L250 72 Z" fill="{GOLD}" stroke="{NAVY}" stroke-width="6" stroke-linejoin="round"/>'
                f'<rect x="148" y="68" width="104" height="16" rx="4" fill="{GOLD}" stroke="{NAVY}" stroke-width="6"/>'
                f'<g fill="#FFFFFF"><circle cx="200" cy="40" r="4"/><circle cx="164" cy="44" r="3"/><circle cx="236" cy="44" r="3"/></g>')
    eclats = ''.join(entaille(200 + 160*math.cos(math.radians(a)), 214 + 160*math.sin(math.radians(a)), 30, a, GOLD, 8) for a in (200, 230, 310, 340, 160, 20))
    return place(f'<g filter="url(#contour)">{eclats}{place(tete(GOLD), 200, 222, 1.02)}{couronne}</g>', 206, 206, .86)

def revanche():
    traits = entaille(28, 120, 70, -20, PINK) + entaille(300, 320, 70, -20, PINK)
    return place(f'<g filter="url(#contour)">{traits}{place(tete(PINK, "serre"), 200, 206, 1.12)}</g>', 210, 200, .84)

def logo():
    return place(f'<g filter="url(#contour)">{raquette(38, 222, 212, VIOLET)}{place(tete(), 196, 184, .98)}{lettrage("ALGO", 204, 296, 62)}</g>', 200, 196, .86)

def analyse():
    hud = (f'<g><rect x="286" y="40" width="96" height="70" rx="10" fill="{NAVY}" stroke="{CYAN}" stroke-width="4"/>'
           + ''.join(f'<rect x="{300+i*18}" y="{96-hh}" width="12" height="{hh}" rx="2" fill="{c}"/>' for i, (hh, c) in enumerate(((16, CYAN), (28, CYAN), (22, CYAN), (42, LIME))))
           + f'</g><path d="M280 112 L248 140" stroke="{CYAN}" stroke-width="5" stroke-linecap="round"/>')
    return place(f'<g filter="url(#contour)">{hud}{place(tete(bouche="serre", regard=(6, -5)), 192, 214, 1.08)}</g>', 200, 200, .86)

def pingpong():
    raq = (f'<g transform="rotate(36 270 250)"><rect x="258" y="250" width="24" height="96" rx="10" fill="#B9874E" stroke="{NAVY}" stroke-width="6"/>'
           f'<circle cx="270" cy="170" r="84" fill="#E02A3E" stroke="{NAVY}" stroke-width="10"/><path d="M216 130 Q238 96 282 92" fill="none" stroke="#FF8A96" stroke-width="6" stroke-linecap="round"/></g>')
    balle = f'<circle cx="64" cy="80" r="20" fill="#FFFFFF" stroke="{NAVY}" stroke-width="6"/>' + entaille(92, 96, 44, 18, CYAN, 7) + entaille(86, 112, 30, 18, LIME, 6)
    return place(f'<g filter="url(#contour)">{raq}{balle}{place(tete(), 186, 220, 1.0)}</g>', 206, 200, .86)

def badminton():
    raq = raquette(36, 250, 250, CYAN).replace('rx="54" ry="72"', 'rx="44" ry="66"').replace('rx="46" ry="64"', 'rx="38" ry="58"')
    volant = (f'<g transform="rotate(-40 70 90)"><path d="M50 40 L90 40 L82 92 L58 92 Z" fill="#FFFFFF" stroke="{NAVY}" stroke-width="6" stroke-linejoin="round"/>'
              f'<g stroke="#B9B4D6" stroke-width="2.5"><line x1="62" y1="44" x2="65" y2="92"/><line x1="70" y1="40" x2="70" y2="92"/><line x1="78" y1="44" x2="75" y2="92"/></g>'
              f'<path d="M56 92 L84 92 Q84 116 70 116 Q56 116 56 92 Z" fill="{GOLD}" stroke="{NAVY}" stroke-width="6"/></g>')
    return place(f'<g filter="url(#contour)">{raq}{volant}{place(tete(), 186, 222, 1.0)}</g>', 206, 200, .86)

def tete_duo_brute():
    """860 (10/12/2026, Lucas : « une photo de profil avec les 2 balles, moitié moitié », puis l'icône du site) : la tête
    d'Algo coupée au milieu de la balle — moitié gauche en balle de tennis, moitié droite en ballon de basket. Mêmes
    coordonnées que tete() (la balle est centrée en 200, 200), à placer comme elle."""
    t = tete()
    i, j = t.index(BALLE_TENNIS[0]), t.index(BALLE_TENNIS[1])
    b = t[:i] + BALLON_BASKET + t[j:]
    return (f'<clipPath id="moitie-g"><rect x="-400" y="-400" width="600" height="1200"/></clipPath>'
            f'<clipPath id="moitie-d"><rect x="200" y="-400" width="600" height="1200"/></clipPath>'
            f'<g clip-path="url(#moitie-g)">{t}</g><g clip-path="url(#moitie-d)">{b}</g>')


def icone():
    return f'<rect width="400" height="400" rx="88" fill="{NAVY}"/>' + f'<g filter="url(#contour)">{place(tete_duo_brute(), 220, 210, 1.12)}</g>'

def tete_seule(s=1.0):
    """La tête seule, sans fond : petites vignettes (cartes de l'accueil, ligne de l'algo au classement)."""
    return place(f'<g filter="url(#contour)">{place(tete(), 214, 204, 1.0)}</g>', 200, 200, s)


def masquable():
    """Icône « maskable » d'Android : fond plein, la tête dans la zone sûre (cercle de 80 %)."""
    return f'<rect width="400" height="400" fill="{NAVY}"/>' + f'<g filter="url(#contour)">{place(tete_duo_brute(), 214, 206, .9)}</g>'   # 860 : moitié-moitié


def carre():
    """Icône d'écran d'accueil d'iPhone : fond plein (iOS arrondit lui-même les coins)."""
    return f'<rect width="400" height="400" fill="{NAVY}"/>' + f'<g filter="url(#contour)">{place(tete_duo_brute(), 220, 210, 1.12)}</g>'   # 860


def badge():
    """571 (Lucas : « que l'on voie la mascotte sur les logos de notifications ») : la petite icône de la barre d'état
    d'Android, qui ne garde que la FORME (blanc sur transparent) : la tête d'Algo — la balle, les pans du bandeau, le
    bandeau détouré et les deux yeux-lames évidés. Rendue en PNG 96 × 96 (algo/badge-96.png)."""
    pans = ('<path d="M100 148 C76 132 58 116 30 116 L48 134 L20 142 C50 150 74 164 96 172 Z"/>'
            '<path d="M98 164 C76 172 54 186 24 186 L42 198 L18 212 C54 210 80 196 104 184 Z"/>')
    yeux = ('<path d="M118 194 L186 202 L178 214 L130 212 Z"/><path d="M282 194 L214 202 L222 214 L270 212 Z"/>')
    return ('<mask id="silh"><rect width="400" height="400" fill="#000"/><g transform="translate(16 4)">'
            f'<circle cx="200" cy="200" r="120" fill="#fff"/><g fill="#fff" stroke="#fff" stroke-width="10" stroke-linejoin="round">{pans}</g>'
            '<g fill="none" stroke="#000" stroke-width="11" stroke-linecap="round"><path d="M84 144 Q200 104 316 144"/><path d="M84 184 Q200 144 316 184"/></g>'
            f'<g fill="#000" stroke="#000" stroke-width="7" stroke-linejoin="round">{yeux}</g>'
            '<path d="M190 136 L200 126 L210 136" fill="none" stroke="#000" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
            '<path d="M184 254 L222 250 Q232 248 238 240" fill="none" stroke="#000" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/></g></mask>'
            '<rect width="400" height="400" fill="#fff" mask="url(#silh)"/>')


# 841 (10/12/2026, Lucas : « un logo avec le basket […] double face, il bougerait sur le site ») : la même tête en
# ballon de basket (orange, coutures noires, grain du cuir ; bandeau, yeux et sourire inchangés), et le logo DOUBLE
# FACE des en-têtes : tennis → basket → tennis…, un demi-tour (écrasement horizontal) toutes les 5 secondes, en CSS
# dans le SVG (aucun script). Mouvement réduit demandé par l'appareil : la face tennis, immobile.
BALLE_TENNIS = ('<circle cx="200" cy="200" r="112" fill="#A6CC14"/>', '<path d="M90 142 Q200 104 310 142')
BALLON_BASKET = ('<circle cx="200" cy="200" r="112" fill="#C8561A"/><g clip-path="url(#boule)"><circle cx="184" cy="182" r="110" fill="#F08A2C"/><path d="M86 240 A118 118 0 0 0 300 292 A112 112 0 0 1 86 240 Z" fill="#9C3F0E" opacity=".6"/><g fill="#B04A12" opacity=".45"><circle cx="150" cy="250" r="2.2"/><circle cx="166" cy="268" r="2.2"/><circle cx="182" cy="282" r="2.2"/><circle cx="262" cy="262" r="2.2"/><circle cx="278" cy="246" r="2.2"/><circle cx="246" cy="280" r="2.2"/><circle cx="130" cy="232" r="2.2"/><circle cx="292" cy="228" r="2.2"/><circle cx="210" cy="284" r="2.2"/><circle cx="230" cy="272" r="2.2"/><circle cx="118" cy="250" r="2.2"/><circle cx="300" cy="250" r="2.2"/></g><path d="M200 84 L200 316" fill="none" stroke="#0E0A24" stroke-width="7" stroke-linecap="round"/><path d="M92 266 Q200 296 308 266" fill="none" stroke="#0E0A24" stroke-width="7" stroke-linecap="round"/><path d="M96 104 C150 150 150 252 98 296" fill="none" stroke="#0E0A24" stroke-width="7" stroke-linecap="round"/><path d="M304 104 C250 150 250 252 302 296" fill="none" stroke="#0E0A24" stroke-width="7" stroke-linecap="round"/><path d="M84 160 Q200 128 316 160 L316 214 Q200 192 84 214 Z" fill="#6B2A06" opacity=".5"/><path d="M300 150 A112 112 0 0 1 296 252" fill="none" stroke="#2EE6FF" stroke-width="5" stroke-linecap="round" opacity=".85"/><path d="M124 120 Q146 100 176 96 Q150 112 136 132 Z" fill="#FFFFFF" opacity=".75"/></g>')
STYLE_DUO = ('<style>.t,.b{transform-origin:200px 200px}.t{animation:ft 10s infinite}'
             '.b{animation:fb 10s infinite;transform:scaleX(0)}'
             '@keyframes ft{0%,40%{transform:scaleX(1);animation-timing-function:ease-in}'
             '46%,94%{transform:scaleX(0);animation-timing-function:ease-out}100%{transform:scaleX(1)}}'
             '@keyframes fb{0%,46%{transform:scaleX(0);animation-timing-function:ease-out}'
             '52%,88%{transform:scaleX(1);animation-timing-function:ease-in}94%,100%{transform:scaleX(0)}}'
             '@media (prefers-reduced-motion:reduce){.t,.b{animation:none}.b{transform:scaleX(0)}}</style>')


# 1032 (15/12/2026, Lucas : « il faudrait la mascotte foot ») : la même tête en ballon de foot (blanc, pentagones bleu
# nuit, coutures ; bandeau, yeux et sourire inchangés). Le logo des en-têtes passe à TROIS faces : tennis → basket →
# foot, un demi-tour toutes les 5 secondes (cycle de 15 s), toujours sans script ; mouvement réduit : la face tennis.
BALLON_FOOT = '<circle cx="200" cy="200" r="112" fill="#C9CBD6"/><g clip-path="url(#boule)"><circle cx="184" cy="182" r="110" fill="#FFFFFF"/><path d="M86 240 A118 118 0 0 0 300 292 A112 112 0 0 1 86 240 Z" fill="#9EA1B5" opacity=".35"/><path d="M200 256 L132 232" fill="none" stroke="#3A3550" stroke-width="3.5" stroke-linecap="round"/><path d="M200 256 L268 232" fill="none" stroke="#3A3550" stroke-width="3.5" stroke-linecap="round"/><path d="M90 226 L92 202" fill="none" stroke="#3A3550" stroke-width="3.5" stroke-linecap="round"/><path d="M310 226 L308 202" fill="none" stroke="#3A3550" stroke-width="3.5" stroke-linecap="round"/><path d="M130 272 L170 300" fill="none" stroke="#3A3550" stroke-width="3.5" stroke-linecap="round"/><path d="M270 272 L230 300" fill="none" stroke="#3A3550" stroke-width="3.5" stroke-linecap="round"/><path d="M112 160 L150 118" fill="none" stroke="#3A3550" stroke-width="3.5" stroke-linecap="round"/><path d="M288 160 L250 118" fill="none" stroke="#3A3550" stroke-width="3.5" stroke-linecap="round"/><path d="M200.0 256.0 L230.4 278.1 L218.8 313.9 L181.2 313.9 L169.6 278.1 Z" fill="#1B1640" stroke="#0E0A24" stroke-width="3" stroke-linejoin="round"/><path d="M126.5 229.3 L136.6 260.7 L110.0 280.0 L83.4 260.7 L93.5 229.3 Z" fill="#1B1640" stroke="#0E0A24" stroke-width="3" stroke-linejoin="round"/><path d="M273.5 229.3 L306.5 229.3 L316.6 260.7 L290.0 280.0 L263.4 260.7 Z" fill="#1B1640" stroke="#0E0A24" stroke-width="3" stroke-linejoin="round"/><path d="M114.8 170.6 L106.1 197.4 L77.9 197.4 L69.2 170.6 L92.0 154.0 Z" fill="#1B1640" stroke="#0E0A24" stroke-width="3" stroke-linejoin="round"/><path d="M285.2 170.6 L308.0 154.0 L330.8 170.6 L322.1 197.4 L293.9 197.4 Z" fill="#1B1640" stroke="#0E0A24" stroke-width="3" stroke-linejoin="round"/><path d="M200.0 108.0 L175.3 90.0 L184.7 61.0 L215.3 61.0 L224.7 90.0 Z" fill="#1B1640" stroke="#0E0A24" stroke-width="3" stroke-linejoin="round"/><path d="M84 160 Q200 128 316 160 L316 214 Q200 192 84 214 Z" fill="#5A5878" opacity=".3"/><path d="M300 150 A112 112 0 0 1 296 252" fill="none" stroke="#2EE6FF" stroke-width="5" stroke-linecap="round" opacity=".85"/><path d="M124 120 Q146 100 176 96 Q150 112 136 132 Z" fill="#FFFFFF" opacity=".9"/></g>'
STYLE_TRIO = ('<style>.t,.b,.f{transform-origin:200px 200px}.t{animation:ft 15s infinite}'
              '.b{animation:fb 15s infinite;transform:scaleX(0)}.f{animation:ff 15s infinite;transform:scaleX(0)}'
              '@keyframes ft{0%,27%{transform:scaleX(1);animation-timing-function:ease-in}'
              '31%,96%{transform:scaleX(0);animation-timing-function:ease-out}100%{transform:scaleX(1)}}'
              '@keyframes fb{0%,31%{transform:scaleX(0);animation-timing-function:ease-out}'
              '35%,60%{transform:scaleX(1);animation-timing-function:ease-in}64%,100%{transform:scaleX(0)}}'
              '@keyframes ff{0%,64%{transform:scaleX(0);animation-timing-function:ease-out}'
              '68%,92%{transform:scaleX(1);animation-timing-function:ease-in}96%,100%{transform:scaleX(0)}}'
              '@media (prefers-reduced-motion:reduce){.t,.b,.f{animation:none}.b,.f{transform:scaleX(0)}}</style>')


def tete_foot(s=1.0):
    """La tête seule, en ballon de foot."""
    c = tete_seule(s)
    i, j = c.index(BALLE_TENNIS[0]), c.index(BALLE_TENNIS[1])
    return c[:i] + BALLON_FOOT + c[j:]


def tete_basket(s=1.0):
    """La tête seule, en ballon de basket."""
    c = tete_seule(s)
    i, j = c.index(BALLE_TENNIS[0]), c.index(BALLE_TENNIS[1])
    return c[:i] + BALLON_BASKET + c[j:]


def logo_duo():
    """1032 : trois faces (tennis, basket, foot) — le fichier garde son nom (logo-duo.svg), servi par toutes les pages."""
    return STYLE_TRIO + f'<g class="t">{tete_seule(.92)}</g><g class="b">{tete_basket(.92)}</g><g class="f">{tete_foot(.92)}</g>'


# Noms servis par le site (/mascotte/<nom>.svg) : hero = l'emblème sans texte, logo = la tête seule (petites tailles),
# marque = le logo complet avec « ALGO ».
POSES = {'hero': embleme, 'logo': lambda: tete_seule(.92), 'marque': logo, 'smash': smash, 'victoire': victoire,
         'analyse': analyse, 'revanche': revanche, 'pingpong': pingpong, 'badminton': badminton,
         'icone': icone, 'masquable': masquable, 'carre': carre, 'badge': badge,
         'logo-basket': lambda: tete_basket(.92), 'logo-duo': logo_duo, 'logo-foot': lambda: tete_foot(.92)}   # 1032


def svg(nom):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" height="400">{DEFS}{POSES[nom]()}</svg>'


def ecrire(dossier):
    os.makedirs(dossier, exist_ok=True)
    for nom in POSES:
        with open(os.path.join(dossier, nom + '.svg'), 'w', encoding='utf-8') as f:
            f.write(svg(nom))
    return sorted(POSES)


if __name__ == '__main__':
    racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print(len(ecrire(sys.argv[1] if len(sys.argv) > 1 else os.path.join(racine, 'algo', 'mascotte'))), 'poses')
