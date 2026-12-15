#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tableau_tournoi.py — 29/11/2026 (paquet 573, demande de Lucas) : l'Open d'Australie simulé en entier.

« Quand le tableau sort (vers le 15 janvier), on calcule pour chaque joueur ses chances d'atteindre chaque tour et de
gagner le titre. Les abonnés Plus ont tout, et le grand public voit le top 3. »

RÈGLE (écrite avant tout calcul) : RIEN NE CHANGE DANS L'ALGO. C'est une présentation des % que l'algo donne déjà.
  1. Chaque match possible du tableau est pronostiqué par la MÊME chaîne que les pages de match
     (pronostics_du_jour.construire, version « combinaison » = le % affiché), avec le tour réel de la rencontre
     (« Round of 64 »…, le contrôle Grand Chelem en dépend), le format (5 sets chez les hommes) et les têtes de série.
     Le nombre de tirages de la simulation point par point (SIMULATIONS) ne change pas ce % : il ne sert qu'aux scores
     probables, inutiles ici ; il est réduit pour tenir dans le temps du passage (vérifié : même % à 200 et 20 000).
     Pour la même raison, les scores exacts et la distribution des scores ne sont pas recalculés (5 sets : ~40 s par
     rencontre). Vérifié le 29/11/2026 sur 10 rencontres (6 WTA, 4 ATP en 5 sets) : même %, écart maximal 0,0001.
  2. Le tableau est calculé EXACTEMENT (pas de tirage au sort) : chance d'atteindre le tour suivant = chance d'atteindre
     ce tour × Σ (chance de chaque adversaire possible d'y être × % de battre cet adversaire). Équivaut à une infinité
     de tableaux simulés.
  3. Match déjà joué : le vainqueur passe à 100 %, le perdant à 0 (résultats lus dans le tableau publié).
  4. Rencontres très improbables (moins de 1 chance sur 10 000 selon l'Elo seul) : pas calculées par la chaîne ; leur %
     vient de la force moyenne de chaque joueur apprise sur les rencontres calculées (Bradley-Terry). Leur poids dans le
     résultat est négligeable ; leur nombre est publié dans le fichier (« repli »).
  5. La liste des 128 joueurs vient de la page Wikipédia du tableau (le tableau officiel y est recopié dans l'heure).
     Tant que les 128 noms ne sont pas connus (qualifiés), rien n'est calculé : le fichier dit « tableau incomplet ».
Sorties (jamais dans le dépôt public) : site/algo/tableau_ao.json (complet, abonnés Plus) et site/algo/tableau_ao_libre.json
(top 3, chances de titre) au coffre R2 ; les % des rencontres calculées restent au coffre (prive/tableau/…).
Le journal du run n'affiche que des comptes, jamais un nom ni un %.

02/12/2026 (paquet 631, Lucas : « le tableau simulé des grands tournois : Grands Chelems + 1000 ») — même calcul, mêmes
règles, pour les quatre Grands Chelems et les tournois 1000 ATP et WTA de 2027 (liste TOURNOIS ci-dessous, dates des
calendriers officiels ATP du 14/01/2026 et WTA du 01/10/2026). Ce qui change :
  6. Tableaux à 96 et à 56 : les places vides du 1er tour (« bye ») sont lues sur la page (bye écrit, ou place vide dont
     le joueur apparaît directement au 2e tour) ; le joueur exempté passe au 2e tour à 100 %. Un tableau dont le nombre
     d'exemptés n'est pas celui attendu (32 pour 96, 8 pour 56) reste « incomplet » : rien n'est calculé.
  7. Surface et format du tournoi : le nom donné à la chaîne de l'algo (« Monte Carlo Men Singles »…) donne la
     surface, et les 5 sets seulement chez les hommes en Grand Chelem, comme pour un vrai match ; l'Elo de
     pré-sélection (règle 4) utilise la surface du tournoi.
  8. Plusieurs titres de page possibles par tableau (Wikipédia ne nomme pas tous les tournois de la même façon) : le
     premier trouvé sert. SONDE : « --sonde 2026 » lit les pages de l'édition 2026 de chaque tournoi et n'affiche que
     des comptes (joueurs lus, exemptés, vainqueurs, champion trouvé ou non) — pour vérifier la lecture avant 2027.
06/12/2026 (paquet 734, Lucas : ouvrir le choix des champions de l'Arena dès le tirage) — règle écrite avant :
  9. Tableau tiré mais pas encore complet (places des qualifiés et des lucky losers en attente) : rien n'est calculé,
     comme avant, mais dès que au moins taille − INSCRITS_ATTENTE_MAX places sont connues, le bloc publie aussi la liste
     des joueurs déjà placés (« inscrits »), en ORDRE ALPHABÉTIQUE, sans tête de série ni aucun % : c'est le tableau
     officiel, public. Elle sert seulement au choix des champions du concours ; les places manquantes s'ajoutent aux
     passages suivants. Le calcul complet (et le choix de l'algo) attend toujours les 128 noms.
14/12/2026 (paquet 996, préparer l'Open d'Australie) — règle écrite avant :
 10. Rencontre que la chaîne de l'algo ne rend pas (un nom du tableau qu'elle ne rapproche d'aucun joueur, un joueur sans
     historique) : elle était redemandée à chaque passage et le tableau restait « partiel » pour toujours (« calcul en
     cours » sur la page, pendant tout le tournoi). Désormais l'essai est noté dans le cache (sans %), la rencontre n'est
     redemandée qu'après FRAIS_H heures, et elle ne compte plus comme « manquante » : son % vient du repli de la règle 4
     (force moyenne du joueur, sinon Elo seul). Le nombre de ces rencontres est publié (« sans_algo ») et écrit dans le
     journal du run. Rien ne change pour les rencontres que la chaîne calcule.
14/12/2026 (paquet 1001, Lucas : « Je veux tout pour l'Open ») — règle écrite avant :
 11. LE TABLEAU OFFICIEL, PUBLIC : chaque bloc publie aussi « places » (pour chaque place du tableau, dans l'ordre : nom,
     tête de série, pays lu sur la page — ou rien tant que le qualifié n'est pas connu) et « avance » (nombre de tours
     déjà gagnés par chaque place). C'est le tirage et les résultats, publics partout : aucun % de l'algo. Gardé dans la
     version libre et copié dans algo/tableau_journal.json (clé « _tableaux »), pour les pages du tournoi (parcours de
     chaque joueur, les Français, mon tableau à remplir). Les chances tour par tour restent réservées, comme avant.
15/12/2026 (paquet 1015, Lucas : « je veux tout pour l'Open » — le tableau des qualifications) — règle écrite avant :
 12. LES QUALIFICATIONS (QUALIFS : l'Open d'Australie). Même source que le tableau final : la page Wikipédia du tableau
     des qualifications (« … – Men's singles qualifying », « … – Women's singles qualifying »), 16 sections de 8 joueurs,
     trois tours, un qualifié par section. Deux pages lues par passage pendant la période des qualifications, AUCUN
     appel à TennisApi (le quota n'est pas touché). Public (tirage et résultats, aucun %) : « places » (nom, tête de
     série, pays), « avance » (tours gagnés : 3 = qualifié) et « scores » — publiés dans la version libre et copiés
     dans algo/tableau_journal.json (clé « _qualifs ») pour les pages du tournoi. Réservé (comme les chances tour par
     tour du tableau final) : dans chaque section, les chances de chaque joueur d'atteindre le 2e tour, le 3e tour et
     de se qualifier, calculées exactement (règle 2) avec le % de la MÊME chaîne que les pages de match (règle 1), au
     format des qualifications (tour « Qualification… » : 2 sets gagnants pour tous). La version libre n'en garde que
     les trois joueurs les plus proches de se qualifier. Une rencontre n'est calculée qu'une fois (pas de recalcul
     toutes les 24 h : le % d'un match programmé est celui de sa page de match) ; une section dont un nom manque ou
     dont une rencontre attend encore son % ne publie aucune chance. Tant que le tirage n'est pas sur la page (moins
     de QUALIFS_CONNUS_MIN noms lus), rien n'est écrit nulle part. Jamais bloquant : une erreur ici ne touche pas au
     tableau final. Fichiers : site/algo/tableau_<fichier>-qualifs.json (Plus) et …-qualifs_libre.json (les autres),
     servis par la route des tableaux simulés du worker (/tableau_ao-qualifs.json), sans changement du worker.
Usage : python simulateur/tableau_tournoi.py <racine>   (TABLEAU_FORCER=1 : hors période ; TABLEAU_COFFRE_LOCAL=<dossier>)
        python simulateur/tableau_tournoi.py <racine> --sonde 2026   (vérification de la lecture, comptes seulement)
"""
import datetime as dt
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))

TOURNOIS = [{
    'cle': 'ao-2027', 'nom': {'fr': "Open d'Australie 2027", 'en': 'Australian Open 2027'},
    'du': '2027-01-09', 'au': '2027-02-01', 'tableau_le': '2027-01-17T00:00:00',
    'circuits': {
        'ATP': {'page': "2027 Australian Open – Men's singles", 'tournoi': 'Australian Open Men Singles'},
        'WTA': {'page': "2027 Australian Open – Women's singles", 'tournoi': 'Australian Open Women Singles'},
    },
    'fichier': 'tableau_ao',
}]


def _t(cle, fr, en, du, au, surface, circuits, gc=False):
    """Un tournoi : circuits = {circuit: (taille du tableau, nom donné à la chaîne, [titres de page Wikipédia])}."""
    return {'cle': cle, 'nom': {'fr': fr, 'en': en}, 'du': du, 'au': au, 'surface': surface, 'grand_chelem': gc,
            'circuits': {c: {'taille': n, 'tournoi': t, 'pages': pages} for c, (n, t, pages) in circuits.items()},
            'fichier': 'tableau_' + cle}


def _h(ev):
    return [f"2027 {ev} – Men's singles"]


def _f(ev):
    return [f"2027 {ev} – Women's singles"]


# 631 : dates des calendriers 2027 (ATP du 14/01/2026, WTA du 01/10/2026), deux jours avant pour la sortie du tableau
TOURNOIS += [
    _t('doha-2027', 'WTA 1000 de Doha 2027', 'Doha WTA 1000 2027', '2027-02-05', '2027-02-15', 'Hard',
       {'WTA': (56, 'Doha Women Singles', ['2027 Qatar TotalEnergies Open – Singles', '2027 Qatar Ladies Open – Singles', '2027 Qatar Open – Singles'])}),
    _t('dubai-2027', 'WTA 1000 de Dubaï 2027', 'Dubai WTA 1000 2027', '2027-02-12', '2027-02-22', 'Hard',
       {'WTA': (56, 'Dubai Women Singles', _f('Dubai Tennis Championships') + ['2027 Dubai Tennis Championships – Singles'])}),
    _t('indian-wells-2027', 'Indian Wells 2027', 'Indian Wells 2027', '2027-02-27', '2027-03-16', 'Hard',
       {'ATP': (96, 'Indian Wells Men Singles', _h('BNP Paribas Open') + _h('Indian Wells Open')),
        'WTA': (96, 'Indian Wells Women Singles', _f('BNP Paribas Open') + _f('Indian Wells Open'))}),
    _t('miami-2027', 'Miami 2027', 'Miami 2027', '2027-03-15', '2027-03-30', 'Hard',
       {'ATP': (96, 'Miami Men Singles', _h('Miami Open')), 'WTA': (96, 'Miami Women Singles', _f('Miami Open'))}),
    _t('monte-carlo-2027', 'Monte-Carlo 2027', 'Monte-Carlo 2027', '2027-04-02', '2027-04-13', 'Clay',
       {'ATP': (56, 'Monte Carlo Men Singles', ['2027 Monte-Carlo Masters – Singles', '2027 Monte-Carlo Masters – Men\'s singles'])}),
    _t('madrid-2027', 'Madrid 2027', 'Madrid 2027', '2027-04-19', '2027-05-04', 'Clay',
       {'ATP': (96, 'Madrid Men Singles', _h('Madrid Open')), 'WTA': (96, 'Madrid Women Singles', _f('Madrid Open'))}),
    _t('rome-2027', 'Rome 2027', 'Rome 2027', '2027-05-03', '2027-05-18', 'Clay',
       {'ATP': (96, 'Rome Men Singles', _h('Italian Open')), 'WTA': (96, 'Rome Women Singles', _f('Italian Open'))}),
    _t('roland-garros-2027', 'Roland-Garros 2027', 'Roland-Garros 2027', '2027-05-21', '2027-06-08', 'Clay',
       {'ATP': (128, 'Roland Garros Men Singles', _h('French Open')), 'WTA': (128, 'Roland Garros Women Singles', _f('French Open'))}, gc=True),
    _t('wimbledon-2027', 'Wimbledon 2027', 'Wimbledon 2027', '2027-06-26', '2027-07-13', 'Grass',
       {'ATP': (128, 'Wimbledon Men Singles', _h('Wimbledon Championships')), 'WTA': (128, 'Wimbledon Women Singles', _f('Wimbledon Championships'))}, gc=True),
    _t('canada-2027', 'Canada 2027', 'Canadian Open 2027', '2027-07-30', '2027-08-14', 'Hard',
       {'ATP': (96, 'Toronto Men Singles', _h('Canadian Open')), 'WTA': (96, 'Montreal Women Singles', _f('Canadian Open'))}),
    _t('cincinnati-2027', 'Cincinnati 2027', 'Cincinnati 2027', '2027-08-10', '2027-08-25', 'Hard',
       {'ATP': (96, 'Cincinnati Men Singles', _h('Cincinnati Open')), 'WTA': (96, 'Cincinnati Women Singles', _f('Cincinnati Open'))}),
    _t('us-open-2027', 'US Open 2027', 'US Open 2027', '2027-08-27', '2027-09-14', 'Hard',
       {'ATP': (128, 'US Open Men Singles', _h('US Open')), 'WTA': (128, 'US Open Women Singles', _f('US Open'))}, gc=True),
    _t('pekin-2027', 'WTA 1000 de Pékin 2027', 'Beijing WTA 1000 2027', '2027-09-26', '2027-10-12', 'Hard',
       {'WTA': (96, 'Beijing Women Singles', _f('China Open'))}),
    _t('shanghai-2027', 'Shanghai 2027', 'Shanghai 2027', '2027-10-04', '2027-10-19', 'Hard',
       {'ATP': (96, 'Shanghai Men Singles', ['2027 Shanghai Masters – Singles', "2027 Shanghai Masters – Men's singles",
                                             '2027 Rolex Shanghai Masters – Singles', "2027 Shanghai Masters (tennis) – Singles"])}),
    _t('wuhan-2027', 'WTA 1000 de Wuhan 2027', 'Wuhan WTA 1000 2027', '2027-10-10', '2027-10-20', 'Hard',
       {'WTA': (56, 'Wuhan Women Singles', ['2027 Wuhan Open – Singles', "2027 Wuhan Open – Women's singles"])}),
    _t('paris-2027', 'Paris 2027', 'Paris Masters 2027', '2027-10-30', '2027-11-09', 'Hard',
       {'ATP': (56, 'Paris Masters Men Singles', ['2027 Paris Masters – Singles', "2027 Paris Masters – Men's singles"])}),
]
TOURS = ['Round of 128', 'Round of 64', 'Round of 32', 'Round of 16', 'Quarterfinals', 'Semifinals', 'Final']
# chances publiées : atteindre le 2e tour, le 3e, les 8es, les quarts, les demies, la finale, gagner le titre
ATTEINT = ['t2', 't3', 'h8', 'qf', 'df', 'f', 'titre']


def places(taille):
    """Places du tableau (puissance de 2) : 128 pour 96 ou 128 joueurs, 64 pour 56 ou 64."""
    n = 1
    while n < int(taille or 128):
        n <<= 1
    return n


def tours_de(n):
    """Noms TennisApi des tours (chaîne de l'algo) et étiquettes publiées, pour un tableau de n places."""
    R = n.bit_length() - 1
    noms = [f'Round of {n >> r}' for r in range(R - 3)] + ['Quarterfinals', 'Semifinals', 'Final']
    return noms, ['t2'] + ATTEINT[len(ATTEINT) - R + 1:]        # 64 places : 2e tour, puis 8es, quarts…
SEUIL_RENCONTRE = 1e-4          # règle 4
PAIRES_MAX = int(os.environ.get('TABLEAU_PAIRES_MAX', '600'))     # rencontres calculées par passage, au plus
INSCRITS_ATTENTE_MAX = 24        # 734 : au plus 24 places en attente (16 qualifiés et des lucky losers) pour publier les inscrits
FRAIS_H = float(os.environ.get('TABLEAU_FRAIS_H', '24'))          # % d'une rencontre recalculé après ce délai
INTERVALLE_H = float(os.environ.get('TABLEAU_INTERVALLE_H', '3'))  # publication refaite au plus souvent toutes les 3 h
VIDE = {'', 'qualifier', 'qualifiers', 'lucky loser', 'bye', 'tbd', 'tba', 'q', 'll', 'winner', 'to be determined'}


# ---------------------------------------------------------------- lecture du tableau (Wikipédia, texte source)

def _sans_accents(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(s)) if not unicodedata.combining(c))


def nom_equipe(v):
    """« {{flagicon|ESP}} '''[[Carlos Alcaraz]]''' » → (« Carlos Alcaraz », gras) ; joueur pas encore connu → (None, False)."""
    v = re.sub(r'<!--.*?-->', '', str(v or ''), flags=re.S)
    gras = "'''" in v
    liens = re.findall(r'\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', v)
    if liens:
        # 637 (sonde 2026 : 15 vainqueurs de la phase finale rejetés sur chaque tableau) — Wikipédia écrit souvent
        # « [[Jannik Sinner|J Sinner]] » dans les sections et « [[Jannik Sinner]] » dans la phase finale : on lit la
        # cible du lien (le nom complet, le même partout), et non le texte affiché.
        cible, montre = liens[-1]
        nom = re.sub(r'\s*\(.*?\)\s*$', '', cible).replace('_', ' ').strip() or montre
    else:
        nom = re.sub(r'\{\{[^{}]*\}\}', '', v)
    nom = re.sub(r"'{2,}", '', nom)
    nom = re.sub(r'<[^>]+>', '', nom).replace('&nbsp;', ' ').strip()
    nom = re.sub(r'\s+', ' ', nom)
    if _sans_accents(nom).lower().strip(' .') in VIDE or not re.search(r'[A-Za-zÀ-ÿ]', nom):
        return None, False
    return nom, gras


def pays_du_tableau(texte):
    """1001 : {nom du joueur: code pays à 3 lettres} lu sur la page (« {{flagicon|FRA}} [[Nom]] »). Public."""
    out = {}
    for code, cible in re.findall(r"\{\{\s*flag(?:icon|deco)?\s*\|\s*([A-Za-z]{3})[^{}]*\}\}[\s']*\[\[([^\]|]+)", str(texte or '')):
        nom = re.sub(r'\s*\(.*?\)\s*$', '', cible).replace('_', ' ').strip()
        if nom:
            out.setdefault(nom, code.upper())
    return out


def places_publiques(tab, byes, gag, pays, n):
    """1001, règle 11 : (places, avance) — le tirage officiel et les tours gagnés, sans aucun %."""
    places = [None if i in byes or not nm else [nm, t, pays.get(nm)] for i, (nm, t) in enumerate(tab['joueurs'][:n])]
    avance = [0] * len(places)
    for (r, _m), i in (gag or {}).items():
        if 0 <= i < len(avance):
            avance[i] = max(avance[i], r + 1)
    return places, avance


def _parametres(texte, d):
    """Paramètres de premier niveau du modèle qui commence à d ({{…}}) : [(nom, valeur)] et fin du modèle."""
    prof, i, morceaux, cur = 0, d, [], []
    while i < len(texte):
        deux = texte[i:i + 2]
        if deux in ('{{', '[['):
            prof += 1
            cur.append(deux)
            i += 2
            continue
        if deux in ('}}', ']]'):
            prof -= 1
            if prof == 0:
                morceaux.append(''.join(cur))
                i += 2
                break
            cur.append(deux)
            i += 2
            continue
        if texte[i] == '|' and prof == 1:
            morceaux.append(''.join(cur))
            cur = []
        else:
            cur.append(texte[i])
        i += 1
    out = []
    for m in morceaux[1:]:
        if '=' in m:
            k, v = m.split('=', 1)
            out.append((k.strip(), v.strip()))
    return out, i


def _modeles(texte):
    """Modèles de tableau dans l'ordre de la page : [(nb équipes, {(tour, n): (nom, gras, tête)})]."""
    out = []
    for m in re.finditer(r'\{\{\s*(\d+)TeamBracket', texte):
        params, _ = _parametres(texte, m.start())
        champs = {}
        for k, v in params:
            x = re.fullmatch(r'RD(\d)-(team|seed)0*(\d+)', k)
            if x:
                champs.setdefault((int(x.group(1)), int(x.group(3))), {})[x.group(2)] = v
        equipes = {}
        for cle, c in champs.items():
            nom, gras = nom_equipe(c.get('team'))
            tete = re.sub(r"[^A-Za-z0-9]", '', re.sub(r'<!--.*?-->', '', c.get('seed') or '', flags=re.S)) or None
            brut = re.sub(r'<!--.*?-->', '', c.get('team') or '', flags=re.S)
            # 631 : « bye » écrit, ou place vide (paramètre vide) : candidat exempté
            vide = 'bye' if re.fullmatch(r"[\s']*(\[\[)?bye(\]\])?[\s']*", brut, re.I) else ('vide' if not re.sub(r"[\s']", '', brut) else None)
            equipes[cle] = (nom, gras, tete, vide)
        out.append((int(m.group(1)), equipes))
    return out


def lire_wikitext(texte, n=128):
    """Tableau de n places (128 ou 64) : {'joueurs': [(nom|None, tête|None)] × n dans l'ordre du tableau,
    'gagnants': {(tour, n° du match): nom}, 'byes': [places exemptées]} ; None si la page n'a pas n/16 sections de 16
    et une phase finale à 8. 631 : un exempté est une place vide (ou « bye ») dont l'autre joueur du match est connu
    et passe au 2e tour (écrit au 2e tour, ou « bye » écrit) ; deux places vides et un nom au 2e tour : ce joueur
    prend la première place, la seconde est exemptée."""
    mods = _modeles(texte)
    sections = [e for t, e in mods if t == 16]
    finales = [e for t, e in mods if t == 8]
    if len(sections) != n // 16 or not finales:
        return None
    fin = finales[0]
    joueurs, gagnants, byes = [], {}, []
    R = n.bit_length() - 1
    for s, e in enumerate(sections):
        for k in range(8):                          # les 8 matchs du 1er tour de la section
            absent = (None, False, None, 'vide')
            a, b, suivant = e.get((1, 2 * k + 1), absent), e.get((1, 2 * k + 2), absent), e.get((2, k + 1), absent)
            base = 16 * s + 2 * k
            if a[3] and b[3] and suivant[0]:        # deux places vides, le joueur déjà au 2e tour
                joueurs += [(suivant[0], suivant[2] or a[2]), (None, None)]
                byes.append(base + 1)
                gagnants[(0, base // 2)] = suivant[0]
                continue
            joueurs += [(a[0], a[2]), (b[0], b[2])]
            for x, y, place in ((a, b, base), (b, a, base + 1)):
                if y[0] and not y[3] and (x[3] == 'bye' or (x[3] == 'vide' and suivant[0] == y[0])):
                    byes.append(place)
                    gagnants[(0, base // 2)] = y[0]
        for q in (2, 3, 4):                         # RD2 = vainqueurs du 1er tour, RD3 du 2e, RD4 du 3e
            r = q - 2
            par_section = 16 >> (r + 1)
            for k in range(1, par_section + 1):
                nom = e.get((q, k), (None,))[0]
                if nom:
                    gagnants[(r, s * par_section + k - 1)] = nom
    for q in (1, 2, 3):                             # quarts = vainqueurs des 8es, demies, finale
        for k in range(1, (8 >> (q - 1)) + 1):
            nom = fin.get((q, k), (None,))[0]
            if nom:
                gagnants[(q + R - 5, k - 1)] = nom      # 636 : 128 places → tours 3, 4, 5 (comme avant 631) ; 64 → 2, 3, 4
    for k in (1, 2):                                # champion : en gras dans la finale
        nom, gras = fin.get((3, k), (None, False))[:2]
        if nom and gras:
            gagnants[(R - 1, 0)] = nom
    return {'joueurs': joueurs, 'gagnants': gagnants, 'byes': sorted(set(byes))}



def _cmp(n):
    return re.sub(r'[^a-z]', '', _sans_accents(n).lower())


def gagnants_par_place(tab):
    """{(tour, match): place du vainqueur 0-127} ; un nom qui n'est pas l'un des deux joueurs possibles est ignoré."""
    places = {}
    noms = [_cmp(n) if n else None for n, _ in tab['joueurs']]
    for (r, m), nom in tab['gagnants'].items():
        lo, hi = m << (r + 1), (m + 1) << (r + 1)
        if hi > len(noms):                          # 636 : jamais hors du tableau (page mal lue)
            continue
        cands = [i for i in range(lo, hi) if noms[i] and noms[i] == _cmp(nom)]
        if len(cands) == 1:
            places[(r, m)] = cands[0]
    # cohérence : un vainqueur doit avoir gagné les tours d'avant
    ok = {}
    for (r, m), i in sorted(places.items()):
        if r == 0 or ok.get((r - 1, i >> r)) == i:
            ok[(r, m)] = i
    return ok


def _brut(titre, timeout):
    url = 'https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode({'title': titre.replace(' ', '_'), 'action': 'raw'})
    req = urllib.request.Request(url, headers={'User-Agent': 'GameSetAlgo/1.0 (+https://gamesetalgo.com)'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def redirection(texte):
    """638 (sonde 2026 : Canada, Madrid, Paris « page trouvée, aucun modèle ») — « #REDIRECT [[Titre]] » → Titre."""
    m = re.match(r'\s*#(?:REDIRECT|REDIRECTION)\s*\[\[([^\]|#]+)', texte or '', re.I)
    return m.group(1).strip() if m else None


def lire_tableau(titre, timeout=30, sauts=2):
    try:
        texte = _brut(titre, timeout)
        for _ in range(sauts):                      # 638 : le titre usuel redirige vers le nom commercial du tournoi
            cible = redirection(texte)
            if not cible:
                break
            texte = _brut(cible, timeout)
        return None if redirection(texte) else texte
    except Exception as e:  # noqa: BLE001 — page absente (pas encore créée) : on attend
        # 1033 (sonde 2026 : deux « non lue (HTTPError) » sans nom entre Pékin et Shanghai) : c'était un titre de rechange
        # absent (404) avant le bon — normal, on se tait. Toute autre erreur dit quel titre (nom du tournoi, jamais un
        # joueur) et quel code, pour savoir à qui elle appartient.
        code = getattr(e, 'code', None)
        if code != 404:
            print(f"  page du tableau non lue : « {titre} » ({type(e).__name__}{' ' + str(code) if code else ''})")
        return None


# ---------------------------------------------------------------- calcul exact du tableau

def rencontres(n, r):
    """Paires (i, j) de places qui peuvent se rencontrer au tour r (0 = 1er tour)."""
    taille = 2 << r
    for lo in range(0, n, taille):
        mi = lo + taille // 2
        for i in range(lo, mi):
            for j in range(mi, lo + taille):
                yield i, j


def calculer(n, p, gagnants=None, byes=()):
    """Chances [place][tour atteint 0..R] (0 = au départ, R = titre) ; p(i, j) = % que la place i batte la place j.
    byes : places exemptées (personne : 0 au départ ; leur adversaire passe)."""
    gagnants = gagnants or {}
    R = n.bit_length() - 1
    vides = set(byes)
    P = [[0.0 if i in vides else 1.0] + [0.0] * R for i in range(n)]
    for r in range(R):
        taille = 2 << r
        for lo in range(0, n, taille):
            mi, hi = lo + taille // 2, lo + taille
            g = gagnants.get((r, lo // taille))
            for i in range(lo, hi):
                if g is not None:
                    P[i][r + 1] = 1.0 if i == g else 0.0
                    continue
                if P[i][r] <= 0:
                    continue
                adv = [j for j in (range(mi, hi) if i < mi else range(lo, mi)) if P[j][r] > 0]
                # 631 : personne en face (exempté) : passe au tour suivant
                P[i][r + 1] = P[i][r] * sum(P[j][r] * p(i, j) for j in adv) if adv else P[i][r]
    return P


def forces(paires, iterations=400):
    """Bradley-Terry sur les logits des rencontres calculées : force s_i telle que logit p(i, j) ≈ s_i − s_j."""
    s, voisins = {}, {}
    for (i, j), q in paires.items():
        z = math.log(min(max(q, 1e-4), 1 - 1e-4) / (1 - min(max(q, 1e-4), 1 - 1e-4)))
        voisins.setdefault(i, []).append((j, z))
        voisins.setdefault(j, []).append((i, -z))
        s.setdefault(i, 0.0)
        s.setdefault(j, 0.0)
    for _ in range(iterations):
        for i, L in voisins.items():
            s[i] = sum(s[j] + z for j, z in L) / len(L)
        m = sum(s.values()) / max(len(s), 1)
        for i in s:
            s[i] -= m
    return s


def pre_selection(n, p_elo, gagnants, seuil=SEUIL_RENCONTRE, byes=()):
    """{(i, j): (tour, poids)} des rencontres à calculer par la chaîne : poids (chance que les deux soient là) ≥ seuil,
    selon l'Elo seul. Les rencontres du 1er tour et celles dont les deux joueurs sont déjà qualifiés : toujours.
    631 : jamais avec une place exemptée."""
    P = calculer(n, p_elo, gagnants, byes)
    out = {}
    R = n.bit_length() - 1
    vides = set(byes)
    for r in range(R):
        for i, j in rencontres(n, r):
            if i in vides or j in vides:
                continue
            w = P[i][r] * P[j][r]
            if r == 0 or w >= seuil or w >= 0.999:
                out[(i, j)] = (r, w)
    return out


# ---------------------------------------------------------------- la chaîne de l'algo sur des rencontres choisies

def pourcentages_algo(racine, demandes, tournoi, maintenant, tours=None):
    """demandes : [(nom A, nom B, tour, [tête A, tête B])] → {(nom A, nom B): % que A batte B (version affichée)}.
    Même chaîne que les pages de match ; seuls la liste des matchs, leur tour et leurs têtes de série sont fournis."""
    os.environ.setdefault('SIMULATIONS', '60')          # règle 1 : sans effet sur le % (scores probables seulement)
    sys.path.insert(0, ICI)
    sys.path.insert(0, os.path.join(racine, 'scripts'))
    import pronostics_du_jour as PJ
    base = maintenant.replace(minute=0, second=0, microsecond=0) + dt.timedelta(days=1)
    liste, infos = [], {}
    for k, (a, b, r, tetes) in enumerate(demandes):
        debut = base + dt.timedelta(minutes=k)          # un instant par match : sert de clé au tour et aux têtes
        infos[debut] = ((tours or TOURS)[r], tetes)
        liste.append({'debut': debut, 'debut_utc': debut.isoformat() + '+00:00',
                      'horodatage': {'nature': 'tableau_hypothetique', 'source': 'tableau_tournoi', 'fuseau': 'UTC',
                                     'interpole': False, 'fin_utc': None},
                      'home': a, 'away': b, 'tournoi': tournoi})
    sauve = {k: getattr(PJ, k) for k in ('matchs_a_venir', 'doublons_a_venir', 'tour_du_match', 'entree_du_match',
                                         'pronostic', 'distribution_exacte_du_match')}
    d_exacte = PJ.distribution_exacte_du_match

    def pronostic_leger(p_home, c, sg, pa0, pb0):
        # règle 1 : seul le % sert ici ; la distribution des scores (ancrée sur ce %) n'est pas recalculée
        q = round(min(max(p_home, 0.01), 0.99), 4)
        return {'p_home': q, 'sets': {}, 'scores_probables': [], 'remontee': {'home': 0.0, 'away': 0.0},
                'set1_home': q, 'jeux_moyen': 0.0, 'tiebreak': 0.0}

    def distribution_legere(P, h, a, c, s, sg, p_home, fct=None, pure=False, sigma=None, brut=False):
        if brut:                                        # contrôle de la forme (fantôme) : inchangé
            return d_exacte(P, h, a, c, s, sg, p_home, fct, pure=pure, sigma=sigma, brut=brut)
        return {'scores': [], 'distribution': []}
    import charting_atp_wta as CAW, styles_ajustes as SA, styles_global as SG, statistiques_styles as SS, profils_orientes as PO
    journaux = [(m, m.journaliser) for m in (CAW, SA, SG, SS, PO)]
    try:
        PJ.matchs_a_venir = lambda racine_, maint_, avec_couverture=False: (list(liste), {}) if avec_couverture else list(liste)
        PJ.doublons_a_venir = lambda venir, *a_, **k_: (venir, [])
        PJ.tour_du_match = lambda h, a, debut: (infos.get(debut) or (None, None))[0]
        PJ.entree_du_match = lambda h, a, debut: (infos.get(debut) or (None, None))[1]
        PJ.pronostic = pronostic_leger
        PJ.distribution_exacte_du_match = distribution_legere
        for m, _ in journaux:                           # rien n'est écrit dans les journaux de suivi
            m.journaliser = lambda *a_, **k_: {}
        doc = PJ.construire(racine, maintenant)
    finally:
        for k, f in sauve.items():
            setattr(PJ, k, f)
        for m, f in journaux:
            m.journaliser = f
    out = {}
    for m in doc.get('matchs') or []:
        v = m.get('combinaison') or m.get('simulation') or m.get('stats') or {}
        if v.get('p_home') is not None:
            out[(m['home'], m['away'])] = float(v['p_home'])
    return out


# ---------------------------------------------------------------- 1015 : les qualifications (règle 12)

# période de lecture : du tirage des qualifications (deux jours avant) au lendemain du début du tableau final
QUALIFS = {
    'ao-2027': {'du': '2027-01-09', 'au': '2027-01-18', 'fichier': 'tableau_ao-qualifs',
                'circuits': {
                    'ATP': {'pages': ["2027 Australian Open – Men's singles qualifying"], 'tournoi': 'Australian Open Men Singles'},
                    'WTA': {'pages': ["2027 Australian Open – Women's singles qualifying"], 'tournoi': 'Australian Open Women Singles'}}},
}
QUALIFS_SECTIONS, QUALIFS_PAR_SECTION, QUALIFS_TOURS_N = 16, 8, 3
QUALIFS_PLACES = QUALIFS_SECTIONS * QUALIFS_PAR_SECTION
QUALIFS_CONNUS_MIN = 96            # en dessous : la page existe mais le tirage n'y est pas encore → « attente », rien d'écrit
# noms des tours donnés à la chaîne de l'algo : « qualif » dans le tour = règles des qualifications (2 sets gagnants)
QUALIFS_TOURS = ['Qualification Round 1', 'Qualification Round 2', 'Qualification Final']
QUALIFS_PAIRES_MAX = int(os.environ.get('TABLEAU_QUALIFS_PAIRES_MAX', '300'))   # rencontres calculées par passage, au plus


def _jeux(v):
    """Une case de score (« 7<sup>7</sup> » en gras ou non, « 6{{sup|4}} », « 3r », « w/o ») → (jeux | None, jeu décisif | None, reste)."""
    v = re.sub(r'<!--.*?-->', '', str(v or ''), flags=re.S)
    v = re.sub(r"'{2,}", '', v)
    tb = re.search(r'<sup>\s*(\d+)\s*</sup>|\{\{\s*sup\s*\|\s*(\d+)\s*\}\}', v, re.I)
    base = re.sub(r'<sup>.*?</sup>|\{\{[^{}]*\}\}|<[^>]+>|&nbsp;', '', v, flags=re.I | re.S).strip()
    m = re.match(r'(\d+)', base)
    return (int(m.group(1)) if m else None, int(tb.group(1) or tb.group(2)) if tb else None,
            (base[m.end():] if m else base).strip().lower())


def score_du_match(sa, sb, a_gagne=True):
    """Le score vu du vainqueur (« 6-4 6-7(5) 7-5 », « 6-2 3-0 ab. », « w/o ») ; '' s'il n'est pas lisible."""
    try:
        sets, fin = [], ''
        for k in sorted(set(sa) | set(sb)):
            (ja, ta, ra), (jb, tb, rb) = _jeux(sa.get(k)), _jeux(sb.get(k))
            for r_ in (ra, rb):
                if 'w/o' in r_ or 'wo' == r_:
                    return 'w/o'
                if r_.startswith('r'):                  # « r », « ret. » : abandon
                    fin = ' ab.'
            if ja is None or jb is None:
                continue
            g, p_, tg, tp = (ja, jb, ta, tb) if a_gagne else (jb, ja, tb, ta)
            court = tp if g > p_ else tg                # les points du perdant du jeu décisif
            sets.append(f"{g}-{p_}" + (f"({court})" if court is not None else ''))
        return (' '.join(sets) + fin).strip() if sets else ('ab.' if fin else '')
    except Exception:  # noqa: BLE001 — un score illisible ne bloque jamais le tableau
        return ''


def _modeles_q(texte):
    """Comme _modeles, avec les scores : [(nb équipes, {(tour, rang): {'nom', 'gras', 'tete', 'scores': {set: brut}}})]."""
    out = []
    for m in re.finditer(r'\{\{\s*(\d+)TeamBracket', texte):
        params, _ = _parametres(texte, m.start())
        champs = {}
        for k, v in params:
            x = re.fullmatch(r'RD(\d)-(team|seed)0*(\d+)', k)
            if x:
                champs.setdefault((int(x.group(1)), int(x.group(3))), {})[x.group(2)] = v
                continue
            x = re.fullmatch(r'RD(\d)-score0*(\d+)-(\d)', k)
            if x and v.strip():
                champs.setdefault((int(x.group(1)), int(x.group(2))), {}).setdefault('scores', {})[int(x.group(3))] = v
        equipes = {}
        for cle, c in champs.items():
            nom, gras = nom_equipe(c.get('team'))
            tete = re.sub(r"[^A-Za-z0-9]", '', re.sub(r'<!--.*?-->', '', c.get('seed') or '', flags=re.S)) or None
            equipes[cle] = {'nom': nom, 'gras': gras, 'tete': tete, 'scores': c.get('scores') or {}}
        out.append((int(m.group(1)), equipes))
    return out


def lire_qualifs(texte):
    """Le tableau des qualifications : {'joueurs': [(nom | None, tête | None)] × 128 dans l'ordre du tableau,
    'gagnants': {(tour 0-2, n° du match): nom}, 'scores': {(tour, n° du match): score vu du vainqueur}} ; None si la
    page n'a pas exactement 16 tableaux de 8 (un par qualifié). Vainqueur d'un match : son nom au tour suivant, sinon
    le seul des deux écrit en gras ; au dernier tour (le qualifié) : le nom en gras."""
    if not texte:
        return None
    sections = [e for t, e in _modeles_q(texte) if t == QUALIFS_PAR_SECTION]
    if len(sections) != QUALIFS_SECTIONS:
        return None
    vide = {'nom': None, 'gras': False, 'tete': None, 'scores': {}}
    joueurs, gagnants, scores = [], {}, {}
    for s, e in enumerate(sections):
        for k in range(1, QUALIFS_PAR_SECTION + 1):
            x = e.get((1, k), vide)
            joueurs.append((x['nom'], x['tete']))
        for q in (1, 2, 3):                                 # RD1 : 4 matchs, RD2 : 2, RD3 : 1
            r, par_section = q - 1, QUALIFS_PAR_SECTION >> q
            for k in range(1, par_section + 1):
                a, b = e.get((q, 2 * k - 1), vide), e.get((q, 2 * k), vide)
                if not a['nom'] or not b['nom']:
                    continue
                suivant = e.get((q + 1, k), vide)['nom'] if q < 3 else None
                g = None
                if suivant and _cmp(suivant) in (_cmp(a['nom']), _cmp(b['nom'])):
                    g = a if _cmp(suivant) == _cmp(a['nom']) else b
                elif a['gras'] != b['gras']:
                    g = a if a['gras'] else b
                if g is None:
                    continue
                m = s * par_section + k - 1
                gagnants[(r, m)] = g['nom']
                sc = score_du_match(a['scores'], b['scores'], g is a)
                if sc:
                    scores[(r, m)] = sc
    return {'joueurs': joueurs, 'gagnants': gagnants, 'scores': scores}


def qualifs_publiques(tab, texte):
    """(places, avance, scores) — le tirage des qualifications et ses résultats, publics : aucun %."""
    gag = gagnants_par_place(tab)
    places, avance = places_publiques(tab, set(), gag, pays_du_tableau(texte), QUALIFS_PLACES)
    scores = {f'{r}-{m}': tab['scores'][(r, m)] for (r, m) in sorted(gag) if tab['scores'].get((r, m))}
    return places, avance, scores, gag


def _section_de(r, m):
    """(section, n° du match dans la section) du match m du tour r des qualifications."""
    par_section = QUALIFS_PAR_SECTION >> (r + 1)
    return m // par_section, m % par_section


def circuit_qualifs(racine, circuit, conf, texte, cache, maintenant, budget, p_elo=None, algo=None):
    """Renvoie (bloc publié complet, nombre de rencontres calculées ce passage). cache : modifié sur place.
    « attente » tant que le tirage n'est pas sur la page ; sinon le tirage public et, pour chaque section dont les 8
    noms sont connus et les rencontres calculées, les chances de chaque joueur (2e tour, 3e tour, qualifié)."""
    tab = lire_qualifs(texte) if texte else None
    if not tab or sum(1 for n, _ in tab['joueurs'] if n) < QUALIFS_CONNUS_MIN:
        return {'statut': 'attente'}, 0
    noms = [n for n, _ in tab['joueurs']]
    tetes = [t for _, t in tab['joueurs']]
    places_, avance, scores, gag = qualifs_publiques(tab, texte)
    N = QUALIFS_PAR_SECTION
    p_elo = p_elo or elo_rapide(racine, circuit, conf.get('surface') or 'Hard', False)
    locaux, besoins = {}, {}
    for s in range(QUALIFS_SECTIONS):
        base = N * s
        if any(not noms[base + k] for k in range(N)):
            continue
        g_loc = {}
        for (r, m), i in gag.items():
            sec, m_loc = _section_de(r, m)
            if sec == s:
                g_loc[(r, m_loc)] = i - base
        locaux[s] = g_loc
        besoins[s] = pre_selection(N, lambda i, j, b=base: p_elo(noms[b + i], noms[b + j]), g_loc)
    a_faire = [(w, r, s, i, j) for s, B in besoins.items() for (i, j), (r, w) in B.items()
               if not cache.get(cle_paire(noms[N * s + i], noms[N * s + j]))
               or (cache[cle_paire(noms[N * s + i], noms[N * s + j])].get('p') is None
                   and cache[cle_paire(noms[N * s + i], noms[N * s + j])].get('le', '') < (maintenant - dt.timedelta(hours=FRAIS_H)).isoformat())]
    a_faire.sort(key=lambda x: (x[1], -x[0], x[2]))         # d'abord les matchs du 1er tour, puis les plus probables
    a_faire = a_faire[:max(0, min(budget, QUALIFS_PAIRES_MAX))]
    calc = 0
    if a_faire:
        demandes = [(noms[N * s + i], noms[N * s + j], r, [tetes[N * s + i], tetes[N * s + j]]) for _, r, s, i, j in a_faire]
        res = (algo or pourcentages_algo)(racine, demandes, conf['tournoi'], maintenant, QUALIFS_TOURS)
        attendues = {}
        for a, b, _r, _t in demandes:                       # 996 : le % est rangé sous les noms du tableau
            attendues.setdefault((_cle_nom(a), _cle_nom(b)), (a, b))
        rendues = set()
        for (a, b), q in (res or {}).items():
            if (_cle_nom(a), _cle_nom(b)) in attendues:
                a, b = attendues[(_cle_nom(a), _cle_nom(b))]
            elif (_cle_nom(b), _cle_nom(a)) in attendues:
                a, b = attendues[(_cle_nom(b), _cle_nom(a))]
                q = 1 - q
            else:
                continue
            cache[cle_paire(a, b)] = {'p': round(q if a <= b else 1 - q, 5), 'le': maintenant.isoformat(timespec='seconds')}
            rendues.add(cle_paire(a, b))
            calc += 1
        for a, b, _r, _t in demandes:                       # règle 10 : demandée, pas rendue par la chaîne
            k = cle_paire(a, b)
            x = cache.get(k) or {}
            if k not in rendues and x.get('p') is None:
                cache[k] = {'p': None, 'essais': int(x.get('essais') or 0) + 1, 'le': maintenant.isoformat(timespec='seconds')}
    sections, manquantes, n_algo, n_besoin = [], 0, 0, 0
    for s in range(QUALIFS_SECTIONS):
        base = N * s
        if s not in besoins:
            sections.append({'s': s, 'attente': True})
            continue
        connues, en_attente = {}, 0
        for (i, j) in besoins[s]:
            a, b = noms[base + i], noms[base + j]
            q = p_lu(cache, a, b)
            if q is not None:
                connues[(i, j)] = q
            elif not (cache.get(cle_paire(a, b)) or {}).get('essais'):
                en_attente += 1
        n_besoin += len(besoins[s])
        n_algo += len(connues)
        manquantes += en_attente
        if en_attente:                                      # pas encore calculée : aucune chance publiée pour la section
            sections.append({'s': s, 'attente': True})
            continue
        f = forces(connues)

        def p(i, j, connues=connues, f=f, base=base):
            if (i, j) in connues:
                return connues[(i, j)]
            if (j, i) in connues:
                return 1 - connues[(j, i)]
            if i in f and j in f:
                return 1 / (1 + math.exp(-(f[i] - f[j])))
            return p_elo(noms[base + i], noms[base + j])
        P = calculer(N, p, locaux[s])
        J = [{'n': noms[base + i], 't': tetes[base + i], 'i': base + i, 'p': [round(100 * P[i][r], 1) for r in (1, 2, 3)],
              'e': _elimine(i, locaux[s])} for i in range(N)]
        J.sort(key=lambda x: (-x['p'][2], -x['p'][1], -x['p'][0], x['i']))
        sections.append({'s': s, 'joueurs': J})
    return {'statut': 'pret' if manquantes == 0 else 'partiel', 'places': places_, 'avance': avance, 'scores': scores,
            'sections': sections, 'qualifies': sum(1 for v in avance if v >= QUALIFS_TOURS_N),
            'empreinte': sorted('%d-%d-%d' % (r, m, i) for (r, m), i in gag.items()),
            'calcul': {'rencontres': n_besoin, 'algo': n_algo, 'manquantes': manquantes, 'ce_passage': calc}}, calc


def libre_qualifs(complet):
    """Version publique des qualifications : le tirage, les résultats, et les trois joueurs les plus proches de se
    qualifier (parmi ceux qui ne le sont pas encore) ; jamais les chances de chaque section."""
    out = {k: v for k, v in complet.items() if k != 'circuits'}
    out['circuits'] = {}
    for c, b in (complet.get('circuits') or {}).items():
        bb = {k: v for k, v in b.items() if k in ('statut', 'places', 'avance', 'scores', 'qualifies')}
        cands = [j for s in (b.get('sections') or []) for j in (s.get('joueurs') or []) if not j.get('e') and j['p'][2] < 100]
        cands.sort(key=lambda j: (-j['p'][2], j['i']))
        if cands:
            bb['top'] = [{'n': j['n'], 't': j['t'], 'q': j['p'][2]} for j in cands[:3]]
        out['circuits'][c] = bb
    out['complet'] = False
    return out


def noter_journal_qualifs(racine, cle, lib, maintenant, periode=None):
    """Le tirage des qualifications et ses résultats (publics : places, tours gagnés, scores — aucun %) dans
    algo/tableau_journal.json, clé « _qualifs », pour les pages du tournoi. Dans les dates des qualifications seulement
    (996 : un essai forcé n'écrit jamais dans le fichier public)."""
    jour = maintenant.date().isoformat()
    if periode and not (periode[0] <= jour <= periode[1]):
        return False
    tirage = {c: {'places': b['places'], 'avance': b.get('avance') or [], 'scores': b.get('scores') or {}, 'statut': b.get('statut')}
              for c, b in (lib.get('circuits') or {}).items() if b.get('places')}
    if not tirage:
        return False
    chemin = os.path.join(racine, JOURNAL)
    try:
        with open(chemin, encoding='utf-8') as f:
            J = json.load(f)
    except (OSError, ValueError):
        J = {}
    J.setdefault('_qualifs', {})[cle] = tirage
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, 'w', encoding='utf-8') as f:
        json.dump(J, f, ensure_ascii=False, indent=1, sort_keys=True)
    return True


def qualifs_actives(q, maintenant):
    return os.environ.get('TABLEAU_QUALIFS_FORCER') == '1' or q['du'] <= maintenant.date().isoformat() <= q['au']


def passer_qualifs(racine, t, cf, maintenant, budget):
    """Un passage des qualifications d'un tournoi (règle 12) : lit les deux pages, calcule au plus « budget »
    rencontres, publie au coffre et note le tirage public dans le journal. Renvoie le nombre de rencontres calculées.
    Rien n'est écrit tant qu'aucun tirage n'est lu, ni si rien n'a changé depuis le dernier passage."""
    q = QUALIFS.get(t['cle'])
    if not q or not qualifs_actives(q, maintenant):
        return 0
    cle_cache = f"prive/tableau/{t['cle']}_qualifs_rencontres.json"
    cle_site, cle_libre = f"site/algo/{q['fichier']}.json", f"site/algo/{q['fichier']}_libre.json"
    cache = _lire_json(cf, cle_cache) or {}
    cache_avant = _json(cache)
    doc = {'tournoi': t['cle'], 'nom': t['nom'], 'genere_le': maintenant.isoformat(timespec='seconds') + 'Z',
           'tours': ['q2', 'q3', 'qualifie'], 'source_tableau': 'Wikipédia (tableau officiel recopié)', 'circuits': {}, 'complet': True}
    total = 0
    for c, conf in q['circuits'].items():
        bloc, n = circuit_qualifs(racine, c, conf, texte_du_tableau(conf), cache.setdefault(c, {}), maintenant, budget - total)
        total += n
        doc['circuits'][c] = bloc
        k = bloc.get('calcul') or {}
        print(f"  qualifications {c} : {bloc['statut']} · qualifiés {bloc.get('qualifies', 0)}/{QUALIFS_SECTIONS} · rencontres "
              f"{k.get('rencontres', 0)} · calculées par l'algo {k.get('algo', 0)} (dont {k.get('ce_passage', 0)} ce passage)")
    if total or _json(cache) != cache_avant:
        cf.put(cle_cache, _json(cache), content_type='application/json')
    if not any(b.get('places') for b in doc['circuits'].values()):
        print(f"Qualifications {t['cle']} : tirage pas encore lu, rien de publié.")
        return total
    avant = _lire_json(cf, cle_site) or {}
    def fond(d):                                     # ce qui compte : tout sauf l'heure et le compte du passage
        d = json.loads(_json(d).decode('utf-8'))
        d.pop('genere_le', None)
        for bloc in (d.get('circuits') or {}).values():
            (bloc.get('calcul') or {}).pop('ce_passage', None)
        return d
    if avant and fond(avant) == fond(doc):
        print(f"Qualifications {t['cle']} : rien de nouveau, publication inchangée.")
        return total
    cf.put(cle_site, _json(doc), content_type='application/json')
    cf.put(cle_libre, _json(libre_qualifs(doc)), content_type='application/json')
    noter_journal_qualifs(racine, t['cle'], libre_qualifs(doc), maintenant, (q['du'], q['au']))
    print(f"Qualifications {t['cle']} publiées.")
    return total


# ---------------------------------------------------------------- coffre

class CoffreLocal:
    def __init__(self, dossier):
        self.dossier = dossier

    def get(self, cle):
        try:
            with open(os.path.join(self.dossier, cle), 'rb') as f:
                return f.read()
        except OSError:
            return None

    def put(self, cle, data, content_type=None):
        p = os.path.join(self.dossier, cle)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(data)


def coffre(racine):
    if os.environ.get('TABLEAU_COFFRE_LOCAL'):
        return CoffreLocal(os.environ['TABLEAU_COFFRE_LOCAL'])
    sys.path.insert(0, os.path.join(racine, 'scripts'))
    import r2_io
    return r2_io.client(quiet=True)


def _lire_json(cf, cle):
    try:
        b = cf.get(cle)
        return json.loads(b.decode('utf-8')) if b else None
    except (ValueError, AttributeError):
        return None


def _json(d):
    return json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


# ---------------------------------------------------------------- un circuit

def cle_paire(a, b):
    return a + ' | ' + b if a <= b else b + ' | ' + a


def _sans_accents(x):
    return ''.join(c for c in unicodedata.normalize('NFD', str(x)) if unicodedata.category(c) != 'Mn')


def _cle_nom(n):
    """996 : un nom sans accents ni ponctuation, mots triés (« Félix Auger-Aliassime » = « Auger Aliassime Felix »)."""
    return ' '.join(sorted(re.findall(r'[a-z]+', _sans_accents(n).lower())))


def p_lu(cache, a, b):
    """% que a batte b lu dans le cache (stocké pour le nom le plus petit des deux)."""
    x = cache.get(cle_paire(a, b))
    if not x or x.get('p') is None:                 # 996 : essai sans réponse de la chaîne (règle 10) : pas de %
        return None
    return x['p'] if a <= b else 1 - x['p']


def elo_rapide(racine, circuit, surface='Hard', cinq_sets=True):
    """p Elo seul (règle 4, pré-sélection) ; 5 sets chez les hommes : favori un peu plus net. 631 : surface du tournoi,
    et 3 sets hors Grand Chelem."""
    sys.path.insert(0, ICI)
    import elo as E
    etat = E.migrer_etat(json.load(open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8')))
    elo = E.Elo.importer(etat['joueurs'], etat.get('options'))
    alias = dict(etat.get('alias') or {})
    k = 1.25 if circuit == 'ATP' and cinq_sets else 1.0

    def p(a, b):
        q = elo.proba(alias.get(E.cle(a), E.cle(a)), alias.get(E.cle(b), E.cle(b)), surface)
        q = min(max(q, 1e-6), 1 - 1e-6)
        return 1 / (1 + math.exp(-k * math.log(q / (1 - q))))
    return p


def un_circuit(racine, circuit, conf, texte, cache, maintenant, budget, p_elo=None, algo=None):
    """Renvoie (bloc publié complet, nombre de rencontres calculées ce passage). cache : modifié sur place."""
    taille = int(conf.get('taille') or 128)
    N = places(taille)
    tours, atteint = tours_de(N)
    tab = lire_wikitext(texte, N) if texte else None
    if not tab:
        return {'statut': 'attente'}, 0
    noms = [n for n, _ in tab['joueurs']]
    byes = set(tab.get('byes') or [])
    if len(noms) != N or len(byes) != N - taille or any(not n for i, n in enumerate(noms) if i not in byes):
        places_ = [n for i, n in enumerate(noms) if n and i not in byes]
        bloc = {'statut': 'incomplet', 'connus': len(places_)}
        if len(places_) >= taille - INSCRITS_ATTENTE_MAX:                 # 734 : règle 9, le tableau tiré, sans aucun %
            bloc['inscrits'] = sorted(set(places_), key=lambda n: (_sans_accents(n).lower(), n))
            if len(noms) == N:                                            # 1001, règle 11 : le tirage officiel, public
                try:
                    bloc['places'], bloc['avance'] = places_publiques(tab, byes, gagnants_par_place(tab), pays_du_tableau(texte), N)
                except Exception:  # noqa: BLE001 — jamais bloquant
                    pass
        return bloc, 0
    tetes = [t for _, t in tab['joueurs']]
    gag = gagnants_par_place(tab)
    p_elo = p_elo or elo_rapide(racine, circuit, conf.get('surface') or 'Hard', bool(conf.get('cinq_sets', True)))
    besoin = pre_selection(N, lambda i, j: p_elo(noms[i], noms[j]), gag, byes=byes)
    limite = (maintenant - dt.timedelta(hours=FRAIS_H)).isoformat()
    a_faire = [(w, i, j, r) for (i, j), (r, w) in besoin.items()
               if not cache.get(cle_paire(noms[i], noms[j])) or cache[cle_paire(noms[i], noms[j])].get('le', '') < limite]
    # d'abord les rencontres jamais calculées, puis les plus probables
    a_faire.sort(key=lambda x: (cache.get(cle_paire(noms[x[1]], noms[x[2]])) is not None, -x[0]))
    a_faire = a_faire[:budget]
    calc = 0
    if a_faire:
        demandes = [(noms[i], noms[j], r, [tetes[i], tetes[j]]) for _, i, j, r in a_faire]
        res = (algo or pourcentages_algo)(racine, demandes, conf['tournoi'], maintenant, tours) if not algo else \
            algo(racine, demandes, conf['tournoi'], maintenant)
        # 996 : la chaîne peut rendre un nom écrit autrement que celui du tableau (accents, ordre des mots) : le % est
        # alors rangé sous les noms DEMANDÉS (ceux du tableau), sinon il n'était jamais retrouvé.
        attendues = {}
        for a, b, _r, _t in demandes:
            attendues.setdefault((_cle_nom(a), _cle_nom(b)), (a, b))
        rendues = set()
        for (a, b), q in res.items():
            if (_cle_nom(a), _cle_nom(b)) in attendues:
                a, b = attendues[(_cle_nom(a), _cle_nom(b))]
            elif (_cle_nom(b), _cle_nom(a)) in attendues:
                a, b = attendues[(_cle_nom(b), _cle_nom(a))]
                q = 1 - q
            pa = q if a <= b else 1 - q
            cache[cle_paire(a, b)] = {'p': round(pa, 5), 'le': maintenant.isoformat(timespec='seconds')}
            rendues.add(cle_paire(a, b))
            calc += 1
        for a, b, _r, _t in demandes:                # 996, règle 10 : demandée, pas rendue par la chaîne
            k = cle_paire(a, b)
            x = cache.get(k) or {}
            if k not in rendues and x.get('p') is None:
                cache[k] = {'p': None, 'essais': int(x.get('essais') or 0) + 1, 'le': maintenant.isoformat(timespec='seconds')}
    connues = {}
    for (i, j) in besoin:
        q = p_lu(cache, noms[i], noms[j])
        if q is not None:
            connues[(i, j)] = q
    s = forces(connues)
    repli = {'n': 0}

    def p(i, j):
        if (i, j) in connues:
            return connues[(i, j)]
        if (j, i) in connues:
            return 1 - connues[(j, i)]
        repli['n'] += 1
        if i in s and j in s:
            return 1 / (1 + math.exp(-(s[i] - s[j])))
        return p_elo(noms[i], noms[j])
    P = calculer(N, p, gag, byes)
    R = N.bit_length() - 1
    sans_algo = sum(1 for (i, j) in besoin if (i, j) not in connues            # 996, règle 10
                    and (cache.get(cle_paire(noms[i], noms[j])) or {}).get('essais'))
    manquantes = sum(1 for k in besoin if k not in connues) - sans_algo
    tour = next((r for r in range(R) if any((r, m) not in gag for m in range((N // 2) >> r))), R)
    joueurs = []
    for i in range(N):
        if i in byes:
            continue
        joueurs.append({'n': noms[i], 't': tetes[i], 'p': [round(100 * P[i][r], 1) for r in range(1, R + 1)],
                        'e': _elimine(i, gag), 'i': i})   # 855 : la place dans le tableau (vidéo du tableau simulé)
    joueurs.sort(key=lambda x: tuple(-v for v in x['p'][::-1][:4]) + (x['n'],))
    pl, av = places_publiques(tab, byes, gag, pays_du_tableau(texte), N)       # 1001, règle 11
    return {'statut': 'pret' if manquantes == 0 else 'partiel', 'tour': tours[tour] if tour < R else 'termine',
            'tours': atteint, 'taille': taille, 'places': pl, 'avance': av,
            'joueurs': joueurs, 'empreinte': sorted('%d-%d-%d' % (r, m, i) for (r, m), i in gag.items()),
            'calcul': {'rencontres': len(besoin), 'algo': len(connues), 'manquantes': manquantes,
                       'repli': repli['n'], 'ce_passage': calc, 'sans_algo': sans_algo}}, calc


def _elimine(i, gag):
    for (r, m), g in gag.items():
        if (i >> (r + 1)) == m and g != i:
            return True
    return False


def libre(complet):
    """Version publique : top 3 de chaque circuit, chances de titre seulement."""
    out = {k: v for k, v in complet.items() if k != 'circuits'}
    out['circuits'] = {}
    for c, b in (complet.get('circuits') or {}).items():
        bb = {k: v for k, v in b.items() if k in ('statut', 'tour', 'connus', 'tours', 'taille', 'inscrits', 'places', 'avance')}   # 734 : + inscrits ; 1001 : + tirage public
        if b.get('joueurs'):
            bb['joueurs'] = [{'n': j['n'], 't': j['t'], 'titre': j['p'][-1]} for j in b['joueurs'][:3]]
            bb['total'] = len(b['joueurs'])
        out['circuits'][c] = bb
    out['complet'] = False
    return out


JOURNAL = os.path.join('algo', 'tableau_journal.json')


def noter_journal(racine, cle, lib, maintenant, periode=None):
    """742 (actus du tournoi) : chaque jour (UTC), le top 3 PUBLIC de chaque circuit (le même que la version libre :
    nom, tête de série, chances de titre) et le tour en cours. Le dernier passage du jour l'emporte. Rien d'autre :
    le tableau complet reste réservé (coffre R2, jamais dans le dépôt). algo/tableau_journal.json, commité par le
    workflow quotidien ; lu par scripts/actus_gc.py (qui monte, qui descend)."""
    chemin = os.path.join(racine, JOURNAL)
    jour = maintenant.date().isoformat()
    # 996 : jamais hors des dates du tournoi (periode = (du, au)). Un passage forcé (TABLEAU_FORCER : essai, test)
    # écrivait un faux top 3 dans le fichier public, et l'actu « le tableau est connu » sortait avec lui.
    if periode and not (periode[0] <= jour <= periode[1]):
        return False
    try:
        with open(chemin, encoding='utf-8') as f:
            J = json.load(f)
    except (OSError, ValueError):
        J = {}
    lignes, tirage = {}, {}
    for c, b in (lib.get('circuits') or {}).items():
        top = [[j['n'], j.get('t'), j['titre']] for j in (b.get('joueurs') or [])[:3]]
        if top:
            lignes[c] = {'tour': b.get('tour'), 'statut': b.get('statut'), 'top': top}
        if b.get('places'):                              # 1001, règle 11 : le tirage officiel et les tours gagnés
            tirage[c] = {'places': b['places'], 'avance': b.get('avance') or [], 'taille': b.get('taille') or len(b['places']),
                         'tour': b.get('tour'), 'statut': b.get('statut')}
    if not lignes and not tirage:
        return False
    if lignes:
        J.setdefault(cle, {})[jour] = lignes
    if tirage:
        J.setdefault('_tableaux', {})[cle] = tirage
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, 'w', encoding='utf-8') as f:
        json.dump(J, f, ensure_ascii=False, indent=1, sort_keys=True)
    return True


def texte_du_tableau(conf):
    """631 : le premier titre de page qui existe (AO : 'page' ; autres : 'pages')."""
    for titre in conf.get('pages') or [conf['page']]:
        x = lire_tableau(titre)
        if x:
            return x
    return None


def conf_circuit(t, c):
    """Taille, surface et format (5 sets : hommes en Grand Chelem) d'un tableau, pour un_circuit."""
    conf = dict(t['circuits'][c])
    conf.setdefault('taille', 128)
    conf.setdefault('surface', t.get('surface') or 'Hard')
    conf.setdefault('cinq_sets', c == 'ATP' and (t.get('grand_chelem', True) if 'surface' in t else True))
    return conf


def sonde(racine, annee='2026', tournois=None):
    """631 : lit l'édition « annee » de chaque tableau et n'affiche que des comptes (journal public : jamais un nom)."""
    for t in tournois or TOURNOIS:
        for c in t['circuits']:
            conf = conf_circuit(t, c)
            N, ok, lu = places(conf['taille']), None, None
            for titre in [x.replace('2027', str(annee)) for x in (conf.get('pages') or [conf['page']])]:
                x = lire_tableau(titre)
                if x:
                    try:
                        ok, lu = titre.split(' – ')[0], lire_wikitext(x, N)
                    except Exception as e:  # noqa: BLE001 — 636 : un tableau illisible ne bloque pas les autres
                        ok, lu = titre, None
                        print(f"SONDE {t['cle']} {c} : erreur de lecture ({type(e).__name__})")
                    break
            if not ok:
                print(f"SONDE {t['cle']} {c} : page introuvable")
                continue
            if not lu:
                mods = {}
                for n_, _ in _modeles(x):
                    mods[n_] = mods.get(n_, 0) + 1
                vu = ', '.join(f"{v}×{k}" for k, v in sorted(mods.items(), reverse=True)) or 'aucun'
                print(f"SONDE {t['cle']} {c} : page trouvée, tableau NON LU (attendu {N // 16}×16 et 1×8 ; modèles vus : {vu})")
                continue
            try:
                gag = gagnants_par_place(lu)
            except Exception as e:  # noqa: BLE001
                print(f"SONDE {t['cle']} {c} : erreur sur les vainqueurs ({type(e).__name__})")
                continue
            byes = set(lu['byes'])
            nommes = sum(1 for i, (n, _) in enumerate(lu['joueurs']) if n and i not in byes)
            R = N.bit_length() - 1
            verdict = 'OK' if len(byes) == N - conf['taille'] and nommes == conf['taille'] else 'À VÉRIFIER'
            print(f"SONDE {t['cle']} {c} : {verdict} · {N} places · joueurs lus {nommes}/{conf['taille']} · exemptés {len(byes)}"
                  f"/{N - conf['taille']} · vainqueurs lus {len(lu['gagnants'])} (cohérents {len(gag)}) · champion "
                  f"{'trouvé' if (R - 1, 0) in gag else 'non trouvé'}")
    for t in tournois or TOURNOIS:                   # 1015 : les qualifications (règle 12), comptes seulement
        for c, conf in ((QUALIFS.get(t['cle']) or {}).get('circuits') or {}).items():
            lu = None
            for titre in [x.replace('2027', str(annee)) for x in conf['pages']]:
                x = lire_tableau(titre)
                if x:
                    try:
                        lu = lire_qualifs(x)
                        _pl, av, sc, gag = qualifs_publiques(lu, x) if lu else (None, [], {}, {})
                    except Exception as e:  # noqa: BLE001
                        lu = None
                        print(f"SONDE {t['cle']} {c} qualifications : erreur de lecture ({type(e).__name__})")
                    break
            else:
                print(f"SONDE {t['cle']} {c} qualifications : page introuvable")
                continue
            if not lu:
                mods = {}
                for n_, _ in _modeles(x):
                    mods[n_] = mods.get(n_, 0) + 1
                vu = ', '.join(f"{v}×{k}" for k, v in sorted(mods.items(), reverse=True)) or 'aucun'
                print(f"SONDE {t['cle']} {c} qualifications : page trouvée, tableau NON LU (attendu {QUALIFS_SECTIONS}×{QUALIFS_PAR_SECTION} ; modèles vus : {vu})")
                continue
            nommes, qualifies = sum(1 for n, _ in lu['joueurs'] if n), sum(1 for v in av if v >= QUALIFS_TOURS_N)
            verdict = 'OK' if nommes == QUALIFS_PLACES and qualifies == QUALIFS_SECTIONS and len(gag) == QUALIFS_PLACES - QUALIFS_SECTIONS else 'À VÉRIFIER'
            print(f"SONDE {t['cle']} {c} qualifications : {verdict} · joueurs lus {nommes}/{QUALIFS_PLACES} · vainqueurs lus "
                  f"{len(lu['gagnants'])} (cohérents {len(gag)}/{QUALIFS_PLACES - QUALIFS_SECTIONS}) · qualifiés {qualifies}/{QUALIFS_SECTIONS} · scores lus {len(sc)}")
    return 0


def actif(t, maintenant):
    return os.environ.get('TABLEAU_FORCER') == '1' or t['du'] <= maintenant.date().isoformat() <= t['au']


def main(argv):
    racine = os.path.abspath(argv[1] if len(argv) > 1 else '.')
    if '--sonde' in argv:                                        # 631 : vérification de la lecture, comptes seulement
        k = argv.index('--sonde')
        return sonde(racine, argv[k + 1] if len(argv) > k + 1 else '2026')
    maintenant = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    for t in TOURNOIS:
        if not actif(t, maintenant):
            print(f"Tableau {t['cle']} : hors période ({t['du']} → {t['au']}), rien à faire.")
            continue
        cf = coffre(racine)
        if cf is None:
            print('::warning::coffre R2 indisponible : tableau non calculé')
            return 0
        cle_cache = f"prive/tableau/{t['cle']}_rencontres.json"
        cle_site, cle_libre = f"site/algo/{t['fichier']}.json", f"site/algo/{t['fichier']}_libre.json"
        cache = _lire_json(cf, cle_cache) or {}
        cache_avant = _json(cache)
        avant = _lire_json(cf, cle_site) or {}
        textes = {c: texte_du_tableau(conf) for c, conf in t['circuits'].items()}
        budget = PAIRES_MAX
        doc = {'tournoi': t['cle'], 'nom': t['nom'], 'genere_le': maintenant.isoformat(timespec='seconds') + 'Z',
               'tours': ATTEINT, 'source_tableau': 'Wikipédia (tableau officiel recopié)', 'circuits': {}, 'complet': True}
        t0 = time.time()
        for c in t['circuits']:
            bloc, n = un_circuit(racine, c, conf_circuit(t, c), textes[c], cache.setdefault(c, {}), maintenant, budget)
            budget -= n
            doc['circuits'][c] = bloc
            k = bloc.get('calcul') or {}
            print(f"  {c} : {bloc['statut']} · rencontres {k.get('rencontres', 0)} · calculées par l'algo {k.get('algo', 0)}"
                  f" (dont {k.get('ce_passage', 0)} ce passage) · repli {k.get('repli', 0)}"
                  f" · sans réponse de l'algo {k.get('sans_algo', 0)}")
            if k.get('sans_algo'):                    # 996 : à vérifier (nom du tableau non rapproché ?), jamais un nom ici
                print(f"::warning::tableau {t['cle']} {c} : {k['sans_algo']} rencontre(s) sans % de l'algo (repli utilisé)")
        try:                                         # 1015, règle 12 : les qualifications, jamais bloquant
            passer_qualifs(racine, t, cf, maintenant, budget)
        except Exception as x:  # noqa: BLE001
            print(f"::warning::qualifications {t['cle']} non calculées ({type(x).__name__})")
        cle_m = lambda b: (b.get('empreinte'), b.get('statut'), b.get('connus'))   # 734 : + places connues (inscrits)
        meme = all(cle_m(doc['circuits'][c]) == cle_m((avant.get('circuits') or {}).get(c, {})) for c in doc['circuits'])
        age_h = 1e9
        try:
            age_h = (maintenant - dt.datetime.fromisoformat(avant['genere_le'].rstrip('Z'))).total_seconds() / 3600
        except (KeyError, ValueError, AttributeError):
            pass
        calc = sum((b.get('calcul') or {}).get('ce_passage', 0) for b in doc['circuits'].values())
        if calc or _json(cache) != cache_avant:      # 996 : les essais sans réponse sont gardés aussi (règle 10)
            cf.put(cle_cache, _json(cache), content_type='application/json')
        if meme and not calc and age_h < INTERVALLE_H:
            print(f"Tableau {t['cle']} : rien de nouveau depuis {age_h:.1f} h, publication inchangée.")
            continue
        cf.put(cle_site, _json(doc), content_type='application/json')
        cf.put(cle_libre, _json(libre(doc)), content_type='application/json')
        noter_journal(racine, t['cle'], libre(doc), maintenant, (t['du'], t['au']))   # 742 : le top 3 du jour ; 996 : dans les dates du tournoi seulement
        print(f"Tableau {t['cle']} publié ({time.time() - t0:.0f} s).")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
