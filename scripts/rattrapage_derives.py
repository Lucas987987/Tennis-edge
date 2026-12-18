#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rattrapage_derives.py — marchés dérivés Pinnacle des 60 derniers jours (21/10/2026).

La collecte garde désormais total de sets, handicap de sets, total et handicap
de jeux (marches_derives.py), mais seulement pour les matchs récupérés après
son installation. Ce rattrapage redemande UNE fois l'historique Pinnacle de
chaque match déjà collecté (courbe Pinnacle connue) qui n'a pas encore ses
marchés dérivés, du plus RÉCENT au plus ancien (les plus vieux risquent de ne
plus être servis : on prend d'abord ce qui est sûr).

Garde-fous, identiques à fetch_book_curves : réserve pour le reste du projet
jusqu'au renouvellement (consommation mesurée × 1,3, plancher CAPTURE_PAR_JOUR),
plancher de fin de cycle (QUOTA_PLANCHER), arrêt au premier 429, plafond par
run (RATTRAPAGE_MAX). Un match sans réponse est noté (derives_absences.json)
et n'est jamais redemandé. Rien n'est réécrit dans hist_book / set1 / set2.

Env : RAPIDAPI_KEY, RATTRAPAGE_MAX (def 2600), RATTRAPAGE_JOURS (def 60),
      DERIVES_BOOK (def pinnacle), CLV_COOLDOWN, ODDSPAPI_CACHE (def on).

1075 (18/12/2026, Lucas : « rattrapage_derives demande lui aussi l'historique sans utiliser le cache ») : la requête
/fixtures/odds/historical du book « pinnacle » est la même que celle de fetch_clv.py et fetch_book_curves.py. Branchée
comme fetch_book_curves sur le cache commun (scripts/cache_oddspapi.py) : une réponse FINALE déjà rangée est relue
(0 requête, aucun contrôle de quota, comptée dans « economies » du poste tennis_courbes) ; sinon la requête part comme
avant et sa réponse est rangée. Le plafond du run (RATTRAPAGE_MAX) et « demandes » restent des requêtes réellement
envoyées. Sortie identique (mêmes lignes, mêmes absences). Sans coffre, ODDSPAPI_CACHE=off ou autre book : comme avant.
"""
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oddspapi_v5 as ov  # noqa: E402
import closing_store  # noqa: E402
import marches_derives as md  # noqa: E402
import fetch_book_curves as F  # noqa: E402  (mêmes uid, mêmes garde-fous de quota)
import quota_oddspapi as Q  # noqa: E402  1072 (18/12/2026) : le quota commun (poste tennis_courbes, comme les courbes)
import cache_oddspapi as CO  # noqa: E402  1075 (18/12/2026) : le cache commun des réponses (paquet 1074)

MAX = int(os.environ.get('RATTRAPAGE_MAX', '2600'))
JOURS = int(os.environ.get('RATTRAPAGE_JOURS', '60'))
BOOK = os.environ.get('DERIVES_BOOK', 'pinnacle')
ABSENCES = os.environ.get('DERIVES_ABSENCES', 'derives_absences.json')
RAPPORT = os.environ.get('DERIVES_RAPPORT', 'derives_rattrapage.json')


def candidats(closing, deja_book, deja_derives, absences, now):
    """[(uid, m, fid, start)] du plus récent au plus ancien : courbe BOOK connue, dérivés absents."""
    out = []
    limite = now - datetime.timedelta(days=JOURS)
    for raw, m in closing.items():
        fid = m.get('fixture_id') or m.get('id')
        ct = m.get('commence_time', '')
        if not fid or not ct:
            continue
        home, away = m.get('home', ''), m.get('away', '')
        uid = f"{ct[:10]}_{F._slug(home)}_{F._slug(away)}" if home and away else raw
        try:
            start = datetime.datetime.fromisoformat(ct.replace('Z', '+00:00')).replace(tzinfo=None)
        except ValueError:
            continue
        if not (limite <= start <= now - datetime.timedelta(hours=3)):
            continue
        if uid not in deja_book or uid in deja_derives or uid in absences:
            continue
        out.append((uid, m, fid, start))
    out.sort(key=lambda x: x[3], reverse=True)
    vus, uniq = set(), []
    for x in out:                       # un même match peut figurer deux fois dans closing_lines
        if x[0] not in vus:
            vus.add(x[0])
            uniq.append(x)
    return uniq


def connus(marche, book=None):
    s = set()
    for line in ov.iter_hist_lines(marche):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if book is None or d.get('book') == book:
            s.add(d.get('uid'))
    return s


def main():
    if not ov.KEY:
        print("❌ RAPIDAPI_KEY absente")
        return 1
    if not closing_store.exists(F.CLOSING_FILE):
        print("Pas de closing_lines.json")
        return 1
    now = datetime.datetime.utcnow()
    closing = closing_store.load_all(F.CLOSING_FILE, max_age_days=None)
    deja_book, deja_derives = connus('book', BOOK), connus('derives', BOOK)
    try:
        absences = json.load(open(ABSENCES, encoding='utf-8'))
    except (OSError, ValueError):
        absences = {}
    todo = candidats(closing, deja_book, deja_derives, absences, now)
    print(f"{BOOK} : {len(deja_book)} matchs avec courbe, {len(deja_derives)} déjà avec dérivés ; "
          f"{len(todo)} à rattraper sur {JOURS} jours (plafond du run : {MAX})")
    if not todo:
        return 0
    if len(deja_book) < 100:
        print("❌ historique des courbes presque vide (R2 non rapatrié ?) : rien n'est demandé.")
        return 1
    # 1072 (18/12/2026, Lucas : « Ok revois le quota oddspapi ») : poste tennis_courbes du quota commun, en plus des
    # garde-fous d'avant (inchangés). Refus : arrêt propre. Sans mémoire commune : rien ne change.
    garde = Q.garde('tennis_courbes', ov=ov)
    table = md.charger_table(demander=lambda: ov.api_get('/markets', {'sportId': ov.TENNIS_SPORT_ID})[0])
    if not table:
        print("❌ table des marchés indisponible : rien n'est demandé.")
        return 1
    try:
        precedent = json.load(open(F.COUVERTURE, encoding='utf-8'))
    except (OSError, ValueError):
        precedent = {}
    reserve, mesure = F.CAPTURE_PAR_JOUR, None
    demandes, gardes, vides, arret = 0, 0, 0, None
    # 1075 : `traites` = matchs vus (demandés OU relus au cache commun) ; `demandes` = requêtes réellement envoyées.
    # Sans cache (pas de coffre, ODDSPAPI_CACHE=off, book autre que « pinnacle ») : traites == demandes, rien ne change.
    cache = CO.ouvrir() if BOOK == 'pinnacle' else CO.ouvrir(cf=None)
    traites, depuis_cache = 0, 0
    path = ov.current_hist_partition_path('derives')
    with open(path, 'a', encoding='utf-8') as fd:
        for uid, m, fid, start in todo:
            # 1075 : une réponse FINALE déjà rangée au cache commun (même règle que fetch_book_curves : partielle=False,
            # jamais une courbe encore en cours) est relue — 0 requête, aucun contrôle de quota, économie comptée.
            data, origine = (cache.servir('historique', fid, book=BOOK, debut=start, partielle=False, ov=ov)
                             if cache.actif() else (None, None))
            if origine == 'cache':
                traites += 1
                depuis_cache += 1
            else:
                if demandes >= MAX:
                    arret = f"plafond du run ({MAX})"
                    break
                if ov.QUOTA.get('remaining') is not None and demandes <= 1:
                    reserve, mesure = F.reserve_mesuree(precedent, ov.QUOTA['remaining'], now)
                marge = F.marge_quota(reserve)
                if marge is not None and marge <= 0:
                    arret = (f"quota : {ov.QUOTA.get('remaining')} restants, réservés au reste du projet "
                             f"({reserve}/jour jusqu'au renouvellement)")
                    break
                if ov.QUOTA_HIT:
                    arret = "quota épuisé (429)"
                    break
                if not garde.peut(1):
                    arret = f"quota commun : {garde.raison} (poste tennis_courbes)"
                    break
                time.sleep(F.COOLDOWN)
                demandes += 1
                traites += 1
                try:
                    if cache.actif():
                        # 1075 : même requête qu'ov.historical (mêmes chemin et paramètres), réponse rangée au cache
                        data = cache.demander('historique', fid, ov, book=BOOK, debut=start)
                    else:
                        data = ov.historical(fid, BOOK)
                except Exception as e:  # noqa: BLE001
                    print(f"  ⚠️ {uid}: {e}")
                    continue
            res = md.resumer(data, BOOK, table, start)
            if res:
                # 1056 (17/12/2026, Lucas : « On doit garder toutes les informations […] ») : la ligne est écrite dès
                # qu'un marché est revenu (tous gardés) ; les comptes restent ceux d'avant (marchés dérivés historiques)
                fd.write(json.dumps(md.ligne(uid, fid, BOOK, m, start, res), ensure_ascii=False) + '\n')
                if md.a_derives(res):
                    gardes += 1
                else:
                    vides += 1
            else:
                absences[uid] = now.isoformat(timespec='seconds')
                vides += 1
            if origine is None and demandes % 200 == 0:
                print(f"  … {demandes} demandes · {gardes} gardés · {vides} sans marché · quota {ov.QUOTA.get('remaining')}",
                      flush=True)
    try:
        if os.path.getsize(path) == 0:
            os.remove(path)
    except OSError:
        pass
    limite = (now - datetime.timedelta(days=JOURS + 1)).date().isoformat()
    absences = {k: v for k, v in absences.items() if k[:10] >= limite}
    with open(ABSENCES, 'w', encoding='utf-8') as f:
        json.dump(absences, f, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    rap = {'ecrit_le': now.isoformat(timespec='seconds'), 'book': BOOK, 'demandes': demandes, 'gardes': gardes,
           'sans_marche': vides, 'restants': max(0, len(todo) - traites), 'arret': arret,
           'depuis_cache': depuis_cache,   # 1075 : réponses finales relues au cache commun (0 requête)
           'reserve_par_jour': reserve, 'conso_mesuree_par_jour': mesure,
           'quota': {k: ov.QUOTA.get(k) for k in ('limit', 'remaining', 'reset_s')}}
    with open(RAPPORT, 'w', encoding='utf-8') as f:
        json.dump(rap, f, ensure_ascii=False, indent=1)
    print(f"Rattrapage : {demandes} demandes, {gardes} matchs gardés, {vides} sans marché dérivé, "
          f"{rap['restants']} restants{' — arrêt : ' + arret if arret else ''} · quota restant {ov.QUOTA.get('remaining')}")
    if cache.actif():
        print(cache.ligne('rattrapage'))     # 1075 : des nombres seulement
    return 0


if __name__ == '__main__':
    sys.exit(main())
