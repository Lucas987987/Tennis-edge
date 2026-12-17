#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""basket/youtube_basket.py — paquet 852 (10/12/2026, Lucas : « vidéos basket automatiques chaque matin »).

La vidéo « L'algo rejoue le match » du match offert du jour (FR, 1080×1920, ~32 s) part en Short sur la chaîne YouTube
Game Set Algo, comme la simulation du tennis (scripts/publier_youtube.py : même envoi, mêmes secrets YT_*). Une seule
fois par jour et par match (état à part : prive/video/youtube_basket.json dans R2), seulement au passage automatique.
Le match offert a son % public. Jamais de conseil de pari, ni de cote. Sans les secrets ou sans le coffre : rien
n'est envoyé, le passage continue. Le journal ne montre que l'identifiant de la vidéo.
Usage : python basket/youtube_basket.py <video.mp4> <id du match> "<A – B>" "<EuroLeague>" ["<accroche>"]
1063 (17/12/2026, Lucas : « l'accroche réutilisable comme titre du Short ») : avec l'accroche de la vidéo (question courte
tirée du % publié, règle dans basket/video_basket.py), le titre commence par elle s'il tient en 100 caractères ; sinon
le titre d'avant.
"""
import datetime as dt
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
SITE = 'https://gamesetalgo.com'
CLE_ETAT = 'prive/video/youtube_basket.json'
TITRE_MAX = 100


def lien(mid):
    """La page Google du match (Europe : /basket/match/e2026-142) ; la NBA : la page basket, filtre NBA."""
    x = re.match(r'^([EU])(20\d\d)_(\d+)$', str(mid))
    if x:
        return f"{SITE}/basket/match/{x.group(1).lower()}{x.group(2)}-{x.group(3)}?source=youtube"
    return f"{SITE}/basket?comp=N&source=youtube"


def titre(affiche, accroche=''):
    for t in ([f"{accroche} · {affiche} 🏀 #Shorts"] if accroche else []) + [
            f"{affiche} : l'algo rejoue le match 🏀 #Shorts", f"{affiche} : le match rejoué 🏀 #Shorts", f"{affiche} 🏀 #Shorts"]:
        if len(t) <= TITRE_MAX:
            return t
    return affiche[:TITRE_MAX - 10].rstrip() + ' #Shorts'


def description(mid, affiche, comp):
    return '\n'.join([
        f"{affiche}{' · ' + comp if comp else ''}",
        '',
        "L'algorithme de Game Set Algo joue le match 20 000 fois, possession par possession. La vidéo rejoue le match type : "
        "celui que gagne le favori de l'algo, au plus près du score attendu.",
        '',
        f"Le % de victoire, le score attendu et les stats attendues de chaque joueur : {lien(mid)}",
        f"Chaque % est publié avant le match, puis comparé au résultat, erreurs comprises : {SITE}/basket?source=youtube",
        '',
        "Des probabilités, pas des certitudes. Aucun conseil de pari.",
        '',
        '#basket #basketball #EuroLeague #EuroCup #NBA #GameSetAlgo'])


def metadonnees(mid, affiche, comp, accroche=''):
    return {'snippet': {'title': titre(affiche, accroche), 'description': description(mid, affiche, comp),
                        'tags': ['basket', 'basketball', comp or 'EuroLeague', 'simulation', 'Game Set Algo'] + [x for x in affiche.split(' – ') if x],
                        'categoryId': '17', 'defaultLanguage': 'fr', 'defaultAudioLanguage': 'fr'},
            'status': {'privacyStatus': 'public', 'selfDeclaredMadeForKids': False, 'embeddable': True}}


def main(argv, environ=None, cf=None, maintenant=None, poster=None):
    e = environ if environ is not None else os.environ
    if len(argv) < 3:
        print('usage : youtube_basket.py <video.mp4> <id> [affiche] [compétition]')
        return 2
    chemin, mid = argv[1], argv[2]
    affiche, comp = (argv[3] if len(argv) > 3 else ''), (argv[4] if len(argv) > 4 else '')
    accroche = (argv[5] if len(argv) > 5 else '').strip()               # 1063
    if not all(e.get(k) for k in ('YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_REFRESH_TOKEN')):
        print('YouTube : secrets absents, rien envoyé')
        return 0
    if not (mid and os.path.isfile(chemin) and os.path.getsize(chemin) > 0):
        print('::warning::YouTube : vidéo ou match absent, rien envoyé')
        return 0
    if cf is None:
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
    if etat.get('jour') == jour or etat.get('id') == mid:
        print("YouTube : déjà publié aujourd'hui (ou ce match), rien envoyé")
        return 0
    try:
        if poster is None:
            import publier_youtube as PY
            poster = lambda c, m: PY.envoyer(c, m, PY.jeton(e))  # noqa: E731
        vid = poster(chemin, metadonnees(mid, affiche, comp, accroche))
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::YouTube : envoi impossible ({type(x).__name__})')
        return 0
    cf.put(CLE_ETAT, json.dumps({'jour': jour, 'id': mid, 'video': vid}).encode())
    print(f'YouTube : Short publié (id {vid})')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
