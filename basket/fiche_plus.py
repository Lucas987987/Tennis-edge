#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/fiche_plus.py — paquet 1067 (17/12/2026, Lucas : « que la fiche joueur basket dépasse celle d'un concurrent » :
« le potentiel derrière chaque barre », « le face-à-face sur longue période », « le profil de l'adversaire », « les
barres de la saison précédente en pâle »). Calculs SANS réseau, à partir de nos seules collectes ; aucune cote, rien
qui ressemble à un conseil. Les fréquences décrivent le passé : le % de l'algo reste la référence sur la page.

Ce module fabrique le petit fichier de la fiche joueur (accès Plus, chargé à la demande par algo/basket.html) :
  site/algo/nba_fiche.json, site/algo/basket_fiche.json (complets : accès Plus) et *_fiche_libre.json (seulement les
  joueurs des matchs ouverts sans accès : matchs offerts ou commencés), servis par le worker sous /nba_fiche.json et
  /basket_fiche.json avec le même contrôle d'accès que /nba.json et /basket.json.
Forme : {paquet, genere_le, st: [statistiques des lignes], profils: {regle, libelles}, eq: {'comp:code': {p: [profils],
  m: {mesure: [valeur, rang, nombre d'équipes]}, s: saison}}, j: {'comp:id': {occ: {date: occasions}, prec: [lignes de la
  saison précédente, forme des « jeux »], a: {code adversaire: {fl: [[valeurs]…], fd: saison du plus ancien, pr: [[masque,
  valeurs…]…], pd: saison du plus ancien}}}}}.

1) OCCASIONS DE REBOND (jeu par jeu) : on reconstruit qui est sur le terrain à chaque instant (titulaires de la feuille
   au 1er quart-temps, puis remplacements ; au début de chaque période, les joueurs dont la première action n'est pas une
   entrée en jeu, complétés par ceux de la fin de la période précédente). Une OCCASION = un tir manqué (2 ou 3 points,
   des deux équipes) ou le dernier lancer franc manqué d'une série (pas les lancers techniques ni flagrants), pendant
   que le joueur est sur le terrain. « % captées » = ses rebonds / ses occasions. Un match n'est gardé que s'il passe
   TROIS vérifications (sinon rien pour ce match, jamais une valeur douteuse) : 5 joueurs de chaque côté à au moins
   97 % des tirs manqués, l'auteur de l'action sur le terrain à au moins 98 % des actions, et des minutes reconstruites
   à moins d'une minute en moyenne de celles de la feuille. NBA : jeu par jeu ESPN (basket/nba/brut/pbp, paquet 930,
   depuis 2021-22) ; Europe : jeu par jeu EuroLeague / EuroCup (basket/brut/pbp_*.json.gz, paquet 786).
   Les « passes potentielles » (passes suivies d'un tir manqué) n'existent PAS dans un jeu par jeu : rien n'est montré.
2) FACE-À-FACE SUR LONGUE PÉRIODE : tous ses matchs contre l'adversaire du jour dans nos feuilles (NBA depuis 2015-16,
   Europe depuis 2007-08, toutes compétitions européennes confondues comme le face-à-face actuel).
3) PROFIL DE L'ADVERSAIRE — règles ÉCRITES AVANT LE CODE (17/12/2026), une équipe par saison et par compétition, à partir
   des totaux d'équipe des feuilles (NBA : saison régulière ; Europe : toute la saison de la compétition), au moins
   MIN_MATCHS_PROFIL matchs joués, classée parmi les équipes de sa compétition qui en ont autant ; TIERS = un tiers des
   équipes (arrondi), au moins 1 :
     - « rythme rapide »            : possessions par match (ramenées à 48 min en NBA, 40 en Europe) dans le tiers le plus HAUT ;
     - « rythme lent »              : la même mesure dans le tiers le plus BAS ;
     - « concède à 3 points »       : paniers à 3 points encaissés par match dans le tiers le plus HAUT ;
     - « solide à 2 points »        : réussite des adversaires à 2 points (paniers / tirs) dans le tiers le plus BAS ;
     - « laisse des rebonds »       : rebonds pris par ses adversaires par match (offensifs + défensifs) dans le tiers le plus HAUT.
   Une équipe peut avoir 0 à 4 profils. Pour la saison en cours : la saison jouée jusqu'à la veille. Le joueur : ses
   matchs de la saison en cours et des PROFIL_SAISONS − 1 précédentes contre une équipe qui avait CE profil CETTE
   saison-là. La page n'affiche aucune fréquence sous 5 matchs (« pas de conclusion sous 5 matchs »).
