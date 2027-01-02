#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hockey/previsions_nhl.py — paquet 1268 (02/01/2027, Lucas : « fais tout, parfaitement »). LA CHAÎNE DE PRODUCTION NHL :
les % des matchs à venir, FIGÉS avant chaque match, JUGÉS après, et le bilan. Aucune cote.

Elle ne fait RIEN tant que l'étude 1268 (hockey/etude_xg_nhl.py) n'a pas rendu son verdict de production ; ensuite, elle ne
calcule que les pronostics PUBLIABLES de ce verdict (gardien probable), avec ses réglages et ses coefficients figés —
jamais réappris ici.
  1. Le modèle rejoue tout l'historique collecté (hockey/brut/), au fil de l'eau, comme dans l'étude.
  2. Chaque match des 3 prochains jours (hockey/brut/a_venir.json) : gardien probable de chaque équipe (règle
     modele_nhl.SuiviGardiens), buts attendus, les % publiables. Le % est RECALCULÉ à chaque passage jusqu'au coup
     d'envoi ; le dernier calculé avant le coup d'envoi est le % FIGÉ, jamais modifié ensuite.
  3. Chaque match figé dont le résultat est collecté est JUGÉ : log loss du % figé face à la référence naïve de l'étude
     (fréquences des 3 saisons précédentes). Bilan par pronostic : nombre de matchs, log loss de l'algo et de la référence.
Sorties : le suivi (privé : prive/hockey/suivi.json), l'aperçu de la page (privé : prive/hockey/apercu.json, pour
l'administrateur) ; seulement si PUBLIER_NHL est vrai (décision de Lucas, dans un paquet) : site/algo/hockey_plus.json
(accès Plus) et site/algo/hockey_libre.json (deux matchs offerts par jour, les autres sans %). Sans coffre : des fichiers
locaux sous hockey/local/ (jamais publiés). Le journal (public) : des chiffres seulement.
Usage : python hockey/previsions_nhl.py [racine] [--maintenant AAAA-MM-JJTHH:MM:SSZ]
"""
import datetime as dt
import gzip
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(RACINE, 'scripts'))
import etude_modele_nhl as E  # noqa: E402
import etude_xg_nhl as EX  # noqa: E402
import modele_nhl as MN  # noqa: E402
import xg_nhl as XG  # noqa: E402

PAQUET = 1268
PUBLIER_NHL = False                                  # lancement sur le site : décision de Lucas, dans un paquet
CLE_SUIVI, CLE_APERCU = 'prive/hockey/suivi.json', 'prive/hockey/apercu.json'
CLE_PLUS, CLE_LIBRE = 'site/algo/hockey_plus.json', 'site/algo/hockey_libre.json'
OFFERTS_PAR_JOUR = 2
LIBELLES = {'1n2': '60 minutes', 'victoire': 'vainqueur (prolongation comprise)', 'plus5.5': 'plus de 5,5 buts',
            'plus6.5': 'plus de 6,5 buts', 'dom_moins1.5': 'domicile gagnant de 2 buts ou plus'}


def iso(t):
    return t.astimezone(dt.timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def lire_verdict(racine):
    try:
        with open(os.path.join(racine, 'hockey', 'etude_xg_nhl.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def lire_a_venir(racine):
    try:
        with open(os.path.join(racine, 'hockey', 'brut', 'a_venir.json'), encoding='utf-8') as f:
            return (json.load(f) or {}).get('matchs') or []
    except (OSError, ValueError):
        return []


def etat_modele(M, F, verdict):
    """Le modèle et le suivi des gardiens après tout l'historique, et les noms des gardiens (id → nom)."""
    reg = dict(verdict['reglage_production'])
    mo, SG, noms = MN.Modele(**reg), MN.SuiviGardiens(), {}
    mo.ot = tuple(verdict.get('prolongation_a_b') or (0.0, 0.0))
    co = verdict.get('coefficients_tir')
    for m in M:
        mo.nouvelle_saison(m['saison'])
        td, te = MN.titulaire(m, 'dom'), MN.titulaire(m, 'ext')
        gd, ge = (td[0] if td else None), (te[0] if te else None)
        # exactement le rejeu jugé par l'étude (etude_xg_nhl.rejouer, gardien « probable ») : les % d'un match sont
        # calculés avec les gardiens PROBABLES, le suivi des gardiens note ensuite les vrais titulaires
        lam = mo.lambdas(m, SG.probable(m['dom'], m.get('date')), SG.probable(m['ext'], m.get('date')))
        xg = XG.xg_match(co, F.get(m['id']), m.get('type', 2)) if (co and reg.get('w_xg')) else None
        mo.apprendre(m, lam, xg)
        SG.noter(m['dom'], m.get('date'), gd)
        SG.noter(m['ext'], m.get('date'), ge)
        for camp in ('dom', 'ext'):
            for g in ((m.get('gardiens') or {}).get(camp) or []):
                if len(g) >= 2 and g[0] is not None:
                    noms[g[0]] = g[1]
    return mo, SG, noms


