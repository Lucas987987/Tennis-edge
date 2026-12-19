#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/radar_reperes_europe.py — paquet 1076 (18/12/2026, Lucas : « une rubrique, privée pour le moment, qui d'après les
stats des joueurs comme dans la fiche détecte […] par rapport aux 5 et 10 derniers matchs, à l'équipe qu'il affronte
+ tous critères : ça sortirait tous les joueurs qui sont censés performer »). LE RADAR PRIVÉ DES SIGNAUX JOUEURS DE
L'EUROLEAGUE ET DE L'EUROCUP — le pendant européen du radar NBA (basket/nba/radar_reperes_nba.py, paquet 1043), dont
il reprend la méthode et les outils (sans rien y changer : la règle NBA et son empreinte restent les mêmes).

100 % PRIVÉ : Telegram privé (TELEGRAM_CHAT_ID) et coffre R2 (prive/…) seulement. Rien sur le site public, rien dans le
dépôt. Le journal GitHub Actions est PUBLIC : ce script n'y écrit que des NOMBRES de signaux — jamais un nom de joueur,
jamais un chiffre de joueur. Aucun conseil : un signal est une INFORMATION suivie, rien d'autre. EuroLeague et EuroCup
seulement (jamais de tennis, jamais d'ITF). AUCUN APPEL API : tout est lu dans ce qui est déjà collecté et calculé.

RÈGLE EUROPE ÉCRITE AVANT LE CODE (18/12/2026 — elle ne change plus ; son empreinte est gardée dans chaque signal figé)
=====================================================================================================================
LE PIÈGE (le même qu'en NBA). Avec quelque 400 joueurs × 5 statistiques × plusieurs fenêtres, des « 10 sur 10 »
sortent chaque semaine PAR HASARD. Le radar NE CLASSE DONC PAS par taux de réussite : il classe par ÉCART entre la
PROJECTION de l'algo et le SEUIL ; les séries (5 / 10 derniers, saison, face à l'adversaire, profil de l'adversaire,
domicile / extérieur, absents) ne sont que du CONTEXTE, et un signal n'est retenu que si la projection ET l'historique
vont dans le même sens, avec un échantillon suffisant — adapté à des saisons européennes plus courtes.

  1. MATCHS : les matchs EuroLeague (E) et EuroCup (U) à venir du document des prévisions (site/algo/basket.json au
     coffre, écrit par basket/previsions.py). Un match est examiné UNE SEULE FOIS, au premier passage où le document
     date de moins de 3 heures, où le match n'a pas commencé et où il commence dans moins de 4 h 30 (en pratique le
     passage de fin d'après-midi pour les matchs du soir). Pas de rapport officiel des blessures en Europe : les
     absences connues sont celles des feuilles (absent des 2 derniers matchs de son équipe = « incertain », écarté).
  2. STATISTIQUES : points, rebonds, passes, tirs à 3 points réussis, évaluation (PIR). Pas de points + rebonds +
     passes : l'algo ne projette pas cette combinaison en Europe.
  3. PROJECTION : la valeur centrale « s » du document avec sa fourchette « 8 fois sur 10 », SEULEMENT quand elle vient
     de l'algo (dernier indicateur = 1) ; jamais la moyenne de la saison affichée faute de mieux (rien à mesurer).
  4. SEUIL : la MOYENNE DE LA SAISON du joueur dans la compétition, ramenée au demi-point « x,5 » (jamais égalé) — pas
     de circularité. Aucune vraie ligne joueur européenne n'est relevée (aucune collecte ajoutée) : le crochet « ligne »
     du radar NBA existe ici aussi mais reste vide.
  5. ÉCHANTILLON : au moins 10 matchs joués cette saison dans la compétition ET minutes stables : présent sur au moins 4
     des 5 dernières feuilles de son équipe, pas incertain, et sur ses 10 derniers matchs une moyenne d'au moins
     18 minutes (matchs de 40 minutes) avec un écart-type d'au plus 6 minutes.
  6. ÉCART : projection − seuil ; SENS « plus » au-dessus, « moins » en dessous ; ÉCART RELATIF = écart / distance de la
     projection au bord de sa fourchette « 8 fois sur 10 » du côté du seuil.
  7. RETENU si : écart relatif ≥ 0,25 ; écart absolu ≥ 1,5 (points), 1 (rebonds, passes), 0,5 (tirs à 3 points),
     2 (évaluation) ; ET l'historique va dans le même sens : « plus » = au-dessus du seuil plus d'une fois sur deux cette
     saison et au moins une fois sur deux sur les 10 derniers matchs ; « moins » = l'inverse.
  8. CLASSEMENT : par écart relatif décroissant, jamais par taux de réussite. Le message met en avant les 8 premiers
     (2 au plus par joueur) ; tous les retenus sont figés.
  9. FIGÉ à la détection dans le journal privé du coffre (prive/basket/radar_europe/signaux_AAAA-MM.jsonl, une ligne
     par signal : joueur, statistique, seuil, projection, sens, contexte, empreinte de la règle). Une ligne figée n'est
     jamais modifiée ni retirée ; le jugement est une AUTRE ligne.
 10. JUGÉ après le match, sur la feuille (« r » du document) : « plus » réussi si le réel dépasse le seuil, « moins »
     réussi s'il reste en dessous ; joueur qui n'a pas joué ou match introuvable 12 jours après : écarté (compté, dit).
 11. TÉMOIN : chaque passage fige aussi TOUS les cas examinés (échantillon suffisant, retenus ou non) avec leur seuil,
     jugés pareil : c'est le taux de base (« sous sa moyenne » arrive plus d'une fois sur deux sans rien savoir).
 12. BILAN par sens et par statistique : n, réussis, intervalle à 95 % (Wilson), témoin du même sens. RIEN n'est conclu
     avant 30 cas ; ensuite « au-dessus du témoin » / « en dessous du témoin » / « pas d'écart net » selon que tout
     l'intervalle est au-dessus, en dessous du taux du témoin, ou non. Sans ligne ni prix, ce bilan dit si l'algo voit
     mieux que la moyenne de la saison — pas davantage. La CLV des lignes n'existe pas en Europe (aucune ligne joueur).
 13. CONTEXTE AFFICHÉ (jamais dans la décision) : 5 et 10 derniers matchs (au-dessus du seuil, moyenne), saison, face
     à l'adversaire sur tout notre historique (fiche joueur, paquet 1067 : toutes compétitions européennes depuis
     2007-08 ; à défaut ses 6 derniers face-à-face du document), profil de l'adversaire (fiche : rythme, concède à
     3 points, solide à 2 points, laisse des rebonds) et sa série contre ce profil, domicile / extérieur (sa série au
     même lieu), absents récents des deux équipes, table « au moins N » calibrée quand elle existe.

