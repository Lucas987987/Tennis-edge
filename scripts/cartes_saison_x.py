#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cartes_saison_x.py — LES 3 CARTES X DE FIN DE SAISON (01/12/2026, paquet 613, Lucas : « Parfait met en place »,
maquettes validées).

  1. Bilan de la saison : vainqueurs trouvés et top 30 % de confiance du 21 octobre (début du bilan public) au
     30 novembre (FIN_SAISON), par circuit. Même calcul que la page Bilans (vitrine.bilan).
  2. Classement Elo de fin de saison : top 10 ATP, WTA et Challenger, Elo de production (simulateur/elo_etat.json).
     Circuit d'un homme = celui où il a joué le plus de matchs dans nos feuilles (ATP s'il en a au moins autant qu'en
     Challenger). Actif = dernier match après ACTIF_DEPUIS. Un joueur absent dont l'Elo dépasse le n°1 de la liste
     est signalé (Sinner, blessé depuis Wimbledon).
  3. À suivre en 2027 : les plus en forme du Challenger sur les FORME_JOURS derniers jours de la saison (FORME_MIN
     matchs au moins, tous tournois). Pas la progression Elo : l'Elo a été recalculé le 30/11, l'Elo d'il y a 3 mois
     n'est pas comparable.

Chaque carte (1200 × 675) et son post arrivent sur le Telegram PRIVÉ (workflow cartes_saison_x.yml) : rien n'est
publié tout seul. Jamais de cote, jamais le mot « marché », jamais de conseil de pari. Sans Pillow : le texte seul.
Usage : python scripts/cartes_saison_x.py RACINE SORTIE CARTE (1, 2 ou 3)
"""
import collections
import datetime as dt
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://gamesetalgo.com'
L_W, L_H = 1200, 675
FIN_SAISON = '2026-11-30'
ANNEE = 2026
ACTIF_DEPUIS = '2026-09-15'
ACTIF_CH = '2026-10-01'
MIN_MATCHS = {'ATP': 8, 'WTA': 8, 'CH': 10}
FORME_JOURS, FORME_MIN, FORME_N = 90, 15, 8
TOP_N = 10
NOMS_CIRCUITS = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre',
        'décembre')
# Noms affichés : accents absents des sources, noms chinois (nom de famille en premier)
NOMS = {'Clement Chidekh': 'Clément Chidekh'}
COURTS = {'Bu Yunchaokete': 'Bu Yunchaokete', 'Yunchaokete Bu': 'Bu Yunchaokete', 'Soon Woo Kwon': 'S. Kwon',
          'Zhang Zhizhen': 'Zhang Zhizhen', 'Shang Juncheng': 'Shang Juncheng', 'Wu Yibing': 'Wu Yibing'}
PARTICULES = {'de', 'da', 'del', 'di', 'van', 'von', 'der', 'le', 'la', 'dos', 'du', 'mc'}
URL = re.compile(r'https?://\S+')


def longueur_x(texte):
    """Longueur comptée par X : un lien vaut 23, un émoji 2."""
    t = URL.sub('x' * 23, texte)
    return len(t) + sum(1 for ch in t if ord(ch) >= 0x1F000)


def pc(x, d=1):
    return f'{x:.{d}f}'.replace('.', ',') + ' %'


def milliers(n):
    return f'{n:,}'.replace(',', ' ')


def date_longue(iso):
    j = dt.date.fromisoformat(iso)
    return f"{'1er' if j.day == 1 else j.day} {MOIS[j.month - 1]}"


def nom_affiche(n):
    return NOMS.get(n, n)


def nom_court(n):
    """« C. Alcaraz », « A. De Minaur » ; noms chinois et cas particuliers : table COURTS."""
    if n in COURTS:
        return COURTS[n]
    m = n.split()
    if len(m) < 2:
        return n
    fin = [m[-1]]
    i = len(m) - 2
    while i >= 1 and m[i].lower() in PARTICULES:
        fin.insert(0, m[i])
        i -= 1
    return f'{m[0][0]}. ' + ' '.join(fin)


def nom_famille(n):
    return nom_court(n).split('. ', 1)[-1]


def _modules(racine):
    for p in (os.path.join(racine, 'simulateur'), ICI):
        if p not in sys.path:
            sys.path.insert(0, p)


# ------------------------------------------------------------------ carte 1 : bilan de la saison
def chiffres_bilan(resultats, racine):
    _modules(racine)
    import vitrine as V
    jusqua = lambda m: V.jour_paris(m['debut']) <= FIN_SAISON  # noqa: E731
    b = V.bilan(resultats, debut=V.DEBUT_BILAN, seulement=jusqua)
    g = b.get('global')
    if not g:
        return None
    pcs = b.get('par_circuit') or {}
    return {'debut': V.DEBUT_BILAN, 'fin': FIN_SAISON, 'n': g['n'], 'vainqueurs': g['vainqueurs'], 'pct': g['pct'],
            'circuits': [(NOMS_CIRCUITS[c], pcs[c]['pct'], pcs[c]['n']) for c in ('CH', 'ATP', 'WTA') if pcs.get(c)],
            'top': (b.get('top_confiance') or {}).get('haut')}


def post_bilan(c):
    lignes = ["Bilan de la saison de l'algo 🎾",
              f"Du {date_longue(c['debut'])} au {date_longue(c['fin'])} : {milliers(c['vainqueurs'])} vainqueurs "
              f"trouvés sur {milliers(c['n'])} matchs ({pc(c['pct'])})."]
    t = c.get('top')
    if t:
        lignes.append(f"Quand l'algo est le plus sûr de lui (top 30 %) : {pc(t['pct'])}, pour "
                      f"{pc(t['annonce_pct'])} annoncé.")
    lignes += ['Tout est publié avant le match, défaites comprises.', f'{SITE}/bilans']
    return '\n'.join(lignes)


# ------------------------------------------------------------------ cartes 2 et 3 : Elo et forme
def activite(matchs, cle):
    """{clé: {c: Counter des circuits, der: dernier jour, nom, v90, n90}} sur nos feuilles jusqu'à FIN_SAISON."""
    lim = (dt.date.fromisoformat(FIN_SAISON) - dt.timedelta(days=FORME_JOURS - 1)).isoformat()
    st = {}
    for m in matchs:
        j = str(m['date'])[:10]
        if j > FIN_SAISON:
            continue
        for n, gagne in ((m['nom_g'], 1), (m['nom_p'], 0)):
            k = cle(n)
            if not k:
                continue
            s = st.setdefault(k, {'c': collections.Counter(), 'der': '', 'nom': n, 'v90': 0, 'n90': 0})
            s['c'][m['circuit']] += 1
            s['der'] = max(s['der'], j)
            if j >= lim:
                s['n90'] += 1
                s['v90'] += gagne
    return st


