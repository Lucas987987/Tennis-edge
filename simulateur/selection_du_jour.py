#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
selection_du_jour.py — LA SÉLECTION PRIVÉE DE L'ALGO (30/11/2026, paquet 589, Lucas : « la meilleure sélection des 3 matchs
en victoire seule, 3 avec les aces, 3 avec le nombre de jeux, et un combiné parfait […] l'idée est de faire une cote de 2
fiable […] utilisons toute la puissance du projet »).

PRIVÉ : Telegram privé (TELEGRAM_CHAT_ID) et coffre R2 (prive/selection/) seulement — jamais le dépôt. 01/12/2026 (paquet
599, Lucas : « la section confiance du jour sur le site privé de l'algo ») : la même sélection est aussi rangée dans
site/algo/selection_admin.json, que le worker ne sert qu'à l'administrateur (/selection.json) ; tous les textes y sont
écrits ici, la page publique n'en contient aucun.
L'algo ne change pas : ses % restent indépendants des cotes ; Pinnacle sert ici de garde-fou de SÉLECTION.

Chaque pari est noté par sa RÉUSSITE MESURÉE, pas par le % brut : la part de réussite de nos pronostics passés du même
type, du même circuit, annoncés dans la même tranche de 5 points (au moins 100 cas ; sinon tous circuits ; sinon écarté).
  VICTOIRE : favori de l'algo, fiabilité non « fragile », les deux joueurs connus par au moins 30 matchs ; Pinnacle doit
    avoir le MÊME favori et ne pas s'écarter de plus de 8 points (leçon des désaccords : quand ils divergent, Pinnacle a
    raison plus souvent) ; cote Pinnacle de ce joueur entre 1,50 et 2,00. Classement : moyenne de la réussite mesurée de
    l'algo et de la probabilité Pinnacle sans marge.
  NOMBRE DE JEUX : « plus de » ou « moins de » X,5 jeux (lignes de l'algo, distribution exacte des scores), réussite
    mesurée sur le journal figé des lignes (simulateur/journal_pronostics/lignes_algo_v1.jsonl) ; cote juste 1,50–2,00.
  ACES : « plus de » ou « moins de » X,5 aces dans le match, réussite mesurée sur les fiches figées passées et les aces
    réels ; cote juste 1,50–2,00. 03/12/2026 (paquet 648, Lucas : « il faut mettre à jour la sélection privée ») : le %
    est la part des 20 000 simulations au-dessus de la ligne (stats_plus, compté comme les jeux) ; la loi binomiale
    négative (feuille prévue et fourchette 8 sur 10) ne sert plus que pour un match ou une fiche passée qui ne l'a pas.
  COMBINÉ : deux ou trois paris de matchs différents, chacun à au moins 70 % de réussite mesurée, dont le produit donne
    la cote juste la plus proche de 2,00 (entre 1,85 et 2,30) ; à écart égal, le moins de paris.
VARIANTE « ALGO SOUS PINNACLE » (01/12/2026, paquet 606, Lucas : « oui, ajoute en privé ») — RÈGLE FIGÉE AVANT TOUT
  RÉSULTAT : parmi les candidats VICTOIRE (mêmes filtres, même classement), seulement ceux où le % de l'algo pour son
  favori est INFÉRIEUR OU ÉGAL à la probabilité Pinnacle sans marge, 3 au plus. Suivie À PART (rubrique « variante »),
  jugée seulement sur les sélections figées à partir du 02/12/2026, CLV comme seule validation, rien avant 30 paris.
  Origine : rejeu du 01/12 (60 paris, ±20 points) — ce n'est qu'une piste, pas une preuve.
01/12/2026 (paquet 609) : L'ÉTUDE A TRANCHÉ (etude_algo_sous_pinnacle.py, règle écrite avant : ATP et WTA, 2022–2023 et
  2024 →, 650 à 815 paris par case, les 4 cases passent) — quand l'algo donne à son favori PLUS que Pinnacle sans marge,
  la réussite réelle colle à Pinnacle et ces paris rendent moins. La rubrique VICTOIRE (et les jambes Victoire du combiné)
  ne garde donc plus que les cas où le % de l'algo est INFÉRIEUR OU ÉGAL à Pinnacle. La variante 606 devient la règle :
  elle n'est plus produite à part (ses sélections figées restent jugées).
Un pari par match et par rubrique, les matchs du jour (heure de Paris) pas encore commencés, ATP, WTA et Challenger.

SUIVI : la sélection du jour est FIGÉE dans le coffre au premier envoi (prive/selection/AAAA-MM-JJ.json, jamais réécrite).
Chaque envoi rappelle le bilan des sélections figées : paris jugés, réussite contre réussite annoncée et, pour la victoire,
la CLV (cote prise contre la dernière cote Pinnacle d'avant-match). Rien n'est conclu avant 30 paris jugés.
Usage : python simulateur/selection_du_jour.py . [--telegram] [--forcer]
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import re          # 1055 (17/12/2026, Lucas : « une image […] sans le % de réussite ») : contrôle des textes
import sys
import unicodedata  # 1056 (17/12/2026, Lucas : « On doit garder toutes les informations […] ») : noms des matchs
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
PARIS = ZoneInfo('Europe/Paris')
CIRCUITS = ('ATP', 'WTA', 'CH')
BANDE = (1.50, 2.00)
N_CAL, PEU_DE_MATCHS, ECART_PIN = 100, 30, 0.08
JAMBE_MIN, COMBINE = 0.70, (1.85, 2.30)
HEURE_MIN = 8
N_CONCLURE = 30
PREFIXE = 'prive/selection/'


def _utc(s):
    d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def dans_bande(p):
    return p > 0 and BANDE[0] <= 1 / p <= BANDE[1]


# ------------------------------------------------------------------ réussite mesurée (calibration par tranches)
class Reussite:
    """{(rubrique, circuit | 'TOUS', tranche de 5 points): [n, somme annoncée, réussis]}."""

    def __init__(self):
        self.t = collections.defaultdict(lambda: [0, 0.0, 0])

    def ajouter(self, rub, circuit, p, y):
        b = min(int(p * 20), 19)
        for c in (circuit, 'TOUS'):
            x = self.t[(rub, c, b)]
            x[0] += 1
            x[1] += p
            x[2] += int(y)

    def mesuree(self, rub, circuit, p):
        """(réussite mesurée, n) de la tranche, ou None si moins de N_CAL cas (circuit, puis tous circuits)."""
        b = min(int(p * 20), 19)
        for c in (circuit, 'TOUS'):
            n, _, r = self.t.get((rub, c, b), (0, 0, 0))
            if n >= N_CAL:
                return r / n, n
        return None


def sets_du_score(score):
    out = []
    for s in str(score or '').split():
        try:
            a, b = s.split('(')[0].split('-')
            out.append((int(a), int(b)))
        except ValueError:
            continue
    return out


def apprendre(racine, resultats):
    R = Reussite()
    reels = {}
    for m in (resultats or {}).get('matchs') or []:
        r = m.get('reel') or {}
        if r.get('gagnant') not in ('home', 'away') or r.get('interrompu') or m.get('circuit') not in CIRCUITS:
            continue
        reels[m['uid']] = (m, r)
        p = m.get('p_affiche')
        if isinstance(p, (int, float)) and p != 0.5:
            pf = max(p, 1 - p)
            R.ajouter('victoire', m['circuit'], pf, r['gagnant'] == ('home' if p > 0.5 else 'away'))
    try:                                                    # lignes figées avant le match
        with open(os.path.join(racine, 'simulateur', 'journal_pronostics', 'lignes_algo_v1.jsonl'), encoding='utf-8') as f:
            for l in f:
                try:
                    j = json.loads(l)
                except ValueError:
                    continue
                x = reels.get(j.get('uid'))
                if not x:
                    continue
                jeux = sum(a + b for a, b in sets_du_score(x[1].get('score')))
                if not jeux:
                    continue
                for k, p in (j.get('lignes') or {}).items():
                    if k.startswith('total_plus_') and isinstance(p, (int, float)):
                        y = jeux > float(k[len('total_plus_'):])
                        R.ajouter('jeux', x[0]['circuit'], p, y)
                        R.ajouter('jeux', x[0]['circuit'], 1 - p, not y)
    except OSError:
        pass
    for chemin in sorted(glob.glob(os.path.join(racine, 'simulateur', 'journal_pronostics', 'fiches', '*.json.gz'))):
        try:
            with gzip.open(chemin, 'rt', encoding='utf-8') as f:
                fiches = json.load(f)
        except (OSError, ValueError, EOFError):
            continue
        for uid, fi in fiches.items():
            x = reels.get(uid)
            fe = (x[1].get('feuille') if x else None) or []
            d = (fi or {}).get('dernier') or {}
            if len(fe) != 2 or not all(isinstance((v or {}).get('aces'), (int, float)) for v in fe):
                continue
            loi = loi_aces(d.get('feuille'), d.get('fourchette'))
            if not loi:
                continue
            reel = fe[0]['aces'] + fe[1]['aces']
            for L in lignes_aces(loi[0]):
                p = p_aces(d.get('aces_plus'), loi, L)                   # 648 : compté dans les simulations si figé
                R.ajouter('aces', x[0]['circuit'], p, reel > L)
                R.ajouter('aces', x[0]['circuit'], 1 - p, reel < L)
    return R


# ------------------------------------------------------------------ aces : loi du total du match
def loi_aces(feuille, fourchette):
    """(moyenne, variance) du total d'aces du match depuis la feuille prévue et la fourchette 8 sur 10, ou None."""
    try:
        mu, var = 0.0, 0.0
        for i in (0, 1):
            m = float(feuille[i]['aces'])
            lo, hi = fourchette[i]['aces']
            s = (float(hi) - float(lo)) / 2.563
            mu += m
            var += max(m * 1.1, s * s)
        return (mu, max(var, mu * 1.1 + 1e-6)) if mu > 0 else None
    except (TypeError, KeyError, IndexError, ValueError):
        return None


def p_plus(loi, L):
    """P(total > L) — binomiale négative de même moyenne et variance."""
    mu, var = loi
    r = mu * mu / (var - mu)
    q = r / (r + mu)
    cdf, k = 0.0, 0
    while k <= int(math.floor(L)):
        cdf += math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1) + r * math.log(q) + k * math.log(1 - q))
        k += 1
    return min(max(1 - cdf, 1e-6), 1 - 1e-6)