1083 (19/12/2026, Lucas : « chaque repère doit dire en une ligne, en tête, ce qu'il signifie ») — LA RÈGLE EUROPE
CI-DESSUS NE CHANGE PAS (même empreinte), aucune ligne du journal n'est touchée. Ce qui s'ajoute (basket/radar_clarte.py,
le même module que la NBA) : la ligne de tête « Nom : plus de 12,5 points · l'algo attend 15,5 points (fourchette
9–22) », le type de seuil (toujours « seuil = moyenne de la saison (pas de ligne) » en Europe), 2 à 3 phrases tirées
des données déjà là (minutes attendues, rendement par 36 minutes, défense par poste quand elle existe, profil et rythme
de l'adversaire, lieu, absents, séries), « Contre le repère : … », les séries dans le sens du signal ; les données de
l'analyse sont notées à la détection (clé « analyse », en plus) ; le message montre les 5 premiers signaux (« + N
autres sur la page admin ») sous « Seuil = moyenne de la saison, non vérifiable par la CLV » ; bilan par type de
seuil (ici un seul groupe, « moyenne » : un signal sur moyenne ne peut pas être validé par la CLV).

SOURCES (aucune nouvelle) : site/algo/basket.json (projections, fourchettes, présence, incertains, face-à-face,
historique « jeux » de la saison — 40 matchs au plus —, tables « au moins N », feuilles « r » des matchs joués) et
site/algo/basket_fiche.json (face-à-face long, profils des adversaires), tous deux au coffre, écrits par les
prévisions européennes (feuilles collectées, basket/brut). Rien d'autre n'est lu.

SORTIES : un message sur le Telegram privé par passage qui examine des matchs ; le bilan au coffre privé
(prive/basket/radar_europe/bilan.json) ; la rubrique de l'administrateur « 🎯 Radar joueurs » (basket/radar_joueurs.py,
onglet Europe) lit ce journal.

