#!/usr/bin/env python3
"""Mascotte « Algo » (paquet 561, 29/11/2026, Lucas : « plus professionnel, plus leader, sûr de lui, comme avec des
super-pouvoirs » ; direction D « Énergie pure » retenue) : balle de tennis aux coutures de néon et aux yeux de lumière,
emblème (double chevron) sur le front, aura et arcs électriques. Dessinée en SVG (aucune image extérieure, aucun texte
hormis « 20 000 simulations » sur la pose analyse) ; ce script écrit les poses dans algo/mascotte/.

Usage : python3 scripts/mascotte.py [dossier]   (par défaut algo/mascotte)
"""
import math
import os
import sys

DEFS = '<defs>\n<radialGradient id="peau" cx="34%" cy="26%" r="80%"><stop offset="0" stop-color="#F6FFB8"/><stop offset=".3" stop-color="#DBFF45"/><stop offset=".66" stop-color="#AED600"/><stop offset="1" stop-color="#5A7400"/></radialGradient>\n<linearGradient id="visiere" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3A2E7E"/><stop offset=".45" stop-color="#140F33"/><stop offset="1" stop-color="#07051A"/></linearGradient>\n<linearGradient id="reflet" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".55"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>\n<linearGradient id="couture" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#D9E3B8"/></linearGradient>\n<linearGradient id="trainee" x1="1" y1="0" x2="0" y2="0"><stop offset="0" stop-color="#D4FF3A" stop-opacity=".9"/><stop offset="1" stop-color="#D4FF3A" stop-opacity="0"/></linearGradient>\n<linearGradient id="trainee2" x1="1" y1="0" x2="0" y2="0"><stop offset="0" stop-color="#2EE6FF" stop-opacity=".8"/><stop offset="1" stop-color="#2EE6FF" stop-opacity="0"/></linearGradient>\n<linearGradient id="or" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFF2B0"/><stop offset=".4" stop-color="#FFC93C"/><stop offset="1" stop-color="#B27A00"/></linearGradient>\n<linearGradient id="cadre" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#9C8CFF"/><stop offset="1" stop-color="#4B3BC8"/></linearGradient>\n<radialGradient id="verre" cx="30%" cy="10%" r="70%"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".35"/><stop offset=".5" stop-color="#FFFFFF" stop-opacity=".04"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></radialGradient>\n<linearGradient id="embleme" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3A2E7E"/><stop offset="1" stop-color="#0E0A24"/></linearGradient>\n<radialGradient id="aura" cx="50%" cy="50%" r="50%"><stop offset=".55" stop-color="#2EE6FF" stop-opacity=".0"/><stop offset=".7" stop-color="#2EE6FF" stop-opacity=".35"/><stop offset="1" stop-color="#2EE6FF" stop-opacity="0"/></radialGradient>\n<radialGradient id="auraor" cx="50%" cy="50%" r="50%"><stop offset=".5" stop-color="#FFD54A" stop-opacity="0"/><stop offset=".68" stop-color="#FFD54A" stop-opacity=".45"/><stop offset="1" stop-color="#FFD54A" stop-opacity="0"/></radialGradient>\n<radialGradient id="auraro" cx="50%" cy="50%" r="50%"><stop offset=".55" stop-color="#FF4FAE" stop-opacity="0"/><stop offset=".7" stop-color="#FF4FAE" stop-opacity=".4"/><stop offset="1" stop-color="#FF4FAE" stop-opacity="0"/></radialGradient>\n<radialGradient id="ao" cx="50%" cy="100%" r="75%"><stop offset="0" stop-color="#243000" stop-opacity=".6"/><stop offset="1" stop-color="#243000" stop-opacity="0"/></radialGradient>\n<radialGradient id="rayons" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#FFD54A" stop-opacity=".7"/><stop offset="1" stop-color="#FFD54A" stop-opacity="0"/></radialGradient>\n<filter id="lueur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>\n<filter id="flou" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="7"/></filter>\n<filter id="flou2" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3"/></filter>\n<filter id="feutre" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="7"/><feColorMatrix values="0 0 0 0 .2  0 0 0 0 .28  0 0 0 0 0  0 0 0 .55 -.18"/><feComposite in2="SourceGraphic" operator="in"/></filter>\n<clipPath id="boule"><circle cx="200" cy="200" r="110"/></clipPath>\n<clipPath id="ecran"><path d="M90 166 Q120 140 200 128 Q280 140 310 166 Q312 184 304 198 C284 222 238 224 216 208 Q200 198 184 208 C162 224 116 222 96 198 Q88 184 90 166 Z"/></clipPath>\n<linearGradient id="masque" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3B2BB8"/><stop offset=".5" stop-color="#1B1255"/><stop offset="1" stop-color="#0B0726"/></linearGradient>\n<linearGradient id="metal" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8A88B0"/><stop offset=".35" stop-color="#4A4772"/><stop offset="1" stop-color="#15112F"/></linearGradient>\n<radialGradient id="lentille" cx="40%" cy="35%" r="65%"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".25" stop-color="#9AF6FF"/><stop offset=".6" stop-color="#2EE6FF"/><stop offset="1" stop-color="#05607F"/></radialGradient>\n<radialGradient id="peau2" cx="34%" cy="26%" r="80%"><stop offset="0" stop-color="#F6FFB8"/><stop offset=".3" stop-color="#D4FF3A"/><stop offset=".7" stop-color="#94BA00"/><stop offset="1" stop-color="#3E5200"/></radialGradient>\n<clipPath id="armure"><path d="M206 86 C246 128 258 210 236 318 L330 318 L330 86 Z"/></clipPath>\n</defs>'

