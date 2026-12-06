#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_forme_criteres.py — LA FORME PAR CRITÈRE, CORRIGÉE DES ADVERSAIRES, AJOUTE-T-ELLE QUELQUE CHOSE À L'ALGO ?
(06/12/2026, paquet 718, Lucas : « L'algo va pouvoir utiliser toutes ces nouvelles données. Si le joueur progresse
ou régresse ? »)

QUESTION. Les pages affichent depuis le paquet 712 les évolutions par critère (« 1res balles 51 % → 57 % sur six
semaines »). L'Elo voit déjà la forme par les RÉSULTATS (il bouge à chaque match). La trajectoire de classement et la
série des 10 derniers matchs ont été rejetées le 04/11 (rien de plus que l'Elo). Ici on teste la forme dans le JEU :
un joueur dont le service ou le retour s'est amélioré ces dernières semaines gagne-t-il plus souvent que l'algo ne
l'annonce, une fois l'adversaire et la surface pris en compte ?

CRITÈRES (les huit des pages, scripts/tendances.py, plus le total) :
  pr 1res balles · p1 points gagnés derrière la 1re · p2 derrière la 2e · ac aces · df doubles fautes ·
  r1 retour de 1re · r2 retour de 2e · bs balles de break sauvées · tot points gagnés au total (service + retour).

CORRECTION DES ADVERSAIRES ET DE LA SURFACE (connue avant le match, rien après) :
  pour un joueur A contre B sur la surface s du circuit c, chaque compte (n réussites sur d) devient
      n' = n − d·(m[c,s] − m[c]) − d·(a_B − m[c])
  m[c] = moyenne du circuit, m[c,s] = moyenne du circuit sur cette surface (matchs précédents seulement),
  a_B = ce que les adversaires de B ont fait contre lui sur ce critère (365 jours, ramené à la surface neutre,
  rapproché de m[c] avec K_ADV points fictifs). Un joueur qui a affronté de bons retourneurs n'est pas puni.

FORME D'UN JOUEUR (avant le match) : fenêtre récente = ses FENETRE_J derniers jours ; référence = de FENETRE_J à
365 jours. Il faut au moins MIN_REC matchs récents et MIN_AV matchs de référence avec feuille de stats complète.
      forme = (Σ n'_récent − p_réf · D_récent) / (D_récent + K_k)      (p_réf = Σ n'_réf / Σ d_réf)
K_k = points fictifs (les seuils de points des pages) : peu de points récents → forme proche de 0.
x = forme du vainqueur − forme du perdant (les lignes sont vues du vainqueur ; le sens est appris, pas imposé :
plus de doubles fautes n'est pas un progrès).

CORRECTION ÉTUDIÉE, une par critère et par circuit : z' = z + β·x, z = logit du % de BASE (Elo de production mis à
jour après chaque match + les trois signaux solides, exactement comme les études 289 et suivantes).

RÈGLE ÉCRITE AVANT TOUT RÉSULTAT (06/12/2026), POUR CHAQUE CRITÈRE ET CHAQUE CIRCUIT (ATP, WTA, Challenger séparés) :
  1. β appris sur 2018–2022 SEULEMENT, sur les matchs où la forme existe pour les deux joueurs ;
  2. jugé UNE SEULE FOIS sur 2023 → juin 2026 (sans abandon, sans compétition par équipes ; ITF jamais jugée, ses
     matchs ne servent qu'à l'Elo) ;
  3. RETENU seulement si, sur la période jugée :
       a. au moins 1 000 matchs jugés,
       b. gain de log loss ≥ 0,001 par match,
       c. gain ≥ 2 erreurs types,
       d. même sens sur les deux périodes (β réappris sur 2023 → juin 2026 de même signe, gain positif sur 2018–2022) ;
  4. 27 essais (9 critères × 3 circuits) : un critère retenu seul sur un circuit est PROPOSÉ en modèle fantôme sur les
     nouveaux matchs avant toute adoption ; rien n'est branché par ce paquet ;
  5. publiés sans décider : couverture (part des matchs où la forme existe), Brier, constat sur le quart des matchs où
     l'écart de forme est le plus marqué (joueur en meilleure forme : gagné réel contre annoncé).
Un critère non retenu est écarté et n'est pas rejoué. Les pronostics en direct ne servent qu'à confirmer.

Rapport public (simulateur/rapport_forme_criteres.json) : comptes et moyennes seulement, aucun nom de joueur.
Usage : python simulateur/etude_forme_criteres.py /tmp/sackmann .
        python simulateur/etude_forme_criteres.py --journal-depuis-rapport simulateur/rapport_forme_criteres.json
"""
import collections
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

DEBUT, COUPURE, FIN = dt.date(2018, 1, 1), dt.date(2023, 1, 1), dt.date(2026, 7, 1)
MIN_JUGES, MARGE, MIN_ERREURS_TYPES = 1000, 0.001, 2.0
FENETRE_J, LONG_J = 42, 365
MIN_REC, MIN_AV = 3, 6
CRITERES = ('pr', 'p1', 'p2', 'ac', 'df', 'r1', 'r2', 'bs', 'tot')
NOMS = {'pr': '1res balles', 'p1': 'points derrière la 1re', 'p2': 'points derrière la 2e', 'ac': 'aces',
        'df': 'doubles fautes', 'r1': 'retour de 1re', 'r2': 'retour de 2e', 'bs': 'balles de break sauvées',
        'tot': 'points gagnés au total'}
K = {'pr': 250, 'p1': 150, 'p2': 100, 'ac': 250, 'df': 250, 'r1': 150, 'r2': 100, 'bs': 30, 'tot': 300}
K_ADV = {k: 2 * v for k, v in K.items()}
MIN_MOYENNE = 1000                      # points avant de faire confiance à une moyenne de circuit (ou de surface)
CIRCUITS = ('ATP', 'WTA', 'CH')
NOM_CIRCUIT = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
SORTIE = os.path.join(ICI, 'rapport_forme_criteres.json')
JOURNAL = os.path.join(ICI, 'journal_changements.json')
GABARIT_JOURNAL = os.path.join(ICI, 'journal_ajouts', 'paquet_718.json')
PAQUET = 718


# ------------------------------------------------------------------ outils
def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 30.0), -30.0)))


def ll(z):
    return -math.log(min(max(_sg(z), 1e-12), 1 - 1e-12))


def brier(z):
    return (1 - _sg(z)) ** 2


def apprendre_beta(Z, X, iterations=60):
    """β du maximum de vraisemblance de z' = z + β·x (lignes vues du vainqueur), Newton à une dimension."""
    b = 0.0
    for _ in range(iterations):
        g = h = 0.0
        for z, x in zip(Z, X):
            q = _sg(z + b * x)
            g += (q - 1) * x
            h += q * (1 - q) * x * x
        if h < 1e-12:
            break
        pas = max(min(g / h, 50.0), -50.0)
        b -= pas
        if abs(pas) < 1e-9:
            break
    return b


def bilan(Z, Zc):
    n = len(Z)
    if not n:
        return {'matchs': 0}
    d = [ll(a) - ll(b) for a, b in zip(Z, Zc)]
    g = sum(d) / n
    et = math.sqrt(sum((v - g) ** 2 for v in d) / max(n - 1, 1)) / math.sqrt(n)
    return {'matchs': n, 'gain': round(g, 5), 'erreur_type': round(et, 5),
            'erreurs_types': round(g / et, 2) if et else None,
            'log_loss_base': round(sum(ll(a) for a in Z) / n, 5), 'log_loss': round(sum(ll(b) for b in Zc) / n, 5),
            'brier_base': round(sum(brier(a) for a in Z) / n, 5), 'brier': round(sum(brier(b) for b in Zc) / n, 5)}


def compter(det, moi_gagnant):
    """{critère: (n, d)} d'un joueur dans un match, depuis le détail (svpt, in1, w1, w2, ace, df, bpf, bps, sg)."""
    moi, lui = (det['w'], det['l']) if moi_gagnant else (det['l'], det['w'])
    svpt, in1, w1, w2, ace, df, bpf, bps = moi[:8]
    o_svpt, o_in1, o_w1, o_w2 = lui[0], lui[1], lui[2], lui[3]
    if not svpt or not in1 or svpt <= in1 or not o_svpt or not o_in1 or o_svpt <= o_in1:
        return None
    r1, r2 = o_in1 - o_w1, (o_svpt - o_in1) - o_w2
    out = {'pr': (in1, svpt), 'p1': (w1, in1), 'p2': (w2, svpt - in1), 'ac': (ace, svpt), 'df': (df, svpt),
           'r1': (r1, o_in1), 'r2': (r2, o_svpt - o_in1), 'tot': (w1 + w2 + r1 + r2, svpt + o_svpt)}
    if bpf:
        out['bs'] = (bps, bpf)
    return {k: v for k, v in out.items() if v[1] > 0 and 0 <= v[0] <= v[1]}


# ------------------------------------------------------------------ moyennes (matchs précédents seulement)
class Moyennes:
    def __init__(self):
        self.t = collections.defaultdict(lambda: [0, 0])          # (circuit, surface|None, critère) -> [n, d]

    def m(self, c, k, s=None):
        n, d = self.t[(c, s, k)]
        if d >= MIN_MOYENNE:
            return n / d
        if s is not None:
            return self.m(c, k)
        return None

    def ajouter(self, c, s, comptes):
        for k, (n, d) in comptes.items():
            for cle in ((c, None, k), (c, s, k)):
                t = self.t[cle]
                t[0] += n
                t[1] += d


# ------------------------------------------------------------------ fenêtres glissantes à sommes tenues à jour
class Fenetre:
    """Une file datée de comptes {critère: (n, d)} avec les sommes des entrées de moins de `jours` jours."""

    def __init__(self, jours):
        self.jours, self.q, self.s, self.nb = jours, collections.deque(), collections.defaultdict(lambda: [0.0, 0.0]), 0

    def _ajouter(self, x, signe):
        for k, (n, d) in x[1].items():
            t = self.s[k]
            t[0] += signe * n
            t[1] += signe * d
        self.nb += signe

    def pousser(self, jour, comptes):
        x = (jour, comptes)
        self.q.append(x)
        self._ajouter(x, 1)

    def avancer(self, jour):
        """Retire et renvoie les entrées sorties de la fenêtre (pour les passer à la fenêtre suivante)."""
        sortis = []
        while self.q and (jour - self.q[0][0]).days > self.jours:
            x = self.q.popleft()
            self._ajouter(x, -1)
            sortis.append(x)
        return sortis


class Forme:
    """Forme récente par critère (corrigée de l'adversaire et de la surface) et « ce que les adversaires font contre
    lui » (pour corriger ceux qui l'affrontent)."""

    def __init__(self):
        self.moy = Moyennes()
        self.rec = collections.defaultdict(lambda: Fenetre(FENETRE_J))
        self.ref = collections.defaultdict(lambda: Fenetre(LONG_J))
        self.adv = collections.defaultdict(lambda: Fenetre(LONG_J))

    def _avancer(self, j, jour):
        for x in self.rec[j].avancer(jour):
            self.ref[j].pousser(*x)
        self.ref[j].avancer(jour)
        self.adv[j].avancer(jour)

    def concede(self, b, c, k, jour):
        """a_B : ce que les adversaires de b ont fait contre lui (surface neutre), rapproché de la moyenne du circuit."""
        m = self.moy.m(c, k)
        if m is None:
            return None
        self._avancer(b, jour)
        n, d = self.adv[b].s[k] if k in self.adv[b].s else (0.0, 0.0)
        return (n + K_ADV[k] * m) / (d + K_ADV[k])

    def forme(self, j, k, jour):
        self._avancer(j, jour)
        r, f = self.rec[j], self.ref[j]
        if r.nb < MIN_REC or f.nb < MIN_AV:
            return None
        nr, dr = r.s[k] if k in r.s else (0.0, 0.0)
        nf, df_ = f.s[k] if k in f.s else (0.0, 0.0)
        if dr <= 0 or df_ <= 0:
            return None
        return (nr - (nf / df_) * dr) / (dr + K[k])

    def ecarts(self, g, p, jour):
        """{critère: forme(g) − forme(p)} pour les critères où les deux formes existent."""
        out = {}
        for k in CRITERES:
            a, b = self.forme(g, k, jour), self.forme(p, k, jour)
            if a is not None and b is not None:
                out[k] = a - b
        return out

    def _neutre(self, comptes, c, s, adversaire, jour):
        """Comptes ramenés à la surface neutre ; si adversaire : aussi corrigés de ce qu'il concède d'habitude."""
        out = {}
        for k, (n, d) in comptes.items():
            m, ms = self.moy.m(c, k), self.moy.m(c, k, s)
            dec = (ms - m) if (m is not None and ms is not None) else 0.0
            if adversaire is not None and m is not None:
                a = self.concede(adversaire, c, k, jour)
                dec += (a - m) if a is not None else 0.0
            out[k] = (n - d * dec, d)
        return out

    def jouer(self, g, p, jour, c, s, det):
        """Après le match (jamais avant la prédiction) : range les comptes des deux joueurs."""
        if not det:
            return
        cg, cp = compter(det, True), compter(det, False)
        if not cg or not cp:
            return
        for j in (g, p):
            self._avancer(j, jour)
        fg, fp = self._neutre(cg, c, s, p, jour), self._neutre(cp, c, s, g, jour)
        ng, np_ = self._neutre(cg, c, s, None, jour), self._neutre(cp, c, s, None, jour)
        self.rec[g].pousser(jour, fg)
        self.rec[p].pousser(jour, fp)
        self.adv[p].pousser(jour, ng)          # ce que g a fait contre p
        self.adv[g].pousser(jour, np_)
        self.moy.ajouter(c, s, cg)
        self.moy.ajouter(c, s, cp)


# ------------------------------------------------------------------ rejeu de l'archive (dépôt complet nécessaire)
def lignes(archive, racine):
    """Une ligne par match jugeable, vue du VAINQUEUR : circuit, date, z de l'Elo de production, variables des trois
    signaux solides, et les écarts de forme connus avant le match."""
    import donnees as DN
    import elo as E
    import etude_age as EA
    import etude_changement_surface as ECS
    import etude_retour_absence as ERA
    M = DN.charger(archive, 2012)
    etat = E.migrer_etat(json.load(open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8')))
    alias = dict(etat.get('alias') or {})
    k = lambda n: alias.get(E.cle(n), E.cle(n)) if n else None
    naiss = EA.naissances(archive, k)
    el, bas = E.de_production(racine)
    su, rt, fo, rows = ECS.Suivi(), ERA.Retours(), Forme(), []
    for m in M:
        g, p = k(m.get('nom_g')), k(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s, d = m['circuit'], m['surface'], m['date']
        if bas and c in ('CH', 'ITF'):
            el.presenter(g, bas)
            el.presenter(p, bas)
        if c in CIRCUITS and DEBUT <= d < FIN and not m.get('abandon') and m.get('niveau') != 'D':
            pr = min(max(el.proba(g, p, s), 1e-6), 1 - 1e-6)
            xa = ERA.variables(rt.etat(g, d), rt.etat(p, d))
            xg = EA.variables(EA.age_au(naiss, g, d), EA.age_au(naiss, p, d)) or (0.0, 0.0)
            rows.append({'c': c, 'd': d, 'z': math.log(pr / (1 - pr)),
                         'x5': (float(su.nouveau(g, d, s) - su.nouveau(p, d, s)), xa[0], xa[1], xg[0], xg[1]),
                         'x': fo.ecarts(g, p, d)})
        su.jouer(g, d, s)
        su.jouer(p, d, s)
        rt.jouer(g, d)
        rt.jouer(p, d)
        if c in CIRCUITS:
            fo.jouer(g, p, d, c, s, m.get('detail'))
        part = E.part_jeux(m['sets']) if m.get('complet') else None
        el.maj(g, p, s, m.get('niveau') == 'G', part)
    return rows


# ------------------------------------------------------------------ jugement (données factices possibles)
def juger(rows, c, k):
    T = [r for r in rows if r['c'] == c]
    R = [r for r in T if k in r['x']]
    A = [r for r in R if r['d'] < COUPURE]
    J = [r for r in R if r['d'] >= COUPURE]
    ZA, XA = [r['zb'] for r in A], [r['x'][k] for r in A]
    ZJ, XJ = [r['zb'] for r in J], [r['x'][k] for r in J]
    beta = apprendre_beta(ZA, XA) if A else 0.0
    beta_j = apprendre_beta(ZJ, XJ) if J else 0.0
    appr = bilan(ZA, [z + beta * x for z, x in zip(ZA, XA)])
    juge = bilan(ZJ, [z + beta * x for z, x in zip(ZJ, XJ)])
    raisons = []
    if juge.get('matchs', 0) < MIN_JUGES:
        raisons.append('moins de 1 000 matchs jugés')
    if juge.get('gain', -1.0) < MARGE:
        raisons.append('gain sous 0,001')
    if (juge.get('erreurs_types') or 0) < MIN_ERREURS_TYPES:
        raisons.append('gain sous 2 erreurs types')
    if not (beta * beta_j > 0 and appr.get('gain', -1.0) > 0):
        raisons.append('pas le même sens sur les deux périodes')
    # constat : quart des matchs jugés où l'écart de forme est le plus marqué ; joueur en meilleure forme
    S = sorted(zip(ZJ, XJ), key=lambda t: abs(t[1]))
    haut = [t for t in S[3 * len(S) // 4:] if t[1] != 0]
    ann = [(_sg(z) if x > 0 else 1 - _sg(z), 1.0 if x > 0 else 0.0) for z, x in haut]
    pc = lambda L, i: round(100 * sum(t[i] for t in L) / len(L), 1) if L else None
    TJ = [r for r in T if r['d'] >= COUPURE]
    return {'critere': NOMS[k], 'beta_appris_2018_2022': round(beta, 3), 'beta_reappris_2023_juin_2026': round(beta_j, 3),
            'couverture_jugee_pct': round(100 * len(J) / len(TJ), 1) if TJ else None,
            'ecart_median_pts': round(100 * sorted(abs(x) for x in XJ)[len(XJ) // 2], 2) if XJ else None,
            '2018–2022': appr, '2023 → juin 2026': juge,
            'quart_le_plus_marque': {'matchs': len(ann), 'meilleure_forme_annonce_pct': pc(ann, 0),
                                     'meilleure_forme_reel_pct': pc(ann, 1)},
            'retenu': not raisons, 'raisons': raisons}


def etudier(rows):
    return {c: {k: juger(rows, c, k) for k in CRITERES} for c in CIRCUITS}


REGLE = ("Pour chaque critère (9) et chaque circuit (ATP, WTA, Challenger) : z' = z + β·x, x = écart de forme récente "
         "(42 jours contre 42–365 jours, corrigée de l'adversaire et de la surface). β appris sur 2018–2022, jugé une "
         "fois sur 2023 → juin 2026. Retenu si : ≥ 1 000 matchs jugés, gain de log loss ≥ 0,001, ≥ 2 erreurs types, "
         "même sens sur les deux périodes. Un retenu est proposé en modèle fantôme avant toute adoption. Rien en "
         "production par ce paquet.")


def fr(v):
    return str(v).replace('.', ',')


def phrase_resultats(res):
    morceaux = []
    for c in CIRCUITS:
        V = res[c]
        ret = [V[k]['critere'] for k in CRITERES if V[k]['retenu']]
        n = max((V[k]['2023 → juin 2026'].get('matchs', 0) for k in CRITERES), default=0)
        meilleur = max(CRITERES, key=lambda k: V[k]['2023 → juin 2026'].get('gain', -9))
        b = V[meilleur]['2023 → juin 2026']
        morceaux.append(f"{NOM_CIRCUIT[c]} : jusqu'à {n} matchs jugés ; meilleur critère « {V[meilleur]['critere']} » "
                        f"(gain {fr(b.get('gain'))} ± {fr(b.get('erreur_type'))}) — "
                        + (f"RETENU : {', '.join(ret)}" if ret else 'aucun critère retenu'))
    return ' ; '.join(morceaux) + '.'


def entree_journal(res, gabarit):
    retenus = [(NOM_CIRCUIT[c], res[c][k]['critere']) for c in CIRCUITS for k in CRITERES if res[c][k]['retenu']]
    fin = (" Retenus : " + ', '.join(f"{a} ({b})" for a, b in retenus) + ". Proposés à Lucas en modèle fantôme ; "
           "rien n'est changé dans l'algo par ce paquet." if retenus else
           " Aucun critère retenu : la forme dans le jeu n'ajoute rien à l'Elo, qui voit déjà la forme par les "
           "résultats ; la piste est close et ne sera pas rejouée. Les évolutions restent affichées sur les pages.")
    return {'date': gabarit['date'], 'statut': gabarit['statut'], 'paquet': gabarit['paquet'],
            'quoi': gabarit['quoi_debut'] + ' RÉSULTAT : ' + phrase_resultats(res) + fin + ' Le % de victoire ne change pas.',
            'garde_fou': gabarit['garde_fou']}


def ajouter_au_journal(chemin, entree):
    with open(chemin, encoding='utf-8') as f:
        doc = json.load(f)
    L = doc.setdefault('changements', [])
    for i, x in enumerate(L):
        if x.get('paquet') == entree['paquet']:
            L[i] = entree
            break
    else:
        L.append(entree)
    tmp = chemin + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    os.replace(tmp, chemin)


def main(argv):
    if len(argv) > 2 and argv[1] == '--journal-depuis-rapport':
        with open(argv[2], encoding='utf-8') as f:
            ajouter_au_journal(JOURNAL, json.load(f)['entree_journal'])
        print('journal : entrée du paquet', PAQUET, 'ajoutée')
        return 0
    archive, racine = argv[1], (argv[2] if len(argv) > 2 else '.')
    import etude_outsiders as EO
    rows = lignes(archive, racine)
    betas = EO.poser_la_base(rows)
    res = etudier(rows)
    with open(GABARIT_JOURNAL, encoding='utf-8') as f:
        gabarit = json.load(f)
    entree = entree_journal(res, gabarit)
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'paquet': PAQUET, 'regle': REGLE,
           'forme': ("(Σ n' récents − p_réf·D récents) / (D récents + K) ; n' = réussites corrigées de la surface et de ce "
                     "que l'adversaire concède d'habitude ; récent = 42 jours, référence = 42 à 365 jours ; ≥ 3 et ≥ 6 "
                     "matchs avec feuille complète"),
           'base': {'signaux': ['changement_surface', 'retour_absence_court', 'retour_absence_long', 'age_vieux', 'age_jeune'],
                    'betas_2018_2022': betas},
           'circuits': {NOM_CIRCUIT[c]: res[c] for c in CIRCUITS}, 'en_production': False, 'entree_journal': entree}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    ajouter_au_journal(JOURNAL, entree)
    for c in CIRCUITS:
        print(f'== {NOM_CIRCUIT[c]}')
        for k in CRITERES:
            v = res[c][k]
            j = v['2023 → juin 2026']
            print(f"  {v['critere']:<26} β {v['beta_appris_2018_2022']:>8} / {v['beta_reappris_2023_juin_2026']:>8} | "
                  f"jugés {j.get('matchs', 0):>6} ({v['couverture_jugee_pct']} %) | gain {j.get('gain')} "
                  f"({j.get('erreurs_types')} ET) | quart marqué {v['quart_le_plus_marque']} | "
                  f"{'RETENU' if v['retenu'] else 'non : ' + ', '.join(v['raisons'])}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