Usage : python basket/radar_reperes_europe.py [--local DOSSIER] [--sans-telegram]
"""
import datetime as dt
import hashlib
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, 'nba'))
import post_offerts as PO  # noqa: E402 — coffre, envoi au Telegram privé, mots interdits
import radar_reperes_nba as RN  # noqa: E402 — les outils du radar NBA (lus, jamais modifiés)

PAQUET = 1076
COMPS = ('E', 'U')
NOMS_COMP = {'E': 'EuroLeague', 'U': 'EuroCup'}
CLE_DOC = 'site/algo/basket.json'
CLE_FICHE = 'site/algo/basket_fiche.json'
PREFIXE = 'prive/basket/radar_europe/'
PREFIXE_JOURNAL = PREFIXE + 'signaux_'
CLE_BILAN = PREFIXE + 'bilan.json'

REGLE = {
    'competitions': ['E', 'U'],
    'stats': ['points', 'rebonds', 'passes', 't3_reussis', 'evaluation'],
    'seuil': 'moyenne de la saison dans la compétition ramenée au demi-point x,5 ; aucune ligne joueur en Europe',
    'matchs_saison_min': 10,
    'presence_min': [4, 5],
    'minutes_fenetre': 10, 'minutes_moyenne_min': 18.0, 'minutes_ecart_type_max': 6.0,
    'ecart_relatif_min': 0.25,
    'ecart_min': {'points': 1.5, 'rebonds': 1.0, 'passes': 1.0, 't3_reussis': 0.5, 'evaluation': 2.0},
    'historique': 'plus : saison > 50 % et 10 derniers >= 50 % ; moins : saison < 50 % et 10 derniers <= 50 %',
    'document_frais_h': 3, 'avant_debut_min': 270,
    'montres': 8, 'montres_par_joueur': 2,
    'jugement_jours_max': 12, 'conclusion_min': 30,
}
STATS = tuple(REGLE['stats'])
LIBELLES = {'points': 'points', 'rebonds': 'rebonds', 'passes': 'passes', 't3_reussis': 'tirs à 3 pts',
            'evaluation': 'évaluation (PIR)'}
LIBELLES_PROFIL = {'rapide': 'rythme rapide', 'lent': 'rythme lent', 'trois': 'concède à 3 points',
                   'deux': 'solide à 2 points', 'rebonds': 'laisse des rebonds'}
FEUILLE_MIN = 10
ABSENTS_MAX = 6


def empreinte(regle=None):
    return hashlib.sha256(json.dumps(regle or REGLE, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


# ------------------------------------------------------------------------------------------------ outils
_dt, fr, valeur, wilson, serie = RN._dt, RN.fr, RN.valeur, RN.wilson, RN.serie


def _moy(vals):
    return round(sum(vals) / len(vals), 2) if vals else None


def jour_paris(d):
    return d.astimezone(PO.PARIS).date()


def historique_doc(doc):
    """{id du joueur « E:… »: [(jour, adversaire, lieu « D »/« E », 18 valeurs)]} du plus récent au plus ancien — les
    « jeux » de la saison dans la compétition (40 au plus), seulement les matchs où il a joué."""
    out = {}
    for pid, j in (doc.get('joueurs') or {}).items():
        L = []
        for x in j.get('jeux') or []:
            v = list(x[3:])
            if (valeur(v, 'minutes') or 0) > 0:
                L.append((str(x[0]), str(x[1]), str(x[2]), v))
        out[pid] = L
    return out


def minutes_stables(H, joueur, regle=REGLE):
    """Règle 5 (Europe) : 10 matchs cette saison dans la compétition, au moins 4 des 5 dernières feuilles de son équipe,
    pas incertain, minutes régulières sur les 10 derniers matchs."""
    if len(H) < regle['matchs_saison_min'] or joueur.get('incertain'):
        return False
    pr = joueur.get('presence') or []
    if len(pr) != 2 or not _nombre_ok(pr[0]) or pr[0] < regle['presence_min'][0]:
        return False
    mi = [valeur(v, 'minutes') for _, _, _, v in H[:regle['minutes_fenetre']]]
    if len(mi) < regle['minutes_fenetre'] or any(x is None for x in mi):
        return False
    moy = sum(mi) / len(mi)
    et = math.sqrt(sum((x - moy) ** 2 for x in mi) / len(mi))
    return moy >= regle['minutes_moyenne_min'] and et <= regle['minutes_ecart_type_max']


def _nombre_ok(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def projection_de(joueur, stat):
    """(valeur centrale, bas 80, haut 80) de l'algo, ou None (pas de projection, ou moyenne de la saison affichée)."""
    x = (joueur.get('s') or {}).get(stat)
    if not (isinstance(x, (list, tuple)) and len(x) >= 4 and all(RN._nombre(v) for v in x[:4]) and x[3] == 1):
        return None
    return float(x[0]), float(x[1]), float(x[2])


# ------------------------------------------------------------------------------------------------ contexte (fiche)
def face_long(fiche, pid, adv, stat):
    """Face-à-face sur tout l'historique (fiche 1067) : (valeurs du plus récent au plus ancien, saison du plus ancien),
    ou None si la fiche n'a rien pour ce joueur et cet adversaire."""
    st = list((fiche or {}).get('st') or [])
    a = ((((fiche or {}).get('j') or {}).get(pid) or {}).get('a') or {}).get(adv) or {}
    if stat not in st or not a.get('fl'):
        return None
    i = st.index(stat)
    vals = [float(x[i]) for x in a['fl'] if isinstance(x, (list, tuple)) and i < len(x) and RN._nombre(x[i])]
    return vals, a.get('fd')