def circuit_de(s):
    """Le circuit d'un joueur pour le classement, ou None."""
    c = s['c']
    if c['WTA'] >= MIN_MATCHS['WTA']:
        return 'WTA'
    if c['ATP'] >= MIN_MATCHS['ATP'] and c['ATP'] >= c['CH']:
        return 'ATP'
    if c['CH'] >= MIN_MATCHS['CH'] and c['CH'] > c['ATP']:
        return 'CH'
    return None


def classement(joueurs, st):
    """{circuit: [(nom, elo)], 'absents': {circuit: (nom, elo, dernier jour)}}."""
    out, absents = {}, {}
    for circ in ('ATP', 'WTA', 'CH'):
        depuis = ACTIF_CH if circ == 'CH' else ACTIF_DEPUIS
        L = sorted(((joueurs[k]['elo'], nom_affiche(s['nom'])) for k, s in st.items()
                    if k in joueurs and circuit_de(s) == circ and s['der'] >= depuis), reverse=True)[:TOP_N]
        out[circ] = [(n, round(e)) for e, n in L]
        if circ != 'CH' and L:
            hors = [(joueurs[k]['elo'], nom_affiche(s['nom']), s['der']) for k, s in st.items()
                    if k in joueurs and s['c'][circ] and s['der'] < depuis and joueurs[k]['elo'] > L[0][0]]
            if hors:
                e, n, der = max(hors)
                absents[circ] = (n, round(e), der)
    out['absents'] = absents
    return out