def prevoir(mo, SG, noms, m, publiables):
    """{'p': {pronostic: %}, 'attendu': [buts dom, buts ext], 'gardiens': {...}} d'un match à venir."""
    a = E.ALIAS.get(m['dom'], m['dom']), E.ALIAS.get(m['ext'], m['ext'])
    mm = {**m, 'dom': a[0], 'ext': a[1]}
    gd, ge = SG.probable(a[0], m.get('date')), SG.probable(a[1], m.get('date'))
    p, lam = mo.predire(mm, gd, ge)
    out = {}
    for k in publiables:
        v = p[k]
        out[k] = {r: round(x, 4) for r, x in v.items()} if isinstance(v, dict) else round(v, 4)
    return {'p': out, 'attendu': [round(lam[0], 2), round(lam[1], 2)],
            'gardiens': {'dom': noms.get(gd), 'ext': noms.get(ge), 'statut': 'probable'}}


def naif_courant(M, saison):
    """La référence naïve de l'étude pour une saison : fréquences des 3 saisons précédentes."""
    L = [MN.issues(m) for m in M if saison - 3 <= m['saison'] <= saison - 1]
    if not L:
        return None
    n = len(L)
    return {'1n2': {r: sum(i['1n2'] == r for i in L) / n for r in '1N2'}, **{k: sum(i[k] for i in L) / n for k in MN.MARCHES if k != '1n2'}}


def mettre_a_jour(suivi, a_venir, prevs, resultats, M, maintenant):
    """Figer (recalcul jusqu'au coup d'envoi) et juger. Renvoie (nouveaux figés, jugés ce passage)."""
    maint = iso(maintenant)
    S = suivi.setdefault('matchs', {})
    n_maj = 0
    for m in a_venir:
        k = str(m['id'])
        if not m.get('debut') or m['debut'] <= maint or k not in prevs:
            continue
        e = S.get(k)
        if e and e.get('debut', '') <= maint:
            continue                                        # figé : plus jamais modifié
        S[k] = {'debut': m['debut'], 'date': m.get('date'), 'saison': m.get('saison'), 'dom': m['dom'], 'ext': m['ext'], 'maj': maint, **prevs[k]}
        n_maj += 1
    juges = 0
    cache = {}
    for k, e in S.items():
        if 'issues' in e or k not in resultats:
            continue
        r = resultats[k]
        iss = MN.issues(r)
        s = r['saison']
        if s not in cache:
            cache[s] = naif_courant(M, s)
        nv = cache[s]
        e['issues'] = iss
        e['score'] = [r['bd'], r['be'], r.get('fin')]
        if nv:
            e['pertes'] = {p: [round(MN.perte(p, e['p'][p], iss[p]), 5), round(MN.perte(p, nv[p], iss[p]), 5)] for p in e['p']}
        juges += 1
    return n_maj, juges


def bilan(suivi):
    B = {}
    for e in (suivi.get('matchs') or {}).values():
        for p, (a, n) in (e.get('pertes') or {}).items():
            b = B.setdefault(p, [0, 0.0, 0.0])
            b[0] += 1
            b[1] += a
            b[2] += n
    return {p: {'matchs': b[0], 'log_loss_algo': round(b[1] / b[0], 4), 'log_loss_reference': round(b[2] / b[0], 4),
                'libelle': LIBELLES.get(p, p)} for p, b in B.items() if b[0]}


def documents(suivi, maintenant, verdict):
    """(aperçu / Plus, version libre) : les matchs à venir figés ou en cours de calcul, les derniers jugés, le bilan."""
    maint = iso(maintenant)
    S = suivi.get('matchs') or {}
    venir = sorted(((k, e) for k, e in S.items() if e.get('debut', '') > maint), key=lambda kv: (kv[1]['debut'], kv[0]))
    joues = sorted(((k, e) for k, e in S.items() if 'issues' in e), key=lambda kv: kv[1]['debut'], reverse=True)[:30]
    champs = ('debut', 'date', 'dom', 'ext', 'p', 'attendu', 'gardiens')
    base = {'paquet': PAQUET, 'maj': maint, 'publiables': verdict.get('publiables') or [], 'libelles': LIBELLES, 'bilan': bilan(suivi),
            'joues': [{'id': k, **{c: e.get(c) for c in champs}, 'score': e.get('score')} for k, e in joues]}
    plus = {**base, 'matchs': [{'id': k, **{c: e.get(c) for c in champs}} for k, e in venir]}
    offerts, par_jour = set(), {}
    for k, e in venir:
        j = e.get('date') or e['debut'][:10]
        if par_jour.get(j, 0) < OFFERTS_PAR_JOUR:
            offerts.add(k)
            par_jour[j] = par_jour.get(j, 0) + 1
    libre = {**base, 'matchs': [({'id': k, **{c: e.get(c) for c in champs}, 'offert': True} if k in offerts
                                 else {'id': k, **{c: e.get(c) for c in ('debut', 'date', 'dom', 'ext')}, 'verrou': True}) for k, e in venir]}
    return plus, libre


