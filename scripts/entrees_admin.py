#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
entrees_admin.py — paquet 1043 (16/12/2026, Lucas : « Pourquoi on n'a pas tous les matchs sur le site ? On devrait les
avoir, non ? », puis « Oui fais ta proposition »). LES MATCHS ABSENTS DU SITE, AVEC LEUR RAISON, DANS L'ADMIN.

Deux actions, lancées par pronostics_quotidien.yml :
  tirer <sortie.json>
      copie du coffre les sols donnés à la main dans l'admin (prive/site/admin/surfaces.json, écrit par le worker,
      workers/algo/entrees.js) vers un fichier HORS du dépôt ; pronostics_du_jour.py le lit (variable SURFACES_DONNEES)
      pour qu'un tournoi au sol inconnu revienne au passage suivant.
  pousser <racine> [--telegram]
      compare la liste des matchs à venir (matches_oddspapi.json + matchs_tennisapi.json) aux matchs du site
      (Tennis_Edge_Lab/live/pronostics.json) et aux courbes de prix en direct (prive/site/bilan_cotes/direct.json) ;
      écrit au coffre prive/site/admin/entrees.json, que seule l'admin lit (/compte/admin/api/entrees).
      --telegram : alerte privée, une fois par jour et par tournoi, quand un tournoi est écarté faute de sol connu.

