#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
foot/prix_direct_foot.py — paquet 1064 (17/12/2026, Lucas : « les courbes de prix pour le foot, comme au tennis et au
basket »). LE PRIX DE RÉFÉRENCE 1 N 2 DE CHAQUE MATCH DE FOOT, pour la fiche d'un match (algo/foot.html) : la courbe
de chaque issue à l'accès Plus (/bc/foot_direct.json) et, pour tous, sur les seuls matchs offerts du jour
(/bc/foot_mdj.json). Le pendant de scripts/prix_direct.py (tennis) et de basket/prix_direct_basket.py (basket), dont il
reprend la forme (reduire, _iso, tranches de bilan_cotes).

Une INFORMATION, jamais un conseil : aucune sélection, aucun rendement. L'algo foot n'est pas touché (il reste
indépendant des prix) et RIEN n'entre dans foot/brut. La source n'est jamais nommée sur le site.

ENQUÊTE (17/12/2026) — ce qui existe déjà pour les prix du foot dans ce dépôt
  - foot/collecte_foot.py, foot/espn_foot.py, foot/equipes_foot.py, foot/absents_foot.py : AUCUN prix n'est lu ni
    écrit (foot/brut ne contient que des résultats, des calendriers, des noms et des faits).
  - foot/decalages_foot.py (foot_quotidien.yml, 3 passages par jour) : lit EN MÉMOIRE les fichiers gratuits de
    football-data (saisons et « fixtures.csv », les matchs à venir avec leurs prix d'avant-match) et ne garde au coffre
    que des probabilités rendues justes (prive/foot/cotes/). Aucune courbe, aucune heure de relevé.
  - simulateur/radar_valeur.py : au foot, rejeu indicatif sur football-data seulement (pas de direct).
  - Coupes d'Europe : résultats ESPN seulement — aucun prix nulle part (fixtures.csv ne les couvre pas).
  - Les workers ligue1-odds / pl-odds (base D1) appartiennent à un autre dépôt : ni leur adresse de lecture ni leur
    schéma ne sont ici, et le worker « algo » n'a aucune liaison D1 (workers/algo/wrangler.toml).
  - Le fournisseur payant du tennis et du basket n'est pas interrogé pour le foot (quota partagé, compté).
  → La seule source gratuite DÉJÀ EN PLACE qui couvre la Ligue 1 et la Premier League (et les 5 autres championnats
    publiés) est « fixtures.csv » de football-data. C'est elle que ce script relève (1 téléchargement gratuit par
    passage, 0 requête au fournisseur payant).

