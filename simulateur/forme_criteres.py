#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
forme_criteres.py — FANTÔME « FORME DANS LE JEU » (06/12/2026, paquet 719, décision de Lucas après l'étude 718).

L'étude simulateur/etude_forme_criteres.py (archive 2018–2022 apprise, 2023 → juin 2026 jugée une fois) a retenu,
sur l'ATP et la WTA, la forme « points gagnés au total » : les 42 derniers jours contre les 42 à 365 jours d'avant,
corrigés de la surface et de ce que chaque adversaire concède d'habitude. Le Challenger n'a rien retenu. Le critère
« points derrière la 1re » (WTA) n'est pas suivi : il fait partie du total (pas de double compte).

ICI, LA VERSION DE PRODUCTION, BRANCHÉE SUR NOS FEUILLES : comme l'Elo, l'archive (jusqu'au 08/06/2026) puis nos
feuilles (feuilles/, statistiques TennisApi, sans les matchs déjà dans l'archive : feuilles.apres_archive). Les feuilles
anciennes collectées après coup ne sont PAS lues : l'algo ne les lit pas tant que leur étude n'a pas conclu. Dès
juin 2027, la forme ne viendra plus que de nos feuilles. Exactement le même calcul que l'étude
(etude_forme_criteres.Forme), avec les β appris sur 2018–2022 et FIGÉS : ATP 5,408, WTA 3,881. Le décalage s'ajoute au
logit du % affiché :
    p' = σ(logit p + β · (forme_home − forme_away))
MODÈLE FANTÔME SEULEMENT : jamais affiché, jamais dans le %. Après chaque match, affiché contre fantôme sur le vainqueur
réel (apres_match : fantome_forme_criteres), jugé par simulateur/fantomes_circuits.py, circuit par circuit, avec la
règle cumulée habituelle (300 matchs, 2 erreurs types). Lucas décide de l'activation vers la mi-janvier 2027 au vu du
fantôme (deux semaines après la reprise) ; s'il est activé, même règle de retrait.

VÉRIFICATION 2026 (même paquet, règle écrite avant résultat) : `python simulateur/forme_criteres.py --verifier .`
rejoue les MÊMES sources que la production jour par jour (forme connue la veille au soir) et applique le décalage, β FIGÉS, au % RÉELLEMENT
affiché par l'algo (simulateur/pronostics_hors_echantillon.jsonl.gz, depuis le 27/07/2026), circuit par circuit :
  COHÉRENT avec l'étude si le gain de log loss est positif ET si β réappris sur ces matchs est positif ;
  CONTRAIRE si le gain est négatif de plus de 2 erreurs types (on arrête le fantôme et on le dit à Lucas) ;
  sinon NON CONCLUANT (trop peu de matchs). Rien n'est décidé sur ce rejeu : il vérifie la mécanique et la source.
Rapport : simulateur/rapport_forme_criteres_2026.json (comptes et moyennes, aucun nom).
"""
import collections
import datetime as dt
import gzip
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

import etude_forme_criteres as EF  # noqa: E402

CRITERE = 'tot'
BETA = {'ATP': 5.408, 'WTA': 3.881}         # appris sur 2018–2022 (rapport_forme_criteres.json), figés
RECUL_J = EF.LONG_J + EF.FENETRE_J + 14    # feuilles lues : ce qu'il faut pour la référence de 365 jours
HORS_ECHANTILLON = os.path.join('simulateur', 'pronostics_hors_echantillon.jsonl.gz')
RAPPORT = os.path.join('simulateur', 'rapport_forme_criteres_2026.json')
MIN_ERREURS_TYPES = 2.0


def _lg(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 30.0), -30.0)))


def matchs_sources(racine, depuis=None, archive=None):
    """L'archive puis nos feuilles d'après (sans doublons de fin d'archive), format donnees.charger, triés par date."""
    import donnees as DN
    import feuilles as FE
    archive = archive or os.environ.get('SACKMANN_DIR', '/tmp/sackmann')
    S = DN.charger(archive, (depuis.year if depuis else 2012)) if os.path.isdir(archive) else []
    M = S + FE.apres_archive(S, FE.charger(racine), racine)
    if depuis:
        M = [m for m in M if m['date'] >= depuis]
    M.sort(key=lambda m: (m['date'], m.get('tour', 0), m.get('num', 0)))
    return M


class FormeCriteres:
    """État de la forme de tous les joueurs à un jour donné (toutes les feuilles jusqu'à ce jour inclus)."""

    def __init__(self, matchs, cle, jour):
        self.fo, self.jour, self.cle = EF.Forme(), jour, cle
        for m in matchs:
            if m['date'] > jour:
                break
            self._jouer(m)

    def _jouer(self, m):
        g, p = self.cle(m.get('nom_g')), self.cle(m.get('nom_p'))
        if g and p and g != p and m.get('circuit') in EF.CIRCUITS:
            self.fo.jouer(g, p, m['date'], m['circuit'], m.get('surface'), m.get('detail'))

    @classmethod
    def depuis(cls, racine, cle, jour=None):
        jour = jour or dt.date.today()
        return cls(matchs_sources(racine, jour - dt.timedelta(days=RECUL_J)), cle, jour)

    def forme(self, k):
        return self.fo.forme(k, CRITERE, self.jour)

    def ecart(self, h, a):
        fh, fa = self.forme(h), self.forme(a)
        return None if fh is None or fa is None else fh - fa

    def controle(self, p_home, c, h, a):
        """{p_home, x, decalage} du fantôme, ou None (circuit non retenu, forme inconnue, % absent)."""
        b = BETA.get(c)
        if not b or p_home is None:
            return None
        x = self.ecart(h, a)
        if x is None or abs(x) < 1e-9:
            return None
        d = b * x
        return {'p_home': round(_sg(_lg(p_home) + d), 4), 'x': round(x, 5), 'decalage': round(d, 4)}


# ------------------------------------------------------------------ vérification 2026 (vrai algo comme base)
def rejouer(matchs, cle, cibles):
    """cibles : {id TennisApi: ligne hors échantillon}. Jour par jour : la forme est lue AVANT d'ajouter les matchs du
    jour (connue la veille au soir). Renvoie [(circuit, z du vainqueur, x vu du vainqueur, jour)]."""
    fo, out = EF.Forme(), []
    par_jour = collections.defaultdict(list)
    for m in matchs:
        par_jour[m['date']].append(m)
    for jour in sorted(par_jour):
        J = par_jour[jour]
        for m in J:
            o = cibles.get(m.get('id'))
            c = (o or {}).get('circuit')
            if not o or c not in EF.CIRCUITS or o.get('p_algo') is None or o.get('gagnant') not in ('home', 'away'):
                continue
            g, p = cle(m.get('nom_g')), cle(m.get('nom_p'))
            if not g or not p or g == p:
                continue
            fg, fp = fo.forme(g, CRITERE, jour), fo.forme(p, CRITERE, jour)
            pa = float(o['p_algo'])
            z = _lg(pa) if o['gagnant'] == 'home' else _lg(1 - pa)
            out.append((c, z, None if fg is None or fp is None else fg - fp, jour.isoformat()))
        for m in J:
            g, p = cle(m.get('nom_g')), cle(m.get('nom_p'))
            if g and p and g != p and m.get('circuit') in EF.CIRCUITS:
                fo.jouer(g, p, jour, m['circuit'], m.get('surface'), m.get('detail'))
    return out


def juger_2026(lignes):
    res = {}
    for c in EF.CIRCUITS:
        T = [t for t in lignes if t[0] == c]
        L = [t for t in T if t[2] is not None]
        Z, X = [t[1] for t in L], [t[2] for t in L]
        b = BETA.get(c)
        b_r = EF.apprendre_beta(Z, X) if L else 0.0
        r = {'circuit': EF.NOM_CIRCUIT[c], 'pronostics': len(T), 'avec_forme': len(L),
             'couverture_pct': round(100 * len(L) / len(T), 1) if T else None,
             'beta_fige': b, 'beta_reappris_2026': round(b_r, 3),
             'periode': [min(t[3] for t in L), max(t[3] for t in L)] if L else None}
        if b and L:
            bil = EF.bilan(Z, [z + b * x for z, x in zip(Z, X)])
            r['avec_beta_fige'] = bil
            g, et = bil.get('gain'), bil.get('erreur_type')
            if g is not None and et and g < -MIN_ERREURS_TYPES * et:
                r['verdict'] = 'CONTRAIRE'
            elif g is not None and g > 0 and b_r > 0:
                r['verdict'] = 'COHÉRENT'
            else:
                r['verdict'] = 'NON CONCLUANT'
            S = sorted(zip(Z, X), key=lambda t: abs(t[1]))
            haut = [t for t in S[3 * len(S) // 4:] if t[1] != 0]
            ann = [(_sg(z) if x > 0 else 1 - _sg(z), 1.0 if x > 0 else 0.0) for z, x in haut]
            if ann:
                r['quart_le_plus_marque'] = {'matchs': len(ann),
                                             'meilleure_forme_annonce_pct': round(100 * sum(t[0] for t in ann) / len(ann), 1),
                                             'meilleure_forme_reel_pct': round(100 * sum(t[1] for t in ann) / len(ann), 1)}
        else:
            r['verdict'] = 'non suivi (circuit non retenu par l\'étude)' if not b else 'aucun match'
        res[c] = r
    return res


def verifier(racine):
    import elo as E
    try:
        with open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8') as f:
            alias = dict(E.migrer_etat(json.load(f)).get('alias') or {})
    except (OSError, ValueError):
        alias = {}
    cle = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None  # noqa: E731
    with gzip.open(os.path.join(racine, HORS_ECHANTILLON), 'rt', encoding='utf-8') as f:
        cibles = {o.get('id'): o for o in (json.loads(l) for l in f if l.strip()) if o.get('id') is not None}
    M = matchs_sources(racine, dt.date(2025, 1, 1))
    res = juger_2026(rejouer(M, cle, cibles))
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': 719,
           'regle': ("β figés de l'étude 718 appliqués au % réellement affiché (hors échantillon, depuis le 27/07/2026), "
                     "forme tirée de nos feuilles et connue la veille ; COHÉRENT si gain > 0 et β réappris > 0 ; CONTRAIRE "
                     "si gain < −2 erreurs types ; sinon NON CONCLUANT. Rien n'est décidé sur ce rejeu."),
           'matchs_lus': len(M), 'circuits': {EF.NOM_CIRCUIT[c]: res[c] for c in EF.CIRCUITS}}
    with open(os.path.join(racine, RAPPORT), 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(json.dumps(doc, ensure_ascii=False, indent=1))
    return doc


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    racine = args[0] if args else os.path.join(ICI, '..')
    if '--verifier' in sys.argv:
        verifier(racine)
    else:
        import elo as E
        F = FormeCriteres.depuis(racine, E.cle)
        for n in args[1:3]:
            print(n, F.forme(E.cle(n)))