BOUCHE = {'confiant': '<path d="M178 252 Q204 260 224 254 Q236 250 244 238" fill="none" stroke="#0E0A24" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M240 236 L248 236" stroke="#0E0A24" stroke-width="4" stroke-linecap="round" opacity=".6"/>', 'victoire': '<path d="M160 240 Q204 296 248 238 Q204 256 160 240 Z" fill="#0E0A24" stroke="#0E0A24" stroke-width="5" stroke-linejoin="round"/><path d="M170 245 Q204 258 238 243 L236 251 Q204 264 172 252 Z" fill="#FFFFFF"/>', 'neutre': '<path d="M180 252 Q204 258 230 248" fill="none" stroke="#0E0A24" stroke-width="7" stroke-linecap="round"/>', 'serre': '<path d="M180 254 L230 250" fill="none" stroke="#0E0A24" stroke-width="7.5" stroke-linecap="round"/>'}

EMBLEME = '<g transform="translate(200 104)"><path d="M0 -17 L15 -8.5 L15 8.5 L0 17 L-15 8.5 L-15 -8.5 Z" fill="#0E0A24" stroke="#0E0A24" stroke-width="5" stroke-linejoin="round"/>\n<path d="M0 -14 L12 -7 L12 7 L0 14 L-12 7 L-12 -7 Z" fill="url(#embleme)"/><path d="M-7 5 L0 -4 L7 5" fill="none" stroke="#D4FF3A" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round" filter="url(#lueur)"/>\n<path d="M-7 10 L0 1 L7 10" fill="none" stroke="#D4FF3A" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" opacity=".55"/></g>'

SPEC = '<ellipse cx="150" cy="112" rx="34" ry="14" fill="#FFFFFF" opacity=".55" transform="rotate(-30 150 112)" filter="url(#flou2)"/><ellipse cx="138" cy="108" rx="12" ry="5" fill="#FFFFFF" opacity=".9" transform="rotate(-30 138 108)"/>'


def ombre(rx=90, y=344):
    return f'<ellipse cx="200" cy="{y}" rx="{rx}" ry="12" fill="#07051A" opacity=".28" filter="url(#flou)"/>'


def eclairs(r0=124, coul='#2EE6FF', arcs=((-150, -100), (-40, 10), (60, 110), (150, 190)), cx=200, cy=200):
    out = ''
    for a0, a1 in arcs:
        pts = []
        for k in range(9):
            a = math.radians(a0 + (a1 - a0) * k / 8)
            r = r0 + (9 if k % 2 else -3) + (k % 3) * 2
            pts.append(f'{cx + r * math.cos(a):.1f} {cy + r * math.sin(a):.1f}')
        d = 'M' + ' L'.join(pts)
        out += f'<path d="{d}" fill="none" stroke="{coul}" stroke-width="3" stroke-linejoin="round" filter="url(#lueur)"/><path d="{d}" fill="none" stroke="#FFFFFF" stroke-width="1.2" stroke-linejoin="round"/>'
    return out


def particules(coul='#2EE6FF', n=14, seed=3):
    out = ''
    for k in range(n):
        a = (k * 137.5 + seed * 11) % 360
        r = 140 + (k * 37) % 46
        x, y = 200 + r * math.cos(math.radians(a)), 200 + r * math.sin(math.radians(a)) * .9
        out += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{1.5 + (k % 3)}" fill="{coul}" opacity="{.4 + (k % 4) * .15:.2f}"/>'
    return out


def aura(g='aura', coul='#2EE6FF', r=176):
    return f'<circle cx="200" cy="200" r="{r}" fill="url(#{g})"/>' + particules(coul)