RÈGLE ÉCRITE AVANT LE CODE
  - Relevé (--releve) : à chaque passage, « fixtures.csv » est lu en mémoire. Pour chaque match des 7 championnats
    publiés (collecte_foot.DIVS) : le prix d'avant-match de la RÉFÉRENCE (colonnes PSH, PSD, PSA, et elles seules :
    mélanger des colonnes fabriquerait des mouvements qui n'existent pas). Un prix compte s'il est entre 1,01 et 1000
    et si la somme des trois inverses est entre 0,97 et 1,5 (sinon : rien pour ce match à ce passage).
  - Identifiant : celui du site, « DIV:AAAA-MM-JJ:Domicile:Extérieur » (noms de football-data, comme
    foot/previsions_foot.py) : le rattachement est exact, sans approximation de noms.
  - Un POINT n'est ajouté que si l'un des trois prix a CHANGÉ depuis le point précédent du match (football-data ne met
    pas son fichier à jour à chaque passage : répéter la même photo ferait croire à un prix stable qu'on n'a pas
    observé). L'heure du point est celle de notre lecture. « vu » garde la dernière lecture où ce prix était encore
    publié. Jamais un point au coup d'envoi ou après.
  - Garde : prive/foot/cotes/prix.json (coffre privé, jamais le dépôt) ; un match est oublié GARDE_JOURS jours après
    son début.
  - Courbe d'un match (--construire, fait à chaque passage après le relevé) : les matchs du SITE (site/algo/foot.json,
    lecture seule) qui commencent dans les HORIZON_H heures ou ont commencé depuis moins de GARDE_H heures. Il faut au
    moins 2 points DIFFÉRENTS (au moins un changement observé) ; la courbe de chaque issue va du premier point au
    dernier, prolongée jusqu'à « vu » (le prix encore publié à notre dernière lecture d'avant le début), au plus
    POINTS points. FIGÉE au début du match. Ordre des issues : 1 (domicile), N (nul), 2 (extérieur).
  - Fichier Plus : {paquet, genere_le, matchs: {"<id>": {d, maj, fige, o, j: [{tr, mv, c: [[iso, prix], …]} × 3]}}}
    (tr : tranche du dernier prix, celles de la carte du tennis ; mv : mouvement depuis le premier point, en %) →
    prive/site/bilan_cotes/foot_direct.json, servi à l'accès Plus seulement (/bc/foot_direct.json).
  - Fichier PUBLIC, séparé : les seuls matchs OFFERTS du jour (« offerts » du fichier du site), pas commencés depuis
    plus de OFFERT_GARDE_H heures, sans « tr », sans « mv », sans « o » — aucun autre match →
    prive/site/bilan_cotes/foot_mdj.json, servi à tous (/bc/foot_mdj.json). Aucun : « matchs » vide.
  - Journal (public) : des nombres seulement — jamais un prix, une équipe, un nom de source ou de book. Le workflow le
    lance en plus sous scripts/discret.py.

LIMITE (dite sur la fiche par « depuis notre premier relevé », et dans le rapport du paquet 1064) : football-data
publie ses prix d'avant-match environ deux fois par semaine ; une courbe n'aura le plus souvent que 2 ou 3 points, et
beaucoup de matchs n'en auront pas. Une vraie courbe (un point toutes les 3 h) demande une collecte dédiée : le format
du coffre (h : [[t, p1, pN, p2], …]) est fait pour la recevoir sans rien changer en aval.

Usage : python foot/prix_direct_foot.py [--releve] [--construire] [--r2] [--site DOSSIER (foot.json)]
        [--csv FICHIER (fixtures déjà lu)] [--local DOSSIER (prix.json, foot_direct.json, foot_mdj.json)]
        Sans --releve ni --construire : les deux.
"""
import csv
import datetime as dt
import io
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
sys.path.insert(0, ICI)
import bilan_cotes as BC  # noqa: E402 — mêmes tranches que la carte du tennis
import collecte_foot as CO  # noqa: E402 — championnats publiés, dates, téléchargement, adresse du calendrier
import prix_direct as PD  # noqa: E402 — même forme que le tennis (reduire, _iso, _dt)

PAQUET = 1064
CLE_GARDE = 'prive/foot/cotes/prix.json'                     # les points relevés (privé)
CLE_DIRECT = 'prive/site/bilan_cotes/foot_direct.json'       # accès Plus (/bc/foot_direct.json)
CLE_MDJ = 'prive/site/bilan_cotes/foot_mdj.json'             # pour tous (/bc/foot_mdj.json)
CLE_SITE = 'site/algo/foot.json'                             # les matchs du site (lecture seule)
COLONNES = ('PSH', 'PSD', 'PSA')                             # la référence, et elle seule (1, N, 2)
HORIZON_H = 72
GARDE_H = 72
OFFERT_GARDE_H = 24
GARDE_JOURS = 10
POINTS = PD.POINTS
UTC = dt.timezone.utc


# ------------------------------------------------------------------------------------------------------- relevé
def _prix(v):
    try:
        x = float(str(v or '').strip().replace(',', '.'))
    except ValueError:
        return None
    return round(x, 2) if math.isfinite(x) and 1.01 <= x <= 1000 else None


def lire_fixtures(texte, divs=None):
    """{id du site: (début UTC, [p1, pN, p2])} — les matchs des championnats publiés qui ont les trois prix de la
    référence, cohérents. Lecteur tolérant : une ligne illisible est sautée ; aucune autre colonne n'est lue."""
    divs = CO.DIVS if divs is None else divs
    out = {}
    for r in csv.DictReader(io.StringIO((texte or '').lstrip('\ufeff'))):
        r = {(k or '').strip(): v for k, v in r.items() if isinstance(v, str) or v is None}
        div = (r.get('Div') or '').strip()
        d = CO.date_iso(r.get('Date') or '')
        dom, ext = (r.get('HomeTeam') or '').strip(), (r.get('AwayTeam') or '').strip()
        if div not in divs or not d or not dom or not ext or dom == ext:
            continue
        p = [_prix(r.get(c)) for c in COLONNES]
        if any(x is None for x in p) or not 0.97 <= sum(1 / x for x in p) <= 1.5:
            continue
        heure = (r.get('Time') or '').strip()
        try:
            debut = PD._dt(debut_utc(d, heure))
        except ValueError:
            continue
        out[f'{div}:{d}:{dom}:{ext}'] = (debut, p)
    return out


