#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tops.py — LES TOPS DE LA SAISON (03/12/2026, paquet 657, Lucas : « une rubrique TOP avec différentes catégories »,
après un classement « joueurs ayant reçu le plus d'aces en 2026 » vu sur X).

INFORMATION DESCRIPTIVE : statistiques réelles de nos feuilles de match (TennisApi, corrigées par le point par point comme
partout sur le site) ; rien n'entre dans le % de l'algo, aucune cote, aucun pari.
Saison = l'année en cours (l'année précédente tant que l'année en cours a moins de 300 matchs sur le circuit).
Circuits : ATP, WTA, Challenger — TABLEAU PRINCIPAL seulement (qualifications, Coupe Davis, BJK Cup, ITF exclus).
Matchs comptés : terminés normalement (abandons et forfaits exclus) ; les statistiques ne comptent que les matchs dont la
feuille est complète et cohérente (feuilles.detail).
Catégories : voir CATEGORIES (top 15, avec un minimum de matchs pour les taux et les moyennes).
659 : les tops en % et les breaks par match sont classés selon l'écart à l'attendu vu les adversaires (voir AJUSTES).
661 : l'attendu vient du MODÈLE DE L'ALGO (simulateur/ajustement.py, export profils_service.json['ajuste']) — le même
niveau service / retour de chaque adversaire, par circuit et surface, que celui de la simulation (voir attendus_modele).