def base(coul='#2EE6FF'):
    c = ''.join(f'<path d="{d}" fill="none" stroke="{coul}" stroke-width="9" stroke-linecap="round" filter="url(#lueur)"/><path d="{d}" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round"/>'
                for d in ('M92 113 C150 153 150 249 94 287', 'M308 113 C250 153 250 249 306 287'))
    return f'''<circle cx="200" cy="200" r="116" fill="#0E0A24"/><circle cx="200" cy="200" r="110" fill="url(#peau2)"/>
<g clip-path="url(#boule)"><rect x="88" y="88" width="224" height="224" fill="#000" filter="url(#feutre)" opacity=".9"/>{c}
<ellipse cx="200" cy="318" rx="150" ry="80" fill="url(#ao)"/>
<path d="M112 136 A110 110 0 0 0 150 296" fill="none" stroke="#FF4FAE" stroke-width="6" opacity=".45" stroke-linecap="round"/>
<path d="M290 132 A110 110 0 0 1 252 298" fill="none" stroke="{coul}" stroke-width="7" opacity=".6" stroke-linecap="round"/></g>'''

# sourcils (gauche, droite) et yeux (gauche, droite) ; les orbites sombres suivent les yeux
REGARDS = {
    'sur':      (('M118 172 L178 186', 'M282 168 L222 182'),
                 ('M128 190 L174 196 Q168 205 152 205 Q134 203 128 190 Z', 'M272 186 L226 194 Q232 204 248 204 Q266 202 272 186 Z')),
    'decide':   (('M118 170 L180 188', 'M282 170 L220 188'),
                 ('M128 192 L174 198 Q168 206 152 206 Q134 204 128 192 Z', 'M272 192 L226 198 Q232 206 248 206 Q266 204 272 192 Z')),
    'joie':     (('M122 166 Q150 154 178 166', 'M222 166 Q250 154 278 166'),
                 ('M126 196 Q152 178 176 196 Q152 190 126 196 Z', 'M224 196 Q248 178 274 196 Q248 190 224 196 Z')),
    'analyse':  (('M120 180 L178 184', 'M222 166 Q250 152 280 160'),
                 ('M128 194 L174 196 Q168 203 152 203 Q134 202 128 194 Z', 'M228 184 Q250 176 272 182 Q266 202 250 202 Q232 200 228 184 Z')),
    'revanche': (('M116 166 L182 190', 'M284 166 L218 190'),
                 ('M128 194 L176 200 Q168 208 152 208 Q134 206 128 194 Z', 'M272 194 L224 200 Q232 208 248 208 Q266 206 272 194 Z')),
}
BOUCHES = dict(BOUCHE)

def tete(regard='sur', coul='#2EE6FF', bouche='confiant'):
    (sg, sd), (yg, yd) = REGARDS[regard]
    orbites = ''.join(f'<path d="{d}" fill="#0E0A24" stroke="#0E0A24" stroke-width="10" stroke-linejoin="round"/>' for d in (yg, yd))
    sourcils = ''.join(f'<path d="{d}" fill="none" stroke="#0E0A24" stroke-width="9" stroke-linecap="round"/>' for d in (sg, sd))
    yeux = (f'<g fill="{coul}" filter="url(#lueur)"><path d="{yg}"/><path d="{yd}"/></g>'
            f'<g fill="#FFFFFF" opacity=".75"><path d="{yg}" transform="translate(151 199) scale(.7 .4) translate(-151 -199)"/><path d="{yd}" transform="translate(249 197) scale(.7 .4) translate(-249 -197)"/></g>')
    emb = EMBLEME if coul == '#2EE6FF' else EMBLEME.replace('#D4FF3A', coul)
    return base(coul) + orbites + sourcils + yeux + BOUCHES[bouche] + emb + SPEC

def placer(t, x=200, y=200, s=1.0, rot=0, sx=None, sy=None):
    sc = f'scale({sx} {sy})' if sx else f'scale({s})'
    return f'<g transform="translate({x} {y}) rotate({rot}) {sc} translate(-200 -200)">{t}</g>'

def hero():
    sol = '<ellipse cx="200" cy="364" rx="110" ry="16" fill="none" stroke="#2EE6FF" stroke-width="2" opacity=".5"/><ellipse cx="200" cy="364" rx="70" ry="9" fill="#2EE6FF" opacity=".25" filter="url(#flou2)"/>'
    return aura() + sol + ombre(70, 366) + eclairs(150) + placer(tete('sur'), 200, 192, 1.18)