def debut_utc(date, heure):
    """football-data donne l'heure de Londres ; sans heure, midi (comme foot/previsions_foot.py)."""
    import zoneinfo
    h, m = (heure.split(':') + ['0'])[:2] if heure else ('12', '0')
    d = dt.datetime.fromisoformat(date).replace(hour=int(h), minute=int(m), tzinfo=zoneinfo.ZoneInfo('Europe/London'))
    return d.astimezone(UTC).strftime('%Y-%m-%dT%H:%MZ')


def ajouter(garde, releves, maintenant):
    """Ajoute les relevés du passage à la garde (en place) ; → (points ajoutés, matchs vus). Un point seulement si
    un prix a changé ; jamais au coup d'envoi ou après ; « vu » = la dernière lecture d'avant le début."""
    M = garde.setdefault('matchs', {})
    t, ajoutes, vus = PD._iso(maintenant), 0, 0
    for mid, (debut, p) in sorted(releves.items()):
        if debut is None or debut <= maintenant:
            continue
        vus += 1
        e = M.get(mid)
        if not isinstance(e, dict) or not isinstance(e.get('h'), list):
            e = M[mid] = {'d': PD._iso(debut), 'h': []}
        e['d'] = PD._iso(debut)
        if not e['h'] or list(e['h'][-1][1:]) != list(p):
            e['h'].append([t] + list(p))
            ajoutes += 1
        e['vu'] = t
    lim = maintenant - dt.timedelta(days=GARDE_JOURS)
    for mid in [k for k, e in M.items() if not isinstance(e, dict) or (PD._dt(e.get('d')) or lim) <= lim]:
        del M[mid]
    garde['paquet'], garde['maj'] = PAQUET, t
    return ajoutes, vus


def sans_suivi_dedie(garde, releves):
    """1072 (18/12/2026, Lucas : « Ok revois le quota oddspapi ») : un match suivi par la collecte dédiée
    (foot/suivi_prix_foot.py, marqué src « op » dans la garde) ne reçoit plus de point de football-data : sa photo,
    prise avant notre lecture mais datée de notre lecture, ferait un faux mouvement sur la courbe."""
    M = (garde or {}).get('matchs') or {}
    return {k: v for k, v in releves.items() if not (isinstance(M.get(k), dict) and M[k].get('src') == 'op')}