def p_aces(survie, loi, L):
    """648 — P(total d'aces > L) : la part des simulations (survie[n] = P(total > n), vitrine.stats_plus) si on l'a,
    sinon la binomiale négative. L = X,5 : P(total > X,5) = P(total > X) = survie[X]."""
    if isinstance(survie, list) and survie:
        n = int(math.floor(L))
        p = 1.0 if n < 0 else (survie[n] if n < len(survie) else 0.0)
        return min(max(float(p), 1e-6), 1 - 1e-6)
    return p_plus(loi, L)


def lignes_aces(mu):
    base = math.floor(mu)
    return [base + d + 0.5 for d in (-3, -2, -1, 0, 1, 2) if base + d + 0.5 > 0]


# ------------------------------------------------------------------ Pinnacle (garde-fou de sélection)
def index_pinnacle(closing):
    """{(jour, clé A, clé B) triées: (clé home, dernière cote home, dernière cote away)}."""
    import elo as E
    out = {}
    for v in (closing or {}).values():
        h = (v or {}).get('history') or []
        if not h or not v.get('home') or not v.get('away'):
            continue
        try:
            ch, ca = float(h[-1]['home']), float(h[-1]['away'])
        except (KeyError, TypeError, ValueError):
            continue
        if ch <= 1 or ca <= 1:
            continue
        a, b = E.cle(v['home']), E.cle(v['away'])
        out[(str(v.get('commence_time') or v.get('date') or '')[:10], *sorted((a, b)))] = (a, ch, ca)
    return out


def cotes_pinnacle(m, idx):
    """(cote home, cote away) du dernier relevé Pinnacle du match, ou None."""
    import elo as E
    h, a = E.cle(m['home']), E.cle(m['away'])
    try:
        j = _utc(m.get('debut_utc') or m.get('debut')).date()
    except ValueError:
        return None
    for jour in (j, j - dt.timedelta(days=1), j + dt.timedelta(days=1)):
        x = idx.get((jour.isoformat(), *sorted((h, a))))
        if x:
            return (x[1], x[2]) if x[0] == h else (x[2], x[1])
    return None


def sans_marge(ch, ca):
    a, b = 1 / ch, 1 / ca
    return a / (a + b)


# ------------------------------------------------------------------ candidats
def matchs_du_jour(doc, maintenant, documentation=None):
    jour = maintenant.astimezone(PARIS).date()
    out = []
    for m in (doc or {}).get('matchs') or []:
        if m.get('circuit') not in CIRCUITS or m.get('verrou') or not isinstance(m.get('p_home'), (int, float)):
            continue
        try:
            debut = _utc(m.get('debut_utc') or m.get('debut'))
        except ValueError:
            continue
        if debut.astimezone(PARIS).date() != jour or debut <= maintenant:
            continue
        if ((m.get('fiabilite') or {}).get('niveau')) == 'fragile':
            continue
        mj = (documentation or {}).get(m['uid'])
        if mj and min(mj) < PEU_DE_MATCHS:
            continue
        out.append(m)
    return out


def _base(m, rub, pari, p_algo, mes, n):
    return {'rubrique': rub, 'uid': m['uid'], 'debut': m.get('debut_utc') or m.get('debut'), 'circuit': m['circuit'],
            'tournoi': m.get('tournoi'), 'home': m['home'], 'away': m['away'], 'pari': pari,
            'p_algo': round(p_algo, 4), 'reussite': round(mes, 4), 'n_reussite': n, 'cote_juste': round(1 / mes, 2)}


def candidats_victoire(M, R, idx, bande=True, compte=None):
    """644 (Lucas : « je ne la vois pas ») : `compte` reçoit, filtre par filtre, combien de matchs ont été écartés."""
    out = []
    k = compte if compte is not None else {}
    k['matchs'] = len(M)
    ecarte = lambda raison: k.__setitem__(raison, k.get(raison, 0) + 1)  # noqa: E731
    for m in M:
        p = m['p_home']
        cote, pf = ('home', p) if p >= 0.5 else ('away', 1 - p)
        mes = R.mesuree('victoire', m['circuit'], pf)
        px = cotes_pinnacle(m, idx)
        if not mes:
            ecarte('sans_reussite')
            continue
        if not px:
            ecarte('sans_cote')
            continue
        q = sans_marge(*px)
        q = q if cote == 'home' else 1 - q
        prix = px[0] if cote == 'home' else px[1]
        if q < 0.5 or abs(mes[0] - q) > ECART_PIN:
            ecarte('desaccord')
            continue
        if pf > q:                                             # 609 : l'algo au-dessus de Pinnacle → écarté (étude 607)
            ecarte('algo_dessus')
            continue
        if bande and not BANDE[0] <= prix <= BANDE[1]:
            ecarte('hors_bande')
            continue
        x = _base(m, 'victoire', f"{m[cote]} gagne", pf, mes[0], mes[1])
        x.update({'p_pinnacle': round(q, 4), 'cote_pinnacle': prix, 'score': round((mes[0] + q) / 2, 4)})
        out.append(x)
    return sorted(out, key=lambda x: -x['score'])


