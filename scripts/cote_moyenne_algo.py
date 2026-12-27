#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/cote_moyenne_algo.py — paquet 1140 (27/12/2026). LA COTE MOYENNE QUAND L'ALGO DONNE 70 % OU PLUS.

Un membre du vestiaire : « Si on pouvait avoir la cote moyenne, ça serait assez représentatif ». Lucas : « Donne-les-moi ou
envoie-les sur le Telegram privé ». PRIVÉ (Telegram) : rien ne va sur le site, l'algo ne lit aucune cote.

RÈGLE (écrite avant de lancer) : la victoire du favori de l'algo, à 70 % ou plus, et la dernière cote avant le match.
  TENNIS : % publiés avant les matchs (« figes » de l'étude 1108), ATP, WTA, Challenger ; ITF exclu.
  FOOT : les 7 championnats, saisons 2022-23 à 2025-26 rejouées (analyse_algo_cotes.charger_foot). Pas les Coupes d'Europe : pas
    de cotes de fin dans cette source.
  BASKET : % figés avant le match, cotes relevées depuis le 12/12/2026.
Cote moyenne = moyenne simple. Sous 200 matchs, un sport n'entre pas dans la réponse à publier. Un sport illisible n'empêche
pas les autres. Journal public : des nombres de matchs seulement (scripts/discret.py).

Usage : python scripts/cote_moyenne_algo.py --sortie DOSSIER (hors du dépôt) [--racine .]
"""
from __future__ import annotations

import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
if ICI not in sys.path:
    sys.path.insert(0, ICI)
import analyse_algo_cotes as AC  # noqa: E402
import preuve_apres_coup as PA  # noqa: E402

TF = PA.TF
SEUIL, N_MIN = 0.70, 200
NOMS = {'tennis': '🎾 Tennis', 'foot': '⚽ Foot, 7 championnats', 'basket': '🏀 Basket'}


def lire_tennis(racine) -> list:
    ech, _ = TF.charger_echantillons(racine)
    return [{'p': x['p'], 'c': x['c'], 'g': bool(x['y'])} for x in PA.favoris(PA.cotes_cotes(ech.get('figes') or []))]


def lire_foot() -> list:
    return [{'p': x['p'], 'c': x['cote'], 'g': x['gagne']} for x in AC.charger_foot()[0] if x['style'] == 'Victoire']


def lire_basket() -> list:
    C = AC.lire_coffre()
    return [{'p': x['p'], 'c': x['cote'], 'g': x['gagne']} for x in AC.cas_basket(C['suivis'], C['docs'], C['lignes'])]


def mesure(L: list) -> dict:
    L = [x for x in L if x['p'] >= SEUIL - 1e-9]
    n = len(L)
    if not n:
        return {'n': 0}
    ok = sum(x['g'] for x in L)
    return {'n': n, 'ok': ok, 'pct': 100 * ok / n, 'cote': sum(x['c'] for x in L) / n, 'rendu': 100 * sum(x['c'] for x in L if x['g']) / n}


def _n(v, d=0):
    return f'{v:.{d}f}'.replace('.', ',')


def message(M: dict) -> str:
    L = ["💶 <b>Cote moyenne quand l'algo donne 70 % ou plus</b> (privé)", '']
    for s, nom in NOMS.items():
        x = M.get(s)
        if x is None:
            L.append(f'{nom} : lecture impossible')
        elif not x['n']:
            L.append(f'{nom} : aucun match avec une cote')
        else:
            L.append(f"{nom} : cote moyenne <b>{_n(x['cote'], 2)}</b>, réussite {_n(x['pct'])} % ({x['ok']} sur {x['n']}). "
                     f"100 € misés à chaque fois : {_n(x['rendu'], 1)} € rendus en moyenne" + (' — trop peu de matchs' if x['n'] < N_MIN else ''))
    return '\n'.join(L + ['', "Seuls les matchs reliés à une cote comptent : les totaux peuvent différer de ceux du site. Dernière cote avant le match, chez "
                              "le book de référence ; en France, elles sont souvent plus basses."])


def reponse(M: dict) -> str:
    """Le texte à copier dans la discussion : sports d'au moins 200 matchs. '' si aucun."""
    ok = [s for s in NOMS if (M.get(s) or {}).get('n', 0) >= N_MIN]
    if not ok:
        return ''
    L = ["Voilà les cotes moyennes, quand l'algo donne 70 % ou plus 👇", '']
    L += [f"{NOMS[s]} : cote moyenne {_n(M[s]['cote'], 2)}, {_n(M[s]['pct'])} % de réussite ({M[s]['ok']} sur {M[s]['n']})" for s in ok]
    if 'basket' not in ok:
        L.append('🏀 Basket : pas encore assez de matchs avec une cote.')
    return '\n'.join(L + ['', "Ce sont les dernières cotes avant le match. L'algo ne les regarde pas pour faire ses %. Une info, pas un conseil de pari."])


def main(argv) -> int:
    def opt(nom, defaut=None):
        return argv[argv.index(nom) + 1] if nom in argv and argv.index(nom) + 1 < len(argv) else defaut
    racine, sortie = os.path.abspath(opt('--racine', RACINE)), opt('--sortie')
    if not sortie or not TF.hors_depot(sortie, racine):
        raise SystemExit('::error::--sortie DOSSIER obligatoire, HORS du dépôt (résultat privé)')
    os.makedirs(sortie, exist_ok=True)
    M = {}
    for s, f in (('tennis', lambda: lire_tennis(racine)), ('foot', lire_foot), ('basket', lire_basket)):
        try:
            M[s] = mesure(f())
            print(f"{s} : {M[s]['n']} matchs avec une cote")
        except Exception as e:  # noqa: BLE001 : un sport illisible n'empêche pas les autres
            M[s] = None
            print(f'::warning::{s} : lecture impossible ({type(e).__name__})')
    for nom, t in (('resume', message(M)), ('reponse', reponse(M))):
        if t:
            with open(os.path.join(sortie, nom + '.txt'), 'w', encoding='utf-8') as f:
                f.write(t)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