# ---------------------------------------------------------------------------------------------------- courbes
def matchs_du_site(doc, maintenant):
    """[{id, debut, offert}] des matchs du site dans la fenêtre (championnats et coupes : les coupes n'ont aucun point
    pour l'instant, rien ne leur sera inventé)."""
    bas, haut = maintenant - dt.timedelta(hours=GARDE_H), maintenant + dt.timedelta(hours=HORIZON_H)
    off = set(x for x in (doc.get('offerts') or []) if isinstance(x, str)) if isinstance(doc, dict) else set()
    out, vus = [], set()
    for m in (doc.get('matchs') if isinstance(doc, dict) else None) or []:
        if not isinstance(m, dict) or not isinstance(m.get('id'), str) or m['id'] in vus:
            continue
        debut = PD._dt(m.get('debut'))
        if debut is None or not (bas < debut <= haut):
            continue
        vus.add(m['id'])
        out.append({'id': m['id'], 'debut': debut, 'offert': m['id'] in off or m.get('offert') is True,
                    'fini': 'score' in m or m.get('fini') is True})
    return out


def points(e, debut, maintenant):
    """Les points d'une entrée de la garde, d'avant le début : ([(t, (p1, pN, p2))], heure de la dernière lecture)."""
    lim = min(debut, maintenant)
    L = []
    for x in e.get('h') or []:
        if not isinstance(x, list) or len(x) != 4:
            continue
        t, p = PD._dt(x[0]), [_prix(v) for v in x[1:]]
        if t is not None and t < debut and t <= lim and all(p):
            L.append((t, tuple(p)))
    L.sort()
    vu = PD._dt(e.get('vu'))
    return L, (vu if vu is not None and vu < debut and vu <= lim else None)


def issue(L, i, vu):
    """Une issue : tranche du dernier prix, mouvement depuis le premier point (en %), courbe réduite."""
    pts = [(t, p[i]) for t, p in L]
    if vu is not None and vu > pts[-1][0]:
        pts.append((vu, pts[-1][1]))                          # le prix encore publié à notre dernière lecture
    o, d = pts[0][1], pts[-1][1]
    return {'tr': BC.NOMS_TRANCHES[BC.tranche(float(d))], 'mv': round(100 * (d / o - 1), 1),
            'c': [[PD._iso(t), round(c, 2)] for t, c in PD.reduire(pts, POINTS)]}


def construire(garde, site, maintenant):
    """(document Plus, document public, compte) — compte : des nombres seulement."""
    S = matchs_du_site(site, maintenant)
    G = (garde or {}).get('matchs') or {}
    M, pub = {}, {}
    for m in S:
        e = G.get(m['id'])
        if not isinstance(e, dict):
            continue
        L, vu = points(e, m['debut'], maintenant)
        if len(L) < 2:
            continue                                            # aucun changement observé : pas encore une courbe
        J = [issue(L, i, vu) for i in range(3)]
        x = {'d': PD._iso(m['debut']), 'maj': PD._iso(max(vu or L[-1][0], L[-1][0])), 'fige': m['debut'] <= maintenant,
             'o': PD._iso(L[0][0]), 'j': J}
        M[m['id']] = x
        if m['offert'] and not m['fini'] and m['debut'] > maintenant - dt.timedelta(hours=OFFERT_GARDE_H):
            pub[m['id']] = {'d': x['d'], 'maj': x['maj'], 'fige': x['fige'], 'j': [{'c': [list(p) for p in j['c']]} for j in J]}
    gen = PD._iso(maintenant)
    compte = {'site': len(S), 'gardes': len(G), 'courbes': len(M), 'offerts': sum(1 for m in S if m['offert']),
              'offerts_courbe': len(pub)}
    return ({'paquet': PAQUET, 'genere_le': gen, 'matchs': dict(sorted(M.items()))},
            {'genere_le': gen, 'matchs': dict(sorted(pub.items()))}, compte)


