#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
textes_x_video.py — 12/12/2026 (paquet 897, Lucas : « fais B ») : LE TEXTE X DE LA VIDÉO DU MATIN.

Règle (écrite avant le code) : sur X, une vidéo publiée directement est mieux diffusée qu'un lien YouTube, et un post
qui contient un lien l'est beaucoup moins. Après chaque vidéo du matin prête pour X (tennis : la version courte FR ;
basket : le match du jour FR), un message arrive sur le Telegram PRIVÉ avec, à copier d'un appui (texte en <code>) :
  1. le texte du post à mettre avec la vidéo : le match, une phrase, une question, AUCUN lien ;
  2. la réponse à mettre sous le post : le lien de la page du match (?source=x).
Rien n'est publié tout seul. Jamais de conseil de pari, ni de cote. ≤ 280 caractères chacun.
Usage : textes_x_video.py tennis "<A – B>" "<tournoi>" "<uid>"  |  textes_x_video.py basket "<id>" "<A – B>" "<compétition>"
Sans TELEGRAM_TOKEN / TELEGRAM_CHAT_ID : affiche seulement (essai).
1063 (17/12/2026, Lucas : « l'accroche réutilisable comme première ligne du brouillon X ») : basket, 4e argument
facultatif, l'accroche de la vidéo (question courte tirée du % publié) : elle ouvre le post. Si le post dépasse 280
caractères, on retire d'abord la compétition, puis l'accroche. Une accroche qui contiendrait un mot de pari est ignorée.
Usage : textes_x_video.py basket "<id>" "<A – B>" "<compétition>" ["<accroche>"]
"""
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request

SITE = 'https://gamesetalgo.com'
LIMITE = 280


def lien_tennis(uid):
    return f"{SITE}/match/{urllib.parse.quote(uid)}?source=x" if re.match(r'^[A-Za-z0-9_-]{5,140}$', uid or '') else f'{SITE}/?source=x'


def lien_basket(mid):
    x = re.match(r'^([EU])(20\d\d)_(\d+)$', str(mid or ''))
    return f"{SITE}/basket/match/{x.group(1).lower()}{x.group(2)}-{x.group(3)}?source=x" if x else f'{SITE}/basket?comp=N&source=x'


def textes_tennis(titre, tournoi, uid):
    post = '\n'.join([f"🎾 {titre}" + (f" · {tournoi}" if tournoi else ''), '',
                      "L'algo a rejoué ce match point par point 🎬", '', "Et toi, qui l'emporte ?"])
    return post, f"Le % de l'algo et l'analyse complète, gratuits : {lien_tennis(uid)}"


def textes_basket(mid, affiche, comp, accroche=''):
    accroche = (accroche or '').strip()
    if re.search(r'(?i)(?<!\w)(co' + r'tes?|pa' + r'ri|parier|mises?|va' + r'lue|bookmakers?|b' + r'ets?)(?!\w)', accroche):
        accroche = ''

    def post_(avec_comp, avec_acc):
        return '\n'.join(([accroche, ''] if (accroche and avec_acc) else []) + [f"🏀 {affiche}" + (f" · {comp}" if comp and avec_comp else ''), '',
                          "L'algo a joué ce match 20 000 fois. Voici le match type 🎬", '', 'Et toi, qui gagne ?'])
    post = next((p for p in (post_(True, True), post_(False, True), post_(False, False)) if len(p) <= LIMITE), post_(False, False))
    return post, f"Le % de l'algo, le score attendu et les stats des joueurs : {lien_basket(mid)}"


def message(post, rep):
    return ('🐦 Pour X — publie la vidéo ci-dessus avec ce texte (touche-le pour le copier) :\n\n'
            f'<code>{html.escape(post, quote=False)}</code>\n\n↪️ Puis en réponse sous ton post :\n\n<code>{html.escape(rep, quote=False)}</code>')


def envoyer(texte):
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not tok or not chat:
        print(texte)
        return False
    corps = urllib.parse.urlencode({'chat_id': chat, 'text': texte, 'parse_mode': 'HTML', 'disable_web_page_preview': 'true'}).encode()
    try:
        with urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data=corps, timeout=20) as r:
            return r.status == 200 and json.loads(r.read().decode()).get('ok', False)
    except Exception as x:  # noqa: BLE001
        print('::warning::texte X de la vidéo non envoyé :', type(x).__name__)
        return False


def main(argv):
    if len(argv) < 3 or argv[1] not in ('tennis', 'basket'):
        print(__doc__)
        return 0
    a = (argv[2:] + ['', '', '', ''])[:4]
    post, rep = textes_tennis(*a[:3]) if argv[1] == 'tennis' else textes_basket(*a)
    if len(post) > LIMITE:
        post = post.replace(' · ' + a[1 if argv[1] == 'tennis' else 2], '', 1)
    print('Texte X de la vidéo :', 'envoyé' if envoyer(message(post, rep)) else 'non envoyé')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
