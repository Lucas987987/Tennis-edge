#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_consensus.py — QUELLE EST LA MEILLEURE « COTE JUSTE » ? (05/12/2026, paquet 716, Lucas : « il y a des études sur
les consensus de modèle qui regroupent plusieurs books »).

PRIVÉ (Telegram privé ; journal public : des nombres seulement). L'ALGO N'EST PAS CONCERNÉ : il reste indépendant des
cotes. Cette étude sert la couche privée (carte de la valeur, CLV) : la probabilité juste contre laquelle on mesure.

DONNÉES : nos courbes (parts/hist_book_*, tous les books relevés, toutes les partitions restaurées) ; dernière cote avant
le début (clôture) ; résultat : règlement OddsPapi (resultats_oddspapi.json, même orientation que les courbes), à
défaut nos résultats (pronostics_resultats.json). Abandons et forfaits écartés.

LES ESTIMATIONS COMPARÉES, sur les MÊMES matchs (au moins MIN_BOOKS books en plus de Pinnacle) :
  pinnacle        Pinnacle, marge retirée proportionnellement (notre référence actuelle)
  pinnacle_shin   Pinnacle, marge retirée par la méthode de Shin (tient compte du biais favori-outsider)
  moyenne         moyenne des probabilités de tous les books (Kaunitz et al. 2017)
  mediane         médiane des books
  ponderee        moyenne pondérée par 1 / marge² (un book qui marge peu pèse plus)
  moyenne_shin    moyenne des probabilités de Shin de tous les books

