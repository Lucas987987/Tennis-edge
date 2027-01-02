#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cotes_hockey.py — COLLECTE PRIVÉE DES COTES DE CLÔTURE DE LA NHL (paquet 1268, 02/01/2027, Lucas : « fais tout »).

But : pouvoir mesurer la CLV du hockey DÈS LE PREMIER JOUR, quand des % seront publiés. RIEN n'est publié : tout va au
coffre privé R2, sous prive/hockey/cotes/. L'algo reste indépendant des cotes : elles ne servent qu'à juger, jamais à
calculer un %. Aucun conseil, aucun pari ; rien n'est conclu avant 30 matchs.
Même fournisseur, même client et même book de référence que le basket (scripts/cotes_basket.py, dont ce module reprend
les outils de lecture : choix du marché par son nom ou sa forme, lecture du prix, points de la courbe, clôture fiable).

RÈGLE ÉCRITE AVANT LE CODE
  • sonde (à la main, une fois, 4 requêtes au plus) : le sport hockey sur glace (/sports), la NHL (/tournaments ; hors
    présaison, matchs des étoiles, féminines, ligues mineures), les noms des marchés (/markets), et les cotes à venir de
    la NHL (/fixtures/odds/main) pour reconnaître :
      1. le marché VAINQUEUR (prolongation et tirs au but compris, 2 issues) : par son nom, sinon par la forme des cotes
         (cotes_basket.choisir_marche) — il sert à juger le pronostic « victoire » ;
      2. si le fournisseur le donne, le marché 1 N 2 EN 60 MINUTES (3 issues : domicile, nul, extérieur), reconnu par son
         nom seulement (1x2, temps réglementaire, 3-way, regular time) — il sert à juger le pronostic « 60 minutes ».
    Config écrite (prive/hockey/cotes/config.json) seulement si le marché vainqueur est clair ; sinon rien, et la
    collecte ne démarre pas. Verdict sur le Telegram privé, sans aucun secret.
  • programme (deux fois par jour, 15 h 51 et 21 h 51 UTC) : UNE requête (les matchs NHL à venir avec leurs cotes du
    moment : un point de la courbe) et les heures de début des 48 prochaines heures (prive/hockey/cotes/debuts.json).
  • avant (aux 17e et 47e minutes de chaque heure de 16 h à 3 h UTC : les coups d'envoi NHL tombent de 17 h UTC, les
    matinées du week-end, à 3 h 30 UTC, sur les heures pleines ou les demies) : les matchs qui commencent dans les 30
    minutes (lus dans debuts.json : 0 requête pour le savoir ; aucun match : 0 requête), UNE requête pour eux tous :
    leur cote juste avant le match (la clôture).
  • Quota : poste « hockey » du quota commun (scripts/quota_oddspapi.py, 400 requêtes par mois, rang 4) ; la garde est
    consultée avant chaque requête (les sondes à la main ne sont pas bloquées). Coût attendu : 2 requêtes par jour pour
    le programme, 3 à 5 les soirs de matchs pour les clôtures → environ 150 à 200 par mois en saison, 0 hors saison.
  • Données : prive/hockey/cotes/AAAA-MM.json (mois du début), une entrée par match (clé : identifiant du fournisseur) :
    {comp, commence_time, home, away, history: [{t, home, away}], h3: [{t, home, nul, away}]}. Une clôture n'est fiable
    que si son dernier point est pris au plus 35 minutes avant le début (cotes_basket.fiable).
  • Journal public : des nombres seulement, jamais un prix, un nom de book ou d'équipe.
"""
import datetime as dt
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)
import cotes_basket as CB  # noqa: E402

PAQUET = 1268
PREFIXE = 'prive/hockey/cotes/'
CLE_CONFIG, CLE_DEBUTS, CLE_SONDE = PREFIXE + 'config.json', PREFIXE + 'debuts.json', PREFIXE + 'sonde.json'
BOOK = CB.BOOK
POSTE = 'hockey'
EXCLUS = re.compile(r'pre[\s-]*season|preseason|all[\s-]*star|women|femmes|pwhl|\bahl\b|\bechl\b|junior|esports?|simulated|srl|\bu\d{2}\b', re.I)
NOM_1N2 = re.compile(r'1\s*x\s*2|3[\s-]*way|regular\s*time|regulation|temps\s*r[ée]glementaire|60\s*min', re.I)


def trouver_sport(sports):
    """→ identifiant du hockey sur glace (« Ice Hockey », ou « Hockey » seul : jamais le hockey sur gazon), ou None."""
    for d in CB._dicts(sports):
        i, n = d.get('sportId', d.get('id')), CB._nom(d, 'sportName', 'name', 'slug')
        if i is not None and re.search(r'hockey', n, re.I) and not re.search(r'field|gazon|roller|street|e-?sport', n, re.I):
            return i
    return None


def trouver_nhl(tournois):
    """→ [(id, nom, catégorie)] des candidats NHL, le nom exact « NHL » d'abord, puis le plus court."""
    out, vus = [], set()
    for d in CB._dicts(tournois):
        i, n = d.get('tournamentId', d.get('id')), CB._nom(d, 'tournamentName', 'name')
        if i is None or not n or (i, n) in vus:
            continue
        cat = CB._nom(d, 'categoryName', 'countryName', 'category', 'country')
        if re.search(r'\bnhl\b', n, re.I) and not EXCLUS.search(n) and not EXCLUS.search(cat):
            out.append((i, n, cat))
            vus.add((i, n))
    out.sort(key=lambda t: (t[1].strip().lower() != 'nhl', len(t[1])))
    return out


