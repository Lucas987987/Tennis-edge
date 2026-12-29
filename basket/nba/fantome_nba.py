#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/fantome_nba.py — paquet 801 (08/12/2026). Le FANTÔME NBA : PRIVÉ, rien n'est publié, rien ne va dans le
dépôt ni sous site/. Étude sportive seulement : des résultats de matchs et des rapports de blessures, rien d'autre.

À chaque passage du workflow « Basket - collecte NBA » (après la collecte) :
  1. charge les matchs finis (basket/nba/brut) et les rapports officiels de blessures (basket/nba/blessures) ;
  2. rejoue toute l'histoire au fil de l'eau avec le module de production basket/nba/modele_nba.py : le modèle
     « vivant » (REGLAGES), le « vivant + absences » (REGLAGES_AVEC_ABSENCES) et l'Elo témoin du 795 ;
  3. pour chaque match de basket/nba/brut/a_venir.json PAS ENCORE COMMENCÉ, fige UNE SEULE FOIS, sans jamais y revenir :
       - à la première vue du match dans les FENETRE_GEL_H heures avant son début : p_vivant, p_elo, l'écart et le
         total attendus, l'heure de gel (fige_le) ;
       - dès que le rapport officiel du jour (fin d'après-midi à New York, HEURE_RAPPORT_MIN au plus tôt : l'heure des
         rapports sur lesquels le modèle a appris) existe avant le match et que les deux équipes l'ont transmis :
         p_vivant_absences, son écart et son heure de gel (fige_absences_le). Sans un tel rapport avant le match :
         p_vivant_absences reste null ;
       - p_algo = p_vivant_absences s'il existe, sinon p_vivant : le % unique que la NBA affichera (décision de
         Lucas du 08/12/2026), mis à jour à ce moment-là seulement, jamais après le début du match ;
  4. ajoute le score final aux matchs figés une fois terminés ;
  5. calcule modele_nba.bilan_fantome_nba (vivant, vivant + absences, % unique) et l'état vivant (terrain, pente,
     forces des équipes, coefficients).
Le tout est écrit dans le coffre R2 PRIVÉ : prive/nba/fantome.json. Sans les variables R2 : dans le fichier local donné
en argument (à défaut, dans le dossier temporaire), sans échouer. a_venir.json absent, vide ou illisible : rien à
figer, pas d'erreur.

Pourquoi deux temps : le rapport paraît vers 17 h 30 à New York, les premiers matchs commencent vers 19 h, et un
passage du workflow peut être retardé. Si l'on attendait le rapport pour tout figer, un match pourrait n'avoir aucun %.

