#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
post_x_tennis.py — LE POST X DU JOUR, TENNIS (28/11/2026, paquet 538, Lucas : « plus de visibilité »).

Chaque jour, après 8 h (Paris), deux brouillons (chacun envoyé une fois, dès qu'il est prêt) prêts à copier-coller sur X arrivent sur le Telegram PRIVÉ de
Lucas (TELEGRAM_TOKEN, TELEGRAM_CHAT_ID) — rien n'est publié tout seul :
  1. le match offert du jour : les deux joueurs, le % de l'algo (public : c'est le match offert), le lien de sa page
     (son image d'aperçu, paquet 537) ;
  2. le bilan d'hier : vainqueurs trouvés sur les matchs jugés hier (au moins 10), ratés compris, et le match offert
     d'hier (juste ou surprise), avec le lien des bilans.
Chaque brouillon tient dans 280 caractères (un lien compte 23 caractères sur X). Jamais de conseil de pari, ni de cote.
Données : les fichiers publics du site (site.json, site_plus.json), sinon algo/donnees.json du dépôt.
État (une fois par jour) : prive/tennis/post_x.json dans R2. Le journal n'affiche que ce qui a été fait, pas le texte.
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
PARIS = ZoneInfo('Europe/Paris')
SITE = 'https://gamesetalgo.com'
HEURE_POST = 8
MIN_BILAN = 10
CLE_ETAT = 'prive/tennis/post_x.json'
CIRCUITS_PAGES = ('ATP', 'WTA', 'CH')
URL = re.compile(r'https?://\S+')


def longueur_x(texte):
    """Longueur comptée par X : chaque lien vaut 23 caractères."""
    return len(URL.sub('x' * 23, texte))


def pc(x):
    return f'{round(100 * x)} %'


def lien_match(m):
    if m.get('circuit') in CIRCUITS_PAGES and re.match(r'^[a-z0-9_-]{5,140}$', str(m.get('uid') or '')):
        return f"{SITE}/match/{m['uid']}"
    return f"{SITE}/#match={m.get('uid')}"


def post_pronostic(site, jour):
    """Brouillon du match offert du jour, ou None (pas de match offert aujourd'hui, ou pas de %)."""
    md = site.get('match_du_jour') or {}
    if md.get('jour') != jour:
        return None
    m = next((x for x in site.get('matchs') or [] if x.get('uid') == md.get('uid')), None)
    if not m or not isinstance(m.get('p_home'), (int, float)):
        return None
    p = float(m['p_home'])
    tour = m.get('tournoi') or m.get('circuit') or ''
    lignes = [f"🎾 Le match offert du jour · {tour}", '',
              f"{m['home']} {pc(p)} – {pc(1 - p)} {m['away']}", '',
              (f"L'algo a simulé ce match {int(site['simulations']):,} fois.".replace(',', ' ') if isinstance(site.get('simulations'), int)
               else "L'algo a simulé ce match des milliers de fois.") + " L'analyse complète est gratuite :", lien_match(m)]
    t = '\n'.join(lignes)
    if longueur_x(t) > 280:                                   # tournoi trop long : on le retire
        t = '\n'.join(['🎾 Le match offert du jour', ''] + lignes[2:])
    return t if longueur_x(t) <= 280 else None


def post_bilan(plus, site, hier):
    """Brouillon du bilan d'hier (matchs commencés hier, heure de Paris), ou None sous MIN_BILAN matchs."""
    derniers = ((plus.get('bilan') or site.get('bilan') or {}).get('derniers')) or []
    J = []
    for x in derniers:
        try:
            d = dt.datetime.fromisoformat(str(x.get('debut')).replace('Z', '+00:00'))
        except ValueError:
            continue
        d = d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
        if d.astimezone(PARIS).date().isoformat() == hier and x.get('gagnant') in ('home', 'away') \
                and isinstance(x.get('p_home'), (int, float)):
            J.append(x)
    if len(J) < MIN_BILAN:
        return None
    bons = sum(1 for x in J if (x['gagnant'] == 'home') == (x['p_home'] >= 0.5))
    lignes = [f"📒 Bilan d'hier : l'algo a trouvé le vainqueur de {bons} matchs sur {len(J)} ({pc(bons / len(J))})."]
    v = (site.get('match_du_jour_veille') or {}).get('uid')
    mv = next((x for x in J if x.get('uid') == v), None)
    if mv:
        fav_h = mv['p_home'] >= 0.5
        fav = mv['home'] if fav_h else mv['away']
        pf = mv['p_home'] if fav_h else 1 - mv['p_home']
        juste = (mv['gagnant'] == 'home') == fav_h
        lignes.append(f"Match offert : {fav} favori à {pc(pf)}, " + ('gagné ✅' if juste else 'battu ❌ (surprise)') + '.')
    lignes += ['', 'Chaque pronostic reste en ligne, ratés compris :', f'{SITE}/bilans']
    t = '\n'.join(lignes)
    return t if longueur_x(t) <= 280 else None


def lire_json_url(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'GameSetAlgo-post/1.0 (bot)', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))