def logo():
    return ('<circle cx="200" cy="200" r="198" fill="#0E0A24"/><circle cx="200" cy="200" r="170" fill="url(#aura)"/>'
            '<circle cx="200" cy="200" r="188" fill="none" stroke="#D4FF3A" stroke-width="4" opacity=".7"/><circle cx="200" cy="200" r="178" fill="none" stroke="#2EE6FF" stroke-width="1.5" opacity=".5" stroke-dasharray="3 9"/>'
            + eclairs(150, arcs=((-160, -120), (-20, 20), (140, 175))) + placer(tete('sur'), 200, 204, 1.2))

def icone():
    return '<rect width="400" height="400" rx="88" fill="#0E0A24"/><circle cx="200" cy="206" r="190" fill="url(#aura)"/>' + placer(tete('sur'), 200, 206, 1.45)

def smash():
    comete = ('<path d="M120 120 Q40 140 -20 120 L-20 300 Q60 280 130 290 Z" fill="url(#trainee2)" opacity=".35"/>'
              '<path d="M110 150 Q40 170 -10 160 L-10 186 Q50 190 106 184 Z" fill="url(#trainee)"/>'
              '<path d="M96 214 Q30 232 -14 230 L-14 252 Q44 252 100 242 Z" fill="url(#trainee2)"/>'
              '<path d="M116 270 Q64 292 14 296 L16 312 Q72 308 124 288 Z" fill="url(#trainee)" opacity=".75"/>')
    onde = ('<path d="M330 90 A150 150 0 0 1 330 310" fill="none" stroke="#D4FF3A" stroke-width="5" opacity=".75" stroke-linecap="round" filter="url(#lueur)"/>'
            '<path d="M356 116 A130 130 0 0 1 356 284" fill="none" stroke="#2EE6FF" stroke-width="3" opacity=".6" stroke-linecap="round"/>')
    return comete + onde + particules('#D4FF3A', 10, 5) + placer(tete('decide'), 206, 200, rot=-10, sx=1.22, sy=1.08)

def victoire():
    rayons = ''.join(f'<path d="M200 200 L{200+210*math.cos(math.radians(a-5)):.1f} {200+210*math.sin(math.radians(a-5)):.1f} L{200+210*math.cos(math.radians(a+5)):.1f} {200+210*math.sin(math.radians(a+5)):.1f} Z"/>' for a in range(0, 360, 24))
    couronne = ('<g transform="translate(200 50)"><path d="M-46 14 L-40 -14 L-20 4 L0 -22 L20 4 L40 -14 L46 14 Z" fill="url(#or)" stroke="#0E0A24" stroke-width="4" stroke-linejoin="round" filter="url(#lueur)"/>'
                '<rect x="-46" y="12" width="92" height="10" rx="3" fill="url(#or)" stroke="#0E0A24" stroke-width="4"/></g>')
    return (f'<g fill="url(#rayons)" opacity=".75">{rayons}</g>' + aura('auraor', '#FFD54A') + eclairs(142, '#FFD54A') + couronne
            + placer(tete('joie', '#FFD54A', 'victoire'), 200, 214, 1.1))

def analyse():
    panneau = lambda x, y, w, h, c: f'<g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#0E0A24" opacity=".75" stroke="#2EE6FF" stroke-width="2"/>{c}</g>'
    barres = ''.join(f'<rect x="{30+i*12}" y="{92-hh}" width="8" height="{hh}" rx="2" fill="{c}"/>' for i, (hh, c) in enumerate(((14, '#2EE6FF'), (24, '#2EE6FF'), (18, '#2EE6FF'), (34, '#D4FF3A'))))
    courbe = '<path d="M300 300 L318 288 L334 294 L352 270 L372 262" fill="none" stroke="#D4FF3A" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
    hud = (panneau(20, 44, 74, 58, barres) + panneau(290, 248, 92, 66, courbe)
           + '<g font-family="Arial,sans-serif" font-weight="700" fill="#2EE6FF"><text x="296" y="64" font-size="18">20 000</text><text x="296" y="80" font-size="11" opacity=".8">SIMULATIONS</text></g>'
           + '<g stroke="#2EE6FF" stroke-width="1.5" opacity=".6"><line x1="94" y1="74" x2="118" y2="140"/><line x1="290" y1="276" x2="270" y2="250"/></g>')
    anneau = '<ellipse cx="200" cy="214" rx="178" ry="44" fill="none" stroke="#2EE6FF" stroke-width="2.5" opacity=".6" stroke-dasharray="2 10" transform="rotate(-10 200 214)"/>'
    devant = '<path d="M30 236 A178 44 0 0 0 372 198" fill="none" stroke="#2EE6FF" stroke-width="4" opacity=".9" transform="rotate(-10 200 214)" stroke-linecap="round" filter="url(#lueur)"/>'
    return aura() + anneau + hud + placer(tete('analyse', bouche='neutre'), 200, 200, 1.08) + devant