def marche_1n2(fixtures, noms, book=BOOK):
    """→ {id, home, nul, away, nom} du marché à 3 issues « 60 minutes », reconnu par son NOM seulement, ou None."""
    vus = {}
    for fx in fixtures or []:
        par = {}
        for v in CB._cotes_book(fx, book):
            if v.get('marketId') is not None:
                par.setdefault(v['marketId'], []).append(v)
        for mid, L in par.items():
            if len({v.get('outcomeId') for v in L}) == 3 and NOM_1N2.search(noms.get(mid, '')) \
                    and not re.search(r'period|1st|2nd|3rd|p\d|handicap|total|over|under', noms.get(mid, ''), re.I):
                lab = {str(v.get('bookmakerOutcomeId') or '').lower(): v.get('outcomeId') for v in L}
                if {'home', 'away'} <= set(lab) and ({'draw'} & set(lab) or {'x'} & set(lab) or {'tie'} & set(lab)):
                    nul = lab.get('draw', lab.get('x', lab.get('tie')))
                    vus.setdefault(mid, [0, lab['home'], nul, lab['away']])[0] += 1
    if len(vus) != 1:
        return None                                          # aucun, ou plusieurs : on ne devine pas
    mid, (n, h, x, a) = next(iter(vus.items()))
    return {'id': mid, 'home': h, 'nul': x, 'away': a, 'nom': noms.get(mid, ''), 'matchs': n} if n >= 3 else None


def cotes_1n2(fx, config):
    """(domicile, nul, extérieur) du marché 60 minutes de la config, ou None (absent ou ambigu)."""
    m = config.get('marche_1n2')
    if not m:
        return None
    V = {m['home']: set(), m['nul']: set(), m['away']: set()}
    for v in CB._cotes_book(fx, config.get('book', BOOK)):
        if v.get('marketId') == m['id'] and v.get('outcomeId') in V and v.get('active', True) and v.get('mainLine') is not False:
            try:
                V[v['outcomeId']].add(round(float(v.get('price')), 3))
            except (TypeError, ValueError):
                return None
    if any(len(s) != 1 for s in V.values()):
        return None
    t = tuple(V[k].pop() for k in (m['home'], m['nul'], m['away']))
    return t if all(x > 1 for x in t) else None


def ranger(cf, config, fixtures, maintenant, avec_debuts):
    """Les points de la courbe (vainqueur, et 60 minutes si la config l'a) ; les heures de début si avec_debuts."""
    mois_vus = sorted({CB._iso(f.get('startTime'))[:7] for f in fixtures if f.get('startTime')} - {''})
    mois = {m: CB._lire(cf, f'{PREFIXE}{m}.json', {}) or {} for m in mois_vus}
    n = CB.enregistrer(mois, fixtures, config, maintenant)
    t = maintenant.strftime('%Y-%m-%dT%H:%M:%SZ')
    n3 = 0
    for fx in fixtures or []:
        debut, c3 = CB._iso(fx.get('startTime')), cotes_1n2(fx, config)
        q = CB._quand(debut)
        e = (mois.get(debut[:7]) or {}).get(str(fx.get('fixtureId')))
        if e is None or not c3 or not q or q <= maintenant:
            continue
        H = e.setdefault('h3', [])
        if not H or H[-1]['t'][:16] != t[:16]:
            H.append({'t': t, 'home': c3[0], 'nul': c3[1], 'away': c3[2]})
            n3 += 1
    for m, M in mois.items():
        if M:
            CB._ecrire(cf, f'{PREFIXE}{m}.json', M)
    if avec_debuts:
        CB._ecrire(cf, CLE_DEBUTS, CB.debuts(fixtures, config, maintenant, CB._lire(cf, CLE_DEBUTS, {})))
    return n, n3