def coffre():
    if not all(os.environ.get(k) for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT')):
        return None
    try:
        import r2_io
        return r2_io.client(quiet=True)
    except Exception as x:  # noqa: BLE001
        print('Coffre indisponible :', type(x).__name__, flush=True)
        return None


def lire(r2, cle, racine):
    try:
        if r2 is not None:
            d = r2.get(cle)
            return json.loads(d.decode('utf-8')) if d else {}
        with open(os.path.join(racine, 'hockey', 'local', os.path.basename(cle)), encoding='utf-8') as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def ecrire(r2, cle, doc, racine):
    data = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if r2 is not None:
        if not cle.startswith('prive/') and not PUBLIER_NHL:
            raise ValueError('publication NHL désactivée')
        r2.put(cle, data, content_type='application/json; charset=utf-8')
        return cle
    p = os.path.join(racine, 'hockey', 'local', os.path.basename(cle))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f:
        f.write(data)
    return p


def passage(racine, maintenant, r2=None, journal=print):
    verdict = lire_verdict(racine)
    if not verdict.get('jugement_production'):
        journal('Prévisions NHL : en attente du verdict de l\'étude 1268 (' + str(verdict.get('statut') or 'pas encore lancée') + ')')
        return {'statut': 'attente'}
    pub = [k for k in (verdict.get('publiables') or []) if k in MN.MARCHES]
    if not pub:
        journal('Prévisions NHL : aucun pronostic publiable selon le verdict de production — rien n\'est calculé')
        return {'statut': 'non publiable'}
    annees = range(2015, (maintenant.year if maintenant.month >= 8 else maintenant.year - 1) + 1)   # + la saison en cours
    M, F = E.charger(racine, annees), EX.charger_fils(racine, annees)
    mo, SG, noms = etat_modele(M, F, verdict)
    maint = iso(maintenant)
    a_venir = [m for m in lire_a_venir(racine) if m.get('debut', '') > maint]
    prevs = {}
    for m in a_venir:
        saison = int(str(m.get('saison') or '0')[:4] or 0)
        if saison:
            mo.nouvelle_saison(saison)
        prevs[str(m['id'])] = prevoir(mo, SG, noms, m, pub)
    suivi = lire(r2, CLE_SUIVI, racine) or {'paquet': PAQUET, 'matchs': {}}
    resultats = {m['id']: m for m in M}
    n_maj, juges = mettre_a_jour(suivi, a_venir, prevs, resultats, M, maintenant)
    suivi['maj'] = maint
    plus, libre = documents(suivi, maintenant, verdict)
    ecrits = [ecrire(r2, CLE_SUIVI, suivi, racine), ecrire(r2, CLE_APERCU, plus, racine)]
    if PUBLIER_NHL:
        ecrits += [ecrire(r2, CLE_PLUS, plus, racine), ecrire(r2, CLE_LIBRE, libre, racine)]
    B = plus['bilan']
    jug = ', '.join(f"{k} {v['matchs']}" for k, v in B.items()) or 'aucun'
    journal(f"Prévisions NHL : {len(prevs)} matchs à venir calculés, {n_maj} mis à jour, {juges} jugés ce passage · pronostics {pub} · "
            f"matchs jugés au total : {jug} · {'publié' if PUBLIER_NHL else 'privé (PUBLIER_NHL faux)'}")
    return {'statut': 'actif', 'calcules': len(prevs), 'juges': juges, 'ecrits': ecrits}


def main(argv):
    racine = next((a for a in argv[1:] if not a.startswith('--')), RACINE)
    maintenant = dt.datetime.now(dt.timezone.utc)
    if '--maintenant' in argv:
        maintenant = dt.datetime.fromisoformat(argv[argv.index('--maintenant') + 1].replace('Z', '+00:00'))
    passage(racine, maintenant, coffre())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
