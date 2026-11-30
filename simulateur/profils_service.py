#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
profils_service.py — profil de service et de retour de chaque joueur (22/10/2026).

Tiré des feuilles de match de l'archive Sackmann (jusqu'en juin 2026) :
  au service : f   = % de 1re balle dans le court        (1stIn / svpt)
               a   = aces par 1re balle dans le court      (ace / 1stIn)
               w1  = points gagnés derrière la 1re balle   (1stWon / 1stIn)
               d   = doubles fautes par 2e balle           (df / 2es balles)
               w2j = points gagnés quand la 2e balle est jouée (2ndWon / (2es balles − df))
  au retour  : ra  = aces concédés par 1re balle adverse dans le court
               r1  = points perdus derrière la 1re balle adverse (= w1 de l'adversaire)
               r2j = points perdus quand la 2e balle adverse est jouée

Chaque taux est une moyenne pondérée dans le temps (demi-vie 1 an), ramenée
vers la moyenne (deux étages, fixés d'avance, jamais réglés sur les résultats) :
  1. tous terrains : vers la moyenne du circuit (ATP, WTA, Challenger) ;
  2. par surface   : vers « moyenne du circuit sur cette surface + écart du
     joueur tous terrains » (en logit). Un joueur qui a peu joué sur gazon garde
     son style, à l'échelle du gazon.
Force du rappel (en nombre de balles) : PRIOR ci-dessous.

POINT-IN-TIME : Profils.ajouter() reçoit les matchs dans l'ordre, et le
backtest n'ajoute un tournoi qu'une fois terminé (champ `fin`).

22/10/2026 : les feuilles de match collectées depuis (feuilles/, TennisApi) prolongent
l'archive : seuls les matchs APRÈS la fin de l'archive sont ajoutés (pas de doublon).

Usage : python simulateur/profils_service.py <archive Sackmann> [racine]
        -> simulateur/profils_service.json (sommes pondérées par joueur).
"""
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import donnees  # noqa: E402
import elo as E  # noqa: E402
import feuilles as FE  # noqa: E402
import ajustement as AJ  # noqa: E402

SORTIE = os.path.join(ICI, 'profils_service.json')
DEMI_VIE = 365.0
REF = dt.date(2016, 1, 1)
SURFACES = ('Hard', 'Clay', 'Grass')
# Sommes stockées (ordre fixe) : service puis retour (statistiques de l'adversaire).
CHAMPS = ('svpt', 'in1', 'w1', 'ace', 'sec', 'df', 'w2',
          'o_in1', 'o_w1', 'o_ace', 'o_sec', 'o_df', 'o_w2')
I = {c: i for i, c in enumerate(CHAMPS)}
# taux : (numérateur, dénominateur, force du rappel en balles)
TAUX = {'f': ('in1', 'svpt', 150), 'a': ('ace', 'in1', 150), 'w1': ('w1', 'in1', 200),
        'd': ('df', 'sec', 150), 'w2j': ('w2', 'sec-df', 200),
        'ra': ('o_ace', 'o_in1', 400), 'r1': ('o_w1', 'o_in1', 400), 'r2j': ('o_w2', 'o_sec-o_df', 400)}
REPLI = {'f': 0.62, 'a': 0.10, 'w1': 0.72, 'd': 0.07, 'w2j': 0.56, 'ra': 0.10, 'r1': 0.72, 'r2j': 0.56}


def _lg(x):
    x = min(max(x, 1e-4), 1 - 1e-4)
    return math.log(x / (1 - x))


def _sg(z):
    return 1 / (1 + math.exp(-z))


def _val(s, nom):
    if nom == 'sec-df':
        return s[I['sec']] - s[I['df']]
    if nom == 'o_sec-o_df':
        return s[I['o_sec']] - s[I['o_df']]
    return s[I[nom]]


def sommes_du_match(d_moi, d_adv):
    """13 sommes d'un joueur pour un match (detail Sackmann : svpt, in1, w1, w2, ace, df, …)."""
    sv, in1, w1, w2, ace, df = d_moi[:6]
    osv, oin1, ow1, ow2, oace, odf = d_adv[:6]
    return (sv, in1, w1, ace, sv - in1, df, w2, oin1, ow1, oace, osv - oin1, odf, ow2)


class Profils:
    def __init__(self, demi_vie=DEMI_VIE, prior_mult=1.0):
        self.hl = demi_vie
        self.prior_mult = max(.1, float(prior_mult))
        self.j = {}          # (joueur, surface | 'all') -> sommes pondérées
        self.m = {}          # (circuit, surface | 'all') -> sommes pondérées
        self.noms = {}

    def _poids(self, jour):
        return 2.0 ** ((jour - REF).days / self.hl)

    def _ajouter(self, table, cle, val, w):
        s = table.get(cle)
        if s is None:
            s = table[cle] = [0.0] * len(CHAMPS)
        for i, v in enumerate(val):
            s[i] += w * v

    def ajouter(self, m, cle_g=None, cle_p=None):
        """Ajoute les deux feuilles d'un match Sackmann (m['detail'] requis)."""
        if not m.get('detail'):
            return
        w = self._poids(m['fin'])
        g, p = cle_g or m['gagnant'], cle_p or m['perdant']
        dw, dl = m['detail']['w'], m['detail']['l']
        for j, a, b, nom in ((g, dw, dl, m.get('nom_g')), (p, dl, dw, m.get('nom_p'))):
            v = sommes_du_match(a, b)
            for surf in ('all', m['surface']):
                self._ajouter(self.j, (j, surf), v, w)
                self._ajouter(self.m, (m['circuit'], surf), v, w)
            if nom:
                self.noms[j] = nom

    # ---------------------------------------------------------------- lecture
    def moyenne(self, circuit, surface):
        """Profil moyen du circuit sur la surface (repli : tous terrains, puis ATP/WTA, puis valeurs fixes)."""
        rep = {'CH': 'ATP', 'ITF': 'WTA', 'ITFH': 'CH'}.get(circuit)
        for c, s in ((circuit, surface), (circuit, 'all'), (rep, surface), (rep, 'all')):
            x = self.m.get((c, s))
            if x and x[I['svpt']] > 0:
                return {k: (_val(x, num) / _val(x, den) if _val(x, den) > 0 else REPLI[k])
                        for k, (num, den, _) in TAUX.items()}
        return dict(REPLI)

    def profil(self, joueur, circuit, surface, jour):
        """Profil rétréci (deux étages), à l'échelle du circuit et de la surface du match.
        Renvoie (profil, balles de service effectives du joueur)."""
        mu_all, mu_s = self.moyenne(circuit, 'all'), self.moyenne(circuit, surface)
        facteur = 1.0 / self._poids(jour)          # sommes ramenées à leur poids au jour du match
        sa, ss = self.j.get((joueur, 'all')), self.j.get((joueur, surface))
        out = {}
        for k, (num, den, force) in TAUX.items():
            force *= self.prior_mult
            dev = 0.0
            if sa:
                n = _val(sa, den) * facteur
                x = _val(sa, num) * facteur
                r_all = (x + force * mu_all[k]) / (n + force)
                dev = _lg(r_all) - _lg(mu_all[k])
            prior = _sg(_lg(mu_s[k]) + dev)
            if ss:
                n = _val(ss, den) * facteur
                x = _val(ss, num) * facteur
                out[k] = (x + force * prior) / (n + force)
            else:
                out[k] = prior
        n_eff = (sa[I['svpt']] * facteur) if sa else 0.0
        return out, n_eff

    # ---------------------------------------------------------------- export
    def exporter(self, jour, depuis=None, n_min=50.0):
        facteur = 1.0 / self._poids(jour)
        J = {}
        for (j, s), v in self.j.items():
            tot = self.j.get((j, 'all'))
            if not tot or tot[I['svpt']] * facteur < n_min:
                continue
            J.setdefault(j, {'nom': self.noms.get(j, j), 'sommes': {}})['sommes'][s] = [round(x * facteur, 1) for x in v]
        Mo = {f"{c} {s}": [round(x * facteur, 1) for x in v] for (c, s), v in self.m.items()}
        return {'jour': jour.isoformat(), 'demi_vie_j': self.hl, 'prior_mult': self.prior_mult, 'champs': list(CHAMPS),
                'taux': {k: list(v) for k, v in TAUX.items()}, 'moyennes': Mo, 'joueurs': J}

    @classmethod
    def importer(cls, doc):
        """Profils lus depuis profils_service.json (sommes au jour d'export ; jour du match = jour d'export)."""
        P = cls(doc.get('demi_vie_j', DEMI_VIE), doc.get('prior_mult', 1.0))
        jour = dt.date.fromisoformat(doc['jour'])
        w = P._poids(jour)
        for k, v in (doc.get('moyennes') or {}).items():
            c, _, s = k.partition(' ')
            P.m[(c, s)] = [x * w for x in v]
        for j, d in (doc.get('joueurs') or {}).items():
            P.noms[j] = d.get('nom', j)
            for s, v in d['sommes'].items():
                P.j[(j, s)] = [x * w for x in v]
        P.jour_export = jour
        P.ajuste = AJ.importer(doc['ajuste']) if doc.get('ajuste') else None
        P.jeux = doc.get('jeux') or {}
        P.resultats = doc.get('resultats_R') or {}
        return P


def construire(M, jusqu_au=None, cle=None, demi_vie=DEMI_VIE, prior_mult=1.0):
    """Profils de tous les matchs terminés avant `jusqu_au` (tous si None). cle : nom -> clé joueur."""
    P = Profils(demi_vie, prior_mult)
    for m in M:
        if jusqu_au and m['fin'] >= jusqu_au:
            continue
        if cle:
            P.ajouter(m, cle(m['nom_g']), cle(m['nom_p']))
        else:
            P.ajouter(m)
    return P


def main(argv):
    dossier = argv[1] if len(argv) > 1 else 'sackmann'
    M = donnees.charger(dossier, 2016)
    if not M:
        print(f"::error::aucun match Sackmann sous {dossier}")
        return 1
    racine = argv[2] if len(argv) > 2 else os.path.join(ICI, '..')
    fin_sack = max(m['date'] for m in M)
    # 30/11/2026 (paquet 591) : nos feuilles à la place de l'archive depuis 2023 (étude du paquet 588) ; retour arrière :
    # NOS_DONNEES=0 (l'archive puis nos feuilles d'après, sans les doublons de fin d'archive, comme au paquet 587)
    import nos_donnees as ND
    tout, source_hist = ND.avec_feuilles_apres(M, racine)
    F = [m for m in tout if m['date'] > fin_sack]
    tout.sort(key=lambda m: m['date'])
    fin = max(m['date'] for m in tout)
    try:
        with open(os.path.join(ICI, 'choix_simulation.json'), encoding='utf-8') as f:
            reglage_profil = (json.load(f).get('profils_hierarchiques') or {})
    except (OSError, ValueError):
        reglage_profil = {}
    actif = reglage_profil if reglage_profil.get('adopte') else {}
    P = construire(tout, cle=E.cle, demi_vie=actif.get('demi_vie', DEMI_VIE),
                   prior_mult=actif.get('prior_mult', 1.0))
    doc = P.exporter(fin)
    doc['genere_le'] = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    if source_hist == 'nos_feuilles_depuis_2023':          # 591
        doc['source'] = ("archive Jeff Sackmann (CC BY-NC-SA 4.0) avant 2023 (Challenger : avant 2024) et pour l'ITF, "
                         f"puis nos feuilles TennisApi jusqu'au {fin}")
    else:
        doc['source'] = ('archive Jeff Sackmann (CC BY-NC-SA 4.0) jusqu\'au ' + fin_sack.isoformat()
                         + (f", puis {sum(1 for m in F if m.get('detail'))} feuilles TennisApi jusqu'au {fin}" if F else ''))
    doc['archive_jusqu_au'] = fin_sack.isoformat()
    doc['historique'] = source_hist                          # 591 : « nos_feuilles_depuis_2023 » ou « archive »
    # 22/10/2026 : statistiques ajustées au niveau des adversaires (ajustement.py), joueurs actifs depuis 2023.
    actifs = {E.cle(n) for m in tout if m['date'] >= dt.date(2023, 1, 1) for n in (m['nom_g'], m['nom_p'])}
    try:
        with open(os.path.join(ICI, 'choix_simulation.json'), encoding='utf-8') as f:
            choix = json.load(f)
    except (OSError, ValueError):
        choix = {}
    n0 = float(choix.get('n0') or AJ.N0)
    dyn = AJ.lire_dynamique(choix)          # statistiques qui évoluent dans le temps, si le test les a adoptées
    A = AJ.ajuster_choisi(tout, fin + dt.timedelta(days=1), E.cle, n0=n0, dyn=dyn,
                          n0_par_composante=choix.get('n0_par_composante') or None)
    doc['ajuste'] = A.exporter(actifs)
    # 22/10/2026 : couche « jeux » (apprend aussi des matchs sans feuille, score seul) si le test l'a adoptée
    rg = choix.get('reglage_simulation') or {}
    # 22/10/2026 : couche « résultats » (la simulation apprend de qui a gagné, match après match) si adoptée
    # version corrigée (etude_resultats.py) : n'apprend que des matchs SANS feuille — aucun double compte
    cr = choix.get('couche_resultats') or {}
    if cr.get('adopte') and float(cr.get('K') or 0) > 0:
        import resultats_points as RP
        C = RP.rejouer(tout, A, float(cr['K']), E.cle, dt.date(2023, 1, 1), sans_feuille=True)
        doc['resultats_R'] = C.exporter(actifs)
        print(f"Couche « résultats » (K = {cr['K']}, matchs sans feuille) : {len(doc['resultats_R'])} joueurs actifs")
    if rg.get('adopte') and float(rg.get('jeux') or 0) > 0:
        G = AJ.ajuster_jeux(tout, fin + dt.timedelta(days=1), E.cle, A, lam=float(rg['jeux']), tours=6)
        doc['jeux'] = {k: round(v, 4) for k, v in G.items() if k in actifs}
        print(f"Couche « jeux » (scores sans feuille) : {len(doc['jeux'])} joueurs actifs")
    doc['feuilles_ajoutees'] = sum(1 for m in F if m.get('detail'))
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    # 22/10/2026 — facteurs du match : si l'étude (facteurs.py) en a adopté, le contexte du jour
    # (forme, fatigue, vitesse des tournois, gaucher/taille, points importants) pour les pronostics.
    try:
        with open(os.path.join(ICI, 'facteurs.json'), encoding='utf-8') as f:
            adoptes = json.load(f).get('adoptes') or []
    except (OSError, ValueError):
        adoptes = []
    if adoptes:
        try:
            import facteurs as FA
            ctx = FA.exporter_contexte(racine, M, A, E.cle)
            print(f"Contexte des facteurs adoptés ({', '.join(adoptes)}) : {len(ctx.get('joueurs') or {})} joueurs")
        except Exception as e:  # le pronostic reste possible sans facteurs
            print(f"::warning::Contexte des facteurs non exporté : {e}")
    import fiches_service as FS
    fiches = FS.construire(P, fin, tout, F, E.cle)
    FS.ecrire(fiches, racine)
    print(f"Fiches service/retour du Lab : {len(fiches['joueurs'])} joueurs actifs {fiches['joueurs_par_circuit']}")
    avec = sum(1 for m in tout if m.get('detail'))
    print(f"Profils de service : {len(doc['joueurs'])} joueurs ({avec} feuilles de match sur {len(tout)}, "
          f"dont {doc['feuilles_ajoutees']} collectées après l'archive), "
          f"jusqu'au {fin} -> {SORTIE} ({os.path.getsize(SORTIE) // 1024} Ko)")
    for c in ('ATP', 'WTA', 'CH'):
        mo = P.moyenne(c, 'all')
        print(f"  {c} : 1re {100 * mo['f']:.1f} % · aces/1re {100 * mo['a']:.1f} % · gagnés 1re {100 * mo['w1']:.1f} % · "
              f"DF/2e {100 * mo['d']:.1f} % · gagnés 2e jouée {100 * mo['w2j']:.1f} %")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