def sonde(cf, api, maintenant, envoyer=CB.envoyer_telegram, journal=print):
    L = [f'## Sonde des cotes NHL ({maintenant:%d/%m/%Y %H:%M} UTC)', '']
    sports, st = api('/sports', None)
    sid = trouver_sport(sports)
    if sid is None:
        L.append(f'❌ Hockey sur glace introuvable (statut {st}).')
        CB._resume(L)
        journal('\n'.join(L))
        envoyer('🏒 Sonde des cotes NHL : hockey sur glace introuvable chez le fournisseur.')
        return None
    tournois, _ = api('/tournaments', {'sportId': sid})
    T = trouver_nhl(tournois)
    L.append(f'Hockey sur glace : {sid} · candidats NHL : {len(T)}')
    if not T:
        CB._resume(L)
        journal('\n'.join(L))
        envoyer('🏒 Sonde des cotes NHL : la NHL est introuvable chez le fournisseur.')
        return None
    marches, _ = api('/markets', {'sportId': sid})
    noms = CB.noms_marches(marches)
    data, st = api('/fixtures/odds/main', {'tournamentId': T[0][0], 'bookmakers': BOOK})
    F = CB._fixtures(data)
    cotes = sum(1 for f in F if CB._cotes_book(f, BOOK))
    L.append(f'Matchs NHL à venir : {len(F)}, cotés par le book de référence : {cotes} (statut {st})')
    m = CB.choisir_marche(CB.marches_candidats(F), noms)
    m3 = marche_1n2(F, noms)
    config = None
    if m:
        config = {'paquet': PAQUET, 'le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'sport_id': sid, 'book': BOOK,
                  'tournois': {'nhl': T[0][0]}, 'marche': {'id': m[0], 'home': m[1], 'away': m[2], 'raison': m[3], 'nom': noms.get(m[0], '')},
                  'marche_1n2': m3}
        CB._ecrire(cf, CLE_CONFIG, config)
        L.append(f"✅ Marché vainqueur reconnu ({m[3]}) ; 60 minutes : {'reconnu' if m3 else 'non reconnu (seul le vainqueur sera relevé)'}. La collecte démarre.")
    else:
        L.append('⚠️ Marché vainqueur pas reconnu avec certitude : rien écrit, la collecte ne démarre pas.')
    CB._ecrire(cf, CLE_SONDE, {'le': maintenant.strftime('%Y-%m-%dT%H:%M:%SZ'), 'sport_id': sid, 'nhl': T[:5], 'matchs': len(F),
                               'cotes': cotes, 'noms': {str(k): v for k, v in noms.items()}, 'config': config})
    CB._resume(L)
    journal('\n'.join(L))
    envoyer('🏒 Sonde des cotes NHL\n' + (f'✅ La collecte démarre ({cotes} matchs à venir cotés ; 60 minutes : {"oui" if m3 else "non"}).'
                                         if config else '⚠️ Pas concluant. Envoie le résumé du lancement à Claude.'))
    return config


def programme(cf, api, maintenant, journal=print):
    config = CB._lire(cf, CLE_CONFIG)
    if not config:
        journal('cotes NHL : pas de config (sonde à faire), 0 requête')
        return 'sans_config'
    data, st = api('/fixtures/odds/main', {'tournamentId': config['tournois']['nhl'], 'bookmakers': config.get('book', BOOK)})
    F = CB._fixtures(data)
    n, n3 = ranger(cf, config, F, maintenant, True)
    journal(f'cotes NHL (programme) : {len(F)} matchs, {n} points vainqueur, {n3} points 60 minutes (statut {st})')
    return 'ok'


def avant(cf, api, maintenant, journal=print):
    config = CB._lire(cf, CLE_CONFIG)
    if not config:
        journal('cotes NHL : pas de config, 0 requête')
        return 'sans_config'
    ids = CB.a_capturer(CB._lire(cf, CLE_DEBUTS, {}), maintenant)
    if not ids:
        journal('cotes NHL (avant) : aucun match dans les 30 minutes, 0 requête')
        return 'rien'
    data, st = api('/fixtures/odds/main', {'fixtureIds': ','.join(ids), 'bookmakers': config.get('book', BOOK)})
    n, n3 = ranger(cf, config, CB._fixtures(data), maintenant, False)
    journal(f'cotes NHL (avant) : {len(ids)} matchs à clôturer, {n} points vainqueur, {n3} points 60 minutes (statut {st})')
    return 'ok'


def main(argv):
    mode = (argv[1] if len(argv) > 1 else 'programme').strip() or 'programme'
    import r2_io
    cf = r2_io.client(quiet=True)
    if cf is None:
        print('::warning::cotes NHL : coffre R2 indisponible, rien fait')
        return 0
    import oddspapi_v5 as ov
    os.environ.setdefault('ODDS_RETRIES', '1')
    if not ov.KEY:
        print('::warning::cotes NHL : clé du fournisseur absente, rien fait')
        return 0
    import quota_oddspapi as Q
    garde = Q.garde(POSTE, ov=ov, cf=cf)
    if mode != 'sonde' and not garde.peut(1):
        print(garde.ligne(f'cotes NHL ({mode})'))
        return 0
    api = lambda chemin, params: ov.api_get(chemin, params)
    maintenant = dt.datetime.now(dt.timezone.utc)
    {'sonde': sonde, 'programme': programme, 'avant': avant}.get(mode, programme)(cf, api, maintenant)
    print(f"cotes NHL : {ov.REQUETES_RESEAU} requête(s) ; quota restant {(ov.QUOTA or {}).get('remaining', '?')}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