Usage : python scripts/tops.py sortie.json [racine]
Journal public : des comptes seulement, jamais de noms.
"""
import collections
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

TOP_N = 15
MIN_MATCHS = 25            # taux et moyennes : au moins 25 matchs avec feuille (659 : 15 → 25, Lucas)
MIN_MATCHS_PCT_V = 25      # % de victoires : au moins 25 matchs
# 659 (Lucas : « ce genre de stat est-il comparable ? Il joue le même niveau ou pas ») — les tops en % (1re balle, jeux de
# service, retour, balles de break) et les breaks par match sont CLASSÉS SELON L'ÉCART À L'ATTENDU vu les adversaires
# affrontés : pour chaque match, ce que ses adversaires concèdent (ou gagnent) d'habitude sur la saison, ramené vers la
# moyenne du circuit quand l'adversaire a peu joué (K_* : équivalent de points ou de jeux ajoutés à la moyenne).
# Le vrai pourcentage reste affiché. Les totaux (aces, aces reçus, victoires) ne sont pas corrigés.
AJUSTES = ('p1', 'js', 'ret', 'bs', 'breaks_pm')
K_POINTS, K_JEUX, K_BALLES = 300, 30, 20
# 661 (Lucas : « Oui fais le ») — l'attendu de chaque match = ce qu'un joueur MOYEN obtiendrait face à cet adversaire,
# sur ce circuit et cette surface, selon le modèle de l'algo (ajustement.Ajuste.taux avec '__moyen__' de notre côté) :
#   1re balle : w1 ; service : p = f·w1 + (1−f)(1−d)·w2j ; jeu de service : tenue(p) ; balle de break : p ;
#   retour : 1 − p de l'adversaire au service ; breaks : 1 − tenue(p de l'adversaire).
# Le modèle est appris sur l'archive (autre source que nos feuilles) : chaque catégorie est RECENTRÉE par circuit pour que
# l'écart moyen du circuit soit nul (même référence que nos feuilles). Adversaire inconnu du modèle → repli sur la méthode
# 659 (moyennes de saison) pour ce match.
MODELE = os.path.join('simulateur', 'profils_service.json')
FICHIER_RANGS = 'tops_rangs.json'   # 662 : rang de chaque joueur dans chaque catégorie (pages joueurs, non servi)
MIN_TB = 10                # tie-breaks : au moins 10 joués
MIN_BP = 40                # balles de break sauvées : au moins 40 balles de break à défendre
MIN_SAISON = 300           # matchs du circuit pour retenir l'année en cours
CIRCUITS = {'ATP': 'ATP', 'WTA': 'WTA', 'Challenger': 'CH'}

# clé : (classement par, minimum, ordre décroissant)
CATEGORIES = ('aces', 'aces_recus', 'aces_pm', 'p1', 'js', 'ret', 'bs', 'breaks_pm', 'df_pm', 'victoires', 'pct_v', 'tb',
              'nerfs')   # 710 : nerfs (scripts/pression.py)


def principal(r):
    t = str(r.get('tour') or '').lower()
    return 'qualif' not in t


def _sets(r, cote):
    return (r.get('score_home') if cote == 0 else r.get('score_away')) or {}


def tie_breaks(r):
    """[(gagné par home ?)] pour chaque set 7-6 / 6-7."""
    a, b = _sets(r, 0).get('sets') or [], _sets(r, 1).get('sets') or []
    return [x > y for x, y in zip(a, b) if {x, y} == {6, 7}]


def matchs_saison(racine, annee):
    """Feuilles de l'année (récentes prioritaires sur l'archive), dédoublonnées par identifiant."""
    import feuilles as FE
    R = {}
    for r in FE.lire_archive(racine):
        if str(r.get('jour') or '').startswith(str(annee)):
            R[r.get('id')] = r
    for r in FE.lire(racine):
        if str(r.get('jour') or '').startswith(str(annee)):
            R[r.get('id')] = r
    return [r for k, r in R.items() if k is not None]


def accumuler(R, racine='.'):
    """{circuit: {id: compteurs}} et le nombre de matchs comptés par circuit."""
    import feuilles as FE
    P = FE.points(racine)
    J, N = {}, {}
    for r in R:
        c = CIRCUITS.get(r.get('categorie'))
        if not c or not principal(r) or r.get('vainqueur') not in (1, 2):
            continue
        if str((r.get('statut') or {}).get('texte') or '').lower() not in ('ended', 'finished', 'terminé'):
            continue                                                 # abandons, forfaits
        m = FE.en_match(r, r.get('jeux') or P.get(r.get('id')))
        if not m:
            continue
        N[c] = N.get(c, 0) + 1
        det = m.get('detail')
        cotes = (r['home'], r['away'])
        gagnant = 0 if r['vainqueur'] == 1 else 1
        tbs = tie_breaks(r)
        for i in (0, 1):
            j = cotes[i] or {}
            if j.get('id') is None:
                continue
            a = J.setdefault(c, {}).setdefault(j['id'], {'nom': j.get('nom') or '', 'pays': j.get('pays') or '',
                                                          'mt': 0, 'vt': 0, 'm': 0, 'v': 0, 'ace': 0, 'ace_r': 0, 'df': 0,
                                                          'svpt': 0, 'in1': 0, 'w1': 0, 'w2': 0, 'sg': 0, 'sg_perdus': 0,
                                                          'bpf': 0, 'bps': 0, 'br': 0, 'r_pts': 0, 'r_gagnes': 0,
                                                          'tbg': 0, 'tbp': 0, 'r1_pts': 0, 'r1_gagnes': 0, 'rg': 0,
                                                          'bpo': 0, 'adv': []})
            a['mt'] += 1
            a['vt'] += int(i == gagnant)
            for g in tbs:
                won = g if i == 0 else not g
                a['tbg' if won else 'tbp'] += 1
            if not det:
                continue
            moi, lui = (det['w'], det['l']) if i == gagnant else (det['l'], det['w'])
            svpt, in1, w1, w2, ace, df, bpf, bps, sg = moi
            o_svpt, o_in1, o_w1, o_w2, o_ace, _, o_bpf, o_bps, o_sg = lui
            sg_ok = sg if sg and 0 <= bpf - bps <= sg else 0
            osg_ok = o_sg if o_sg and 0 <= o_bpf - o_bps <= o_sg else 0
            a['r1_pts'] += o_in1
            a['r1_gagnes'] += o_in1 - o_w1
            a['rg'] += osg_ok
            a['bpo'] += o_bpf
            adv = cotes[1 - i] or {}
            a['adv'].append((adv.get('id'), in1, sg_ok, o_svpt, bpf, osg_ok, adv.get('nom') or '',
                             FE.surface_de(r.get('surface'))))
            a['m'] += 1
            a['v'] += int(i == gagnant)
            a['ace'] += ace
            a['ace_r'] += o_ace
            a['df'] += df
            a['svpt'] += svpt
            a['in1'] += in1
            a['w1'] += w1
            a['w2'] += w2
            a['bpf'] += bpf
            a['bps'] += bps
            if sg and 0 <= bpf - bps <= sg:
                a['sg'] += sg
                a['sg_perdus'] += bpf - bps
            a['br'] += max(0, o_bpf - o_bps)
            a['r_pts'] += o_svpt
            a['r_gagnes'] += o_svpt - o_w1 - o_w2
    return J, N


def taux_adversaires(Jc):
    """659 : ce que chaque joueur concède ou gagne d'habitude sur la saison, ramené vers la moyenne du circuit :
    r1 = % de points gagnés au retour d'une 1re balle, brk = % de jeux de retour breakés, srv = % de points gagnés au
    service, conv = % de balles de break converties, perdus = % de jeux de service perdus."""
    def tot(n, d):
        return sum(a[n] for a in Jc.values()), sum(a[d] for a in Jc.values())
    defs = {'r1': (('r1_gagnes', 'r1_pts'), K_POINTS), 'brk': (('br', 'rg'), K_JEUX),
            'conv': (('br', 'bpo'), K_BALLES), 'perdus': (('sg_perdus', 'sg'), K_JEUX)}
    moy = {}
    for k, ((n, d), _) in defs.items():
        a, b = tot(n, d)
        moy[k] = a / b if b else 0.0
    a, b = sum(x['w1'] + x['w2'] for x in Jc.values()), sum(x['svpt'] for x in Jc.values())
    moy['srv'] = a / b if b else 0.0
    T = {}
    for i, x in Jc.items():
        t = {k: (x[n] + K * moy[k]) / (x[d] + K) for k, ((n, d), K) in defs.items()}
        t['srv'] = (x['w1'] + x['w2'] + K_POINTS * moy['srv']) / (x['svpt'] + K_POINTS)
        T[i] = t
    return T, moy


def attendus(a, T, moy):
    """Valeurs attendues vu les adversaires affrontés (mêmes dénominateurs que les vraies valeurs)."""
    e = {'p1': 0.0, 'js': 0.0, 'ret': 0.0, 'bs': 0.0, 'br': 0.0}
    for x in a['adv']:
        adv, in1, sg, o_svpt, bpf, o_sg = x[:6]
        t = T.get(adv, moy)
        e['p1'] += in1 * (1 - t['r1'])
        e['js'] += sg * (1 - t['brk'])
        e['ret'] += o_svpt * (1 - t['srv'])
        e['bs'] += bpf * (1 - t['conv'])
        e['br'] += o_sg * t['perdus']
    return e


def tenue(p):
    """Probabilité de gagner un jeu de service quand on gagne chaque point avec la probabilité p."""
    q = 1 - p
    return p ** 4 * (1 + 4 * q + 10 * q * q) + 20 * p ** 3 * q ** 3 * p * p / (1 - 2 * p * q)


def p_service(t):
    return t['f'] * t['w1'] + (1 - t['f']) * (1 - t['d']) * t['w2j']


def charger_modele(racine='.'):
    """(modèle, clé) : le modèle ajusté de l'algo et la clé d'un nom (alias du classement, comme les pronostics) ;
    (None, None) si absent."""
    try:
        import ajustement as AJ
        import elo as E
        with open(os.path.join(racine, MODELE), encoding='utf-8') as f:
            doc = json.load(f).get('ajuste')
        if not doc:
            return None, None
        A = AJ.importer(doc)
    except Exception:  # noqa: BLE001
        return None, None
    alias = {}
    try:
        with open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8') as f:
            alias = dict(json.load(f).get('alias') or {})
    except Exception:  # noqa: BLE001
        pass

    def cle(nom):
        k = E.cle(nom) if nom else ''
        return alias.get(k, k)
    return A, cle


def attendus_modele(a, c, A, cle, T, moy, cache=None):
    """661 : attendus de chaque match selon le modèle de l'algo (joueur moyen face à cet adversaire, sur ce circuit et
    cette surface) ; adversaire inconnu du modèle → repli 659 pour ce match. Renvoie (e, matchs au modèle)."""
    e = {'p1': 0.0, 'js': 0.0, 'ret': 0.0, 'bs': 0.0, 'br': 0.0}
    n_mod = 0
    cache = {} if cache is None else cache
    for x in a['adv']:
        adv, in1, sg, o_svpt, bpf, o_sg = x[:6]
        nom, surf = (x[6], x[7]) if len(x) >= 8 else ('', 'Hard')
        k = cle(nom) if (A is not None and nom) else None
        if k and A.connu(k):
            if (k, surf) not in cache:
                moi = A.taux('__moyen__', k, c, surf)         # un joueur moyen au service face à lui
                lui = A.taux(k, '__moyen__', c, surf)         # lui au service face à un joueur moyen
                cache[(k, surf)] = (moi['w1'], p_service(moi), p_service(lui))
            w1, sp, sp_o = cache[(k, surf)]
            e['p1'] += in1 * w1
            e['js'] += sg * tenue(sp)
            e['bs'] += bpf * sp
            e['ret'] += o_svpt * (1 - sp_o)
            e['br'] += o_sg * (1 - tenue(sp_o))
            n_mod += 1
        else:
            r = attendus(dict(a, adv=[x]), T, moy)
            for kk in e:
                e[kk] += r[kk]
    return e, n_mod


def recentrer(Jc, E_):
    """Décalage par catégorie pour que l'écart moyen du circuit soit nul (attendu total = réel total)."""
    reel = {'p1': ('w1', 'in1'), 'js': (None, 'sg'), 'ret': ('r_gagnes', 'r_pts'), 'bs': ('bps', 'bpf'), 'br': ('br', 'rg')}
    dec = {}
    for k, (n, d) in reel.items():
        den = sum(a[d] for a in Jc.values() if a['m'])
        if k == 'js':
            vrai = sum(a['sg'] - a['sg_perdus'] for a in Jc.values() if a['m'])
        else:
            vrai = sum(a[n] for a in Jc.values() if a['m'])
        att = sum(E_[i][k] for i, a in Jc.items() if a['m'] and i in E_)
        dec[k] = (vrai - att) / den if den else 0.0
    return dec