def candidats_jeux(M, R, filtre=dans_bande):
    out = []
    for m in M:
        lig = m.get('lignes_algo') or {}
        best = None
        for k, p in lig.items():
            if not k.startswith('total_plus_') or not isinstance(p, (int, float)):
                continue
            L = k[len('total_plus_'):]
            for sens, pp in (('plus', p), ('moins', 1 - p)):
                mes = R.mesuree('jeux', m['circuit'], pp)
                if mes and filtre(mes[0]) and (not best or mes[0] > best['reussite']):
                    best = _base(m, 'jeux', f"{sens} de {L.replace('.', ',')} jeux", pp, mes[0], mes[1])
        if best:
            best['score'] = best['reussite']
            out.append(best)
    return sorted(out, key=lambda x: -x['score'])


def candidats_aces(M, R, filtre=dans_bande):
    out = []
    for m in M:
        loi = loi_aces(m.get('feuille_prevue'), m.get('feuille_fourchette'))
        if not loi:
            continue
        best = None
        sv = ((m.get('stats_plus') or {}).get('aces') or {}).get('match')     # 648 : compté dans les simulations
        for L in lignes_aces(loi[0]):
            p = p_aces(sv, loi, L)
            for sens, pp in (('plus', p), ('moins', 1 - p)):
                mes = R.mesuree('aces', m['circuit'], pp)
                if mes and filtre(mes[0]) and (not best or mes[0] > best['reussite']):
                    best = _base(m, 'aces', f"{sens} de {str(L).replace('.', ',')} aces dans le match", pp, mes[0], mes[1])
        if best:
            best['score'] = best['reussite']
            best['aces_prevus'] = round(loi[0], 1)
            best['source_aces'] = 'simulations' if isinstance(sv, list) and sv else 'loi'   # 648
            out.append(best)
    return sorted(out, key=lambda x: -x['score'])


def combine(M, R, idx):
    """Deux ou trois paris de matchs différents (≥ 70 % mesurés chacun) : cote juste combinée la plus proche de 2,00."""
    import itertools
    fort = lambda p: p >= JAMBE_MIN  # noqa: E731
    J = ([x for x in candidats_victoire(M, R, idx, bande=False) if x['score'] >= JAMBE_MIN]
         + candidats_jeux(M, R, fort) + candidats_aces(M, R, fort))
    J = sorted(J, key=lambda x: -x['score'])[:30]
    best = None
    for k in (2, 3):
        for jambes in itertools.combinations(J, k):
            if len({x['uid'] for x in jambes}) < k:
                continue
            p = math.prod(x['score'] for x in jambes)
            cote = 1 / p
            if not COMBINE[0] <= cote <= COMBINE[1]:
                continue
            cle = (round(abs(cote - 2), 3), k, -p)
            if not best or cle < best[0]:
                best = (cle, {'jambes': list(jambes), 'reussite': round(p, 4), 'cote_juste': round(cote, 2)})
    return best[1] if best else None


def selectionner(doc, R, closing, maintenant, documentation=None):
    M = matchs_du_jour(doc, maintenant, documentation)
    idx = index_pinnacle(closing)
    fv = {}
    v = candidats_victoire(M, R, idx, compte=fv)[:3]
    return {'jour': maintenant.astimezone(PARIS).date().isoformat(), 'genere_le': maintenant.isoformat(timespec='seconds'),
            'matchs_eligibles': len(M), 'filtres_victoire': fv,                      # 644 : pourquoi la rubrique est vide
            'victoire': v, 'jeux': candidats_jeux(M, R)[:3],
            'aces': candidats_aces(M, R)[:3], 'combine': combine(M, R, idx)}   # 609 : plus de variante à part


def variante(M, R, idx):
    """606 : candidats Victoire où le % de l'algo est sous la probabilité Pinnacle sans marge (ou égal), 3 au plus."""
    out = []
    for x in candidats_victoire(M, R, idx):
        if x['p_algo'] <= x['p_pinnacle']:
            out.append({**x, 'rubrique': 'variante'})
        if len(out) >= 3:
            break
    return out


# ------------------------------------------------------------------ suivi des sélections figées
def juger(sel, resultats, closing):
    """[{rubrique, gagne, reussite annoncée, clv}] des paris de la sélection dont le match est jugé."""
    reels = {m['uid']: m for m in (resultats or {}).get('matchs') or []}
    idx = index_pinnacle(closing)
    out = []

    def un(x):
        m = reels.get(x['uid'])
        r = (m or {}).get('reel') or {}
        if r.get('gagnant') not in ('home', 'away') or r.get('interrompu'):
            return None
        y = None
        if x['rubrique'] in ('victoire', 'variante'):
            y = r['gagnant'] == ('home' if x['pari'].startswith(x['home']) else 'away')
        elif x['rubrique'] == 'jeux':
            jeux = sum(a + b for a, b in sets_du_score(r.get('score')))
            L = float(x['pari'].split(' de ')[1].split(' ')[0].replace(',', '.'))
            y = jeux > L if x['pari'].startswith('plus') else jeux < L
        elif x['rubrique'] == 'aces':
            fe = r.get('feuille') or []
            if len(fe) != 2 or not all(isinstance((v or {}).get('aces'), (int, float)) for v in fe):
                return None
            t = fe[0]['aces'] + fe[1]['aces']
            L = float(x['pari'].split(' de ')[1].split(' ')[0].replace(',', '.'))
            y = t > L if x['pari'].startswith('plus') else t < L
        out_ = {'rubrique': x['rubrique'], 'gagne': bool(y), 'annonce': x['reussite'], 'uid': x['uid'], 'pari': x['pari']}
        if x['rubrique'] in ('victoire', 'variante') and x.get('cote_pinnacle'):
            px = cotes_pinnacle(m, idx)
            if px:
                fin = px[0] if x['pari'].startswith(x['home']) else px[1]
                out_['clv'] = round(x['cote_pinnacle'] / fin - 1, 4)
        return out_

    for rub in ('victoire', 'jeux', 'aces', 'variante'):
        for x in sel.get(rub) or []:
            j = un(x)
            if j:
                out.append(j)
    c = sel.get('combine')
    if c:
        js = [un(x) for x in c['jambes']]
        if all(js):
            out.append({'rubrique': 'combine', 'gagne': all(j['gagne'] for j in js), 'annonce': c['reussite']})
    return out


def bilan(juges):
    out = {}
    for rub in ('victoire', 'jeux', 'aces', 'combine', 'variante'):
        L = [j for j in juges if j['rubrique'] == rub]
        if not L:
            continue
        clv = [j['clv'] for j in L if 'clv' in j]
        out[rub] = {'n': len(L), 'reussis': sum(j['gagne'] for j in L),
                    'annonce_pct': round(100 * sum(j['annonce'] for j in L) / len(L), 1),
                    'reel_pct': round(100 * sum(j['gagne'] for j in L) / len(L), 1),
                    'clv_moyenne_pct': round(100 * sum(clv) / len(clv), 2) if clv else None,
                    'conclusion_possible': len(L) >= N_CONCLURE}
    return out