Raisons : surface_inconnue, identite_ambigue, doublon_meme_match (écartés par pronostics_du_jour.py), adversaire_a_venir
(« vainqueur du match X »), hors_algo (Next Gen…), non_retenu (au-delà du plafond de matchs, ou noms écrits autrement).
Les journaux d'Actions sont publics : ce script n'y écrit que des nombres, jamais un nom ni une cote.
"""
import datetime as dt
import json
import os
import re
import sys
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE_DEPOT = os.path.dirname(ICI)
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(RACINE_DEPOT, 'simulateur'))

CLE_SURFACES = 'prive/site/admin/surfaces.json'
CLE_ENTREES = 'prive/site/admin/entrees.json'
CLE_ALERTES = 'prive/site/admin/alertes_surface.json'
CLE_DIRECT = 'prive/site/bilan_cotes/direct.json'
PRONOSTICS = os.path.join('Tennis_Edge_Lab', 'live', 'pronostics.json')
HORIZON_H = 72
MAX_LISTE = 150
SOLS = ('Hard', 'Clay', 'Grass')
_FICTIF = re.compile(r'^(?:w?(?:r\d+p\d+|qf\d*|sf\d*|f\d*|q\d+|r\d+|tbd|tba|bye|winner.*|vainqueur.*|qualifier|qualifie|q|ll))$', re.I)   # = pronostics_du_jour
_HORS_ALGO = re.compile(r'next\s*-?\s*gen|d?jeddah', re.I)


def cle(nom):
    """Même clé que le site et que les courbes (scripts/profils_saison.cle)."""
    n = unicodedata.normalize('NFD', str(nom or '')).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.findall(r'[a-z]+', n))


def slug(s):
    s = unicodedata.normalize('NFD', str(s or '').lower().strip())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', '_', s).strip('_')


def paire(h, a):
    return frozenset((cle(h), cle(a)))


def _instant(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)


def _lire(chemin, defaut=None):
    try:
        with open(chemin, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def flux(racine):
    """Matchs à venir des deux listes, dédoublonnés par paire de joueurs (la liste principale d'abord)."""
    out, vus = [], set()
    for nom, source in (('matches_oddspapi.json', 'principale'), ('matchs_tennisapi.json', 'secours')):
        L = _lire(os.path.join(racine, nom), [])
        L = L if isinstance(L, list) else list((L or {}).values()) if isinstance(L, dict) else []
        for m in L:
            if not isinstance(m, dict):
                continue
            h, a, d = m.get('home_team'), m.get('away_team'), _instant(m.get('commence_time'))
            if not h or not a or d is None:
                continue
            p = (paire(h, a), d.date())
            if p in vus:
                continue
            vus.add(p)
            out.append({'home': h, 'away': a, 'debut': d, 'source': source,
                        'tournoi': m.get('sport_title') or m.get('tournament') or '',
                        'autres_noms': [m.get('tournament'), m.get('tournoi_tennisapi')],
                        'sol_annonce': m.get('surface_tennisapi')})
    return out


def raison_hors_rejet(m):
    if _FICTIF.match(re.sub(r'[\s._-]+', '', m['home'])) or _FICTIF.match(re.sub(r'[\s._-]+', '', m['away'])):
        return 'adversaire_a_venir'
    if any(_HORS_ALGO.search(str(n or '')) for n in [m['tournoi'], *m['autres_noms']]):
        return 'hors_algo'
    return 'non_retenu'


def construire(doc, matchs_flux, direct, maintenant, horizon_h=HORIZON_H):
    """Document de l'admin : absents du site (avec raison), tournois au sol inconnu, matchs du site sans courbe, courbes
    sans match du site. Fonction pure (testée sans réseau)."""
    doc = doc or {}
    site = doc.get('matchs') or []
    sur_site = {paire(m.get('home'), m.get('away')) for m in site}
    rejets = {}
    for r in doc.get('rejets_entrees') or []:
        rejets.setdefault(paire(r.get('home'), r.get('away')), r)
    fin = maintenant + dt.timedelta(hours=horizon_h)
    absents, par_raison, sols = [], {}, {}
    for m in sorted(matchs_flux, key=lambda x: x['debut']):
        if not (maintenant < m['debut'] <= fin):
            continue
        p = paire(m['home'], m['away'])
        if p in sur_site:
            continue
        r = rejets.get(p)
        raison = (r or {}).get('raison') or raison_hors_rejet(m)
        par_raison[raison] = par_raison.get(raison, 0) + 1
        if raison == 'surface_inconnue':
            t = (r or {}).get('tournoi') or m['tournoi']
            s = sols.setdefault(slug(t), {'tournoi': t, 'cle': slug(t), 'matchs': 0, 'sol_annonce': None})
            s['matchs'] += 1
            s['sol_annonce'] = s['sol_annonce'] or m.get('sol_annonce')
        if len(absents) < MAX_LISTE:
            absents.append({'debut': m['debut'].strftime('%Y-%m-%dT%H:%MZ'), 'tournoi': m['tournoi'],
                            'home': m['home'], 'away': m['away'], 'raison': raison, 'source': m['source']})
    M = ((direct or {}).get('matchs') or {}) if isinstance(direct, dict) else {}
    sans_courbe = []
    for m in site:
        d = _instant(m.get('debut_utc') or m.get('debut'))
        if d is None or d <= maintenant:
            continue
        if f"{cle(m.get('home'))}|{cle(m.get('away'))}" not in M:
            sans_courbe.append({'debut': d.strftime('%Y-%m-%dT%H:%MZ'), 'tournoi': m.get('tournoi'),
                                'home': m.get('home'), 'away': m.get('away')})
    paires_site = {frozenset((cle(m.get('home')), cle(m.get('away')))) for m in site}
    courbes, courbes_sans_site = set(), []
    for k, v in M.items():
        if '|' not in k:
            continue
        p = frozenset(k.split('|', 1))
        if p in courbes:
            continue
        courbes.add(p)
        d = _instant((v or {}).get('d'))
        if p not in paires_site and d is not None and d > maintenant and len(courbes_sans_site) < MAX_LISTE:
            courbes_sans_site.append({'debut': d.strftime('%Y-%m-%dT%H:%MZ'), 'noms': k})
    return {'genere_le': maintenant.strftime('%Y-%m-%dT%H:%MZ'), 'horizon_h': horizon_h,
            'sur_site': len(site), 'absents_total': sum(par_raison.values()), 'par_raison': par_raison,
            'absents': absents, 'surfaces_inconnues': sorted(sols.values(), key=lambda s: -s['matchs']),
            'courbes': {'present': bool(M), 'matchs': len(courbes), 'site_sans_courbe': len(sans_courbe),
                        'courbes_sans_site': len(courbes_sans_site)},
            'site_sans_courbe': sans_courbe[:MAX_LISTE], 'courbes_sans_site': courbes_sans_site}


def message_alerte(nouveaux):
    lignes = ['🎾 Tournoi écarté du site : sol inconnu']
    for s in nouveaux:
        an = f" · annoncé « {s['sol_annonce']} »" if s.get('sol_annonce') else ''
        lignes.append(f"• {s['tournoi']} — {s['matchs']} match(s){an}")
    lignes.append("Donne son sol dans l'admin (bloc « Matchs absents du site ») : ses matchs reviennent au passage suivant.")
    return '\n'.join(lignes)


def a_alerter(sols, deja, jour):
    """Tournois au sol inconnu pas encore signalés aujourd'hui."""
    return [s for s in sols if (deja or {}).get(s['cle']) != jour]


def _json_r2(r2, cle_, defaut=None):
    try:
        b = r2.get(cle_)
        return json.loads(b.decode('utf-8')) if b else defaut
    except Exception:  # noqa: BLE001
        return defaut


def tirer(sortie, r2=None):
    if r2 is None:
        import r2_io
        r2 = r2_io.client(quiet=True)
    d = _json_r2(r2, CLE_SURFACES, {}) if r2 is not None else {}
    d = {k: v for k, v in (d or {}).items() if v in SOLS} if isinstance(d, dict) else {}
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
    print(f'sols donnés dans l\'admin : {len(d)}')
    return 0


def pousser(racine, telegram=False, r2=None, maintenant=None, envoyer=None):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    if r2 is None:
        import r2_io
        r2 = r2_io.client(quiet=True)
    doc = _lire(os.path.join(racine, PRONOSTICS), {})
    direct = _json_r2(r2, CLE_DIRECT) if r2 is not None else None
    out = construire(doc, flux(racine), direct, maintenant)
    c = out['courbes']
    print(f"matchs absents du site : {out['absents_total']} · sur le site : {out['sur_site']} · "
          f"sols inconnus : {len(out['surfaces_inconnues'])} tournoi(s) · courbes : {c['matchs']} "
          f"(site sans courbe {c['site_sans_courbe']}, courbes sans site {c['courbes_sans_site']})")
    for k, v in sorted(out['par_raison'].items()):
        print(f'  {k} : {v}')
    if r2 is None:
        print('coffre absent : rien envoyé')
        return out
    r2.put(CLE_ENTREES, json.dumps(out, ensure_ascii=False, separators=(',', ':')).encode('utf-8'),
           content_type='application/json')
    if telegram and out['surfaces_inconnues']:
        jour = maintenant.strftime('%Y-%m-%d')
        deja = _json_r2(r2, CLE_ALERTES, {}) or {}
        nouveaux = a_alerter(out['surfaces_inconnues'], deja, jour)
        if nouveaux:
            if envoyer is None:
                import telegram_envoi as TG
                envoyer = TG.envoyer
            if envoyer(message_alerte(nouveaux)):
                deja = {k: v for k, v in deja.items() if v >= (maintenant - dt.timedelta(days=7)).strftime('%Y-%m-%d')}
                deja.update({s['cle']: jour for s in nouveaux})
                r2.put(CLE_ALERTES, json.dumps(deja).encode('utf-8'), content_type='application/json')
            print(f'alerte sol inconnu : {len(nouveaux)} tournoi(s)')
    return out


def main(argv):
    if len(argv) >= 3 and argv[1] == 'tirer':
        return tirer(argv[2])
    if len(argv) >= 3 and argv[1] == 'pousser':
        pousser(argv[2], telegram='--telegram' in argv)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv))
    except Exception as e:  # noqa: BLE001  — jamais bloquant, et jamais de détail dans un journal public
        print(f'::warning::entrées de l\'admin : {type(e).__name__}')
        sys.exit(0)
