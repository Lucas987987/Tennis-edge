#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""publier_instagram.py — LA VIDÉO DU JOUR EN REEL INSTAGRAM (10/12/2026, paquet 856, Lucas : « il faut automatiser
aussi vers Instagram »).

Appelé après le rendu, au passage automatique du matin, comme le Short YouTube (scripts/publier_youtube.py) :
  - tennis : la simulation COURTE en français (video_simulation.yml) ;
  - basket : « L'algo rejoue le match » en français (basket_video.yml).
Une seule fois par jour et par sport (état au coffre : prive/video/instagram_<sport>.json).

Comment (API Instagram Graph, publication de contenu) : l'API ne reçoit pas le fichier, elle va le chercher à une
adresse publique. La vidéo est donc posée au coffre sous site/algo/reels/<sport>.mp4, que le worker sert à
https://gamesetalgo.com/reels/<sport>.mp4 ; puis 1) conteneur REELS (video_url, légende), 2) attente du traitement
(status_code FINISHED, 10 min au plus), 3) publication. Hôte graph.facebook.com (compte relié à une page Facebook), puis
graph.instagram.com si le jeton est refusé (connexion Instagram).
Secrets GitHub (jamais dans le dépôt ni dans le journal) : IG_TOKEN, IG_USER_ID. Sans eux, ou sans le coffre : rien n'est
envoyé, le passage continue. Le journal ne montre que le résultat (identifiant du Reel), jamais le jeton.
La légende passe le même garde-fou que les posts X : ni prix, ni conseil.
857 : aussi la CARTE JOUEUR du jour (sport « joueur » : le joueur le plus attendu du match basket du jour).
Usage : python scripts/publier_instagram.py <video.mp4> <tennis|basket|joueur> <id> "<affiche>" ["<tournoi ou compétition>"]
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://gamesetalgo.com'
VERSION = 'v21.0'
HOTES = ('graph.facebook.com', 'graph.instagram.com')
ATTENTE_MAX_S = 600
LEGENDE_MAX = 2200
MOTS_INTERDITS = re.compile(r'(?<![\wÀ-ÿ])(' + '|'.join(['co' + 'tes?', 'pa' + 'ri', 'pa' + 'rier', 'pa' + 'riez',
                                                           'mar' + 'ch[ée]s?', 'pin' + 'nacle', 'va' + 'lue', 'mi' + 'ses?', 'book' + 'makers?'])
                            + r')(?![\wÀ-ÿ])', re.I)


def legende_tennis(affiche, tournoi, uid):
    return '\n'.join([
        f"🎾 {affiche}{' · ' + tournoi if tournoi else ''}",
        '',
        "L'algo de Game Set Algo a joué ce match 20 000 fois, point par point. Voici le match représentatif des simulations.",
        '',
        "Le % de victoire, le score le plus probable et le scénario : gamesetalgo.com (lien en bio)",
        "Chaque prévision est publiée avant le match, puis comparée au résultat, erreurs comprises.",
        '',
        '#tennis #ATP #WTA #tennisfan #simulation #GameSetAlgo'])[:LEGENDE_MAX]


def legende_basket(affiche, comp, mid):
    tags = {'EuroLeague': '#EuroLeague', 'EuroCup': '#EuroCup', 'NBA': '#NBA'}.get(comp, '#EuroLeague')
    return '\n'.join([
        f"🏀 {affiche}{' · ' + comp if comp else ''}",
        '',
        "L'algo joue le match 20 000 fois, possession par possession. Voici le match type : celui que gagne son favori, "
        "au plus près du score attendu.",
        '',
        "Le % de victoire, le score attendu et les stats attendues de chaque joueur : gamesetalgo.com/basket (lien en bio)",
        "Chaque % est publié avant le match, puis comparé au résultat, erreurs comprises.",
        '',
        f'#basket #basketball {tags} #GameSetAlgo'])[:LEGENDE_MAX]


def legende_joueur(affiche, comp, pid):
    """857 : la carte joueur du jour (le joueur le plus attendu du match du jour)."""
    return '\n'.join([
        f"🃏 {affiche}{' · ' + comp if comp else ''}",
        '',
        "Sa saison en chiffres, ses 10 derniers matchs, son adresse au tir, et ce que l'algo attend de lui pour son prochain match.",
        '',
        "Les stats attendues de chaque joueur, match par match : gamesetalgo.com/basket (lien en bio)",
        '',
        '#basket #basketball #EuroLeague #NBA #GameSetAlgo'])[:LEGENDE_MAX]