def _r(x, d=1):
    return round(x, d)


def valeurs(a, e=None):
    """{catégorie: (valeur de classement, texte secondaire)} ; absente si le minimum n'est pas atteint.
    e : valeurs attendues vu les adversaires (attendus) ; présentes → les catégories AJUSTES sont classées par l'écart."""
    v = {}
    m = a['m']
    if m:
        v['aces'] = (a['ace'], {'m': m, 'pm': _r(a['ace'] / m)})
        v['aces_recus'] = (a['ace_r'], {'m': m, 'pm': _r(a['ace_r'] / m)})
    if m >= MIN_MATCHS:
        v['aces_pm'] = (_r(a['ace'] / m, 2), {'m': m})
        v['df_pm'] = (_r(a['df'] / m, 2), {'m': m})
        v['breaks_pm'] = (_r(a['br'] / m, 2), {'m': m})
        if a['in1']:
            v['p1'] = (_r(100 * a['w1'] / a['in1']), {'m': m})
        if a['sg']:
            v['js'] = (_r(100 * (1 - a['sg_perdus'] / a['sg'])), {'m': m})
        if a['r_pts']:
            v['ret'] = (_r(100 * a['r_gagnes'] / a['r_pts']), {'m': m})
        if a['bpf'] >= MIN_BP:
            v['bs'] = (_r(100 * a['bps'] / a['bpf']), {'m': m, 'bp': [a['bps'], a['bpf']]})
        if e:                                    # 659 : classés par l'écart à l'attendu ; le vrai chiffre reste affiché
            dens = {'p1': a['in1'], 'js': a['sg'], 'ret': a['r_pts'], 'bs': a['bpf']}
            for k, den in dens.items():
                if k in v and den:
                    att = 100 * e[k] / den
                    v[k] = (_r(v[k][0] - att), dict(v[k][1], brut=v[k][0], att=_r(att)))
            att_br = e['br'] / m
            v['breaks_pm'] = (_r(a['br'] / m - att_br, 2), {'m': m, 'brut': _r(a['br'] / m, 2), 'att': _r(att_br, 2)})
    if a['mt']:
        v['victoires'] = (a['vt'], {'mt': a['mt'], 'd': a['mt'] - a['vt']})
    if a['mt'] >= MIN_MATCHS_PCT_V:
        v['pct_v'] = (_r(100 * a['vt'] / a['mt']), {'mt': a['mt'], 'vd': [a['vt'], a['mt'] - a['vt']]})
    if a['tbg'] + a['tbp'] >= MIN_TB:
        v['tb'] = (_r(100 * a['tbg'] / (a['tbg'] + a['tbp'])), {'vd': [a['tbg'], a['tbp']]})
    return v


