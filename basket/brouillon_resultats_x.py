#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/brouillon_resultats_x.py — paquet 1073 (18/12/2026, Lucas : « dans la partie privée, un bouton Brouillon X des
résultats basket, NBA ou Europe, pour la date choisie »). LE BROUILLON X DES RÉSULTATS, À LA DEMANDE.

Le bouton « 📝 Brouillon X des résultats basket » de la page d'administration (workers/algo/comptes.js, pageAdmin ;
administrateur seulement) appelle le worker (POST /brouillon/basket, brouillonBasket), qui lance
.github/workflows/basket_brouillon_resultats.yml avec la zone (nba | europe) et la date. Ce script écrit le brouillon et
l'envoie sur le Telegram PRIVÉ de Lucas — rien n'est publié tout seul. Coupé en deux comme les autres brouillons X
(897) : le post SANS lien, terminé par une question, puis la réponse à mettre dessous, avec le lien.

RÈGLE (écrite avant) :
  * LA DATE : la soirée choisie (par défaut : la veille, heure de Paris). Europe (EuroLeague, EuroCup) : les matchs
    qui commencent ce jour-là (heure de Paris). NBA : ceux qui commencent entre midi ce jour-là et midi le lendemain
    (heure de Paris) — la nuit qui suit la soirée américaine de cette date.
  * LES RÉSULTATS : chaque match TERMINÉ dans le fichier du site, dans l'ordre des horaires : « vainqueur score
    perdant », et le % que l'algo donnait AU VAINQUEUR, celui publié et figé avant le match (p_publie) ; ✅ si l'algo
    le donnait gagnant (plus de 50 %), ❌ sinon. Un match sans % figé est donné sans % ni verdict, et n'est pas compté
    dans « vainqueurs trouvés ».
  * LES JOUEURS MARQUANTS (4 au plus, chacun une seule fois) : 1) le meilleur marqueur de la soirée ; 2) le joueur le
    plus au-dessus de sa fourchette de points (écart rapporté à la largeur de la fourchette) ; 3) le joueur attendu à
    10 points ou plus le plus en dessous de sa fourchette ; 4) le joueur le plus attendu aux points resté dans sa
    fourchette. Une catégorie vide est remplacée par le marqueur suivant. Chaque ligne : points, rebonds, passes,
    minutes, puis la projection de points de l'algo (« s'il joue ») et le verdict honnête de basket/bilan_joueurs_x.py
    (paquet 1070, même ton) : dans la fourchette, au-dessus (« l'algo l'avait sous-estimé »), en dessous (« surestimé »,
    « clairement » quand l'écart dépasse la moitié de la largeur). Projection = celle du fichier du site pour ce match
    (la même que le « prévu · réel » de la fiche).
  * FORMAT : jusqu'à 1 000 caractères comptés par X (Lucas publie des posts longs), mais court d'abord : si ça dépasse,
    3 joueurs, puis seulement les matchs où l'algo s'est trompé (« et N autres vainqueurs trouvés »), puis 2 joueurs.
  * GARDE-FOU : jamais de cote, de prix ni de conseil (MOTS_INTERDITS de basket/post_offerts.py : le brouillon n'est
    pas envoyé s'il en contient). Le journal (public) n'affiche ni le texte, ni un nom, ni une équipe.
Source : site/algo/basket.json (Europe) ou site/algo/nba.json (NBA) au coffre R2 — le fichier complet des matchs.
Un match de la date pas encore terminé dans le fichier est signalé en tête du message (relancer plus tard).

Usage : python basket/brouillon_resultats_x.py --zone nba|europe [--date AAAA-MM-JJ]      (envoi au Telegram privé)
        python basket/brouillon_resultats_x.py --zone europe --date 2026-12-17 --essai basket.json   (affiche, n'envoie rien)
Le workflow passe la zone et la date par l'environnement (ZONE, DATE_BROUILLON), validées ici.
"""
import datetime as dt
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import post_offerts as PO  # noqa: E402
import bilan_joueurs_x as BX  # noqa: E402 — 1070 : le verdict honnête, le nom court

ZONES = {'nba': ('site/algo/nba.json', ('N',)), 'europe': ('site/algo/basket.json', ('E', 'U'))}
LIEN = PO.SITE + '/basket?source=x'
QUESTION = "Quel résultat t'a le plus surpris ?"
LIMITE = 1000
N_JOUEURS = 4
SEUIL_ATTENDU = 10.0
DATE = re.compile(r'^20\d\d-\d\d-\d\d$')


# ------------------------------------------------------------------------------------------------- la date et les matchs
def jour_defaut(maintenant):
    """La veille (heure de Paris)."""
    return (maintenant.astimezone(PO.PARIS).date() - dt.timedelta(days=1)).isoformat()


def dans_fenetre(m, zone, jour):
    d = PO.debut(m)
    if d is None:
        return False
    j = dt.date.fromisoformat(jour)
    if zone == 'europe':
        return d.date() == j
    a = dt.datetime(j.year, j.month, j.day, 12, tzinfo=PO.PARIS)
    return a <= d < a + dt.timedelta(days=1)


def matchs(doc, zone, jour):
    """→ (matchs terminés de la date, dans l'ordre des horaires ; nombre de matchs de la date pas encore terminés)."""
    comps = ZONES[zone][1]
    L = [m for m in (doc or {}).get('matchs') or [] if isinstance(m, dict) and m.get('comp') in comps and dans_fenetre(m, zone, jour)]
    finis = [m for m in L if m.get('statut') == 'termine' and PO.nombre(m.get('pd')) and PO.nombre(m.get('pe')) and m['pd'] != m['pe']]
    return sorted(finis, key=lambda m: (PO.debut(m), str(m.get('id')))), len(L) - len(finis)


def equipe(m, c, zone):
    e = m.get(c) or {}
    if zone == 'nba':
        n = str(e.get('nom') or e.get('code') or '')
        return n.split()[-1] if n else ''
    return str(e.get('usuel') or PO.titre(e.get('nom') or e.get('code') or ''))


def pct_vainqueur(m):
    """Le % publié (figé avant le match) pour le vainqueur, ou None."""
    p = m.get('p_publie')
    if not PO.nombre(p):
        return None
    return float(p) if m['pd'] > m['pe'] else 100.0 - float(p)


def ligne_match(m, zone, mixte=False):
    dom_g = m['pd'] > m['pe']
    w, l = (equipe(m, 'dom', zone), equipe(m, 'ext', zone)) if dom_g else (equipe(m, 'ext', zone), equipe(m, 'dom', zone))
    s = f"{w} {int(max(m['pd'], m['pe']))}-{int(min(m['pd'], m['pe']))} {l}"
    if mixte:
        s += ' (EuroCup)' if m.get('comp') == 'U' else ' (EuroLeague)'
    p = pct_vainqueur(m)
    if p is None:
        return '• ' + s
    e = '✅' if p > 50 else ('❌' if p < 50 else '⚖️')
    return f'{e} {s} · {PO.pc(p)}'


# ------------------------------------------------------------------------------------------------- les joueurs
def joueurs(L, zone):
    """Les joueurs entrés en jeu des matchs terminés : {nom, eq, R (18 valeurs nommées), proj (valeur, bas, haut) ou None}."""
    out = []
    for m in L:
        for c in ('dom', 'ext'):
            for j in list((m.get('joueurs') or {}).get(c) or []) + list((m.get('hors_proj') or {}).get(c) or []):
                r = j.get('r') if isinstance(j, dict) else None
                if not isinstance(r, list) or len(r) < len(BX.NOMS18) or not PO.nombre(r[0]) or r[0] <= 0 or not j.get('nom'):
                    continue
                R = {s: (float(r[i]) if PO.nombre(r[i]) else 0.0) for i, s in enumerate(BX.NOMS18)}
                out.append({'id': j.get('id'), 'nom': BX.court(j['nom']), 'eq': equipe(m, c, zone), 'R': R,
                            'proj': BX.triplet((j.get('s') or {}).get('points'))})
    return out


def _ecart(x, sens):
    c, lo, hi = x['proj']
    r, larg = x['R']['points'], max(hi - lo, 1.0)
    return (r - hi) / larg if sens > 0 else (lo - r) / larg


def marquants(J, n=N_JOUEURS):
    """Les joueurs marquants, dans l'ordre de la règle (voir l'en-tête)."""
    pris, out = set(), []

    def prendre(x):
        if x is not None and x['id'] not in pris:
            pris.add(x['id'])
            out.append(x)
            return True
        return False
    par_points = sorted(J, key=lambda x: (-x['R']['points'], -x['R']['minutes'], str(x['id'])))
    libres = lambda: [x for x in J if x['id'] not in pris]   # noqa: E731
    prendre(par_points[0] if par_points else None)
    dessus = [x for x in libres() if x['proj'] and x['R']['points'] > x['proj'][2]]
    prendre(max(dessus, key=lambda x: (_ecart(x, 1), str(x['id'])), default=None))
    dessous = [x for x in libres() if x['proj'] and x['proj'][0] >= SEUIL_ATTENDU and x['R']['points'] < x['proj'][1]]
    prendre(max(dessous, key=lambda x: (_ecart(x, -1), str(x['id'])), default=None))
    dedans = [x for x in libres() if x['proj'] and x['proj'][1] <= x['R']['points'] <= x['proj'][2]]
    prendre(max(dedans, key=lambda x: (x['proj'][0], str(x['id'])), default=None))
    for x in par_points:
        if len(out) >= n:
            break
        prendre(x)
    return out[:n]


def ligne_joueur(x):
    R = x['R']
    p, rb, pa, mn = (int(round(R[k])) for k in ('points', 'rebonds', 'passes', 'minutes'))
    stats = f"{p} pts, {rb} reb, {pa} passe{'s' if pa > 1 else ''} en {mn} min"
    if not x['proj']:
        return f"⭐ {x['nom']} ({x['eq']}) : {stats}, sans projection de l'algo."
    c, lo, hi = x['proj']
    e, phrase = BX.verdict(R['points'], c, lo, hi)
    if e == '✅':
        return f"✅ {x['nom']} ({x['eq']}) : {stats}. Projection {PO.fr(c)} pts, {phrase}."
    return f"{e} {x['nom']} ({x['eq']}) : {stats} (projection {PO.fr(c)} pts). {phrase}"


# ------------------------------------------------------------------------------------------------- le texte
def entete(zone, jour, L):
    j = dt.date.fromisoformat(jour)
    if zone == 'nba':
        k = j + dt.timedelta(days=1)
        quand = f'nuit du {j.day} au {k.day:02d}/{k.month:02d}' if j.month == k.month else f'nuit du {j.day:02d}/{j.month:02d} au {k.day:02d}/{k.month:02d}'
        return f"🏀 NBA, {quand} · l'algo face aux résultats"
    cs = {m.get('comp') for m in L}
    nom = 'EuroLeague & EuroCup' if cs >= {'E', 'U'} else ('EuroCup' if cs == {'U'} else 'EuroLeague')
    return f"🏀 {nom}, soirée du {j.day:02d}/{j.month:02d} · l'algo face aux résultats"


def _assembler(tete, L, zone, J, seulement_rates=False):
    mixte = zone == 'europe' and len({m.get('comp') for m in L}) > 1
    avec_p = [m for m in L if pct_vainqueur(m) is not None]
    ok = sum(1 for m in avec_p if pct_vainqueur(m) > 50)
    lignes = [tete, '']
    if avec_p:
        lignes.append(f"Vainqueurs trouvés par l'algo : {ok} sur {len(avec_p)}.")
    if seulement_rates:
        rates = [m for m in L if pct_vainqueur(m) is None or pct_vainqueur(m) <= 50]
        lignes += [ligne_match(m, zone, mixte) for m in rates]
        if ok:
            lignes.append(f"… et {ok} autre{'s' if ok > 1 else ''} vainqueur{'s' if ok > 1 else ''} trouvé{'s' if ok > 1 else ''} ✅")
    else:
        lignes += [ligne_match(m, zone, mixte) for m in L]
    if avec_p:
        lignes.append("(le % : ce que l'algo donnait au vainqueur, avant le match)")
    if J:
        lignes += ['', 'Les joueurs :'] + [ligne_joueur(x) for x in J]
    lignes += ['', f'Toutes les feuilles de match, avec les projections de chaque joueur : {LIEN}']
    return '\n'.join(lignes)


def texte(doc, zone, jour):
    """→ (texte ou None, nombre de matchs terminés, nombre de matchs de la date pas encore terminés)."""
    L, attente = matchs(doc, zone, jour)
    if not L:
        return None, 0, attente
    tete = entete(zone, jour, L)
    J = joueurs(L, zone)
    M4 = marquants(J, N_JOUEURS)
    for n_j, rates in ((4, False), (3, False), (3, True), (2, True)):
        t = _assembler(tete, L, zone, M4[:n_j], rates)
        post, _ = PO.scinder_x(t, QUESTION, LIMITE)
        if PO.longueur_x(post) <= LIMITE:
            return t, len(L), attente
    return None, len(L), attente


def message(doc, zone, jour):
    """→ (message complet pour le Telegram privé ou None, statut) ; statut : 'ok', 'rien', 'trop_long', 'interdit'."""
    t, n, attente = texte(doc, zone, jour)
    nom = 'NBA' if zone == 'nba' else 'Europe'
    j = dt.date.fromisoformat(jour)
    pl, art = ('s', 'les ') if attente > 1 else ('', "l'")
    avert = (f"⏳ {attente} match{pl} de cette date pas encore terminé{pl} dans le fichier du site : relance le bouton plus "
             f"tard pour {art}avoir.") if attente else ''
    if t is None:
        if n:
            return None, 'trop_long'
        return (f"📝 Brouillon X ({nom}) : aucun match terminé pour le {j.day:02d}/{j.month:02d} dans le fichier du site."
                + ('\n' + avert if avert else '')), 'rien'
    if PO.mots_interdits(t):
        return None, 'interdit'
    tete = f"📝 Brouillon X ({nom}, résultats du {j.day:02d}/{j.month:02d}) — à copier-coller"
    return tete + ('\n' + avert if avert else '') + '\n\n' + PO.brouillon_x(t, QUESTION, LIMITE), 'ok'


# ------------------------------------------------------------------------------------------------- l'envoi
def valider(zone, jour, maintenant, borne=True):
    """→ (zone, jour) valides, ou (None, None). `borne` : la date doit être dans les 20 derniers jours (bouton)."""
    zone = str(zone or '').strip().lower()
    if zone not in ZONES:
        return None, None
    jour = str(jour or '').strip()
    if not jour:
        return zone, jour_defaut(maintenant)
    if not DATE.match(jour):
        return None, None
    try:
        d = dt.date.fromisoformat(jour)
    except ValueError:
        return None, None
    auj = maintenant.astimezone(PO.PARIS).date()
    if borne and not auj - dt.timedelta(days=20) <= d <= auj:
        return None, None
    return zone, jour


def passage(cf, zone, jour, maintenant=None, envoyer=PO.envoyer_telegram, journal=print):
    """'invalide', 'sans_fichier', 'rien', 'trop_long', 'interdit', 'echec' ou 'envoye'."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    zone, jour = valider(zone, jour, maintenant)
    if not zone:
        journal('::warning::brouillon résultats basket : zone ou date refusée')
        return 'invalide'
    try:
        doc = json.loads(cf.get(ZONES[zone][0]) or b'{}')
    except (ValueError, TypeError):
        doc = {}
    if not isinstance(doc, dict) or not doc.get('matchs'):
        journal('::warning::brouillon résultats basket : fichier du site absent ou vide')
        return 'sans_fichier'
    msg, statut = message(doc, zone, jour)
    if statut in ('trop_long', 'interdit'):
        journal(f'::warning::brouillon résultats basket : brouillon retenu ({statut})')
        return statut
    if not envoyer(msg):
        journal('::warning::brouillon résultats basket : envoi Telegram impossible')
        return 'echec'
    journal(f'brouillon résultats basket ({zone}) : envoyé au Telegram privé' + (' (aucun match terminé)' if statut == 'rien' else ''))
    return 'envoye' if statut == 'ok' else 'rien'


def _arg(args, nom):
    if nom in args:
        i = args.index(nom)
        return args[i + 1] if i + 1 < len(args) else ''
    return None


def main(argv):
    args = argv[1:]
    zone = _arg(args, '--zone')
    jour = _arg(args, '--date')
    zone = zone if zone is not None else os.environ.get('ZONE', '')
    jour = jour if jour is not None else os.environ.get('DATE_BROUILLON', '')
    essai = _arg(args, '--essai')
    maintenant = dt.datetime.now(dt.timezone.utc)
    if essai is not None:
        z, j = valider(zone, jour, maintenant, borne=False)
        if not z or not essai:
            print('brouillon résultats basket (essai) : --zone nba|europe, --date AAAA-MM-JJ et un fichier local')
            return 0
        with open(essai, encoding='utf-8') as h:
            doc = json.load(h)
        msg, statut = message(doc, z, j)
        print(msg if msg else f'brouillon résultats basket (essai) : {statut}')
        return 1 if statut == 'interdit' else 0
    cf = PO._coffre()
    if cf is None:
        print('::warning::brouillon résultats basket : coffre R2 indisponible, rien envoyé')
        return 0
    passage(cf, zone, jour, maintenant)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
