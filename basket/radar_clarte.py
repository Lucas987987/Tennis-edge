#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/radar_clarte.py — paquet 1083 (19/12/2026, Lucas : « chaque repère doit dire en une ligne, en tête, ce qu'il
signifie » ; « une analyse plus précise » ; « les repères dont le seuil est la moyenne de la saison font perdre en
fiabilité »). LES PHRASES ET LE BILAN PAR TYPE DE SEUIL des radars PRIVÉS des repères joueurs :
  - NBA    : basket/nba/radar_reperes_nba.py (paquet 1043, règle 8948191fa58b) ;
  - Europe : basket/radar_reperes_europe.py (paquet 1076, règle 9dcf63e4b5f7) ;
  - la page de l'administrateur basket/radar_joueurs.py (/lab/radar_joueurs.html) et les messages Telegram privés.

CE MODULE NE DÉTECTE RIEN ET NE CHANGE AUCUNE RÈGLE : les règles figées et leurs empreintes restent les mêmes, aucune
ligne déjà au journal n'est touchée. Il écrit des PHRASES à partir de ce que les radars ont déjà (jamais une donnée
inventée, jamais un conseil), et il sépare le bilan selon le type de seuil. 100 % PRIVÉ, comme les radars.

1. LIGNE DE TÊTE (une ligne, en tête de chaque repère) :
     « ▼ Peyton Watson : moins de 2,5 passes · l'algo attend 1,2 passe (fourchette 0–3) »
   unité au singulier sous 2 (« 1,2 passe », « 0,5 tir à 3 points réussi »), au pluriel à partir de 2 ; juste après,
   le type de seuil : « seuil = vraie ligne » ou « seuil = moyenne de la saison (pas de ligne) ».
   SÉRIES DANS LE SENS DU REPÈRE : pour un repère « moins », combien de fois il est resté SOUS le seuil ; pour un
   « plus », combien de fois il l'a dépassé : « sous 2,5 : 4 des 5 derniers · 7 des 10 derniers · 14 des 23 cette
   saison ». Seuil entier (une vraie ligne peut l'être) : « pas au-dessus de 3 » (l'égalité compte avec « moins »).

2. ANALYSE (2 à 3 phrases sous la ligne de tête, puis « Contre le repère : … ») — seulement avec ce qui existe :
     a) rôle : minutes attendues par l'algo (« s.minutes » du document, quand elles viennent de l'algo) contre sa
        moyenne sur ses 5 derniers matchs (écart d'au moins 2 minutes : rôle en hausse / en baisse ; sinon stable) ;
        rendement par 36 minutes attendu (projection / minutes attendues) contre celui de ses 10 derniers matchs ;
        d'où vient l'écart (temps de jeu, rendement par minute, ou les deux) ;
     b) adversaire : rang de sa défense pour CETTE statistique contre le groupe de poste du joueur (basket/
        defense_postes.py, paquet 935 ; 1er = concède le moins), rythme (fiche, paquet 1067 : rang sur les équipes de
        la compétition, 1er = le plus rapide ; tiers du haut « joue vite », du bas « joue lentement ») et les profils qui
        touchent la statistique (« concède à 3 points » pour les tirs à 3 points, « laisse des rebonds » pour les
        rebonds, « solide à 2 points » pour les points) ; domicile / extérieur et sa série au même lieu ;
        absents annoncés des deux équipes (rapport officiel lu par les prévisions ; NBA : aussi ceux que le worker a lus
        ensuite, paquet 1081 — dits « pas dans la projection ») ;
     c) cohérence des séries (5, 10, 20 derniers matchs, saison) et CE QUI VA CONTRE : toute série où il est allé
        moins d'une fois sur deux dans le sens du repère (face à l'adversaire, au même lieu, contre les défenses du même
        tiers, 5 ou 20 derniers), une défense ou un rythme dans l'autre sens, un rôle dans l'autre sens, une table
        calibrée sous 50 % dans le sens du repère, le joueur lui-même annoncé absent ou incertain après la projection.
   Ces données sont notées À LA DÉTECTION dans le repère (clé « analyse », en plus : rien n'est retiré ni changé, la
   règle et son empreinte ne bougent pas) ; pour un repère figé avant 1083, elles sont relues dans le document (matchs
   d'avant la date du repère seulement), et ce qui manque n'est pas affiché.

3. BILAN PAR TYPE DE SEUIL — « vraie ligne » et « moyenne de la saison » séparés partout (page, Telegram, NBA et
   Europe ; l'Europe n'a que des moyennes) : n jugés, réussis, intervalle de Wilson à 95 %, témoin du même type de
   seuil, et RIEN n'est conclu avant 30 cas (ni avant un témoin de 30 cas) dans le groupe. Témoin d'un groupe tous
   sens confondus = moyenne des taux du témoin par sens, pondérée par le nombre de repères jugés de chaque sens.
   TÉMOIN PAR TYPE : depuis 1083, la ligne « témoin » d'un match note en plus « cas_ligne » (les cas examinés dont le
   seuil est une vraie ligne) et son jugement « n_ligne » (mêmes comptes, pour ces cas seulement) ; les comptes
   « n » d'avant restent identiques. Témoins NBA figés avant 1083 : type non noté → comptés dans le témoin global
   d'avant, pas dans les témoins par type (le nombre est dit). Europe : aucune vraie ligne, tout est « moyenne ».
   La CLV n'existe que pour les vraies lignes : un repère sur moyenne ne peut pas être validé par la CLV.