# ------------------------------------------------------------------ message
def message(S, B, maintenant):
    h = lambda x: _utc(x['debut']).astimezone(PARIS).strftime('%H:%M')  # noqa: E731
    pc = lambda p: f"{round(100 * p)} %"  # noqa: E731
    c2 = lambda x: f"{x:.2f}".replace('.', ',')  # noqa: E731
    T = [f"<b>🎯 Sélection privée de l'algo — {maintenant.astimezone(PARIS).strftime('%d/%m')}</b>",
         "Réussite mesurée = part de nos pronostics passés du même type qui ont passé."]
    titres = (('victoire', '🏆 Victoire'), ('jeux', '🎾 Nombre de jeux'), ('aces', '💥 Aces'))
    for rub, titre in titres:
        L = S.get(rub) or []
        T.append(f"\n<b>{titre}</b>" + ('' if L else ' : rien qui passe les filtres aujourd\'hui'))
        for x in L:
            ligne = (f"{h(x)} {x['circuit']} · {x['home']} – {x['away']} : <b>{x['pari']}</b> · réussite {pc(x['reussite'])} "
                     f"(sur {x['n_reussite']} cas) · cote juste {c2(x['cote_juste'])}")
            if rub == 'victoire':
                ligne += f" · Pinnacle {c2(x['cote_pinnacle'])} ({pc(x['p_pinnacle'])} sans marge)"
            if rub == 'aces':
                ligne += f" · {str(x['aces_prevus']).replace('.', ',')} aces prévus"
            T.append(ligne)
    c = S.get('combine')
    T.append('\n<b>🔗 Combiné</b>' + ('' if c else ' : aucun duo à 70 % mesurés aujourd\'hui'))
    if c:
        for x in c['jambes']:
            T.append(f"{h(x)} {x['home']} – {x['away']} : <b>{x['pari']}</b> ({pc(x.get('score', x['reussite']))})")
        T.append(f"→ réussite {pc(c['reussite'])} · cote juste {c2(c['cote_juste'])} (les erreurs se multiplient)")
    V = S.get('variante')
    if V is not None:                                        # 606 : suivie à part
        T.append('\n<b>🧪 Variante « algo sous Pinnacle »</b> (suivie à part)' + ('' if V else ' : aucun candidat aujourd\'hui'))
        for x in V:
            T.append(f"{h(x)} {x['circuit']} · {x['home']} – {x['away']} : <b>{x['pari']}</b> · algo {pc(x['p_algo'])} · "
                     f"Pinnacle {c2(x['cote_pinnacle'])} ({pc(x['p_pinnacle'])} sans marge)")
    if B:
        T.append('\n<b>📒 Suivi des sélections figées</b>')
        for rub, v in B.items():
            clv = (f" · CLV {v['clv_moyenne_pct']:+.2f} %".replace('.', ',')) if v.get('clv_moyenne_pct') is not None else ''
            T.append(f"{rub} : {v['reussis']}/{v['n']} ({str(v['reel_pct']).replace('.', ',')} % pour "
                     f"{str(v['annonce_pct']).replace('.', ',')} % annoncés){clv}"
                     + ('' if v['conclusion_possible'] else f" — rien n'est conclu avant {N_CONCLURE}"))
    T.append("Privé. Pas un conseil : seule la CLV, sur au moins 30 paris, dira si la sélection a un avantage.")
    return '\n'.join(T)


# ------------------------------------------------------------------ la section « Confiance du jour » (administrateur)
CLE_VUE = 'site/algo/selection_admin.json'
JOURS_HISTO = 7


def _etats(sel, resultats, closing):
    """{(uid, pari): 'ok' | 'ko'} des paris jugés de la sélection (jambes du combiné comprises)."""
    jambes = (sel.get('combine') or {}).get('jambes') or []
    pseudo = {rub: list(sel.get(rub) or []) + [x for x in jambes if x.get('rubrique') == rub]
              for rub in ('victoire', 'jeux', 'aces')}
    pseudo['variante'] = list(sel.get('variante') or [])     # 606
    return {(j['uid'], j['pari']): ('ok' if j['gagne'] else 'ko') for j in juger(pseudo, resultats, closing)}


def resultat_du_pari(x, reels):
    """604 (Lucas : « quand c'est fini, afficher le résultat ») : (texte, interrompu) du match du pari, ou None."""
    m = reels.get(x['uid'])
    r = (m or {}).get('reel') or {}
    if r.get('gagnant') not in ('home', 'away'):
        return None
    score = str(r.get('score') or '').strip()
    if r.get('interrompu'):
        return (f"Abandon · {score}" if score else 'Abandon', True)
    nom = x['home'] if r['gagnant'] == 'home' else x['away']
    if x['rubrique'] == 'jeux':
        t = f"{sum(a + b for a, b in sets_du_score(score))} jeux · {score}"
    elif x['rubrique'] == 'aces':
        fe = r.get('feuille') or []
        if len(fe) == 2 and all(isinstance((v or {}).get('aces'), (int, float)) for v in fe):
            a, b = int(fe[0]['aces']), int(fe[1]['aces'])
            t = f"{a + b} aces ({a} + {b}) · {score}"
        else:
            t = f"{nom} gagne {score} · aces pas encore connus"
    else:
        t = f"{nom} gagne · {score}"
    return (t.strip(' ·'), False)


# ------------------------------------------------------------------ 1055 : les cotes réelles et l'image à partager
# 1055 (17/12/2026, Lucas : « je voudrais également que les cotes s'affichent ici et que je puisse avoir une image si je
# veux partager la proposition de paris mais sans le % de réussite »). Rien ne change dans la règle de sélection ni dans
# les sélections figées (prive/selection/AAAA-MM-JJ.json, jamais réécrites) : tout est lu au moment d'écrire la vue.
#   VICTOIRE : la cote Pinnacle du joueur que la sélection a utilisée (cote_pinnacle), avec l'heure de son relevé
#     retrouvée dans closing_lines.json (dernier point à cette cote, au plus tard à l'heure où la sélection a été faite).
#   NOMBRE DE JEUX et ACES : 1056 (17/12/2026) — CORRECTION du commentaire du 1055, qui disait ces lignes relevées nulle
#     part : capture_closing.py ne relève en effet que le vainqueur et les sets 1 et 2, MAIS fetch_book_curves.py garde
#     depuis le 21/10/2026 les totaux et handicaps de jeux de Pinnacle (parts/hist_derives_*, scripts/marches_derives.py),
#     et depuis le 17/12/2026 TOUS les marchés (aces compris) ; seulement LA NUIT, après le début des matchs. Depuis le
#     1056, scripts/cotes_selection.py relève aussi, juste après que la sélection est figée, tout ce que la source rend
#     pour ses matchs (prive/selection/cotes/AAAA-MM-JJ.json). Voir « 1056 : la ligne exacte » plus bas.
#   COMBINÉ : le produit des cotes réelles des jambes, seulement quand toutes sont connues.
JOURS_FR = ('lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche')
MOIS_FR = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre',
           'décembre')
CIRCUIT_IMAGE = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
MENTION_JEU = ('18+ · Jouer comporte des risques : endettement, isolement, dépendance. Pour être aidé, appelez le '
               '09 74 75 13 13 (appel non surtaxé).')
# ce qu'une image à partager ne doit jamais contenir (vérifié avant de l'écrire : sinon pas d'image du tout)
INTERDITS_IMAGE = ('%', 'réussite', 'reussite', 'cote juste', 'pinnacle', 'value', 'pariez', 'misez', 'http', 'www.')
SUR_N_CAS = re.compile(r'\bsur \d+ cas\b')


def index_releves(closing):
    """1055 : {(jour, clé A, clé B) triées: (clé home, historique des relevés)} — comme index_pinnacle, historique gardé."""
    import elo as E
    out = {}
    for v in (closing or {}).values():
        h = (v or {}).get('history') or []
        if not h or not v.get('home') or not v.get('away'):
            continue
        a, b = E.cle(v['home']), E.cle(v['away'])
        out[(str(v.get('commence_time') or v.get('date') or '')[:10], *sorted((a, b)))] = (a, h)
    return out