def journal(compte, releve=None):
    """Les lignes du journal : des nombres, jamais un nom ni un prix."""
    out = []
    if releve is not None:
        out.append(f"prix foot : relevé {'indisponible' if releve.get('erreur') else 'lu'}, {releve.get('vus', 0)} match(s) "
                   f"à venir avec un prix, {releve.get('ajoutes', 0)} point(s) ajouté(s), {releve.get('gardes', 0)} match(s) gardé(s)")
    if compte is not None:
        out.append(f"prix foot : {compte['site']} match(s) du site dans la fenêtre, {compte['gardes']} gardé(s), "
                   f"{compte['courbes']} courbe(s) ; matchs offerts : {compte['offerts']}, avec courbe publique : "
                   f"{compte['offerts_courbe']}")
    return out


# --------------------------------------------------------------------------------------------------- lecture
def _json(brut, defaut):
    try:
        d = json.loads(brut) if brut else defaut
    except (ValueError, TypeError):
        return defaut
    return d if isinstance(d, dict) else defaut


def _lire_fichier(chemin, defaut):
    try:
        with open(chemin, encoding='utf-8') as f:
            return _json(f.read(), defaut)
    except OSError:
        return defaut


def main(argv=None, maintenant=None, cf=None, telecharger=None):
    args = list(sys.argv[1:] if argv is None else argv)

    def option(nom):
        if nom in args:
            i = args.index(nom)
            v = args[i + 1] if i + 1 < len(args) else None
            del args[i:i + 2]
            return v
        return None
    site_d, csv_f, local = option('--site'), option('--csv'), option('--local')
    releve, faire = '--releve' in args, '--construire' in args
    if not releve and not faire:
        releve = faire = True
    maintenant = maintenant or dt.datetime.now(UTC)
    if not local and cf is None:
        import r2_io
        cf = r2_io.client(quiet=True)
        if cf is None:
            print('::warning::prix foot : coffre R2 indisponible, rien fait')
            return 0
    T = 'application/json; charset=utf-8'

    def lire(cle, nom):
        if local:
            return _lire_fichier(os.path.join(local, nom), None)
        try:
            return _json(cf.get(cle), None)
        except Exception:  # noqa: BLE001
            return None

    def ecrire(cle, nom, doc):
        texte = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
        if local:
            os.makedirs(local, exist_ok=True)
            with open(os.path.join(local, nom), 'w', encoding='utf-8') as f:
                f.write(texte)
        else:
            cf.put(cle, texte.encode('utf-8'), content_type=T)

    garde = lire(CLE_GARDE, 'prix.json')
    if garde is None:
        if not local and cf is not None and cf.get(CLE_GARDE):     # présent mais illisible : jamais réécrit par du vide
            print('::warning::prix foot : garde illisible au coffre, rien fait')
            return 0
        garde = {'paquet': PAQUET, 'matchs': {}}
    lignes = []
    if releve:
        r = {'ajoutes': 0, 'vus': 0}
        try:
            if csv_f:
                with open(csv_f, encoding='utf-8-sig') as f:
                    texte = f.read()
            else:
                texte = (telecharger or CO.telecharger)(CO.URL_CALENDRIER)
            r['ajoutes'], r['vus'] = ajouter(garde, sans_suivi_dedie(garde, lire_fixtures(texte)), maintenant)
            ecrire(CLE_GARDE, 'prix.json', garde)
        except Exception as e:  # noqa: BLE001 — jamais bloquant : la construction suit avec la garde telle quelle
            r['erreur'] = True
            print(f'::warning::prix foot : relevé impossible ({type(e).__name__})')
        r['gardes'] = len(garde.get('matchs') or {})
        lignes += journal(None, r)
    if faire:
        site = _lire_fichier(os.path.join(site_d, 'foot.json'), {}) if site_d else (lire(CLE_SITE, 'foot.json') or {})
        plus, pub, compte = construire(garde, site, maintenant)
        ecrire(CLE_DIRECT, 'foot_direct.json', plus)
        ecrire(CLE_MDJ, 'foot_mdj.json', pub)
        lignes += journal(compte)
    for l in lignes:
        print(l)
    return 0


if __name__ == '__main__':
    sys.exit(main())