def post_elo(cl):
    def tete(circ):
        return [nom_famille(n) for n, _ in cl.get(circ, [])[:3]]
    lignes = ["Le classement Elo de l'algo pour la saison 2026 : le niveau mesuré, pas les points."]
    a = tete('ATP')
    if len(a) == 3:
        lignes.append(f'ATP : {a[0]} devant {a[1]} et {a[2]}.')
    w = tete('WTA')
    if len(w) == 3:
        lignes.append(f'WTA : {w[0]}, {w[1]} et {w[2]} en tête.')
    ch = cl.get('CH') or []
    if ch:
        loin = len(ch) > 1 and ch[0][1] - ch[1][1] >= 30
        lignes.append(f"Challenger : {ch[0][0]} {'loin devant' if loin else 'en tête'}.")
    for circ, (n, e, der) in (cl.get('absents') or {}).items():
        lignes.append(f"{nom_famille(n)} ({e}) serait n°1 {circ}, mais n'a plus joué depuis "
                      f"{MOIS[int(der[5:7]) - 1]}.")
    lignes.append(f'D\'accord avec ce top 10 ? {SITE}')
    t = '\n'.join(lignes)
    if longueur_x(t) > 280:
        lignes[0] = "Le classement Elo 2026 de l'algo :"
        t = '\n'.join(lignes)
    return t


def forme(joueurs, st, pays=None):
    """Les FORME_N plus en forme du Challenger : [(nom, victoires, matchs, pays)]."""
    pays = pays or {}
    L = [(s['v90'] / s['n90'], s['n90'], s['v90'], s['nom']) for k, s in st.items()
         if k in joueurs and s['n90'] >= FORME_MIN and circuit_de(s) == 'CH']
    L.sort(key=lambda x: (-x[0], -x[1], x[3]))
    return [(nom_affiche(n), v, nb, pays.get(n)) for _, nb, v, n in L[:FORME_N]]


def post_forme(F):
    lignes = [f'{len(F)} joueurs Challenger à suivre en {ANNEE + 1} 👀']
    tete = ', '.join(f'{n} {v}/{nb}' for n, v, nb, _ in F[:3])
    lignes.append(f'Les plus en forme des 3 derniers mois : {tete}…')
    fr = [f'{n} ({v}/{nb})' for n, v, nb, p in F if p == 'FRA']
    if fr:
        liste = ' et '.join(fr) if len(fr) <= 2 else ', '.join(fr[:-1]) + ' et ' + fr[-1]
        lignes.append(f'Côté français : {liste}.')
    lignes.append('Qui montera sur le circuit principal ?')
    t = '\n'.join(lignes)
    if longueur_x(t) > 280:
        t = '\n'.join(x for x in lignes if not x.startswith('Côté'))
    return t


# ------------------------------------------------------------------ dessin
def _fond(racine, etiquette):
    sys.path.insert(0, ICI)
    import images_partage as IP
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (L_W, L_H))
    d = ImageDraw.Draw(im)
    for y in range(L_H):
        k = y / (L_H - 1)
        d.line([(0, y), (L_W, y)], fill=tuple(round(a + (b - a) * k) for a, b in zip(IP.FOND_HAUT, IP.FOND_BAS)))
    pol = lambda n, t: IP._police(racine, n, t)  # noqa: E731
    d.ellipse((60, 52, 92, 84), fill=IP.BALLE)
    d.text((110, 46), 'GAME SET ALGO', font=pol('bungee-400', 34), fill=IP.ENCRE)
    f = pol('barlow-600', 26)
    d.text((L_W - 60 - d.textlength(etiquette, font=f), 54), etiquette, font=f, fill=IP.GRIS)
    return IP, im, d, pol


