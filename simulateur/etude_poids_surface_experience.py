#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_poids_surface_experience.py — LA PART DE L'ELO DE SURFACE DOIT-ELLE DÉPENDRE DU NOMBRE DE MATCHS DU JOUEUR SUR
CETTE SURFACE ? (02/12/2026, paquet 622, étude de fiabilité.)

POURQUOI. Le % de l'Elo mélange, pour chaque joueur, sa note générale et sa note sur la surface du match avec la MÊME
part pour tous (poids_surface de elo_etat.json). Or une note de surface bâtie sur 2 matchs ne vaut pas une note bâtie
sur 200 : elle est encore proche du départ, ou très bruitée. Pour un joueur qui a peu joué sur la surface (début de la
saison sur gazon, joueur de terre qui arrive sur dur, jeune joueur), la part de la surface devrait sans doute être plus
faible, et plus forte pour un joueur très rodé. Les % annoncés se réaliseraient mieux dans ces matchs.

DÉJÀ ESSAYÉ DANS LE DÉPÔT (vérifié avant d'écrire, journal_changements.json) — rien ne fait dépendre la part de la
surface de l'expérience du joueur sur la surface :
  - « Poids de la surface par circuit dans l'Elo » (29/10, rejeté) et paquet 255 (A) : une part FIXE propre à chaque
    circuit ; ici, la part fixe réapprise sert de TÉMOIN, pour ne mesurer que l'effet de l'expérience ;
  - « Incertitude des joueurs peu vus » : l'écart de niveau réduit selon le nombre TOTAL de matchs, toutes surfaces ;
  - signal « changement de surface » (1er ou 2e match sur la surface depuis peu) : un décalage ajouté APRÈS l'Elo,
    selon la date du dernier match sur la surface, pas selon le nombre de matchs de la note de surface. Les deux se
    recoupent en partie ; cette étude porte sur l'Elo seul (limite écrite plus bas).

CANDIDAT (fixé avant tout résultat). Pour chaque joueur j, ns_j = nombre de matchs de sa note sur la surface du match :
    part de la surface w_j = w_max · ns_j / (ns_j + k)          (k = 0 : part fixe w_max, comme aujourd'hui)
    note_j = (1 − w_j) · note générale + w_j · note de surface
Le reste du % est celui de la production (incertitude des joueurs peu vus comprise). Grille fixée avant tout essai :
w_max ∈ {0,2 ; 0,3 ; 0,4 ; 0,5 ; 0,6 ; 0,7 ; 0,8}, k ∈ {0 ; 3 ; 8 ; 15 ; 30 ; 60}.
  - TÉMOIN « part fixe réapprise » : le meilleur couple avec k = 0 sur la période d'apprentissage ;
  - CANDIDAT : le meilleur couple avec k > 0 sur la même période.
Surface inconnue : note générale seule (comme la production) ; ces matchs ne sont jamais « concernés ».

REJEU. Comme en production (le même que etude_irregularite.py, paquet 456) : etude_depart_itf.matchs (archive depuis
2012 + résultats ITF hommes du dépôt), elo.de_production (options et départs du classement en place), départs par
niveau, Elo mis à jour après CHAQUE match ; sans abandon ni compétition par équipes pour le jugement. ITF : données
seulement, jamais pronostiqué. Les notes et compteurs de chaque match sont lus AVANT sa mise à jour : aucune fuite.

RÈGLE ÉCRITE LE 02/12/2026, AVANT TOUT ESSAI, circuit par circuit (ATP, WTA, Challenger jugés à part) :
  R1. Couples choisis sur 2018–2022, jugés UNE SEULE FOIS sur 2023 → mai 2026 (fin de l'archive).
  R2. « Matchs concernés » = ceux où le % du candidat s'écarte d'au moins 1 point de celui du témoin. Mesure : gain de
      log loss par match concerné (témoin − candidat), avec son erreur type.
  R3. RETENU sur un circuit seulement si, à la fois : au moins 1 000 matchs concernés jugés ; gain jugé ≥ 0,001 par
      match concerné ; gain jugé de plus de 2 erreurs types ; même sens sur les deux périodes (témoin et candidat
      réappris sur la période jugée, appliqués à l'apprentissage : le candidat y gagne aussi sur ses matchs concernés).
      Publié sans décider : la part de la surface du candidat à 5, 20 et 100 matchs face à celle du témoin.
  R4. Challenger : l'archive 2018–2022 n'a pas les résultats ITF hommes (leçon du paquet 319). Le Challenger n'est
      retenu que s'il passe AUSSI le contrôle « comme en production » : appris du 01/01 au 30/09/2025, jugé une fois
      du 01/10/2025 au 31/05/2026, mêmes seuils.
  Publiés sans décider : le gain sur tous les matchs, le gain face à la part en place, le Brier avant / après, et la
  calibration par expérience sur la surface du moins rodé des deux (0–4, 5–19, 20 matchs et plus : favori annoncé
  contre réel) avec la part en place.
  Rien n'entre en production par ce paquet : un circuit retenu est proposé à Lucas, avec la règle de retrait cumulée
  (300 matchs concernés, gain négatif de plus de 2 erreurs types).
Limite : l'Elo seul ; le % publié a en plus la simulation et les signaux de circuit (dont « changement de surface »).

Rapport public : simulateur/rapport_poids_surface_experience.json — comptes, pentes et moyennes, aucun nom de joueur.
Usage : python simulateur/etude_poids_surface_experience.py /tmp/sackmann .
        python simulateur/etude_poids_surface_experience.py --journal-depuis-rapport simulateur/rapport_poids_surface_experience.json
"""
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PAQUET = 622
CIRCUITS = ('ATP', 'WTA', 'CH')
NOM_CIRCUIT = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
SURFACES = ('Hard', 'Clay', 'Grass')
GRILLE_W = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)
GRILLE_K = (0, 3, 8, 15, 30, 60)
NS_REPERE = 2                       # « joueur à 2 matchs sur la surface » pour lire le sens (publié, ne décide rien)
PERIODES_ARCHIVE = (('apprentissage', dt.date(2018, 1, 1), dt.date(2023, 1, 1)),
                    ('jugement', dt.date(2023, 1, 1), dt.date(2026, 6, 1)))
PERIODES_PROD = (('apprentissage', dt.date(2025, 1, 1), dt.date(2025, 10, 1)),
                 ('jugement', dt.date(2025, 10, 1), dt.date(2026, 6, 1)))
SEUIL_CONCERNE, MIN_JUGES, MARGE, ERREURS_TYPES = 0.01, 1000, 0.001, 2.0
TRANCHES_NS = (('0_a_4', 0, 5), ('5_a_19', 5, 20), ('20_et_plus', 20, 10 ** 9))
LN10_400 = math.log(10) / 400
SORTIE = os.path.join(ICI, 'rapport_poids_surface_experience.json')
JOURNAL = os.path.join(ICI, 'journal_changements.json')
GABARIT_JOURNAL = os.path.join(ICI, 'journal_ajouts', 'paquet_622.json')


# ------------------------------------------------------------------ mesures (p = % donné au vainqueur)
def _sg(z):
    return 1 / (1 + math.exp(-max(min(z, 50), -50)))


def ll(p):
    return -math.log(min(max(p, 1e-12), 1 - 1e-12))


def brier(p):
    return (1 - p) ** 2


def part(w_max, k, ns):
    """Part de la note de surface pour un joueur à ns matchs sur la surface."""
    if k == 0:
        return w_max
    return w_max * ns / (ns + k)


# ------------------------------------------------------------------ une ligne du rejeu
# (circuit, date, g_v, s_v, ns_v, g_p, s_p, ns_p, f, surface connue) : notes générale et de surface du vainqueur et du
# perdant, leurs matchs sur la surface, le facteur d'incertitude de la production. Surface inconnue : s = g, ns = 0.
def p_ligne(r, w_max, k):
    gv, sv, nv, gp, sp, np_, f = r[2:9]
    wv, wp = part(w_max, k, nv), part(w_max, k, np_)
    nv_ = (1 - wv) * gv + wv * sv
    np2 = (1 - wp) * gp + wp * sp
    return _sg((nv_ - np2) * LN10_400 * f)


def ligne_depuis_elo(el, circuit, date, v, p, surface):
    """Lit dans un objet elo.Elo (avant la mise à jour du match) ce qu'il faut pour rejouer toute la grille."""
    gv, gp = el._g(v), el._g(p)
    if surface in SURFACES:
        sv, sp = el._s(v, surface), el._s(p, surface)
        nv, np_ = el.ns.get((v, surface), 0), el.ns.get((p, surface), 0)
    else:
        sv, sp, nv, np_ = gv, gp, 0, 0
    f = 1.0
    if el.incertitude:
        f = 1 / math.sqrt(1 + el.incertitude * (1 / (el.n.get(v, 0) + 5) + 1 / (el.n.get(p, 0) + 5)))
    return (circuit, date, gv, sv, nv, gp, sp, np_, f, surface in SURFACES)


# ------------------------------------------------------------------ apprentissage et jugement
def ll_moyenne(R, w, k):
    return sum(ll(p_ligne(r, w, k)) for r in R) / max(len(R), 1)


def meilleur(R, avec_k):
    """Meilleur couple (w_max, k) de la grille sur R : k = 0 seulement (témoin) ou k > 0 seulement (candidat)."""
    ks = [k for k in GRILLE_K if (k > 0) == avec_k]
    return min(((w, k) for w in GRILLE_W for k in ks), key=lambda c: (round(ll_moyenne(R, *c), 9), c))


def moyenne(d):
    n = len(d)
    if not n:
        return {'matchs': 0}
    g = sum(d) / n
    et = math.sqrt(sum((x - g) ** 2 for x in d) / max(n - 1, 1)) / math.sqrt(n)
    return {'matchs': n, 'gain': round(g, 5), 'erreur_type': round(et, 5)}


def comparer(R, temoin, cand):
    """Gains de log loss (témoin − candidat) sur les matchs concernés et sur tous, Brier avant / après."""
    conc, tous, bt, bc = [], [], 0.0, 0.0
    for r in R:
        pt, pc = p_ligne(r, *temoin), p_ligne(r, *cand)
        d = ll(pt) - ll(pc)
        tous.append(d)
        if abs(pc - pt) >= SEUIL_CONCERNE:
            conc.append(d)
        bt += brier(pt)
        bc += brier(pc)
    n = max(len(R), 1)
    return {'concernes': moyenne(conc), 'tous': moyenne(tous),
            'brier_temoin': round(bt / n, 5), 'brier_candidat': round(bc / n, 5)}


def sens(temoin, cand):
    """−1 : moins de surface qu'au témoin pour un joueur à 2 matchs sur la surface ; +1 : plus ; 0 : pareil."""
    d = part(cand[0], cand[1], NS_REPERE) - part(temoin[0], temoin[1], NS_REPERE)
    return 0 if abs(d) < 1e-9 else (1 if d > 0 else -1)


LIRE_SENS = {-1: 'moins de surface pour un joueur peu rodé', 1: 'plus de surface pour un joueur peu rodé',
             0: 'inchangé'}


def calibration(R, w, k):
    """Par expérience sur la surface du moins rodé des deux : favori annoncé contre réel (surface connue seulement)."""
    out = {}
    for nom, a, b in TRANCHES_NS:
        X = [r for r in R if r[9] and a <= min(r[4], r[7]) < b]
        if not X:
            out[nom] = {'matchs': 0}
            continue
        P = [p_ligne(r, w, k) for r in X]
        out[nom] = {'matchs': len(X),
                    'favori_annonce_pct': round(100 * sum(max(p, 1 - p) for p in P) / len(P), 1),
                    'favori_reel_pct': round(100 * sum(1.0 if p > 0.5 else 0.5 if p == 0.5 else 0.0 for p in P) / len(P), 1),
                    'log_loss': round(sum(ll(p) for p in P) / len(P), 5)}
    return out


def juger_bloc(A, J, w_prod):
    """A : lignes d'apprentissage, J : lignes jugées ; w_prod : part en place (k = 0)."""
    out = {'matchs_apprentissage': len(A), 'matchs_jugement': len(J)}
    if not A or not J:
        out.update({'passe': False, 'raisons': ['pas assez de matchs']})
        return out
    temoin, cand = meilleur(A, False), meilleur(A, True)
    out['temoin_part_fixe_reapprise'] = {'w_max': temoin[0], 'k': temoin[1]}
    out['candidat'] = {'w_max': cand[0], 'k': cand[1],
                       'part_a_5_matchs': round(part(cand[0], cand[1], 5), 3),
                       'part_a_20_matchs': round(part(cand[0], cand[1], 20), 3),
                       'part_a_100_matchs': round(part(cand[0], cand[1], 100), 3)}
    out['sens'] = LIRE_SENS[sens(temoin, cand)]
    cj, ca = comparer(J, temoin, cand), comparer(A, temoin, cand)
    out['jugement'], out['apprentissage'] = cj, ca
    out['face_a_la_part_en_place_jugement'] = {
        'temoin': comparer(J, (w_prod, 0), temoin)['tous'], 'candidat': comparer(J, (w_prod, 0), cand)['tous']}
    out['calibration_jugement_part_en_place'] = calibration(J, w_prod, 0)
    tj, cjj = meilleur(J, False), meilleur(J, True)
    inv = comparer(A, tj, cjj)
    out['sens_inverse'] = {'temoin': {'w_max': tj[0], 'k': tj[1]}, 'candidat': {'w_max': cjj[0], 'k': cjj[1]},
                           'sens': LIRE_SENS[sens(tj, cjj)], 'gain_sur_l_apprentissage': inv['concernes']}
    g = cj['concernes']
    raisons = []
    if g['matchs'] < MIN_JUGES:
        raisons.append(f"moins de {MIN_JUGES} matchs concernés jugés ({g['matchs']})")
    else:
        if g['gain'] < MARGE:
            raisons.append('gain jugé sous 0,001')
        if not g['erreur_type'] or g['gain'] <= ERREURS_TYPES * g['erreur_type']:
            raisons.append('gain jugé à 2 erreurs types ou moins')
        if inv['concernes'].get('gain', -1) <= 0:
            raisons.append('pas de gain en sens inverse')
    out['passe'] = not raisons
    out['raisons'] = raisons
    return out


def decouper(rows, c, periodes):
    (_, a0, a1), (_, j0, j1) = periodes
    A = [r for r in rows if r[0] == c and a0 <= r[1] < a1]
    J = [r for r in rows if r[0] == c and j0 <= r[1] < j1]
    return A, J


def juger(rows, w_prod):
    out = {}
    for c in CIRCUITS:
        bloc = {'archive': juger_bloc(*decouper(rows, c, PERIODES_ARCHIVE), w_prod)}
        if c == 'CH':
            bloc['comme_en_production'] = juger_bloc(*decouper(rows, c, PERIODES_PROD), w_prod)
            bloc['retenu'] = bool(bloc['archive']['passe'] and bloc['comme_en_production']['passe'])
        else:
            bloc['retenu'] = bool(bloc['archive']['passe'])
        out[c] = bloc
    return out


# ------------------------------------------------------------------ rejeu comme en production
def rejeu(archive, racine):
    """Lignes de la grille pour ATP, WTA, Challenger, 2018 → mai 2026 ; (lignes, résultats ITF lus, part en place)."""
    import backtest_pronostic as BP
    import elo as E
    import etude_depart_itf as ED
    M, n_itf = ED.matchs(archive, racine)
    el, bas = E.de_production(racine)
    debut, fin = PERIODES_ARCHIVE[0][1], PERIODES_ARCHIVE[1][2]
    rows = []
    for m in M:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s = m['circuit'], m.get('surface')
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        if (c in CIRCUITS and debut <= m['date'] < fin and not m.get('abandon') and m.get('niveau') != 'D'):
            rows.append(ligne_depuis_elo(el, c, m['date'], g, p, s))
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    return rows, n_itf, el.poids_surface


# ------------------------------------------------------------------ journal
def fr(v):
    return str(v).replace('.', ',')


def phrase_bloc(b):
    if 'candidat' not in b:
        return 'aucune décision (' + ' ; '.join(b.get('raisons') or []) + ')'
    t, c, j = b['temoin_part_fixe_reapprise'], b['candidat'], b['jugement']
    g = j['concernes']
    return (f"témoin part fixe {fr(t['w_max'])}, candidat w_max {fr(c['w_max'])} et k {c['k']} (part de la surface "
            f"{fr(c['part_a_5_matchs'])} à 5 matchs, {fr(c['part_a_100_matchs'])} à 100), {g.get('matchs', 0)} matchs "
            f"concernés jugés, gain {fr(g.get('gain'))} ± {fr(g.get('erreur_type'))}, Brier {fr(j['brier_temoin'])} → "
            f"{fr(j['brier_candidat'])}")


def entree_journal(doc, gabarit):
    morceaux = []
    for c in CIRCUITS:
        b = doc['jugement'][c]
        t = f"{NOM_CIRCUIT[c]} : " + phrase_bloc(b['archive'])
        cal = b['archive'].get('calibration_jugement_part_en_place') or {}
        q = cal.get('0_a_4') or {}
        if q.get('matchs'):
            t += (f" ; moins rodé sur la surface à moins de 5 matchs : favori {fr(q['favori_reel_pct'])} % réels pour "
                  f"{fr(q['favori_annonce_pct'])} % annoncés ({q['matchs']} matchs)")
        if c == 'CH':
            t += ' ; contrôle comme en production : ' + phrase_bloc(b['comme_en_production'])
        t += ' — ' + ('RETENU' if b['retenu'] else 'non retenu')
        morceaux.append(t)
    res = ' RÉSULTAT : ' + ' ; '.join(morceaux) + '.'
    fin = (" Proposé à Lucas pour les circuits retenus ; rien n'est changé par ce paquet."
           if any(doc['jugement'][c]['retenu'] for c in CIRCUITS) else
           " Aucun circuit retenu : la part fixe de la surface suffit ; la piste est close.")
    return {'date': gabarit['date'], 'statut': gabarit['statut'], 'paquet': gabarit['paquet'],
            'quoi': gabarit['quoi_debut'] + res + fin + ' Le % de victoire ne change pas.',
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
    with open(chemin, 'w', encoding='utf-8') as f:
        f.write(json.dumps(doc, ensure_ascii=False, indent=1) + '\n')


def main(argv):
    if len(argv) > 2 and argv[1] == '--journal-depuis-rapport':
        with open(argv[2], encoding='utf-8') as f:
            ajouter_au_journal(JOURNAL, json.load(f)['entree_journal'])
        print('journal : entrée du paquet', PAQUET, 'ajoutée')
        return 0
    archive, racine = argv[1], (argv[2] if len(argv) > 2 else '.')
    rows, n_itf, w_prod = rejeu(archive, racine)
    if not n_itf:
        raise SystemExit("::error::aucun résultat ITF hommes lu : le rejeu ne serait pas « comme en production »")
    doc = {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'paquet': PAQUET,
           'nature': "étude seule : rien n'entre dans l'algo",
           'candidat': ("part de la note de surface = w_max · ns / (ns + k), ns = matchs du joueur sur la surface ; "
                        f"grille w_max {list(GRILLE_W)}, k {list(GRILLE_K)} ; témoin : meilleure part fixe (k = 0)"),
           'part_en_place': w_prod, 'itf_hommes_dans_le_rejeu': n_itf, 'matchs_rejoues': len(rows),
           'jugement': juger(rows, w_prod), 'en_production': False}
    with open(GABARIT_JOURNAL, encoding='utf-8') as f:
        doc['entree_journal'] = entree_journal(doc, json.load(f))
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    ajouter_au_journal(JOURNAL, doc['entree_journal'])
    for c in CIRCUITS:
        b = doc['jugement'][c]
        print(f"== {NOM_CIRCUIT[c]} : " + phrase_bloc(b['archive']) + f" | raisons {b['archive'].get('raisons')}")
        if c == 'CH':
            print('   comme en production : ' + phrase_bloc(b['comme_en_production'])
                  + f" | raisons {b['comme_en_production'].get('raisons')}")
        print(f"   retenu : {b['retenu']}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
