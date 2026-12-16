#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_derive_etalonnage_226.py — L'ÉTALONNAGE DÉRIVE-T-IL DANS LE TEMPS ? UNE PENTE RÉAPPRISE AU FIL DE L'EAU
FAIT-ELLE MIEUX QU'UNE PENTE APPRISE UNE FOIS POUR TOUTES ? (16/12/2026, tâche 226 : « Brier et calibration, règle
écrite avant »)

POURQUOI CETTE QUESTION. Toutes les corrections d'étalonnage étudiées jusqu'ici sont FIXES : une pente apprise une
fois sur une période, puis appliquée telle quelle (par circuit : chercheur du paquet 320 et paquet 465 ; par niveau,
surface, saison, tour, expérience : paquet 236 ; par format : 228 ; par case de fiabilité : 317, 449 ; par tranche de
documentation : 465 ; forme de la courbe : 497, piste close). Or les pentes apprises et les pentes réapprises plus
tard ne coïncident jamais tout à fait (ATP 0,91 puis 0,87 ; WTA 1,07 puis plus ; Challenger « 1,01 apprise, 1,16
constatée » au premier passage du chercheur). Deux lectures possibles : (1) du bruit, et une pente fixe suffit ;
(2) une vraie dérive (le circuit change, l'Elo vieillit), et il faut réapprendre la pente régulièrement. La question
n'a jamais été posée : recalibrage.py la pose sur nos pronostics en direct (quelques semaines, quelques centaines de
matchs par circuit), jamais sur des années. Elle touche directement les priorités de Lucas (fiabilité, Brier sous
0,200, écarts des tranches 50–60 / 60–70 / 70–80) : si l'étalonnage dérive, les écarts par tranche vus en direct
viennent d'une pente périmée ; s'il ne dérive pas, ils sont du bruit d'échantillon et il ne faut pas y toucher.

CORRECTION ÉTUDIÉE (z = logit du % de l'algo donné au vainqueur ; une pente a rapproche de 50 % si a < 1, écarte si
a > 1 ; elle est symétrique pour les deux joueurs) :
    base     : z                         (le % tel quel)
    témoin   : z' = a0 · z               (a0 = LA pente fixe du circuit, apprise une fois sur 2018–2022)
    candidat : z' = a(mois) · z          (pente GLISSANTE : réapprise au début de chaque mois sur les F derniers mois
                                          de matchs du même circuit, puis ramenée vers 1 : a = 1 + (â − 1) · n/(n + 300),
                                          n = matchs de la fenêtre ; moins de 30 matchs : a = 1)
    La fenêtre s'arrête 15 JOURS avant le 1er du mois (dans l'archive, un match porte la date du DÉBUT de son tournoi :
    sans cette marge, des matchs joués après le 1er du mois entreraient dans la fenêtre). Le candidat n'utilise donc
    que des matchs terminés avant le match à prévoir, comme le ferait la production.
    Longueurs de fenêtre essayées, fixées ici avant tout essai : F = 6, 12, 24, 36 mois. Rien d'autre n'est réglé.
Le gain mesuré est ce que la pente glissante ajoute À LA MEILLEURE PENTE FIXE (témoin), pas au % brut : une pente
fixe par circuit a déjà été jugée ailleurs, on ne la rejuge pas ici (elle est publiée pour information).