def _pied(IP, d, pol, racine, txt):
    f = pol('barlow-600', 30)
    lw = d.textlength('gamesetalgo.com', font=f)
    d.text((60, 610), txt, font=IP._ajuste(d, racine, 'barlow-600', txt, 27, L_W - 180 - lw), fill=IP.ENCRE)
    d.text((L_W - 60 - lw, 607), 'gamesetalgo.com', font=f, fill=IP.BALLE)


def dessiner_bilan(c, chemin, racine):
    IP, im, d, pol = _fond(racine, 'BILAN DE LA SAISON')
    E, G, B, P1 = IP.ENCRE, IP.GRIS, IP.BALLE, IP.P1
    sous = f"Du {date_longue(c['debut'])} au {date_longue(c['fin'])} · {milliers(c['n'])} matchs"
    d.text((60, 112), sous, font=pol('barlow-600', 32), fill=G)
    d.text((60, 175), 'Vainqueurs trouvés', font=pol('barlow-600', 34), fill=E)
    d.text((56, 215), pc(c['pct']), font=IP._ajuste(d, racine, 'bungee-400', pc(c['pct']), 116, 520), fill=P1)
    d.text((60, 365), f"{milliers(c['vainqueurs'])} sur {milliers(c['n'])}", font=pol('barlow-600', 32), fill=G)
    t = c.get('top')
    if t:
        x = 660
        d.rounded_rectangle((x - 30, 170, L_W - 60, 425), radius=24, outline=B, width=3)
        d.text((x, 185), 'Top 30 % de confiance', font=pol('barlow-600', 34), fill=E)
        d.text((x - 4, 225), pc(t['pct']), font=IP._ajuste(d, racine, 'bungee-400', pc(t['pct']), 96, 450), fill=B)
        d.text((x, 365), f"{t['vainqueurs']} sur {t['n']} · annoncé {pc(t['annonce_pct'])}",
               font=pol('barlow-600', 30), fill=G)
    d.line([(60, 462), (L_W - 60, 462)], fill=(70, 55, 140), width=2)
    fc, fg = pol('barlow-600', 32), pol('barlow-400', 27)
    for i, (nom, p, n) in enumerate(c['circuits'][:3]):
        cx = 60 + i * 370
        d.text((cx, 480), nom, font=fc, fill=E)
        d.text((cx + d.textlength(nom + '  ', font=fc), 480), pc(p), font=fc, fill=P1)
        d.text((cx, 522), f'{milliers(n)} matchs', font=fg, fill=G)
    _pied(IP, d, pol, racine, 'Publié avant chaque match, défaites comprises.')
    im.save(chemin, 'PNG', optimize=True)


def dessiner_elo(cl, chemin, racine):
    IP, im, d, pol = _fond(racine, f'CLASSEMENT ELO {ANNEE}')
    E, G, B, P1 = IP.ENCRE, IP.GRIS, IP.BALLE, IP.P1
    d.text((60, 108), "Fin de saison · le niveau selon l'algo, pas le classement officiel", font=pol('barlow-600', 30),
           fill=G)
    fh, fr = pol('bungee-400', 30), pol('barlow-400', 25)
    for i, circ in enumerate(('ATP', 'WTA', 'CH')):
        x0 = 60 + i * 360
        x1 = x0 + 330
        d.text((x0, 160), NOMS_CIRCUITS[circ].upper(), font=fh, fill=B if circ == 'CH' else P1)
        for j, (nm, e) in enumerate(cl.get(circ, [])):
            y = 210 + j * 37
            s = str(e)
            court = nom_court(nm)
            d.text((x0, y), f'{j + 1}.', font=fr, fill=G)
            d.text((x0 + 38, y), court, font=IP._ajuste(d, racine, 'barlow-600', court, 27, x1 - x0 - 38 - 70), fill=E)
            d.text((x1 - d.textlength(s, font=fr), y + 2), s, font=fr, fill=G)
    abs_ = cl.get('absents') or {}
    pied = 'Actifs depuis mi-septembre'
    if abs_:
        pied += ' · absent : ' + ', '.join(f'{nom_court(n)} ({e})' for n, e, _ in abs_.values())
    _pied(IP, d, pol, racine, pied)
    im.save(chemin, 'PNG', optimize=True)