4) SAISON PRÉCÉDENTE : quand il a moins de 10 matchs cette saison, ses derniers matchs de la saison précédente (même
   compétition) complètent ses 10 derniers ; la page les montre en pâle.
"""
import re

PAQUET = 1067
MIN_MATCHS_PROFIL = 10
PROFIL_SAISONS = 3
PROFIL_MAX = 40                                                    # lignes de profil gardées (les plus récentes)
PROFILS = ('rapide', 'lent', 'trois', 'deux', 'rebonds')            # ordre = bits du masque
LIBELLES = {'rapide': ['rythme rapide', 'fast pace'], 'lent': ['rythme lent', 'slow pace'],
            'trois': ['concède à 3 points', 'gives up threes'], 'deux': ['solide à 2 points', 'tough inside the arc'],
            'rebonds': ['laisse des rebonds', 'gives up rebounds']}
REGLE = ("Par saison et par compétition (au moins 10 matchs), classement parmi les équipes : rythme rapide / lent = "
         "possessions par match dans le tiers le plus haut / le plus bas ; concède à 3 points = paniers à 3 points encaissés "
         "par match, tiers le plus haut ; solide à 2 points = réussite adverse à 2 points, tiers le plus bas ; laisse des "
         "rebonds = rebonds des adversaires par match, tiers le plus haut.")
SEUILS_VERIF = {'cinq': 0.97, 'acteurs': 0.98, 'minutes': 1.0}
DUREES = {'N': (720, 300), 'E': (600, 300), 'U': (600, 300)}


# ------------------------------------------------------------------------------------------------ 1) occasions de rebond
def secondes(clk):
    """« 07:31 », « 7:31 », « 45.3 » (NBA, dernière minute) → secondes restantes ; None si illisible."""
    s = str(clk or '').strip()
    if not s:
        return None
    try:
        if ':' in s:
            m, x = s.split(':', 1)
            return int(m) * 60 + float(x)
        return float(s)
    except ValueError:
        return None


def _derniers_lf(L, est_lf, equipe_de, reussi=None):
    """Indices des lancers francs manqués qui terminent leur série : aucun autre lancer de la même équipe au même chrono
    (même période) juste après (les remplacements entre deux lancers ne coupent pas la série)."""
    out = set()
    for i, e in enumerate(L):
        if not est_lf(e) or (reussi and reussi(e)):
            continue
        dernier = True
        for f in L[i + 1:]:
            if f[0] != e[0] or f[1] != e[1]:
                break
            if est_lf(f) and equipe_de(f) == equipe_de(e):
                dernier = False
                break
        if dernier:
            out.add(i)
    return out


def normaliser_europe(L):
    """Jeu par jeu EuroLeague / EuroCup réduit (basket/collecte_pbp.py : [quart, « mm:ss », équipe, joueur, type, pts A,
    pts B]) → [(période, secondes restantes, genre, [joueurs])]. Genres : in, out, mt (tir manqué), ml (dernier lancer
    franc manqué), rb (rebond, joueur éventuellement vide), act (autre action d'un joueur), bp/ep (début/fin)."""
    L = [e for e in (L or []) if isinstance(e, (list, tuple)) and len(e) >= 5]
    dern = _derniers_lf(L, lambda e: e[4] in ('FTA', 'FTM'), lambda e: e[2], lambda e: e[4] == 'FTM')
    out = []
    for i, e in enumerate(L):
        per, ty, j = e[0], e[4], str(e[3] or '').strip()
        if not isinstance(per, int):
            continue
        r = secondes(e[1])
        J = [j] if j else []
        g = {'IN': 'in', 'OUT': 'out', '2FGA': 'mt', '3FGA': 'mt', 'D': 'rb', 'O': 'rb', 'BP': 'bp', 'EP': 'ep'}.get(ty)
        if ty == 'FTA':
            g = 'ml' if i in dern else 'act'
        elif g is None:
            g = 'act' if ty in ('2FGM', '3FGM', 'FTM', 'AS', 'TO', 'ST', 'FV', 'AG') else None
        if g is None:
            continue
        out.append((per, r, g, J))
    return out


def normaliser_nba(L, types):
    """Jeu par jeu ESPN réduit (basket/nba/collecte_pbp_nba.py : [période, chrono, équipe, [joueurs], type, points, score
    dom, score ext(, x, y, valeur)]) → même forme que normaliser_europe ; un remplacement donne 'sub' avec les deux
    joueurs (l'ordre « qui entre » est déterminé match par match, voir occasions_match)."""
    T = {str(k): str(v).lower() for k, v in (types or {}).items()}
    L = [e for e in (L or []) if isinstance(e, (list, tuple)) and len(e) >= 8]
    txt = lambda e: T.get(str(e[4]), '')   # noqa: E731
    est_lf = lambda e: 'free throw' in txt(e)   # noqa: E731
    dern = _derniers_lf(L, est_lf, lambda e: e[2], lambda e: (e[5] or 0) > 0)
    out = []
    for i, e in enumerate(L):
        per, t = e[0], txt(e)
        if not isinstance(per, int):
            continue
        r = secondes(e[1])
        J = [str(x) for x in (e[3] or []) if x]
        if 'technical' in t or 'ejection' in t or 'delay' in t:
            continue                                              # fautes techniques, expulsions : souvent hors du terrain
        if 'substitution' in t:
            if len(J) >= 2:
                out.append((per, r, 'sub', J[:2]))
            continue
        if 'end of' in t or 'end period' in t or 'end game' in t:
            out.append((per, r, 'ep', []))
            continue
        if 'rebound' in t:
            out.append((per, r, 'rb', J[:1]))
            continue
        if 'free throw' in t:
            if (e[5] or 0) > 0 or 'flagrant' in t or 'clear path' in t:
                out.append((per, r, 'act', J[:1]))
            else:
                m_ = re.search(r'(\d)\s*of\s*(\d)', t)
                dernier = (m_.group(1) == m_.group(2)) if m_ else (i in dern)
                out.append((per, r, 'ml' if dernier else 'act', J[:1]))
            continue
        tir = len(e) >= 10 or (any(w in t for w in ('shot', 'layup', 'dunk')) and
                               not any(w in t for w in ('turnover', 'violation', 'clock', 'foul')))
        if tir and J:                                             # tir (position connue, ou libellé de tir) : réussi ou manqué
            out.append((per, r, 'act' if (e[5] or 0) > 0 else 'mt', J[:1]))
            continue
        if J:
            out.append((per, r, 'act', J))
    return out


def _base(per, seg, Lq, Lp):
    return (per - 1) * Lq if per <= 4 else 4 * Lq + (per - 5 + seg) * Lp


def reconstruire(evs, roster, titulaires, durees, entre=0):
    """Qui est sur le terrain. evs : sortie de normaliser_* ; roster {joueur: équipe} ; titulaires {équipe: set} ou None ;
    entre : pour 'sub', l'indice du joueur qui ENTRE (0 ou 1). → {sec: {joueur: secondes}, occ: {joueur: occasions},
    reb: {joueur: rebonds sur le terrain}, cinq: part des tirs manqués à 5 contre 5, acteurs: part des actions dont
    l'auteur est sur le terrain}."""
    Lq, Lp = durees
    eqs = sorted({v for v in roster.values() if v})
    tit_ok = bool(titulaires) and all(len(set((titulaires or {}).get(e) or ())) == 5 for e in eqs)   # sinon : déduits
    sur = {e: set((titulaires or {}).get(e) or ()) if tit_ok else set() for e in eqs}
    sec, occ, reb = {}, {}, {}
    n_mt = n_cinq = n_act = n_act_ok = 0
    periodes = []
    for ev in evs:
        if not periodes or periodes[-1][0] != ev[0]:
            periodes.append((ev[0], []))
        periodes[-1][1].append(ev)
    for per, P in periodes:
        # entrées en jeu de la période (pour savoir qui l'a commencée)
        vus, debut = {}, {e: [] for e in eqs}
        for _, _, g, J in P:
            if g == 'sub':
                a, b = J[entre], J[1 - entre]
                for x, ent in ((a, True), (b, False)):
                    if x in roster and x not in vus:
                        vus[x] = ent
            elif g == 'in':
                if J and J[0] in roster and J[0] not in vus:
                    vus[J[0]] = True
            else:
                for x in J:
                    if x in roster and x not in vus:
                        vus[x] = False
        for x, ent in vus.items():
            if not ent:
                debut[roster[x]].append(x)
        if not (per == 1 and tit_ok):
            for e in eqs:
                D = list(dict.fromkeys(debut[e]))[:5]
                for x in sorted(sur[e]):                         # complétés par ceux de la fin de la période précédente
                    if len(D) >= 5:
                        break
                    if x not in D and vus.get(x) is not True:
                        D.append(x)
                sur[e] = set(D)
        t_prec, r_prec, seg = _base(per, 0, Lq, Lp), None, 0
        Lper = Lq if per <= 4 else Lp

        def avancer(t):
            nonlocal t_prec
            if t > t_prec:
                for e in eqs:
                    for x in sur[e]:
                        sec[x] = sec.get(x, 0.0) + (t - t_prec)
                t_prec = t
        for _, r, g, J in P:
            if r is not None:
                if per >= 5 and r_prec is not None and r > r_prec + 1:
                    avancer(_base(per, seg, Lq, Lp) + Lper)
                    seg += 1                                       # Europe : plusieurs prolongations sous « 5 »
                avancer(_base(per, seg, Lq, Lp) + (Lper - r))
                r_prec = r
            if g == 'sub':
                a, b = J[entre], J[1 - entre]
                for x, ent in ((a, True), (b, False)):
                    if x in roster:
                        (sur[roster[x]].add if ent else sur[roster[x]].discard)(x)
            elif g in ('in', 'out'):
                if J and J[0] in roster:
                    (sur[roster[J[0]]].add if g == 'in' else sur[roster[J[0]]].discard)(J[0])
            elif g in ('mt', 'ml'):
                n_mt += 1
                n_cinq += all(len(sur[e]) == 5 for e in eqs)
                for e in eqs:
                    for x in sur[e]:
                        occ[x] = occ.get(x, 0) + 1
                if g == 'mt' and J and J[0] in roster:
                    n_act += 1
                    n_act_ok += J[0] in sur[roster[J[0]]]
            elif g in ('rb', 'act'):
                for x in J[:1]:
                    if x in roster:
                        n_act += 1
                        ok = x in sur[roster[x]]
                        n_act_ok += ok
                        if g == 'rb' and ok:
                            reb[x] = reb.get(x, 0) + 1
        avancer(_base(per, seg, Lq, Lp) + Lper)
    return {'sec': sec, 'occ': occ, 'reb': reb, 'cinq': n_cinq / n_mt if n_mt else 0.0,
            'acteurs': n_act_ok / n_act if n_act else 0.0}


def occasions_match(evs, roster, titulaires, minutes_feuille, durees, seuils=SEUILS_VERIF):
    """→ ({joueur: occasions}, vérification) ; {} si le match ne passe pas les trois vérifications. Avec des
    remplacements « par paire » (NBA), les deux sens sont essayés et le plus cohérent est gardé."""
    sens = (0, 1) if any(g == 'sub' for _, _, g, _ in evs) else (0,)
    best = None
    for s in sens:
        R = reconstruire(evs, roster, titulaires, durees, s)
        ecarts = [abs(R['sec'].get(p, 0.0) / 60 - m) for p, m in minutes_feuille.items() if m is not None]
        R['minutes'] = sum(ecarts) / len(ecarts) if ecarts else 99.0
        R['sens'] = s
        cle = (R['cinq'] + R['acteurs'], -R['minutes'])
        if best is None or cle > best[0]:
            best = (cle, R)
    R = best[1]
    verif = {'cinq': round(R['cinq'], 3), 'acteurs': round(R['acteurs'], 3), 'minutes': round(R['minutes'], 2), 'sens': R['sens']}
    ok = R['cinq'] >= seuils['cinq'] and R['acteurs'] >= seuils['acteurs'] and R['minutes'] <= seuils['minutes']
    verif['ok'] = bool(ok)
    return ({p: int(R['occ'].get(p, 0)) for p in minutes_feuille if (minutes_feuille[p] or 0) > 0} if ok else {}), verif


# ------------------------------------------------------------------------------------------------ 3) profils d'équipes
def _tiers(n):
    return max(1, int(round(n / 3.0)))


def profils_equipes(lignes, duree_par_comp=None, min_matchs=MIN_MATCHS_PROFIL):
    """lignes : [(comp, saison, équipe, possessions du match, minutes de jeu, totaux encaissés {tpm, fgm2, fga2, reb})]
    → {(comp, saison, équipe): {'p': [profils], 'm': {mesure: [valeur, rang, n]}}} (rang 1 = la valeur la plus haute)."""
    duree_par_comp = duree_par_comp or {}
    acc = {}
    for comp, saison, eq, po, mn, O in lignes:
        x = acc.setdefault((comp, saison, eq), {'n': 0, 'po': 0.0, 'mn': 0.0, 'tpm': 0.0, 'fgm2': 0.0, 'fga2': 0.0, 'reb': 0.0})
        x['n'] += 1
        x['po'] += po or 0.0
        x['mn'] += mn or 0.0
        for k in ('tpm', 'fgm2', 'fga2', 'reb'):
            x[k] += O.get(k) or 0.0
    mesures = {}
    for k, x in acc.items():
        if x['n'] < min_matchs or not x['mn'] or not x['fga2']:
            continue
        d = duree_par_comp.get(k[0], 40)
        mesures[k] = {'rythme': round(d * x['po'] / x['mn'], 1), 'trois_c': round(x['tpm'] / x['n'], 1),
                      'deux_c': round(100 * x['fgm2'] / x['fga2'], 1), 'reb_c': round(x['reb'] / x['n'], 1)}
    groupes = {}
    for k in mesures:
        groupes.setdefault((k[0], k[1]), []).append(k)
    out = {}
    for _, ks in groupes.items():
        n, t = len(ks), _tiers(len(ks))
        rangs = {}
        for c in ('rythme', 'trois_c', 'deux_c', 'reb_c'):
            tri = sorted(ks, key=lambda k: (-mesures[k][c], k[2]))
            for r, k in enumerate(tri, 1):
                rangs.setdefault(k, {})[c] = r
        for k in ks:
            R, p = rangs[k], []
            if R['rythme'] <= t:
                p.append('rapide')
            if R['rythme'] > n - t:
                p.append('lent')
            if R['trois_c'] <= t:
                p.append('trois')
            if R['deux_c'] > n - t:
                p.append('deux')
            if R['reb_c'] <= t:
                p.append('rebonds')
            out[k] = {'p': p, 'm': {c: [mesures[k][c], R[c], n] for c in ('rythme', 'trois_c', 'deux_c', 'reb_c')}}
    return out


def masque(profils):
    return sum(1 << i for i, p in enumerate(PROFILS) if p in (profils or ()))


# ------------------------------------------------------------------------------------------------ 2) et 3) lignes du joueur
def lignes_adversaire(hist, adv, avant, valeurs, profils_de, profils_adv, saison_min):
    """hist : [(date ISO, comp, saison, adversaire, ligne)] du joueur (ordre chronologique) ; valeurs(ligne) → liste ;
    profils_de(comp, saison, adversaire) → [profils] ; profils_adv : ceux de l'adversaire du jour.
    → (face-à-face [valeurs…] du plus récent au plus ancien, saison du plus ancien) et (lignes de profil [masque,
    valeurs…], saison du plus ancien)."""
    fl, fd, pr, pd = [], None, [], None
    cible = masque(profils_adv)
    for date, comp, saison, a, ligne in reversed(hist):
        if date >= avant:
            continue
        if a == adv:
            fl.append(valeurs(ligne))
            fd = saison
        if cible and saison >= saison_min:
            mk = masque(profils_de(comp, saison, a)) & cible
            if mk and len(pr) < PROFIL_MAX:
                pr.append([mk] + valeurs(ligne))
                pd = saison
    return (fl, fd), (pr, pd)


def arrondir_ligne(L):
    out = []
    for x in L:
        if x is None:
            out.append(None)
        else:
            x = round(float(x), 1)
            out.append(int(x) if x == int(x) else x)
    return out


def version_libre(fiche, ids_ouverts):
    """La fiche sans accès : seulement les joueurs des matchs ouverts (offerts ou commencés)."""
    d = dict(fiche)
    d['j'] = {k: v for k, v in (fiche.get('j') or {}).items() if k in ids_ouverts}
    d['acces'] = 'libre'
    return d


def joueurs_ouverts(doc_libre):
    """Identifiants des joueurs des matchs à venir qui ne sont pas verrouillés dans la version libre."""
    return {j['id'] for m in (doc_libre.get('matchs') or []) if m.get('statut') == 'a_venir' and not m.get('verrou')
            for c in ('dom', 'ext') for j in ((m.get('joueurs') or {}).get(c) or [])}


# ------------------------------------------------------------------------------------------------ assemblage
ST_NBA = ('points', 'rebonds', 'passes', 't3_reussis', 'minutes', 'interceptions', 'contres', 'pertes')
ST_EUROPE = ST_NBA + ('evaluation',)
COL_NBA = {'points': 4, 'rebonds': 13, 'passes': 14, 't3_reussis': 7, 'minutes': 3, 'interceptions': 15, 'contres': 16,
           'pertes': 17}
N_DERNIERS = 10


def besoins_du_doc(doc):
    """{(comp, id brut): {code adversaire: jour du match}} pour les joueurs des matchs à venir du document."""
    out = {}
    for m in doc.get('matchs') or []:
        if m.get('statut') != 'a_venir':
            continue
        for c, a in (('dom', 'ext'), ('ext', 'dom')):
            for j in (m.get('joueurs') or {}).get(c) or []:
                comp, pid = str(j.get('id') or '').split(':', 1) if ':' in str(j.get('id') or '') else (None, None)
                if not pid:
                    continue
                d = out.setdefault((comp, pid), {})
                code = (m.get(a) or {}).get('code')
                if code and (code not in d or str(m.get('date')) < d[code]):
                    d[code] = str(m.get('date'))
    return out


def _squelette(st):
    import datetime as dt
    return {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'st': list(st),
            'profils': {'regle': REGLE, 'libelles': LIBELLES, 'ordre': list(PROFILS), 'min_matchs': MIN_MATCHS_PROFIL},
            'eq': {}, 'j': {}}


def _entree_joueur(F, cle, H, besoin, saison, cle_comp, valeurs, PR, comp_courante):
    """H : [(date, comp, saison, adversaire, ligne, lieu, réf. du match)] chronologique. Pose F['j'][cle] et renvoie les
    matchs dont il faut les occasions de rebond [(réf., date)]."""
    e = {'a': {}}
    for adv, jour in besoin.items():
        pa = (PR.get((comp_courante, saison, adv)) or {}).get('p') or []
        cle_eq = f'{comp_courante}:{adv}'
        if cle_eq not in F['eq'] and (comp_courante, saison, adv) in PR:
            F['eq'][cle_eq] = dict(PR[(comp_courante, saison, adv)], s=saison)
        (fl, fd), (pr, pd) = lignes_adversaire([(x[0], x[1], x[2], x[3], x[4]) for x in H], adv, jour, valeurs,
                                               lambda c, s, a: (PR.get((c, s, a)) or {}).get('p') or [], pa,
                                               saison - (PROFIL_SAISONS - 1))
        x = {}
        if fl:
            x['fl'], x['fd'] = fl, fd
        if pr:
            x['pr'], x['pd'] = pr, pd
        if x:
            e['a'][adv] = x
    cour = [x for x in H if x[2] == saison and cle_comp(x)]
    voulus = [(x[6], x[0]) for x in cour[-N_DERNIERS:]]
    if len(cour) < N_DERNIERS:
        prec = [x for x in H if x[2] == saison - 1 and cle_comp(x)][-(N_DERNIERS - len(cour)):]
        if prec:
            e['prec'] = prec
            voulus += [(x[6], x[0]) for x in prec]
    if not e['a']:
        e.pop('a')
    F['j'][cle] = e
    return voulus


def fiche_nba(M, doc, brut, valeurs18, journal=print):
    """La fiche NBA (voir l'en-tête). M : matchs de basket/nba/etude_nba.charger ; valeurs18 : ligne ESPN → 18 valeurs."""
    import glob
    import gzip
    import json
    import os
    saison = doc.get('saison')
    F = _squelette(ST_NBA)
    if saison is None:
        return F
    lignes = []
    for m in M:
        if not m.get('exploitable') or m.get('type', 'reguliere') != 'reguliere' or not m.get('poss'):
            continue
        mn = (m.get('minutes_equipe') or 240.0) / 5
        for code, adv in ((m['dom'], m['ext']), (m['ext'], m['dom'])):
            J = m['joueurs'][adv]
            s_ = lambda c, J=J: sum(j[c] for j in J)   # noqa: E731
            lignes.append(('N', m['saison'], code, m['poss'], mn,
                           {'tpm': s_(7), 'fgm2': s_(5) - s_(7), 'fga2': s_(6) - s_(8), 'reb': s_(13)}))
    PR = profils_equipes(lignes, {'N': 48})
    besoins = {pid: b for (c, pid), b in besoins_du_doc(doc).items() if c == 'N'}
    H, par_id = {}, {}
    for m in M:
        if not m.get('exploitable'):
            continue
        par_id[m['id']] = m
        for code, adv, lieu in ((m['dom'], m['ext'], 'D'), (m['ext'], m['dom'], 'E')):
            for j in m['joueurs'][code]:
                if j[0] in besoins:
                    H.setdefault(j[0], []).append((m['jour'], 'N', m['saison'], adv, j, lieu, m['id']))
    val = lambda j: arrondir_ligne([j[COL_NBA[s]] for s in ST_NBA])   # noqa: E731
    voulus = {}
    for pid, b in besoins.items():
        L = H.get(pid) or []
        for ref, jour in _entree_joueur(F, f'N:{pid}', L, b, saison, lambda x: True, val, PR, 'N'):
            voulus.setdefault(ref, []).append((pid, jour))
        e = F['j'][f'N:{pid}']
        if e.get('prec'):
            e['prec'] = [[x[0], x[3], x[5]] + valeurs18(x[4]) for x in reversed(e['prec'])]
    # occasions de rebond (jeu par jeu ESPN, un fichier par mois)
    fichiers, cache, n_ok, n_tot = {}, {}, 0, 0
    for ref in voulus:
        m = par_id.get(ref)
        if m is None:
            continue
        mois = str(m.get('date') or '')[:7]
        fichiers.setdefault((m['saison'], mois), []).append(ref)
    for (s, mois), refs in fichiers.items():
        p = os.path.join(brut, 'pbp', f'NBA{s}_{mois}.json.gz')
        if not glob.glob(p):
            continue
        try:
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        for ref in refs:
            x = (d.get('matchs') or {}).get(ref)
            if not x:
                continue
            m = par_id[ref]
            roster = {j[0]: c for c, J in m['joueurs'].items() for j in J}
            tit = {c: {j[0] for j in J if j[2]} for c, J in m['joueurs'].items()}
            mins = {j[0]: j[3] for J in m['joueurs'].values() for j in J}
            o, v = occasions_match(normaliser_nba(x.get('j'), d.get('types')), roster, tit, mins, DUREES['N'])
            n_tot += 1
            n_ok += v['ok']
            cache[ref] = o
    for ref, L in voulus.items():
        for pid, jour in L:
            if pid in cache.get(ref, {}):
                F['j'][f'N:{pid}'].setdefault('occ', {})[jour] = cache[ref][pid]
    F['verif_occasions'] = {'matchs': n_tot, 'verifies': n_ok}
    journal(f'1067 : fiche joueur NBA : {len(F["j"])} joueurs, {len(F["eq"])} profils d\'adversaires, '
            f'occasions de rebond : {n_ok} matchs vérifiés sur {n_tot}')
    return F


def fiche_europe(M, doc, brut, noms, arrondi, poss, minutes_match, journal=print):
    """La fiche Europe (voir l'en-tête). M : basket/etude_joueurs.charger_joueurs ; noms : EJ.NOMS (ordre des 18 valeurs)."""
    import gzip
    import json
    import os
    saison = doc.get('saison')
    F = _squelette(ST_EUROPE)
    if saison is None:
        return F
    lignes = []
    for m in M:
        if m.get('futur') or not m.get('stats'):
            continue
        a, b = m['stats']
        try:
            po, mn = (poss(a) + poss(b)) / 2, minutes_match(a)
        except (KeyError, TypeError):
            continue
        for code, O in ((m['dom'], b), (m['ext'], a)):
            try:
                lignes.append((m['comp'], m['saison'], code, po, mn,
                               {'tpm': O['FieldGoalsMade3'], 'fgm2': O['FieldGoalsMade2'], 'fga2': O['FieldGoalsAttempted2'],
                                'reb': O.get('TotalRebounds') or (O['OffensiveRebounds'] + O['DefensiveRebounds'])}))
            except (KeyError, TypeError):
                continue
    PR = profils_equipes(lignes, {'E': 40, 'U': 40})
    besoins = besoins_du_doc(doc)
    pids = {pid for (_, pid) in besoins}
    H, par_ref = {}, {}
    for m in M:
        if m.get('futur'):
            continue
        ref = (m['comp'], m['saison'], m['num'])
        par_ref[ref] = m
        for code, adv, lieu in ((m['dom'], m['ext'], 'D'), (m['ext'], m['dom'], 'E')):
            for pid, v, _nom in (m.get('joueurs') or {}).get(code) or []:
                if pid in pids:
                    H.setdefault(pid, []).append((m['date'].isoformat(), m['comp'], m['saison'], adv, v, lieu, ref))
    ix = [list(noms).index(s) for s in ST_EUROPE]
    val = lambda v: arrondir_ligne([v[i] for i in ix])   # noqa: E731
    voulus = {}
    for (comp, pid), b in besoins.items():
        L = H.get(pid) or []
        for ref, jour in _entree_joueur(F, f'{comp}:{pid}', L, b, saison, lambda x, comp=comp: x[1] == comp, val, PR, comp):
            voulus.setdefault(ref, []).append((comp, pid, jour))
        e = F['j'][f'{comp}:{pid}']
        if e.get('prec'):
            e['prec'] = [[x[0], x[3], x[5]] + [arrondi(y) for y in x[4]] for x in reversed(e['prec'])]
    cache, n_ok, n_tot, docs = {}, 0, 0, {}

    def lire(nom):
        if nom not in docs:
            try:
                with gzip.open(os.path.join(brut, nom), 'rt', encoding='utf-8') as f:
                    docs[nom] = json.load(f)
            except (OSError, ValueError):
                docs[nom] = {}
        return docs[nom]
    for ref in voulus:
        comp, s, num = ref
        L = (lire(f'pbp_{comp}{s}.json.gz').get('matchs') or {}).get(str(num))
        fe = (lire(f'{comp}{s}.json.gz').get('feuilles') or {}).get(str(num))
        if not L or not fe:
            continue
        roster, tit, mins = {}, {}, {}
        for eq in fe.get('Stats') or []:
            for p in eq.get('PlayersStats') or []:
                pid, t = str(p.get('Player_ID') or '').strip(), p.get('Team')
                if not pid or not t:
                    continue
                try:
                    mm, ss = str(p.get('Minutes') or '0:0').split(':')
                    mins[pid] = int(mm) + int(ss) / 60
                except ValueError:
                    mins[pid] = 0.0
                roster[pid] = t
                if p.get('IsStarter'):
                    tit.setdefault(t, set()).add(pid)
        o, v = occasions_match(normaliser_europe(L), roster, tit, mins, DUREES.get(comp, DUREES['E']))
        n_tot += 1
        n_ok += v['ok']
        cache[ref] = o
    for ref, L in voulus.items():
        for comp, pid, jour in L:
            if pid in cache.get(ref, {}):
                F['j'][f'{comp}:{pid}'].setdefault('occ', {})[jour] = cache[ref][pid]
    F['verif_occasions'] = {'matchs': n_tot, 'verifies': n_ok}
    journal(f'1067 : fiche joueur Europe : {len(F["j"])} joueurs, {len(F["eq"])} profils d\'adversaires, '
            f'occasions de rebond : {n_ok} matchs vérifiés sur {n_tot}')
    return F
