#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
carte_bilan_x.py — LA CARTE « BILAN DE LA SEMAINE » POUR X (30/11/2026, paquet 595, Lucas : « mettre en avant » le travail
de l'algo ; maquette validée : « Oui c'est parfait »).

Chaque lundi : une image 1200 × 675 (format des images X) et le texte du post qui va avec, envoyés ensemble sur le
Telegram PRIVÉ de Lucas (photo + légende = le post, prêt à copier). Rien n'est publié tout seul.
  - Semaine écoulée (lundi → dimanche, heure de Paris) : % de vainqueurs trouvés et top 30 % de confiance, SEULEMENT si la
    semaine compte au moins MIN_SEMAINE matchs jugés (on ne juge rien sur une petite semaine). Sinon : le cumul seul.
  - Cumul depuis le début du bilan public du site (même calcul que la page Bilans : vitrine.bilan), pour que le visiteur
    retrouve les mêmes chiffres sur le site.
  - Tous les matchs ATP, WTA et Challenger jugés, gagnés ou perdus : rien n'est trié sur le résultat. Le top 30 % se trie
    sur le % ANNONCÉ avant le match.
Jamais de cote, jamais le mot « marché », jamais de conseil de pari. Le repère « modèles publiés 66 à 69 % » vient des
études publiées (Elo réglé ≈ 66 %, meilleurs modèles ≈ 69 %, circuit principal).
Sans Pillow : pas d'image, le texte seul est écrit (le workflow envoie alors un message).
"""
import datetime as dt
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
PARIS = ZoneInfo('Europe/Paris')
SITE = 'https://gamesetalgo.com'
MIN_SEMAINE = 100
L_W, L_H = 1200, 675
MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre',
        'décembre')
MOIS_COURT = ('janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.')
NOMS_CIRCUITS = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
REPERE = 'Repère : les modèles publiés font 66 à 69 % (circuit principal)'
PROMESSE = 'Chaque pronostic est publié avant le match, défaites comprises.'
URL = re.compile(r'https?://\S+')


def _vitrine(racine):
    sys.path.insert(0, os.path.join(racine, 'simulateur'))
    import vitrine
    return vitrine


def longueur_x(texte):
    """Longueur comptée par X : un lien vaut 23, un émoji 2."""
    t = URL.sub('x' * 23, texte)
    return len(t) + sum(1 for ch in t if ord(ch) >= 0x1F000)


def semaine_ecoulee(maintenant):
    """(lundi, dimanche) de la semaine qui précède celle de `maintenant` (heure de Paris), en dates ISO."""
    j = maintenant.astimezone(PARIS).date()
    lundi = j - dt.timedelta(days=j.weekday() + 7)
    return lundi.isoformat(), (lundi + dt.timedelta(days=6)).isoformat()


def pc(x, d=0):
    v = f'{x:.{d}f}'.replace('.', ',')
    return f'{v} %'


def milliers(n):
    return f'{n:,}'.replace(',', ' ')


def date_longue(iso, premier=True):
    j = dt.date.fromisoformat(iso)
    jour = '1er' if (j.day == 1 and premier) else str(j.day)
    return f'{jour} {MOIS[j.month - 1]}'


def periode(lundi, dimanche):
    a, b = dt.date.fromisoformat(lundi), dt.date.fromisoformat(dimanche)
    if a.month == b.month:
        return f'Du {a.day} au {b.day} {MOIS[b.month - 1]}'
    return f'Du {a.day} {MOIS[a.month - 1]} au {b.day} {MOIS[b.month - 1]}'


def periode_courte(lundi, dimanche):
    a, b = dt.date.fromisoformat(lundi), dt.date.fromisoformat(dimanche)
    if a.month == b.month:
        return f'{a.day}–{b.day} {MOIS_COURT[b.month - 1]}'
    return f'{a.day} {MOIS_COURT[a.month - 1]} – {b.day} {MOIS_COURT[b.month - 1]}'


def circuits_texte(par_circuit):
    cs = [c for c in ('ATP', 'WTA', 'CH') if (par_circuit or {}).get(c)]
    noms = [NOMS_CIRCUITS[c] for c in cs]
    if not noms:
        return ''
    return noms[0] if len(noms) == 1 else ', '.join(noms[:-1]) + ' et ' + noms[-1]


def chiffres(resultats, lundi, dimanche, racine=None):
    """Les chiffres de la carte. None si aucun match jugé depuis le début du bilan."""
    V = _vitrine(racine or os.path.dirname(ICI))
    jusqua = lambda m: V.jour_paris(m['debut']) <= dimanche  # noqa: E731
    cumul = V.bilan(resultats, debut=V.DEBUT_BILAN, seulement=jusqua)
    if not cumul.get('global'):
        return None
    sem = V.bilan(resultats, debut=lundi, seulement=jusqua)
    g = sem.get('global')
    semaine = None
    if g and g['n'] >= MIN_SEMAINE:
        semaine = {'n': g['n'], 'vainqueurs': g['vainqueurs'], 'pct': g['pct'],
                   'circuits': circuits_texte(sem.get('par_circuit')),
                   'top': (sem.get('top_confiance') or {}).get('haut')}
    return {'lundi': lundi, 'dimanche': dimanche, 'debut': V.DEBUT_BILAN, 'semaine': semaine,
            'cumul': {'n': cumul['global']['n'], 'pct': cumul['global']['pct'],
                      'circuits': circuits_texte(cumul.get('par_circuit')),
                      'top': (cumul.get('top_confiance') or {}).get('haut')}}


def ligne_cumul(c):
    cu = c['cumul']
    t = f"Depuis le {date_longue(c['debut'])} : {pc(cu['pct'], 1)} sur {milliers(cu['n'])} matchs"
    if cu.get('top'):
        t += f" · top 30 % : {pc(cu['top']['pct'], 1)}"
    return t


def texte_post(c):
    """Le post X (≤ 280 caractères, un lien compte 23)."""
    s, cu = c['semaine'], c['cumul']
    lignes = []
    if s:
        lignes.append(f"📊 Bilan de la semaine ({periode_courte(c['lundi'], c['dimanche'])})")
        lignes.append('')
        lignes.append(f"✅ {pc(s['pct'])} de vainqueurs trouvés sur {s['n']} matchs {s['circuits']}")
        if s.get('top'):
            lignes.append(f"🎯 Top 30 % de confiance : {pc(s['top']['pct'])} ({s['top']['vainqueurs']}/{s['top']['n']})")
        lignes.append(f"📈 Depuis le {date_longue(c['debut'])} : {pc(cu['pct'], 1)} sur {milliers(cu['n'])} matchs")
    else:
        lignes.append(f"📊 Le bilan de l'algo depuis le {date_longue(c['debut'])}")
        lignes.append('')
        lignes.append(f"✅ {pc(cu['pct'], 1)} de vainqueurs trouvés sur {milliers(cu['n'])} matchs")
        if cu.get('top'):
            lignes.append(f"🎯 Top 30 % de confiance : {pc(cu['top']['pct'], 1)}")
    lignes += ['', 'Tout est publié avant le match, défaites comprises 👇', f'{SITE}/bilans']
    t = '\n'.join(lignes)
    if longueur_x(t) > 280:                         # garde-fou : on retire la ligne du cumul
        t = '\n'.join(x for x in lignes if not x.startswith('📈'))
    return t


def dessiner(c, chemin, racine):
    """Écrit la carte PNG (même style que les images de partage du site)."""
    sys.path.insert(0, ICI)
    import images_partage as IP
    from PIL import Image, ImageDraw
    pol = lambda n, t: IP._police(racine, n, t)  # noqa: E731
    im = Image.new('RGB', (L_W, L_H))
    d = ImageDraw.Draw(im)
    for y in range(L_H):
        k = y / (L_H - 1)
        d.line([(0, y), (L_W, y)], fill=tuple(round(a + (b - a) * k) for a, b in zip(IP.FOND_HAUT, IP.FOND_BAS)))
    E, G, B, P1 = IP.ENCRE, IP.GRIS, IP.BALLE, IP.P1
    d.ellipse((60, 52, 92, 84), fill=B)
    d.text((110, 46), 'GAME SET ALGO', font=pol('bungee-400', 34), fill=E)
    s, cu = c['semaine'], c['cumul']
    et = 'BILAN DE LA SEMAINE' if s else "BILAN DE L'ALGO"
    f = pol('barlow-600', 26)
    d.text((L_W - 60 - d.textlength(et, font=f), 54), et, font=f, fill=G)
    if s:
        sous = f"{periode(c['lundi'], c['dimanche'])} · {s['n']} matchs {s['circuits']}"
        gros, detail, top = pc(s['pct']), f"{s['vainqueurs']} sur {s['n']}", s.get('top')
        bas = ligne_cumul(c)
    else:
        sous = f"Depuis le {date_longue(c['debut'])} · {milliers(cu['n'])} matchs {cu['circuits']}"
        gros, detail, top = pc(cu['pct'], 1), f"{milliers(cu['n'])} matchs jugés", cu.get('top')
        bas = 'Tous les matchs jugés, gagnés ou perdus : rien n’est trié.'
    d.text((60, 112), sous, font=IP._ajuste(d, racine, 'barlow-600', sous, 32, L_W - 120), fill=G)
    d.text((60, 175), 'Vainqueurs trouvés', font=pol('barlow-600', 34), fill=E)
    d.text((56, 215), gros, font=IP._ajuste(d, racine, 'bungee-400', gros, 130, 520), fill=P1)
    d.text((60, 375), detail, font=pol('barlow-600', 32), fill=G)
    if top:
        x = 640
        d.rounded_rectangle((x - 30, 170, L_W - 60, 425), radius=24, outline=B, width=3)
        d.text((x, 185), 'Top 30 % de confiance', font=pol('barlow-600', 34), fill=E)
        v = pc(top['pct']) if s else pc(top['pct'], 1)
        d.text((x - 4, 225), v, font=IP._ajuste(d, racine, 'bungee-400', v, 110, 470), fill=B)
        d.text((x, 365), f"{top['vainqueurs']} sur {top['n']} · annoncé {pc(top['annonce_pct'])}",
               font=pol('barlow-600', 30), fill=G)
    d.line([(60, 465), (L_W - 60, 465)], fill=(70, 55, 140), width=2)
    d.text((60, 485), bas, font=IP._ajuste(d, racine, 'barlow-600', bas, 32, L_W - 120), fill=E)
    d.text((60, 532), REPERE, font=pol('barlow-400', 28), fill=G)
    d.text((60, 600), PROMESSE, font=pol('barlow-600', 28), fill=E)
    f = pol('barlow-600', 30)
    d.text((L_W - 60 - d.textlength('gamesetalgo.com', font=f), 598), 'gamesetalgo.com', font=f, fill=B)
    os.makedirs(os.path.dirname(chemin) or '.', exist_ok=True)
    im.save(chemin, 'PNG', optimize=True)
    return chemin


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    racine = argv[0] if argv else '.'
    sortie = argv[1] if len(argv) > 1 else 'bilan_x'
    with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
        resultats = json.load(f)
    lundi, dimanche = semaine_ecoulee(dt.datetime.now(PARIS))
    c = chiffres(resultats, lundi, dimanche, racine)
    if not c:
        print('Carte bilan X : aucun match jugé.')
        return 1
    os.makedirs(sortie, exist_ok=True)
    with open(os.path.join(sortie, 'post.txt'), 'w', encoding='utf-8') as f:
        f.write(texte_post(c))
    try:
        dessiner(c, os.path.join(sortie, 'carte.png'), racine)
        image = 'oui'
    except ImportError:
        image = 'non (Pillow absent)'
    print(f"Carte bilan X : semaine {lundi} → {dimanche}, "
          f"{'semaine affichée' if c['semaine'] else 'cumul seul (petite semaine)'}, image {image}.")
    return 0


if __name__ == '__main__':
    sys.exit(main())