def donnees(racine):
    def depot():
        try:
            with open(os.path.join(racine, 'algo', 'donnees.json'), encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}
    try:
        site = lire_json_url(SITE + '/site.json')
    except Exception:  # noqa: BLE001 — secours : le fichier du dépôt
        d = depot()
        return d, d
    try:
        plus = lire_json_url(SITE + '/site_plus.json')
    except Exception:  # noqa: BLE001
        plus = depot()
    return site, plus


def envoyer_telegram(texte):
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not (tok and chat):
        return False
    import urllib.parse
    try:
        corps = urllib.parse.urlencode({'chat_id': chat, 'text': texte, 'disable_web_page_preview': 'true'}).encode()
        with urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data=corps, timeout=20) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def passage(racine, cf, maintenant=None, envoyer=envoyer_telegram, journal=print):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    local = maintenant.astimezone(PARIS)
    jour, hier = local.date().isoformat(), (local.date() - dt.timedelta(days=1)).isoformat()
    if local.hour < HEURE_POST:
        journal(f'post X tennis : avant {HEURE_POST} h, rien à faire')
        return 'tot'
    etat = {}
    if cf is not None:
        try:
            brut = cf.get(CLE_ETAT)
            etat = json.loads(brut) if brut else {}
        except (ValueError, TypeError):
            etat = {}
    if etat.get('jour') != jour:
        etat = {'jour': jour}
    if etat.get('prono') and etat.get('bilan'):
        journal("post X tennis : déjà envoyé aujourd'hui")
        return 'deja'
    site, plus = donnees(racine)
    # chacun des deux brouillons part dès qu'il est prêt, une seule fois par jour
    neufs = [(k, p) for k, p in (('prono', None if etat.get('prono') else post_pronostic(site, jour)),
                                 ('bilan', None if etat.get('bilan') else post_bilan(plus, site, hier))) if p]
    if not neufs:
        journal("post X tennis : rien de nouveau (match offert du jour ou bilan d'hier pas encore prêt)")
        return 'rien'
    texte = ('📝 Brouillon' + ('s' if len(neufs) > 1 else '') + ' pour X (tennis) — à copier-coller\n\n'
             + '\n\n— — —\n\n'.join(p for _, p in neufs))
    if not envoyer(texte):
        journal('::warning::post X tennis : envoi Telegram impossible')
        return 'echec'
    for k, _ in neufs:
        etat[k] = True
    etat['le'] = maintenant.isoformat()
    if cf is not None:
        cf.put(CLE_ETAT, json.dumps(etat).encode())
    journal(f"post X tennis : {', '.join(k for k, _ in neufs)} envoyé au Telegram privé")
    return 'envoye'


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..')
    sys.path.insert(0, ICI)
    try:
        import r2_io
        cf = r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        cf = None
    if cf is None:                                          # sans mémoire du jour, on enverrait à chaque passage
        print('::warning::post X tennis : coffre R2 indisponible, rien envoyé')
        return 0
    passage(racine, cf)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
