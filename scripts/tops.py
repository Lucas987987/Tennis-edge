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

Usage : python scripts/tops.py sortie.json [racine]
Journal public : des comptes seulement, jamais de noms.
"""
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
MIN_TB = 10                # tie-breaks : au moins 10 joués
MIN_BP = 40                # balles de break sauvées : au moins 40 balles de break à défendre
MIN_SAISON = 300           # matchs du circuit pour retenir l'année en cours
CIRCUITS = {'ATP': 'ATP', 'WTA': 'WTA', 'Challenger': 'CH'}

# clé : (classement par, minimum, ordre décroissant)
CATEGORIES = ('aces', 'aces_recus', 'aces_pm', 'p1', 'js', 'ret', 'bs', 'breaks_pm', 'df_pm', 'victoires', 'pct_v', 'tb')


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
            a['adv'].append((adv.get('id'), in1, sg_ok, o_svpt, bpf, osg_ok))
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
    for adv, in1, sg, o_svpt, bpf, o_sg in a['adv']:
        t = T.get(adv, moy)
        e['p1'] += in1 * (1 - t['r1'])
        e['js'] += sg * (1 - t['brk'])
        e['ret'] += o_svpt * (1 - t['srv'])
        e['bs'] += bpf * (1 - t['conv'])
        e['br'] += o_sg * t['perdus']
    return e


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


def classer(Jc):
    """{catégorie: [{nom, pays, val, ...}]} top 15, ex aequo départagés par le nombre de matchs puis le nom."""
    lignes = {k: [] for k in CATEGORIES}
    T, moy = taux_adversaires(Jc)
    for a in Jc.values():
        for k, (val, sec) in valeurs(a, attendus(a, T, moy)).items():
            lignes[k].append(dict({'nom': a['nom'], 'pays': a['pays'], 'val': val}, **sec))
    out = {}
    for k, L in lignes.items():
        L.sort(key=lambda x: (-x['val'], -(x.get('m') or x.get('mt') or 0), x['nom']))
        if L:
            out[k] = L[:TOP_N]
    return out


def construire(racine='.', aujourdhui=None):
    aujourdhui = aujourdhui or dt.date.today()
    annee = aujourdhui.year
    J, N = accumuler(matchs_saison(racine, annee), racine)
    if max(N.values() or [0]) < MIN_SAISON:
        annee -= 1
        J, N = accumuler(matchs_saison(racine, annee), racine)
    return {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'saison': annee,
            'descriptif_seulement': True,
            'ajustes': list(AJUSTES),
            'regles': {'top': TOP_N, 'min_matchs': MIN_MATCHS, 'min_matchs_pct_v': MIN_MATCHS_PCT_V, 'min_tb': MIN_TB,
                       'min_bp': MIN_BP},
            'circuits': {c: {'matchs': N.get(c, 0), 'joueurs': len(J.get(c, {})), 'tops': classer(J.get(c, {}))}
                         for c in ('ATP', 'WTA', 'CH')}}


def main(argv):
    if len(argv) < 2:
        print('usage : tops.py sortie.json [racine]')
        return 1
    racine = argv[2] if len(argv) > 2 else '.'
    doc = construire(racine)
    with open(argv[1], 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    for c, x in doc['circuits'].items():                            # journal public : des comptes seulement
        print(f"{c} : {x['matchs']} matchs, {x['joueurs']} joueurs, {len(x['tops'])} catégories")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