def legende_question(affiche, lien, qid):
    """909 : la vidéo « question / réponse » du jour — la question, le lien (déjà vérifié sans mot interdit)."""
    return (f"{affiche}\nLa réponse de l'algo en 15 secondes. 🎾 Une question par jour, chaque midi.\n\n"
            f"{lien or SITE}\n\n#tennis #algorithme #statistiques #GameSetAlgo")


def legende_vestiaire(affiche, lien, vid):
    """1136 : « Les infos du jour » et « Il l'avait dit » (scripts/vestiaire.py)."""
    return (f"{affiche}\nL'info avant le match : tennis, foot, basket.\n\n{lien or SITE}\nEt sur Telegram : t.me/VestiaireAlgo\n\n"
            f"#tennis #foot #basket #GameSetAlgo")


def legende_foot(affiche, lien, mid):
    """995 : « l'affiche de Ligue des champions du soir » (foot/video_cl.py) — l'affiche et le lien, sans prix ni conseil.
    1059 : un identifiant de match (pas « cl-<jour> ») = la vidéo « l'algo rejoue le match » du foot (foot/video_foot.py)."""
    if not str(mid).startswith('cl-'):
        return legende_foot_rejoue(affiche, lien, mid)
    return '\n'.join([
        f"⭐ {affiche} · Ligue des champions",
        '',
        "L'affiche du soir vue par l'algo de Game Set Algo : son %, publié avant le match, puis comparé au résultat.",
        "Pronostic en rodage sur les Coupes d'Europe. Des probabilités, pas des certitudes.",
        '',
        f"{lien or SITE + '/foot'} (lien en bio)",
        '',
        '#football #LigueDesChampions #foot #algorithme #GameSetAlgo'])[:LEGENDE_MAX]


def legende_foot_rejoue(affiche, lien, mid):
    """1059 (17/12/2026, Lucas : « On doit travailler sur les vidéos foot pour les partages ») : l'affiche du jour du foot,
    « l'algo rejoue le match » — l'affiche, la compétition (tirée de l'identifiant), le lien ; ni prix ni conseil."""
    comp = {'F1': 'Ligue 1', 'E0': 'Premier League', 'D1': 'Bundesliga', 'I1': 'Serie A', 'SP1': 'Liga', 'F2': 'Ligue 2',
            'E1': 'Championship', 'CL': 'Ligue des champions', 'EL': 'Ligue Europa', 'ECL': 'Conference League'}.get(str(mid).split(':')[0], '')
    tags = {'Ligue 1': '#Ligue1', 'Premier League': '#PremierLeague', 'Ligue des champions': '#LigueDesChampions'}.get(comp, '')
    rodage = ["Pronostic en rodage sur les Coupes d'Europe."] if str(mid).split(':')[0] in ('CL', 'EL', 'ECL') else []
    return '\n'.join([
        f"⚽ {affiche}{' · ' + comp if comp else ''}",
        '',
        "L'algo de Game Set Algo rejoue le match type : celui qui suit ses pronostics publiés (le favori gagne, le score le "
        "plus probable, les buts prévus).",
        *rodage,
        "Chaque % est publié avant le match, puis comparé au résultat. Des probabilités, pas des certitudes.",
        '',
        f"{lien or SITE + '/foot'} (lien en bio)",
        '',
        ' '.join(x for x in ('#football #foot', tags, '#GameSetAlgo') if x)])[:LEGENDE_MAX]


def appel(methode, url, params, timeout=60):
    """Requête à l'API (paramètres en formulaire) ; renvoie (code HTTP, JSON). Le jeton n'apparaît jamais dans une erreur."""
    corps = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url if methode == 'POST' else url + '?' + corps.decode(), data=corps if methode == 'POST' else None, method=methode)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode() or '{}')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or '{}')
        except ValueError:
            return e.code, {}