def profil_adversaire(fiche, comp, adv, pid, stat, seuil):
    """Profil de l'adversaire (fiche 1067 : libellés et mesures rang / équipes) et la série du joueur contre les équipes
    qui partagent au moins un de ces profils (lignes « pr » de la fiche). None si la fiche n'a pas l'équipe."""
    e = ((fiche or {}).get('eq') or {}).get(f'{comp}:{adv}')
    if not isinstance(e, dict):
        return None
    out = {'profils': [LIBELLES_PROFIL.get(p, p) for p in e.get('p') or []], 'mesures': e.get('m') or {}}
    st = list((fiche or {}).get('st') or [])
    pr = ((((fiche or {}).get('j') or {}).get(pid) or {}).get('a') or {}).get(adv, {}).get('pr') or []
    if stat in st and pr:
        i = st.index(stat) + 1
        vals = [float(x[i]) for x in pr if isinstance(x, (list, tuple)) and i < len(x) and RN._nombre(x[i])]
        if vals:
            out['serie'] = serie(vals, seuil)
    return out


# ------------------------------------------------------------------------------------------------ détection
def examiner(doc, m, H, fiche=None, lignes=None, regle=REGLE):
    """Les cas d'UN match à venir : (examinés, retenus). Un cas examiné = joueur à l'échantillon suffisant × statistique
    projetée par l'algo, avec son seuil ; un retenu = un signal complet (règles 6 et 7), non classé."""
    examines, retenus = [], []
    comp = m.get('comp')
    J = m.get('joueurs') or {}
    absents = {c: [j.get('nom') for j in J.get(c) or [] if j.get('incertain') and j.get('nom')][:ABSENTS_MAX] for c in ('dom', 'ext')}
    for camp, autre in (('dom', 'ext'), ('ext', 'dom')):
        adv = (m.get(autre) or {}).get('code')
        lieu = 'D' if camp == 'dom' else 'E'
        for j in J.get(camp) or []:
            pid = j.get('id')
            h = H.get(pid) or []
            if not pid or not j.get('nom') or not minutes_stables(h, j, regle):
                continue
            for stat in STATS:
                pr = projection_de(j, stat)
                vals = [valeur(v, stat) for _, _, _, v in h]
                if pr is None or any(x is None for x in vals):
                    continue
                proj, bas, haut = pr
                moyenne = sum(vals) / len(vals)
                ligne = ((lignes or {}).get(pid) or {}).get(stat)          # crochet (vide en Europe)
                seuil, source = RN.seuil_de(moyenne, ligne)
                examines.append([pid, stat, seuil])
                ecart = proj - seuil
                sens = 'plus' if ecart > 0 else 'moins'
                marge = (proj - bas) if sens == 'plus' else (haut - proj)
                if ecart == 0 or marge <= 0:
                    continue
                rel = abs(ecart) / marge
                S, D10 = serie(vals, seuil), serie(vals[:10], seuil)
                ts, t10 = S[0] / S[1], D10[0] / D10[1]
                accord = (ts > 0.5 and t10 >= 0.5) if sens == 'plus' else (ts < 0.5 and t10 <= 0.5)
                if rel < regle['ecart_relatif_min'] or abs(ecart) < regle['ecart_min'][stat] or not accord:
                    continue
                ctx = {'saison': S, 'moy_saison': round(moyenne, 2),
                       'd5': serie(vals[:5], seuil), 'moy5': _moy(vals[:5]),
                       'd10': D10, 'moy10': _moy(vals[:10])}
                fl = face_long(fiche, pid, adv, stat)
                if fl:
                    ctx['face'] = {'serie': serie(fl[0], seuil), 'moyenne': _moy(fl[0]), 'depuis': fl[1], 'source': 'historique'}
                else:
                    f6 = [x for x in (valeur(r[2:], stat) for r in j.get('h2h') or []) if x is not None]
                    ctx['face'] = {'serie': serie(f6, seuil), 'moyenne': _moy(f6), 'depuis': None, 'source': 'document'}
                p = profil_adversaire(fiche, comp, adv, pid, stat, seuil)
                if p:
                    ctx['profil'] = p
                memes = [x for (_, _, l_, _), x in zip(h, vals) if l_ == lieu]
                ctx['lieu'] = {'ici': 'domicile' if lieu == 'D' else 'extérieur', 'serie': serie(memes, seuil), 'moyenne': _moy(memes)}
                ctx['absents'] = {'equipe': absents[camp], 'adversaire': absents[autre]}
                Q = ((doc.get('questions_comp') or {}).get(comp) or {}).get(stat)
                pc = RN.p_au_moins(Q, proj, math.floor(seuil) + 1) if isinstance(Q, dict) else None
                if pc is not None:
                    ctx['au_dessus_pct'] = round(100 * pc, 1)
                retenus.append({
                    'type': 'signal', 'id': f"{m['id']}|{pid}|{stat}", 'comp': comp, 'jour': m.get('date'), 'match': m['id'],
                    'debut': m.get('debut'), 'joueur': pid, 'nom': j['nom'], 'equipe': (m.get(camp) or {}).get('code'),
                    'adversaire': adv, 'lieu': ctx['lieu']['ici'], 'stat': stat, 'seuil': seuil, 'source_seuil': source,
                    'ligne': float(ligne) if source == 'ligne' else None, 'moyenne': round(moyenne, 2),
                    'matchs': len(vals), 'projection': proj, 'bas80': bas, 'haut80': haut, 'sens': sens,
                    'ecart': round(ecart, 2), 'ecart_relatif': round(rel, 3), 'contexte': ctx})
    return examines, retenus