RÈGLE FIXÉE AVANT DE CALCULER (05/12/2026, 23 h 20)
  1. Mesure : log loss du vainqueur (et Brier), circuit par circuit, sur les mêmes matchs.
  2. Une estimation ne REMPLACE la référence (pinnacle) que si, sur CHAQUE moitié de la période (dates triées, coupe à
     la médiane), elle fait mieux, avec au moins 1 000 matchs par moitié et un écart apparié de plus de 2 erreurs types
     sur l'ensemble. Sinon : on garde Pinnacle. Rien d'autre n'est conclu.
  3. Écarts des books français au consensus (descriptif ; 06/12 : séparés selon que leur dernière cote est fraîche,
     ≤ 30 min avant le début, ou ancienne — peut-être plus proposée — et par tranche de cote) : part des côtés où le book paie PLUS que la cote juste de la
     meilleure estimation, écart moyen, gain réel au prix du book (affiché, jamais jugé : la CLV seule valide un pari, et
     elle demande des prix relevés AVANT la clôture — ce sera l'alerte en direct).
Usage : python simulateur/etude_consensus.py [racine] [--telegram]
"""
import datetime as dt
import glob
import gzip
import json
import math
import os
import statistics as st
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
MIN_BOOKS = 4
N_MOITIE = 1000
FR = ('winamax.fr', 'unibet.fr', 'pmu', 'bet365.fr')
ESTIMATIONS = ('pinnacle', 'pinnacle_shin', 'moyenne', 'mediane', 'ponderee', 'moyenne_shin')


def juste(h, a):
    return (1 / h) / (1 / h + 1 / a)


def shin(h, a):
    """Probabilité de home par la méthode de Shin (deux issues) : z tel que les probabilités somment à 1."""
    pi = (1 / h, 1 / a)
    S = sum(pi)
    if S <= 1:
        return juste(h, a)

    def somme(z):
        return sum((math.sqrt(z * z + 4 * (1 - z) * x * x / S) - z) / (2 * (1 - z)) for x in pi)
    lo, hi = 0.0, 0.5
    for _ in range(60):
        z = (lo + hi) / 2
        if somme(z) > 1:
            lo = z
        else:
            hi = z
    z = (lo + hi) / 2
    p = [(math.sqrt(z * z + 4 * (1 - z) * x * x / S) - z) / (2 * (1 - z)) for x in pi]
    return p[0] / (p[0] + p[1])


def circuit(t):
    t = str(t or '')
    return 'CH' if 'Challenger' in t else 'WTA' if ('WTA' in t or 'Women' in t) else 'ITF' if 'ITF' in t else 'ATP'


def charger_cotes(racine):
    """{fixture: {'uid', 'jour', 'circuit', 'home', 'books': {book: (h, a)}}} — dernière cote avant le début."""
    M = {}
    for p in sorted(glob.glob(os.path.join(racine, 'parts', 'hist_book_*'))):
        if p.endswith('.gz') and os.path.exists(p[:-3]):
            continue
        try:
            f = gzip.open(p, 'rt', encoding='utf-8') if p.endswith('.gz') else open(p, encoding='utf-8')
            with f:
                for l in f:
                    try:
                        r = json.loads(l)
                    except ValueError:
                        continue
                    fid, b = r.get('fixture_id'), r.get('book')
                    ct = str(r.get('commence_time') or '')[:19]
                    if not fid or not b or not ct:
                        continue
                    def der(c):
                        pts = [q for q in c or [] if q and len(q) > 1 and q[1] and str(q[0])[:19] < ct]
                        try:
                            v = float(pts[-1][1]) if pts else None
                        except (TypeError, ValueError):
                            return None, None
                        return (v, str(pts[-1][0])[:19]) if v and v > 1 else (None, None)
                    (h, th), (a, ta) = der(r.get('home_curve')), der(r.get('away_curve'))
                    if not h or not a or not (1.0 < 1 / h + 1 / a < 1.4):
                        continue
                    x = M.setdefault(fid, {'uid': r.get('uid'), 'jour': ct[:10], 'circuit': circuit(r.get('tournament')),
                                           'home': r.get('home'), 'books': {}, 'age': {}})
                    x['books'].setdefault(b, (h, a))
                    try:                                      # 716 : âge de la dernière cote (minutes avant le début)
                        d0 = dt.datetime.fromisoformat(ct)
                        x['age'].setdefault(b, max((d0 - dt.datetime.fromisoformat(t)).total_seconds() / 60 for t in (th, ta)))
                    except (TypeError, ValueError):
                        pass
        except (OSError, EOFError):
            continue
    return M


def charger_resultats(racine):
    """({fixture: 1 si home gagne / 0}, {uid: (1/0, nom du home)})."""
    F, U = {}, {}
    try:
        with open(os.path.join(racine, 'resultats_oddspapi.json'), encoding='utf-8') as f:
            for fid, r in (json.load(f) or {}).items():
                if isinstance(r, dict) and not r.get('void') and r.get('winner') in ('home', 'away'):
                    F[str(fid)] = 1 if r['winner'] == 'home' else 0
    except (OSError, ValueError):
        pass
    try:
        with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
            for m in json.load(f).get('matchs') or []:
                g = (m.get('reel') or {})
                if g.get('gagnant') in ('home', 'away') and not g.get('interrompu'):
                    U[m['uid']] = (1 if g['gagnant'] == 'home' else 0, m.get('home'))
    except (OSError, ValueError):
        pass
    return F, U


def estimations(books):
    """{estimation: p_home} ou None si Pinnacle absent ou trop peu de books."""
    if 'pinnacle' not in books or len(books) - 1 < MIN_BOOKS:
        return None
    h, a = books['pinnacle']
    P = [juste(*v) for v in books.values()]
    w = [1 / max(1 / v[0] + 1 / v[1] - 1, 0.005) ** 2 for v in books.values()]
    return {'pinnacle': juste(h, a), 'pinnacle_shin': shin(h, a), 'moyenne': st.mean(P), 'mediane': st.median(P),
            'ponderee': sum(p * x for p, x in zip(P, w)) / sum(w),
            'moyenne_shin': st.mean(shin(*v) for v in books.values())}


def ll(p, y):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -math.log(p if y else 1 - p)


def lignes(M, F, U):
    out = []
    for fid, x in M.items():
        y = F.get(str(fid))
        if y is None and x.get('uid') in U:
            yy, nom = U[x['uid']]
            if nom and x.get('home') and nom != x['home']:
                yy = 1 - yy                                       # orientation inversée dans nos résultats
            y = yy
        if y is None:
            continue
        E = estimations(x['books'])
        if E:
            out.append({'jour': x['jour'], 'circuit': x['circuit'], 'y': y, 'E': E, 'books': x['books'],
                        'age': x.get('age') or {}})
    return out


def comparer(L):
    """Par circuit : log loss et Brier de chaque estimation, écart apparié à Pinnacle (moyenne, erreur type), par moitié."""
    res = {}
    for c in sorted({x['circuit'] for x in L}) + ['tous']:
        S = sorted((x for x in L if c == 'tous' or x['circuit'] == c), key=lambda x: x['jour'])
        if not S:
            continue
        coupe = S[len(S) // 2]['jour']
        r = {'matchs': len(S), 'coupe': coupe, 'estimations': {}}
        for k in ESTIMATIONS:
            d = [ll(x['E'][k], x['y']) - ll(x['E']['pinnacle'], x['y']) for x in S]
            m = st.mean(d)
            se = st.stdev(d) / math.sqrt(len(d)) if len(d) > 1 else None
            moit = []
            for part in ([x for x in S if x['jour'] < coupe], [x for x in S if x['jour'] >= coupe]):
                if part:
                    moit.append({'n': len(part), 'ecart': round(st.mean(ll(x['E'][k], x['y']) - ll(x['E']['pinnacle'], x['y'])
                                                                     for x in part), 5)})
            ok = bool(k != 'pinnacle' and se is not None and m < -2 * se and len(moit) == 2
                      and all(q['n'] >= N_MOITIE and q['ecart'] < 0 for q in moit))
            r['estimations'][k] = {'log_loss': round(st.mean(ll(x['E'][k], x['y']) for x in S), 5),
                                   'brier': round(st.mean((x['E'][k] - x['y']) ** 2 for x in S), 5),
                                   'ecart_pinnacle': round(m, 5), 'erreur_type': round(se, 5) if se else None,
                                   'moities': moit, 'remplace_pinnacle': ok}
        res[c] = r
    return res


FRAIS_MIN = 30          # une cote relevée plus de 30 min avant le début n'était peut-être plus proposée


def ecarts_fr(L, cle):
    """Pour chaque book français : côtés où il paie plus que la cote juste `cle` (fréquence, écart, gain réel), selon
    que sa dernière cote est FRAÎCHE (≤ FRAIS_MIN minutes avant le début, Pinnacle aussi) ou ANCIENNE (peut-être plus
    proposée : une cote figée pendant que Pinnacle bouge paraît « généreuse » sans l'être), et par tranche de cote."""
    out = {}
    for b in FR:
        n = au_dessus = 0
        par = {}
        for x in L:
            if b not in x['books']:
                continue
            age = max((x.get('age') or {}).get(b, 1e9), (x.get('age') or {}).get('pinnacle', 1e9))
            fraich = 'fraiche' if age <= FRAIS_MIN else 'ancienne'
            ph = x['E'][cle]
            for cote, p, gagne in ((x['books'][b][0], ph, x['y']), (x['books'][b][1], 1 - ph, 1 - x['y'])):
                n += 1
                e = cote * p - 1
                if e > 0:
                    au_dessus += 1
                    tr = '< 1,6' if cote < 1.6 else '1,6–2,5' if cote < 2.5 else '2,5–4' if cote < 4 else '≥ 4'
                    for k in (fraich, f'{fraich} · cote {tr}'):
                        q = par.setdefault(k, [[], []])
                        q[0].append(e)
                        q[1].append(cote * gagne - 1)
        if n:
            det = {k: {'paris': len(g), 'ecart_moyen_pct': round(100 * st.mean(e), 2),
                       'gain_reel_pct': round(100 * st.mean(g), 1) if len(g) >= 30 else None}
                   for k, (e, g) in sorted(par.items())}
            tous_g = [g for k, (e, gg) in par.items() if k in ('fraiche', 'ancienne') for g in gg]
            tous_e = [v for k, (ee, g) in par.items() if k in ('fraiche', 'ancienne') for v in ee]
            out[b] = {'cotes': n, 'au_dessus_pct': round(100 * au_dessus / n, 2),
                      'ecart_moyen_pct': round(100 * st.mean(tous_e), 2) if tous_e else None,
                      'gain_reel_pct': round(100 * st.mean(tous_g), 1) if len(tous_g) >= 30 else None,
                      'paris': len(tous_g), 'detail': det}
    return out


def message(doc):
    L = ['<b>🧮 Quelle cote juste ? Consensus des books (privé)</b>',
         f"<i>{doc['matchs']} matchs avec résultat et au moins {MIN_BOOKS} books en plus de Pinnacle. Log loss : plus "
         "bas = mieux. Une estimation ne remplace Pinnacle que si elle fait mieux sur chaque moitié (≥ 1 000 matchs) "
         "et de plus de 2 erreurs types.</i>"]
    for c, r in doc['comparaison'].items():
        L.append(f"\n<b>{c}</b> ({r['matchs']} matchs, coupe au {r['coupe']})")
        for k, e in sorted(r['estimations'].items(), key=lambda kv: kv[1]['log_loss']):
            L.append(f"  {k} : {e['log_loss']:.4f}" + ('' if k == 'pinnacle' else f" (écart {e['ecart_pinnacle']:+.4f} ± "
                     f"{2 * (e['erreur_type'] or 0):.4f})") + (' ✅ remplace Pinnacle' if e['remplace_pinnacle'] else ''))
    L.append(f"\n<b>Books français face à la cote juste « {doc['reference']} »</b> (clôture)")
    for b, e in doc['books_fr'].items():
        L.append(f"  {b} : paie plus que la cote juste sur {e['au_dessus_pct']} % des côtés ({e['cotes']})"
                 + (f", de {e['ecart_moyen_pct']} % en moyenne" if e['ecart_moyen_pct'] is not None else '')
                 + (f" · gain réel {e['gain_reel_pct']:+.1f} % sur {e['paris']} (affiché, pas jugé)" if e['gain_reel_pct'] is not None else ''))
        for k, d in (e.get('detail') or {}).items():
            L.append(f"      {k} : {d['paris']} côtés, +{d['ecart_moyen_pct']} %"
                     + (f", gain réel {d['gain_reel_pct']:+.1f} %" if d['gain_reel_pct'] is not None else ''))
    L.append('\n<i>Rien ne change dans l\'algo : il reste indépendant des cotes. Ceci sert la carte de la valeur et la CLV.</i>')
    return '\n'.join(L)


def construire(racine='.'):
    M = charger_cotes(racine)
    F, U = charger_resultats(racine)
    L = lignes(M, F, U)
    comp = comparer(L)
    tous = (comp.get('tous') or {}).get('estimations') or {}
    ref = next((k for k, e in sorted(tous.items(), key=lambda kv: kv[1]['log_loss']) if e.get('remplace_pinnacle')),
               'pinnacle')
    return {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'matchs_cotes': len(M),
            'matchs': len(L), 'comparaison': comp, 'reference': ref, 'books_fr': ecarts_fr(L, ref)}


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    racine = args[0] if args else '.'
    doc = construire(racine)
    print(f"Consensus : {doc['matchs_cotes']} matchs cotés, {doc['matchs']} avec résultat et assez de books.")
    sortie = os.environ.get('ETUDE_CONSENSUS_SORTIE')
    if sortie:
        with open(sortie, 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
    if '--telegram' in argv and os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID'):
        import telegram_envoi as TE
        if TE.envoyer(message(doc), html=True):
            print('Consensus : envoyé sur le Telegram privé.')
    import telegram_envoi as TE_
    if not TE_.journal_public():
        print(message(doc))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