4. RÈGLE DE BASCULE PRÉ-ENREGISTRÉE (19/12/2026, PROPOSÉE, DÉSACTIVÉE : Lucas décide)
   ===================================================================================
   Quand, dans le bilan NBA par type de seuil, CHAQUE groupe (vraie ligne, moyenne) compte au moins 30 repères jugés
   et un témoin d'au moins 30 cas, et que
     - le groupe « vraie ligne » est AU-DESSUS de son témoin (borne basse de Wilson > témoin du groupe),
     - alors que le groupe « moyenne » NE l'est PAS (borne basse de Wilson ≤ témoin du groupe),
   la section « Seuil = moyenne » est RETIRÉE DU MESSAGE TELEGRAM NBA (une ligne dit combien de repères restent sur la
   page de l'admin). Rien d'autre ne change : les repères sur moyenne restent détectés, figés, jugés, sur la page, et
   le témoin continue. Évaluée à chaque passage sur tout le journal. Sans objet en Europe (aucune vraie ligne).
   EXÉCUTABLE MAIS DÉSACTIVÉE : elle n'agit que si la variable d'environnement RADAR_BASCULE_MOYENNE vaut « on »
   (par défaut « off » ; dans GitHub : variable de dépôt RADAR_BASCULE_MOYENNE). Même désactivée, son état (non
   évaluable / condition remplie / non remplie) est affiché. Son empreinte (BASCULE ci-dessous) est montrée.

Aucun appel réseau, aucune écriture : des fonctions pures, appelées par les radars et la page.
"""
import hashlib
import json
import math
import os

PAQUET = 1083
CONCLUSION_MIN = 30
LIMITE_MOYENNE_TELEGRAM = 5           # 1083 : la section « moyenne » du Telegram s'arrête aux 5 premiers
LIMITE_LIGNE_TELEGRAM = 8             # la section « vraie ligne » : les 8 premiers (comme les « montrés » de la règle)
ECART_ROLE_MIN = 2.0                  # minutes : en dessous, le rôle est dit stable
ECART_RENDEMENT = 0.10                # 10 % : en dessous, le rendement par minute est dit semblable

BASCULE = {
    'paquet': 1083, 'date': '2026-12-19',
    'groupes': ['ligne', 'moyenne'], 'min_juges': 30, 'min_temoin': 30,
    'condition': "ligne : borne basse de Wilson > témoin du groupe ; moyenne : borne basse de Wilson <= témoin du groupe",
    'effet': 'section moyenne retirée du message Telegram NBA seulement',
    'variable': 'RADAR_BASCULE_MOYENNE', 'defaut': 'off',
}

# unités (singulier, pluriel) — singulier sous 2 (« 1,2 passe », « 0 passe »), pluriel à partir de 2
UNITES = {
    'points': ('point', 'points'), 'rebonds': ('rebond', 'rebonds'), 'passes': ('passe', 'passes'),
    'pts_reb_pas': ('point + rebond + passe', 'points + rebonds + passes'),
    't3_reussis': ('tir à 3 points réussi', 'tirs à 3 points réussis'),
    'evaluation': ("point d'évaluation (PIR)", "points d'évaluation (PIR)"),
}
# ce que concède une défense (« DET concède peu de passes aux ailiers »)
NOMS_DEFENSE = {'points': 'points', 'rebonds': 'rebonds', 'passes': 'passes', 'pts_reb_pas': 'points + rebonds + passes',
                't3_reussis': 'tirs à 3 points', 'evaluation': "points d'évaluation"}
GROUPES_POSTE = {'exterieurs': 'meneurs et arrières', 'ailiers': 'ailiers', 'interieurs': 'intérieurs'}
STATUTS = {'Out': 'absent', 'Doubtful': 'douteux', 'Questionable': 'incertain', 'Suspension': 'suspendu'}
# profils de la fiche qui touchent une statistique : (profil, sens qu'il soutient, texte)
PROFILS_STAT = {
    't3_reussis': (('trois', 'plus', 'concède beaucoup à 3 points'),),
    'rebonds': (('rebonds', 'plus', 'laisse des rebonds'),),
    'points': (('deux', 'moins', 'est solide à 2 points'),),
    'pts_reb_pas': (('deux', 'moins', 'est solide à 2 points'), ('rebonds', 'plus', 'laisse des rebonds')),
}
PROFILS_NOMS = {'trois': 'concède à 3 points', 'deux': 'solide à 2 points', 'rebonds': 'laisse des rebonds'}
LIBELLES_PROFIL = {'rythme rapide': 'rapide', 'rythme lent': 'lent', 'concède à 3 points': 'trois',
                   'solide à 2 points': 'deux', 'laisse des rebonds': 'rebonds'}


def empreinte_bascule():
    return hashlib.sha256(json.dumps(BASCULE, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


# ------------------------------------------------------------------------------------------------ petits outils
def _nombre(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def fr(x, n=1):
    """12.5 → « 12,5 » ; 12.0 → « 12 » (même écriture que les radars)."""
    t = f'{float(x):.{n}f}'
    if '.' in t:
        t = t.rstrip('0').rstrip('.')
    t = t.replace('.', ',')
    return '0' if t in ('-0', '−0') else t


def signe(x, n=1):
    return ('+' if x > 0 else '−' if x < 0 else '') + fr(abs(x), n)


def wilson(k, n, z=1.96):
    if not n:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    c, e = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - e), min(1.0, c + e)


def rang_txt(r):
    """1 → « 1er », 3 → « 3e »."""
    return f"{int(r)}{'er' if int(r) == 1 else 'e'}"


def unite(stat, x):
    s, p = UNITES.get(stat, (stat, stat))
    return s if _nombre(x) and abs(float(x)) < 2 else p


def est_ligne(r):
    return r.get('source_seuil') == 'ligne'


def _entier(x):
    return _nombre(x) and float(x) == math.floor(float(x))


# ------------------------------------------------------------------------------------------------ 1. ligne de tête
def tete(r, fleche=True):
    """« ▼ Peyton Watson : moins de 2,5 passes · l'algo attend 1,2 passe (fourchette 0–3) »."""
    plus = r['sens'] == 'plus'
    t = (f"{r['nom']} : {'plus' if plus else 'moins'} de {fr(r['seuil'])} {unite(r['stat'], r['seuil'])} · l'algo attend "
         f"{fr(r['projection'])} {unite(r['stat'], r['projection'])}")
    if _nombre(r.get('bas80')) and _nombre(r.get('haut80')):
        t += f" (fourchette {fr(r['bas80'])}–{fr(r['haut80'])})"
    return (('▲ ' if plus else '▼ ') if fleche else '') + t


def type_seuil(r):
    """« seuil = vraie ligne » ou « seuil = moyenne de la saison (pas de ligne) », avec la moyenne."""
    moy = r.get('moyenne')
    if est_ligne(r):
        return 'seuil = vraie ligne' + (f' · moyenne de la saison {fr(moy)}' if _nombre(moy) else '')
    return 'seuil = moyenne de la saison (pas de ligne)' + (f' · moy. {fr(moy)} → seuil {fr(r["seuil"])}' if _nombre(moy) else '')


def mot_seuil(r):
    """« sous 2,5 » (moins), « au-dessus de 18,5 » (plus) ; seuil entier et « moins » : « pas au-dessus de 3 »."""
    s = fr(r['seuil'])
    if r['sens'] == 'plus':
        return f'au-dessus de {s}'
    return f'pas au-dessus de {s}' if _entier(r['seuil']) else f'sous {s}'


def dans_le_sens(x, r):
    """Une série [au-dessus du seuil, matchs] → (fois dans le sens du repère, matchs) ; None si vide."""
    if not (isinstance(x, (list, tuple)) and len(x) >= 2 and _nombre(x[0]) and _nombre(x[1]) and x[1]):
        return None
    k = int(x[0]) if r['sens'] == 'plus' else int(x[1]) - int(x[0])
    return k, int(x[1])


def des(x, r):
    """« 4 des 5 » (dans le sens du repère) ou « — »."""
    d = dans_le_sens(x, r)
    return f'{d[0]} des {d[1]}' if d else '—'


def face_serie(c):
    f = (c or {}).get('face')
    return f.get('serie') if isinstance(f, dict) else f


def series(r, adversaire=None):
    """« sous 2,5 : 4 des 5 derniers · 7 des 10 derniers · 12 des 20 derniers · 14 des 23 cette saison · face à DET 3 des 5 »."""
    c = r.get('contexte') or {}
    B = []
    for cle, lib in (('d5', 'derniers'), ('d10', 'derniers'), ('d20', 'derniers')):
        d = dans_le_sens(c.get(cle), r)
        if d:
            B.append(f'{d[0]} des {d[1]} {lib}')
    d = dans_le_sens(c.get('saison'), r)
    if d:
        B.append(f'{d[0]} des {d[1]} cette saison')
    d = dans_le_sens(face_serie(c), r)
    if d:
        f = c.get('face') if isinstance(c.get('face'), dict) else {}
        B.append(f"face à {adversaire or r.get('adversaire') or 'l’adversaire'} {d[0]} des {d[1]}"
                 + (f" (depuis {f['depuis']})" if f.get('depuis') else ''))
    return f"{mot_seuil(r)} : " + ' · '.join(B) if B else ''


def table_txt(r):
    """« table « au moins 21 » : 74 % » ; pour « moins », la part sous le seuil en plus."""
    p = (r.get('contexte') or {}).get('au_dessus_pct')
    if not _nombre(p):
        return ''
    t = f"table « au moins {int(math.floor(r['seuil']) + 1)} » : {fr(p, 0)} %"
    if r['sens'] != 'plus':
        t += f" ({mot_seuil(r)} : {fr(100 - p, 0)} %)"
    return t


def technique(r):
    """La ligne des nombres : « projection 1,2 · seuil 2,5 · écart −1,3 (relatif 0,72) · n° 1 »."""
    t = f"projection {fr(r['projection'])} · seuil {fr(r['seuil'])} · écart {signe(r['ecart'])}"
    if _nombre(r.get('ecart_relatif')):
        t += f" (relatif {fr(r['ecart_relatif'], 2)})"
    if r.get('rang'):
        t += f" · n° {r['rang']}"
    return t


def lieu_de(r, a=None):
    a = a or r.get('analyse') or {}
    return a.get('lieu') or r.get('lieu') or ((r.get('contexte') or {}).get('lieu') or {}).get('ici')


def match_txt(r, a=None):
    """« CLE (extérieur) face à DET » : l'équipe du joueur d'abord (celle de la feuille du match)."""
    li = lieu_de(r, a)
    return f"{r.get('equipe')}{f' ({li})' if li else ''} face à {r.get('adversaire')}"


# ------------------------------------------------------------------------------------------------ 2. données d'analyse
def _jeux_doc(doc, pid, avant=None):
    """Les matchs de la saison du joueur dans le document (« jeux » : [jour, adversaire, lieu, 18 valeurs]), du plus
    récent au plus ancien, joués (minutes > 0), avant la date `avant` (jamais un match d'après le repère)."""
    out = []
    for x in (((doc or {}).get('joueurs') or {}).get(pid) or {}).get('jeux') or []:
        try:
            if avant and str(x[0]) >= str(avant):
                continue
            v = list(x[3:])
            if float(v[0] or 0) > 0:
                out.append((str(x[0]), str(x[1]), str(x[2]), v))
        except (TypeError, ValueError, IndexError):
            continue
    return out


IX = {'minutes': 0, 'points': 1, 't3_reussis': 4, 'rebonds': 10, 'passes': 11, 'evaluation': 17}


def _val(v, stat):
    try:
        if stat == 'pts_reb_pas':
            return float(v[1]) + float(v[10]) + float(v[11])
        return float(v[IX[stat]])
    except (TypeError, ValueError, IndexError, KeyError):
        return None


def _moy(L):
    return round(sum(L) / len(L), 1) if L else None


def _joueur_du_match(m, pid):
    for camp in ('dom', 'ext'):
        for j in ((m or {}).get('joueurs') or {}).get(camp) or []:
            if j.get('id') == pid:
                return camp, j
    return None, None


def _annonces(L, statut_defaut=''):
    """[[id, nom, statut, …]] ou [nom] → [[nom, statut en français]]."""
    out = []
    for x in L or []:
        if isinstance(x, (list, tuple)) and len(x) >= 2 and x[1]:
            out.append([str(x[1]), STATUTS.get(str(x[2]) if len(x) > 2 else '', statut_defaut or (str(x[2]) if len(x) > 2 else ''))])
        elif isinstance(x, str) and x:
            out.append([x, statut_defaut])
    return out


def defense_generique(doc, comp, pid, adv, stat):
    """Rang de la défense de l'adversaire pour cette statistique contre le groupe de poste du joueur (935), ou None."""
    D = ((doc or {}).get('defense_postes') or {}).get(comp) or {}
    g = (((doc or {}).get('joueurs') or {}).get(pid) or {}).get('poste')
    try:
        moy, rang = D['equipes'][adv][g][stat]
        n = int(D.get('n_equipes') or len(D['equipes']))
        return {'groupe': g, 'moyenne': moy, 'rang': int(rang), 'equipes': n, 'tiers': min(2, (int(rang) - 1) * 3 // n)}
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
        return None


def donnees_analyse(doc, m, r, comp, fiche=None, H=None, surcouche=None):
    """Ce que l'analyse peut dire de CE repère, lu dans ce qui existe déjà (rien d'inventé) — dictionnaire sans les clés
    qui manquent. doc : le document des prévisions ; m : le match (ou None) ; H : historique du radar {pid: [(…, 18
    valeurs)]} (NBA : peut être toute la saison) ; fiche : la fiche (profils, rythme) ; surcouche : les absents lus par
    le worker pour ce match (NBA, 1081 : {absents: {dom, ext}, incertains: {dom, ext}})."""
    a = {}
    pid, stat, jour = r.get('joueur'), r.get('stat'), r.get('jour')
    camp, j = _joueur_du_match(m, pid)
    # a) rôle : minutes attendues (seulement quand elles viennent de l'algo) et minutes récentes
    mi = ((j or {}).get('s') or {}).get('minutes')
    if isinstance(mi, (list, tuple)) and len(mi) >= 4 and _nombre(mi[0]) and mi[3] == 1 and mi[0] > 0:
        a['min_proj'] = round(float(mi[0]), 1)
    hist = [x[-1] for x in (H or {}).get(pid) or [] if not jour or str(x[0]) < str(jour)]
    if not hist:
        hist = [x[3] for x in _jeux_doc(doc, pid, jour)]
    m5 = [_val(v, 'minutes') for v in hist[:5]]
    m10 = [_val(v, 'minutes') for v in hist[:10]]
    s10 = [_val(v, stat) for v in hist[:10]]
    if len(m5) == 5 and all(_nombre(x) for x in m5):
        a['min5'] = _moy(m5)
    if len(m10) >= 5 and all(_nombre(x) for x in m10) and all(_nombre(x) for x in s10) and sum(m10) > 0:
        a['min10'] = _moy(m10)
        a['p36_rec'] = round(36 * sum(s10) / sum(m10), 1)
        a['p36_n'] = len(m10)
    # b) lieu et sa série au même lieu (dans le sens du seuil : comptée « au-dessus »)
    if m and camp:
        a['lieu'] = 'domicile' if camp == 'dom' else 'extérieur'
    elif r.get('lieu') in ('domicile', 'extérieur'):
        a['lieu'] = r['lieu']
    if a.get('lieu') and _nombre(r.get('seuil')):
        L = [_val(v, stat) for _, _, l_, v in _jeux_doc(doc, pid, jour) if l_ == ('D' if a['lieu'] == 'domicile' else 'E')]
        L = [x for x in L if _nombre(x)]
        if L:
            a['lieu_serie'] = [sum(1 for x in L if x > r['seuil']), len(L)]
    # absents annoncés (rapport officiel pris par les prévisions) et, en NBA, ceux lus ensuite par le worker (1081)
    if m and camp:
        autre = 'ext' if camp == 'dom' else 'dom'
        A = {'equipe': _annonces(((m.get('absents') or {}).get(camp))) + _annonces(((m.get('incertains') or {}).get(camp))),
             'adversaire': _annonces(((m.get('absents') or {}).get(autre))) + _annonces(((m.get('incertains') or {}).get(autre)))}
        if not (A['equipe'] or A['adversaire']) and not (m.get('absents') or m.get('incertains')):
            J = m.get('joueurs') or {}                        # Europe : absents des 2 dernières feuilles (« incertain »)
            A = {'equipe': [[x.get('nom'), ''] for x in J.get(camp) or [] if x.get('incertain') and x.get('nom') and x.get('id') != pid][:6],
                 'adversaire': [[x.get('nom'), ''] for x in J.get(autre) or [] if x.get('incertain') and x.get('nom')][:6]}
            if A['equipe'] or A['adversaire']:
                a['absents_source'] = 'feuilles'
        if A['equipe'] or A['adversaire']:
            a['absents'] = A
        if 'avec_absences' in m:
            a['avec_absences'] = bool(m.get('avec_absences'))
        if isinstance(surcouche, dict):
            deja = {x[0] for x in A['equipe'] + A['adversaire']}
            S = {'equipe': [], 'adversaire': []}
            for cle, c in (('equipe', camp), ('adversaire', autre)):
                for x in ((surcouche.get('absents') or {}).get(c) or []) + ((surcouche.get('incertains') or {}).get(c) or []):
                    if isinstance(x, (list, tuple)) and len(x) >= 2:
                        if x[0] == pid:
                            a['lui_annonce'] = STATUTS.get(str(x[2]) if len(x) > 2 else '', 'annoncé')
                        elif x[1] and x[1] not in deja:
                            S[cle].append([str(x[1]), STATUTS.get(str(x[2]) if len(x) > 2 else '', '')])
            if S['equipe'] or S['adversaire']:
                a['absents_apres'] = S
    # adversaire : rythme et profils (fiche), défense par poste (si le radar ne l'a pas déjà dans son contexte)
    adv = r.get('adversaire')
    e = (((fiche or {}).get('eq') or {}).get(f'{comp}:{adv}')) if adv else None
    if isinstance(e, dict):
        ry = (e.get('m') or {}).get('rythme')
        if isinstance(ry, (list, tuple)) and len(ry) >= 3 and all(_nombre(x) for x in ry[:3]):
            a['rythme'] = [ry[0], int(ry[1]), int(ry[2])]
        if e.get('p'):
            a['profils'] = [str(p) for p in e['p']]
    if not (r.get('contexte') or {}).get('defense'):
        d = defense_generique(doc, comp, pid, adv, stat)
        if d:
            a['defense'] = d
    return a


def fallback_analyse(r, doc, comp, fiche=None, surcouche_doc=None):
    """Pour un repère figé avant 1083 (sans clé « analyse ») : relu dans le document (son match s'il y est encore)."""
    m = next((x for x in (doc or {}).get('matchs') or [] if x.get('id') == r.get('match')), None)
    sc = (((surcouche_doc or {}).get('matchs') or {}).get(r.get('match'))) if surcouche_doc else None
    a = donnees_analyse(doc, m, r, comp, fiche, None, sc)
    if m is None or m.get('statut') != 'a_venir':
        a.pop('min_proj', None)          # le match est passé : les minutes du document ne sont plus celles de la détection
    return a


# ------------------------------------------------------------------------------------------------ 2. les phrases
def _phrase(s):
    s = s.strip()
    return (s[0].upper() + s[1:] + ('' if s.endswith('.') else '.')) if s else ''


def _contraire(d, r):
    """Le texte d'une série qui va contre (« au-dessus de 2,5 passes 3 fois sur 5 »)."""
    k, n = d
    contre = n - k
    s = fr(r['seuil'])
    u = unite(r['stat'], r['seuil'])
    if r['sens'] == 'plus':
        return f"{'pas au-dessus de' if _entier(r['seuil']) else 'sous'} {s} {u} {contre} fois sur {n}"
    return f'au-dessus de {s} {u} {contre} fois sur {n}'


def analyse(r, a=None):
    """(phrases, contre) — 2 à 3 phrases qui expliquent le repère, et la liste de ce qui va contre (peut être vide).
    Seulement à partir des données présentes (le repère figé et `a`, ses données d'analyse)."""
    a = a or r.get('analyse') or {}
    c = r.get('contexte') or {}
    plus = r['sens'] == 'plus'
    stat = r['stat']
    adv = r.get('adversaire') or "l'adversaire"
    P, K = [], []
    # a) rôle et rendement par minute
    mp, m5, p36 = a.get('min_proj'), a.get('min5'), a.get('p36_rec')
    if _nombre(mp) and _nombre(m5):
        dm = mp - m5
        role = 'rôle en hausse' if dm >= ECART_ROLE_MIN else 'rôle en baisse' if dm <= -ECART_ROLE_MIN else 'rôle stable'
        t = f"l'algo lui donne {fr(mp, 0)} minutes, contre {fr(m5, 0)} en moyenne sur ses 5 derniers matchs ({role})"
        if _nombre(p36) and mp > 0:
            q = 36 * r['projection'] / mp
            t += f" ; par 36 minutes, la projection fait {fr(q)} {unite(stat, q)} contre {fr(p36)} sur ses {a.get('p36_n', 10)} derniers"
            rend = (q - p36) / p36 if p36 else 0.0
            sens_role = 1 if dm >= ECART_ROLE_MIN else -1 if dm <= -ECART_ROLE_MIN else 0
            sens_rend = 1 if rend >= ECART_RENDEMENT else -1 if rend <= -ECART_RENDEMENT else 0
            voulu = 1 if plus else -1
            if sens_role == voulu and sens_rend == voulu:
                t += ' : temps de jeu et rendement par minute vont dans le même sens'
            elif sens_role == voulu and sens_rend == 0:
                t += " : l'écart vient surtout du temps de jeu"
            elif sens_role == 0 and sens_rend == voulu:
                t += " : l'écart vient du rendement par minute attendu"
            if sens_rend == -voulu:
                K.append(f"rendement par minute attendu {'plus bas' if plus else 'plus haut'} que sur ses derniers matchs")
        P.append(t)
        if (plus and dm <= -ECART_ROLE_MIN) or (not plus and dm >= ECART_ROLE_MIN):
            K.append(f"{'moins' if plus else 'plus'} de minutes attendues que sa moyenne récente")
    elif _nombre(p36) and _nombre(a.get('min10')):
        P.append(f"sur ses {a.get('p36_n', 10)} derniers matchs : {fr(a['min10'], 0)} minutes en moyenne et {fr(p36)} "
                 f"{unite(stat, p36)} par 36 minutes")
    # b) adversaire, lieu, absents
    B = []
    d = c.get('defense') or a.get('defense')
    if isinstance(d, dict) and _nombre(d.get('rang')) and d.get('equipes'):
        g = GROUPES_POSTE.get(d.get('groupe'), 'à son poste' if not d.get('groupe') else str(d.get('groupe')))
        aux = g if g == 'à son poste' else f'aux {g}'
        nom = NOMS_DEFENSE.get(stat, stat)
        rg = f"{rang_txt(d['rang'])} sur {d['equipes']}, 1er = concède le moins"
        if d.get('tiers') == 0:
            B.append(f'{adv} concède peu de {nom} {aux} ({rg})')
        elif d.get('tiers') == 2:
            B.append(f'{adv} concède beaucoup de {nom} {aux} ({rg})')
        else:
            B.append(f'{adv} est dans la moyenne pour les {nom} concédés {aux} ({rg})')
        if (d.get('tiers') == 0 and plus) or (d.get('tiers') == 2 and not plus):
            K.append(f"défense de {adv} {'solide' if plus else 'permissive'} sur cette statistique ({rang_txt(d['rang'])} sur {d['equipes']})")
        dd = dans_le_sens(d.get('serie'), r)
        if dd and dd[0] * 2 < dd[1]:
            K.append(f'contre les défenses du même tiers : {_contraire(dd, r)}')
    ry = a.get('rythme')
    if isinstance(ry, (list, tuple)) and len(ry) >= 3 and ry[2]:
        rg, n = int(ry[1]), int(ry[2])
        if rg * 3 <= n:
            B.append(f'{adv} joue vite (rythme {rang_txt(rg)} sur {n})')
            if not plus:
                K.append(f'{adv} joue vite (plus de possessions)')
        elif rg * 3 > 2 * n:
            B.append(f'{adv} joue lentement (rythme {rang_txt(rg)} sur {n})')
            if plus:
                K.append(f'{adv} joue lentement (moins de possessions)')
    prof = set(a.get('profils') or [])
    prof |= {LIBELLES_PROFIL.get(p, p) for p in ((c.get('profil') or {}).get('profils') or [])}
    vus = {'rapide', 'lent'}
    for p, sens_p, txt in PROFILS_STAT.get(stat, ()):
        if p in prof:
            vus.add(p)
            B.append(f'{adv} {txt}')
            if (sens_p == 'plus') != plus:
                K.append(f'{adv} {txt}')
    autres = [PROFILS_NOMS.get(p, p) for p in sorted(prof - vus)]
    if autres:
        B.append(f"profil de {adv} : {', '.join(autres)}")
    li = lieu_de(r, a)
    if li:
        ls = a.get('lieu_serie') or (c.get('lieu') or {}).get('serie')
        dl = dans_le_sens(ls, r)
        t = f"match à {'domicile' if li == 'domicile' else 'l’extérieur'}"
        if dl:
            t += f" ({mot_seuil(r)} sur {dl[0]} de ses {dl[1]} matchs à {'domicile' if li == 'domicile' else 'l’extérieur'})"
            if dl[0] * 2 < dl[1]:
                K.append(f"à {'domicile' if li == 'domicile' else 'l’extérieur'} : {_contraire(dl, r)}")
        B.append(t)
    A = a.get('absents') or {}
    source = a.get('absents_source')
    if not A and c.get('absents'):                           # Europe : absents des 2 dernières feuilles (contexte figé)
        A = {k: [[n, ''] for n in v or []] for k, v in c['absents'].items()}
        source = 'feuilles'
    if A.get('equipe') or A.get('adversaire'):
        bouts = []
        for cle, code in (('equipe', r.get('equipe')), ('adversaire', r.get('adversaire'))):
            if A.get(cle):
                bouts.append(f"chez {code} : " + ', '.join(f"{n}{f' ({s})' if s else ''}" for n, s in A[cle][:5]))
        t = ('absents récents (2 dernières feuilles) ' if source == 'feuilles' else 'absents ou incertains annoncés ') + ' ; '.join(bouts)
        if a.get('avec_absences') is True:
            t += ' (la projection en tient compte)'
        elif a.get('avec_absences') is False:
            t += ' (projection calculée avant le rapport officiel)'
        B.append(t)
    S = a.get('absents_apres') or {}
    if S.get('equipe') or S.get('adversaire'):
        bouts = [f"chez {code} : " + ', '.join(f"{n}{f' ({s})' if s else ''}" for n, s in S[cle][:5])
                 for cle, code in (('equipe', r.get('equipe')), ('adversaire', r.get('adversaire'))) if S.get(cle)]
        B.append('annoncés ensuite, pas dans la projection : ' + ' ; '.join(bouts))
    if B:
        t = ' ; '.join(B)
        P.append(('en face, ' + t) if B[0].startswith(str(adv)) else t)
    # c) cohérence des séries
    nom = {'d5': '5 derniers', 'd10': '10 derniers', 'd20': '20 derniers', 'saison': 'saison'}
    ok, ko = [], []
    for cle in ('d5', 'd10', 'd20', 'saison'):
        dd = dans_le_sens(c.get(cle), r)
        if dd:
            (ok if dd[0] * 2 >= dd[1] else ko).append(nom[cle])
            if dd[0] * 2 < dd[1]:
                K.append(f'{nom[cle]} : {_contraire(dd, r)}')
    if ok and not ko:
        P.append('les séries vont dans le même sens (' + ', '.join(ok) + ')')
    elif ok:
        P.append('séries partagées : dans le sens du repère sur ' + ', '.join(ok) + ', pas sur ' + ', '.join(ko))
    df = dans_le_sens(face_serie(c), r)
    if df and df[0] * 2 < df[1]:
        K.insert(0, f'face à {adv} : {_contraire(df, r)}')
    p = c.get('au_dessus_pct')
    if _nombre(p) and (p if plus else 100 - p) < 50:
        K.append(f"table calibrée : {fr(p if plus else 100 - p, 0)} % seulement {mot_seuil(r)}")
    if a.get('lui_annonce'):
        K.insert(0, f"{r['nom']} annoncé {a['lui_annonce']} après la projection (worker)")
    # 2 à 3 phrases : rôle, adversaire et contexte, séries
    return [_phrase(x) for x in P[:3]], K


def contre_txt(K):
    return ('Contre le repère : ' + ' ; '.join(K) + '.') if K else 'Rien dans ces données ne va contre le repère.'


def bloc_texte(r, a=None, numero=True, suffixe=''):
    """Un repère en texte (Telegram privé, page simple) : ligne de tête, type de seuil, analyse, séries, nombres.
    suffixe : ajouté après le match (Europe : la compétition)."""
    a = a or r.get('analyse') or {}
    P, K = analyse(r, a)
    L = [tete(r), f"   {type_seuil(r)} · {match_txt(r, a)}" + (f' · {suffixe}' if suffixe else '')]
    if P:
        L.append('   ' + ' '.join(P))
    L.append('   ' + contre_txt(K))
    s = series(r)
    if s:
        L.append('   ' + s)
    t = technique(r) if numero else technique(dict(r, rang=None))
    tb = table_txt(r)
    L.append('   ' + t + (f' · {tb}' if tb else ''))
    return '\n'.join(L)


def noms_cites(R):
    """Les noms propres qu'un message peut citer (joueurs, absents) : jamais pris pour des mots interdits."""
    out = []
    for r in R:
        out.append(r.get('nom') or '')
        a = r.get('analyse') or {}
        for cle in ('absents', 'absents_apres'):
            for L in (a.get(cle) or {}).values():
                out += [x[0] for x in L or [] if isinstance(x, (list, tuple)) and x]
        for L in ((r.get('contexte') or {}).get('absents') or {}).values():
            out += [x for x in L or [] if isinstance(x, str)]
    return [n for n in out if n]


# ------------------------------------------------------------------------------------------------ sections
def _cle_tri(r):
    return (-(r.get('ecart_relatif') or 0), -abs(r.get('ecart') or 0), str(r.get('id')))


CHAMPS = ('nom', 'stat', 'sens', 'seuil', 'projection', 'ecart')


def complet(r):
    """Une ligne de repère lisible (les champs que les phrases utilisent) : une ligne abîmée n'arrête jamais une page."""
    return isinstance(r, dict) and all(r.get(k) is not None for k in CHAMPS) and _nombre(r.get('seuil')) and _nombre(r.get('projection'))


def sections(R):
    """(vraie ligne, moyenne) — chacune classée par écart relatif décroissant (la règle 8, à l'intérieur de la section) ;
    les lignes incomplètes sont laissées de côté (jamais une page cassée)."""
    R = [r for r in R if complet(r)]
    return (sorted((r for r in R if est_ligne(r)), key=_cle_tri), sorted((r for r in R if not est_ligne(r)), key=_cle_tri))


def sections_telegram(R, bascule_etat=None, europe=False, mots=('repère', 'repères'), rendu=None):
    """Les lignes des deux sections du message (vraie ligne d'abord, puis moyenne, 5 au plus et « + N autres »)."""
    bloc_texte = rendu or globals()['bloc_texte']
    Li, Mo = sections(R)
    L = []
    if Li:
        L += [f'━━ Seuil = vraie ligne ({len(Li)}) ━━', '']
        L += [bloc_texte(r) + '\n' for r in Li[:LIMITE_LIGNE_TELEGRAM]]
        if len(Li) > LIMITE_LIGNE_TELEGRAM:
            L += [f'+ {len(Li) - LIMITE_LIGNE_TELEGRAM} autres sur la page admin.', '']
    if Mo:
        titre = f'━━ Seuil = moyenne de la saison, non vérifiable par la CLV ({len(Mo)}) ━━'
        if bascule_etat and bascule_etat.get('retire'):
            L += [titre, f"Section retirée du message par la règle de bascule ({empreinte_bascule()}) : les {len(Mo)} "
                         f"{mots[1]} sur moyenne restent sur la page admin.", '']
        else:
            L += [titre] + (["L'Europe n'a aucune vraie ligne joueur : tous ses seuils sont des moyennes."] if europe else []) + ['']
            L += [bloc_texte(r) + '\n' for r in Mo[:LIMITE_MOYENNE_TELEGRAM]]
            if len(Mo) > LIMITE_MOYENNE_TELEGRAM:
                L += [f'+ {len(Mo) - LIMITE_MOYENNE_TELEGRAM} autres sur la page admin.', '']
    return L


# ------------------------------------------------------------------------------------------------ 3. bilan par type
def _verdict(k, n, t, nt):
    if n < CONCLUSION_MIN or nt < CONCLUSION_MIN or t is None:
        return f"rien n'est conclu (moins de {CONCLUSION_MIN} cas)"
    bas, haut = wilson(k, n)
    return 'au-dessus du témoin' if bas > t else 'en dessous du témoin' if haut < t else "pas d'écart net"


def bilan_par_seuil(lignes, type_signal='repere', sans_type='inconnu'):
    """{ligne: groupe, moyenne: groupe, temoin_non_type: cas} ; groupe = {figes, juges, ecartes, egaux, en_attente, n,
    reussis, taux, ic, temoin, temoin_n, verdict, sens: [{sens, n, reussis, taux, ic, temoin, temoin_n, verdict}]}.
    sans_type : ce que vaut un témoin sans « n_ligne » — « moyenne » (Europe : aucune ligne) ou « inconnu » (NBA avant
    1083 : hors des témoins par type)."""
    J = {l['id']: l for l in lignes if l.get('type') == 'jugement'}
    T = {'ligne': [0, 0], 'moyenne': [0, 0]}
    hors = 0
    for l in lignes:
        if l.get('type') != 'temoin_juge':
            continue
        n = l.get('n') or {}
        tot = [sum(c[0] for c in n.values()), sum(c[1] for c in n.values())]
        if isinstance(l.get('n_ligne'), dict):
            li = [sum(c[0] for c in l['n_ligne'].values()), sum(c[1] for c in l['n_ligne'].values())]
            T['ligne'][0] += li[0]
            T['ligne'][1] += li[1]
            T['moyenne'][0] += tot[0] - li[0]
            T['moyenne'][1] += tot[1] - li[1]
        elif sans_type == 'moyenne':
            T['moyenne'][0] += tot[0]
            T['moyenne'][1] += tot[1]
        else:
            hors += tot[0] + tot[1]
    out = {'temoin_non_type': hors}
    for g in ('ligne', 'moyenne'):
        R = [l for l in lignes if l.get('type') == type_signal and (l.get('source_seuil') == 'ligne') == (g == 'ligne')]
        G = {'figes': len(R), 'juges': 0, 'ecartes': 0, 'egaux': 0, 'en_attente': 0}
        acc = {'plus': [0, 0], 'moins': [0, 0]}
        for r in R:
            j = J.get(r.get('id'))
            if not j:
                G['en_attente'] += 1
            elif j.get('issue') in ('ecarte', 'egal'):
                G['ecartes' if j['issue'] == 'ecarte' else 'egaux'] += 1
            elif r.get('sens') in acc:
                G['juges'] += 1
                acc[r['sens']][0] += int(j.get('issue') == 'reussi')
                acc[r['sens']][1] += 1
        a_, b_ = T[g]
        nt = a_ + b_
        taux_t = {'plus': a_ / nt if nt else None, 'moins': b_ / nt if nt else None}
        S = []
        for sens in ('plus', 'moins'):
            k, n = acc[sens]
            if not n:
                continue
            bas, haut = wilson(k, n)
            t = taux_t[sens]
            S.append({'sens': sens, 'n': n, 'reussis': k, 'taux': round(100 * k / n, 1), 'ic': [round(100 * bas, 1), round(100 * haut, 1)],
                      'temoin': None if t is None else round(100 * t, 1), 'temoin_n': nt, 'verdict': _verdict(k, n, t, nt)})
        k = acc['plus'][0] + acc['moins'][0]
        n = acc['plus'][1] + acc['moins'][1]
        t = (sum(acc[s][1] * taux_t[s] for s in acc if acc[s][1]) / n) if n and nt else None
        bas, haut = wilson(k, n)
        G.update({'n': n, 'reussis': k, 'taux': round(100 * k / n, 1) if n else None,
                  'ic': [round(100 * bas, 1), round(100 * haut, 1)] if n else None, 'bas': bas if n else None,
                  'temoin': None if t is None else round(100 * t, 1), 'temoin_frac': t, 'temoin_n': nt,
                  'verdict': _verdict(k, n, t, nt), 'sens': S})
        out[g] = G
    return out


NOMS_GROUPES = {'ligne': 'Seuil = vraie ligne', 'moyenne': 'Seuil = moyenne de la saison'}


def ligne_groupe(G, qui='tous'):
    if not G.get('n'):
        return f"{qui} : aucun jugé · rien n'est conclu avant {CONCLUSION_MIN} cas"
    tem = '—' if G.get('temoin') is None else f"{fr(G['temoin'], 0)} % (n = {G['temoin_n']})"
    return (f"{qui} : {G['reussis']}/{G['n']} ({fr(G['taux'], 0)} %, intervalle {fr(G['ic'][0], 0)}–{fr(G['ic'][1], 0)} %) · "
            f"témoin {tem} · {G['verdict']}")


def lignes_bilan_seuil(BS, europe=False, mots=('repère', 'repères')):
    """Le bilan par type de seuil en lignes de texte (Telegram, page)."""
    L = []
    for g in (('moyenne',) if europe else ('ligne', 'moyenne')):
        G = BS[g]
        L.append(f"{NOMS_GROUPES[g]} — {G['figes']} figés, {G['juges']} jugés, {G['en_attente']} en attente :")
        L.append('  ' + ligne_groupe(G))
        for s in G['sens']:
            L.append('  ' + ligne_groupe(s, '▲ plus' if s['sens'] == 'plus' else '▼ moins'))
        if g == 'ligne':
            L.append('  CLV : seulement pour ces repères (bilan CLV sur la page admin).')
        else:
            L.append(f'  Un {mots[0]} sur moyenne ne peut pas être validé par la CLV : seul le témoin compte.')
    if europe:
        L.append("Seuil = vraie ligne : aucun en Europe (aucune ligne joueur relevée).")
    elif BS.get('temoin_non_type'):
        L.append(f"Témoin : {BS['temoin_non_type']} cas figés avant 1083 sans type de seuil noté (hors des témoins par type).")
    return L


# ------------------------------------------------------------------------------------------------ 4. bascule
def bascule_active(env=None):
    return str((env if env is not None else os.environ).get(BASCULE['variable'], BASCULE['defaut']) or '').strip().lower() == 'on'


def bascule(BS, env=None):
    """La règle de bascule sur le bilan NBA par type de seuil : {active, condition, retire, texte}."""
    active = bascule_active(env)
    Li, Mo = BS.get('ligne') or {}, BS.get('moyenne') or {}
    if any((G.get('n') or 0) < BASCULE['min_juges'] or (G.get('temoin_n') or 0) < BASCULE['min_temoin'] or G.get('temoin_frac') is None
           for G in (Li, Mo)):
        cond = 'non évaluable'
        pourquoi = f"il faut {BASCULE['min_juges']} jugés et un témoin de {BASCULE['min_temoin']} cas dans chaque groupe " \
                   f"(ligne {Li.get('n') or 0}, moyenne {Mo.get('n') or 0})"
    else:
        ok = Li['bas'] > Li['temoin_frac'] and Mo['bas'] <= Mo['temoin_frac']
        cond = 'remplie' if ok else 'non remplie'
        pourquoi = (f"ligne : borne basse {fr(100 * Li['bas'], 0)} % contre témoin {fr(Li['temoin'], 0)} % ; moyenne : borne basse "
                    f"{fr(100 * Mo['bas'], 0)} % contre témoin {fr(Mo['temoin'], 0)} %")
    retire = active and cond == 'remplie'
    etat = 'activée' if active else f"désactivée ({BASCULE['variable']}=off)"
    texte = (f"Règle de bascule {empreinte_bascule()} (1083, proposée) : {etat} · condition {cond} — {pourquoi}"
             + (' · section moyenne retirée du Telegram.' if retire else '.'))
    return {'active': active, 'condition': cond, 'retire': retire, 'texte': texte}