def dessiner_forme(F, chemin, racine):
    IP, im, d, pol = _fond(racine, f'À SUIVRE EN {ANNEE + 1}')
    E, G, B, P1 = IP.ENCRE, IP.GRIS, IP.BALLE, IP.P1
    d.text((60, 108), f'Les plus en forme du Challenger · 3 derniers mois ({FORME_MIN} matchs mini)',
           font=pol('barlow-600', 30), fill=G)
    fv, fr = pol('bungee-400', 30), pol('barlow-400', 27)
    for j, (nm, v, n, _) in enumerate(F):
        col, row = divmod(j, 4)
        x0, y = 60 + col * 560, 172 + row * 100
        p = f'{round(100 * v / n)} %'
        d.text((x0, y), str(j + 1), font=fv, fill=B)
        d.text((x0 + 48, y), nm, font=IP._ajuste(d, racine, 'barlow-600', nm, 32, 340), fill=E)
        d.text((x0 + 48, y + 44), f'{v} victoires sur {n}', font=fr, fill=G)
        d.text((x0 + 500 - d.textlength(p, font=fv), y + 2), p, font=fv, fill=P1)
    debut = (dt.date.fromisoformat(FIN_SAISON) - dt.timedelta(days=FORME_JOURS - 1)).isoformat()
    _pied(IP, d, pol, racine, f'Du {date_longue(debut)} au {date_longue(FIN_SAISON)}, tous tournois confondus.')
    im.save(chemin, 'PNG', optimize=True)


# ------------------------------------------------------------------ main
def _donnees_joueurs(racine):
    _modules(racine)
    import elo as E
    import feuilles as FE
    with open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8') as f:
        et = json.load(f)
    al = et.get('alias') or {}
    cle = lambda n: al.get(E.cle(n), E.cle(n))  # noqa: E731
    st = activite(FE.charger(racine, jusqu_au=FIN_SAISON), cle)
    pays = {}
    for r in FE.lire(racine, jusqu_au=FIN_SAISON):
        for camp in ('home', 'away'):
            j = r.get(camp) or {}
            if j.get('nom') and j.get('pays'):
                pays[j['nom']] = j['pays']
    return et['joueurs'], st, pays


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    racine, sortie, carte = (argv + ['.', 'cartes_x', '1'][len(argv):])[:3]
    os.makedirs(sortie, exist_ok=True)
    if carte == '1':
        with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
            c = chiffres_bilan(json.load(f), racine)
        if not c:
            print('Carte saison 1 : aucun match jugé.')
            return 1
        post, dessin = post_bilan(c), lambda p: dessiner_bilan(c, p, racine)  # noqa: E731
        resume = f"{c['n']} matchs"
    elif carte in ('2', '3'):
        joueurs, st, pays = _donnees_joueurs(racine)
        if carte == '2':
            cl = classement(joueurs, st)
            post, dessin = post_elo(cl), lambda p: dessiner_elo(cl, p, racine)  # noqa: E731
            resume = ', '.join(f'{k} {len(cl[k])}' for k in ('ATP', 'WTA', 'CH'))
        else:
            F = forme(joueurs, st, pays)
            post, dessin = post_forme(F), lambda p: dessiner_forme(F, p, racine)  # noqa: E731
            resume = f'{len(F)} joueurs'
    else:
        print('Carte inconnue (1, 2 ou 3).')
        return 1
    with open(os.path.join(sortie, 'post.txt'), 'w', encoding='utf-8') as f:
        f.write(post)
    try:
        dessin(os.path.join(sortie, 'carte.png'))
        image = 'oui'
    except ImportError:
        image = 'non (Pillow absent)'
    print(f'Carte saison {carte} : {resume}, image {image}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