Usage : python basket/nba/fantome_nba.py [sortie locale] [--brut DOSSIER] [--blessures DOSSIER]
"""
import datetime as dt
import glob
import gzip
import json
import os
import re
import sys
import tempfile
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', '..', 'scripts'))
import etude_nba as E  # noqa: E402
import modele_nba as V  # noqa: E402

PAQUET = 801
CLE_FANTOME = 'prive/nba/fantome.json'          # coffre privé : jamais dans le dépôt, jamais sous site/
FENETRE_GEL_H = 12                              # un match est figé à sa première vue dans les 12 h avant son début
HEURE_RAPPORT_MIN = 17 * 60                     # rapport de fin d'après-midi (New York) : 17 h au plus tôt
AVANCE_RAPPORT = 90                             # 895 : match avant 18 h 30 (New York) : rapport ≥ début − 90 min
RE_NOM_RAPPORT = re.compile(r'_(\d{2})(?:_(\d{2}))?(AM|PM)\.pdf$', re.I)


# ------------------------------------------------------------------------------------------------ lecture
def iso(t):
    return t.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')


def date_utc(x):
    try:
        t = dt.datetime.fromisoformat(str(x).replace('Z', '+00:00'))
    except ValueError:
        return None
    return t.replace(tzinfo=dt.timezone.utc) if t.tzinfo is None else t.astimezone(dt.timezone.utc)


def lire_a_venir(chemin):
    """a_venir.json de la collecte → liste de matchs (défensif : fichier absent, vide ou d'une autre forme → [])."""
    try:
        with open(chemin, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return []
    L = d.get('matchs') if isinstance(d, dict) else d
    return [m for m in L if isinstance(m, dict)] if isinstance(L, list) else []


def preparer_a_venir(brut_a_venir, maintenant, deja_joues=()):
    """Matchs à venir de la collecte → matchs prêts pour modele_nba.prevoir, du plus proche au plus lointain :
    {id, saison, date (UTC), jour et heure_ny (New York), type, dom, ext}. Sautés : match commencé, déjà joué, match
    des étoiles, équipe hors des 30 franchises, date ou saison illisible."""
    out, vus = [], set(deja_joues)
    for m in brut_a_venir:
        t = date_utc(m.get('date'))
        mid = str(m.get('id') or '')
        if t is None or not mid or mid in vus or t <= maintenant or m.get('etoiles'):
            continue
        if m.get('dom') not in E.FRANCHISES or m.get('ext') not in E.FRANCHISES or m['dom'] == m['ext']:
            continue
        try:
            saison = int(m.get('saison'))
        except (TypeError, ValueError):
            continue
        ny = E.new_york(iso(t))
        typ = m.get('type') if m.get('type') in ('reguliere', 'finales', 'play_in') else 'reguliere'
        r = {'id': mid, 'saison': saison, 'date': iso(t), 'jour': ny.date().isoformat(),
             'heure_ny': ny.hour * 60 + ny.minute, 'type': typ, 'dom': m['dom'], 'ext': m['ext'], 'bulle': False}
        if m.get('neutre') is True:
            r['neutre'] = True                                 # 840 : aucun avantage du terrain (modele_nba.terrain_neutre)
        vus.add(mid)
        out.append(r)
    out.sort(key=lambda r: (r['date'], r['id']))
    return out


def heure_du_nom(nom):
    """« Injury-Report_2026-12-08_05_30PM.pdf » → minutes depuis minuit à New York (ou None)."""
    x = RE_NOM_RAPPORT.search(str(nom))
    if not x:
        return None
    return (int(x.group(1)) % 12 + (12 if x.group(3).upper() == 'PM' else 0)) * 60 + int(x.group(2) or 0)


def noms_connus(M):
    connus = set()
    for m in M:
        if m.get('exploitable') and m['saison'] >= 2021:
            for J in m['joueurs'].values():
                connus.update(E.cle_nom(j[1]) for j in J)
    return connus


def rapport_instantane(jour_doc, connus, dernier, heure_min=HEURE_RAPPORT_MIN):
    """Parmi les instantanés d'un jour (rapports pris le jour même par la collecte, texte brut conservé), celui de fin
    d'après-midi : heure ≥ heure_min (HEURE_RAPPORT_MIN par défaut ; 0 pour l'affichage des absents) ; le plus RÉCENT si `dernier` (jour en cours : un match pas encore
    commencé est forcément après), sinon le plus ANCIEN (jour passé : comme le rapport « historique » de 17 h).
    Rend le rapport lu (format etude_nba.lire_rapport, plus 'nom') ou None."""
    cands = []
    for nom, x in ((jour_doc or {}).get('instantanes') or {}).items():
        if not isinstance(x, dict) or not x.get('texte'):
            continue
        h = heure_du_nom(nom)
        if h is not None and h < heure_min:
            continue
        r = E.lire_rapport(x['texte'], connus)
        if r.get('heure') is None:
            r['heure'] = h
        if r['heure'] is None or r['heure'] < heure_min or not r['lignes']:
            continue
        r['nom'] = nom
        cands.append(r)
    if not cands:
        return None
    return (max if dernier else min)(cands, key=lambda r: r['heure'])


def charger_rapports(dossier, M, jour_ny, heure_min=HEURE_RAPPORT_MIN):
    """{jour: rapport lu}. Jours passés : le rapport « historique » (comme l'étude 795, même lecteur) ; à défaut, et
    pour le jour en cours (`jour_ny`, « AAAA-MM-JJ »), l'instantané de fin d'après-midi (rapport_instantane)."""
    connus = noms_connus(M)
    R = {}
    for f in sorted(glob.glob(os.path.join(dossier, 'NBA????_blessures.json.gz'))):
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                doc = json.load(h)
        except (OSError, ValueError, EOFError):
            continue
        for jour, v in (doc.get('jours') or {}).items():
            hst = (v or {}).get('historique') or {}
            r = rapport_instantane(v, connus, True, heure_min) if jour >= jour_ny else None
            if r is None and hst.get('texte'):
                r = E.lire_rapport(hst['texte'], connus)
                r['nom'] = hst.get('rapport')
            if r is None and jour < jour_ny:
                r = rapport_instantane(v, connus, False, heure_min)
            if r is not None:
                R[jour] = r
    return R


# ------------------------------------------------------------------------------------------------ calcul
def rejouer_tout(M, rapports):
    """Les trois rejeux au fil de l'eau → {'vivant': (P, état), 'absences': (P, état), 'elo': (p, état)}."""
    return {'vivant': V.rejouer(M, None, V.REGLAGES), 'absences': V.rejouer(M, rapports, V.REGLAGES_AVEC_ABSENCES),
            'elo': V.elo_temoin(M)}


def seuil_rapport(m):
    """895 : l'heure (minutes, New York) à partir de laquelle un rapport du jour compte pour le % de CE match :
    HEURE_RAPPORT_MIN (17 h), ou début du match − AVANCE_RAPPORT s'il commence avant 18 h 30 (week-end, jours fériés).
    None si le début est illisible (→ 17 h, comme avant)."""
    try:
        ny = E.new_york(m['date'])
    except (KeyError, TypeError, ValueError):
        return None
    return min(HEURE_RAPPORT_MIN, ny.hour * 60 + ny.minute - AVANCE_RAPPORT)


def rapport_utilisable(rapports, m, maintenant, tot=None):
    """Le rapport du jour du match s'il peut servir MAINTENANT pour ce match : rapport de fin d'après-midi (heure ≥
    HEURE_RAPPORT_MIN), déjà paru à l'heure qu'il est, antérieur au début du match, transmis par les deux équipes.
    Sinon None.
    895 (12/12/2026, Lucas : « rapport des blessures 23 h 30, mais le match est à 23 h ») — règle écrite avant le code :
    un match qui commence avant 18 h 30 à New York n'avait JAMAIS de rapport de 17 h avant son début, donc jamais
    d'absents dans son %. Pour lui, le rapport qui compte est le dernier paru (`tot` : {jour: dernier rapport du jour,
    toutes heures}) s'il est paru au plus tôt à seuil_rapport(m) (début − 90 min) et avant le début. Les matchs du
    soir ne changent pas (17 h). Le % reste figé une seule fois, au premier rapport utilisable."""
    s_ = seuil_rapport(m)
    if tot is not None and s_ is not None and s_ < HEURE_RAPPORT_MIN:
        r = tot.get(m['jour'])
        if not r or r.get('heure') is None or r['heure'] < s_ or r['heure'] >= s_ + AVANCE_RAPPORT:
            return None
        ny = E.new_york(iso(maintenant))
        if (ny.date().isoformat(), ny.hour * 60 + ny.minute) < (m['jour'], r['heure']):
            return None
        return r if V.lignes_du_match(m, r) is not None else None
    r = rapports.get(m['jour'])
    if not r or (r.get('heure') or 0) < HEURE_RAPPORT_MIN:
        return None
    ny = E.new_york(iso(maintenant))
    if (ny.date().isoformat(), ny.hour * 60 + ny.minute) < (m['jour'], r['heure']):
        return None                                             # pas encore paru (ne peut arriver qu'en essai)
    return r if V.lignes_du_match(m, r) is not None else None


def figer(suivi, a_venir, rejeux, rapports, maintenant, tot=None):
    """Fige ce qui doit l'être (une seule fois par champ, voir l'en-tête). Modifie `suivi` ; rend (nouveaux matchs
    figés, absences figées à ce passage)."""
    et_v, et_a, et_e = rejeux['vivant'][1], rejeux['absences'][1], rejeux['elo'][1]
    quand = iso(maintenant)
    neufs = abs_ = 0
    for m in a_venir:
        t = date_utc(m['date'])
        if t is None or t <= maintenant:
            continue                                            # commencé : on ne fige plus rien
        x = suivi.get(m['id'])
        if x is None:
            if (t - maintenant).total_seconds() > FENETRE_GEL_H * 3600:
                continue
            pv = V.prevoir(et_v, m)
            x = suivi[m['id']] = {'debut': m['date'], 'jour': m['jour'], 'saison': m['saison'], 'type': m['type'],
                                  'dom': m['dom'], 'ext': m['ext'], 'p_vivant': pv['p_dom'], 'p_vivant_absences': None,
                                  'p_elo': V.prevoir_elo(et_e, m), 'p_algo': pv['p_dom'], 'ecart': pv['ecart'],
                                  'total': pv['total'], 'fige_le': quand}
            if m.get('neutre'):
                x['neutre'] = True
            neufs += 1
        if x.get('p_vivant_absences') is None and not x.get('fige_absences_le') and 'pd' not in x:
            r = rapport_utilisable(rapports, m, maintenant, tot)   # 895
            if r is not None:
                pa = V.prevoir(et_a, m, r)
                if pa['rapport_utilise']:
                    x.update({'p_vivant_absences': pa['p_dom'], 'p_algo': pa['p_dom'], 'ecart_absences': pa['ecart'],
                              'fige_absences_le': quand, 'rapport': r.get('nom'),
                              'absences_actives': pa['absences_actives']})
                    abs_ += 1
    return neufs, abs_


def noter_scores(suivi, M):
    """Ajoute le score final aux matchs figés terminés (une fois). Rend le nombre de scores ajoutés."""
    n = 0
    finis = {m['id']: m for m in M}
    for k, x in suivi.items():
        m = finis.get(k)
        if m is not None and isinstance(x, dict) and 'pd' not in x:
            x['pd'], x['pe'] = m['pd'], m['pe']
            n += 1
    return n


def mettre_a_jour(doc, M, brut_a_venir, rapports, maintenant, rejeux=None, tot=None):
    """Un passage complet (sans lecture ni écriture de fichier) : rend (document du fantôme, bilan du passage)."""
    t0 = time.time()
    doc = dict(doc) if isinstance(doc, dict) else {}
    suivi = doc.get('suivi') if isinstance(doc.get('suivi'), dict) else {}
    rejeux = rejeux or rejouer_tout(M, rapports)
    a_venir = preparer_a_venir(brut_a_venir, maintenant, {m['id'] for m in M})
    scores = noter_scores(suivi, M)
    neufs, abs_ = figer(suivi, a_venir, rejeux, rapports, maintenant, tot)   # 895 : tot pour les matchs tôt
    et_a = V.etat_vivant(rejeux['absences'][1])
    doc.update({
        'paquet': PAQUET, 'maj': iso(maintenant), 'depuis': V.FANTOME_NBA_DEPUIS, 'matchs_minimum': V.FANTOME_NBA_MIN,
        'regle': 'Chaque % est figé une seule fois avant le match (voir basket/nba/fantome_nba.py) ; verdict selon '
                 'modele_nba.bilan_fantome_nba, jamais avant le nombre minimum de matchs.',
        'suivi': suivi,
        'bilan': {'vivant': V.bilan_fantome_nba(suivi, 'p_vivant'),
                  'vivant_absences': V.bilan_fantome_nba(suivi, 'p_vivant_absences'),
                  'algo_unique': V.bilan_fantome_nba(suivi, 'p_algo')},
        'etat_vivant': V.etat_vivant(rejeux['vivant'][1]),
        'etat_vivant_absences': {k: et_a.get(k) for k in ('matchs_vus', 'dernier_jour', 'pente', 'terrain_pts',
                                                             'ecart_coefficients', 'matchs_avec_rapport', 'absences_actives')},
        'temps_s': round(time.time() - t0, 1)})
    passage = {'a_venir': len(a_venir), 'nouveaux': neufs, 'absences': abs_, 'scores': scores,
               'figes': len(suivi), 'termines': sum(1 for x in suivi.values() if 'pd' in x),
               'avec_absences': sum(1 for x in suivi.values() if x.get('p_vivant_absences') is not None)}
    return doc, passage


# ------------------------------------------------------------------------------------------------ coffre / fichier
def coffre():
    """Le client R2 si les variables sont là, sinon None (jamais d'erreur)."""
    if not all(os.environ.get(k) for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT')):
        return None
    try:
        import r2_io
        return r2_io.client(quiet=True)
    except Exception as x:  # noqa: BLE001 — sans coffre plutôt qu'en panne
        print('Coffre indisponible :', type(x).__name__, flush=True)
        return None


def lire_json(r2, cle, locale):
    """Le document déjà au coffre (ou dans le fichier local) ; {} s'il n'existe pas ou s'il est illisible."""
    try:
        if r2 is not None:
            d = json.loads(r2.get(cle) or b'{}')
        else:
            with open(locale, encoding='utf-8') as f:
                d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def ecrire_json(r2, cle, locale, doc, prive=True):
    """Écrit au coffre (si `prive` : clé « prive/… » seulement, sinon refus) ou, sans coffre, dans le fichier local. Rend où c'est écrit."""
    data = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if r2 is not None:
        if prive and not cle.startswith('prive/'):
            raise ValueError('écriture privée : la clé doit commencer par prive/')
        r2.put(cle, data, content_type='application/json; charset=utf-8')
        return f'coffre ({cle})'
    os.makedirs(os.path.dirname(os.path.abspath(locale)), exist_ok=True)
    with open(locale + '.tmp', 'wb') as f:
        f.write(data)
    os.replace(locale + '.tmp', locale)
    return f'fichier local ({locale})'


def arguments(argv, defaut_local):
    """[sortie locale] [--brut D] [--blessures D] → (locale, brut, blessures)."""
    argv = list(argv)
    opt = {'--brut': E.BRUT, '--blessures': E.BLESSURES}
    reste = []
    while argv:
        a = argv.pop(0)
        if a in opt and argv:
            opt[a] = argv.pop(0)
        else:
            reste.append(a)
    return (reste[0] if reste else os.path.join(tempfile.gettempdir(), defaut_local)), opt['--brut'], opt['--blessures']


def ligne_bilan(nom, b):
    """1153 (29/12/2026, Lucas : « Oui ») : une ligne de chiffres d'ensemble pour le point hebdomadaire (sans « x,y % », comme le reste du journal public) — gain de log loss
    sur l'Elo et son erreur type, calibration moyenne, pire tranche. Jamais un % de match."""
    if not b or not b.get('n') or 'gain' not in b:
        return f"Fantôme NBA · {nom} : aucun match jugé"
    cal = [t for t in (b.get('calibration') or []) if t.get('n', 0) >= 20]          # tranches d'au moins 20 matchs
    pire = max(cal, key=lambda t: abs(t['annonce'] - t['reel'])) if cal else None
    p = (f"pire tranche (≥ 20 matchs) {pire['tranche'].replace(' %', '')} : annoncé {pire['annonce']:.0f}, réel {pire['reel']:.0f} "
         f"sur 100 ({pire['n']} matchs)" if pire else 'pas encore de tranche de 20 matchs')
    ok = round(b['vainqueurs_pct'] * b['n'] / 100)
    return (f"Fantôme NBA · {nom} : {b['n']} matchs · gain sur l'Elo {b['gain']:+.5f} (erreur type {b['erreur_type']:.5f}, "
            f"z {b['z']:+.2f}) · log loss {b['log_loss_vivant']:.4f} contre {b['log_loss_elo']:.4f} · vainqueurs "
            f"{ok}/{b['n']} · calibration moyenne {b['erreur_calibration_moyenne_pts']:.2f} pts · {p} · "
            f"pire tranche de 200 matchs ou plus {b['pire_tranche_200_pts']:.1f} pts")


def main(argv=None, maintenant=None):
    locale, brut, blessures = arguments(sys.argv[1:] if argv is None else argv, 'nba_fantome.json')
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    t0 = time.time()
    M, _ = E.charger(brut)
    rapports = charger_rapports(blessures, M, E.new_york(iso(maintenant)).date().isoformat())
    tot = charger_rapports(blessures, M, E.new_york(iso(maintenant)).date().isoformat(), heure_min=0)   # 895
    r2 = coffre()
    doc, p = mettre_a_jour(lire_json(r2, CLE_FANTOME, locale), M, lire_a_venir(os.path.join(brut, 'a_venir.json')),
                           rapports, maintenant, tot=tot)
    doc['temps_s'] = round(time.time() - t0, 1)
    ou = ecrire_json(r2, CLE_FANTOME, locale, doc)
    ev = doc['etat_vivant']
    # résumé : AUCUN % de match individuel
    print(f"Fantôme NBA : {len(M)} matchs finis, {p['a_venir']} à venir ; figés à ce passage : {p['nouveaux']} "
          f"(absences : {p['absences']}) ; scores ajoutés : {p['scores']}", flush=True)
    print(f"Fantôme NBA : {p['figes']} matchs suivis, {p['termines']} terminés, {p['avec_absences']} avec rapport ; "
          f"verdict vivant : {doc['bilan']['vivant']['verdict']} ; vivant + absences : "
          f"{doc['bilan']['vivant_absences']['verdict']}", flush=True)
    print(f"Fantôme NBA : avantage du terrain {ev['terrain_pts']} pts, pente {ev['pente']}, dernier jour vu "
          f"{ev['dernier_jour']} · {doc['temps_s']} s · écrit : {ou}", flush=True)
    print(ligne_bilan('vivant', doc['bilan']['vivant']), flush=True)
    print(ligne_bilan('vivant + absences', doc['bilan']['vivant_absences']), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
