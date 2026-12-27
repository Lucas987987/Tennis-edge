# -*- coding: utf-8 -*-
"""IndexNow (25/11/2026, paquet 444) : à chaque publication, signaler à Bing (et Yandex, Seznam, Naver…) les pages
du site nouvelles ou modifiées, pour qu'elles soient indexées en quelques heures au lieu de quelques jours.
Google n'utilise pas IndexNow : pour lui, le plan du site (sitemap.xml) suffit.

  · la liste vient de publier_r2.py (--urls-indexnow) : seulement les pages HTML publiques réellement envoyées ;
  · la clé n'est pas un secret (le protocole la publie) : le worker la sert à https://gamesetalgo.com/<CLE>.txt ;
  · 10 000 adresses au plus par envoi ; un échec ne bloque jamais la publication.
Journal public des Actions : seulement des nombres et des codes HTTP.

Usage : python scripts/indexnow.py <fichier d'adresses>
"""
import json
import os
import re
import sys
import urllib.request

CLE = '46bbd636fd3b0fc7e291244e36a79d7b'
HOTE = 'gamesetalgo.com'
SITE = 'https://' + HOTE
LOT = 10000
_PAGES = re.compile(r'^algo/(?:(en)/)?(?:(match|joueur|tournoi|bilan)/([^/]+)\.html|(matchs|joueurs|tournois|bilans)\.html)$')
# 1069 (18/12/2026, Lucas : « être mieux trouvé et cité par les IA ») — les pages fixes du tennis écrites par
# scripts/pages_seo.py (et ses pages ITF d'index, descriptives) n'étaient pas signalées : pronostics du jour (« tennis
# predictions today »), « l'algo tient-il ses % ? » (calibration), bilan de la saison… Même liste que INDEX_SEO du worker
# (workers/algo/worker.js), seulement des pages gardées dans Google (seo_qualite : TYPES_FIXES). Le foot (/foot), les
# tops (/top) et les joueurs de l'algo (/joueurs-algo) non plus : ajoutés.
_FIXES_TENNIS = re.compile(r'^algo/(?:(en)/)?(tennis-predictions-today|accuracy|bilan-saison|face-a-face|actus|resultats-tennis|'
                           r'comparer|classement-algo|records|tranches-favoris|alternative-tennisexplorer|itf|resultats-itf)\.html$')
_FIXES = {'algo/foot.html': '/foot', 'algo/ticket.html': '/ticket', 'algo/pourquoi-plus.html': '/pourquoi-plus', 'algo/top.html': '/top', 'algo/algo_joueurs.html': '/joueurs-algo'}


def url_de(rel):
    """Chemin relatif de _site → adresse publique, ou None si ce n'est pas une page à signaler."""
    rel = rel.replace('\\', '/').lstrip('/')
    if rel == 'algo/index.html':
        return SITE + '/'
    if rel in ('algo/apropos.html', 'algo/methode.html'):
        return SITE + '/' + rel[len('algo/'):]
    if rel in ('algo/tennis-de-table.html', 'algo/badminton.html'):        # 529 : les pages du ping et du badminton
        return SITE + '/' + rel[len('algo/'):-len('.html')]
    if rel == 'algo/basket.html':                                          # 775 : la page du basket
        return SITE + '/basket'
    if rel in _FIXES:                                                      # 1069 : foot, tops, joueurs de l'algo
        return SITE + _FIXES[rel]
    f = _FIXES_TENNIS.match(rel)                                           # 1069 : pages fixes du tennis (et index ITF)
    if f:
        return SITE + ('/en' if f.group(1) else '') + '/' + f.group(2)
    m = _PAGES.match(rel)
    if not m:
        return None
    en, quoi, nom, index = m.groups()
    chemin = f"/{quoi}/{nom}" if quoi else f"/{index}"
    return SITE + ('/en' if en else '') + chemin


def indexable_fichier(chemin):
    """1069 : une page publiée est-elle indexable ? Non si elle porte la balise robots « noindex » posée par son générateur
    d'après la règle unique seo_qualite.indexable() (paquet 1065 : pages minces retirées de Google). Une page retirée
    n'est jamais signalée à IndexNow. Fichier illisible ou module absent : on garde l'ancien comportement (signalée)."""
    try:
        import seo_qualite as SQ
        with open(chemin, encoding='utf-8', errors='replace') as f:
            return not SQ.est_noindex(f.read())
    except (ImportError, OSError):
        return True


def a_signaler(site, rels):
    """1069 : les adresses publiques des pages envoyées (url_de), sans les pages noindex (indexable_fichier), triées."""
    return sorted({u for u, r in ((url_de(r), r) for r in rels) if u and indexable_fichier(os.path.join(site, r))})


def envoyer(urls, poster=None):
    """→ liste des codes HTTP (un par lot)."""
    urls = sorted(set(u for u in urls if u))
    codes = []
    for i in range(0, len(urls), LOT):
        corps = json.dumps({'host': HOTE, 'key': CLE, 'keyLocation': f'{SITE}/{CLE}.txt', 'urlList': urls[i:i + LOT]}).encode()
        if poster:
            codes.append(poster(corps))
            continue
        req = urllib.request.Request('https://api.indexnow.org/indexnow', data=corps,
                                     headers={'Content-Type': 'application/json; charset=utf-8'})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                codes.append(r.status)
        except urllib.error.HTTPError as e:
            codes.append(e.code)
        except Exception:
            codes.append(0)
    return codes


def main(argv):
    try:
        with open(argv[1], encoding='utf-8') as f:
            urls = [x.strip() for x in f if x.strip()]
    except (OSError, IndexError):
        print('IndexNow : aucune liste, rien à signaler.')
        return 0
    if not urls:
        print('IndexNow : aucune page nouvelle ou modifiée.')
        return 0
    codes = envoyer(urls)
    print(f"IndexNow : {len(set(urls))} adresse(s) signalée(s) · réponses {codes}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