RÈGLE ÉCRITE LE 16/12/2026, AVANT DE REGARDER LE MOINDRE RÉSULTAT — elle ne bouge plus une fois l'étude lancée.
Chaque circuit (ATP, WTA, Challenger) est analysé INDÉPENDAMMENT, jamais mélangé (fenêtres, pentes, choix de F et
verdict propres au circuit) :
  R1. APPRENDRE sur 2018–2022 : a0 (témoin) y est apprise ; la longueur de fenêtre F du candidat y est choisie (celle
      qui gagne le plus de log loss sur le témoin ; le témoin y est avantagé, il est appris sur ces mêmes matchs).
  R2. JUGER UNE SEULE FOIS sur 2023 → juin 2026 (du 01/01/2023 au 31/05/2026 inclus, comme les études précédentes),
      avec a0 et F figés par R1.
  R3. RETENU sur un circuit seulement si, sur AU MOINS 1 000 matchs jugés, le candidat gagne AU MOINS 0,001 de log
      loss par match sur le témoin, ET s'il gagne aussi sur le témoin en apprentissage (même sens sur les deux
      périodes). Sinon : « non retenu », et c'est un résultat valable. Rien n'est jugé sur une centaine de matchs :
      un circuit qui n'a pas 1 000 matchs dans CHAQUE période est « non jugé ».
  R4. Challenger, quand l'archive est fournie : l'archive 2018–2022 n'a pas les résultats ITF hommes (leçon du paquet
      319). Le Challenger n'est retenu que s'il passe AUSSI le contrôle « comme en production », mêmes seuils :
      appris du 01/01 au 30/09/2025, jugé du 01/10/2025 au 31/05/2026.
  Publiés SANS décider (pour lire, pas pour choisir) : l'erreur type du gain ; Brier et log loss de la base, du témoin
  et du candidat sur les deux périodes ; la pente réapprise année par année avec son erreur type (y a-t-il une
  dérive ?) ; les autres longueurs de fenêtre sur la période jugée ; et, pour les tranches 50–60, 60–70, 70–80, 80–90,
  90–100 du % donné au favori, le % annoncé (base, témoin, candidat) contre le % réel sur les deux périodes — une
  tranche n'est lue qu'à partir de 100 matchs.
  RIEN N'ENTRE EN PRODUCTION par cette étude : aucun fichier de l'algo n'est modifié, le journal des changements
  n'est pas touché (le texte de l'entrée est seulement proposé) ; un circuit retenu est proposé à Lucas.

D'OÙ VIENNENT LES MATCHS (écrit avant tout résultat) — deux sources, jamais mélangées, nommées dans le rapport :
  A. « archive » : python simulateur/etude_derive_etalonnage_226.py /tmp/sackmann .
     Rejeu comme en production, celui de etude_courbure.py (etude_depart_itf.matchs : archive depuis 2012 + résultats
     ITF hommes du dépôt ; elo.de_production, départs par niveau, Elo mis à jour après chaque match ; sans abandon ni
     compétition par équipes). Les trois circuits. C'est la source de référence.
  B. « dépôt » (sans archive, sans réseau) : python simulateur/etude_derive_etalonnage_226.py --depot .
     Les seuls résultats 2018–2022 présents dans le dépôt : les tableaux principaux ATP (depuis 2010) et WTA (depuis
     2018) de historique/tennis_data.csv.gz, prolongés après sa dernière date par historique/tennis_data_resultats.csv.gz.
     Seules les colonnes date, circuit, vainqueur, perdant, tournoi et surface sont lues. Elo réglé comme la
     production (elo.de_production), mis à jour après chaque match. LIMITES de cette source, écrites avant : le
     Challenger n'y existe pas avant 2024 → « non jugé » ; l'Elo n'y voit ni les qualifications ni les Challengers,
     ni la part des jeux (il est un peu moins bon que celui de la production) ; les abandons ne sont pas repérables ;
     la WTA y démarre en 2018, son Elo est donc en rodage au début de l'apprentissage ; après la dernière date du
     premier fichier, la surface n'est pas connue (Elo général seul). Un verdict de la source B vaut pour l'Elo bâti
     sur ces résultats ; il est à confirmer par la source A avant toute décision.
Limite commune : l'Elo seul ; le % publié a en plus la simulation et les signaux de circuit.

