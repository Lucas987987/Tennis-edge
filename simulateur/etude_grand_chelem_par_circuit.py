#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_grand_chelem_par_circuit.py — LA PENTE GRAND CHELEM, CIRCUIT PAR CIRCUIT (03/12/2026, paquet 671, Lucas : « On
attaque le point 4 », audit « circuits indépendants »).

POURQUOI. En production (grand_chelem.json, paquet 231, décision de Lucas du 11/11) : une pente COMMUNE 1,235 apprise
sur ATP + WTA ensemble (2018–2022), appliquée aux deux circuits. La règle du projet : chaque circuit appris et jugé seul.

RÈGLE (celle du projet, écrite le 03/12/2026 avant ce calcul). CHAQUE CIRCUIT SEUL (ATP, WTA), tableau principal des
Grands Chelems, même base que l'étude 231 (Elo de production + les trois signaux solides, etude_outsiders.py) :
  pente apprise sur 2018–2022 de CE circuit, jugée sur 2023 → juin 2026 de CE circuit ;
  RETENUE si : au moins 1 000 matchs jugés ; gain de log loss ≥ 0,001 par match ; plus de 2 erreurs types ; même sens
  dans l'autre sens (pente réapprise sur 2023 → du même côté de 1, et gain sur 2018–2022).
  HONNÊTETÉ : la période 2023 → juin 2026 a déjà été regardée en novembre (pentes propres ~1,21 publiées « pour mémoire ») ;
  ce rejeu n'est donc pas une preuve neuve, c'est l'application de la règle par circuit aux mêmes chiffres.
Rien ne change dans l'algo par ce paquet : la décision revient à Lucas. Aucune cote, aucun nom.

Usage : python simulateur/etude_grand_chelem_par_circuit.py /tmp/sackmann .
Sortie : simulateur/rapport_grand_chelem_par_circuit.json
"""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_outsiders as EO  # noqa: E402

PAQUET = 671
SORTIE = os.path.join(ICI, 'rapport_grand_chelem_par_circuit.json')


def _z(rows, c, juge):
    return [r['zb'] for r in rows if r['c'] == c and r['niveau'] == 'G' and (r['d'] >= EO.COUPURE) == juge]


def juger(A, J):
    k = EO.pente(A)
    b = EO.bilan(J, [k * z for z in J])
    kinv = EO.pente(J)
    binv = EO.bilan(A, [kinv * z for z in A])
    raisons = []
    if b.get('matchs', 0) < EO.MIN_JUGES:
        raisons.append(f"moins de {EO.MIN_JUGES} matchs jugés ({b.get('matchs', 0)})")
    if (b.get('gain') or -1) < EO.MARGE:
        raisons.append('gain sous 0,001')
    if (b.get('erreurs_types') or 0) <= EO.MIN_ERREURS_TYPES:
        raisons.append('gain à 2 erreurs types ou moins')
    if (k > 1) != (kinv > 1) or (binv.get('gain') or -1) <= 0:
        raisons.append("pas de gain dans l'autre sens")
    return {'pente_apprise_2018_2022': round(k, 3), 'jugement_2023_2026': b,
            'sens_inverse': {'pente_2023_2026': round(kinv, 3), 'gain_sur_2018_2022': binv.get('gain')},
            'retenue': not raisons, 'raisons': raisons}


def main(argv):
    archive, racine = argv[1], (argv[2] if len(argv) > 2 else '.')
    rows = EO.lignes(archive, racine)
    EO.poser_la_base(rows)
    out = {c: juger(_z(rows, c, False), _z(rows, c, True)) for c in ('ATP', 'WTA')}
    for c, v in out.items():
        b = v['jugement_2023_2026']
        print(f"{c} : pente {v['pente_apprise_2018_2022']} (2018–2022) · jugés {b.get('matchs')} · favori {b.get('favori_reel_pct')} % "
              f"pour {b.get('favori_annonce_pct')} % · gain {b.get('gain')} ± {b.get('erreur_type')} ({b.get('erreurs_types')} e.t.) · "
              f"inverse {v['sens_inverse']} · {'RETENUE' if v['retenue'] else 'non retenue ' + str(v['raisons'])}")
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien ne change dans l'algo par ce paquet",
           'regle': __doc__.split('RÈGLE (')[1].split('Usage')[0].strip(), 'resultats': out}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
