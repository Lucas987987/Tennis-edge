#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_fourchette_par_circuit.py — LA PART ELO DE LA FOURCHETTE, CIRCUIT PAR CIRCUIT (03/12/2026, paquet 674, audit
« circuits indépendants »).

POURQUOI. L'étude d'origine (etude_fourchette.py, 11/11/2026, paquet 220) apprenait α, β de Var(d) = α + β·v sur
toute l'archive 2018–2022, circuits mélangés, puis jugeait la couverture par circuit. La règle du projet : chaque
circuit appris et jugé seul.

RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL. CHAQUE CIRCUIT SEUL (ATP, WTA, Challenger 'CH'), même mesure que
l'étude d'origine (écart d entre l'Elo au moment du match et l'Elo 90 jours plus tard, fonctions importées) :
  α, β ajustés (mêmes 20 classes, mêmes moindres carrés) sur les seuls matchs 2018–2022 DE CE CIRCUIT ; intervalle
  z_t ± 1,2816·√(α + β v) jugé sur les seuls matchs 2023 → juin 2026 DE CE CIRCUIT.
  CRITÈRE (une couverture, pas un log loss) : la cible reste 80 % ; l'écart à la cible est |couverture − 80|, en points.
  La part Elo apprise sur le circuit est RETENUE pour ce circuit seulement si :
    — au moins 1 000 matchs jugés ;
    — couverture d'au moins 78 % (plancher de l'étude d'origine : jamais trop étroite) ;
    — elle est plus proche de la cible que la règle actuelle (RD à la Glicko) d'au moins 1 point de couverture ;
    — ce rapprochement dépasse 2 erreurs types ;
    — même sens dans l'autre sens : α, β appris sur 2023 → juin 2026 du circuit, jugés sur 2018–2022 du circuit,
      donnent aussi au moins 78 % et un écart à la cible plus petit que celui de la règle actuelle.
  ERREUR TYPE : par grappes de mois (tous les matchs partagent le même α, β, et ceux d'un même mois sont comparés au
  même état de l'Elo 90 jours plus tard) — 400 retirages des mois, graine fixe.
  POUR MÉMOIRE seulement (ne décide de rien) : la couverture des α, β mélangés de l'étude d'origine, et la largeur.
  HONNÊTETÉ : la période 2023 → juin 2026 a déjà été regardée en novembre par circuit. L'Elo lui-même reste l'outil
  commun rejoué sur toute l'archive (les joueurs passent d'un circuit à l'autre) : seuls α, β sont appris par circuit.
Aucune cote, aucun nom de joueur.

Usage : python simulateur/etude_fourchette_par_circuit.py /tmp/sackmann .
Sortie : simulateur/rapport_fourchette_par_circuit.json
"""
import datetime as dt
import json
import math
import os
import random
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_fourchette as EF  # noqa: E402

PAQUET = 674
CIBLE, RAPPROCHEMENT_MIN, MIN_ET, RETIRAGES, GRAINE = 80.0, 1.0, 2.0, 400, 20261203
APPRIS_DEBUT = dt.date(2018, 1, 1)
SORTIE = os.path.join(ICI, 'rapport_fourchette_par_circuit.json')


def dedans(e, alpha, beta):
    return abs(e['d']) <= EF.Z80 * math.sqrt(alpha + beta * e['v'])


def dedans_actuelle(e):
    return abs(e['d']) <= EF.Z80 * math.sqrt(EF.var_actuelle(e['na'], e['nb']))


def _ecart(k, n):
    return abs(100.0 * k / n - CIBLE)


def comparer(X, alpha, beta):
    """Sur les matchs X d'un circuit : couverture nouvelle / actuelle, rapprochement de la cible et son erreur type
    par grappes de mois."""
    n = len(X)
    if not n:
        return {'n': 0}
    M = {}
    for e in X:
        m = M.setdefault((e['date'].year, e['date'].month), [0, 0, 0])
        m[0] += 1
        m[1] += dedans(e, alpha, beta)
        m[2] += dedans_actuelle(e)
    kn, ka = sum(m[1] for m in M.values()), sum(m[2] for m in M.values())
    gain = _ecart(ka, n) - _ecart(kn, n)
    mois, rnd, T = list(M.values()), random.Random(GRAINE), []
    for _ in range(RETIRAGES if len(mois) > 1 else 0):
        S = [mois[rnd.randrange(len(mois))] for _ in mois]
        nn = sum(s[0] for s in S)
        T.append(_ecart(sum(s[2] for s in S), nn) - _ecart(sum(s[1] for s in S), nn))
    et = None
    if T:
        mt = sum(T) / len(T)
        et = math.sqrt(sum((t - mt) ** 2 for t in T) / (len(T) - 1))
    ln = sum(EF.Z80 * math.sqrt(alpha + beta * e['v']) for e in X) / n
    la = sum(EF.Z80 * math.sqrt(EF.var_actuelle(e['na'], e['nb'])) for e in X) / n
    return {'n': n, 'mois': len(M), 'couverture_nouvelle_pct': round(100.0 * kn / n, 2),
            'couverture_actuelle_pct': round(100.0 * ka / n, 2),
            'ecart_cible_nouvelle': round(_ecart(kn, n), 2), 'ecart_cible_actuelle': round(_ecart(ka, n), 2),
            'rapprochement': round(gain, 2), 'erreur_type': round(et, 2) if et is not None else None,
            'erreurs_types': round(gain / et, 2) if et else None,
            'demi_largeur_logit_nouvelle': round(ln, 4), 'demi_largeur_logit_actuelle': round(la, 4)}


def _ajuster(X):
    """EF.ajuster, ou (None, None, []) quand il y a trop peu de matchs pour former une seule classe de 50."""
    try:
        return EF.ajuster(X)
    except ZeroDivisionError:
        return None, None, []


def juger_circuit(A, J, melange=None):
    """A : matchs 2018–2022 du circuit ; J : matchs 2023 → juin 2026 du circuit ; melange : (α, β) de l'origine."""
    alpha, beta, classes = EF.ajuster(A)
    b = comparer(J, alpha, beta)
    ai, bi, _ = _ajuster(J)
    inv = comparer(A, ai, bi) if ai is not None else {'n': 0}
    R = []
    if b.get('n', 0) < EF.MATCHS_MIN:
        R.append(f"moins de {EF.MATCHS_MIN} matchs jugés ({b.get('n', 0)})")
    if b.get('couverture_nouvelle_pct', 0) < EF.COUVERTURE_MIN:
        R.append('couverture sous 78 %')
    if b.get('rapprochement', -1) < RAPPROCHEMENT_MIN:
        R.append("pas plus proche de la cible d'au moins 1 point")
    if (b.get('erreurs_types') or 0) <= MIN_ET:
        R.append('rapprochement à 2 erreurs types ou moins')
    if inv.get('couverture_nouvelle_pct', 0) < EF.COUVERTURE_MIN or inv.get('rapprochement', -1) <= 0:
        R.append("pas le même sens dans l'autre sens")
    out = {'alpha': round(alpha, 5), 'beta': round(beta, 4), 'matchs_apprentissage': len(A), 'classes': len(classes),
           'jugement_2023_2026': b,
           'sens_inverse': {'alpha_2023_2026': round(ai, 5) if ai is not None else None,
                            'beta_2023_2026': round(bi, 4) if bi is not None else None,
                            'jugement_sur_2018_2022': inv},
           'retenue': not R, 'raisons': R}
    if melange:
        m = comparer(J, *melange)
        out['pour_memoire_melange'] = {'alpha': round(melange[0], 5), 'beta': round(melange[1], 4),
                                       'couverture_pct': m.get('couverture_nouvelle_pct'),
                                       'ecart_cible': m.get('ecart_cible_nouvelle'),
                                       'demi_largeur_logit': m.get('demi_largeur_logit_nouvelle')}
    return out


def main(argv):
    archive = argv[1] if len(argv) > 1 else '/tmp/sackmann'
    M = EF.D.charger(archive, 2018)
    fin = max(m['date'] for m in M)
    lignes, sd, sn, _ = EF.rejouer(M)
    E_ = EF.ecarts(lignes, sd, sn, fin)
    app = [e for e in E_ if APPRIS_DEBUT <= e['date'] <= EF.APPRENTISSAGE_FIN]
    jug = [e for e in E_ if EF.JUGEMENT[0] <= e['date'] <= EF.JUGEMENT[1]]
    am, bm, _ = EF.ajuster(app)
    out = {}
    for c in EF.CIRCUITS:
        v = out[c] = juger_circuit([e for e in app if e['circuit'] == c], [e for e in jug if e['circuit'] == c], (am, bm))
        b, i = v['jugement_2023_2026'], v['sens_inverse']['jugement_sur_2018_2022']
        print(f"{c} : α {v['alpha']} β {v['beta']} ({v['matchs_apprentissage']} appris) · jugés {b.get('n')} · couverture "
              f"{b.get('couverture_nouvelle_pct')} % (actuelle {b.get('couverture_actuelle_pct')} %, mélange "
              f"{v['pour_memoire_melange']['couverture_pct']} %) · rapprochement {b.get('rapprochement')} ± {b.get('erreur_type')} "
              f"· inverse {i.get('couverture_nouvelle_pct')} % contre {i.get('couverture_actuelle_pct')} % · "
              f"{'RETENUE' if v['retenue'] else 'non retenue ' + str(v['raisons'])}")
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien ne change dans l'algo",
           'regle': __doc__.split('RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL. ')[1].split('Usage')[0].strip(),
           'horizon_jours': EF.HORIZON, 'apprentissage': '2018–2022', 'jugement': '2023 → juin 2026',
           'fin_archive': fin.isoformat(), 'resultats': out}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