def classer(R, regle=REGLE):
    return RN.classer(R, regle)


def a_examiner(doc, maintenant, deja, regle=REGLE):
    """Règle 1 : les matchs européens à venir à examiner à ce passage (jamais un match déjà au journal)."""
    g = _dt(doc.get('genere_le'))
    if g is None or not dt.timedelta(minutes=-5) <= maintenant - g <= dt.timedelta(hours=regle['document_frais_h']):
        return []
    out = []
    for m in doc.get('matchs') or []:
        d = _dt(m.get('debut'))
        if m.get('comp') not in COMPS or m.get('statut') != 'a_venir' or not m.get('id') or m['id'] in deja or d is None or d <= maintenant:
            continue
        if d - maintenant <= dt.timedelta(minutes=regle['avant_debut_min']):
            out.append(m)
    return sorted(out, key=lambda m: (m['debut'], m['id']))


# ------------------------------------------------------------------------------------------------ jugement
def reels(doc):
    out = {}
    for m in doc.get('matchs') or []:
        if m.get('statut') != 'termine' or m.get('comp') not in COMPS:
            continue
        F = {j['id']: j['r'] for c in ('dom', 'ext') for j in (m.get('joueurs') or {}).get(c) or [] if j.get('id') and j.get('r')}
        if len(F) >= FEUILLE_MIN:
            out[m['id']] = F
    return out


def juger(lignes, doc, maintenant, regle=REGLE):
    """Les lignes de jugement à AJOUTER (signaux et témoins pas encore jugés dont le match est terminé, ou trop vieux)."""
    R = reels(doc)
    faits = {l['id'] for l in lignes if l.get('type') in ('jugement', 'temoin_juge')}
    quand = maintenant.isoformat(timespec='seconds')
    out = []
    for l in lignes:
        if l.get('id') in faits or l.get('type') not in ('signal', 'temoin'):
            continue
        F = R.get(l.get('match'))
        try:
            vieux = (jour_paris(maintenant) - dt.date.fromisoformat(str(l.get('jour')))).days > regle['jugement_jours_max']
        except ValueError:
            vieux = False
        if l['type'] == 'signal':
            if F is not None:
                v = F.get(l['joueur']) or []
                x = valeur(v, l['stat']) if (valeur(v, 'minutes') or 0) > 0 else None
                out.append({'type': 'jugement', 'id': l['id'], 'juge_le': quand, 'reel': x,
                            'issue': 'ecarte' if x is None else RN.issue_de(l['sens'], l['seuil'], x),
                            **({'raison': "n'a pas joué"} if x is None else {})})
            elif vieux:
                out.append({'type': 'jugement', 'id': l['id'], 'juge_le': quand, 'reel': None, 'issue': 'ecarte',
                            'raison': 'match introuvable'})
        else:
            if F is not None:
                n = {}
                for pid, stat, seuil in l.get('cas') or []:
                    v = F.get(pid) or []
                    x = valeur(v, stat) if (valeur(v, 'minutes') or 0) > 0 else None
                    if x is not None:
                        c = n.setdefault(stat, [0, 0, 0])
                        c[0 if x > seuil else 1 if x < seuil else 2] += 1
                out.append({'type': 'temoin_juge', 'id': l['id'], 'juge_le': quand, 'n': n})
            elif vieux:
                out.append({'type': 'temoin_juge', 'id': l['id'], 'juge_le': quand, 'n': {}, 'raison': 'match introuvable'})
    return out


