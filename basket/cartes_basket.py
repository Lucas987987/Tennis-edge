#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/cartes_basket.py — paquet 853 (10/12/2026, Lucas : « une image de partage par match »).

Comme le tennis (scripts/images_partage.py, paquet 537) : quand un lien de page match basket est partagé (X, WhatsApp,
Google Discover…), l'aperçu montre une carte au style du site au lieu de l'image générique. Même dessin, même règle :
  - match à venir : les deux équipes, la compétition, la date ; JAMAIS de % (« Qui va gagner ? Le % de l'algo est sur
    le site ») — comme sa page ;
  - match joué des JOURS derniers jours : le % PUBLIÉ avant le match (déjà public : bilan), le vainqueur, « l'algo avait
    vu juste » ou « surprise ». Un match joué sans % publié : la carte sans chiffre.
Les pages plus anciennes gardent l'image générique (le worker la sert aussi si une image manque). 1200 × 630.
Adresses : /partage/basket/<id>.png (Europe), /partage/nba/<id>.png (NBA), et /en/partage/… en anglais.
Une image n'est envoyée au coffre que si elle a changé (empreintes : prive/basket/cartes.json, prive/nba/cartes.json).
Sans Pillow : aucune image, les pages gardent l'image générique.
"""
import datetime as dt
import hashlib
import json
import os
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, os.path.join(RACINE, 'scripts'))
SITE = 'https://gamesetalgo.com'
GENERIQUE = SITE + '/partage.png'
JOURS = 3
COMPS = {'E': 'EuroLeague', 'U': 'EuroCup', 'N': 'NBA'}
JOURS_SEM = {'fr': ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'],
             'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}
MOIS = {'fr': ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'],
        'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}


def disponible():
    try:
        import images_partage as IP
        return IP.disponible()
    except ImportError:
        return False


def pre(L):
    return '' if L == 'fr' else '/' + L


def date_txt(d, heure, L):
    if not isinstance(d, dt.date):
        return ''
    j = f"{JOURS_SEM[L][d.weekday()]} {d.day} {MOIS[L][d.month - 1]}" if L == 'fr' else f"{JOURS_SEM[L][d.weekday()]}, {MOIS[L][d.month - 1]} {d.day}"
    return j + (f" · {heure.replace(':', 'h')}" if L == 'fr' and heure else f" · {heure}" if heure else '')


def specs(joues, venir, publies, auj, dossier, langues=('fr', 'en')):
    """{(L, id): {chemin, dom, ext, sous, p (0-1 ou None), gagnant, etiquette}} — dossier : 'basket' ou 'nba'."""
    depuis = auj - dt.timedelta(days=JOURS)
    out = {}
    for L in langues:
        for m, fini in [(m, True) for m in joues if isinstance(m.get('date'), dt.date) and m['date'] >= depuis] + [(m, False) for m in venir]:
            comp = COMPS.get(m.get('comp'), 'Basket')
            p = publies.get(m['id']) if fini else None
            gagnant = None
            if fini and isinstance(m.get('pd'), int) and isinstance(m.get('pe'), int) and m['pd'] != m['pe']:
                gagnant = 'home' if m['pd'] > m['pe'] else 'away'
            out[(L, m['id'])] = {
                'chemin': f"{pre(L)[1:] + '/' if L != 'fr' else ''}partage/{dossier}/{m['id']}.png",
                'dom': m['nom_dom'], 'ext': m['nom_ext'], 'sous': ' · '.join(x for x in (comp, date_txt(m.get('date'), m.get('heure'), L)) if x),
                'p': round(p / 100, 4) if isinstance(p, (int, float)) else None, 'gagnant': gagnant if isinstance(p, (int, float)) else None,
                'etiquette': 'BASKET · ' + comp.upper()}
    return out


def appliquer(pages, S, dossier):
    """La page de chaque match annonce sa propre image (og:image et image des données structurées)."""
    for (L, mid), x in S.items():
        cle = f"{pre(L)[1:] + '/' if L != 'fr' else ''}{dossier}/match/{mid}.html"
        if cle in pages:
            pages[cle] = pages[cle].replace(GENERIQUE, f"{SITE}/{x['chemin']}")
    return pages


def dessiner(S, racine=RACINE):
    """{chemin: octets PNG}. Une image ratée ne bloque jamais les pages."""
    if not disponible():
        return {}
    import images_partage as IP
    out = {}
    with tempfile.TemporaryDirectory() as d:
        for (L, _), x in S.items():
            f = os.path.join(d, x['chemin'])
            try:
                IP.carte(f, racine, x['dom'], x['ext'], x['sous'], L, p_home=x['p'], gagnant=x['gagnant'], etiquette=x['etiquette'])
                with open(f, 'rb') as h:
                    out[x['chemin']] = h.read()
            except Exception:  # noqa: BLE001
                continue
    return out


def publier(r2, images, cle_etat, prefixe='site/algo/', journal=print):
    """Envoie au coffre les images qui ont changé (empreintes au coffre privé)."""
    try:
        etat = json.loads(r2.get(cle_etat) or b'{}')
    except ValueError:
        etat = {}
    etat = etat if isinstance(etat, dict) else {}
    n = 0
    for chemin, data in images.items():
        h = hashlib.sha256(data).hexdigest()[:20]
        if etat.get(chemin) == h:
            continue
        r2.put(prefixe + chemin, data, content_type='image/png')
        etat[chemin] = h
        n += 1
    if n:
        r2.put(cle_etat, json.dumps(etat, separators=(',', ':')).encode('utf-8'), content_type='application/json; charset=utf-8')
    journal(f'Images de partage : {n} envoyée{"s" if n > 1 else ""} sur {len(images)}')
    return n
