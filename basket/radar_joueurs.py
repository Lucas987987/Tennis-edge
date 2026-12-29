#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/radar_joueurs.py — paquet 1076 (18/12/2026, Lucas : « une rubrique, privée pour le moment, qui d'après les stats
des joueurs comme dans la fiche détecte […] par rapport aux 5 et 10 derniers matchs, à l'équipe qu'il affronte + tous
critères : ça sortirait tous les joueurs qui sont censés performer »). LA RUBRIQUE PRIVÉE « 🎯 RADAR JOUEURS » DE
L'ADMINISTRATEUR : une page, deux onglets (NBA, Europe), assemblée à partir des journaux figés des deux radars —
  - NBA    : basket/nba/radar_reperes_nba.py (paquet 1043), journal prive/basket/radar/reperes_AAAA-MM.jsonl ;
  - Europe : basket/radar_reperes_europe.py (paquet 1076), journal prive/basket/radar_europe/signaux_AAAA-MM.jsonl ;
et, pour la NBA, des lignes de fin relevées avant chaque match (scripts/cotes_basket.py, lignes_fin_nba :
prive/basket/radar/clv_AAAA-MM.jsonl). Ce module ne détecte RIEN et ne change aucun signal : il lit, calcule la CLV des
lignes et met en page.

100 % PRIVÉ : la page va au coffre (prive/site/Tennis_Edge_Lab/radar_joueurs.html), servie par le worker sous
/lab/radar_joueurs.html avec la clé privée seulement (même contrôle que /lab/radar_reperes_nba.html), et ouverte depuis
la carte « 🎯 Radar joueurs » de /compte/admin. Rien sur le site public, rien dans le dépôt. Le journal GitHub Actions
(public) ne reçoit que des NOMBRES. Aucun conseil : on parle de « signaux » suivis, jamais d'autre chose.

CLV DES LIGNES — RÈGLE ÉCRITE AVANT LE CODE (18/12/2026)
  1. Seulement les repères NBA dont le seuil est une VRAIE ligne (relevée par lignes_nba). Les lignes ne servent qu'à
     juger : elles ne produisent jamais un signal. Europe : aucune ligne joueur dans nos relevés → pas de CLV (dit).
  2. Ligne de DÉTECTION = la ligne (et ses prix [plus, moins]) que le radar a lue ; ligne de FIN = la dernière relevée
     avant le début du match (15 à 75 minutes avant), seulement si elle a été relevée APRÈS la détection.
  3. CLV d'un signal « plus » : FAVORABLE si la ligne de fin est montée, ou, à ligne égale, si le prix du « plus » a
     baissé ; DÉFAVORABLE dans l'autre sens ; NULLE si rien n'a bougé. « moins » : l'inverse.
  4. CLV EN PROBABILITÉ SANS MARGE (quand les deux prix existent aux deux instants, à la ligne de la détection) :
     p = (1/prix du sens) / (1/prix plus + 1/prix moins) ; CLV = p de fin − p de détection (en points de %).
  5. Bilan CLV SÉPARÉ du bilan de réussite, par sens et par statistique : n mesurés, favorables / défavorables / nulles,
     part des favorables parmi les mouvements (intervalle de Wilson à 95 %), CLV moyenne en probabilité (intervalle à
     95 %, loi normale). RIEN n'est conclu avant 30 cas ; ensuite « favorable » si tout l'intervalle des favorables
     est au-dessus de 50 %, « défavorable » s'il est en dessous, « pas d'écart net » sinon.