# ------------------------------------------------------------------------------------------------ bilan
def bilan(lignes, stats=STATS, regle=REGLE, type_signal='signal'):
    """{figes, juges, ecartes, egaux, en_attente, cases: [{sens, stat (ou « toutes »), montres, n, reussis, taux, ic,
    temoin, temoin_n, verdict}]} — la règle 12, pour un journal européen (ou NBA : type_signal='repere')."""
    J = {l['id']: l for l in lignes if l.get('type') == 'jugement'}
    T = {}
    for l in lignes:
        if l.get('type') == 'temoin_juge':
            for s, c in (l.get('n') or {}).items():
                t = T.setdefault(s, [0, 0, 0])
                for i in range(3):
                    t[i] += c[i]
    T['toutes'] = [sum(t[i] for t in T.values()) for i in range(3)]
    R = [l for l in lignes if l.get('type') == type_signal]
    out = {'figes': len(R), 'juges': 0, 'ecartes': 0, 'egaux': 0, 'en_attente': 0, 'cases': []}
    acc = {}
    for r in R:
        j = J.get(r['id'])
        if not j:
            out['en_attente'] += 1
            continue
        if j['issue'] in ('ecarte', 'egal'):
            out['ecartes' if j['issue'] == 'ecarte' else 'egaux'] += 1
            continue
        out['juges'] += 1
        for cle in ((r['sens'], 'toutes', False), (r['sens'], r['stat'], False)) + (((r['sens'], 'toutes', True),) if r.get('montre') else ()):
            a = acc.setdefault(cle, [0, 0])
            a[0] += int(j['issue'] == 'reussi')
            a[1] += 1
    ordre = ['toutes'] + list(stats)
    rang = lambda s: ordre.index(s) if s in ordre else len(ordre)   # noqa: E731
    for (sens, stat, montres), (k, n) in sorted(acc.items(), key=lambda x: (x[0][0] != 'plus', x[0][2], rang(x[0][1]))):
        t = T.get(stat) or [0, 0, 0]
        nt = t[0] + t[1]
        tt = (t[0] if sens == 'plus' else t[1]) / nt if nt else None
        bas, haut = wilson(k, n)
        out['cases'].append({'sens': sens, 'stat': stat, 'montres': montres, 'n': n, 'reussis': k,
                             'taux': round(100 * k / n, 1), 'ic': [round(100 * bas, 1), round(100 * haut, 1)],
                             'temoin': None if tt is None else round(100 * tt, 1), 'temoin_n': nt,
                             'verdict': RN.verdict(k, n, tt, nt, regle)})
    return out


# ------------------------------------------------------------------------------------------------ textes
def _s(x):
    return f'{x[0]}/{x[1]}' if x and x[1] else '—'


def _RC():
    """1083 : les phrases et le bilan par type de seuil (basket/radar_clarte.py)."""
    import radar_clarte
    return radar_clarte


def ligne_signal(r):
    """1083 (19/12/2026, Lucas : « chaque repère doit dire en une ligne, en tête, ce qu'il signifie ») : tête, type de
    seuil, analyse, ce qui va contre, séries dans le sens du signal, nombres."""
    return _RC().bloc_texte(r, suffixe=NOMS_COMP.get(r.get('comp'), ''))


def ligne_signal_1076(r):
    """Un signal en quelques lignes (Telegram privé) — l'écriture d'avant 1083, gardée pour mémoire."""
    c = r['contexte']
    fleche = '▲' if r['sens'] == 'plus' else '▼'
    mot = 'au-dessus' if r['sens'] == 'plus' else 'en dessous'
    t = (f"{fleche} {r['nom']} ({r['equipe']} – {r['adversaire']}, {NOMS_COMP.get(r.get('comp'), '')}, {r.get('lieu', '')}) · "
         f"{LIBELLES[r['stat']]}\n"
         f"   projection {fr(r['projection'])} · seuil {fr(r['seuil'])} (moyenne {fr(r['moyenne'])}) · {mot} de "
         f"{fr(abs(r['ecart']))} (écart relatif {fr(r['ecart_relatif'], 2)}) · fourchette {fr(r['bas80'])}–{fr(r['haut80'])}\n"
         f"   au-dessus du seuil : saison {_s(c['saison'])} · 5 derniers {_s(c['d5'])} · 10 derniers {_s(c['d10'])}")
    f = c.get('face') or {}
    if f.get('serie') and f['serie'][1]:
        t += f" · face à l'adversaire {_s(f['serie'])}" + (f" (depuis {f['depuis']})" if f.get('depuis') else '')
    li = c.get('lieu') or {}
    if li.get('serie') and li['serie'][1]:
        t += f" · à {'domicile' if li['ici'] == 'domicile' else 'l’extérieur'} {_s(li['serie'])}"
    p = c.get('profil') or {}
    if p.get('profils'):
        t += f"\n   adversaire : {', '.join(p['profils'])}" + (f" · contre ce profil {_s(p['serie'])}" if p.get('serie') else '')
    ab = c.get('absents') or {}
    if ab.get('equipe') or ab.get('adversaire'):
        t += (f"\n   absents récents : {', '.join(ab.get('equipe') or []) or 'aucun'} / adversaire : "
              f"{', '.join(ab.get('adversaire') or []) or 'aucun'}")
    return t


def lignes_bilan(B):
    out = []
    for c in B['cases']:
        qui = ('mis en avant' if c['montres'] else 'tous') if c['stat'] == 'toutes' else LIBELLES.get(c['stat'], c['stat'])
        tem = '—' if c['temoin'] is None else f"{fr(c['temoin'], 0)} % (n = {c['temoin_n']})"
        out.append(f"{'▲ plus' if c['sens'] == 'plus' else '▼ moins'} · {qui} : {c['reussis']}/{c['n']} "
                   f"({fr(c['taux'], 0)} %, intervalle {fr(c['ic'][0], 0)}–{fr(c['ic'][1], 0)} %) · témoin {tem} · {c['verdict']}")
    return out


