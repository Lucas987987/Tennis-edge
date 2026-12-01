#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_algo_sous_pinnacle.py — ÉTUDE PRIVÉE (01/12/2026, paquet 607, Lucas : « on doit enlever les cas où l'algo est
plus confiant que Pinnacle, car sur toute l'histoire on sait que Pinnacle est meilleur ; on peut déjà le calculer sur
nos milliers de matchs »).

QUESTION : dans la sélection privée (rubrique Victoire : favori de l'algo, cote 1,50–2,00, même favori que Pinnacle,
écart de 8 points au plus), faut-il retirer les cas où l'algo donne à son favori PLUS que Pinnacle sans marge ?

POPULATION : matchs ATP et WTA de l'archive appariés aux clôtures Pinnacle (tennis-data), depuis 2022, hors abandons.
L'algo y est représenté par son Elo de production (elo.de_production, mis à jour après chaque match : ~78 % du
mélange affiché, à 0,0002 près de sa log loss). Le Challenger n'a pas de clôtures dans tennis-data : il n'est jugé que par le
suivi en direct (variante du paquet 606).
F = favori de l'algo ; A = algo AU-DESSUS de Pinnacle pour F ; B = algo au-dessous ou égal.
Prix = clôture Pinnacle de F (le prix d'envoi de la sélection n'existe pas dans l'archive).

RÈGLE ÉCRITE AVANT TOUT CALCUL (01/12/2026). On RETIRE les cas A de la sélection si, pour CHAQUE circuit (ATP, WTA) et
CHAQUE période (P1 = 2022–2023, P2 = 2024 → fin de l'archive), dans les conditions de la sélection (cote de F entre
1,50 et 2,00, même favori que Pinnacle, écart ≤ 8 points) :
  1. au moins 300 paris dans A et au moins 300 dans B ;
  2. la réussite réelle de A est plus proche du % Pinnacle que du % de l'algo ;
  3. le rendement à plat de A (à la clôture Pinnacle) est inférieur à celui de B.
Sinon : la sélection ne change pas et seule la variante 606 continue d'être suivie.
Descriptif : la cote ne devient jamais une entrée de l'algo. Le journal Actions n'affiche que des comptes et le
verdict ; le détail (taux, rendements) part au Telegram privé et au coffre R2.
Usage : python simulateur/etude_algo_sous_pinnacle.py /tmp/sackmann . [--telegram]
"""
import collections
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

DEPUIS = dt.date(2022, 1, 1)
COUPE = dt.date(2024, 1, 1)
BANDE, ECART, N_MIN = (1.50, 2.00), 0.08, 300
SORTIE = '/tmp/etude_algo_sous_pinnacle.json'


def sans_marge(cw, cl):
    a, b = 1 / cw, 1 / cl
    return a / (a + b)


def lignes(archive, racine):
    """[{c, d, pe (Elo du vainqueur), psw, psl}] — Elo de production (elo.de_production : même réglage, départs par
    niveau, mis à jour après chaque match), archive + résultats ITF hommes (etude_depart_itf.matchs)."""
    import backtest_pronostic as BP
    import donnees as DN
    import elo as E
    import etude_depart_itf as ED
    M, _ = ED.matchs(archive, racine)
    td = DN.charger_td(os.path.join(racine, 'historique', 'tennis_data.csv.gz'), DEPUIS.isoformat())
    pin = {id(m): (t['psw'], t['psl']) for t, m in DN.joindre(td, M)}
    el, bas = E.de_production(racine)
    rows = []
    for m in M:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s = m['circuit'], m.get('surface')
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        if id(m) in pin and m['date'] >= DEPUIS and c in ('ATP', 'WTA') and not m.get('abandon') and m.get('niveau') != 'D':
            rows.append({'c': c, 'd': m['date'], 'pe': el.proba(g, p, s), 'psw': pin[id(m)][0], 'psl': pin[id(m)][1]})
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    return rows


def paris(rows):
    """Le pari « favori de l'algo » de chaque match : groupe A/B, condition de sélection, gagné, prix, % algo, % Pinnacle."""
    out = []
    for r in rows:
        fav_gagne = r['pe'] >= 0.5                        # le favori de l'algo est le vainqueur réel
        pa = max(r['pe'], 1 - r['pe'])
        qw = sans_marge(r['psw'], r['psl'])
        pp = qw if fav_gagne else 1 - qw
        prix = r['psw'] if fav_gagne else r['psl']
        out.append({'c': r['c'], 'per': 'P1' if r['d'] < COUPE else 'P2', 'gagne': fav_gagne, 'pa': pa, 'pp': pp,
                    'prix': prix, 'groupe': 'A' if pa > pp else 'B',
                    'selection': BANDE[0] <= prix <= BANDE[1] and pp > 0.5 and abs(pa - pp) <= ECART})
    return out


def mesure(L):
    if not L:
        return None
    n = len(L)
    reel = sum(x['gagne'] for x in L) / n
    return {'n': n, 'reel_pct': round(100 * reel, 2), 'algo_pct': round(100 * sum(x['pa'] for x in L) / n, 2),
            'pinnacle_pct': round(100 * sum(x['pp'] for x in L) / n, 2),
            'rendement_pct': round(100 * sum((x['prix'] - 1) if x['gagne'] else -1 for x in L) / n, 2),
            'prix_moyen': round(sum(x['prix'] for x in L) / n, 3)}


def analyser(P):
    cases, ok = {}, True
    for c in ('ATP', 'WTA'):
        for per in ('P1', 'P2'):
            S = [x for x in P if x['c'] == c and x['per'] == per and x['selection']]
            a, b = mesure([x for x in S if x['groupe'] == 'A']), mesure([x for x in S if x['groupe'] == 'B'])
            c1 = bool(a and b and a['n'] >= N_MIN and b['n'] >= N_MIN)
            c2 = bool(a and abs(a['reel_pct'] - a['pinnacle_pct']) < abs(a['reel_pct'] - a['algo_pct']))
            c3 = bool(a and b and a['rendement_pct'] < b['rendement_pct'])
            cases[f'{c} {per}'] = {'A': a, 'B': b, 'assez': c1, 'plus_pres_de_pinnacle': c2, 'A_rend_moins': c3,
                                   'passe': c1 and c2 and c3}
            ok = ok and c1 and c2 and c3
    tout = {f'{c} {g}': mesure([x for x in P if x['c'] == c and x['groupe'] == g]) for c in ('ATP', 'WTA') for g in 'AB'}
    return {'cases': cases, 'sans_filtre': tout, 'verdict': 'retirer les cas A' if ok else 'ne rien changer'}


def texte(R):
    f = lambda v: str(v).replace('.', ',')  # noqa: E731
    T = ["<b>🔬 Étude privée : algo au-dessus de Pinnacle (paquet 607)</b>",
         "Sélection Victoire (cote 1,50–2,00, même favori, écart ≤ 8 pts), clôture Pinnacle, Elo de l'algo. "
         "A = algo au-dessus de Pinnacle ; B = au-dessous ou égal."]
    for k, v in R['cases'].items():
        T.append(f"\n<b>{k}</b> {'✅' if v['passe'] else '❌'}")
        for g in 'AB':
            m = v[g]
            if m:
                T.append(f"{g} : {m['n']} paris · réel {f(m['reel_pct'])} % (algo {f(m['algo_pct'])}, Pinnacle "
                         f"{f(m['pinnacle_pct'])}) · rendement {f(m['rendement_pct'])} % · prix {f(m['prix_moyen'])}")
    T.append(f"\n<b>Verdict (règle écrite avant) : {R['verdict']}</b>")
    return '\n'.join(T)


def main(argv):
    archive, racine = argv[1], (argv[2] if len(argv) > 2 else os.path.join(ICI, '..'))
    P = paris(lignes(archive, racine))
    R = analyser(P)
    R['genere_le'] = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    for k, v in R['cases'].items():                      # journal public : des comptes et le verdict seulement
        print(f"{k} : A {(v['A'] or {}).get('n', 0)} paris, B {(v['B'] or {}).get('n', 0)} paris — "
              f"{'passe' if v['passe'] else 'ne passe pas'}")
    print(f"Verdict : {R['verdict']}")
    if '--telegram' in argv:
        tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
        if tok and chat:
            import urllib.parse
            import urllib.request
            try:
                data = urllib.parse.urlencode({'chat_id': chat, 'text': texte(R), 'parse_mode': 'HTML'}).encode()
                urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data=data, timeout=20).read()
                print('Telegram : envoyé')
            except Exception as e:  # noqa: BLE001
                print(f'::warning::Telegram impossible ({type(e).__name__})')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