1083 (19/12/2026, Lucas : « chaque repère doit dire en une ligne, en tête, ce qu'il signifie » ; « les repères dont le
seuil est la moyenne de la saison font perdre en fiabilité ») — CHAQUE CARTE commence par sa ligne de tête (« Peyton
Watson : moins de 2,5 passes · l'algo attend 1,2 passe (fourchette 0–3) »), le type de seuil, 2 à 3 phrases d'analyse
tirées des données déjà là et « Contre le repère : … » ; les cases des séries se lisent dans le sens du signal (« sous
2,5 : 4 des 5 »). CHAQUE ONGLET montre d'abord les signaux sur VRAIE LIGNE, puis la section repliée « Seuil = moyenne
(non vérifiable par la CLV) » (ouverte quand il n'y a aucun signal sur ligne, donc toujours en Europe) ; classement par
écart relatif dans chaque section. BILAN PAR TYPE DE SEUIL (vraie ligne / moyenne : n, réussite, Wilson, témoin du même
type, rien avant 30 cas), état de la règle de bascule (proposée, désactivée par défaut) ; tout est dans
basket/radar_clarte.py. Les règles figées et leurs empreintes ne changent pas.

Usage : python basket/radar_joueurs.py [--local DOSSIER]
"""
import datetime as dt
import html
import json
import math
import re
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, 'nba'))
import post_offerts as PO  # noqa: E402
import radar_reperes_nba as RN  # noqa: E402 — lu, jamais modifié
import radar_reperes_europe as RE  # noqa: E402
import radar_clarte as RC  # noqa: E402 — 1083 : les phrases, les sections et le bilan par type de seuil

PAQUET = 1076
CLE_PAGE = 'prive/site/Tennis_Edge_Lab/radar_joueurs.html'
CLE_BILAN_CLV = 'prive/basket/radar/clv_bilan.json'
PREFIXE_CLV = 'prive/basket/radar/clv_'
CLE_DOC_NBA = RN.CLE_DOC
CLE_FICHE_NBA = 'site/algo/nba_fiche.json'
CLE_SURCOUCHE_NBA = 'site/algo/nba_absents.json'      # 1083 : lu seulement (absents lus par le worker, 1081)
CONCLUSION_MIN = 30
JOURS_LISTE = 7
LIB_NBA = dict(RN.LIBELLES)
LIB_EUR = dict(RE.LIBELLES)
TIERS = RN.TIERS


# ------------------------------------------------------------------------------------------------ CLV des lignes
def sans_marge(prix):
    """[prix plus, prix moins] → (p plus, p moins) sans marge, ou None."""
    try:
        a, b = 1 / float(prix[0]), 1 / float(prix[1])
        if not (float(prix[0]) > 1 and float(prix[1]) > 1):
            return None
        return a / (a + b), b / (a + b)
    except (TypeError, ValueError, IndexError, ZeroDivisionError):
        return None


def clv(x):
    """Règles 3 et 4 pour une ligne « ligne_fin » : {issue: favorable / defavorable / nulle / None (pas de ligne de
    fin ou relevée avant la détection), clv_ligne, clv_prob (points de %, ou None)}."""
    out = {'issue': None, 'clv_ligne': None, 'clv_prob': None}
    det, fin = x.get('ligne_det'), x.get('ligne_fin')
    if not RN._nombre(det) or not RN._nombre(fin):
        return out
    f_, r_ = RN._dt(x.get('fige_le')), RN._dt(x.get('releve_le'))
    if f_ is not None and r_ is not None and r_ <= f_:
        return out                                                 # relevée avant la détection : rien à mesurer
    signe, i = (1, 0) if x.get('sens') == 'plus' else (-1, 1)
    out['clv_ligne'] = round(signe * (fin - det), 2)
    if fin != det:
        out['issue'] = 'favorable' if signe * (fin - det) > 0 else 'defavorable'
    else:
        pd_, pf_ = (x.get('prix_det') or [None, None]), (x.get('prix_fin') or [None, None])
        a, b = (pd_[i] if len(pd_) > i else None), (pf_[i] if len(pf_) > i else None)
        if RN._nombre(a) and RN._nombre(b) and a != b:
            out['issue'] = 'favorable' if b < a else 'defavorable'
        else:
            out['issue'] = 'nulle'
    p0 = sans_marge(x.get('prix_det'))
    p1 = sans_marge(x.get('prix_fin') if fin == det else x.get('prix_fin_ligne_det'))
    if p0 and p1:
        out['clv_prob'] = round(100 * (p1[i] - p0[i]), 2)
    return out


def verdict_clv(fav, defav, n):
    if n < CONCLUSION_MIN:
        return f"rien n'est conclu (moins de {CONCLUSION_MIN} cas)"
    if not fav + defav:
        return "pas d'écart net"
    bas, haut = RN.wilson(fav, fav + defav)
    return 'favorable' if bas > 0.5 else 'défavorable' if haut < 0.5 else "pas d'écart net"


def bilan_clv(reperes, lignes_fin, maintenant):
    """Règle 5 : {avec_ligne, mesures, sans_ligne_de_fin, plus_proposes, en_attente, cases: [...]}."""
    F = {}
    for x in lignes_fin:
        if x.get('type') == 'ligne_fin' and x.get('id') not in F:
            F[x['id']] = x
    R = [r for r in reperes if r.get('type') == 'repere' and r.get('source_seuil') == 'ligne']
    out = {'avec_ligne': len(R), 'mesures': 0, 'sans_ligne_de_fin': 0, 'plus_proposes': 0, 'en_attente': 0, 'cases': []}
    acc = {}
    for r in R:
        x = F.get(r['id'])
        if x is None:
            d = RN._dt(r.get('debut'))
            out['en_attente' if d is not None and d > maintenant else 'sans_ligne_de_fin'] += 1
            continue
        c = clv(x)
        if c['issue'] is None:
            out['plus_proposes' if x.get('ligne_fin') is None else 'sans_ligne_de_fin'] += 1
            continue
        out['mesures'] += 1
        for cle in ((r['sens'], 'toutes'), (r['sens'], r['stat'])):
            a = acc.setdefault(cle, {'favorable': 0, 'defavorable': 0, 'nulle': 0, 'p': []})
            a[c['issue']] += 1
            if c['clv_prob'] is not None:
                a['p'].append(c['clv_prob'])
    ordre = ['toutes'] + list(RN.STATS)
    for (sens, stat), a in sorted(acc.items(), key=lambda kv: (kv[0][0] != 'plus', ordre.index(kv[0][1]) if kv[0][1] in ordre else 99)):
        n = a['favorable'] + a['defavorable'] + a['nulle']
        mv = a['favorable'] + a['defavorable']
        bas, haut = RN.wilson(a['favorable'], mv) if mv else (None, None)
        P = a['p']
        moy = sum(P) / len(P) if P else None
        if len(P) >= 2:
            et = math.sqrt(sum((v - moy) ** 2 for v in P) / (len(P) - 1))
            ic_p = [round(moy - 1.96 * et / math.sqrt(len(P)), 2), round(moy + 1.96 * et / math.sqrt(len(P)), 2)]
        else:
            ic_p = None
        out['cases'].append({'sens': sens, 'stat': stat, 'n': n, 'favorables': a['favorable'], 'defavorables': a['defavorable'],
                             'nulles': a['nulle'], 'part_favorables': round(100 * a['favorable'] / mv, 1) if mv else None,
                             'ic': [round(100 * bas, 1), round(100 * haut, 1)] if mv else None,
                             'clv_prob_moy': None if moy is None else round(moy, 2), 'clv_prob_n': len(P), 'clv_prob_ic': ic_p,
                             'verdict': verdict_clv(a['favorable'], a['defavorable'], n)})
    return out


def bilan_roi(lignes, lignes_fin):
    """1163 (29/12/2026, Lucas : « Oui fais-le et recalcule ceux déjà finis ») — INFORMATION seulement, jamais une validation
    (la CLV reste la seule) ni un conseil : « si on avait joué chaque signal sur VRAIE LIGNE, 1 unité, au prix relevé à la
    détection ». Recalculé à chaque passage sur TOUT l'historique des journaux (les signaux déjà finis compris). Un signal
    compte s'il a une vraie ligne, un prix relevé à la détection sur cette même ligne et un jugement (réussi / manqué ;
    égal au seuil = mise rendue). Rien n'est conclu avant 30 cas."""
    F = {}
    for x in lignes_fin:
        if x.get('type') == 'ligne_fin' and x.get('id') not in F:
            F[x['id']] = x
    J = {l['id']: l for l in lignes if l.get('type') == 'jugement'}
    R = [r for r in lignes if r.get('type') == 'repere' and r.get('source_seuil') == 'ligne']
    out = {'avec_ligne': len(R), 'comptes': 0, 'sans_prix': 0, 'en_attente': 0, 'cases': []}
    acc = {}
    for r in R:
        j = J.get(r['id'])
        if not j:
            out['en_attente'] += 1
            continue
        if j.get('issue') not in ('reussi', 'manque', 'egal'):       # écarté (n'a pas joué, match introuvable)
            out['sans_prix'] += 1
            continue
        x = F.get(r['id']) or {}
        i = 0 if r['sens'] == 'plus' else 1
        pr = x.get('prix_det') or []
        prix = pr[i] if len(pr) > i else None
        if not (RN._nombre(prix) and float(prix) > 1) or not RN._nombre(x.get('ligne_det')) or float(x['ligne_det']) != float(r.get('ligne') or r['seuil']):
            out['sans_prix'] += 1
            continue
        g = (float(prix) - 1) if j['issue'] == 'reussi' else -1.0 if j['issue'] == 'manque' else 0.0
        out['comptes'] += 1
        for cle in ((r['sens'], 'toutes'), (r['sens'], r['stat']), ('tous', 'toutes')):
            acc.setdefault(cle, []).append((g, float(prix), j['issue'] == 'reussi'))
    ordre = ['toutes'] + list(RN.STATS)
    for (sens, stat), L in sorted(acc.items(), key=lambda kv: ({'tous': 0, 'plus': 1}.get(kv[0][0], 2), ordre.index(kv[0][1]) if kv[0][1] in ordre else 99)):
        n = len(L)
        gains = [g for g, _, _ in L]
        moy = sum(gains) / n
        et = math.sqrt(sum((v - moy) ** 2 for v in gains) / (n - 1)) if n >= 2 else None
        out['cases'].append({'sens': sens, 'stat': stat, 'n': n, 'gagnes': sum(1 for *_, w in L if w),
                             'prix_moyen': round(sum(p for _, p, _ in L) / n, 3), 'net_unites': round(sum(gains), 2),
                             'roi_pct': round(100 * moy, 1),
                             'roi_ic': [round(100 * (moy - 1.96 * et / math.sqrt(n)), 1), round(100 * (moy + 1.96 * et / math.sqrt(n)), 1)] if et else None,
                             'verdict': (f"rien n'est conclu (moins de {CONCLUSION_MIN} cas)" if n < CONCLUSION_MIN
                                         else 'information seulement : la CLV reste la seule validation')})
    return out


def bloc_roi(B, lib):
    tete = (f"<p>Information seulement, jamais un conseil : le résultat si chaque signal sur vraie ligne avait été joué "
            f"1 unité au prix relevé à la détection (recalculé sur tout l'historique). {B['comptes']} comptés · "
            f"{B['en_attente']} en attente · {B['sans_prix']} sans prix à la détection ou écartés.</p>")
    L = []
    for c in B['cases']:
        qui = 'tous les signaux' if c['sens'] == 'tous' else f"{'▲ plus' if c['sens'] == 'plus' else '▼ moins'} · " + ('tous' if c['stat'] == 'toutes' else lib.get(c['stat'], c['stat']))
        ic = f" (intervalle {RN.fr(c['roi_ic'][0], 1)} à {RN.fr(c['roi_ic'][1], 1)} %)" if c['roi_ic'] else ''
        L.append(f"<li><b>{e(qui)}</b> : n = {c['n']} · {c['gagnes']} gagnés · prix moyen {RN.fr(c['prix_moyen'], 2)} · "
                 f"{'+' if c['net_unites'] >= 0 else '−'}{RN.fr(abs(c['net_unites']), 2)} u · ROI {'+' if c['roi_pct'] >= 0 else '−'}"
                 f"{RN.fr(abs(c['roi_pct']), 1)} %{e(ic)} · <span class=\"v\">{e(c['verdict'])}</span></li>")
    return tete + (f'<ul>{"".join(L)}</ul>' if L else '<p class="v">Aucun signal sur vraie ligne jugé avec son prix pour l\'instant.</p>')


# ------------------------------------------------------------------------------------------------ lecture
def lire_jsonl(cf, prefixe):
    tout = []
    for cle, _ in sorted(cf.list(prefixe)):
        if not cle.endswith('.jsonl'):
            continue
        try:
            tout += [json.loads(x) for x in (cf.get(cle) or b'').decode('utf-8').splitlines() if x.strip()]
        except ValueError:
            continue                                                # la rubrique ne fait que lire : une ligne abîmée ne bloque rien
    return tout


def contexte_nba(doc, fiche):
    """{id du match: {dom, ext, absents {code: [noms]}}} du document NBA, et {code: [profils]} de la fiche (lecture)."""
    M = {}
    for m in (doc or {}).get('matchs') or []:
        if not m.get('id'):
            continue
        J = m.get('joueurs') or {}
        M[m['id']] = {'dom': (m.get('dom') or {}).get('code'), 'ext': (m.get('ext') or {}).get('code'),
                      'absents': {(m.get(c) or {}).get('code'): [j.get('nom') for j in J.get(c) or [] if j.get('incertain') and j.get('nom')][:6]
                                  for c in ('dom', 'ext')}}
    P = {}
    for k, e in ((fiche or {}).get('eq') or {}).items():
        if isinstance(e, dict) and str(k).startswith('N:'):
            P[k[2:]] = [RE.LIBELLES_PROFIL.get(p, p) for p in e.get('p') or []]
    return M, P


# ------------------------------------------------------------------------------------------------ page
e = html.escape


def _s(x):
    return f'{x[0]}/{x[1]}' if x and len(x) > 1 and x[1] else '—'


def _heure(iso):
    d = RN._dt(iso)
    return d.astimezone(PO.PARIS).strftime('%d/%m %H:%M') if d else '—'


def _etat(j):
    if not j:
        return 'en attente', 'w'
    lab = {'reussi': ('✅ dans le sens du signal', 'ok'), 'manque': ('❌ contre', 'ko'), 'egal': ('➖ égal au seuil', 'w'),
           'ecarte': ('➖ écarté', 'w')}[j['issue']]
    return lab[0] + ('' if j.get('reel') is None else f" · réel {RN.fr(j['reel'])}"), lab[1]


def _cellule(k, v, large=False):
    cls = ' class="lg"' if large else ''
    return f'<div{cls}><i>{e(k)}</i><b>{e(v)}</b></div>'


def _ds(x, r):
    """1083 : une série dans le sens du signal — « sous 2,5 : 4 des 5 » (au lieu de « au-dessus : 1/5 »)."""
    return f'{RC.mot_seuil(r)} : {RC.des(x, r)}' if RC.dans_le_sens(x, r) else '—'


def carte(r, j, lib, extra, a=None):
    """Une carte de signal (lisible sur téléphone) — 1083 : la ligne de tête (ce que dit le signal), le type de seuil,
    le match (l'équipe du joueur d'abord), l'analyse et ce qui va contre, puis la grille des repères."""
    plus = r['sens'] == 'plus'
    c = r.get('contexte') or {}
    a = a if a is not None else (r.get('analyse') or {})
    ligne = RC.est_ligne(r)
    seuil = RN.fr(r['seuil']) + (' · vraie ligne' if ligne else f" · moyenne de la saison (moy. {RN.fr(r['moyenne'])})")
    cel = [_cellule('Seuil', seuil),
           _cellule('Projection', f"{RN.fr(r['projection'])} ({RN.fr(r['bas80'])}–{RN.fr(r['haut80'])})"),
           _cellule('Écart', f"{RC.signe(r['ecart'])} · relatif {RN.fr(r['ecart_relatif'], 2)}"),
           _cellule('5 derniers', _ds(c.get('d5'), r) + (f" · moy. {RN.fr(c['moy5'])}" if c.get('moy5') is not None else '')),
           _cellule('10 derniers', _ds(c.get('d10'), r) + (f" · moy. {RN.fr(c['moy10'])}" if c.get('moy10') is not None else '')),
           _cellule('Saison', f"{_ds(c.get('saison'), r)} · moy. {RN.fr(r['moyenne'])}")]
    f = c.get('face')
    if isinstance(f, dict):
        fv = _ds(f.get('serie'), r) + (f" · moy. {RN.fr(f['moyenne'])}" if f.get('moyenne') is not None else '') + (f" · depuis {f['depuis']}" if f.get('depuis') else '')
    else:
        fv = _ds(f, r)
    cel.append(_cellule("Face à l'adversaire", fv))
    extra = list(extra)
    tb = RC.table_txt(r)
    if tb:
        extra.append((f"Table « au moins {int(math.floor(r['seuil']) + 1)} »", tb.split(' : ', 1)[1]))
    cel += [_cellule(*x) for x in sorted(extra, key=lambda x: len(x) > 2 and x[2])]   # les cases larges à la fin
    etat, cls = _etat(j)
    P, K = RC.analyse(r, a)
    comp = f" · {RE.NOMS_COMP[r['comp']]}" if r.get('comp') in RE.NOMS_COMP else ''
    return (f'<article class="s st-{_cle_stat(r["stat"])}"><header><span class="sens {"p" if plus else "m"}">{"▲ plus" if plus else "▼ moins"}</span>'
            f'<span class="ty {"tl" if ligne else "tm"}">{"vraie ligne" if ligne else "moyenne"}</span>'
            f'<span class="rk">n° {r.get("rang", "?")}</span></header>'
            f'<h3 class="tt">{e(RC.tete(r, fleche=False))}</h3>'
            f'<p class="ts {"tl" if ligne else "tm"}">{e(RC.type_seuil(r))}</p>'
            f'<p class="mt">{e(RC.match_txt(r, a))}{e(comp)} · {e(_heure(r.get("debut")))} · <b>{e(lib.get(r["stat"], r["stat"]))}</b></p>'
            + (f'<p class="an">{e(" ".join(P))}</p>' if P else '')
            + f'<p class="ct{"" if K else " c0"}">{e(RC.contre_txt(K))}</p>'
            f'<div class="g">{"".join(cel)}</div><p class="et {cls}">{e(etat)}</p></article>')


def extra_nba(r, ctx_nba, profils, F, maintenant=None):
    c = r.get('contexte') or {}
    M = ctx_nba.get(r.get('match')) or {}
    out = []
    d = c.get('defense')
    prof = profils.get(r.get('adversaire')) or []
    pv = []
    if d:
        pv.append(f"défense : {d['rang']}e sur {d['equipes']} ({TIERS[d['tiers']]}) · contre ce type {_ds(d.get('serie'), r)}")
    if prof:
        pv.append(', '.join(prof))
    out.append(('Profil adversaire', ' · '.join(pv) or '—', True))
    if M.get('dom'):
        out.append(('Lieu', 'domicile' if r.get('equipe') == M['dom'] else 'extérieur'))
    ab = M.get('absents') or {}
    if ab.get(r.get('equipe')) or ab.get(r.get('adversaire')):
        out.append(('Absents', f"{', '.join(ab.get(r.get('equipe')) or []) or 'aucun'} / adv. : {', '.join(ab.get(r.get('adversaire')) or []) or 'aucun'}", True))
    if c.get('d20'):
        out.append(('20 derniers', _ds(c['d20'], r)))
    x = F.get(r['id'])
    if r.get('source_seuil') == 'ligne':
        if x is None:
            d = RN._dt(r.get('debut'))
            out.append(('Ligne de fin', 'pas encore relevée' if maintenant is None or d is None or d > maintenant
                        else 'non relevée avant le début'))
        else:
            k = clv(x)
            mot = {'favorable': '▲ favorable', 'defavorable': '▼ défavorable', 'nulle': '= nulle', None: 'non mesurée'}[k['issue']]
            v = ('plus proposée' if x.get('ligne_fin') is None else RN.fr(x['ligne_fin'])) + f' · CLV {mot}'
            if k['clv_prob'] is not None:
                v += f" ({'+' if k['clv_prob'] >= 0 else '−'}{RN.fr(abs(k['clv_prob']), 1)} pt)"
            out.append(('Ligne de fin', v))
    return out


def extra_eur(r):
    c = r.get('contexte') or {}
    out = []
    p = c.get('profil') or {}
    if p:
        m = p.get('mesures') or {}
        bouts = [', '.join(p.get('profils') or []) or 'aucun profil marqué']
        if m.get('trois_c'):
            bouts.append(f"3 pts concédés {RN.fr(m['trois_c'][0])}/match ({m['trois_c'][1]}e/{m['trois_c'][2]})")
        if m.get('rythme'):
            bouts.append(f"rythme {RN.fr(m['rythme'][0])} ({m['rythme'][1]}e/{m['rythme'][2]})")
        if p.get('serie'):
            bouts.append(f"contre ce profil {_ds(p['serie'], r)}")
        out.append(('Profil adversaire', ' · '.join(bouts), True))
    else:
        out.append(('Profil adversaire', '—'))
    li = c.get('lieu') or {}
    if li:
        out.append(('Lieu', f"{li.get('ici', '—')} · au même lieu {_ds(li.get('serie'), r)}" + (f" · moy. {RN.fr(li['moyenne'])}" if li.get('moyenne') is not None else '')))
    ab = c.get('absents') or {}
    out.append(('Absents', f"{', '.join(ab.get('equipe') or []) or 'aucun'} / adv. : {', '.join(ab.get('adversaire') or []) or 'aucun'}", True))
    return out


def du_jour(signaux, maintenant):
    """Les signaux des matchs à venir ou commencés depuis moins de 20 h (la nuit NBA reste « du jour » le lendemain à
    Paris) ; à défaut, ceux du dernier jour de détection."""
    S = [r for r in signaux if (RN._dt(r.get('debut')) or maintenant) >= maintenant - dt.timedelta(hours=20)]
    titre = 'Signaux du jour'
    if not S and signaux:
        dernier = max(str(r.get('jour')) for r in signaux)
        S = [r for r in signaux if str(r.get('jour')) == dernier]
        titre = f'Derniers signaux ({dernier})'
    return titre, sorted(S, key=lambda r: (-r.get('ecart_relatif', 0), -abs(r.get('ecart', 0)), r['id']))


def bloc_bilan(B, lib):
    L = []
    for c in B['cases']:
        qui = ('mis en avant' if c['montres'] else 'tous') if c['stat'] == 'toutes' else lib.get(c['stat'], c['stat'])
        tem = '—' if c['temoin'] is None else f"{RN.fr(c['temoin'], 0)} % (n = {c['temoin_n']})"
        L.append(f'<li><b>{"▲ plus" if c["sens"] == "plus" else "▼ moins"} · {e(qui)}</b> : {c["reussis"]}/{c["n"]} '
                 f'({RN.fr(c["taux"], 0)} %, intervalle {RN.fr(c["ic"][0], 0)}–{RN.fr(c["ic"][1], 0)} %) · témoin {e(tem)} · '
                 f'<span class="v">{e(c["verdict"])}</span></li>')
    tete = (f"<p>{B['figes']} figés · {B['juges']} jugés · {B['ecartes']} écartés · {B['egaux']} égaux · "
            f"{B['en_attente']} en attente</p>")
    return tete + (f'<ul>{"".join(L)}</ul>' if L else f"<p class=\"v\">Rien n'est conclu avant {CONCLUSION_MIN} cas : aucun signal jugé pour l'instant.</p>")


def bloc_bilan_seuil(BS, B_detail, europe=False, bascule=None):
    """1083 : le bilan de réussite séparé par type de seuil (vraie ligne / moyenne), puis le détail d'avant (tous types
    confondus, par sens et par statistique) replié."""
    out = []
    for g in (('moyenne',) if europe else ('ligne', 'moyenne')):
        G = BS[g]
        L = [RC.ligne_groupe(G)] + [RC.ligne_groupe(x, '▲ plus' if x['sens'] == 'plus' else '▼ moins') for x in G['sens']]
        note = ("La CLV des lignes (plus bas) ne porte que sur ce groupe." if g == 'ligne' else
                "Un signal sur moyenne ne peut pas être validé par la CLV : seul ce bilan contre le témoin s'applique.")
        out.append(f'<h3>{e(RC.NOMS_GROUPES[g])} <span class="rk">{G["figes"]} figés · {G["juges"]} jugés · '
                   f'{G["en_attente"]} en attente</span></h3><ul>{"".join(f"<li>{e(x)}</li>" for x in L)}</ul><p class="note">{e(note)}</p>')
    if europe:
        out.append('<p class="note">Seuil = vraie ligne : aucun signal en Europe (aucune ligne joueur relevée).</p>')
    elif BS.get('temoin_non_type'):
        out.append(f'<p class="note">Témoin : {BS["temoin_non_type"]} cas figés avant le paquet 1083 sans type de seuil noté '
                   '(comptés dans le détail ci-dessous, pas dans les témoins par type).</p>')
    if bascule:
        out.append(f'<p class="note v">{e(bascule["texte"])}</p>')
    return ''.join(out) + f'<details><summary>Détail tous types confondus (par sens et par statistique)</summary>{B_detail}</details>'


def bloc_clv(C, lib):
    tete = (f"<p>{C['avec_ligne']} signaux avec une vraie ligne · {C['mesures']} mesurés · {C['en_attente']} en attente · "
            f"{C['sans_ligne_de_fin']} sans ligne de fin · {C['plus_proposes']} plus proposés</p>")
    L = []
    for c in C['cases']:
        qui = 'tous' if c['stat'] == 'toutes' else lib.get(c['stat'], c['stat'])
        part = '—' if c['part_favorables'] is None else f"{RN.fr(c['part_favorables'], 0)} % des mouvements (intervalle {RN.fr(c['ic'][0], 0)}–{RN.fr(c['ic'][1], 0)} %)"
        prob = ('—' if c['clv_prob_moy'] is None else
                f"{'+' if c['clv_prob_moy'] >= 0 else '−'}{RN.fr(abs(c['clv_prob_moy']), 1)} pt (n = {c['clv_prob_n']}"
                + (f", intervalle {RN.fr(c['clv_prob_ic'][0], 1)} à {RN.fr(c['clv_prob_ic'][1], 1)}" if c['clv_prob_ic'] else '') + ')')
        L.append(f'<li><b>{"▲ plus" if c["sens"] == "plus" else "▼ moins"} · {e(qui)}</b> : n = {c["n"]} · '
                 f'{c["favorables"]} favorables, {c["defavorables"]} défavorables, {c["nulles"]} nulles · {e(part)} · '
                 f'en probabilité sans marge {e(prob)} · <span class="v">{e(c["verdict"])}</span></li>')
    return tete + (f'<ul>{"".join(L)}</ul>' if L else f"<p class=\"v\">Rien n'est conclu avant {CONCLUSION_MIN} cas : aucune CLV mesurée pour l'instant.</p>")


def liste_recents(signaux, J, lib, maintenant, exclus):
    limite = (maintenant.astimezone(PO.PARIS).date() - dt.timedelta(days=JOURS_LISTE)).isoformat()
    R = sorted((r for r in signaux if str(r.get('jour')) >= limite and r['id'] not in exclus and RC.complet(r)),
               key=lambda r: (str(r.get('jour')), -r.get('ecart_relatif', 0)), reverse=True)
    if not R:
        return ''
    L = []
    for r in R[:120]:
        etat, cls = _etat(J.get(r['id']))
        L.append(f'<li><span class="{"p" if r["sens"] == "plus" else "m"}">{"▲" if r["sens"] == "plus" else "▼"}</span> '
                 f'{e(str(r.get("jour")))} · {e(RC.tete(r, fleche=False))} · {"vraie ligne" if RC.est_ligne(r) else "moyenne"} · '
                 f'<span class="{cls}">{e(etat)}</span></li>')
    return f'<details><summary>Signaux des {JOURS_LISTE} derniers jours ({len(R)})</summary><ul class="l">{"".join(L)}</ul></details>'


CSS = ('*{box-sizing:border-box}body{font:15px/1.45 system-ui,sans-serif;margin:0;padding:12px;background:#0f1419;color:#e6e9ee;'
       'max-width:860px;margin:auto}h1{font-size:21px;margin:4px 0 6px}h2{font-size:17px;margin:18px 0 8px}'
       'p,li{color:#b9c1cc}.note{font-size:13px}input[name=o]{position:absolute;opacity:0;pointer-events:none}'
       'nav{display:flex;gap:8px;margin:12px 0;position:sticky;top:0;background:#0f1419;padding:6px 0;z-index:2}'
       'nav label{flex:1;text-align:center;padding:11px 6px;border:1px solid #2a3340;border-radius:10px;font-weight:700;cursor:pointer}'
       '#o-n:checked~nav label[for=o-n],#o-e:checked~nav label[for=o-e]{background:#2ee6ff;color:#0f1419;border-color:#2ee6ff}'
       '#p-e{display:none}#o-e:checked~#p-n{display:none}#o-e:checked~#p-e{display:block}'
       '.s{border:1px solid #2a3340;border-radius:12px;padding:10px;margin:10px 0;background:#151c24}'
       '.s header{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.s header b{font-size:16px;flex:1;min-width:0}'
       '.rk{font-size:12px;color:#8b95a3}.sens{font-size:12px;font-weight:700;padding:3px 7px;border-radius:7px}'
       '.sens.p{background:#123d2a;color:#7dff9a}.sens.m{background:#3d1224;color:#ff8fb8}.mt{margin:6px 0;font-size:13px}'
       '.g{display:grid;grid-template-columns:1fr 1fr;gap:6px}.g div{background:#0f1419;border-radius:8px;padding:6px 8px;min-width:0}'
       '.g i{display:block;font-style:normal;font-size:11px;color:#8b95a3}.g b{font-size:13px;font-weight:600;overflow-wrap:anywhere}.g .lg{grid-column:1/-1}'
       '.et{margin:8px 0 0;font-size:13px}.ok{color:#7dff9a}.ko{color:#ff8fb8}.w{color:#c9b46a}.v{color:#2ee6ff}'
       '.p{color:#7dff9a}.m{color:#ff8fb8}ul{padding-left:18px}li{margin:6px 0;font-size:14px}.l li{font-size:13px}'
       'details{margin:12px 0}summary{cursor:pointer;color:#e6e9ee;font-weight:600}.vide{border:1px dashed #2a3340;border-radius:12px;padding:12px}'
       # 1083 : ligne de tête, type de seuil, analyse, sections
       '.tt{font-size:16px;line-height:1.35;margin:8px 0 2px;color:#fff}.ts{margin:0 0 4px;font-size:12.5px;font-weight:600}'
       '.tl{color:#7fd4ff}.tm{color:#e0b85a}.ty{font-size:11px;font-weight:700;padding:3px 7px;border-radius:7px;background:#1d2733}'
       '.s header .rk{margin-left:auto}.an{margin:6px 0;font-size:13.5px;color:#d5dbe3}.ct{margin:0 0 8px;font-size:13px;color:#e8a3bd}'
       '.ct.c0{color:#8b95a3}'
       'h3{font-size:15px;margin:14px 0 6px}.sec>summary{font-size:15px;padding:10px;border:1px solid #2a3340;border-radius:10px;'
       'color:#e0b85a}.sec[open]>summary{margin-bottom:6px}')


def _cle_stat(st):
    return re.sub(r'[^a-z0-9]+', '-', str(st).lower()).strip('-') or 'x'


def filtres(cle, S, lib):
    """1162 (29/12/2026, Lucas : « un filtre pour retrouver plus facilement les rebonds, les points, toutes les catégories »)
    : une rangée de boutons « Tout · Points · Rebonds… » au-dessus des cartes. Sans JavaScript (la page est servie avec une
    politique de sécurité stricte) : des boutons radio cachés et une feuille de style qui masque les cartes des autres
    statistiques. Seules les statistiques présentes dans les signaux du jour, avec leur nombre."""
    n = {}
    for x in S:
        n[x['stat']] = n.get(x['stat'], 0) + 1
    if len(n) < 2:
        return ''
    ordre = sorted(n, key=lambda k: (-n[k], str(lib.get(k, k))))
    ids = [(f'f{cle}-tout', 'Tout', len(S), None)] + [(f'f{cle}-{_cle_stat(k)}', lib.get(k, k), n[k], _cle_stat(k)) for k in ordre]
    css = (f'.fi{{position:absolute;opacity:0;pointer-events:none}}.filtres{{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 12px}}'
           f'.filtres label{{border:1px solid #2a3340;border-radius:999px;padding:5px 11px;font-size:13px;cursor:pointer}}')
    for i, _, _, k in ids:
        css += f'#{i}:checked~.filtres label[for={i}]{{background:#2ee6ff;color:#0f1419;border-color:#2ee6ff}}'
        if k:
            css += f'#{i}:checked~.s:not(.st-{k}),#{i}:checked~* .s:not(.st-{k}){{display:none}}'
    return (f'<style>{css}</style>' + ''.join(f'<input type="radio" class="fi" name="f{cle}" id="{i}"{" checked" if k is None else ""}>'
                                              for i, _, _, k in ids)
            + '<div class="filtres">' + ''.join(f'<label for="{i}">{e(t)} ({c})</label>' for i, t, c, _ in ids) + '</div>')


def onglet(cle, titre_jour, S, J, lib, extra, B, clv_html, maintenant, tous, regle_txt, analyse_de=None, roi_html=''):
    """1083 : les signaux sur VRAIE LIGNE d'abord, puis la section repliée « Seuil = moyenne (non vérifiable par la
    CLV) » — ouverte s'il n'y a aucun signal sur ligne ; classement par écart relatif dans chaque section."""
    an = analyse_de or (lambda r: r.get('analyse') or {})
    Li, Mo = RC.sections(S)
    if not S:
        cartes = '<p class="vide">Aucun signal pour l\'instant : le radar examine chaque match une seule fois, avant son début.</p>'
    else:
        cartes = (filtres(cle, S, lib) + f'<h3 class="tl">Seuil = vraie ligne ({len(Li)})</h3>'
                  + (''.join(carte(r, J.get(r['id']), lib, extra(r), an(r)) for r in Li)
                     or '<p class="note">Aucun signal sur vraie ligne pour ces matchs.</p>')
                  + f'<details class="sec"{"" if Li else " open"}><summary>Seuil = moyenne (non vérifiable par la CLV) ({len(Mo)})</summary>'
                  + (''.join(carte(r, J.get(r['id']), lib, extra(r), an(r)) for r in Mo) or '<p class="note">Aucun.</p>')
                  + '</details>')
    return (f'<section id="p-{cle}"><h2>{e(titre_jour)} ({len(S)})</h2><p class="note">Chaque carte dit en tête ce que signifie le '
            f'signal, puis le type de seuil. Triés par écart relatif (écart entre la projection et le seuil, rapporté à la '
            f'fourchette « 8 fois sur 10 ») dans chaque section. Les séries ne sont que du contexte. {e(regle_txt)}</p>'
            f'{cartes}<h2>Bilan de réussite (contre le témoin)</h2>{B}<h2>CLV des lignes</h2>{clv_html}{roi_html}'
            f'{liste_recents(tous, J, lib, maintenant, {r["id"] for r in S})}</section>')


def page(nba, eur, C, ctx_nba, profils, F, maintenant, docs=None, env=None):
    """docs (1083) : {'nba': document, 'fiche_nba', 'surcouche_nba', 'eur', 'fiche_eur'} pour relire l'analyse des
    signaux figés avant 1083 ; env : l'environnement (variable de la règle de bascule)."""
    docs = docs or {}
    Jn = {l['id']: l for l in nba if l.get('type') == 'jugement'}
    Je = {l['id']: l for l in eur if l.get('type') == 'jugement'}
    Rn = [l for l in nba if l.get('type') == 'repere']
    Re = [l for l in eur if l.get('type') == 'signal']
    tn, Sn = du_jour([r for r in Rn if RC.complet(r)], maintenant)      # 1083 : une ligne abîmée ne compte pas
    te, Se = du_jour([r for r in Re if RC.complet(r)], maintenant)
    BSn = RC.bilan_par_seuil(nba, 'repere', sans_type='inconnu')
    Bn = bloc_bilan_seuil(BSn, bloc_bilan(RE.bilan(nba, RN.STATS, RN.REGLE, 'repere'), LIB_NBA), bascule=RC.bascule(BSn, env))
    Be = bloc_bilan_seuil(RC.bilan_par_seuil(eur, 'signal', sans_type='moyenne'), bloc_bilan(RE.bilan(eur), LIB_EUR), europe=True)

    def an_nba(r):
        return r.get('analyse') or RC.fallback_analyse(r, docs.get('nba'), 'N', docs.get('fiche_nba'), docs.get('surcouche_nba'))

    def an_eur(r):
        return r.get('analyse') or RC.fallback_analyse(r, docs.get('eur'), r.get('comp'), docs.get('fiche_eur'))
    clv_eur = ('<p class="vide">Pas de CLV en Europe : nos relevés ne contiennent aucune ligne joueur européenne (aucune '
               'collecte ajoutée). Le seuil européen est la moyenne de la saison ; seul le bilan de réussite s\'applique.</p>')
    quand = maintenant.astimezone(PO.PARIS).strftime('%d/%m/%Y %H:%M')
    return ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>🎯 Radar joueurs (privé)</title>'
            f'<style>{CSS}</style></head><body><h1>🎯 Radar joueurs</h1>'
            f'<p class="note">Privé · mis à jour le {e(quand)} (heure de Paris) · paquet {PAQUET}. Signaux suivis, figés avant le '
            "match puis jugés sur la feuille ; jamais un conseil. Rien n'est conclu avant 30 cas.</p>"
            '<input type="radio" name="o" id="o-n" checked><input type="radio" name="o" id="o-e">'
            f'<nav><label for="o-n">🏀 NBA ({len(Sn)})</label><label for="o-e">🇪🇺 Europe ({len(Se)})</label></nav>'
            + onglet('n', tn, Sn, Jn, LIB_NBA, lambda r: extra_nba(r, ctx_nba, profils, F, maintenant), Bn, bloc_clv(C, LIB_NBA), maintenant, Rn,
                     f'Règle NBA {RN.empreinte()} (paquet 1043) : seuil = vraie ligne quand elle existe, sinon moyenne de la saison.', an_nba,
                     ('<h2>Résultat au prix relevé (vraies lignes)</h2>' + bloc_roi(C['roi'], LIB_NBA)) if C.get('roi') else '')
            + onglet('e', te, Se, Je, LIB_EUR, extra_eur, Be, clv_eur, maintenant, Re,
                     f'Règle Europe {RE.empreinte()} (paquet 1076) : EuroLeague et EuroCup, seuil = moyenne de la saison.', an_eur)
            + '</body></html>')