Rapport public : simulateur/rapport_derive_etalonnage_226.json — comptes, pentes et moyennes seulement, aucun nom de
joueur, aucun prix.
"""
import bisect
import csv
import datetime as dt
import gzip
import json
import math
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

TACHE = 226
CIRCUITS = ('ATP', 'WTA', 'CH')
NOM_CIRCUIT = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
PERIODES_ARCHIVE = (('apprentissage', dt.date(2018, 1, 1), dt.date(2023, 1, 1)),
                    ('jugement', dt.date(2023, 1, 1), dt.date(2026, 6, 1)))
PERIODES_PROD = (('apprentissage', dt.date(2025, 1, 1), dt.date(2025, 10, 1)),
                 ('jugement', dt.date(2025, 10, 1), dt.date(2026, 6, 1)))
DEBUT_LIGNES = dt.date(2014, 1, 1)          # lignes gardées avant 2018 : elles remplissent les premières fenêtres
FENETRES_MOIS = (6, 12, 24, 36)             # fixées avant tout essai
MARGE_JOURS = 15                            # la fenêtre s'arrête 15 jours avant le 1er du mois
RETRECI = 300.0                             # a = 1 + (â − 1) · n / (n + 300)
MIN_FENETRE = 30
MIN_JUGES, MARGE = 1000, 0.001
MIN_TRANCHE = 100
A_BORNES = (0.3, 3.0)
TRANCHES = ((50, 60), (60, 70), (70, 80), (80, 90), (90, 100))
GRAND_CHELEM = re.compile(r'australian open|french open|roland garros|wimbledon|us open', re.I)
SORTIE = os.path.join(ICI, 'rapport_derive_etalonnage_226.json')


# ------------------------------------------------------------------ mesures (z = logit du % donné au vainqueur)
def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 30.0), -30.0)))


def _lg(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def ll(z):
    return -math.log(max(_sg(z), 1e-12))


def brier(z):
    return (1 - _sg(z)) ** 2


def pente(Z, depart=1.0, iterations=60):
    """(a, erreur type) du maximum de vraisemblance de z' = a·z, lignes vues du vainqueur (Newton à un paramètre)."""
    a, h = depart, 0.0
    for _ in range(iterations):
        g = h = 0.0
        for z in Z:
            q = _sg(a * z)
            g += (q - 1.0) * z
            h += q * (1.0 - q) * z * z
        if h <= 1e-12:
            return 1.0, None
        d = max(min(g / h, 0.5), -0.5)
        a = max(min(a - d, A_BORNES[1]), A_BORNES[0])
        if abs(d) < 1e-7:
            break
    return a, 1 / math.sqrt(h)