def classer(Jc, c=None, A=None, cle=None, stats=None, tous=None):
    """{catégorie: [{nom, pays, val, ...}]} top 15, ex aequo départagés par le nombre de matchs puis le nom.
    661 : avec le modèle de l'algo (A, cle), l'attendu vient du modèle, recentré sur le circuit."""
    lignes = {k: [] for k in CATEGORIES}
    T, moy = taux_adversaires(Jc)
    if A is not None and c:
        cache, E_, n_mod, n_tot = {}, {}, 0, 0
        for i, a in Jc.items():
            E_[i], n = attendus_modele(a, c, A, cle, T, moy, cache)
            n_mod += n
            n_tot += len(a['adv'])
        dec = recentrer(Jc, E_)
        dens = {'p1': 'in1', 'js': 'sg', 'ret': 'r_pts', 'bs': 'bpf', 'br': 'rg'}
        for i, a in Jc.items():
            for k, d in dens.items():
                E_[i][k] += dec[k] * a[d]
        if stats is not None:
            stats.update(adversaires=n_tot, au_modele=n_mod)
    else:
        E_ = {i: attendus(a, T, moy) for i, a in Jc.items()}
    for i, a in Jc.items():
        for k, (val, sec) in valeurs(a, E_[i]).items():
            lignes[k].append(dict({'nom': a['nom'], 'pays': a['pays'], 'val': val}, **sec))
    out = {}
    for k, L in lignes.items():
        L.sort(key=lambda x: (-x['val'], -(x.get('m') or x.get('mt') or 0), x['nom']))
        if L:
            out[k] = L[:TOP_N]
        if tous is not None:                     # 662 : le classement complet (fiche de chaque joueur)
            tous[k] = L
    return out