# ------------------------------------------------------------------------------------------------ passage
def _json(cf, cle):
    try:
        d = json.loads(cf.get(cle) or b'{}')
        return d if isinstance(d, dict) else {}
    except (ValueError, TypeError):
        return {}


def construire(cf, maintenant=None, journal=print):
    """Lit les journaux, calcule la CLV, écrit la page privée et le bilan CLV. `journal` : des NOMBRES seulement."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    nba = lire_jsonl(cf, RN.PREFIXE_JOURNAL)
    eur = lire_jsonl(cf, RE.PREFIXE_JOURNAL)
    fins = lire_jsonl(cf, PREFIXE_CLV)
    F = {}
    for x in fins:
        if x.get('type') == 'ligne_fin':
            F.setdefault(x.get('id'), x)
    C = bilan_clv(nba, fins, maintenant)
    C['roi'] = bilan_roi(nba, fins)                                  # 1163 : information, recalculée sur tout l'historique
    doc_nba, fiche_nba = _json(cf, CLE_DOC_NBA), _json(cf, CLE_FICHE_NBA)
    ctx_nba, profils = contexte_nba(doc_nba, fiche_nba)
    docs = {'nba': doc_nba, 'fiche_nba': fiche_nba, 'surcouche_nba': _json(cf, CLE_SURCOUCHE_NBA),   # 1083 : lus seulement
            'eur': _json(cf, RE.CLE_DOC), 'fiche_eur': _json(cf, RE.CLE_FICHE)}
    html_ = page(nba, eur, C, ctx_nba, profils, F, maintenant, docs)
    cf.put(CLE_PAGE, html_.encode('utf-8'), content_type='text/html; charset=utf-8')
    cf.put(CLE_BILAN_CLV, json.dumps({'maj': maintenant.isoformat(timespec='seconds'), 'paquet': PAQUET, 'bilan': C},
                                     ensure_ascii=False).encode('utf-8'), content_type='application/json; charset=utf-8')
    n_n = sum(1 for l in nba if l.get('type') == 'repere')
    n_e = sum(1 for l in eur if l.get('type') == 'signal')
    journal(f'radar joueurs (rubrique privée) : NBA {n_n} signaux figés, Europe {n_e} signaux figés, '
            f"CLV {C['mesures']} mesurée(s) sur {C['avec_ligne']} avec ligne")
    return C


def main(argv):
    args = argv[1:]
    cf = RN.Dossier(args[args.index('--local') + 1]) if '--local' in args else PO._coffre()
    if cf is None:
        print('::warning::radar joueurs (rubrique privée) : coffre R2 indisponible, rien fait')
        return 0
    try:
        construire(cf)
    except Exception as x:  # noqa: BLE001 — journal public : le type de l'erreur seulement
        print(f'::warning::radar joueurs (rubrique privée) : erreur {type(x).__name__}')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
