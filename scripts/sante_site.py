#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/sante_site.py — paquet 826 (09/12/2026, Lucas : « fais le 1 » : une alerte quand le site arrête de se mettre à
jour). Le 09/12, les pages Google ne se publiaient plus depuis le 07/12 alors que le workflow « Pages » restait vert
(paquet 819). Ce contrôle regarde le site DE L'EXTÉRIEUR, comme un visiteur, deux fois par jour :

  1. l'accueil répond ;
  2. les pronostics tennis sont récents (moins de AGE_TENNIS_H heures) ;
  3. les pages des prochains matchs tennis existent (/match/<uid>) — la panne du 07/12 ;
  4. le plan du site (sitemap.xml) a été refait hier ou aujourd'hui ;
  5. le basket Europe et la NBA sont récents, leurs plans (sitemap-basket.xml, sitemap-nba.xml) répondent.

S'il y a un problème : message Telegram (canal privé) et run rouge. Sinon, rien n'est envoyé. Lecture seule, aucun
secret écrit, aucune cote.

Usage : python scripts/sante_site.py [--site https://gamesetalgo.com] [--telegram]
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request

SITE = 'https://gamesetalgo.com'
AGE_TENNIS_H = 6          # pronostics : chaque heure
AGE_BASKET_H = 10         # basket Europe : 4 passages par jour (le plus long écart : 8 h la nuit)
AGE_NBA_H = 8             # NBA : toutes les 3 h
PAGES_MAX = 8             # pages de matchs vérifiées
PAGES_MANQUANTES_MAX = 1  # une page toute neuve peut manquer (créée depuis moins d'une heure) ; deux, c'est une panne
UA = {'User-Agent': 'Mozilla/5.0 (GameSetAlgo controle du site ; lecture seule)', 'Accept': 'text/html,application/json,*/*'}


def brut(url, timeout=30):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception as e:  # noqa: BLE001
        return type(e).__name__, ''


def instant(x):
    """« 2026-12-09T08:35:54+00:00 », « 2026-12-09T08:35Z », « 2026-12-09T08:35 » (UTC) → datetime UTC, ou None."""
    s = str(x or '').strip().replace('Z', '+00:00')
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def age_h(x, maintenant):
    d = instant(x)
    return None if d is None else (maintenant - d).total_seconds() / 3600


def json_ou_rien(code, txt):
    try:
        return json.loads(txt) if code == 200 and txt else None
    except ValueError:
        return None


def prochains_matchs(doc, maintenant, n=PAGES_MAX):
    """Les uid des prochains matchs ATP, WTA et Challenger (de 2 h à 48 h), ceux dont la page doit exister."""
    out = []
    for m in (doc or {}).get('matchs') or []:
        if m.get('circuit') not in ('ATP', 'WTA', 'CH') or not re.match(r'^[a-z0-9_-]{5,140}$', str(m.get('uid') or '')):
            continue
        d = instant(m.get('debut_utc') or m.get('debut'))
        if d and dt.timedelta(hours=2) <= d - maintenant <= dt.timedelta(hours=48):
            out.append((d, m['uid']))
    return [u for _, u in sorted(out)[:n]]


def derniere_date_plan(xml):
    D = re.findall(r'<lastmod>(\d{4}-\d{2}-\d{2})', xml or '')
    return max(D) if D else None


def verifier(site=SITE, get=brut, maintenant=None):
    """[(ok, rubrique, détail)] — tout ce qui est contrôlé, dans l'ordre."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    R = []
    code, _ = get(site + '/')
    R.append((code == 200, 'Accueil', f'réponse {code}'))
    code, txt = get(site + '/site.json')
    doc = json_ou_rien(code, txt)
    a = age_h((doc or {}).get('genere_le'), maintenant) if doc else None
    R.append((a is not None and a <= AGE_TENNIS_H, 'Pronostics tennis',
              f'mis à jour il y a {a:.1f} h' if a is not None else f'illisibles (réponse {code})'))
    uids = prochains_matchs(doc, maintenant) if doc else []
    manque = []
    for u in uids:
        c, t = get(f'{site}/match/{u}')
        if c != 200 or '<h1' not in t:
            manque.append(u)
    R.append((bool(uids) and len(manque) <= PAGES_MANQUANTES_MAX, 'Pages des prochains matchs',
              (f'{len(uids) - len(manque)} sur {len(uids)} en ligne' + (f' · manquantes : {", ".join(manque[:4])}' if manque else ''))
              if uids else 'aucun match à venir trouvé dans site.json'))
    code, xml = get(site + '/sitemap.xml')
    jour = derniere_date_plan(xml) if code == 200 else None
    hier = (maintenant - dt.timedelta(days=1)).date().isoformat()
    R.append((jour is not None and jour >= hier, 'Plan du site (sitemap.xml)',
              f'dernière date : {jour}' if jour else f'illisible (réponse {code})'))
    for nom, chemin, lim in (('Basket Europe', '/basket.json', AGE_BASKET_H), ('NBA', '/nba.json', AGE_NBA_H)):
        code, txt = get(site + chemin)
        d = json_ou_rien(code, txt)
        a = age_h((d or {}).get('genere_le'), maintenant) if d else None
        R.append((a is not None and a <= lim, nom, f'mis à jour il y a {a:.1f} h' if a is not None else f'illisible (réponse {code})'))
    for chemin in ('/sitemap-basket.xml', '/sitemap-nba.xml'):
        code, xml = get(site + chemin)
        R.append((code == 200 and '<urlset' in xml, f'Plan {chemin[1:]}', f'réponse {code}'))
    return R


def message(R, maintenant):
    pb = [r for r in R if not r[0]]
    L = [f"<b>⚠️ Game Set Algo · contrôle du site</b> ({maintenant.strftime('%d/%m %H:%M')} UTC)",
         f'{len(pb)} problème{"s" if len(pb) > 1 else ""} sur {len(R)} contrôles :']
    L += [f'❌ {nom} : {det}' for ok, nom, det in R if not ok]
    L += ['', 'À regarder : le dernier run du workflow concerné (Pages, Pronostics du jour, basket, NBA).']
    return '\n'.join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default=SITE)
    ap.add_argument('--telegram', action='store_true')
    a = ap.parse_args(argv)
    maintenant = dt.datetime.now(dt.timezone.utc)
    R = verifier(a.site.rstrip('/'), maintenant=maintenant)
    for ok, nom, det in R:
        print(f"{'✅' if ok else '❌'} {nom} : {det}")
    resume = os.environ.get('GITHUB_STEP_SUMMARY')
    if resume:
        with open(resume, 'a', encoding='utf-8') as f:
            f.write('### Contrôle du site\n\n' + ''.join(f"- {'✅' if ok else '❌'} {nom} : {det}\n" for ok, nom, det in R))
    if all(ok for ok, _, _ in R):
        print('Tout est en ordre : aucun message.')
        return 0
    if a.telegram:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'simulateur'))
        import telegram_envoi as TE
        TE.envoyer(message(R, maintenant), html=True)
    return 1


if __name__ == '__main__':
    sys.exit(main())