def cle_nom(nom):
    """Clé d'un nom, la même que les pages joueurs (profils_saison.cle)."""
    import unicodedata
    import re
    n = unicodedata.normalize('NFD', str(nom or '')).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.findall(r'[a-z]+', n))


def rangs_joueurs(complets):
    """662 (Lucas : « inclure dans la fiche des joueurs les classements dans chaque catégorie ») —
    {clé du nom: {circuit: {catégorie: [rang, classés, valeur]}}} ; un nom porté par deux joueurs d'un même circuit
    est écarté."""
    out, doublons = {}, set()
    for c, cats in complets.items():
        vus = collections.Counter(cle_nom(x['nom']) for x in cats.get('victoires') or [])   # tout joueur y figure
        doublons |= {(c, k) for k, n in vus.items() if n > 1}
        for cat, L in cats.items():
            n = len(L)
            for i, x in enumerate(L):
                k = cle_nom(x['nom'])
                if not k or (c, k) in doublons:
                    continue
                out.setdefault(k, {}).setdefault(c, {})[cat] = [i + 1, n, x['val']]
    return out


def retours(J):
    """708 (Lucas : « il faut que l'on trouve cette information », les points gagnés au retour) — {clé du nom: {circuit:
    [points gagnés au retour, points de retour joués, dont contre la 1re balle : gagnés, joués, feuilles]}} ; vrais
    chiffres (non ajustés) de nos feuilles de match, lus par « Les clés du match » (pages_seo, circuits additionnés).
    Un nom porté par deux joueurs d'un circuit est écarté."""
    out = {}
    for c, Jc in J.items():
        vus = collections.Counter(cle_nom(a['nom']) for a in Jc.values())
        for a in Jc.values():
            k = cle_nom(a['nom'])
            if not k or vus[k] > 1 or not a['m'] or a['r1_pts'] <= 0 or a['r_pts'] <= a['r1_pts']:
                continue
            out.setdefault(k, {})[c] = [a['r_gagnes'], a['r_pts'], a['r1_gagnes'], a['r1_pts'], a['m']]
    return out