def publier(video_url, legende, jeton, compte, api=appel, dormir=time.sleep, attente_max=ATTENTE_MAX_S):
    """Conteneur REELS → attente du traitement → publication. Renvoie l'identifiant du Reel (ou lève RuntimeError)."""
    for k, hote in enumerate(HOTES):
        base = f'https://{hote}/{VERSION}'
        code, o = api('POST', f'{base}/{compte}/media', {'media_type': 'REELS', 'video_url': video_url, 'caption': legende,
                                                          'share_to_feed': 'true', 'access_token': jeton})
        if code == 200 and o.get('id'):
            break
        err = o.get('error') or {}
        refus = f'conteneur refusé (HTTP {code}, code {err.get("code")})'
        # jeton d'une connexion Instagram (et non Facebook) : refusé par graph.facebook.com → l'autre hôte
        if k + 1 < len(HOTES) and (err.get('code') == 190 or err.get('type') == 'OAuthException'):
            continue
        raise RuntimeError(refus)
    cid, t0 = o['id'], time.monotonic()
    attendu = 0
    while True:
        code, s = api('GET', f'{base}/{cid}', {'fields': 'status_code', 'access_token': jeton})
        st = s.get('status_code')
        if st == 'FINISHED':
            break
        if st in ('ERROR', 'EXPIRED'):
            raise RuntimeError(f'traitement de la vidéo : {st}')
        if attendu >= attente_max:
            raise RuntimeError('traitement trop long')
        dormir(10)
        attendu += 10
    code, p = api('POST', f'{base}/{compte}/media_publish', {'creation_id': cid, 'access_token': jeton})
    if code != 200 or not p.get('id'):
        raise RuntimeError(f'publication refusée (HTTP {code})')
    return p['id']


def main(argv, environ=None, cf=None, maintenant=None, poster=None):
    e = environ if environ is not None else os.environ
    if len(argv) < 5:
        print('usage : publier_instagram.py <video.mp4> <tennis|basket> <id> "<affiche>" ["<tournoi ou compétition>"]')
        return 2
    chemin, sport, mid, affiche = argv[1], argv[2], argv[3], argv[4]
    sous = argv[5] if len(argv) > 5 else ''
    if sport not in ('tennis', 'basket', 'joueur', 'question', 'foot', 'vestiaire'):     # 857 : + la carte joueur du jour ; 909 : la vidéo question ; 995 : foot
        print('::warning::Instagram : sport inconnu, rien envoyé')
        return 0
    if not (e.get('IG_TOKEN') and e.get('IG_USER_ID')):
        print('Instagram : secrets absents (IG_TOKEN, IG_USER_ID), rien envoyé')
        return 0
    if not (mid and os.path.isfile(chemin) and os.path.getsize(chemin) > 0):
        print('::warning::Instagram : vidéo ou match absent, rien envoyé')
        return 0
    legende = {'tennis': legende_tennis, 'basket': legende_basket, 'joueur': legende_joueur, 'question': legende_question, 'foot': legende_foot, 'vestiaire': legende_vestiaire}[sport](affiche, sous, mid)
    if MOTS_INTERDITS.search(legende):
        print('::warning::Instagram : mot interdit dans la légende, rien envoyé')
        return 0
    if cf is None:
        sys.path.insert(0, ICI)
        try:
            import r2_io
            cf = r2_io.client(quiet=True)
        except Exception:  # noqa: BLE001
            cf = None
    if cf is None:                                   # sans coffre : ni adresse publique, ni mémoire du jour
        print('::warning::Instagram : coffre R2 indisponible, rien envoyé')
        return 0
    cle_etat = f'prive/video/instagram_{sport}.json'
    jour = (maintenant or dt.datetime.now(dt.timezone.utc)).astimezone(ZoneInfo('Europe/Paris')).date().isoformat()
    try:
        brut = cf.get(cle_etat)
        etat = json.loads(brut) if brut else {}
    except (ValueError, TypeError):
        etat = {}
    if etat.get('jour') == jour or etat.get('id') == mid:
        print("Instagram : déjà publié aujourd'hui (ou ce match), rien envoyé")
        return 0
    try:
        with open(chemin, 'rb') as f:
            cf.put(f'site/algo/reels/{sport}.mp4', f.read(), content_type='video/mp4')
        url = f'{SITE}/reels/{sport}.mp4?v={int(time.time())}'
        rid = (poster or (lambda u, l: publier(u, l, e['IG_TOKEN'], e['IG_USER_ID'])))(url, legende)
    except Exception as x:  # noqa: BLE001 — jamais bloquant pour le reste du passage
        detail = f': {str(x)[:120]}' if isinstance(x, RuntimeError) else ''      # nos messages seulement : jamais une adresse avec le jeton
        print(f'::warning::Instagram : envoi impossible ({type(x).__name__}{detail})')
        return 0
    cf.put(cle_etat, json.dumps({'jour': jour, 'id': mid, 'reel': rid}).encode())
    print(f'Instagram : Reel publié (id {rid})')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
