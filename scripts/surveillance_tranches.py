#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/surveillance_tranches.py — paquet 1227 (31/12/2026, Lucas : « lance tout »). SURVEILLANCE PAR TRANCHES, chaque
semaine, des % publiés sur les matchs réels RÉCENTS : les audits 1213 / 1216 / 1224 rejoués automatiquement, pour voir un
écart dès qu'il apparaît au lieu d'attendre qu'on le cherche. Ne change AUCUN % : il signale, une étude décide.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Tennis, % de victoire : le fichier hors échantillon (audit 1216), matchs des 8 dernières semaines, mêmes tranches.
Tennis, aces et doubles fautes : feuilles annoncées contre réelles (audit 1224), 8 dernières semaines, mêmes tranches.
Foot : rejeu de production de la saison en cours, championnat par championnat (tranches de 1213 : moment, promu, force du
favori, lieu du favori ; questions : favori, nul, plus de 2,5 buts).
ALERTE si au moins 150 lignes ET |écart| ≥ 4 points (au moins 12 % de l'annoncé pour les aces et doubles fautes) ET
|z| ≥ 3. Une alerte n'est jamais un réglage : elle propose une étude, avec sa propre règle écrite avant.
Tennis, sols (ajout 1231) : pour chaque match des 8 dernières semaines, le sol utilisé par l'algo contre le sol de la
feuille TennisApi du même match ; ALERTE pour tout tournoi avec au moins 5 matchs en désaccord (un sol faux fausse les
aces, les doubles fautes et l'Elo par surface : Charlottesville, San Salvador et Florence l'ont montré).
Sortie : simulateur/surveillance_tranches.json (nombres seulement : ni nom de joueur, ni cote) ; un résumé sur le Telegram
privé si TELEGRAM_TOKEN est défini.
"""
import datetime as dt
import json
import os
import sys
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('simulateur', 'foot'):
    sys.path.insert(0, os.path.join(RACINE, d))

PAQUET = 1227
SORTIE = os.path.join(RACINE, 'simulateur', 'surveillance_tranches.json')
FENETRE_J = 56
N_MIN, PTS_MIN, REL_MIN, Z_MIN = 150, 4.0, 12.0, 3.0


def alerte_pct(x):
    return bool(x and x['matchs'] >= N_MIN and abs(x['ecart_pts']) >= PTS_MIN and abs(x['z']) >= Z_MIN)


def tennis_victoire(depuis):
    import audit_production_tennis as AP
    R = [r for r in AP.lignes(RACINE) if r['jour'] >= depuis]
    out = []
    for fam, vals in AP.audit(R)['tranches'].items():
        for v, x in vals.items():
            if alerte_pct(x):
                out.append({'sport': 'tennis', 'question': 'victoire du favori', 'tranche': fam, 'valeur': v,
                            **{k: x[k] for k in ('matchs', 'annonce_pct', 'reel_pct', 'ecart_pts', 'z')}})
    return len(R), out


def tennis_aces_df(depuis):
    import audit_aces_df_tennis as AD
    L = [x for x in AD.lignes(RACINE) if x['jour'] >= depuis]
    G = {}
    for x in L:
        for fam, v in (('circuit', x['circuit']), ('circuit_surface', f"{x['circuit']}_{x['surface']}")):
            G.setdefault((x['stat'], fam, v), []).append(x)
    out = []
    for (st, fam, v), X in sorted(G.items()):
        m = AD.mesurer(X)
        if m['lignes'] >= N_MIN and abs(m['ecart_relatif_pct']) >= REL_MIN and abs(m['z']) >= Z_MIN:
            out.append({'sport': 'tennis', 'question': st, 'tranche': fam, 'valeur': v, **m})
    return len(L), out


def tennis_sols(depuis):
    import json as _j
    import feuilles as FE
    import nos_resultats as NR
    nom = lambda p: NR.slug(p.get('nom') if isinstance(p, dict) else p)  # noqa: E731
    cle = lambda j, h, a: (j, tuple(sorted((nom(h), nom(a)))))  # noqa: E731
    api = {}
    for f in FE.lire(RACINE, depuis=depuis):
        if f.get('surface'):
            j = str(f.get('jour') or '')[:10]
            api[cle(j, f.get('home'), f.get('away'))] = FE.surface_de(f.get('surface'))
    R = _j.load(open(os.path.join(RACINE, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8'))['matchs']
    par, n = {}, 0
    for m in R:
        j = str(m.get('debut') or '')[:10]
        if j < depuis or not m.get('surface'):
            continue
        # le début du site est en UTC, la feuille en jour local : on essaie aussi la veille et le lendemain
        jd = dt.date.fromisoformat(j)
        sa = next((api[k] for k in (cle((jd + dt.timedelta(days=x)).isoformat(), m.get('home'), m.get('away')) for x in (0, -1, 1))
                   if k in api), None)
        if sa is None:
            continue
        n += 1
        if sa != m['surface']:
            t = par.setdefault(str(m.get('tournoi') or '?'), {'n': 0, 'algo': m['surface'], 'tennisapi': sa})
            t['n'] += 1
    out = [{'sport': 'tennis', 'question': 'sol', 'tranche': 'tournoi', 'valeur': t, 'lignes': v['n'],
            'algo': v['algo'], 'tennisapi': v['tennisapi'], 'ecart_relatif_pct': 0.0, 'z': 0.0}
           for t, v in sorted(par.items()) if v['n'] >= 5]
    return n, out


def foot(saison):
    import audit_tranches_foot as AF
    import chaine_foot as CF
    import collecte_foot as CO
    import modele_foot as MO
    out, n = [], 0
    for div in CO.DIVS:
        ch = MO.Championnat(CO.charger(div))
        if saison not in set(ch.saison):
            continue
        L = CF.rejouer_recale(div, [saison], ch=ch)
        pr = ch.promus(saison)
        G = {}
        for l in L:
            p1, pn, p2 = l['p']['1'], l['p']['N'], l['p']['2']
            fd = p1 >= p2
            pf = max(p1, p2)
            fav, opp = (l['dom'], l['ext']) if fd else (l['ext'], l['dom'])
            T = {'tout': 'tout', 'force_favori': '<45' if pf < .45 else ('45-55' if pf < .55 else ('55-65' if pf < .65 else '>=65')),
                 'lieu_du_favori': 'domicile' if fd else 'exterieur',
                 'promu': 'favori' if fav in pr else ('outsider' if opp in pr else 'aucun')}
            pp = (l['p'].get('plus') or {}).get(2.5)
            for fam, v in T.items():
                g = G.setdefault((fam, v), {'favori': [], 'nul': [], 'plus2.5': []})
                g['favori'].append((pf, int(l['r'] == ('1' if fd else '2'))))
                g['nul'].append((pn, int(l['r'] == 'N')))
                if pp is not None:
                    g['plus2.5'].append((pp, int(l['tot'] > 2.5)))
        n += len(L)
        for (fam, v), Q in G.items():
            for q, P in Q.items():
                x = AF.mesurer(P)
                if alerte_pct(x):
                    out.append({'sport': 'foot', 'championnat': div, 'question': q, 'tranche': fam, 'valeur': v, **x})
    return n, out


def saison_foot(jour):
    a = jour.year if jour.month >= 7 else jour.year - 1
    return f'{a % 100:02d}{(a + 1) % 100:02d}'


def telegram(texte):
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not tok or not chat:
        return False
    data = json.dumps({'chat_id': chat, 'text': texte, 'disable_web_page_preview': True}).encode()
    req = urllib.request.Request(f'https://api.telegram.org/bot{tok}/sendMessage', data=data,
                                 headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception:
        return False


def resume(res):
    lignes = [f"Surveillance par tranches ({res['date']}) : {len(res['alertes'])} alerte(s)"]
    for a in res['alertes'][:15]:
        lieu = a.get('championnat') or ''
        if a['question'] == 'sol':
            lignes.append(f"- tennis sol · {a['valeur']} : algo {a['algo']}, TennisApi {a['tennisapi']} ({a['lignes']} matchs)")
            continue
        e = f"{a['ecart_pts']:+.1f} pts" if 'ecart_pts' in a else f"{a['ecart_relatif_pct']:+.0f} %"
        lignes.append(f"- {a['sport']} {lieu} {a['question']} · {a['tranche']} {a['valeur']} : {e} (z {a['z']}, "
                      f"{a.get('matchs', a.get('lignes'))})".replace('  ', ' '))
    if not res['alertes']:
        lignes.append('Rien à signaler.')
    return '\n'.join(lignes)


def main(argv):
    jour = dt.date.today()
    depuis = (jour - dt.timedelta(days=FENETRE_J)).isoformat()
    res = {'paquet': PAQUET, 'date': jour.isoformat(), 'fenetre_tennis_depuis': depuis, 'saison_foot': saison_foot(jour),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(), 'volumes': {}, 'alertes': [],
           'erreurs': []}
    for nom, f in (('tennis_victoire', lambda: tennis_victoire(depuis)), ('tennis_aces_df', lambda: tennis_aces_df(depuis)),
                   ('tennis_sols', lambda: tennis_sols(depuis)),
                   ('foot', lambda: foot(res['saison_foot']))):
        try:
            n, a = f()
            res['volumes'][nom] = n
            res['alertes'] += a
        except Exception as e:                       # une source absente n'empêche pas les autres
            res['erreurs'].append(f'{nom} : {type(e).__name__}')
    with open(SORTIE, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(f"1227 : volumes {res['volumes']} · {len(res['alertes'])} alerte(s) · erreurs {len(res['erreurs'])}")
    if '--telegram' in argv[1:]:
        telegram(resume(res))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