def revanche():
    return (aura('auraro', '#FF4FAE') + eclairs(146, '#FF4FAE', arcs=((-170, -130), (-60, -20), (20, 60), (120, 160))) + ombre(80, 364)
            + placer(tete('revanche', '#FF4FAE', 'serre'), 200, 200, 1.16))

def pingpong():
    raq = ('<g transform="rotate(32 200 200)"><rect x="186" y="196" width="28" height="120" rx="12" fill="#0E0A24"/><rect x="190" y="230" width="20" height="82" rx="9" fill="#B9874E"/>'
           '<circle cx="200" cy="100" r="96" fill="#0E0A24"/><circle cx="200" cy="100" r="88" fill="#D7263D"/><circle cx="200" cy="100" r="88" fill="url(#verre)"/></g>')
    petite = '<circle cx="70" cy="86" r="20" fill="#0E0A24"/><circle cx="70" cy="86" r="15" fill="#FFFFFF" filter="url(#lueur)"/><g stroke="#2EE6FF" stroke-width="4" stroke-linecap="round" opacity=".8" filter="url(#lueur)"><line x1="96" y1="96" x2="130" y2="108"/><line x1="92" y1="110" x2="120" y2="120"/></g>'
    return aura() + raq + petite + placer(tete('decide'), 192, 214, 1.02)

def badminton():
    cordes = ''.join(f'<line x1="{160+i*10}" y1="20" x2="{160+i*10}" y2="170"/>' for i in range(9)) + ''.join(f'<line x1="140" y1="{30+i*12}" x2="260" y2="{30+i*12}"/>' for i in range(12))
    raq = (f'<g transform="rotate(32 200 200)"><clipPath id="tamisb"><ellipse cx="200" cy="96" rx="50" ry="72"/></clipPath><rect x="196" y="160" width="8" height="120" rx="4" fill="#0E0A24"/><rect x="190" y="262" width="20" height="70" rx="9" fill="#2EE6FF" stroke="#0E0A24" stroke-width="4"/>'
           f'<g clip-path="url(#tamisb)" stroke="#A9A2CC" stroke-width="1.4" opacity=".6">{cordes}</g><ellipse cx="200" cy="96" rx="54" ry="76" fill="none" stroke="#0E0A24" stroke-width="14"/><ellipse cx="200" cy="96" rx="54" ry="76" fill="none" stroke="url(#cadre)" stroke-width="8"/></g>')
    volant = ('<g transform="rotate(-40 72 96)"><path d="M54 52 L90 52 L82 96 L62 96 Z" fill="#FFFFFF" stroke="#0E0A24" stroke-width="4" stroke-linejoin="round"/>'
              '<g stroke="#B9B4D6" stroke-width="2"><line x1="64" y1="54" x2="67" y2="96"/><line x1="72" y1="52" x2="72" y2="96"/><line x1="80" y1="54" x2="77" y2="96"/></g>'
              '<path d="M60 96 L84 96 Q84 116 72 116 Q60 116 60 96 Z" fill="url(#or)" stroke="#0E0A24" stroke-width="4"/></g>'
              '<g stroke="#2EE6FF" stroke-width="4" stroke-linecap="round" opacity=".8" filter="url(#lueur)"><line x1="106" y1="118" x2="132" y2="134"/><line x1="98" y1="132" x2="120" y2="146"/></g>')
    return aura() + raq + volant + placer(tete('decide'), 192, 214, 1.02)

def masquable():
    """Icône « maskable » d'Android : fond plein, la balle dans la zone sûre (cercle de 80 %)."""
    return '<rect width="400" height="400" fill="#0E0A24"/><circle cx="200" cy="204" r="170" fill="url(#aura)"/>' + placer(tete('sur'), 200, 206, 1.12)


def carre():
    """Icône d'écran d'accueil d'iPhone : fond plein (iOS arrondit lui-même les coins)."""
    return '<rect width="400" height="400" fill="#0E0A24"/><circle cx="200" cy="206" r="190" fill="url(#aura)"/>' + placer(tete('sur'), 200, 206, 1.38)


POSES = {'hero': hero, 'logo': logo, 'icone': icone, 'smash': smash, 'victoire': victoire, 'analyse': analyse,
         'revanche': revanche, 'pingpong': pingpong, 'badminton': badminton,
         'masquable': masquable, 'carre': carre}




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