def mois_plus(d, k):
    """1er jour du mois de d, décalé de k mois."""
    m = d.year * 12 + (d.month - 1) + k
    return dt.date(m // 12, m % 12 + 1, 1)


def pentes_glissantes(dates, Z, fenetre_mois, debut, fin):
    """{indice de ligne: pente du mois} pour les lignes de [debut, fin). dates triées, Z dans le même ordre.
    La pente d'un mois est apprise sur les matchs datés de [1er du mois − F mois − 15 j ; 1er du mois − 15 j)."""
    out, m0, a_prec = {}, mois_plus(debut, 0), 1.0
    marge = dt.timedelta(days=MARGE_JOURS)
    while m0 < fin:
        m1 = mois_plus(m0, 1)
        j0, j1 = bisect.bisect_left(dates, max(m0, debut)), bisect.bisect_left(dates, min(m1, fin))
        if j1 > j0:
            i0 = bisect.bisect_left(dates, mois_plus(m0, -fenetre_mois) - marge)
            i1 = bisect.bisect_left(dates, m0 - marge)
            n = i1 - i0
            if n >= MIN_FENETRE:
                brute, _ = pente(Z[i0:i1], depart=a_prec)
                a_prec = brute
                a = 1.0 + (brute - 1.0) * n / (n + RETRECI)
            else:
                a = 1.0
            for j in range(j0, j1):
                out[j] = a
        m0 = m1
    return out


def bilan(Zb, Zt, Zc):
    """Log loss et Brier de la base, du témoin, du candidat ; gain du candidat sur le témoin et son erreur type."""
    n = len(Zb)
    if not n:
        return {'matchs': 0}
    d = [ll(t) - ll(c) for t, c in zip(Zt, Zc)]
    g = sum(d) / n
    et = math.sqrt(sum((v - g) ** 2 for v in d) / max(n - 1, 1)) / math.sqrt(n)
    dt_ = [ll(b) - ll(t) for b, t in zip(Zb, Zt)]
    gt = sum(dt_) / n
    ett = math.sqrt(sum((v - gt) ** 2 for v in dt_) / max(n - 1, 1)) / math.sqrt(n)
    moy = lambda f, L: round(sum(f(z) for z in L) / n, 5)  # noqa: E731
    return {'matchs': n,
            'log_loss_base': moy(ll, Zb), 'log_loss_temoin': moy(ll, Zt), 'log_loss_candidat': moy(ll, Zc),
            'brier_base': moy(brier, Zb), 'brier_temoin': moy(brier, Zt), 'brier_candidat': moy(brier, Zc),
            'gain_candidat_sur_temoin': round(g, 5), 'erreur_type': round(et, 5),
            'gain_temoin_sur_base': round(gt, 5), 'erreur_type_temoin_sur_base': round(ett, 5)}


def tranches(Zb, Zt, Zc):
    """Par tranche du % donné au favori par la base : % annoncé (base, témoin, candidat) contre % réel."""
    cases = {}
    for b, t, c in zip(Zb, Zt, Zc):
        pf = max(_sg(b), 1 - _sg(b)) * 100
        for lo, hi in TRANCHES:
            if lo <= pf < hi or (hi == 100 and pf >= 100):
                cases.setdefault((lo, hi), []).append((b, t, c))
                break
    out = {}
    for lo, hi in TRANCHES:
        L = cases.get((lo, hi), [])
        n, nom = len(L), f'{lo}–{hi} %'
        if n < MIN_TRANCHE:
            out[nom] = {'matchs': n, 'lecture': 'trop peu de matchs'}
            continue
        reel = sum(1.0 for b, _, _ in L if b > 0) / n

        def fav(i):
            # % donné au FAVORI DE LA BASE par chaque version
            return sum(_sg(x[i]) if x[0] > 0 else 1 - _sg(x[i]) for x in L) / n
        ab, at, ac = fav(0), fav(1), fav(2)
        out[nom] = {'matchs': n, 'reel_pct': round(100 * reel, 1),
                    'erreur_type_reel_pts': round(100 * math.sqrt(max(reel * (1 - reel), 1e-9) / n), 1),
                    'annonce_base_pct': round(100 * ab, 1), 'annonce_temoin_pct': round(100 * at, 1),
                    'annonce_candidat_pct': round(100 * ac, 1),
                    'ecart_base_pts': round(100 * (ab - reel), 1), 'ecart_temoin_pts': round(100 * (at - reel), 1),
                    'ecart_candidat_pts': round(100 * (ac - reel), 1)}
    return out


def derive_par_annee(lignes, debut, fin):
    """Pente réapprise année par année (description : y a-t-il une dérive ?)."""
    par = {}
    for d, z in lignes:
        if debut <= d < fin:
            par.setdefault(d.year, []).append(z)
    out = {}
    for an in sorted(par):
        a, et = pente(par[an])
        out[str(an)] = {'matchs': len(par[an]), 'pente': round(a, 3), 'erreur_type': round(et, 3) if et else None}
    return out


# ------------------------------------------------------------------ jugement d'un circuit (règle de l'en-tête)
def juger_circuit(lignes, periodes=PERIODES_ARCHIVE):
    """lignes : [(date, z du vainqueur)] d'UN circuit, triées par date. Applique R1 à R3."""
    (_, a0d, a1d), (_, j0d, j1d) = periodes
    dates, Z = [d for d, _ in lignes], [z for _, z in lignes]
    ia = (bisect.bisect_left(dates, a0d), bisect.bisect_left(dates, a1d))
    ij = (bisect.bisect_left(dates, j0d), bisect.bisect_left(dates, j1d))
    n_app, n_jug = ia[1] - ia[0], ij[1] - ij[0]
    if n_app < MIN_JUGES or n_jug < MIN_JUGES:
        return {'statut': 'non jugé', 'retenu': False, 'matchs_apprentissage': n_app, 'matchs_jugement': n_jug,
                'raisons': [f'moins de 1 000 matchs dans une des deux périodes (apprentissage {n_app}, jugement {n_jug})']}
    Za, Zj = Z[ia[0]:ia[1]], Z[ij[0]:ij[1]]
    a0, et0 = pente(Za)
    a0_re, et0_re = pente(Zj)
    essais, glissantes = {}, {}
    for F in FENETRES_MOIS:
        A = pentes_glissantes(dates, Z, F, a0d, j1d)
        glissantes[F] = A
        app = bilan(Za, [a0 * z for z in Za], [A[i] * Z[i] for i in range(*ia)])
        jug = bilan(Zj, [a0 * z for z in Zj], [A[i] * Z[i] for i in range(*ij)])
        essais[F] = {'apprentissage': app, 'jugement': jug}
    F = max(FENETRES_MOIS, key=lambda f: essais[f]['apprentissage']['gain_candidat_sur_temoin'])    # R1
    app, jug = essais[F]['apprentissage'], essais[F]['jugement']
    g_app, g_jug = app['gain_candidat_sur_temoin'], jug['gain_candidat_sur_temoin']
    retenu = bool(jug['matchs'] >= MIN_JUGES and g_jug >= MARGE and g_app > 0)                       # R3
    raisons = []
    if g_jug < MARGE:
        raisons.append('gain jugé sous 0,001' if g_jug > 0 else 'aucun gain sur la période jugée')
    if g_app <= 0:
        raisons.append("pas de gain en apprentissage (pas le même sens sur les deux périodes)")
    A = glissantes[F]
    vals_j = [A[i] for i in range(*ij)]
    return {'statut': 'jugé', 'retenu': retenu, 'raisons': [] if retenu else raisons,
            'temoin_pente_fixe': round(a0, 4), 'temoin_erreur_type': round(et0, 4) if et0 else None,
            'pente_fixe_reapprise_sur_jugement': round(a0_re, 4),
            'pente_fixe_reapprise_erreur_type': round(et0_re, 4) if et0_re else None,
            'fenetre_choisie_mois': F,
            'pente_glissante_sur_jugement': {'min': round(min(vals_j), 3), 'max': round(max(vals_j), 3),
                                             'moyenne': round(sum(vals_j) / len(vals_j), 3)},
            'apprentissage': app, 'jugement': jug,
            'erreurs_types_du_gain_juge': (round(g_jug / jug['erreur_type'], 2) if jug['erreur_type'] else None),
            'autres_fenetres_pour_information': {
                f'{f} mois': {'gain_apprentissage': essais[f]['apprentissage']['gain_candidat_sur_temoin'],
                              'gain_jugement': essais[f]['jugement']['gain_candidat_sur_temoin'],
                              'erreur_type_jugement': essais[f]['jugement']['erreur_type']} for f in FENETRES_MOIS},
            'derive_par_annee': derive_par_annee(lignes, a0d, j1d),
            'tranches_apprentissage': tranches(Za, [a0 * z for z in Za], [A[i] * Z[i] for i in range(*ia)]),
            'tranches_jugement': tranches(Zj, [a0 * z for z in Zj], [A[i] * Z[i] for i in range(*ij)])}


def juger(rows, source):
    """rows : [(circuit, date, z)] ; chaque circuit est jugé à part (jamais mélangé)."""
    out = {}
    for c in CIRCUITS:
        lignes = sorted(((d, z) for cc, d, z in rows if cc == c), key=lambda x: x[0])
        bloc = juger_circuit(lignes, PERIODES_ARCHIVE)
        if c == 'CH' and source == 'archive' and bloc['statut'] == 'jugé':                           # R4
            prod = juger_circuit(lignes, PERIODES_PROD)
            bloc['controle_comme_en_production'] = prod
            if bloc['retenu'] and not prod['retenu']:
                bloc['retenu'] = False
                bloc['raisons'] = ['ne passe pas le contrôle comme en production'] + list(prod.get('raisons', []))
        if c == 'CH' and source == 'depot' and bloc['statut'] == 'non jugé':
            bloc['raisons'] = ["aucun match Challenger 2018–2022 dans le dépôt : à juger avec l'archive"]
        out[c] = bloc
    return out


# ------------------------------------------------------------------ rejeux
def rejeu_archive(archive, racine):
    """Source A — [(circuit, date, z Elo du vainqueur)], Elo de production, comme etude_courbure.rejeu."""
    import backtest_pronostic as BP
    import elo as E
    import etude_depart_itf as ED
    M, n_itf = ED.matchs(archive, racine)
    el, bas = E.de_production(racine)
    fin = PERIODES_ARCHIVE[1][2]
    rows = []
    for m in M:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s = m['circuit'], m.get('surface')
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        if c in CIRCUITS and DEBUT_LIGNES <= m['date'] < fin and not m.get('abandon') and m.get('niveau') != 'D':
            rows.append((c, m['date'], _lg(el.proba(g, p, s))))
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    return rows, {'source': 'archive', 'itf_hommes_dans_le_rejeu': n_itf, 'matchs_rejoues': len(rows)}


def lire_resultats_depot(racine):
    """Source B — [(date, circuit, vainqueur, perdant, surface | None, grand chelem)] des deux fichiers de résultats
    du dépôt. Seules les colonnes date, circuit, vainqueur, perdant, tournoi, surface sont lues."""
    import donnees as DN
    out, derniere, ecartes = [], {}, 0
    h = os.path.join(racine, 'historique')
    with gzip.open(os.path.join(h, 'tennis_data.csv.gz'), 'rt', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            try:
                d = dt.date.fromisoformat(r['date'])
            except (KeyError, ValueError):
                ecartes += 1
                continue
            c = r.get('circuit')
            if c not in ('ATP', 'WTA') or not r.get('vainqueur') or not r.get('perdant'):
                ecartes += 1
                continue
            s = DN.SURFACES.get(str(r.get('surface') or '').lower(), 'Hard')
            out.append((d, c, r['vainqueur'], r['perdant'], s, bool(GRAND_CHELEM.search(r.get('tournoi') or ''))))
            if d > derniere.get(c, dt.date.min):
                derniere[c] = d
    sans_surface = 0
    try:
        with gzip.open(os.path.join(h, 'tennis_data_resultats.csv.gz'), 'rt', encoding='utf-8') as fh:
            for r in csv.DictReader(fh):
                try:
                    d = dt.date.fromisoformat(r['date'])
                except (KeyError, ValueError):
                    continue
                c = r.get('circuit')
                if c in ('ATP', 'WTA') and d > derniere.get(c, dt.date.min) and r.get('vainqueur') and r.get('perdant'):
                    out.append((d, c, r['vainqueur'], r['perdant'], None, False))
                    sans_surface += 1
    except OSError:
        pass
    out.sort(key=lambda x: x[0])
    return out, {'lignes_ecartees': ecartes, 'matchs_sans_surface_apres_le_premier_fichier': sans_surface,
                 'derniere_date_avec_surface': {c: d.isoformat() for c, d in sorted(derniere.items())}}


def rejeu_depot(racine):
    """Source B — [(circuit, date, z Elo du vainqueur)], Elo réglé comme la production, mis à jour après chaque match."""
    import donnees as DN
    import elo as E
    R, info = lire_resultats_depot(racine)
    el, _ = E.de_production(racine)
    fin = PERIODES_ARCHIVE[1][2]
    rows, illisibles = [], 0
    for d, c, v, p, s, gc in R:
        kv, kp = DN.cle_td(v), DN.cle_td(p)
        if not kv or not kp or kv == kp:
            illisibles += 1
            continue
        g, q = f'{c}|{kv}', f'{c}|{kp}'           # un joueur = son circuit + son nom écrit par la source
        if DEBUT_LIGNES <= d < fin:
            rows.append((c, d, _lg(el.proba(g, q, s))))
        el.maj(g, q, s, gc, None)
    info.update({'source': 'depot', 'noms_illisibles_ecartes': illisibles, 'matchs_rejoues': len(rows)})
    return rows, info


# ------------------------------------------------------------------ texte proposé pour le journal
def fr(v):
    return str(v).replace('.', ',')


def phrase_journal(doc):
    """Une phrase claire pour le grand public (proposée seulement : le journal n'est jamais écrit par ce script)."""
    morceaux = []
    for c in CIRCUITS:
        b = doc['jugement'][c]
        if b['statut'] != 'jugé':
            morceaux.append(f"{NOM_CIRCUIT[c]} : non jugé ({b['raisons'][0]})")
            continue
        j = b['jugement']
        morceaux.append(
            f"{NOM_CIRCUIT[c]} : réglage fixe {fr(b['temoin_pente_fixe'])}, réglage réappris sur {b['fenetre_choisie_mois']} "
            f"mois glissants, {j['matchs']} matchs jugés, gain {fr(j['gain_candidat_sur_temoin'])} ± {fr(j['erreur_type'])} "
            f"(il fallait 0,001), Brier {fr(j['brier_temoin'])} → {fr(j['brier_candidat'])} — "
            + ('RETENU' if b['retenu'] else 'non retenu'))
    retenus = [NOM_CIRCUIT[c] for c in CIRCUITS if doc['jugement'][c]['retenu']]
    fin = (f" Proposé à Lucas pour : {', '.join(retenus)} ; rien n'est changé." if retenus else
           " Aucun circuit retenu : réapprendre le réglage tous les mois ne fait pas mieux qu'un réglage appris une "
           "fois pour toutes, il fait même un peu moins bien (il court après le hasard des derniers mois).")
    if doc['source_des_matchs'].get('source') == 'depot':
        fin += (" Mesuré sur les seuls résultats ATP et WTA gardés dans le dépôt (tableaux principaux) ; à confirmer "
                "sur l'archive complète, Challenger compris.")
    return ("L'ÉTALONNAGE DÉRIVE-T-IL DANS LE TEMPS ? (tâche 226, étude de fiabilité). Quand l'algo annonce 70 %, le "
            "joueur doit gagner 7 fois sur 10 ; un seul réglage par circuit, appris une fois, y veille. Question neuve : "
            "ce réglage se périme-t-il, et faut-il le réapprendre chaque mois sur les derniers mois de matchs ? Nouvelle "
            "étude simulateur/etude_derive_etalonnage_226.py, règle écrite dans l'en-tête avant tout résultat, circuit "
            "par circuit : appris sur 2018–2022, jugé une seule fois sur 2023 → mai 2026, retenu si le gain atteint 0,001 "
            "sur au moins 1 000 matchs avec le même sens sur les deux périodes. RÉSULTAT : " + ' ; '.join(morceaux) + '.'
            + fin + " Le % de victoire ne change pas.")


# ------------------------------------------------------------------ lancement
def construire(rows, info):
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'tache': TACHE,
           'nature': "étude seule : rien n'entre dans l'algo",
           'question': "l'étalonnage dérive-t-il dans le temps ? une pente réapprise chaque mois sur une fenêtre "
                       "glissante fait-elle mieux qu'une pente fixe apprise une fois ?",
           'correction': "base z ; témoin z' = a0·z (a0 apprise sur 2018–2022) ; candidat z' = a(mois)·z, a réapprise "
                         "chaque mois sur les F derniers mois du circuit (arrêt 15 jours avant), ramenée vers 1 par "
                         "n/(n+300) ; z = logit du % de l'Elo",
           'regle': "circuit par circuit : appris sur 2018–2022 (pente fixe, choix de F parmi 6, 12, 24, 36 mois), jugé "
                    "une seule fois sur 2023 → 31/05/2026 ; retenu si au moins 1 000 matchs jugés, gain de log loss du "
                    "candidat sur le témoin d'au moins 0,001 et gain aussi en apprentissage ; Challenger avec l'archive : "
                    "doit aussi passer le contrôle comme en production",
           'source_des_matchs': info,
           'limites': (["source « dépôt » : tableaux principaux ATP et WTA seulement, Elo sans qualifications, sans "
                        "Challengers et sans part des jeux, abandons non repérables, WTA en rodage en 2018, surface "
                        "inconnue après la dernière date du premier fichier ; Challenger non jugé ; à confirmer avec "
                        "l'archive avant toute décision"] if info.get('source') == 'depot' else [])
           + ["l'Elo seul, sans la simulation ni les signaux de circuit"],
           'jugement': juger(rows, info.get('source')), 'en_production': False}
    doc['circuits_retenus'] = [c for c in CIRCUITS if doc['jugement'][c]['retenu']]
    doc['entree_journal_proposee'] = phrase_journal(doc)
    return doc


def main(argv, sortie=None):
    sortie = sortie or SORTIE
    if len(argv) > 1 and argv[1] == '--depot':
        racine = argv[2] if len(argv) > 2 else os.path.join(ICI, '..')
        rows, info = rejeu_depot(racine)
    elif len(argv) > 1:
        archive, racine = argv[1], (argv[2] if len(argv) > 2 else os.path.join(ICI, '..'))
        rows, info = rejeu_archive(archive, racine)
        if not info['itf_hommes_dans_le_rejeu']:
            print('::error::aucun résultat ITF hommes dans le rejeu : le Challenger ne serait pas comme en production')
            return 1
    else:
        print(__doc__)
        return 2
    doc = construire(rows, info)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    for c in CIRCUITS:
        b = doc['jugement'][c]
        j = b.get('jugement') or {}
        print(c, '|', b['statut'], '| retenu :', b['retenu'], '| matchs jugés :', j.get('matchs'),
              '| gain :', j.get('gain_candidat_sur_temoin'), '±', j.get('erreur_type'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