def construire(racine='.', aujourdhui=None):
    aujourdhui = aujourdhui or dt.date.today()
    annee = aujourdhui.year
    R = matchs_saison(racine, annee)
    J, N = accumuler(R, racine)
    if max(N.values() or [0]) < MIN_SAISON:
        annee -= 1
        R = matchs_saison(racine, annee)
        J, N = accumuler(R, racine)
    A, cle = charger_modele(racine)
    S = {c: {} for c in ('ATP', 'WTA', 'CH')}
    complets = {c: {} for c in ('ATP', 'WTA', 'CH')}
    tops = {c: classer(J.get(c, {}), c, A, cle, S[c], complets[c]) for c in ('ATP', 'WTA', 'CH')}
    # 710 : le profil pression (point par point) — top « nerfs » de chaque circuit, rangs, profils des pages joueurs
    PR = {}
    try:
        import pression as PRS
        JP, noms = PRS.accumuler(R, PRS.charger_points(racine, annee), CIRCUITS, principal)
        for c in ('ATP', 'WTA', 'CH'):
            pays = {i: a.get('pays') or '' for i, a in (J.get(c) or {}).items()}
            tous, top = PRS.top_nerfs(JP.get(c, {}), noms, pays)
            if top:
                tops[c]['nerfs'] = top
            complets[c]['nerfs'] = tous
        PR = {'joueurs': PRS.par_joueur(JP, noms, cle_nom), 'moyennes': {c: PRS.moyennes(JP.get(c, {})) for c in JP},
              'min': PRS.MIN, 'k_press': PRS.K_PRESS}
    except Exception as x:  # noqa: BLE001 — jamais bloquant pour les tops
        print(f'::warning::profil pression non calculé : {type(x).__name__}')
    TND = {}                                                 # 712 : en progrès ou en baisse, critère par critère
    try:
        import feuilles as FE
        import tendances as TD
        TND = TD.depuis_feuilles(R, FE.points(racine), FE.en_match, CIRCUITS, principal, cle_nom, aujourdhui)
    except Exception as x:  # noqa: BLE001 — jamais bloquant pour les tops
        print(f'::warning::tendances non calculées : {type(x).__name__}')
    construire.rangs = {'saison': annee, 'joueurs': rangs_joueurs(complets), 'retours': retours(J), 'pression': PR,
                        'tendances': TND}
    return {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'saison': annee,
            'descriptif_seulement': True,
            'ajustes': list(AJUSTES),
            'attendu': 'modele_algo' if A is not None else 'moyennes_saison',
            'regles': {'top': TOP_N, 'min_matchs': MIN_MATCHS, 'min_matchs_pct_v': MIN_MATCHS_PCT_V, 'min_tb': MIN_TB,
                       'min_bp': MIN_BP},
            'circuits': {c: dict({'matchs': N.get(c, 0), 'joueurs': len(J.get(c, {})), 'tops': tops[c]}, **S[c])
                         for c in ('ATP', 'WTA', 'CH')}}


def main(argv):
    if len(argv) < 2:
        print('usage : tops.py sortie.json [racine]')
        return 1
    racine = argv[2] if len(argv) > 2 else '.'
    doc = construire(racine)
    with open(argv[1], 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    rg = os.path.join(os.path.dirname(os.path.abspath(argv[1])), FICHIER_RANGS)   # 662 : lu par les pages joueurs
    with open(rg, 'w', encoding='utf-8') as f:
        json.dump(construire.rangs, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print(f"Rangs par catégorie : {len(construire.rangs['joueurs'])} joueurs")
    for c, x in doc['circuits'].items():                            # journal public : des comptes seulement
        print(f"{c} : {x['matchs']} matchs, {x['joueurs']} joueurs, {len(x['tops'])} catégories"
              + (f", adversaires au modèle {x['au_modele']}/{x['adversaires']}" if x.get('adversaires') else ''))
    print(f"Attendu : {doc['attendu']}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