def heure_releve(x, cote, idxh, avant=None):
    """1055 : heure (UTC) du dernier relevé où le joueur du pari était à `cote`, au plus tard `avant`, ou None."""
    import elo as E
    try:
        h, a = E.cle(x['home']), E.cle(x['away'])
        j = _utc(x['debut']).date()
    except (KeyError, TypeError, ValueError):
        return None
    joueur_home = str(x.get('pari') or '').startswith(x['home'])
    for jour in (j, j - dt.timedelta(days=1), j + dt.timedelta(days=1)):
        e = idxh.get((jour.isoformat(), *sorted((h, a))))
        if not e:
            continue
        cle_home, hist = e
        cote_de = 'home' if (cle_home == h) == joueur_home else 'away'
        for p in reversed(hist):
            try:
                t = _utc(p['t'])
                c = float(p[cote_de])
            except (KeyError, TypeError, ValueError):
                continue
            if avant is not None and t > avant:
                continue
            if abs(c - float(cote)) < 1e-9:
                return t
        return None
    return None


def texte_releve(t, jour):
    """1055 : « relevée à 8 h 10 » (heure de Paris), « relevée le 16/12 à 21 h 40 » si ce n'est pas le jour de la sélection."""
    p = t.astimezone(PARIS)
    hm = f"{p.hour} h {p.minute:02d}"
    return f"relevée à {hm}" if p.date().isoformat() == jour else f"relevée le {p.strftime('%d/%m')} à {hm}"


def cote_reelle(x, idxh, jour, avant=None, releve=None, derives=None):
    """1055 : la cote réelle de la référence pour ce pari, ou None (« cote non relevée » / « ligne non proposée »).
    {'valeur', 'reference', 'releve_utc', 'texte'} ; le texte n'affiche jamais le nom de la référence.
    1056 : Victoire — la cote utilisée par la sélection (1055), sinon la ligne exacte comme ci-dessous ; Nombre de jeux
    et Aces — le prix Pinnacle de la LIGNE EXACTE choisie : d'abord le relevé du jour de la sélection (`releve`,
    prive/selection/cotes/<jour>.json), sinon les relevés de la nuit (`derives`, parts/hist_derives_*) : 6 h avant le
    début, sinon 2 h avant, sinon la clôture, en le disant. Jamais une cote inventée ni la cote juste déguisée."""
    if x.get('rubrique') in ('victoire', 'variante') and isinstance(x.get('cote_pinnacle'), (int, float)) \
            and x['cote_pinnacle'] > 1:
        c = float(x['cote_pinnacle'])
        t = heure_releve(x, c, idxh, avant)
        texte = f"cote {c:.2f}".replace('.', ',')
        return {'valeur': c, 'reference': 'pinnacle', 'releve_utc': t.isoformat(timespec='minutes') if t else None,
                'texte': texte + (f" · {texte_releve(t, jour)}" if t else '')}
    return cote_de_la_ligne(x, jour, releve, derives)[0]


# ------------------------------------------------------------------ 1056 : la ligne exacte (relevé du jour, puis la nuit)
# 1056 (17/12/2026, Lucas : « On doit garder toutes les informations que l'on relève sur les côtes..ça peut toujours
# servir. Fais les 3 points et je voudrais la possibilité de faire une image de chaque catégorie également »).
#   « plus de 22,5 jeux » → marché 'total_jeux 22.5', issue Over ; « moins de 6,5 aces dans le match » → 'total_aces 6.5',
#   issue Under ; « X gagne » → 'winner', issue 1 (joueur « home » de la source) ou 2. Clés de scripts/marches_derives.
#   La référence est Pinnacle (son nom n'est jamais affiché). Si elle a été relevée pour ce match mais sans cette ligne :
#   « ligne non proposée » ; si rien n'a été relevé : « cote non relevée ».
REF = 'pinnacle'
PREFIXE_COTES = PREFIXE + 'cotes/'
_PARI_LIGNE = re.compile(r'^(plus|moins) de (\d+(?:,\d+)?) (jeux|aces)\b')
LIBELLE_NUIT = (('a_6h', '6 h avant'), ('a_2h', '2 h avant'), ('cloture', 'clôture'))


def _cle_noms(nom):
    s = unicodedata.normalize('NFKD', str(nom or '')).encode('ascii', 'ignore').decode().lower()
    return ''.join(sorted(m for m in re.split(r'[^a-z]+', s) if m))


def ligne_du_pari(x, inverse=False):
    """1056 : (clé du marché, issue) du pari, ou None. inverse : le « home » de la source est l'« away » du pari."""
    p = str(x.get('pari') or '')
    m = _PARI_LIGNE.match(p)
    if m and x.get('rubrique') in ('jeux', 'aces'):
        L = float(m.group(2).replace(',', '.'))
        return f"{'total_jeux' if m.group(3) == 'jeux' else 'total_aces'} {L:g}", ('Over' if m.group(1) == 'plus' else 'Under')
    if x.get('rubrique') in ('victoire', 'variante') and x.get('home') and p.endswith(' gagne'):
        joueur_home = p.startswith(x['home'])
        return 'winner', ('1' if joueur_home != bool(inverse) else '2')
    return None


def _ligne_derives(x, derives):
    """La ligne de parts/hist_derives_* (Pinnacle) du match du pari, ou None : par uid, sinon par noms à ±1 jour."""
    if not derives:
        return None
    d = (derives.get('uid') or {}).get(x.get('uid'))
    if d:
        return d
    try:
        j = _utc(x['debut']).date()
    except (KeyError, TypeError, ValueError):
        return None
    p = frozenset((_cle_noms(x.get('home')), _cle_noms(x.get('away'))))
    for jour in (j, j - dt.timedelta(days=1), j + dt.timedelta(days=1)):
        d = (derives.get('noms') or {}).get((jour.isoformat(), p))
        if d:
            return d
    return None


def cote_de_la_ligne(x, jour, releve=None, derives=None):
    """1056 : (cote | None, texte si absente). cote = {'valeur', 'reference', 'releve_utc', 'texte', 'source'}."""
    c2 = lambda v: f"{v:.2f}".replace('.', ',')  # noqa: E731
    vu = False
    m = ((releve or {}).get('matchs') or {}).get(x.get('uid'))
    if m:
        ref = (m.get('cotes') or {}).get(REF)
        if ref:
            vu = True
            ld = ligne_du_pari(x, m.get('inverse'))
            o = (ref.get(ld[0]) or {}).get(ld[1]) if ld else None
            v = (o or {}).get('prix')
            if isinstance(v, (int, float)) and v > 1:
                t = _utc(m['releve_le']) if m.get('releve_le') else None
                return ({'valeur': float(v), 'reference': REF, 'source': 'releve',
                         'releve_utc': t.isoformat(timespec='minutes') if t else None,
                         'texte': f"cote {c2(v)}" + (f" · {texte_releve(t, jour)}" if t else '')}, None)
    d = _ligne_derives(x, derives)
    if d and d.get('marches'):
        vu = True
        inverse = _cle_noms(d.get('home')) == _cle_noms(x.get('away')) and _cle_noms(d.get('home')) != _cle_noms(x.get('home'))
        ld = ligne_du_pari(x, inverse)
        o = ((d['marches'].get(ld[0]) or {}).get(ld[1]) or {}) if ld else {}
        for champ, lib in LIBELLE_NUIT:
            v = o.get(champ)
            if isinstance(v, (int, float)) and v > 1:
                return ({'valeur': float(v), 'reference': REF, 'source': champ, 'releve_utc': None,
                         'texte': f"cote {c2(v)} · {lib}"}, None)
    return None, ('ligne non proposée' if vu else 'cote non relevée')