def message(nouveaux, n_examines, n_matchs, juges, B, maintenant, BS=None):
    """Le message du Telegram privé : les signaux (1083 : section « moyenne », 5 au plus et « + N autres »), les
    jugements depuis le dernier passage, le bilan par type de seuil."""
    RC = _RC()
    L = [f"🎯 Radar joueurs Europe · {maintenant.astimezone(PO.PARIS).strftime('%d/%m %H:%M')}",
         f"{n_matchs} match(s) examiné(s) (EuroLeague, EuroCup), {n_examines} cas, {len(nouveaux)} signal(aux) retenu(s). "
         "Information seulement : classés par écart entre la projection de l'algo et le seuil, les séries ne sont que du contexte.", '']
    L += RC.sections_telegram(nouveaux, None, europe=True, mots=('signal', 'signaux'), rendu=ligne_signal) or \
        ['Aucun signal retenu à ce passage.', '']
    if juges:
        ok = sum(1 for _, j in juges if j['issue'] == 'reussi')
        ko = sum(1 for _, j in juges if j['issue'] == 'manque')
        L.append(f"Jugés depuis le dernier passage : {ok} dans le sens du signal, {ko} contre, {len(juges) - ok - ko} écarté(s) ou égal(aux).")
        for r, j in [x for x in juges if x[0].get('montre')][:12]:
            signe = {'reussi': '✅', 'manque': '❌'}.get(j['issue'], '➖')
            reel = '—' if j.get('reel') is None else fr(j['reel'])
            L.append(f"{signe} {r['nom']} · {LIBELLES[r['stat']]} {'▲' if r['sens'] == 'plus' else '▼'} {fr(r['seuil'])} → {reel}")
        L.append('')
    L.append(f"Bilan : {B['figes']} figés, {B['juges']} jugés, {B['ecartes']} écartés, {B['en_attente']} en attente.")
    if BS is not None:                                        # 1083 : par type de seuil (Europe : moyenne seulement)
        L += RC.lignes_bilan_seuil(BS, europe=True, mots=('signal', 'signaux'))
    else:
        L += lignes_bilan(B) or [f"Rien n'est conclu avant {REGLE['conclusion_min']} cas."]
    L.append("Le témoin = tous les cas examinés, retenus ou non (taux de base du même sens). "
             f"Rien n'est conclu avant {REGLE['conclusion_min']} cas.")
    return '\n'.join(L).strip()


def mots_interdits(texte, noms=()):
    return RN.mots_interdits(texte, noms)


# ------------------------------------------------------------------------------------------------ coffre
Dossier = RN.Dossier


def cle_journal(jour):
    return f'{PREFIXE_JOURNAL}{str(jour)[:7]}.jsonl'


def lire_journal(cf, prefixe=PREFIXE_JOURNAL):
    """({clé: (lignes, etag)}, toutes les lignes). Un fichier illisible arrête tout (jamais écrasé)."""
    F, tout = {}, []
    for cle, _ in sorted(cf.list(prefixe)):
        if not cle.endswith('.jsonl'):
            continue
        g = cf.get_with_etag(cle)
        if not g:
            continue
        try:
            L = [json.loads(x) for x in g[0].decode('utf-8').splitlines() if x.strip()]
        except ValueError:
            raise SystemExit('::error::radar joueurs Europe : journal du coffre illisible — rien écrit (jamais écrasé)')
        F[cle] = (L, g[1])
        tout += L
    return F, tout


def ajouter_au_journal(cf, F, ajouts):
    """Ajoute des lignes À LA FIN des fichiers du mois (les lignes existantes restent octet pour octet) ; n'écrit que si
    le coffre n'a pas bougé depuis la lecture."""
    for cle, L in ajouts.items():
        if not L:
            continue
        anciennes, etag = F.get(cle, ([], None))
        g = cf.get_with_etag(cle)
        if (g[1] if g else None) != etag:
            raise SystemExit('::error::radar joueurs Europe : journal du coffre modifié pendant le passage — rien écrit')
        avant = g[0] if g else b''
        if avant and not avant.endswith(b'\n'):
            avant += b'\n'
        data = avant + ''.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) + '\n' for x in L).encode('utf-8')
        if etag:
            cf.put(cle, data, if_match=etag, content_type='application/x-ndjson; charset=utf-8')
        else:
            cf.put(cle, data, create_only=True, content_type='application/x-ndjson; charset=utf-8')
        F[cle] = (anciennes + L, None)


def _json(cf, cle):
    try:
        d = json.loads(cf.get(cle) or b'{}')
        return d if isinstance(d, dict) else {}
    except (ValueError, TypeError):
        return {}


