#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""publier_youtube.py — LA VIDÉO DU JOUR EN SHORT YOUTUBE (04/12/2026, paquet 699, Lucas : « automatiser le
fonctionnement sur TikTok, YouTube Shorts et Reels » ; YouTube d'abord).

Appelé par video_simulation.yml après le rendu : la simulation COURTE (~30 s, 1080×1920) du match du jour, en français,
part sur la chaîne YouTube Game Set Algo (une vidéo verticale de moins de 3 minutes devient un Short). Une seule fois
par jour et par match (état : prive/video/youtube.json dans R2), seulement au passage automatique du matin.
Le match du jour est le match offert : son % est public. Jamais de conseil de pari, ni de cote.
Secrets GitHub (jamais dans le dépôt ni dans le journal) : YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN. Sans eux :
rien n'est envoyé, le passage continue. Le journal ne montre que le résultat (identifiant de la vidéo).
Usage : python scripts/publier_youtube.py <video.mp4> <uid> "<Joueur A – Joueur B>" "<tournoi>"
"""
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://gamesetalgo.com'
CLE_ETAT = 'prive/video/youtube.json'
TITRE_MAX = 100
SPORTS = '17'                                    # catégorie YouTube « Sports »


def titre(affiche, tournoi=''):
    """« A – B : l'algo a simulé le match 20 000 fois 🎾 #Shorts », raccourci sous 100 caractères."""
    for t in (f"{affiche} : l'algo a simulé le match 20 000 fois 🎾 #Shorts", f"{affiche} : simulé 20 000 fois 🎾 #Shorts",
              f"{affiche} 🎾 #Shorts"):
        if len(t) <= TITRE_MAX:
            return t
    return affiche[:TITRE_MAX - 10].rstrip() + ' #Shorts'


def description(uid, affiche, tournoi):
    lien = f"{SITE}/match/{urllib.parse.quote(uid)}?source=youtube"
    return '\n'.join([
        f"{affiche}{' · ' + tournoi if tournoi else ''}",
        '',
        "Le match du jour joué 20 000 fois par l'algorithme de Game Set Algo, point par point, avec les vraies règles. "
        "La vidéo montre un match représentatif des simulations.",
        '',
        f"Le % de victoire, le score le plus probable et le scénario : {lien}",
        f"Chaque prévision est publiée avant le match et comptée après, erreurs comprises : {SITE}/bilans?source=youtube",
        '',
        "Des probabilités, pas des certitudes. Aucun conseil de pari.",
        '',
        '#tennis #ATP #WTA #Challenger #GameSetAlgo'])


def metadonnees(uid, affiche, tournoi):
    return {'snippet': {'title': titre(affiche, tournoi), 'description': description(uid, affiche, tournoi),
                        'tags': ['tennis', 'ATP', 'WTA', 'Challenger', 'simulation', 'Game Set Algo'] + [x for x in affiche.split(' – ') if x],
                        'categoryId': SPORTS, 'defaultLanguage': 'fr', 'defaultAudioLanguage': 'fr'},
            'status': {'privacyStatus': 'public', 'selfDeclaredMadeForKids': False, 'embeddable': True}}


def jeton(environ=None):
    e = environ if environ is not None else os.environ
    corps = urllib.parse.urlencode({'client_id': e['YT_CLIENT_ID'], 'client_secret': e['YT_CLIENT_SECRET'],
                                    'refresh_token': e['YT_REFRESH_TOKEN'], 'grant_type': 'refresh_token'}).encode()
    with urllib.request.urlopen(urllib.request.Request('https://oauth2.googleapis.com/token', data=corps), timeout=30) as r:
        return json.loads(r.read().decode())['access_token']


def envoyer(chemin, meta, acces):
    """Envoi « reprenable » de l'API YouTube : la demande (métadonnées), puis le fichier. Renvoie l'identifiant."""
    taille = os.path.getsize(chemin)
    req = urllib.request.Request(
        'https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status',
        data=json.dumps(meta).encode(), method='POST',
        headers={'Authorization': f'Bearer {acces}', 'Content-Type': 'application/json; charset=UTF-8',
                 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(taille)})
    with urllib.request.urlopen(req, timeout=60) as r:
        url = r.headers['Location']
    with open(chemin, 'rb') as f:
        req = urllib.request.Request(url, data=f.read(), method='PUT',
                                     headers={'Authorization': f'Bearer {acces}', 'Content-Type': 'video/mp4'})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read().decode()).get('id')


def main(argv, environ=None, cf=None, maintenant=None, poster=None):
    e = environ if environ is not None else os.environ
    if len(argv) < 3:
        print('usage : publier_youtube.py <video.mp4> <uid> [affiche] [tournoi]')
        return 2
    chemin, uid = argv[1], argv[2]
    affiche, tournoi = (argv[3] if len(argv) > 3 else ''), (argv[4] if len(argv) > 4 else '')
    if not all(e.get(k) for k in ('YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_REFRESH_TOKEN')):
        print('YouTube : secrets absents (YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN), rien envoyé')
        return 0
    if not (uid and os.path.isfile(chemin) and os.path.getsize(chemin) > 0):
        print('::warning::YouTube : vidéo ou match absent, rien envoyé')
        return 0
    if cf is None:
        sys.path.insert(0, ICI)
        try:
            import r2_io
            cf = r2_io.client(quiet=True)
        except Exception:  # noqa: BLE001
            cf = None
    if cf is None:                                   # sans mémoire, un second passage publierait deux fois
        print('::warning::YouTube : coffre R2 indisponible, rien envoyé')
        return 0
    jour = (maintenant or dt.datetime.now(dt.timezone.utc)).astimezone(ZoneInfo('Europe/Paris')).date().isoformat()
    try:
        brut = cf.get(CLE_ETAT)
        etat = json.loads(brut) if brut else {}
    except (ValueError, TypeError):
        etat = {}
    if etat.get('jour') == jour or etat.get('uid') == uid:
        print("YouTube : déjà publié aujourd'hui (ou ce match), rien envoyé")
        return 0
    try:
        vid = (poster or (lambda c, m: envoyer(c, m, jeton(e))))(chemin, metadonnees(uid, affiche, tournoi))
    except Exception as x:  # noqa: BLE001 — jamais bloquant pour le reste de la vidéo
        print(f'::warning::YouTube : envoi impossible ({type(x).__name__})')
        return 0
    cf.put(CLE_ETAT, json.dumps({'jour': jour, 'uid': uid, 'id': vid}).encode())
    print(f'YouTube : Short publié (id {vid})')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