def semaines(jours):
    """1056 : les semaines ISO (« 2026-W51 ») des partitions parts/hist_derives_* qui peuvent porter ces jours."""
    out = set()
    for j in jours:
        try:
            d = dt.date.fromisoformat(str(j)[:10])
        except ValueError:
            continue
        for e in (d, d + dt.timedelta(days=1)):          # écrit la nuit suivante (23 h 45 UTC, parfois après minuit)
            a, s_, _ = e.isocalendar()
            out.add(f"{a}-W{s_:02d}")
    return out


def charger_derives(racine, jours):
    """1056 : {'uid': {uid: ligne}, 'noms': {(jour, {clés des noms}): ligne}} — les lignes Pinnacle de
    parts/hist_derives_* des semaines de ces jours seulement (fichiers du dépôt ; .jsonl ou .jsonl.gz)."""
    out = {'uid': {}, 'noms': {}}
    S = semaines(jours)
    J = set()
    for j in jours:
        try:
            d0 = dt.date.fromisoformat(str(j)[:10])
        except ValueError:
            continue
        J |= {(d0 + dt.timedelta(days=k)).isoformat() for k in (-1, 0, 1)}
    for chemin in sorted(glob.glob(os.path.join(racine, 'parts', 'hist_derives_*'))):
        nom = os.path.basename(chemin)
        if not any(nom.startswith(f'hist_derives_{s_}') for s_ in S):
            continue
        try:
            f = gzip.open(chemin, 'rt', encoding='utf-8') if nom.endswith('.gz') else open(chemin, encoding='utf-8')
            with f:
                for l in f:
                    try:
                        d = json.loads(l)
                    except ValueError:
                        continue
                    if not isinstance(d, dict) or d.get('book') != REF or not isinstance(d.get('marches'), dict):
                        continue
                    jour = str(d.get('commence_time') or '')[:10]
                    if jour not in J:
                        continue
                    u = d.get('uid')
                    if u and len(d['marches']) >= len((out['uid'].get(u) or {}).get('marches') or {}):
                        out['uid'][u] = d
                    k = (jour, frozenset((_cle_noms(d.get('home')), _cle_noms(d.get('away')))))
                    if len(d['marches']) >= len((out['noms'].get(k) or {}).get('marches') or {}):
                        out['noms'][k] = d
        except (OSError, EOFError, ValueError):
            continue
    return out


def releves_du_coffre(r2, jours):
    """1056 : {jour: relevé du jour de la sélection} (prive/selection/cotes/AAAA-MM-JJ.json), jamais bloquant."""
    out = {}
    for j in sorted(set(jours)):
        try:
            b = r2.get(PREFIXE_COTES + j + '.json')
            if b:
                out[j] = json.loads(b)
        except Exception:  # noqa: BLE001
            continue
    return out


def cote_combinee(cotes):
    """1055 : produit des cotes réelles des jambes, seulement si toutes sont connues ; sinon None."""
    if not cotes or any(c is None for c in cotes):
        return None
    return round(math.prod(c['valeur'] for c in cotes), 2)


def date_longue(jour):
    d = dt.date.fromisoformat(jour)
    return f"{JOURS_FR[d.weekday()]} {d.day}{'er' if d.day == 1 else ''} {MOIS_FR[d.month - 1]}"


def image_sure(img):
    """1055 : True si aucun texte de l'image ne contient un mot interdit (%, réussite, cote juste, nom d'un book…)."""
    def textes(o):
        if isinstance(o, dict):
            for v in o.values():
                yield from textes(v)
        elif isinstance(o, list):
            for v in o:
                yield from textes(v)
        elif isinstance(o, str):
            yield o.lower()
    return not any(any(m in s for m in INTERDITS_IMAGE) or SUR_N_CAS.search(s) for s in textes(img))


CATEGORIES_IMAGE = (('victoire', 'VICTOIRE', 'Victoire'), ('jeux', 'NOMBRE DE JEUX', 'Nombre de jeux'),
                    ('aces', 'ACES', 'Aces'))


def image_partage(S, cotes, h):
    """1055 : les textes de l'image à partager (dessinée par la page, côté navigateur) — l'heure de Paris, le circuit, les
    joueurs, le pari et la cote réelle si on l'a ; JAMAIS la réussite, « sur N cas », la cote juste ni le nom d'un book.
    `cotes` : {(uid, pari): cote_reelle | None}. None si rien à montrer ou si un texte interdit s'y glissait.
    1056 (17/12/2026, Lucas : « je voudrais la possibilité de faire une image de chaque catégorie également ») : chaque
    rubrique porte sa clé (« cle ») et `categories` donne, pour chaque catégorie présente (victoire, jeux, aces, combine),
    le titre de SON image (« La sélection de l'algo · Victoire · jeudi 17 décembre ») et le nom du fichier ; même charte,
    mêmes interdits. Le combiné garde son nom de fichier (…-combine.png) ; son image suit désormais la même charte."""
    def ligne(x):
        c = cotes.get((x['uid'], x['pari']))
        return {'heure': h(x), 'circuit': CIRCUIT_IMAGE.get(x['circuit'], x['circuit']), 'match': f"{x['home']} – {x['away']}",
                'choix': x['pari'], 'prix': (f"cote {c['valeur']:.2f}".replace('.', ',') if c else '')}
    date = date_longue(S['jour'])
    titre = "La sélection de l'algo"
    rubriques, categories = [], {}
    for rub, majuscules, nom in CATEGORIES_IMAGE:
        L = S.get(rub) or []
        if L:
            rubriques.append({'cle': rub, 'titre': majuscules, 'lignes': [ligne(x) for x in L]})
            categories[rub] = {'titre': f"{titre} · {nom} · {date}", 'fichier': f"selection-{S['jour']}-{rub}"}
    comb = None
    c = S.get('combine')
    if c:
        pc_ = cote_combinee([cotes.get((x['uid'], x['pari'])) for x in c['jambes']])
        comb = {'cle': 'combine', 'titre': 'COMBINÉ', 'lignes': [ligne(x) for x in c['jambes']],
                'prix': (f"cote {pc_:.2f}".replace('.', ',') if pc_ else '')}
        categories['combine'] = {'titre': f"{titre} · Combiné · {date}", 'fichier': f"selection-{S['jour']}-combine"}
    if not rubriques and not comb:
        return None
    img = {'titre': f"{titre} · {date}", 'titre_combine': (categories.get('combine') or {}).get('titre'),
           'rubriques': rubriques, 'combine': comb, 'categories': categories, 'site': 'gamesetalgo.com',
           'mention': MENTION_JEU, 'bouton': '📤 Image à partager', 'bouton_combine': '📤 Image',
           'bouton_categorie': '📤 Image', 'fichier': f"selection-{S['jour']}"}
    return img if image_sure(img) else None


FILTRES = (('sans_reussite', 'sans historique de réussite'), ('sans_cote', 'sans cote Pinnacle'),
           ('desaccord', 'autre favori ou écart de plus de 8 points'), ('algo_dessus', "l'algo au-dessus de Pinnacle"),
           ('hors_bande', 'cote hors 1,50–2,00'))


def filtres_txt(k):
    """644 : « 12 matchs éligibles : 7 sans cote Pinnacle, 3 l'algo au-dessus de Pinnacle, 2 cote hors 1,50–2,00. »"""
    n = int(k.get('matchs') or 0)
    if not n:
        return 'Aucun match éligible pour le moment (ATP, WTA, Challenger du jour, pas encore commencés, fiabilité non fragile).'
    parts = [f"{k[c]} {t}" for c, t in FILTRES if k.get(c)]
    return f"{n} match{'s' if n > 1 else ''} éligible{'s' if n > 1 else ''} : " + (', '.join(parts) if parts else 'aucun écarté') + '.'


