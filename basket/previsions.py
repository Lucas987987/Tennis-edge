#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/previsions.py — paquet 752 (07/12/2026, Lucas : « est-ce que l'on peut mettre en place le visu sur les matchs et
les joueurs »). LANCÉ le 08/12/2026 (paquet 761, Lucas : « accès Plus avec 2 matchs offerts par jour, on peut lancer
maintenant ») : deux fichiers vont au coffre R2, jamais au dépôt — site/algo/basket.json (complet, accès Plus) et
site/algo/basket_libre.json (sans accès : tout, sauf les matchs à venir non offerts, verrouillés). Deux matchs offerts
par jour, choisis par une règle fixe (jamais selon la confiance de l'algo). Chaque % d'un match à venir est figé dans
site/algo/basket_suivi.json : le bilan « depuis le lancement » ne compte que des % publiés avant le match.

Ce qu'il contient (refonte 757, Lucas : « esthétique et simplicité pour retrouver les stats ») :
  - les matchs EuroLeague et EuroCup des 8 prochains jours et des 10 derniers jours (calendrier officiel, heure de
    début en UTC) : % de victoire et score attendu du modèle par possessions (étude 747, retenu ; pour un match joué,
    le % d'avant-match recalculé avec les seules données d'avant) ; pour chaque joueur : ses 18 statistiques
    attendues avec leur fourchette « 8 fois sur 10 » (prévision de l'algo pour les 7 retenues par l'étude 748,
    moyenne de la saison pour les 11 autres), sa présence récente et ses derniers face-à-face contre l'adversaire ;
    pour un match joué, ses vraies statistiques ;
  - les équipes de la saison (bilan, points marqués et encaissés), les classements des phases de groupes, le bilan
    de la saison (vainqueurs trouvés), et chaque joueur de la saison avec ses 40 derniers matchs (18 statistiques).
Aucune cote. Les compositions ne sont pas connues avant le match (sonde du paquet 750) : « s'il joue ».

788 (08/12/2026, Lucas) : les valeurs attendues retenues par l'étude 783 sont branchées là où basket/calibration_788.py
les a validées, compétition par compétition (EuroLeague : tirs à 2 tentés ; EuroCup : points, tirs à 2 tentés) : valeur
= nouveau centre, fourchettes de 783, et table « au moins N » de la compétition (doc['questions_comp']). Tout ou rien :
si le calcul échoue, tout garde l'affichage d'avant (centres_783).

791 (08/12/2026, Lucas) : les « séries » dans le % « au moins N ». L'étude basket/etude_series.py a retenu, compétition
par compétition, une correction du % de la loi selon les 5 et 10 derniers matchs du joueur (21 couples compétition ×
statistique). Le fichier porte les coefficients (doc['series']) et, pour chaque joueur d'un match à venir, les valeurs
de ses 10 derniers matchs pour les statistiques retenues (clé « ser ») ; la page applique la correction avant le match.

Usage : python basket/previsions.py [dossier brut] [sortie locale]   (R2 si les clés R2 sont là)
"""
import datetime as dt
import gzip
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
import collecte as CO  # noqa: E402
import etude_possessions as EP  # noqa: E402
import etude_joueurs as EJ  # noqa: E402
import etude_joueurs_v2_europe as XV  # noqa: E402
import projections_suivi as PS  # noqa: E402 — 920 : bilan public des projections des joueurs — 916 : joueurs v2 (contexte du match), retenus par compétition
import score_affiche as SA  # noqa: E402 — 1076 : le score attendu affiché (entiers, jamais d'égalité, sens du %)
import paliers_basket as PAL  # noqa: E402 — 1110 : les paliers total / écart / points (étude etude_paliers_basket)
import etude_residu_europe as RE  # noqa: E402 — 1253 : l'écart victoires réelles − attendues (verdict par compétition)

CLE_R2 = 'site/algo/basket.json'                 # 761 : complet (accès Plus)
CLE_LIBRE = 'site/algo/basket_libre.json'        # 761 : sans accès (2 matchs offerts par jour)
CLE_SUIVI = 'site/algo/basket_suivi.json'        # 761 : les % publiés avant chaque match, figés
CLE_COMPTE = 'site/algo/basket_compte.json'      # 846 : compte gratuit confirmé — le % de chaque match (comme le tennis)
CLE_PLUS = 'site/algo/basket_plus.json'          # 942 : le complet sans l'historique des joueurs (servi à l'accès Plus)
CLE_JEUX = 'site/algo/basket_jeux.json'          # 942 : l'historique des joueurs, à part (public)
CLE_FICHE = 'site/algo/basket_fiche.json'        # 1067 : la fiche joueur (basket/fiche_plus.py), accès Plus, chargée à la demande
CLE_FICHE_LIBRE = 'site/algo/basket_fiche_libre.json'   # 1067 : la même, joueurs des seuls matchs ouverts
LANCEMENT = '2026-12-08'
# 773 — FANTÔME « avantage du terrain par compétition » (Lucas : « oui, mets le fantôme en place »). RÈGLE fixée le
# 08/12/2026, avant tout match jugé : avantage choisi sur la validation 2015-16 → 2019-20 seule, les autres réglages
# inchangés (log loss de validation : EuroLeague meilleur à 0,025 — 0,5875 contre 0,5896 à 0,02 ; EuroCup 0,02 et
# 0,025 à égalité, on garde 0,02, donc rien à juger en EuroCup). Calculé à chaque passage, figé avant chaque match
# dans le suivi (jamais affiché). Jugé sur les matchs joués à partir du 09/12/2026, compétition par compétition :
# premier verdict à 300 matchs (adopté si gain de log loss ≥ 0,002 et > 3 erreurs types), sinon suivi jusqu'à
# 1000 matchs ou la fin de la saison 2027-28 (adopté si ≥ 0,001 et > 2 erreurs types, sinon rejeté).
FANTOME_TERRAIN = {'E': 0.025, 'U': 0.02}
FANTOME_DEPUIS = '2026-12-09'
N_OFFERTS = 2
JOURS_AVANT, JOURS_APRES = 8, 7
URL_CAL = 'https://api-live.euroleague.net/v1/schedules?seasonCode={s}'
LIBELLES = {'minutes': 'Minutes', 'points': 'Points', 't2_reussis': 'Tirs à 2 réussis', 't2_tentes': 'Tirs à 2 tentés',
            't3_reussis': 'Tirs à 3 réussis', 't3_tentes': 'Tirs à 3 tentés', 'lf_reussis': 'Lancers réussis',
            'lf_tentes': 'Lancers tentés', 'rebonds_off': 'Rebonds offensifs', 'rebonds_def': 'Rebonds défensifs',
            'rebonds': 'Rebonds', 'passes': 'Passes', 'interceptions': 'Interceptions', 'pertes': 'Pertes de balle',
            'contres': 'Contres', 'fautes': 'Fautes commises', 'fautes_provoquees': 'Fautes provoquées', 'evaluation': 'Évaluation'}


# ------------------------------------------------------------------------------------------------- calendrier
def lire_calendrier(xml_txt, comp, saison):
    """Le calendrier officiel (XML, un <item> par match) → [{comp, saison, num, date, heure, dom, ext, noms, tour, joue}]."""
    try:
        racine = ET.fromstring(xml_txt)
    except ET.ParseError:
        return []
    out = []
    for it in racine.iter('item'):
        c = {x.tag.lower(): (x.text or '').strip() for x in it}
        num = CO.numero({'gamecode': c.get('gamecode') or c.get('game')})
        d = EP.date_de(c.get('date'))
        if not num or not d:
            continue
        out.append({'comp': comp, 'saison': saison, 'num': num, 'date': d, 'heure': c.get('startime') or c.get('time') or '',
                    'dom': c.get('homecode'), 'ext': c.get('awaycode'), 'nom_dom': c.get('hometeam'), 'nom_ext': c.get('awayteam'),
                    'tour': c.get('round') or 'RS', 'joue': c.get('played', '').lower() == 'true'})
    return out


def calendrier(saison):
    out = []
    for comp in CO.COMPETITIONS:
        code, txt = CO.http(URL_CAL.format(s=f'{comp}{saison}'))
        L = lire_calendrier(txt, comp, saison) if code == 200 else []
        print(f'Calendrier {comp}{saison} : {code}, {len(L)} matchs', flush=True)
        out += L
    return out


# ------------------------------------------------------------------------------------------------- prévisions
# ------------------------------------------------------------------------------------------------- 761 : lancement
def jour_paris(iso):
    from zoneinfo import ZoneInfo
    return dt.datetime.fromisoformat(iso.replace('Z', '+00:00')).astimezone(ZoneInfo('Europe/Paris')).date().isoformat()


PERIODES_BILAN = (7, 30)   # 1053 (16/12/2026, Lucas : « même choix de période pour tous les sports »)


def bilan_periodes(S, maintenant_iso, periodes=PERIODES_BILAN):
    """1053 (16/12/2026, Lucas : « 7 derniers jours » et « même choix de période pour tous les sports ») — le bilan
    du direct (bilan_direct : % publié avant le match contre le vainqueur, toutes compétitions) sur les k derniers jours,
    aujourd'hui compris (jours de Paris, comme le tennis) : {'7': {'depuis', 'n', 'ok'}, '30': {…}}. Des comptes
    seulement ; la page n'affiche un % qu'à partir de 30 matchs (« peu de matchs : rien n'est conclu »)."""
    try:
        auj = dt.date.fromisoformat(jour_paris(maintenant_iso))
    except (ValueError, TypeError, AttributeError):
        auj = dt.date.fromisoformat(str(maintenant_iso)[:10])
    out = {}
    for k in periodes:
        depuis = (auj - dt.timedelta(days=k - 1)).isoformat()
        n = ok = 0
        for cle, x in (S or {}).items():
            if cle.startswith('_') or not isinstance(x, dict) or 'pd' not in x or x['pd'] == x['pe'] or x.get('p_dom') is None:
                continue
            try:
                j = jour_paris(x['debut'])
            except (ValueError, TypeError, AttributeError, KeyError):
                j = str(x.get('debut') or '')[:10]
            if j < depuis:
                continue
            n += 1
            ok += int((x['p_dom'] >= 50) == (x['pd'] > x['pe']))
        out[str(k)] = {'depuis': depuis, 'n': n, 'ok': ok}
    return out


def choisir_offerts(doc, maintenant_iso, n=N_OFFERTS):
    """Les matchs offerts : ceux du prochain jour de match (heure de Paris), par une règle fixe — l'EuroLeague d'abord,
    puis la plus belle affiche (somme des % de victoires des deux équipes cette saison), puis le plus tôt. Jamais selon
    la confiance de l'algo."""
    av = [m for m in doc['matchs'] if m['statut'] == 'a_venir' and m.get('p_dom') is not None and m.get('debut') and m['debut'] > maintenant_iso]
    if not av:
        return []
    jour = min(jour_paris(m['debut']) for m in av)
    E = doc.get('equipes') or {}
    def niveau(m):
        t = 0.0
        for c in ('dom', 'ext'):
            e = E.get(f"{m['comp']}:{m[c]['code']}") or {}
            t += e.get('v', 0) / e['n'] if e.get('n') else 0.5
        return t
    du = sorted((m for m in av if jour_paris(m['debut']) == jour), key=lambda m: (m['comp'] != 'E', -niveau(m), m['debut'], m['id']))
    return [m['id'] for m in du[:n]]


def offerts_stables(doc, S, maintenant_iso):
    """762 (plusieurs passages par jour) : les matchs offerts d'un jour sont choisis UNE fois et gardés toute la journée,
    même une fois commencés (rechoisis seulement si un match retenu disparaît du calendrier). Gardés 3 jours dans le
    suivi (clé « _offerts »)."""
    O = S.setdefault('_offerts', {})
    connus = {m['id'] for m in doc['matchs']}
    choix = choisir_offerts(doc, maintenant_iso)
    if choix:
        m0 = next(m for m in doc['matchs'] if m['id'] == choix[0])
        jour = jour_paris(m0['debut'])
        if jour not in O or any(i not in connus for i in O[jour]):
            O[jour] = choix
    limite = (dt.date.fromisoformat(maintenant_iso[:10]) - dt.timedelta(days=3)).isoformat()
    for j in [j for j in O if j < limite]:
        del O[j]
    return [i for L in O.values() for i in L if i in connus]


def suivre(doc, suivi, maintenant_iso):
    """Fige le % publié de chaque match à venir (le dernier publié avant son début), note le résultat une fois joué, et
    calcule le bilan depuis le lancement. Modifie doc (p_publie des matchs joués, bilan_direct) ; rend le suivi."""
    S = dict(suivi or {})
    for m in doc['matchs']:
        if (m['statut'] == 'a_venir' and m.get('p_dom') is not None and m.get('debut') and m['debut'] > maintenant_iso
                and m['debut'][:10] >= LANCEMENT):
            S[m['id']] = {'comp': m['comp'], 'debut': m['debut'], 'p_dom': m['p_dom'], 'fige_le': maintenant_iso}
            if m.get('p_fantome') is not None:           # 773 : le fantôme, figé au même moment
                S[m['id']]['p_fantome'] = m['p_fantome']
            PS.figer(S[m['id']], m, maintenant_iso)       # 920 : les projections des joueurs publiées, figées
    for m in doc['matchs']:
        x = S.get(m['id'])
        if x and m['statut'] == 'termine':
            x['pd'], x['pe'] = m['pd'], m['pe']
            m['p_publie'] = x['p_dom']
            SA.aligner(m)                                # 1076 : le score attendu dans le sens du % PUBLIÉ (celui affiché)
    B = {}
    for k, x in S.items():
        if k.startswith('_') or 'pd' not in x or x['pd'] == x['pe']:
            continue
        b = B.setdefault(x['comp'], {'n': 0, 'ok': 0, 'annonce': 0.0})
        b['n'] += 1
        b['ok'] += int((x['p_dom'] >= 50) == (x['pd'] > x['pe']))
        b['annonce'] += max(x['p_dom'], 100 - x['p_dom'])
    for b in B.values():
        b['annonce'] = arrondi(b['annonce'] / b['n'])
    doc['bilan_direct'] = {'depuis': LANCEMENT, **B}
    doc['bilan_periodes'] = bilan_periodes(S, maintenant_iso)      # 1053 : 7 et 30 derniers jours (tableau des scores)
    PS.noter(S, doc)                                     # 920 : projections des joueurs contre le réel
    doc['bilan_joueurs'] = PS.bilan(S)
    doc['fiabilite_joueurs'] = PS.par_joueur(S, set(doc.get('joueurs') or {}))   # 943
    doc['projections_hier'] = PS.hier(S, (dt.date.fromisoformat(maintenant_iso[:10]) - dt.timedelta(days=2)).isoformat())
    S['_fantome_terrain'] = bilan_fantome(S)
    for m in doc['matchs']:
        m.pop('p_fantome', None)                         # 773 : jamais dans un fichier publié
    return S


def bilan_fantome(S):
    """773 : par compétition, log loss du % publié et du fantôme sur les matchs joués depuis FANTOME_DEPUIS où les deux
    sont figés : {comp: {n, publie, fantome, gain, erreur_type, verdict}}."""
    import math
    ll = lambda p, y: -math.log(min(max(p if y else 1 - p, 1e-6), 1))
    out = {}
    for k, x in S.items():
        if k.startswith('_') or 'pd' not in x or x.get('p_fantome') is None or x['pd'] == x['pe'] or x['debut'][:10] < FANTOME_DEPUIS:
            continue
        y = x['pd'] > x['pe']
        out.setdefault(x['comp'], []).append((ll(x['p_dom'] / 100, y), ll(x['p_fantome'] / 100, y)))
    res = {}
    for c, L in out.items():
        n = len(L)
        d = [a - b for a, b in L]
        g = sum(d) / n
        se = (sum((v - g) ** 2 for v in d) / (n - 1)) ** 0.5 / n ** 0.5 if n > 1 else None
        if FANTOME_TERRAIN.get(c) == 0.02:
            v = 'rien à juger (même réglage que le modèle publié)'
        elif n < 300:
            v = f'en cours ({n}/300 matchs)'
        elif g >= 0.002 and se and g > 3 * se:
            v = 'ADOPTÉ (règle du 08/12 : ≥ 0,002 et > 3 erreurs types)'
        elif n >= 1000 and not (g >= 0.001 and se and g > 2 * se):
            v = 'REJETÉ'
        else:
            v = f'en cours ({n} matchs, pas encore concluant)'
        res[c] = {'n': n, 'publie': round(sum(a for a, _ in L) / n, 5), 'fantome': round(sum(b for _, b in L) / n, 5),
                  'gain': round(g, 5), 'erreur_type': round(se, 5) if se else None, 'verdict': v}
    return res


def version_libre(doc, offerts, maintenant_iso=None):
    """Sans accès Plus : tout, sauf les matchs à venir non offerts (ni %, ni score attendu, ni joueurs). 762 : comme au
    tennis, un match commencé n'est plus verrouillé (son % d'avant-match est figé)."""
    L = json.loads(json.dumps(doc))
    for m in L['matchs']:
        commence = maintenant_iso is not None and m.get('debut') and m['debut'] <= maintenant_iso
        if m['statut'] == 'a_venir' and m['id'] not in offerts and not commence:
            for k in ('p_dom', 'score_dom', 'score_ext', 'enjeu_proj', 'paliers', 'profil'):   # 872 : l'enjeu aussi (on en déduirait le %) ; 1110 : les paliers (accès Plus)
                m.pop(k, None)
            m['joueurs'] = {'dom': [], 'ext': []}
            m['verrou'] = True
    L['acces'] = 'libre'
    return L


def version_compte(doc, offerts, maintenant_iso=None):
    """846 (10/12/2026, Lucas : « comme pour le tennis, on affiche le % » ; choix « comme le tennis ») : un compte
    gratuit CONFIRMÉ reçoit le % de CHAQUE match (et donc sa cote juste) ; le score attendu, les joueurs et la Demande
    restent à l'accès Plus (deux matchs offerts en entier chaque jour, comme avant). Servi par le worker sous /basket.json
    quand le compte est confirmé (X-Acces compte)."""
    L = version_libre(doc, offerts, maintenant_iso)
    P = {m['id']: m.get('p_dom') for m in doc['matchs']}
    EJ_ = {m['id']: m.get('enjeu_proj') for m in doc['matchs']}       # 872 : avec le %, l'enjeu
    for m in L['matchs']:
        if m.get('verrou') and P.get(m['id']) is not None:
            m['p_dom'] = P[m['id']]
            if EJ_.get(m['id']):
                m['enjeu_proj'] = EJ_[m['id']]
    L['acces'] = 'compte'
    return L


def profils_joueurs(M, saison):
    """785 : le profil de jeu de chaque joueur de la saison (étude 782 : 9 profils, centres figés dans etude_profils.json),
    calculé avec ses matchs passés (saisons précédentes à demi-poids). Descriptif : sans effet sur les prévisions.
    {(comp, pid): nom du profil}. Jamais bloquant."""
    try:
        import etude_profils as PF
        with open(os.path.join(ICI, 'etude_profils.json'), encoding='utf-8') as f:
            P = json.load(f)['profils_joueurs']['profils']
        C, noms = np.array([p['centre'] for p in P]), [p['nom'] for p in P]
        _, sj, se, fin = PF.parcourir(M)
        UJ, _, _ = PF.unites_saison(sj, se)
        ref = PF.references({k: [u[3] for u in L] for k, L in UJ.items()})
        out = {}
        for (c, pid), (car, s_, _nom, _code) in fin['jo'].items():
            if car is None or s_ < saison:
                continue
            z = PF.standardiser(car, PF.reference_avant(ref, c, s_ + 1))
            if z is not None:
                out[(c, pid)] = noms[int(PF.affecter(z, C)[0])]
        return out
    except Exception as x:  # noqa: BLE001 — sans profils plutôt que rien
        print('Profils indisponibles :', type(x).__name__, flush=True)
        return {}


def nom_usuel(nom):
    """854 : « FENERBAHCE TARFIN ISTANBUL » → « Fenerbahçe » (la table de pages_basket.py, paquet 849)."""
    try:
        import pages_basket as PB
        return PB.nom_usuel(nom)
    except Exception:  # noqa: BLE001 — jamais bloquant : le nom officiel
        return str(nom or '')


def saison_872(M, saison, groupes_, regle_eq, auj, matchs):
    """872 (basket/projection.py) : les % de tous les matchs restants de la saison régulière et de chaque duel sur
    terrain neutre, avec les notes du jour du modèle par possessions (des matchs futurs ne changent pas les notes) ;
    puis la projection de fin de saison, l'enjeu des matchs à venir (posé sur chaque match : 'enjeu_proj'), le
    classement de l'algo et les statistiques avancées réelles."""
    import projection as PJ
    clubs = {}
    for m in M:
        if m['saison'] == saison and not m.get('futur'):
            clubs.setdefault(m['comp'], set()).update((m['dom'], m['ext']))
    demain = auj + dt.timedelta(days=1)
    synth, ou = [], {}
    for comp, cs in sorted(clubs.items()):
        for a in sorted(cs):
            for b in sorted(cs):
                if a == b:
                    continue
                for tour in ('RS', 'FF'):
                    ou[(tour, comp, a, b)] = len(M) + len(synth)
                    synth.append({'comp': comp, 'saison': saison, 'date': demain, 'num': 0, 'tour': tour, 'dom': a, 'ext': b,
                                  'pd': 0, 'pe': 0, 'stats': None, 'futur': True, 'joueurs': {}})
    R = EP.possessions_simulees(list(M) + synth, regle_eq['demi_vie'], regle_eq['reduction'], regle_eq['poids_moyenne'], regle_eq['avantage'])

    def proba(comp, a, b):
        r = R[ou[('RS', comp, a, b)]]
        return pct_a_venir(EP.pente(r[0], regle_eq['pente']), comp) if r else 0.5   # 928

    def notes(comp, a, b):
        r = R[ou[('FF', comp, a, b)]]
        return (pct_a_venir(EP.pente(r[0], regle_eq['pente']), comp), r[3][0], r[3][2]) if r else None   # 928
    suivis = [(b['comp'], b['dom']['code'], b['ext']['code']) for b in matchs if b.get('statut') == 'a_venir' and b.get('tour') == 'RS']
    proj, enj = PJ.projeter(M, saison, groupes_, proba, lignes_qualif, auj, suivis)
    for b in matchs:
        e = enj.get((b['comp'], b['dom']['code'], b['ext']['code']))
        if e and b.get('statut') == 'a_venir':
            b['enjeu_proj'] = {'dom': e[b['dom']['code']], 'ext': e[b['ext']['code']]}
    return {'projection': proj, 'force': PJ.force({c: sorted(cs) for c, cs in clubs.items()}, notes),
            'avancees': PJ.stats_avancees(M, saison)}


def lignes_qualif(comp, saison, n):
    """Comme etude_enjeu.lignes_de (749) : les lignes de qualification d'un groupe de n équipes."""
    if comp == 'E' and n >= 16:
        return [6, 10] if saison >= 2022 else [8]
    if comp == 'U' and n == 8 and saison >= 2026:     # 848 : 4 groupes de 8, les 4 premiers en huitièmes de finale
        return [4]
    if comp == 'U' and n == 10:
        return [2, 6] if saison >= 2023 else [8]
    return [max(1, n // 2)]


def enjeux_venir(matchs, par_g, saison):
    """791 : pour chaque match à venir, l'enjeu de chaque équipe (règle de l'étude 749/784) : « ko » (match à
    élimination, hors phase de groupe), « qualifie » ou « elimine » (rang le meilleur et le pire encore possibles
    déjà du même côté de chaque ligne de qualification), sinon « course ». Les matchs restants d'un groupe de n
    équipes : 2 × (n − 1) (aller-retour), car le calendrier publié ne contient que les matchs joués. Ajoute
    bloc['enjeu'] = [dom, ext] seulement si l'une des deux n'est pas « course »."""
    groupe_de = {}
    for g, T in par_g.items():
        for code in T:
            groupe_de[(g[0][0], code)] = g
    for b in matchs:
        if b.get('statut') != 'a_venir':
            continue
        out = []
        for c in ('dom', 'ext'):
            code = b[c]['code']
            g = groupe_de.get((b['comp'], code))
            if g is None or b.get('tour') != g[1]:
                out.append('ko' if g is not None or b.get('tour') not in ('RS', None, '') else 'course')
                continue
            T = par_g[g]
            n = len(T)
            if not ((b['comp'] == 'E' and n >= 16) or (b['comp'] == 'U' and (n == 10 or (n == 8 and saison >= 2026)))):   # 848
                out.append('course')                       # format de qualification non connu à coup sûr : rien
                continue
            tot = 2 * (n - 1)
            w, reste = T[code][0], max(0, tot - T[code][0] - T[code][1])
            meilleur = 1 + sum(1 for o, x in T.items() if o != code and x[0] > w + reste)
            pire = 1 + sum(1 for o, x in T.items() if o != code and x[0] + max(0, tot - x[0] - x[1]) >= w)
            L = lignes_qualif(b['comp'], saison, n)
            out.append('course' if any(meilleur <= l < pire for l in L) else ('elimine' if meilleur > max(L) else 'qualifie'))
        if any(x != 'course' for x in out):
            b['enjeu'] = out


def statuts_clubs(M, saison):
    """786 : statut des clubs de la saison (règle de l'étude 784, par code de club) : bilan des 5 saisons précédentes,
    victoires en EuroLeague (EuroLeague) ; 2 × EuroLeague + EuroCup (EuroCup) ; tiers du haut = gros, tiers du bas ou
    aucune victoire = petit."""
    import math
    vic, clubs = {}, {'E': set(), 'U': set()}
    for m in M:
        g = m['dom'] if m['pd'] > m['pe'] else m['ext']
        vic[(m['comp'], m['saison'], g)] = vic.get((m['comp'], m['saison'], g), 0) + 1
        if m['saison'] == saison:
            clubs[m['comp']].update((m['dom'], m['ext']))
    out = {}
    for comp, L in clubs.items():
        notes = {}
        for c in L:
            e = sum(vic.get(('E', s, c), 0) for s in range(saison - 5, saison))
            u = sum(vic.get(('U', s, c), 0) for s in range(saison - 5, saison))
            notes[c] = e if comp == 'E' else 2 * e + u
        tri = sorted(notes, key=lambda c: (-notes[c], c))
        n, t = len(tri), int(math.ceil(len(tri) / 3))
        out[comp] = {c: ('petit' if notes[c] <= 0 or r >= n - t else 'gros' if r < t else 'moyen') for r, c in enumerate(tri)}
    return out


_LIEU_LIGUE = {}   # 858 : rempli pendant le calcul des stats des clubs (stats_clubs, lieu=…)


def reperes_contexte(statuts=None):
    """786 : repères DESCRIPTIFS pour la page (études 784 et 786), par compétition ; ils ne changent aucune prévision.
    statut des clubs (gros / moyen / petit sur les saisons passées), devenir des matchs selon l'écart attendu, minutes
    quand l'écart final dépasse 20 points, et en direct : victoires de l'équipe qui mène à la fin d'un quart-temps."""
    out = {}
    try:
        with open(os.path.join(ICI, 'etude_contexte.json'), encoding='utf-8') as f:
            C = json.load(f)
        for comp, nom in (('E', 'EuroLeague'), ('U', 'EuroCup')):
            d = C['descriptif'][nom]
            e = d['ensemble_hors_2020-21']['2_ecart_attendu_et_scenario']
            f_ = e['fiabilite_du_pourcentage_selon_ecart_attendu']
            g = e['garbage_time_selon_ecart_final_constate']
            q = d['ensemble_hors_2020-21']['4_enjeu']
            out[comp] = {
                'enjeu': {'qualifie': round(q['qualifie_tous_adversaires']['titulaires_minutes_vs_habitude'][0], 1),
                          'elimine': round(q['elimine_tous_adversaires']['titulaires_minutes_vs_habitude'][0], 1),
                          'ko': round(q['elimination_club_a_domicile']['titulaires_minutes_vs_habitude'][0], 1)},   # 791
                'statut': (statuts or {}).get(comp, {}),
                'ecart': {k: [v['n'], round(v['fini_a_5_points_ou_moins_pct'][0]), round(v['fini_a_16_points_ou_plus_pct'][0]), round(v['prolongation_pct'][0], 1)]
                          for k, v in f_.items()},
                'gros_ecart': {c: [round(g['ecart_final_21_et_plus/' + c]['cle']['minutes_reel_sur_prevu'][0], 2),
                                   round(g['ecart_final_21_et_plus/' + c]['banc']['minutes_reel_sur_prevu'][0], 2)] for c in ('vainqueur', 'perdant')}}
    except (OSError, ValueError, KeyError, TypeError):
        out = {}
    try:
        with open(os.path.join(ICI, 'etude_direct.json'), encoding='utf-8') as f:
            X = json.load(f)
        for comp, x in X['competitions'].items():
            out.setdefault(comp, {})['direct'] = {'historique': x['historique'], 'k_score': x['score']['k_appris'] if x['score']['retenu'] else 0.0}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    for c_, x_ in (_LIEU_LIGUE or {}).items():                      # 858 : le repère de la ligue, à domicile / à l'extérieur
        out.setdefault(c_, {}).setdefault('direct', {})['lieu'] = x_
    return out


def fiabilite():
    """764 : la fiabilité décrite par basket/fiabilite_basket.py (saisons jugées), pour le bilan de la page. 787 : la
    couverture des fourchettes affichées vient de basket/fourchettes_787.json (par compétition, jugée 2021-2026)."""
    try:
        with open(os.path.join(ICI, 'fiabilite_basket.json'), encoding='utf-8') as f:
            F = json.load(f)
    except (OSError, ValueError):
        return None
    G = fourchettes_787()
    # 789 : la couverture de ce qui est AFFICHÉ (centre et bornes au dixième), pas celle avant arrondi
    c80 = [x[c].get('couverture_80_affichee', x[c]['couverture_80']) for x in G.values() for c in ('E', 'U') if c in x and x[c].get('affiche_80')]
    c50 = [x[c].get('couverture_50_affichee', x[c]['couverture_50']) for x in G.values() for c in ('E', 'U') if c in x and x[c].get('affiche_50')]
    for S in branchement_788().values():                 # 788 : les fourchettes des centres branchés (telles qu'affichées)
        for x in S.values():
            c80 += [x['couverture_80']] if x.get('couverture_80') is not None else []
            c50 += [x['couverture_50']] if x.get('affiche_50') and x.get('couverture_50') is not None else []
    if c80 and isinstance(F.get('joueurs'), dict):
        F['joueurs'].update({'couverture_min': min(c80), 'couverture_max': max(c80)})
        if c50:
            F['joueurs'].update({'couverture_50_min': min(c50), 'couverture_50_max': max(c50)})
    return F


def questions_calibrees_764():
    """764 : les statistiques rendues calibrées par basket/etude_calibration_stats.py (loi empirique entière ou binomiale
    négative) : {stat: {'loi', 'table'}}. Celles déjà calibrées par l'étude 758 gardent leur table."""
    try:
        with open(os.path.join(ICI, 'etude_calibration_stats.json'), encoding='utf-8') as f:
            Q = json.load(f)
    except (OSError, ValueError):
        return {}
    return {s: {'loi': x['loi'], 'table': x['table']} for s, x in (Q.get('stats') or {}).items() if x.get('calibree') and x.get('table')}


def questions_calibrees():
    """758 : les tables d'écarts des statistiques dont le « au moins N » est calibré (étude basket/etude_questions.py)."""
    try:
        with open(os.path.join(ICI, 'etude_questions.json'), encoding='utf-8') as f:
            Q = json.load(f)
    except (OSError, ValueError):
        return {}
    return {s: x['table'] for s, x in (Q.get('joueurs') or {}).items() if (x.get('fiabilite') or {}).get('calibree')}


def regles():
    with open(os.path.join(ICI, 'etude_possessions.json'), encoding='utf-8') as f:
        eq = json.load(f)['candidat']
    with open(os.path.join(ICI, 'etude_joueurs.json'), encoding='utf-8') as f:
        J = json.load(f)['stats']
    return eq, J


def rotation(M, comp, saison, code, n=5):
    """Les joueurs de l'équipe sur ses n derniers matchs joués de la saison : {id: (nom, matchs joués sur n)}."""
    vus = [m for m in M if m['comp'] == comp and m['saison'] == saison and not m.get('futur') and code in m['joueurs']][-n:]
    out = {}
    for m in vus:
        for pid, v, nom in m['joueurs'][code]:
            o = out.setdefault(pid, [nom, 0])
            o[1] += 1
    return {pid: (nom, k, len(vus)) for pid, (nom, k) in out.items()}


def absents_recents(M, comp, saison, code, n=2):
    """764 : les joueurs de la rotation qui n'ont joué AUCUN des n derniers matchs de l'équipe (blessure, repos, choix) :
    « incertains ». Information descriptive (feuilles officielles), sans effet sur les prévisions."""
    vus = [m for m in M if m['comp'] == comp and m['saison'] == saison and not m.get('futur') and code in m['joueurs']]
    if len(vus) < n:
        return set()
    presents = {pid for m in vus[-n:] for pid, _, _ in m['joueurs'][code]}
    rot = rotation(M, comp, saison, code)
    return {pid for pid in rot if pid not in presents}


def fourchette(Q, c, negatif=False):
    lo, hi = Q[-1][2], Q[-1][3]
    for b0, b1, a, b in Q:
        if c <= b1:
            lo, hi = a, b
            break
    if negatif:                                  # l'évaluation peut être négative
        return c + lo, c + hi
    return max(0.0, c + lo), max(0.0, c + hi)


def saison_joueur(M, comp, saison):
    """{id: {'nom', 'equipe', 'lignes': [(date, adversaire, v)]}} pour la saison en cours."""
    out = {}
    for m in M:
        if m['comp'] != comp or m['saison'] != saison or m.get('futur'):
            continue
        for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
            for pid, v, nom in m['joueurs'].get(code, []):
                o = out.setdefault(pid, {'nom': nom, 'equipe': code, 'lignes': []})
                o['equipe'] = code
                o['lignes'].append((m['date'], adv, v))
    return out


def arrondi(x, n=1):
    return round(float(x), n)


def arrondi_haut(x):
    return math.ceil(round(float(x) * 10, 6)) / 10


def arrondi_bas(x):
    return math.floor(round(float(x) * 10, 6)) / 10


JOURS_FINIS = 10
H2H_N, JEUX_N = 6, 40


def debut_utc(d, heure):
    """Date + heure du calendrier (heure de Paris) → ISO UTC (zoneinfo ; heure inconnue : 20:00)."""
    try:
        from zoneinfo import ZoneInfo
        h, mi = (int(x) for x in (heure or '20:00').split(':')[:2])
        t = dt.datetime(d.year, d.month, d.day, h, mi, tzinfo=ZoneInfo('Europe/Paris'))
        return t.astimezone(dt.timezone.utc).isoformat(timespec='minutes').replace('+00:00', 'Z')
    except Exception:  # noqa: BLE001
        return f'{d.isoformat()}T19:00Z'


_F787 = []


def fourchettes_787():
    """787 : les fourchettes vraies par compétition (basket/fourchettes_787.py) ; {} si le fichier manque."""
    if not _F787:
        try:
            with open(os.path.join(ICI, 'fourchettes_787.json'), encoding='utf-8') as f:
                _F787.append(json.load(f)['stats'])
        except (OSError, ValueError, KeyError):
            _F787.append({})
    return _F787[0]


def bornes_787(T, c, negatif=False):
    """(bas 80, bas 50, haut 50, haut 80) autour du centre c, d'après la table de son décile."""
    L = T[-1]
    for x in T:
        if c <= x[1]:
            L = x
            break
    v = [c + L[2], c + L[3], c + L[4], c + L[5]]
    return v if negatif else [max(0.0, y) for y in v]


_B788 = []


def branchement_788():
    """788 : les (compétition, statistique) dont le centre de l'étude 783 est branché (basket/calibration_788.py :
    centre retenu + fourchette vérifiée + table « au moins N » calibrée autour du nouveau centre, dans la compétition) :
    {comp: {stat: {'loi', 'table', 'affiche_50', 'couverture_80', 'couverture_50'}}} ; {} si le fichier manque."""
    if not _B788:
        out = {}
        try:
            with open(os.path.join(ICI, 'calibration_788.json'), encoding='utf-8') as f:
                C = json.load(f)['stats']
            for comp, S in C.items():
                for s, x in S.items():
                    if x.get('branchee') and x.get('table') and x.get('loi'):
                        fa = x.get('fourchette_affichee') or {}
                        out.setdefault(comp, {})[s] = {'loi': x['loi'], 'table': x['table'], 'affiche_50': bool(x.get('affiche_50')),
                                                       'couverture_80': fa.get('couverture_80'), 'couverture_50': fa.get('couverture_50')}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            out = {}
        _B788.append(out)
    return _B788[0]


def questions_par_competition(B=None):
    """788 : les tables « au moins N » par compétition des statistiques branchées, au format que la page connaît déjà :
    une liste (table d'écarts 758) ou {'loi', 'table'} (lois 764). {comp: {stat: table}}."""
    B = branchement_788() if B is None else B
    return {comp: {s: (x['table'] if x['loi'] == 'ecarts' else {'loi': x['loi'], 'table': x['table']}) for s, x in S.items()}
            for comp, S in B.items() if S}


_S791 = []
SERIE_L = 10


def series_791():
    """791 : les (compétition, statistique) dont le % « au moins N » est corrigé par la série récente
    (basket/etude_series.py, jugé une fois sur 2020-21 → 2025-26) : {comp: {stat: [a_5, a_10]}} ; {} si le fichier manque."""
    if not _S791:
        out = {}
        try:
            with open(os.path.join(ICI, 'etude_series.json'), encoding='utf-8') as f:
                R = json.load(f)['retenus']
            for comp, S in R.items():
                for s, c in S.items():
                    if s in EJ.NOMS and len(c) == 2 and all(isinstance(x, (int, float)) and math.isfinite(x) for x in c) and any(c):
                        out.setdefault(comp, {})[s] = [float(c[0]), float(c[1])]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            out = {}
        _S791.append(out)
    return _S791[0]


def series_pour_page(avec_783, S=None, B=None):
    """791 : les coefficients à publier. Une statistique dont le coefficient a été appris autour du centre 783 (paquet
    788) n'est publiée que si ce centre est bien branché à ce passage (avec_783) : jamais une correction apprise sur
    une loi et appliquée à une autre."""
    S = series_791() if S is None else S
    B = branchement_788() if B is None else B
    return {comp: d for comp, d in ((c, {s: a for s, a in X.items() if avec_783 or s not in (B.get(c) or {})}) for c, X in S.items()) if d}


def direct_807(avec_783, chemin=None):
    """807 : l'estimation « au moins N » EN DIRECT vérifiée sur des matchs passés (basket/etude_direct_joueurs.py, jeu par
    jeu 2021-22 → 2025-26). Rend (ok, corr, fenetre) : ok = {comp: [statistiques vérifiées]} ; corr = {comp: {stat:
    [f, w, b]}} pour celles qui ne passent qu'avec la correction de l'étude ; fenetre = [min, max] de la part du temps
    restant où la page peut écrire « vérifié ». Une statistique vérifiée avec la table de sa compétition (788) n'est
    publiée que si les centres 783 sont bien branchés à ce passage (avec_783). ({}, {}, None) si le fichier manque."""
    try:
        with open(chemin or os.path.join(ICI, 'etude_direct_joueurs.json'), encoding='utf-8') as f:
            R = json.load(f)
        if R.get('etat') != 'terminé':
            return {}, {}, None
        ok, corr = {}, {}
        for comp, L in (R.get('verifie') or {}).items():
            for s in L:
                x = (R['stats'][comp] or {}).get(s) or {}
                if s not in EJ.NOMS or (str(x.get('table', '')).startswith('compétition') and not avec_783):
                    continue
                c = (R.get('corrections') or {}).get(comp, {}).get(s)
                if c is not None:
                    if not (len(c) == 3 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in c) and c[0] > 0 and c[1] >= 0 and c[2] > 0):
                        continue
                    corr.setdefault(comp, {})[s] = [float(v) for v in c]
                ok.setdefault(comp, []).append(s)
        fen = [float(v) for v in R['fenetre_page']]
        return ({c: sorted(L) for c, L in ok.items()}, corr, fen) if len(fen) == 2 and 0 <= fen[0] < fen[1] <= 1 else ({}, {}, None)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}, {}, None


def direct_810(avec_783, chemin=None, B=None):
    """810 : le modèle du RESTANT d'un joueur en direct (basket/etude_direct_joueurs_810.py : appris sur le jeu par jeu
    2021-22 → 2025-26, jugé une fois sur 2026-27). Rend {comp: {'min': [a, k, tau, g, h, c], 'stats': {stat: {'p': [f, d,
    K], 's': seuils, 't': [7 tables]}}}} pour les (compétition, statistique) VÉRIFIÉES seulement. Une statistique dont la
    valeur attendue est le centre 783 (paquet 788) n'est publiée que si ce centre est branché à ce passage (avec_783) :
    le modèle a été appris avec cette valeur-là. {} si le fichier manque ou est mal formé."""
    try:
        with open(chemin or os.path.join(ICI, 'etude_direct_joueurs_810.json'), encoding='utf-8') as f:
            R = json.load(f)
        if R.get('etat') != 'terminé':
            return {}
        B = branchement_788() if B is None else B
        nb = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)   # noqa: E731
        out = {}
        for comp, L in (R.get('verifie') or {}).items():
            M = (R.get('modele') or {}).get(comp) or {}
            Pm = M.get('min')
            if not (isinstance(Pm, list) and len(Pm) == 6 and all(nb(v) for v in Pm) and Pm[1] > 0 and Pm[2] > 0):
                continue
            for s in L:
                S = (M.get('stats') or {}).get(s)
                J = (((R.get('stats') or {}).get(comp) or {}).get(s) or {}).get('jugement_2026_27') or {}
                if s not in EJ.NOMS or not S or not J.get('verifie') or (s in (B.get(comp) or {}) and not avec_783):
                    continue
                p, se, t = S.get('p'), S.get('s'), S.get('t')
                if not (isinstance(p, list) and len(p) == 3 and all(nb(v) for v in p) and p[2] >= 0 and isinstance(se, list) and se
                        and all(nb(v) for v in se) and all(a < b for a, b in zip(se, se[1:])) and isinstance(t, list) and len(t) == 7):
                    continue
                if not all(isinstance(T, list) and T and all(isinstance(l, list) and len(l) == len(se) + 1 and all(nb(v) for v in l) for l in T)
                           and all(a[0] < b[0] for a, b in zip(T, T[1:])) for T in t):
                    continue
                out.setdefault(comp, {'min': [float(v) for v in Pm], 'stats': {}})['stats'][s] = {'p': p, 's': se, 't': t}
        return out
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


_V2E = []


def regle_v2_europe(chemin=None):
    """916 : ce que l'étude v2 Europe a RETENU : {comp: {'coefs', 'stats': {stat: {'fourchettes', 'affiche_50', 'table'
    (ou None), 'couverture_80'}}}} ; {} si le fichier manque."""
    if chemin is None and _V2E:
        return _V2E[0]
    out = {}
    try:
        with open(chemin or os.path.join(ICI, 'etude_joueurs_v2_europe.json'), encoding='utf-8') as f:
            X = json.load(f)
        for comp, C in (X.get('competitions') or {}).items():
            S = {s: {'fourchettes': b['fourchettes'], 'affiche_50': bool(b['fourchettes_jugees'].get('bonne_50')),
                     'couverture_80': b['fourchettes_jugees'].get('couverture_80'),
                     'table': b['table'] if (b.get('table') and (b.get('table_jugee') or {}).get('calibree')) else None}
                 for s, b in (C.get('stats') or {}).items() if b.get('retenu') and s in EJ.NOMS}
            if S:
                out[comp] = {'coefs': C['coefficients'], 'stats': S}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        out = {}
    if chemin is None:
        _V2E.append(out)
    return out


def ligne_v2(x, c, s):
    """916 : [valeur, bas 80, haut 80, 1 (, bas 50, haut 50)] — fourchettes v2 (quantiles des écarts par décile du centre),
    bas arrondi vers le haut, haut vers le bas (789) ; l'évaluation peut être négative."""
    Fq = x['fourchettes']
    q = Fq['quantiles'][int(np.searchsorted(np.array(Fq['bornes']), c, side='right'))]
    b = [c + v for v in q]
    if s != 'evaluation':
        b = [max(0.0, v) for v in b]
        c = max(0.0, c)
    out = [arrondi(c), arrondi_haut(b[0]), arrondi_bas(b[3]), 1]
    out[1] = min(out[1], out[2])
    if x['affiche_50']:
        b50 = min(max(arrondi_haut(b[1]), out[1]), out[2])
        out += [b50, min(max(arrondi_bas(b[2]), b50), out[2])]
    return out


def centres_v2_europe(tout, R, brut, prev, regle_j, V=None):
    """916 : {(indice, id): {stat: ligne v2}} et {comp: [stats remplacées]} pour les lignes affichées (prev). TOUT OU
    RIEN : la moindre erreur → ({}, {}) et l'affichage d'avant partout (jamais une table v2 avec un ancien centre)."""
    V = regle_v2_europe() if V is None else V
    if not V or not brut or not prev:
        return {}, {}
    try:
        T = XV.titulaires(brut)
        garder = {i for i, _ in prev}
        F = XV.passe(tout, R, T, garder=garder)
        avant, der = {}, {}                                   # un match à venir APRÈS un autre match à venir de l'équipe
        for i in sorted((i for i in garder if tout[i].get('futur')), key=lambda i: (tout[i]['date'], i)):
            m = tout[i]
            for code in (m['dom'], m['ext']):
                k = (m['comp'], code)
                if k in der:
                    avant[(i, code)] = der[k]
                der[k] = m['date']
        for (i, pid), x in F.items():
            m = tout[i]
            if m.get('futur'):
                d0 = avant.get((i, m['dom'] if x['domicile'] else m['ext']))
                if d0 is not None:
                    x['repos'], x['retour'] = min(30, (m['date'] - d0).days), 0
        TEN = {}
        for (i, pid), d in prev.items():
            tem = np.array(d['temoin'], dtype=float)
            ten, al = tem.copy(), np.zeros(EJ.NS)
            for j, s in enumerate(EJ.NOMS):
                if regle_j[s].get('retenu') and s in d:
                    ten[j], al[j] = d[s], 1
            TEN[(i, pid)] = (np.zeros(EJ.NS), tem, ten, al)
        out, faits = {}, {}
        B = branchement_788()
        for comp, C in V.items():
            C = dict(C, stats={s_: x for s_, x in C['stats'].items() if s_ not in (B.get(comp) or {})})   # 783 d'abord, toujours
            if not C['stats']:
                continue
            cles = sorted(k for k in TEN if tout[k[0]]['comp'] == comp)
            if not cles:
                continue
            Z = XV.matrice(cles, TEN, F)
            v2 = XV.predire(Z, C['coefs'])
            if not np.all(np.isfinite(v2)):
                raise ValueError('valeur v2 non finie')
            for r, k in enumerate(cles):
                out[k] = {s: ligne_v2(x, float(v2[r, EJ.NOMS.index(s)]), s) for s, x in C['stats'].items()}
            faits[comp] = sorted(C['stats'])
        print(f"Joueurs v2 Europe branchés (paquet 916) : {', '.join(c + ':' + str(len(L)) for c, L in faits.items())}", flush=True)
        return out, faits
    except Exception as x:  # noqa: BLE001 — l'affichage d'avant plutôt que rien
        print(f'Joueurs v2 Europe indisponibles ({type(x).__name__}: {str(x)[:120]}) : affichage d\'avant conservé.', flush=True)
        return {}, {}


def tables_joueur_1173(tout, R, brut, prev, regle_j):
    """1173 (basket/etude_lois_joueur_europe.py) : {(indice, id): {stat: [P(≥1), …]}} propres au joueur pour les
    (compétition, critère) branchés. Valeurs centrales v2 (916) de toutes les statistiques, adresses avant le match.
    La moindre erreur → {} (la table de la compétition reste)."""
    try:
        import etude_lois_joueur_europe as LE
        Ac, X = LE.actifs()
        try:                                                # 1174 : recalage par tranches (EuroLeague 3 points)
            import etude_recalage_souple as RS
            S74 = {c: v for c, v in RS.actifs().items() if c in ('E', 'U')}
        except Exception:  # noqa: BLE001
            S74 = {}
        try:                                                # 1184 : minutes d'abord (remplace 1173 / 1174 pour ses critères)
            import etude_minutes_dabord_europe as MDE
            S84 = MDE.actifs()
        except Exception:  # noqa: BLE001
            S84 = {}
        try:                                                # 1198 : combinaisons des joueurs (décision de Lucas)
            import etude_combinaisons_europe as C98
            S98 = C98.actifs()
        except Exception:  # noqa: BLE001
            S98 = {}
        if X is None or not (Ac or S74 or S84) or not brut or not prev:
            return {}
        with open(os.path.join(ICI, 'etude_joueurs_v2_europe.json'), encoding='utf-8') as f:
            V = json.load(f)['competitions']
        F = XV.passe(tout, R, XV.titulaires(brut), garder={i for i, _ in prev})
        TEN = {}
        for (i, pid), d in prev.items():
            tem = np.array(d['temoin'], dtype=float)
            ten = tem.copy()
            for j, s_ in enumerate(EJ.NOMS):
                if regle_j[s_].get('retenu') and s_ in d:
                    ten[j] = d[s_]
            TEN[(i, pid)] = (np.zeros(EJ.NS), tem, ten, np.zeros(EJ.NS))
        AD = LE.adresses_europe(tout, X['site']['adresse_ligue'])
        out = {}
        for comp in sorted(set(Ac) | set(S74) | set(S84)):
            stats = Ac.get(comp, [])
            cles = sorted(k for k in TEN if tout[k[0]]['comp'] == comp)
            if not cles or comp not in V:
                continue
            v2 = XV.predire(XV.matrice(cles, TEN, F), V[comp]['coefficients'])
            for r, k in enumerate(cles):
                ad = AD.get(k) or X['site']['adresse_ligue'][comp]
                if np.all(np.isfinite(v2[r])):
                    out[k] = LE.tables_joueur(X, comp, stats, v2[r], ad, S74.get(comp))
                    if comp in S84:
                        out[k].update(MDE.site_joueur(S84[comp], v2[r], ad))
                    if comp in S98:                     # 1198 : tables et lignes (valeur, fourchettes) des combinaisons
                        try:
                            tb98, lg98 = C98.site_joueur(S98[comp], v2[r], ad)
                            out[k].update(tb98)
                            out[k]['_c'] = lg98
                        except Exception:  # noqa: BLE001 — jamais bloquant pour le joueur
                            pass
                    if out[k]:
                        out[k]['_v2min'] = float(v2[r][LE.IXE['minutes']])   # 1191 : lu puis retiré à l'affichage
        print(f"Tables par joueur Europe (paquets 1173-1174) : {', '.join(c + ':' + '/'.join(L) for c, L in Ac.items())} "
              f"{', '.join(c + ':' + '/'.join(L) for c, L in S74.items())}", flush=True)
        return out
    except Exception as x:  # noqa: BLE001
        print(f'Tables par joueur Europe indisponibles ({type(x).__name__}: {str(x)[:120]})', flush=True)
        return {}


def sans_v2(D, faits):
    """916 : retire d'un {comp: {stat: …}} (ou {comp: [stats]}) les statistiques remplacées par v2 (séries 791, direct
    807 / 810 : appris autour de l'ancien centre)."""
    out = {}
    for c, X in (D or {}).items():
        F_ = set(faits.get(c) or ())
        if isinstance(X, list):
            Y = [s for s in X if s not in F_]
        elif isinstance(X, dict) and 'stats' in X and 'min' in X:
            Y = dict(X, stats={s: v for s, v in X['stats'].items() if s not in F_})
            if not Y['stats']:
                continue
        else:
            Y = {s: v for s, v in X.items() if s not in F_}
        if Y:
            out[c] = Y
    return out


def questions_v2(Q, faits):
    """916 : ajoute aux tables par compétition les tables v2 (loi empirique) des statistiques remplacées."""
    Q = {c: dict(X) for c, X in (Q or {}).items()}
    V = regle_v2_europe()
    for c, L in faits.items():
        for s in L:
            T = V[c]['stats'][s].get('table')
            if T:
                Q.setdefault(c, {})[s] = {'loi': 'empirique', 'table': [[a] + list(p) for a, p in zip(T['centres'], T['au_moins'])]}
    return Q


def series_v2_europe(chemin=None):
    """921 : {comp: {stat: [a_5, a_10]}} retenus par basket/etude_series_v2_europe.py (autour des centres v2) ; {} sinon."""
    try:
        with open(chemin or os.path.join(ICI, 'etude_series_v2_europe.json'), encoding='utf-8') as f:
            R = json.load(f)['retenus']
        return {c: {s: [float(v[0]), float(v[1])] for s, v in S.items() if s in EJ.NOMS and len(v) == 2} for c, S in R.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def centres_direct(regle_j, d, stats):
    """921 : {stat: valeur d'avant 916 (candidat 748 retenu, sinon moyenne de la saison)} pour les statistiques passées en
    v2 (et les minutes) — le direct « vérifié » (807, 810) a été appris et jugé avec ces valeurs-là."""
    out = {}
    for s in set(stats) | ({'minutes'} if 'minutes' in stats else set()):
        j = EJ.NOMS.index(s)
        algo = bool(regle_j[s].get('retenu') and s in d)
        out[s] = arrondi(d[s] if algo else d['temoin'][j])
    return out


def direct_807_v2(avec_783, faits):
    """916 : direct_807 sans les statistiques remplacées par v2."""
    ok, corr, fen = direct_807(avec_783)
    return sans_v2(ok, faits), sans_v2(corr, faits), fen


def valeur_serie(x):
    """Une valeur compacte qui garde « au moins N » exact pour tout N entier : un entier, sinon le dixième inférieur."""
    x = float(x)
    return int(x) if x == int(x) else math.floor(round(x * 10, 6)) / 10


def derniers_matchs(h, comp, saison, date, stats, n=SERIE_L):
    """791 : pour chaque statistique demandée, les valeurs des n derniers matchs joués du joueur dans la compétition
    (saison en cours et saison précédente, avant la date), le plus récent d'abord — la définition de l'étude.
    h : son historique [(date, comp, saison, code, adversaire, D/E, valeurs, nom)], dans l'ordre du temps."""
    der = [x[6] for x in h if x[1] == comp and x[2] >= saison - 1 and x[0] < date][-n:][::-1]
    return {s: [valeur_serie(v[EJ.NOMS.index(s)]) for v in der] for s in stats} if der else {}


def centres_783(tout, regle_j, regle_eq, brut, recents, lignes, B=None):
    """788 : les nouveaux centres (étude 783) et leurs fourchettes pour les matchs affichés : {(indice, id): {stat: […]}}.
    lignes : les (indice du match, id du joueur) que la page affiche (les clés de prev).
    TOUT OU RIEN : la moindre erreur, ou une seule ligne affichée sans son nouveau centre, et l'on rend {} — la page
    garde alors partout l'affichage actuel (centre actuel, fourchettes 787, tables 758/764), jamais un mélange d'une
    nouvelle table avec un ancien centre. Jamais bloquant."""
    B = branchement_788() if B is None else B
    if not brut or not any(B.values()):
        return {}
    t0 = time.time()
    try:
        import etude_precision as EPR
        p = EPR.prevoir_783(tout, regle_j, regle_eq, EPR.complements(brut), EPR.charger_sortie(), matchs=recents)
        manque = 0
        for (i, pid) in lignes:
            x = p.get((i, pid)) or {}
            manque += sum(1 for s in (B.get(tout[i]['comp']) or {})
                          if s not in x or x[s][6] != 1 or not all(np.isfinite(x[s][:5])))
        if manque:
            print(f'Centres 783 incomplets ({manque} valeurs manquantes) : affichage actuel conservé.', flush=True)
            return {}
        print(f'Centres 783 branchés (paquet 788) : {", ".join(c + ":" + s for c, S in B.items() for s in S)} · '
              f'{time.time() - t0:.0f} s', flush=True)
        return p
    except Exception as x:  # noqa: BLE001 — l'affichage actuel plutôt que rien
        print(f'Centres 783 indisponibles ({type(x).__name__}: {str(x)[:120]}) : affichage actuel conservé.', flush=True)
        return {}


def stats_ligne(regle_j, d, lignes_saison, comp=None, p783=None, v2=None):
    """Les 18 statistiques d'un joueur : [valeur, bas, haut, 1 si prévision de l'algo / 0 si moyenne de la saison]
    (+ [bas, haut] « 1 fois sur 2 » quand elle est calibrée). 788 : pour les statistiques branchées dans la compétition
    (branchement_788) et quand p783 (la ligne du joueur rendue par prevoir_783) est donné, la valeur est le nouveau
    centre de l'étude 783, avec sa fourchette « 8 fois sur 10 » (et « 1 fois sur 2 » si elle est calibrée) ; 1 = algo. 787 (étude 783) : la fourchette « 8 fois sur 10 » des
    statistiques « moyenne de la saison » était trop courte (quantiles des matchs du joueur : 65 % de couverture pour les
    points en EuroLeague) ; elle vient maintenant, comme pour les autres, des écarts passés par décile, compétition par
    compétition (couverture jugée 80-85 %)."""
    st = {}
    F = fourchettes_787()
    B = (branchement_788().get(comp) or {}) if (comp and p783) else {}
    for j, s in enumerate(EJ.NOMS):
        x = regle_j[s]
        n = p783.get(s) if s in B else None
        if n and n[6] == 1:                           # 788 : [valeur, bas 80, haut 80, bas 50, haut 50, régularité, 1]
            st[s] = [arrondi(n[0]), arrondi(n[1]), arrondi(n[2]), 1] + ([arrondi(n[3]), arrondi(n[4])] if B[s]['affiche_50'] else [])
            continue
        if v2 and s in v2:                            # 916 : joueurs v2 (contexte du match), retenus dans la compétition
            st[s] = v2[s]
            continue
        algo = bool(x.get('retenu') and s in d)
        c = d[s] if algo else d['temoin'][j]
        f = (F.get(s) or {}).get(comp) if comp else None
        if f and f.get('affiche_80') and (F[s].get('centre') == 'algo') == algo:
            b = bornes_787(f['table'], c, s == 'evaluation')
            # 789 : bas arrondi vers le haut, haut vers le bas (au dixième) : pour une stat entière, la fourchette affichée
            # contient exactement les mêmes valeurs que celle jugée (un bas de 0,04 affiché 0,0 englobait les matchs à 0)
            st[s] = [arrondi(c), arrondi_haut(b[0]), arrondi_bas(b[3]), int(algo)] + ([arrondi_haut(b[1]), arrondi_bas(b[2])] if f.get('affiche_50') else [])
        elif algo:
            lo, hi = fourchette(x['fourchettes'], d[s], s == 'evaluation')
            st[s] = [arrondi(d[s]), arrondi(lo), arrondi(hi), 1]
        else:
            vals = np.array([l[j] for l in lignes_saison]) if len(lignes_saison) else np.array([d['temoin'][j]])
            st[s] = [arrondi(d['temoin'][j]), arrondi(np.quantile(vals, 0.1)), arrondi(np.quantile(vals, 0.9)), 0]
    return st



AVANCES_LIEU = ((1, 4), (5, 9), (10, 14), (15, 19), (20, 999))    # les tranches d'avance de etude_direct.historique


def stats_clubs(brut, saison, lieu=None):
    """835-836 (Lucas, 09/12/2026 : « la stat de fin de quart-temps pour chaque club », puis « on fait tout ») — en un
    passage sur les feuilles officielles (EndOfQuarter, gardées seulement si le score final de la feuille est le résultat
    officiel), pour chaque club (« E:MAD ») :
      qt       mène / mené à la fin du 1er, 2e et 3e quart : [[menait, gagnés, mené, gagnés] × 3], saison « s » et « t »
               (toutes les saisons depuis 2008 dans la compétition) ;
      qm       écart moyen de CHAQUE quart-temps (points marqués − encaissés dans ce quart), saison en cours, et qm_n ;
      serres   matchs finis à 5 points ou moins, ou en prolongation : [joués, gagnés], « s » et « t » ;
      remontee le plus gros retard à la fin d'un quart-temps dans un match gagné (saison) : [retard, date, adversaire] ;
      perdu    la plus grosse avance à la fin d'un quart-temps dans un match perdu (saison) : [avance, date, adversaire].
      lieu     858 : la même chose que qt, À DOMICILE et À L'EXTÉRIEUR : {« s », « t »} → [[menait, gagnés, mené, gagnés]
               à domicile + [menait, gagnés, mené, gagnés] à l'extérieur] × 3 (8 nombres par quart).
    Et les face-à-face : {(comp, code_a, code_b) triés : [[date, dom, ext, pd, pe], …]} depuis 2008, tous matchs joués.
    858 (Lucas, 10/12/2026 : « le cas quand l'équipe est à domicile et à l'extérieur ») : si `lieu` est un dict, il reçoit
    pour chaque compétition le repère de la ligue selon le lieu du meneur, saisons terminées depuis 2008 :
    {comp: {quart: [[avance_min, avance_max, n meneur à domicile, gagnés, n meneur à l'extérieur, gagnés], …]}}.
    Descriptif : rien de tout cela ne change le % de l'algo."""
    import glob
    import gzip
    clubs, duels = {}, {}
    if not brut or not os.path.isdir(brut):
        return clubs, duels
    Q = ('Quarter1', 'Quarter2', 'Quarter3', 'Quarter4')
    for f in sorted(glob.glob(os.path.join(brut, '[EU]20??.json.gz'))):
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                d = json.load(h)
        except (OSError, ValueError):
            continue
        comp, s_ = d['saison'][0], int(d['saison'][1:])
        if s_ < 2008:
            continue
        F = d.get('feuilles') or {}
        for r in d.get('resultats') or []:
            if r.get('played') != 'true':
                continue
            try:
                pd_, pe = int(r['homescore']), int(r['awayscore'])
            except (KeyError, TypeError, ValueError):
                continue
            dom, ext = r.get('homecode'), r.get('awaycode')
            if pd_ == pe or not dom or not ext:
                continue
            dt_ = EP.date_de(r.get('date'))
            date = dt_.isoformat() if dt_ else ''
            duels.setdefault((comp,) + tuple(sorted((dom, ext))), []).append([date, dom, ext, pd_, pe])
            fe = F.get(str(r.get('gamenumber')))
            eq = (fe or {}).get('EndOfQuarter') or []
            if len(eq) != 2:
                continue
            try:
                fin = [max(int(x.get(k) or 0) for k in x if k.startswith('Quarter') or k.startswith('Extra')) for x in eq]
                a, b = (eq[0], eq[1]) if fin == [pd_, pe] else (eq[1], eq[0]) if fin == [pe, pd_] else (None, None)
                if a is None:
                    continue
                cum = [int(a[q]) - int(b[q]) for q in Q]                       # écart cumulé à la fin de chaque quart
            except (KeyError, TypeError, ValueError):
                continue
            prol = cum[3] == 0
            if lieu is not None and s_ < saison:                                # 858 : le repère de la ligue, par lieu du meneur
                L = lieu.setdefault(comp, {str(q): [[a_, b_, 0, 0, 0, 0] for a_, b_ in AVANCES_LIEU] for q in (1, 2, 3)})
                for i, c in enumerate(cum[:3]):
                    if not c:
                        continue
                    t_ = next(x for x in L[str(i + 1)] if x[0] <= abs(c) <= x[1])
                    k = 2 if c > 0 else 4
                    t_[k] += 1
                    t_[k + 1] += int((c > 0) == (pd_ > pe))
            par_q = [cum[0]] + [cum[k] - cum[k - 1] for k in (1, 2, 3)]          # écart de chaque quart-temps
            for code, signe, gagne, adv in ((dom, 1, pd_ > pe, ext), (ext, -1, pe > pd_, dom)):
                e = clubs.setdefault(f'{comp}:{code}', {'qt': {'s': [[0, 0, 0, 0] for _ in range(3)], 't': [[0, 0, 0, 0] for _ in range(3)]},
                                                         'lieu': {'s': [[0] * 8 for _ in range(3)], 't': [[0] * 8 for _ in range(3)]},
                                                         'qm_somme': [0, 0, 0, 0], 'qm_n': 0, 'serres': {'s': [0, 0], 't': [0, 0]},
                                                         'remontee': None, 'perdu': None})
                cles = ('s', 't') if s_ == saison else ('t',)
                for i, c in enumerate(cum[:3]):
                    c *= signe
                    if not c:
                        continue
                    j = 0 if c > 0 else 2
                    jl = j + (0 if signe == 1 else 4)                            # 858 : à domicile, puis à l'extérieur
                    for cle in cles:
                        e['qt'][cle][i][j] += 1
                        e['qt'][cle][i][j + 1] += int(gagne)
                        e['lieu'][cle][i][jl] += 1
                        e['lieu'][cle][i][jl + 1] += int(gagne)
                if abs(pd_ - pe) <= 5 or prol:
                    for cle in cles:
                        e['serres'][cle][0] += 1
                        e['serres'][cle][1] += int(gagne)
                if s_ != saison:
                    continue
                e['qm_n'] += 1
                for k in range(4):
                    e['qm_somme'][k] += signe * par_q[k]
                ext_ = [signe * c for c in cum[:3]]
                if gagne and min(ext_) < 0 and (e['remontee'] is None or -min(ext_) > e['remontee'][0]):
                    e['remontee'] = [-min(ext_), date, adv]
                if not gagne and max(ext_) > 0 and (e['perdu'] is None or max(ext_) > e['perdu'][0]):
                    e['perdu'] = [max(ext_), date, adv]
    for e in clubs.values():
        n = e['qm_n']
        e['qm'] = [round(x / n, 1) for x in e.pop('qm_somme')] if n else None
    return clubs, duels


def menes_quarts(brut, saison):
    """835 : mène / mené à la fin de chaque quart-temps, club par club (voir stats_clubs)."""
    return {k: v['qt'] for k, v in stats_clubs(brut, saison)[0].items()}


def face_a_face(duels, comp, a, b, avant=None):
    """836 : les face-à-face de deux clubs dans la compétition depuis 2008 : {n, v (victoires de a), ecart (moyen, vu de a),
    der (5 derniers : [date, a à domicile ?, points de a, points de b])}, ou None."""
    L = sorted(x for x in duels.get((comp,) + tuple(sorted((a, b))), []) if not avant or x[0] < avant)
    if not L:
        return None
    pts = [(x[3], x[4]) if x[1] == a else (x[4], x[3]) for x in L]
    return {'n': len(L), 'v': sum(1 for p, q in pts if p > q), 'ecart': round(sum(p - q for p, q in pts) / len(L), 1),
            'der': [[x[0], int(x[1] == a), p, q] for x, (p, q) in list(zip(L, pts))[-5:][::-1]]}



def quarts_matchs(brut, cles):
    """891 (Lucas, 12/12/2026 : « il faudrait que l'on garde les informations de chaque quart temps ») : le score de
    chaque quart-temps (et de chaque prolongation) des matchs finis, lu dans la feuille officielle (ByQuarter).
    cles = {(comp, saison, num)} → {(comp, saison, num): [[dom, ext], …]}. Gardé seulement si la somme des quarts
    redonne le score final ; sinon le match n'a pas de quarts (rien plutôt que faux). Descriptif."""
    import gzip
    import profil_basket as PB
    out = {}
    if not brut or not cles:
        return out
    for comp, saison in sorted({(c, s_) for c, s_, _ in cles}):
        f = os.path.join(brut, f'{comp}{saison}.json.gz')
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                d = json.load(h)
        except (OSError, ValueError, EOFError):
            continue
        F = d.get('feuilles') or {}
        for r in d.get('resultats') or []:
            try:
                num, pd_, pe = int(r.get('gamenumber')), int(r['homescore']), int(r['awayscore'])
            except (KeyError, TypeError, ValueError):
                continue
            if (comp, saison, num) not in cles:
                continue
            q = PB._quarts(F.get(str(num)), pd_, pe)
            if q:
                out[(comp, saison, num)] = [[x, y] for x, y in zip(*q)]
    return out


_RECALAGE_928 = {}


def recalage_928():
    """928 (13/12/2026) : le recalage du % par compétition (basket/etude_recalage_pct_europe.json) ; {} sans fichier."""
    if 'r' not in _RECALAGE_928:
        try:
            with open(os.path.join(ICI, 'etude_recalage_pct_europe.json'), encoding='utf-8') as f:
                _RECALAGE_928['r'] = json.load(f)
        except (OSError, ValueError):
            _RECALAGE_928['r'] = {}
    return _RECALAGE_928['r']


def pct_a_venir(p, comp):
    """928 : le % d'un match À VENIR, recalé si l'étude l'a retenu pour cette compétition (EuroLeague : oui ; EuroCup :
    non). Les matchs joués gardent le % d'avant-match d'origine (bilan, suivi figé)."""
    import etude_recalage_pct_europe as RC
    return RC.recaler(p, comp, recalage_928())


DEPUIS_928 = '2026-12-14'          # 928 : premier jour de matchs publiés avec le % recalé (bilan de la saison)


def marge_coherente(marge, p_avant, p_apres):
    """928 : l'écart attendu (domicile − extérieur) ramené au même sens que le % recalé : même rapport écart / logit que
    le modèle pour ce match ; près de 50 %, 7 points par unité de logit. Le total attendu ne change pas."""
    lo = lambda p: math.log(min(max(p, 1e-6), 1 - 1e-6) / (1 - min(max(p, 1e-6), 1 - 1e-6)))   # noqa: E731
    a, b = lo(p_avant), lo(p_apres)
    if abs(a) > 0.1 and marge * a > 0:
        return marge * b / a
    return marge + 7.0 * (b - a)


def construire(M, cal, auj, regle_eq, regle_j, groupes_=None, brut=None):
    saison = CO.saison_en_cours(auj)
    noms_eq, heure_de = {}, {}
    for g in cal:
        noms_eq[(g['comp'], g['dom'])] = g['nom_dom']
        noms_eq[(g['comp'], g['ext'])] = g['nom_ext']
        heure_de[(g['comp'], g['num'])] = g['heure']
    joues = {(m['comp'], m['saison'], m['num']) for m in M}
    futurs = []
    for g in sorted(cal, key=lambda g: (g['date'], g['heure'])):
        if g['joue'] or (g['comp'], g['saison'], g['num']) in joues or not -1 <= (g['date'] - auj).days <= JOURS_AVANT:
            continue
        m = {'comp': g['comp'], 'saison': g['saison'], 'date': g['date'], 'num': g['num'], 'tour': g['tour'], 'dom': g['dom'],
             'ext': g['ext'], 'pd': 0, 'pe': 0, 'stats': None, 'futur': True, 'heure': g['heure'], 'joueurs': {}}
        rots = {}
        for code in (g['dom'], g['ext']):
            R = rotation(M, g['comp'], g['saison'], code)
            rots[code] = R
            m.setdefault('absents', {})[code] = absents_recents(M, g['comp'], g['saison'], code)
            m['joueurs'][code] = [(pid, np.zeros(EJ.NS), nom) for pid, (nom, k, n) in R.items()]
        m['rotations'] = rots
        futurs.append(m)
    tout = M + futurs
    R = EP.possessions_simulees(tout, regle_eq['demi_vie'], regle_eq['reduction'], regle_eq['poids_moyenne'], regle_eq['avantage'])
    RF = EP.possessions_simulees(tout, regle_eq['demi_vie'], regle_eq['reduction'], regle_eq['poids_moyenne'], FANTOME_TERRAIN)   # 773
    recents = {i for i, m in enumerate(tout) if m.get('futur') or (m['saison'] == saison and 0 <= (auj - m['date']).days <= JOURS_FINIS)}
    par_reglage = {}
    for s, x in regle_j.items():
        par_reglage.setdefault((x['reglage']['demi_vie'], x['reglage']['poids_minutes']), []).append(s)
    prev = {}
    for (hv, m0), stats in par_reglage.items():
        for (i, cp, sa, v, t, p, pa, pid, nom) in EJ.rejouer(tout, None, hv, m0):
            if i not in recents:
                continue
            d = prev.setdefault((i, pid), {'temoin': t})
            for s in stats:
                j = EJ.NOMS.index(s)
                d[s] = float((pa if regle_j[s]['reglage']['adversaire'] else p)[j])
    # 788 : nouveaux centres de l'étude 783 pour les (compétition, statistique) branchées ; {} = affichage actuel
    p783 = centres_783(tout, regle_j, regle_eq, brut, recents, list(prev))
    pv2, faits_v2 = centres_v2_europe(tout, R, brut, prev, regle_j)      # 916 : {} = affichage d'avant
    t1173 = tables_joueur_1173(tout, R, brut, prev, regle_j)              # 1173 : {} = tables de la compétition
    try:                                                                   # 1176 : fourchettes tirées de la loi du joueur
        import etude_fourchettes_joueur_europe as FE76
        import etude_fourchettes_joueur_nba as FJ75
        F1176 = FE76.actifs() if t1173 else {}
    except Exception:  # noqa: BLE001
        F1176 = {}
    try:                                                                   # 1191 : moins de 10 minutes jouées
        import etude_joueur_moins_10_min_europe as MM91
        A1191 = MM91.actifs() if t1173 else {}
    except Exception:  # noqa: BLE001
        A1191 = {}
    try:                                                                   # 1210 : recalage par tranche de minutes
        import etude_tranches_minutes_europe as TM10
        A1210 = TM10.actifs() if t1173 else {}
    except Exception:  # noqa: BLE001
        A1210 = {}
    SER = sans_v2(series_pour_page(bool(p783)), faits_v2)   # 791 : {comp: {stat: [a_5, a_10]}} ; 916 : sans les stats v2
    for c_, L_ in faits_v2.items():                      # 921 : les séries réapprises autour des centres et tables v2
        for s_, a_ in (series_v2_europe().get(c_) or {}).items():
            if s_ in L_:
                SER.setdefault(c_, {})[s_] = a_
    # historique de chaque joueur (toutes saisons) : face-à-face ; et matchs de la saison en cours
    hist = {}
    for m in M:
        for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
            for pid, v, nom in m['joueurs'].get(code, []):
                hist.setdefault(pid, []).append((m['date'], m['comp'], m['saison'], code, adv, 'D' if code == m['dom'] else 'E', v, nom))
    saison_de = {}
    for pid, L in hist.items():
        for x in L:
            if x[2] == saison:
                saison_de.setdefault((x[1], pid), []).append(x)
    matchs, bilan = [], {}
    QT = quarts_matchs(brut, {(m['comp'], m['saison'], m['num']) for i, m in enumerate(tout)
                              if i in recents and not m.get('futur')})          # 891
    PB_1253 = [float(EP.pente(x[0], regle_eq['pente'])) if x else None for x in R]   # 1253 : % de base de chaque match
    REG_1253 = {c: RE.reglage_retenu(c) for c in ('E', 'U')}                       # None : rien de retenu
    for i, m in enumerate(tout):
        if i not in recents:
            continue
        r = R[i]
        fini = not m.get('futur')
        bloc = {'id': f"{m['comp']}{m['saison']}_{m['num']}", 'comp': m['comp'], 'date': m['date'].isoformat(),
                'heure': m.get('heure') or heure_de.get((m['comp'], m['num']), ''), 'tour': m['tour'],
                'statut': 'termine' if fini else 'a_venir',
                'dom': {'code': m['dom'], 'nom': noms_eq.get((m['comp'], m['dom']), m['dom'])},
                'ext': {'code': m['ext'], 'nom': noms_eq.get((m['comp'], m['ext']), m['ext'])}}
        for c in ('dom', 'ext'):                                  # 854 : le nom usuel (849), pour les notifications du worker
            bloc[c]['usuel'] = nom_usuel(bloc[c]['nom'])
        bloc['debut'] = debut_utc(m['date'], bloc['heure'])
        if r:
            p = EP.pente(r[0], regle_eq['pente'])
            marge = r[1]
            if not fini:
                p0, p = p, pct_a_venir(p, m['comp'])           # 928 : EuroLeague recalée
                # 1253 (31/12/2026, Lucas : « On fait tout ») : la variante retenue par basket/etude_residu_europe.py pour la
                # compétition (EuroLeague : l'écart réelles − attendues des 10 derniers matchs, vers un retour à la normale)
                d_1253 = RE.decalage_courant(tout, PB_1253, m['comp'], m['saison'], m['dom'], m['ext'], REG_1253.get(m['comp']))
                if d_1253:
                    p = RE.RN.decaler(100 * p, d_1253) / 100.0
                if p != p0:
                    marge = marge_coherente(r[1], p0, p)       # le score attendu dans le même sens que le %
            # 1076 (18/12/2026, Lucas : « lorsqu'un % de matchs comme le 53-47, que ça ne fasse pas égalité sur le score
            # proposé ») : scores entiers jamais à égalité, dans le sens du % (basket/score_affiche.py) ; avant, chaque
            # score était arrondi seul (87,2 – 86,9 → 87 – 87)
            sc = SA.score_entier((r[2] + marge) / 2, (r[2] - marge) / 2, p)
            bloc.update({'p_dom': arrondi(100 * p), 'score_dom': float(sc[0]), 'score_ext': float(sc[1])})
            if not fini:     # 1110 (21/12/2026, Lucas : « des paliers total, écart et points de chaque équipe ») : un
                # bloc par famille, rempli seulement si l'étude 1110 l'a validé pour la compétition (sinon seuils vides)
                PAL.ajouter(bloc, m['comp'], (r[2] + marge) / 2, (r[2] - marge) / 2, p)
            if RF[i]:                                    # 773 : % du fantôme, retiré des fichiers publiés (suivi seulement)
                pf = EP.pente(RF[i][0], regle_eq['pente'])
                bloc['p_fantome'] = arrondi(100 * (pct_a_venir(pf, m['comp']) if not fini else pf), 2)   # 928 : comparable au publié
        if fini:
            bloc.update({'pd': m['pd'], 'pe': m['pe']})
            if QT.get((m['comp'], m['saison'], m['num'])):
                bloc['quarts'] = QT[(m['comp'], m['saison'], m['num'])]   # 891 : [[dom, ext]] par quart-temps
        joueurs = {}
        for cote, code, adv in (('dom', m['dom'], m['ext']), ('ext', m['ext'], m['dom'])):
            L = []
            if fini:
                presents = [(pid, nom, v) for pid, v, nom in m['joueurs'].get(code, [])]
            else:
                presents = [(pid, nom, None) for pid, (nom, k, n) in m['rotations'].get(code, {}).items()]
            for pid, nom, v in presents:
                d = prev.get((i, pid))
                if not d:
                    continue
                avant = [x for x in saison_de.get((m['comp'], pid), []) if x[0] < m['date']]
                e = {'id': f"{m['comp']}:{pid}", 'nom': nom, 's': stats_ligne(regle_j, d, [x[6] for x in avant], m['comp'], p783.get((i, pid)),
                                                                          pv2.get((i, pid)))}
                t_ = {k_: x_ for k_, x_ in (t1173.get((i, pid)) or {}).items() if not k_.startswith('_')}
                if t_:                                        # 1173 : % « au moins N » propres au joueur
                    e['t'] = t_
                    if (t1173.get((i, pid)) or {}).get('_c'):  # 1198 : les combinaisons (valeur et fourchettes)
                        e['c'] = t1173[(i, pid)]['_c']
                    for k_, (q8, q5) in (F1176.get(m['comp']) or {}).items():   # 1176 : fourchettes de la même loi
                        x_ = e['s'].get(k_)
                        if x_ and k_ in e['t']:
                            L_ = FJ75.ligne_depuis_table(x_[0], e['t'][k_], q8, q5)
                            L_[3] = x_[3]
                            e['s'][k_] = L_
                    if A1191.get(m['comp']):                  # 1191 : après les fourchettes, qui restent telles que jugées
                        MM91.corriger_joueur(A1191[m['comp']], t1173[(i, pid)].get('_v2min'), e['t'])
                    if A1210.get(m['comp']):                  # 1210 : après 1191, comme l'étude
                        TM10.corriger_joueur(A1210[m['comp']], t1173[(i, pid)].get('_v2min'), e['t'])
                if not fini and pv2.get((i, pid)):            # 921 : l'ancien centre, pour le direct (807/810 appris avec lui)
                    s0 = centres_direct(regle_j, d, faits_v2.get(m['comp']) or ())
                    if s0:
                        e['s0'] = s0
                if fini:
                    e['r'] = [arrondi(x) for x in v]
                else:
                    k, n = m['rotations'][code][pid][1:]
                    e['presence'] = [k, n]
                    try:                                          # 938 : note de performance attendue (évaluation attendue)
                        import notes_perf as NP
                        na = NP.note_attendue(m['comp'], e['s'])
                        if na:
                            e['na'] = na
                    except Exception:  # noqa: BLE001
                        pass
                    if pid in (m.get('absents') or {}).get(code, ()):
                        e['incertain'] = 1                          # 764 : absent des 2 derniers matchs de l'équipe
                    h2h = [x for x in hist.get(pid, []) if x[4] == adv and x[0] < m['date']][-H2H_N:][::-1]
                    e['h2h'] = [[x[0].isoformat(), x[5]] + [arrondi(y) for y in x[6]] for x in h2h]
                    ser = derniers_matchs(hist.get(pid, []), m['comp'], m['saison'], m['date'], SER.get(m['comp']) or ())
                    if ser:
                        e['ser'] = ser                              # 791 : ses 10 derniers matchs, statistiques retenues
                L.append(e)
            L.sort(key=lambda x: -x['s']['minutes'][0])
            joueurs[cote] = L
        bloc['joueurs'] = joueurs
        matchs.append(bloc)
    # bilan de la saison : % d'avant-match (recalculé avec les seules données d'avant chaque match)
    for m, r in zip(M, R[:len(M)]):
        if m['saison'] != saison or r is None:
            continue
        p = EP.pente(r[0], regle_eq['pente'])
        if m['date'].isoformat() >= DEPUIS_928:
            p = pct_a_venir(p, m['comp'])                # 928 : le % publié depuis le recalage
        b = bilan.setdefault(m['comp'], {'n': 0, 'ok': 0})
        b['n'] += 1
        b['ok'] += (p >= 0.5) == (m['pd'] > m['pe'])
    # équipes de la saison
    equipes = {}
    for m in M:
        if m['saison'] != saison:
            continue
        for code, pf, pc in ((m['dom'], m['pd'], m['pe']), (m['ext'], m['pe'], m['pd'])):
            if m.get('futur'):
                continue
            e = equipes.setdefault(f"{m['comp']}:{code}", {'nom': noms_eq.get((m['comp'], code), code), 'v': 0, 'd': 0, 'pour': 0, 'contre': 0, 'n': 0,
                                                           'vd': [0, 0], 've': [0, 0], 'der': []})
            e['n'] += 1
            e['v' if pf > pc else 'd'] += 1
            e['pour'] += pf
            e['contre'] += pc
            dom = code == m['dom']                                  # 791 : fiche club (domicile / extérieur, 5 derniers)
            e['vd' if dom else 've'][0 if pf > pc else 1] += 1
            e['der'].append([m['date'].isoformat(), m['ext'] if dom else m['dom'], 'D' if dom else 'E', pf, pc])
    for e in equipes.values():
        e['pour'], e['contre'] = arrondi(e['pour'] / e['n']), arrondi(e['contre'] / e['n'])
        serie = 0                                                   # 836 : série en cours (+ victoires, − défaites)
        for g in reversed(e['der']):
            gv = g[3] > g[4]
            if serie == 0 or (serie > 0) == gv:
                serie += 1 if gv else -1
            else:
                break
        e['serie'] = serie
        e['der'] = e['der'][-5:][::-1]
    try:                                                            # 835-836 : les stats de chaque club
        LIEU = {}
        SC, DUELS = stats_clubs(brut, saison, lieu=LIEU)
    except Exception as x:  # noqa: BLE001 — un fichier abîmé ne doit pas casser les prévisions
        print('835 : stats des clubs indisponibles :', x)
        SC, DUELS, LIEU = {}, {}, {}
    for k, e in equipes.items():
        c = SC.get(k)
        if c:
            e['qt'] = c['qt']
            e['qt_lieu'] = c['lieu']                                     # 858
            for cle in ('qm', 'qm_n', 'serres', 'remontee', 'perdu'):
                if c.get(cle) is not None:
                    e[cle] = c[cle]
    for b_ in matchs:                                               # 836 : les deux clubs face à face, sur la fiche du match
        try:
            ff = face_a_face(DUELS, b_['comp'], b_['dom']['code'], b_['ext']['code'], avant=str(b_.get('date') or '')[:10] or None)
        except (KeyError, TypeError):
            ff = None
        if ff:
            b_['ff'] = ff
    # classements : la dernière phase de groupes de la saison, groupe par groupe
    classements = {}
    if groupes_:
        cle_de, taille, _ = groupes_
        par_g = {}
        for m in M:
            g = cle_de.get((m['comp'] + str(m['saison']), m['num']))
            if m['saison'] != saison or not g or taille.get(g, 2) <= 2:
                continue
            for code, pf, pc in ((m['dom'], m['pd'], m['pe']), (m['ext'], m['pe'], m['pd'])):
                x = par_g.setdefault(g, {}).setdefault(code, [0, 0, 0])
                x[0 if pf > pc else 1] += 1
                x[2] += pf - pc
        for g, T in par_g.items():
            comp = g[0][0]
            lignes = sorted(([c, v, d, diff] for c, (v, d, diff) in T.items()), key=lambda x: (-x[1], -x[3]))
            classements.setdefault(comp, []).append({'phase': g[1], 'groupe': g[2], 'lignes': lignes})
        enjeux_venir(matchs, par_g, saison)                # 791 : qualifié / éliminé / match à élimination (descriptif)
    try:                                                   # 872 : projection, enjeux, classement de l'algo, stats avancées
        P872 = saison_872(M, saison, groupes_, regle_eq, auj, matchs)
    except Exception as x:  # noqa: BLE001 — sans projection plutôt que rien
        print('872 : projection indisponible :', type(x).__name__, x, flush=True)
        P872 = {}
    for k, v in (P872.get('avancees') or {}).items():
        if k in equipes:
            equipes[k]['av'] = v
    # joueurs de la saison : tous leurs matchs (40 derniers)
    joueurs = {}
    PRO = profils_joueurs(M, saison)                     # 785
    for (comp, pid), L in saison_de.items():
        joueurs[f'{comp}:{pid}'] = {'nom': L[-1][7], 'comp': comp, 'equipe': L[-1][3], 'equipe_nom': noms_eq.get((comp, L[-1][3]), L[-1][3]),
                                    'jeux': [[x[0].isoformat(), x[4], x[5]] + [arrondi(y) for y in x[6]] for x in L[-JEUX_N:][::-1]]}
        if (comp, pid) in PRO:
            joueurs[f'{comp}:{pid}']['profil'] = PRO[(comp, pid)]
    global _LIEU_LIGUE
    _LIEU_LIGUE = LIEU                                              # 858 : lu par reperes_contexte (repère par lieu)
    return {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'saison': saison,
            'stats': [{'cle': s, 'libelle': LIBELLES[s], 'retenue': bool(regle_j[s].get('retenu'))} for s in EJ.NOMS],
            'matchs': matchs, 'equipes': equipes, 'classements': classements, 'bilan': bilan, 'joueurs': joueurs,
            'questions': questions_calibrees(), 'questions2': questions_calibrees_764(),
            'questions_comp': questions_v2(questions_par_competition() if p783 else {}, faits_v2),   # 788 ; 916 : tables v2
            'questions_bloquees': {c: [s for s in L if not (regle_v2_europe()[c]['stats'][s].get('table'))] for c, L in faits_v2.items()
                                   if any(not regle_v2_europe()[c]['stats'][s].get('table') for s in L)},   # 916 : jamais une table d'un autre centre
            'series': SER,                                # 791 : correction du % « au moins N » par la série récente
            **dict(zip(('direct_ok', 'direct_corr', 'direct_fenetre'), direct_807(bool(p783)))),   # 807 : « au moins N » en direct vérifié
            'direct_810': direct_810(bool(p783)),         # 810 ; 921 : pour les stats v2, le direct part de l'ancien centre (j['s0'])
            'projection': P872.get('projection') or {}, 'force': P872.get('force') or {},   # 872
            'fiabilite': fiabilite(), 'reperes': reperes_contexte(statuts_clubs(M, saison))}   # 786


def main(argv):
    brut = argv[1] if len(argv) > 1 else os.path.join(ICI, 'brut')
    locale = argv[2] if len(argv) > 2 else ''
    auj = dt.datetime.now(dt.timezone.utc).date()
    t0 = time.time()
    M = EJ.charger_joueurs(brut)
    cal = calendrier(CO.saison_en_cours(auj))
    eq, J = regles()
    try:
        import etude_enjeu as EE
        gr = EE.groupes(brut)
    except Exception as x:  # noqa: BLE001 — sans classement plutôt que rien
        print('Classements indisponibles :', type(x).__name__, flush=True)
        gr = None
    doc = construire(M, cal, auj, eq, J, gr, brut)
    try:   # 1073 (18/12/2026, Lucas : « le résultat et les stats des joueurs après chaque match ») : la feuille complète
        import feuille_match as FM                                # des matchs terminés (cinq de départ, +/−, joueurs sans
        print('Feuilles complètes (1073) :', FM.completer_europe(doc.get('matchs'), brut), 'matchs', flush=True)   # projection, n'a pas joué)
    except Exception as x:  # noqa: BLE001 — jamais bloquant : la fiche garde l'affichage d'avant
        print('Feuilles complètes (1073) indisponibles :', type(x).__name__, flush=True)
    try:                                                          # 935 : défense par poste, postes, notes de performance
        import defense_postes as DP
        saison_ = doc.get('saison')
        MS = [{'comp': m['comp'], 'dom': m['dom'], 'ext': m['ext'],
               'J': {c: [(f"{m['comp']}:{pid}", [float(x) for x in v]) for pid, v, _ in L] for c, L in (m.get('joueurs') or {}).items()}}
              for m in M if m.get('saison') == saison_ and not m.get('futur') and m.get('joueurs')]   # toute la saison jouée
        DP.enrichir(doc, DP.poste_lecteur(os.path.join(brut, 'postes_europe.json'), CO.code_poste), ('E', 'U'), MS)
    except Exception as x:  # noqa: BLE001
        print('935 : défense par poste indisponible :', type(x).__name__, flush=True)
    ZA_1110 = {}                                                  # 1110 : ce que chaque équipe tire par zone (onglet Équipes, Plus)
    try:                                                          # 936 : zones de tir (positions des tirs de l'EuroLeague)
        import zones_tir as ZT
        saison_ = doc.get('saison')
        par_num = {(m['comp'], str(m['num'])): (m['dom'], m['ext']) for m in M if m.get('saison') == saison_ and not m.get('futur')}
        for c in ('E', 'U'):
            norm = {CO.code_poste(k.split(':', 1)[1]): k for k in (doc.get('joueurs') or {}) if k.startswith(c + ':')}
            tirs, nm = ZT.depuis_europe(brut, c, saison_, lambda g, c=c: par_num.get((c, str(g))))
            if tirs:
                b = ZT.enrichir(doc, c, tirs, nm, lambda p, norm=norm: norm.get(CO.code_poste(p)))
                try:                                              # 1110 : jamais bloquant pour les zones des joueurs
                    import fiche_equipes as FE_
                    ZA_1110[c] = FE_.zones_attaque(c, tirs, nm, b)
                except Exception as x_:  # noqa: BLE001
                    print('1110 : zones des équipes indisponibles :', type(x_).__name__, flush=True)
                print(f"936 : zones de tir {c} : {len(tirs)} tirs, vérification {b['verif']}", flush=True)
    except Exception as x:  # noqa: BLE001
        print('936 : zones de tir indisponibles :', type(x).__name__, flush=True)
    try:                                                          # 937 : équipe type de la semaine écoulée
        import defense_postes as DP
        import equipe_type as ET
        PARIS_ = __import__('zoneinfo').ZoneInfo('Europe/Paris')
        auj_p = dt.datetime.now(PARIS_).date()
        lim = auj_p - dt.timedelta(days=16)
        LG = [(m['comp'], m['date'], f"{m['comp']}:{pid}", nom, c, [float(x) for x in v]) for m in M
              if not m.get('futur') and m.get('joueurs') and m['date'] >= lim for c, L in m['joueurs'].items() for pid, v, nom in L]
        ET.enrichir(doc, LG, auj_p, DP.poste_lecteur(os.path.join(brut, 'postes_europe.json'), CO.code_poste), ('E', 'U'))
    except Exception as x:  # noqa: BLE001
        print('937 : équipe type indisponible :', type(x).__name__, flush=True)
    # 1110 (21/12/2026, Lucas : « fais le maximum pour avoir toutes les informations possibles et inimaginables. Que tout
    # soit clair et limpide. ») : l'onglet « Équipes » de la fiche d'un match (basket/fiche_equipes.py). Partie GRATUITE
    # dans le document (bilan, forme 5/10/20, domicile/extérieur, rangs, face-à-face, joueurs clés) ; partie Plus dans la
    # fiche (plus bas : avec/sans, face à ce niveau, profils, zones, fréquences). Descriptif : le % ne change pas.
    G_1110 = None
    try:
        import fiche_equipes as FE
        import projection as PJ_1110
        G_1110 = FE.matchs_europe(M, PJ_1110.poss, PJ_1110.minutes_match)
        print('1110 : onglet Équipes :', FE.enrichir_libre(doc, G_1110, ('E', 'U')), 'équipes', flush=True)
    except Exception as x:  # noqa: BLE001 — sans onglet enrichi plutôt que rien
        print('1110 : onglet Équipes indisponible :', type(x).__name__, flush=True)
    maintenant = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    r2 = None
    if os.environ.get('R2_ACCESS_KEY_ID'):
        import r2_io
        r2 = r2_io.client(quiet=True)
    try:
        suivi = json.loads((r2.get(CLE_SUIVI) if r2 else None) or b'{}')
    except ValueError:
        suivi = {}
    suivi = suivre(doc, suivi, maintenant)
    try:                                                   # 873 : la projection de la veille (qui gagne ou perd des chances)
        import projection as PJ
        doc['projection_veille'] = PJ.memoriser(suivi, doc.get('projection'), maintenant[:10])
    except Exception as x:  # noqa: BLE001
        print('873 : veille de la projection indisponible :', type(x).__name__, flush=True)
    offerts = offerts_stables(doc, suivi, maintenant)
    for m in doc['matchs']:
        if m['id'] in offerts:
            m['offert'] = True
    libre = version_libre(doc, offerts, maintenant)
    compte = version_compte(doc, offerts, maintenant)          # 846
    fiche = fiche_libre = None
    try:   # 1067 (17/12/2026, Lucas : « que la fiche joueur basket dépasse celle d'un concurrent ») : occasions de rebond,
        # face-à-face depuis 2007-08, profil de l'adversaire, saison précédente — fichier à part, chargé à la demande
        import fiche_plus as FPL
        import projection as PJ_
        fiche = FPL.fiche_europe(M, doc, brut, EJ.NOMS, arrondi, PJ_.poss, PJ_.minutes_match, journal=lambda t: print(t, flush=True))
        fiche_libre = FPL.version_libre(fiche, FPL.joueurs_ouverts(libre))
    except Exception as x:  # noqa: BLE001 — sans fiche enrichie plutôt que rien
        print('1067 : fiche joueur indisponible :', type(x).__name__, flush=True)
        fiche = fiche_libre = None
    try:   # 1110 : la partie Plus de l'onglet Équipes (complète dans la fiche ; version libre : matchs ouverts seulement)
        if G_1110 is not None:
            import fiche_equipes as FE
            PRO_1110 = {c: FE.profils_saison(G_1110, c, doc.get('saison')) for c in ('E', 'U')}
            eqm_ = FE.plus(doc, G_1110, ('E', 'U'), zones_att=ZA_1110, profils_par_comp=PRO_1110)
            fiche, fiche_libre = FE.attacher(fiche, fiche_libre, eqm_, libre)
            print(f"1110 : onglet Équipes (Plus) : {len(eqm_)} matchs, {len(json.dumps(eqm_, separators=(',', ':'))) // 1024} Ko", flush=True)
    except Exception as x:  # noqa: BLE001
        print('1110 : onglet Équipes (Plus) indisponible :', type(x).__name__, flush=True)
    print('Fantôme « terrain par compétition » :', suivi.get('_fantome_terrain') or 'aucun match jugé encore', flush=True)
    print('Offerts :', ', '.join(offerts) or 'aucun', '· bilan depuis le lancement :',
          {k: v for k, v in doc['bilan_direct'].items() if k != 'depuis'}, flush=True)
    data = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    print(f"{len(doc['matchs'])} matchs (à venir et terminés), {len(doc['joueurs'])} joueurs · "
          f"{len(data) // 1024} Ko · {time.time() - t0:.0f} s", flush=True)
    import alleger as AL                                              # 942 : l'historique des joueurs à part
    plus, jeux = AL.sans_jeux(doc)
    libre, _ = AL.sans_jeux(libre)
    compte, _ = AL.sans_jeux(compte)
    if locale:
        with open(locale, 'wb') as f:
            f.write(data)
        for suff, x in (('_plus.json', plus), ('_jeux.json', jeux)):
            with open(re.sub(r'(\.json)?$', suff, locale, count=1), 'w', encoding='utf-8') as f:
                json.dump(x, f, ensure_ascii=False, separators=(',', ':'))
        with open(re.sub(r'(\.json)?$', '_libre.json', locale, count=1), 'w', encoding='utf-8') as f:
            json.dump(libre, f, ensure_ascii=False, separators=(',', ':'))
        with open(re.sub(r'(\.json)?$', '_compte.json', locale, count=1), 'w', encoding='utf-8') as f:
            json.dump(compte, f, ensure_ascii=False, separators=(',', ':'))
        for suff, x in (('_fiche.json', fiche), ('_fiche_libre.json', fiche_libre)):   # 1067
            if x is not None:
                with open(re.sub(r'(\.json)?$', suff, locale, count=1), 'w', encoding='utf-8') as f:
                    json.dump(x, f, ensure_ascii=False, separators=(',', ':'))
    if r2:
        T = 'application/json; charset=utf-8'
        r2.put(CLE_SUIVI, json.dumps(suivi, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), content_type=T)
        r2.put(CLE_R2, data, content_type=T)
        r2.put(CLE_LIBRE, json.dumps(libre, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), content_type=T)
        r2.put(CLE_COMPTE, json.dumps(compte, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), content_type=T)   # 846
        r2.put(CLE_PLUS, json.dumps(plus, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), content_type=T)       # 942
        r2.put(CLE_JEUX, json.dumps(jeux, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), content_type=T)       # 942
        if fiche is not None:                                                                                            # 1067
            r2.put(CLE_FICHE, json.dumps(fiche, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), content_type=T)
            r2.put(CLE_FICHE_LIBRE, json.dumps(fiche_libre, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), content_type=T)
        import arena_basket                      # 767 : le petit fichier lu par l'Arena (arena/basket.json, jamais public)
        arena_basket.envoyer(r2, doc, suivi, offerts, maintenant)
        print('Envoyé au coffre : complet (accès Plus), version libre, suivi.', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