# ------------------------------------------------------------------------------------------------ passage
def passage(cf, maintenant=None, envoyer=None, journal=print):
    """Un passage : juge ce qui peut l'être, examine les matchs prêts, fige, écrit le bilan, envoie le message. Rend
    'attente', 'rien', 'juge', 'envoye', 'retenu' (mot interdit) ou 'echec' (envoi impossible). `journal` ne reçoit que
    des NOMBRES (journal public)."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    doc = _json(cf, CLE_DOC)
    if not doc.get('matchs'):
        journal('radar joueurs Europe : prévisions européennes absentes du coffre, rien fait')
        return 'attente'
    F, lignes = lire_journal(cf)
    quand = maintenant.isoformat(timespec='seconds')
    ajouts = {}
    par_id = {l['id']: l for l in lignes if l.get('type') in ('signal', 'temoin')}
    J = juger(lignes, doc, maintenant)
    for j in J:
        ajouts.setdefault(cle_journal(par_id[j['id']].get('jour')), []).append(j)
    deja = {l.get('match') for l in lignes if l.get('type') == 'temoin'}
    prets = a_examiner(doc, maintenant, deja)
    nouveaux, n_examines = [], 0
    if prets:
        H = historique_doc(doc)
        fiche = _json(cf, CLE_FICHE)
        E = empreinte()
        tous = []
        for m in prets:
            ex, ret = examiner(doc, m, H, fiche)
            n_examines += len(ex)
            for r in ret:                                     # 1083 : les données de l'analyse, notées à la détection
                try:
                    r['analyse'] = _RC().donnees_analyse(doc, m, r, m.get('comp'), fiche, H)
                except Exception:  # noqa: BLE001 — une analyse impossible ne retient jamais un signal
                    r['analyse'] = {}
            tous += ret
            ajouts.setdefault(cle_journal(m.get('date')), []).append(
                {'type': 'temoin', 'id': f"temoin|{m['id']}", 'fige_le': quand, 'jour': m.get('date'), 'match': m['id'],
                 'comp': m.get('comp'), 'cas': ex})
        for r in classer(tous):
            if r['id'] in par_id:
                continue
            r.update(fige_le=quand, regle=E, paquet=PAQUET)
            nouveaux.append(r)
            ajouts.setdefault(cle_journal(r.get('jour')), []).append(r)
    if not ajouts:
        journal('radar joueurs Europe : aucun match prêt, rien à juger')
        return 'rien'
    ajouter_au_journal(cf, F, ajouts)
    lignes = lignes + [x for L in ajouts.values() for x in L]
    B = bilan(lignes)
    BS = _RC().bilan_par_seuil(lignes, 'signal', sans_type='moyenne')     # 1083 : par type de seuil (moyenne seulement)
    cf.put(CLE_BILAN, json.dumps({'maj': quand, 'paquet': PAQUET, 'regle': REGLE, 'empreinte': empreinte(), 'bilan': B,
                                  'bilan_par_seuil': BS},
                                 ensure_ascii=False).encode('utf-8'), content_type='application/json; charset=utf-8')
    n_j = sum(1 for j in J if j['type'] == 'jugement')
    bref = (f"radar joueurs Europe : {len(prets)} match(s) examiné(s), {n_examines} cas, {len(nouveaux)} signal(aux) figé(s), "
            f"{n_j} jugé(s) ; journal {B['figes']} figés, {B['juges']} jugés")
    if not prets:
        journal(bref)
        return 'juge'
    avant = max((l['fige_le'] for l in lignes if l.get('type') == 'temoin' and str(l.get('fige_le') or '') < quand), default=None)
    juges = [(par_id[j['id']], j) for j in lignes
             if j.get('type') == 'jugement' and j['id'] in par_id and avant is not None and str(j.get('juge_le')) > avant]
    texte = message(nouveaux, n_examines, len(prets), juges, B, maintenant, BS)
    noms = [r['nom'] for r, _ in juges] + _RC().noms_cites(nouveaux)
    noms += [n for r in nouveaux for c in ('equipe', 'adversaire') for n in ((r['contexte'].get('absents') or {}).get(c) or [])]
    if mots_interdits(texte, noms):
        journal('::warning::radar joueurs Europe : message retenu (mot interdit dans le texte)')
        journal(bref)
        return 'retenu'
    if envoyer is not None and not envoyer(texte):
        journal('::warning::radar joueurs Europe : envoi Telegram impossible (les signaux sont figés, voir la rubrique privée)')
        journal(bref)
        return 'echec'
    journal(bref)
    return 'envoye'


def main(argv):
    args = argv[1:]
    cf = Dossier(args[args.index('--local') + 1]) if '--local' in args else PO._coffre()
    if cf is None:
        print('::warning::radar joueurs Europe : coffre R2 indisponible, rien fait')
        return 0
    try:
        passage(cf, envoyer=None if '--sans-telegram' in args else PO.envoyer_telegram)
    except SystemExit as x:
        print(x)
        return 1
    except Exception as x:  # noqa: BLE001 — journal public : le type de l'erreur seulement, jamais son texte
        print(f'::warning::radar joueurs Europe : erreur {type(x).__name__}, rien envoyé')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