def vue_site(S, B, figee, historique, resultats, closing, maintenant, releves=None, derives=None):
    """Ce que montre la section : textes prêts à afficher (la page n'ajoute que la mise en forme).
    600 : champs structurés pour l'affichage en cartes (jauge de réussite, pastilles, résumé du jour, barres du suivi).
    1056 : `releves` {jour: prive/selection/cotes/<jour>.json} et `derives` (charger_derives) donnent la cote de la ligne
    exacte des jeux et des aces ; l'historique des 7 jours montre aussi la cote de chaque choix quand elle est connue."""
    h = lambda x: _utc(x['debut']).astimezone(PARIS).strftime('%H:%M')  # noqa: E731
    pc = lambda p: f"{round(100 * p)} %"  # noqa: E731
    c2 = lambda x: f"{x:.2f}".replace('.', ',')  # noqa: E731
    v1 = lambda x: f"{x:.1f}".replace('.', ',')  # noqa: E731
    E = _etats(S, resultats, closing)
    reels = {m['uid']: m for m in (resultats or {}).get('matchs') or [] if m.get('uid')}
    # 1055 (17/12/2026, Lucas : « je voudrais également que les cotes s'affichent ici ») : la cote réelle de chaque pari,
    # lue à l'écriture de la vue (la sélection figée n'est jamais réécrite)
    idxh = index_releves(closing)
    try:
        avant = _utc(S['genere_le']) if S.get('genere_le') else None
    except ValueError:
        avant = None
    cotes, absences = {}, {}
    releves = releves or {}

    def cote_de(x):
        k = (x['uid'], x['pari'])
        if k not in cotes:
            cotes[k] = cote_reelle(x, idxh, S['jour'], avant, releves.get(S['jour']), derives)
            if cotes[k] is None:                                             # 1056 : ligne non proposée / non relevée
                absences[k] = cote_de_la_ligne(x, S['jour'], releves.get(S['jour']), derives)[1]
        return cotes[k]

    def etat(x):
        e = E.get((x['uid'], x['pari']))
        if e:
            return e
        R = resultat_du_pari(x, reels)
        if R and R[1]:
            return 'nul'                       # abandon : pas jugé
        return 'cours' if _utc(x['debut']) <= maintenant else 'attente'

    def ligne(x, rub):
        p = x.get('score', x['reussite']) if rub == 'combine' else x['reussite']
        chips = []
        co = cote_de(x)                                                     # 1055
        if rub != 'combine':
            chips += [f"sur {x['n_reussite']} cas", f"cote juste {c2(x['cote_juste'])}"]
        chips.append(co['texte'] if co else absences.get((x['uid'], x['pari']), 'cote non relevée'))   # 1055, 1056
        if rub in ('victoire', 'variante') and x.get('cote_pinnacle') and x.get('p_pinnacle') is not None:
            chips.append(f"{pc(x['p_pinnacle'])} sans marge")               # 1055 : le nom de la référence n'est plus affiché
        if x.get('aces_prevus') is not None:
            chips.append(f"{str(x['aces_prevus']).replace('.', ',')} aces prévus")
        R = resultat_du_pari(x, reels)
        return {'heure': h(x), 'circuit': x['circuit'], 'match': f"{x['home']} – {x['away']}", 'choix': x['pari'],
                'jauge': {'pct': round(100 * p), 'texte': pc(p), 'legende': 'réussite'}, 'chips': chips,
                'etat': etat(x), 'uid': x['uid'], 'resultat': R[0] if R else None,   # 604 : lien et résultat
                'cote_reelle': ({k: co[k] for k in ('valeur', 'reference', 'releve_utc')} if co else None)}   # 1055

    blocs = []
    for rub, titre in (('victoire', '🏆 Victoire'), ('jeux', '🎾 Nombre de jeux'), ('aces', '💥 Aces')):
        L = S.get(rub) or []
        vide = "Rien qui passe les filtres aujourd'hui."
        if rub == 'victoire' and isinstance(S.get('filtres_victoire'), dict):
            vide += ' ' + filtres_txt(S['filtres_victoire'])                  # 644
        blocs.append({'titre': titre, 'cle': rub, 'compte': f"{len(L)} choix" if L else '',   # 1056 : cle → image
                      'vide': None if L else vide,
                      'lignes': [ligne(x, rub) for x in L]})
    c = S.get('combine')
    bc = {'titre': '🔗 Combiné', 'cle': 'combine', 'combine': True, 'compte': f"{len(c['jambes'])} sélections" if c else '',
          'vide': None if c else "Aucun duo à 70 % mesurés aujourd'hui.", 'lignes': []}
    if c:
        bc['lignes'] = [ligne(x, 'combine') for x in c['jambes']]
        es = [l['etat'] for l in bc['lignes']]
        bc['etat'] = 'ko' if 'ko' in es else ('ok' if all(e == 'ok' for e in es) else 'attente')
        bc['total'] = {'pct': round(100 * c['reussite']), 'texte': pc(c['reussite']), 'legende': 'réussite du combiné',
                       'valeur': f"cote juste {c2(c['cote_juste'])}", 'note': 'les erreurs se multiplient'}
        cc = cote_combinee([cote_de(x) for x in c['jambes']])                # 1055 : produit des cotes réelles des jambes
        bc['total']['prix'] = f"cote {c2(cc)}" if cc else 'cote non relevée'
        bc['cote_reelle'] = cc
    blocs.append(bc)
    if S.get('variante') is not None:                       # 606 : variante suivie à part (hors résumé du jour)
        Lv = S.get('variante') or []
        blocs.append({'titre': '🧪 Variante « algo sous Pinnacle »', 'compte': f"{len(Lv)} choix" if Lv else '', 'a_part': True,
                      'vide': None if Lv else "Aucun candidat aujourd'hui.", 'lignes': [ligne(x, 'variante') for x in Lv],
                      'pied': 'Suivie à part depuis le 02/12 : rien n\'est conclu avant 30 paris.'})
    # résumé du jour : chaque choix compte une fois, le combiné compte pour un
    tous = [l['etat'] for b in blocs if not b.get('combine') and not b.get('a_part') for l in b['lignes']] + ([bc['etat']] if c else [])
    noms = (('ok', 'réussis', 'réussi'), ('ko', 'ratés', 'raté'), ('cours', 'en cours', 'en cours'),
            ('attente', 'à venir', 'à venir'))
    resume = [{'etat': e, 'n': tous.count(e), 'texte': f"{tous.count(e)} {pl if tous.count(e) > 1 else sg}"}
              for e, pl, sg in noms if tous.count(e)]
    titres = {'victoire': '🏆 Victoire', 'jeux': '🎾 Jeux', 'aces': '💥 Aces', 'combine': '🔗 Combiné', 'variante': '🧪 Variante'}
    suivi = []
    for rub, v in (B or {}).items():
        suivi.append({'titre': titres.get(rub, rub), 'score': f"{v['reussis']}/{v['n']}",
                      'reel': v['reel_pct'], 'annonce': v['annonce_pct'],
                      'texte': f"{v1(v['reel_pct'])} % réels · {v1(v['annonce_pct'])} % annoncés",
                      'clv': (f"CLV {v['clv_moyenne_pct']:+.2f} %".replace('.', ',')
                              if v.get('clv_moyenne_pct') is not None else ''),
                      'note': '' if v['conclusion_possible'] else f"{v['n']}/{N_CONCLURE} avant de conclure"})
    histo = []
    for sel in sorted(historique or [], key=lambda x: x.get('jour', ''), reverse=True):
        if sel.get('jour') == S.get('jour'):
            continue
        Eh = _etats(sel, resultats, closing)
        L = [(x, Eh.get((x['uid'], x['pari']))) for rub in ('victoire', 'jeux', 'aces') for x in sel.get(rub) or []]
        jug = [e for _, e in L if e]
        ok = sum(e == 'ok' for e in jug)
        # 1056 : la cote de chaque choix des jours passés (relevé du jour, sinon la nuit : 6 h avant, 2 h avant, clôture)
        try:
            av_h = _utc(sel['genere_le']) if sel.get('genere_le') else None
        except ValueError:
            av_h = None
        prix_h = lambda x: (cote_reelle(x, idxh, sel['jour'], av_h, releves.get(sel['jour']), derives) or {}).get('texte', '')  # noqa: E731,E501
        histo.append({'jour': dt.date.fromisoformat(sel['jour']).strftime('%d/%m'), 'ok': ok, 'ko': len(jug) - ok,
                      'nul': len(L) - len(jug), 'score': f"{ok}/{len(jug)}" if jug else '–',
                      'resume': f"{ok}/{len(jug)} réussis" + (f" · {len(L) - len(jug)} non jugés" if len(L) > len(jug) else ''),
                      'lignes': [{'texte': f"{x['home']} – {x['away']}", 'choix': x['pari'], 'etat': e or 'nul', 'uid': x['uid'],
                                  'resultat': (resultat_du_pari(x, reels) or (None,))[0], 'prix': prix_h(x)}
                                 for x, e in L]})
        if len(histo) >= JOURS_HISTO:
            break
    jour = dt.date.fromisoformat(S['jour']).strftime('%d/%m')
    return {'jour': S['jour'], 'maj': maintenant.isoformat(timespec='minutes'), 'figee': bool(figee),
            'titre': f"🎯 Sélection privée de l'algo — {jour}",
            'statut': ('🔒 Figée' if figee else '✏️ Provisoire'),
            'statut_detail': ("Figée au premier envoi : c'est elle qui est suivie." if figee else
                              f"Elle sera figée au premier envoi, à partir de {HEURE_MIN} h."),
            'note': 'Réussite mesurée = part de nos pronostics passés du même type qui ont passé.',
            'resume': resume, 'blocs': blocs, 'suivi_titre': '📒 Suivi des sélections figées', 'suivi': suivi,
            'suivi_legende': 'barre = réussite réelle · trait = réussite annoncée',
            'historique_titre': f'🗓️ Les {JOURS_HISTO} derniers jours', 'historique': histo,
            'lien': 'Voir le match →',
            'image': image_partage(S, cotes, h),      # 1055 : textes de l'image à partager (cotes déjà lues par ligne())
            'avertissement': 'Privé. Pas un conseil : seule la CLV, sur au moins 30 paris, dira si la sélection a un avantage.'}


def publier_vue(r2, S, B, figes, resultats, closing, maintenant, releves=None, derives=None):
    """Range la section dans site/algo/selection_admin.json (servi au seul administrateur). Jamais bloquant."""
    try:
        f = next((x for x in figes if x.get('jour') == S['jour']), None)
        V = vue_site(f or S, B, f is not None, figes, resultats, closing, maintenant, releves, derives)   # 1056
        r2.put(CLE_VUE, json.dumps(V, ensure_ascii=False, separators=(',', ':')).encode(), content_type='application/json')
        return True
    except Exception as e:  # noqa: BLE001
        print(f'::warning::section Confiance du jour non publiée ({type(e).__name__})')
        return False


# ------------------------------------------------------------------ coffre
def _coffre():
    try:
        sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
        import r2_io
        return r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        return None


def figer(r2, S):
    """Écrit la sélection du jour au coffre si elle n'y est pas (création seule) ; True si c'est le premier envoi."""
    try:
        r2.put(PREFIXE + S['jour'] + '.json', json.dumps(S, ensure_ascii=False).encode(), create_only=True,
               content_type='application/json')
        return True
    except Exception:  # noqa: BLE001 — déjà figée (ou refus)
        return False


_FIGEE = re.compile(r'^' + re.escape(PREFIXE) + r'\d{4}-\d{2}-\d{2}\.json$')


def figees(r2, jours=90):
    out = []
    try:
        for k, _ in r2.list(PREFIXE):
            # 1056 : seulement prive/selection/AAAA-MM-JJ.json (le relevé du jour, prive/selection/cotes/, n'en est pas une)
            if _FIGEE.match(k):
                b = r2.get(k)
                if b:
                    out.append(json.loads(b))
    except Exception:  # noqa: BLE001
        return []
    return out[-jours:]


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    racine = args[0] if args else os.path.join(ICI, '..')
    maintenant = dt.datetime.now(dt.timezone.utc)
    lire = lambda *c: json.load(open(os.path.join(racine, *c), encoding='utf-8'))  # noqa: E731
    try:
        doc = lire('algo', 'donnees.json')
    except (OSError, ValueError):
        print('Site complet absent : pas de sélection.')
        return 0
    try:
        resultats = lire('Tennis_Edge_Lab', 'live', 'pronostics_resultats.json')
    except (OSError, ValueError):
        resultats = {}
    try:
        closing = lire('closing_lines.json')
    except (OSError, ValueError):
        closing = {}
    try:
        documentation = {m['uid']: m['matchs_joues'] for m in lire('Tennis_Edge_Lab', 'live', 'pronostics.json').get('matchs') or []
                         if m.get('uid') and m.get('matchs_joues')}
    except (OSError, ValueError):
        documentation = {}
    R = apprendre(racine, resultats)
    S = selectionner(doc, R, closing, maintenant, documentation)
    r2 = _coffre()
    figes = figees(r2) if r2 else []
    B = bilan([j for s in figes for j in juger(s, resultats, closing)])
    txt = message(S, B, maintenant)
    code = _envoyer(argv, S, txt, r2, maintenant)
    if r2 is not None:                     # 599 : la section « Confiance du jour » (administrateur), à chaque passage
        if not any(x.get('jour') == S['jour'] for x in figes):
            figes = figees(r2)             # figée à l'instant : c'est elle que la section montre
        # 1056 : relevés du jour de la sélection (coffre) et de la nuit (parts/hist_derives_*) pour la vue et ses 7 jours
        jours = [S['jour']] + sorted({x.get('jour') for x in figes if x.get('jour')}, reverse=True)[:JOURS_HISTO + 1]
        try:
            releves, derives = releves_du_coffre(r2, jours), charger_derives(racine, jours)
        except Exception:  # noqa: BLE001 — jamais bloquant
            releves, derives = {}, None
        print(f"Relevés lus : {len(releves)} jour(s) au coffre, {len((derives or {}).get('uid') or {})} match(s) de la nuit")
        publier_vue(r2, S, B, figes, resultats, closing, maintenant, releves, derives)
    return code


def _envoyer(argv, S, txt, r2, maintenant):
    print(f"Sélection : {len(S['victoire'])} victoire, {len(S['jeux'])} jeux, {len(S['aces'])} aces, "
          f"combiné {'oui' if S['combine'] else 'non'} ({S['matchs_eligibles']} matchs éligibles)")   # journal : des comptes
    if '--telegram' not in argv:
        return 0
    if maintenant.astimezone(PARIS).hour < HEURE_MIN and '--forcer' not in argv:
        print("Avant 8 h à Paris : pas d'envoi.")
        return 0
    if not (S['victoire'] or S['jeux'] or S['aces'] or S['combine']):
        print('Sélection vide : rien à envoyer.')
        return 0
    if r2 is None or not figer(r2, S):
        print('Sélection du jour déjà figée et envoyée (ou coffre indisponible) : pas de doublon.')
        return 0
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if tok and chat:
        import urllib.parse
        import urllib.request
        try:
            from bilan_algo import texte_telegram
            for t in texte_telegram(txt):
                data = urllib.parse.urlencode({'chat_id': chat, 'text': t, 'parse_mode': 'HTML'}).encode()
                urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data=data, timeout=20).read()
        except Exception as e:  # noqa: BLE001
            print(f'::warning::Telegram impossible ({type(e).__name__})')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
