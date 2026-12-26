#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
seo_qualite.py — 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces, en les laissant sur le site ;
garder et pousser les pages utiles ; plus aucune nouvelle vague de pages »).

POURQUOI. Search Console (16–17/12/2026) : 34,9 k pages indexées, 16,3 k non indexées dont 13 693 « Détectée,
actuellement non indexée » (en forte hausse). Les impressions se sont effondrées le 14/12, juste après les vagues de
pages générées (basket/NBA le 08/12, joueurs actifs + ITF le 11/12, foot le 13/12, ITF + face-à-face depuis 2010 le
16/12 : 15 397 pages d'un coup, paquet 1049). Diagnostic : déclassement pour contenu généré en masse / pages minces, et
budget d'exploration saturé. Remède : les pages minces restent en ligne pour les visiteurs, mais sortent de Google.

=====================================================================================================================
LES RÈGLES — écrites ici AVANT le code, appliquées PARTOUT par une seule fonction : indexable(type, infos) -> bool.
Elle est lue par chaque générateur (balise robots de la page) ET par chaque plan du site (sitemap) : une page jamais
indexable n'est dans aucun plan, et une page d'un plan n'a jamais la balise noindex.
=====================================================================================================================

  Une page RETIRÉE porte <meta name="robots" content="noindex, follow"> : Google ne l'indexe plus mais suit encore
  ses liens ; son adresse canonique ne change pas ; elle sort de TOUS les plans du site ; le visiteur la voit
  exactement comme avant (rien d'autre ne change dans la page).

  RETIRÉES (noindex, follow + hors plan) :
    R1  'tennis_joueur_resultats' — page joueur « résultats seulement » (paquet 863, joueur actif sans match analysé),
        SAUF s'il a un pronostic à venir, ou un profil substantiel : au moins un match ATP/WTA/Challenger sur 12 mois
        ET un profil des matchs (scripts/profil_matchs.py) d'au moins PROFIL_MIN_MATCHS matchs sur 24 mois.
        Un joueur seulement ITF n'est donc jamais indexé (l'ITF n'a jamais de pronostic chez nous).
    R2  'tennis_face' — face-à-face de moins de FACE_MIN matchs (3 le 17/12 ; 10 depuis R8) entre les deux joueurs.
    R3  'itf_tournoi', 'itf_jour', 'itf_joueur' — TOUTES les pages ITF, SAUF l'index /itf ('itf_index') et
        /resultats-itf ('itf_resultats').
    R4  'tt_match_fini', 'bad_match_fini' — match de tennis de table ou de badminton TERMINÉ. RÉÉCRITE le 22/12/2026
        (paquet 1111, Lucas : Search Console sur 3 mois — après l'accueil, les pages qui ramènent le plus de clics sont des
        matchs terminés de ping et de badminton, FR et EN, retirés le 17/12 par ce même R4). La page est jugée sur SON
        CONTENU RÉEL (faits_match_fini, lu dans le HTML de la page française) ; elle est GARDÉE indexée seulement si elle a
        les quatre à la fois :
          a) le score détaillé : au moins MANCHES_MIN (2) manches avec leurs points dans la ligne du résultat
             (data-fait="score") ;
          b) le % de l'algo d'avant-match dans la ligne de l'algo (data-fait="algo") ;
          c) au moins un AUTRE bloc de faits (data-fait="bloc", au moins BLOC_MIN caractères) : le bilan suivi d'un des
             deux camps (au moins 3 matchs jugés, la page joueur existe) ou leurs autres face-à-face suivis ;
          d) un corps utile d'au moins SEUIL_TEXTE caractères (R6).
        Sinon (score sans manches, joueurs inconnus, aucun face-à-face…) : RETIRÉE comme avant. Une information absente
        retire la page (l'ancien appel indexable('tt_match_fini') sans faits répond toujours False). Le plan d'un passage
        en garde au plus PLAFONDS[famille] par langue, les plus récents d'abord. Les matchs À VENIR ('tt_match_a_venir',
        'bad_match_a_venir') restent indexés ; ceux jamais jugés restent retirés (548).
    R5  'tennis_match_fini' — match de tennis terminé depuis plus de 30 jours SANS statistiques (R8 : 14 jours, statistiques ou non).
        Un match récent garde « annoncé contre réel » ; un match avec statistiques reste indexé.
    R6  toute page générée en masse dont le CORPS UTILE (longueur_utile : texte visible hors en-tête, pied, scripts,
        styles et boutons) fait moins de SEUIL_TEXTE caractères. 600 caractères ≈ 90 à 100 mots, dont près de la
        moitié de phrases communes (appel « Voir les matchs du jour », note de méthode) : sous ce seuil une page ne
        dit rien de plus que son titre. Relevé du 17/12/2026 (construction complète sur les données du dépôt) : un
        match de ping ou de badminton terminé ≈ 570, un jour ITF sans match ≈ 580, une page tournoi tennis d'un ou
        deux matchs ≈ 550 à 650 ; au-dessus : un match tennis analysé ≈ 1 800 (médiane, ≥ 1 400 hors doublons), un
        face-à-face ≥ 900, une page joueur ≥ 1 100, une page basket / NBA / foot ≥ 680. Le seuil est mesuré sur la
        page FRANÇAISE ; la page anglaise suit la même décision (paire hreflang cohérente). Les pages fixes écrites à
        la main (TYPES_FIXES : accueil, méthode, outils comme /comparer, compétitions, classements) et les matchs à
        venir (TYPES_A_VENIR) n'y sont pas soumis.
    R7  ce qui était déjà retiré le reste : doublon d'un match (682), jour ITF sans match (1049), match de ping ou de
        badminton jamais jugé (548), joueur tennis de l'algo sous MIN_MATCHS_JOUEUR matchs (418), page joueur
        basket/NBA sous BASKET_JOUEUR_MIN matchs joués (« bien remplie » : 5 matchs ou plus).

    R8  LE GRAND TRI (26/12/2026, paquet 1125, Lucas : « travaille sur le référencement »). Search Console le 26/12 :
        34 920 pages indexées, environ 4 500 affichages par jour le 12/12, presque zéro depuis le 13/12 ; aucune action
        manuelle ; mises à jour de Google antispam (8–9/12) et générale (2–18/12). Le tri du 17/12 gardait encore
        22 166 adresses pour le seul tennis (14 072 face-à-face, 5 206 matchs joués, deux langues). On ne garde que ce
        qu'un visiteur cherche vraiment ; R1, R2, R5 et R7 deviennent plus strictes :
          a) un match TERMINÉ, quel que soit le sport : MATCH_FINI_J (14) jours, statistiques ou non ;
          b) un face-à-face tennis : au moins FACE_MIN (10) matchs entre les deux joueurs ;
          c) un joueur tennis : au moins TENNIS_JOUEUR_GOOGLE (5) matchs analysés ; « résultats seulement » : seulement
             avec un pronostic à venir. Exception : les GOOGLE_TETE (100) premiers ATP et WTA du classement de l'algo
             restent toujours indexés (Sinner, Djokovic ou Swiatek ont encore peu de matchs analysés) ;
          d) un joueur de basket ou de NBA : au moins BASKET_JOUEUR_MIN (10) matchs joués ; de ping ou de badminton : au
             moins TT_JOUEUR_MIN (10) matchs jugés ;
          e) les plafonds descendent partout (PLAFONDS).
        Les pages retirées restent sur le site. Le worker envoie « X-Robots-Tag: noindex, follow » à toute page générée
        en masse absente des plans (hors_plan, workers/algo/worker.js) : même une page jamais reconstruite sort. Les
        adresses tennis qui étaient dans le plan et n'y sont plus sont listées, le temps que Google repasse, dans
        /sitemap-retraits.xml (jamais dans robots.txt ; à donner à la main dans Search Console), jusqu'au FIN_RETRAITS.
        DÉCISION à revoir une fois les affichages revenus : on rouvre une famille à la fois, jamais tout d'un coup.

  GARDÉES indexées : accueil, méthode, à propos, pages légales et outils ; pronostics du jour (FR/EN, « tennis
  predictions today ») ; pages de match À VENIR avec le % de l'algo (tennis, NBA, EuroLeague, EuroCup, foot, ping,
  badminton) ; pages de match récentes avec « annoncé contre réel » ; matchs terminés de ping et de badminton qui ont
  leurs faits (R4, 1111) ; équipes et joueurs NBA/Europe bien remplis ;
  joueurs tennis ATP/WTA/Challenger de l'algo ou avec un profil ; bilans publics ; classements foot ; compétitions.

  PLUS DE VAGUE : PLAFONDS donne, famille par famille, le nombre d'adresses indexables PAR LANGUE qu'un passage
  peut mettre dans les plans (le plan en compte le double : français et anglais). Le dépasser n'efface rien : les adresses en trop sortent du plan (et
  reçoivent noindex), avec un avertissement dans le journal. Relever un plafond est une DÉCISION : on change la
  constante ici, à la main, et le test tests/test_seo_qualite_1065.py le vérifie.
"""
import html as _html
import re

SEUIL_TEXTE = 600            # R6 : caractères de corps utile en dessous desquels une page générée est retirée
MATCH_FINI_J = 14            # R8 a) (remplace R5, 30 jours) : un match terminé reste indexé 14 jours, tous sports
FACE_MIN = 10                # R2, R8 b) : matchs entre les deux joueurs pour un face-à-face indexé (3 avant le 26/12/2026)
PROFIL_MIN_MATCHS = 20       # R1 : matchs du profil des matchs (24 mois) pour un joueur « résultats seulement » indexé
TENNIS_JOUEUR_MIN = 2        # R7 : matchs analysés pour un joueur tennis de l'algo indexé (MIN_MATCHS_JOUEUR, 418)
TENNIS_JOUEUR_GOOGLE = 5     # R8 c) : matchs analysés pour un joueur tennis indexé (la page existe dès TENNIS_JOUEUR_MIN)
GOOGLE_TETE = 100            # R8 c) : rang au classement de l'algo jusqu'où un joueur tennis reste toujours indexé
BASKET_JOUEUR_MIN = 10       # R7, R8 d) (5 avant) : matchs joués pour une page joueur basket / NBA indexée
TT_JOUEUR_MIN = 10           # R7, R8 d) (3 avant) : matchs jugés pour une page joueur ping / badminton (MIN_JOUEUR, inchangé : ≥ 950 car.)
FIN_RETRAITS = '2027-04-01'  # R8 : jour où /sitemap-retraits.xml se vide (Google a eu trois mois pour repasser)
BALISE = '<meta name="robots" content="noindex, follow">'

# Les pages uniques écrites à la main : jamais soumises au seuil de texte (R6).
TYPES_FIXES = {'fixe', 'accueil', 'methode', 'outil', 'index', 'du_jour', 'bilan', 'competition', 'classement',
               'itf_index', 'itf_resultats'}
# Les matchs À VENIR (gardés, explicitement) : hors du seuil de texte R6 — leur page ne vit que jusqu'au match (elle
# devient ensuite la page du résultat), elle ne s'accumule donc pas, et elle répond exactement à « X contre Y pronostic ».
TYPES_A_VENIR = {'tennis_match_a_venir', 'tt_match_a_venir', 'bad_match_a_venir', 'basket_match_a_venir', 'nba_match_a_venir'}
# 1125 (R8 a) : les matchs, dont l'âge en jours ('jours') compte une fois joués (négatif : à venir).
TYPES_FINIS = {'tennis_match_fini', 'basket_match_joue', 'nba_match_joue', 'foot_match'}
# Les familles toujours retirées (R3, R4, R7).
TYPES_RETIRES = {'itf_tournoi', 'itf_jour', 'itf_joueur', 'tt_sans_resultat', 'bad_sans_resultat', 'doublon'}
# 1111 (22/12/2026) : les matchs terminés de ping et de badminton ne sont plus retirés d'office (R4 réécrite) : ils sont
# jugés sur les faits de leur page (faits_match_fini) ; sans faits, retirés.
TYPES_FAITS = {'tt_match_fini', 'bad_match_fini'}
MANCHES_MIN = 2              # R4 a) : manches détaillées (points de chaque manche) dans la ligne du résultat
BLOC_MIN = 40                # R4 c) : caractères d'un bloc de faits pour qu'il compte
# Les familles connues : un type inconnu lève une erreur (personne n'ajoute une famille sans écrire sa règle ici).
TYPES = TYPES_FIXES | TYPES_RETIRES | TYPES_FAITS | {
    'tennis_match_fini', 'tennis_match_a_venir', 'tennis_joueur', 'tennis_joueur_resultats', 'tennis_face',
    'tennis_tournoi', 'tennis_actu', 'tennis_grand_chelem',
    'tt_match_a_venir', 'bad_match_a_venir', 'tt_joueur', 'bad_joueur', 'tt_tournoi', 'bad_tournoi',
    'basket_match_joue', 'basket_match_a_venir', 'basket_equipe', 'basket_joueur',
    'nba_match_joue', 'nba_match_a_venir', 'nba_equipe', 'nba_joueur',
    'foot_match', 'foot_equipe', 'foot_club'}

# PLUS DE VAGUE (« personne ne relance une vague sans le décider ») : adresses indexables au plus, par famille et PAR
# LANGUE, relevées le 17/12/2026 avec une marge. Relever un plafond = le changer ICI (et dans le test qui le relit).
# Relevé du 17/12/2026 (construction complète sur les données du dépôt, par langue) : matchs tennis 2 371, joueurs de
# l'algo 878, joueurs « résultats seulement » gardés ≈ 400 (plus avec l'archive Sackmann en production), face-à-face
# d'au moins 3 matchs 6 789, tournois 66. Basket, NBA, foot, ping, badminton : la saison entière et la marge.
PLAFONDS = {                 # 1125 (26/12/2026) : le grand tri (R8 e)
    'tennis_match_fini': 400, 'tennis_match_a_venir': 400, 'tennis_joueur': 500, 'tennis_joueur_resultats': 150,
    'tennis_face': 200, 'tennis_tournoi': 80,
    'tt_match_a_venir': 80, 'tt_joueur': 50, 'tt_tournoi': 15, 'tt_match_fini': 30,
    'bad_match_a_venir': 80, 'bad_joueur': 50, 'bad_tournoi': 15, 'bad_match_fini': 30,
    'basket_match_joue': 80, 'basket_match_a_venir': 60, 'basket_equipe': 60, 'basket_joueur': 120,
    'nba_match_joue': 130, 'nba_match_a_venir': 80, 'nba_equipe': 40, 'nba_joueur': 200,
    'foot_match': 300, 'foot_equipe': 200, 'foot_club': 60,
}


def indexable(type_, infos=None):
    """La règle unique (voir l'en-tête). type_ : une des familles de TYPES ; infos : ce que la règle de la famille lit
    ('texte' : longueur du corps utile, R6 ; 'n', 'jours', 'stats', 'a_venir', 'principal', 'profil' : voir R1 à R7).
    Une information absente ne retire jamais une page (le générateur qui ne la connaît pas garde l'ancien comportement)."""
    if type_ not in TYPES:
        raise ValueError(f'seo_qualite : famille inconnue « {type_} » — écrire sa règle dans scripts/seo_qualite.py')
    x = infos or {}
    if type_ in TYPES_RETIRES:
        return False
    if type_ in TYPES_FAITS:                                                     # R4 (1111) : les faits de la page
        return bool((x.get('manches') or 0) >= MANCHES_MIN and x.get('pct') and (x.get('blocs') or 0) >= 1
                    and (x.get('texte') or 0) >= SEUIL_TEXTE)
    if type_ in TYPES_FIXES:
        return True
    n = x.get('n')
    if type_ in TYPES_FINIS and x.get('jours') is not None and x['jours'] > MATCH_FINI_J:      # R8 a)
        return False
    if type_ == 'tennis_joueur_resultats':                                        # R1, R8 c)
        if not (x.get('a_venir') or x.get('tete')):
            return False
    elif type_ == 'tennis_face' and n is not None and n < FACE_MIN:               # R2, R8 b)
        return False
    elif type_ == 'tennis_joueur' and n is not None and n < (TENNIS_JOUEUR_MIN if x.get('a_venir') or x.get('tete') else TENNIS_JOUEUR_GOOGLE):   # R7, R8 c)
        return False
    elif type_ in ('basket_joueur', 'nba_joueur') and n is not None and n < BASKET_JOUEUR_MIN:   # R7, R8 d)
        return False
    elif type_ in ('tt_joueur', 'bad_joueur') and n is not None and n < TT_JOUEUR_MIN:           # R7, R8 d)
        return False
    if type_ in TYPES_A_VENIR:                       # un match à venir n'est jamais soumis au seuil de texte (voir R6)
        return True
    t = x.get('texte')                                                           # R6
    return t is None or t >= SEUIL_TEXTE


def etait_dans_google(type_, infos=None):
    """R8 : une page tennis retirée aujourd'hui était-elle dans le plan d'avant le grand tri (règles du 17/12/2026) ? Pour
    /sitemap-retraits.xml : inutile d'y mettre une page que Google n'avait déjà plus à garder."""
    x = infos or {}
    n = x.get('n') or 0
    return {'tennis_face': n >= 3, 'tennis_match_fini': True, 'tennis_joueur': n >= TENNIS_JOUEUR_MIN, 'tennis_tournoi': True,
            'tennis_joueur_resultats': bool(x.get('principal') and (x.get('profil') or 0) >= PROFIL_MIN_MATCHS)}.get(type_, False)


_RETIRER = re.compile(r'(?is)<(script|style|header|footer|nav|button|noscript|template|svg)\b[^>]*>.*?</\1\s*>')
_BALISES = re.compile(r'(?s)<[^>]+>')
_ESPACES = re.compile(r'\s+')


def texte_utile(fragment):
    """Le texte visible d'une page ou d'un corps de page : sans en-tête, pied, scripts, styles, boutons ni balises."""
    s = str(fragment or '')
    if '<body' in s:
        s = s.split('<body', 1)[1].split('>', 1)[-1]
    s = _RETIRER.sub(' ', s)
    s = _BALISES.sub(' ', s)
    return _ESPACES.sub(' ', _html.unescape(s)).strip()


def longueur_utile(fragment):
    """R6 : nombre de caractères du corps utile (texte_utile)."""
    return len(texte_utile(fragment))


_FAIT = re.compile(r'(?is)<(p|div|section|ul)\b[^>]*\bdata-fait="(score|algo|bloc)"[^>]*>(.*?)</\1\s*>')
_MANCHE = re.compile(r'\b\d{1,2}-\d{1,2}\b')


def faits_match_fini(page_html):
    """R4 (1111) : les faits d'une page de match terminé de ping ou de badminton, lus dans son HTML réel :
    {'manches' : manches détaillées dans la ligne du résultat (entre parenthèses), 'pct' : la ligne de l'algo porte un %,
    'blocs' : blocs de faits d'au moins BLOC_MIN caractères, 'texte' : corps utile (R6)}. À passer à indexable()."""
    s = str(page_html or '')
    out = {'manches': 0, 'pct': False, 'blocs': 0, 'texte': longueur_utile(s)}
    for _bal, quoi, dedans in _FAIT.findall(s):
        t = texte_utile(dedans)
        if quoi == 'score':
            det = re.findall(r'\(([^()]*)\)', t)
            out['manches'] = max([out['manches']] + [len(_MANCHE.findall(d)) for d in det])
        elif quoi == 'algo':
            out['pct'] = out['pct'] or bool(re.search(r'\d{1,3}\s?%', t))
        elif len(t) >= BLOC_MIN:
            out['blocs'] += 1
    return out


def est_noindex(page_html):
    """La page porte-t-elle déjà une balise robots « noindex » ?"""
    return bool(re.search(r'<meta\s+name="robots"\s+content="[^"]*noindex', str(page_html or ''), re.I))


def marquer_noindex(page_html):
    """Ajoute la balise robots « noindex, follow » dans <head> (rien d'autre ne change ; déjà là : page inchangée)."""
    s = str(page_html)
    if est_noindex(s):
        return s
    m = re.search(r'<link rel="canonical"[^>]*>', s)
    if m:
        return s[:m.end()] + BALISE + s[m.end():]
    i = s.lower().find('</head>')
    return s[:i] + BALISE + s[i:] if i >= 0 else BALISE + s


class Plafonds:
    """PLUS DE VAGUE : compte les adresses indexables d'un passage, famille par famille ; au-delà du plafond, accepter()
    répond False (la page est retirée, hors plan) et un avertissement est noté. Une instance par plan du site."""

    def __init__(self, plafonds=None, journal=print):
        self.plafonds = dict(PLAFONDS if plafonds is None else plafonds)
        self.n, self.refus, self.journal = {}, {}, journal

    def accepter(self, type_, langue='fr'):
        p = self.plafonds.get(type_)
        c = (type_, langue)
        k = self.n.get(c, 0)
        if p is not None and k >= p:
            if not self.refus.get(c):
                self.journal(f'::warning::seo_qualite : plafond {type_} atteint ({p} adresses en {langue}) — les suivantes '
                             f'restent hors de Google (relever PLAFONDS dans scripts/seo_qualite.py si c\'est voulu)')
            self.refus[c] = self.refus.get(c, 0) + 1
            return False
        self.n[c] = k + 1
        return True


def plan_propre(entrees, retirees):
    """Un plan du site sans les adresses retirées (entrees : [(chemin, date)] ; retirees : ensemble de chemins)."""
    return [x for x in entrees if x[0] not in retirees]


def adresses_du_plan(xml):
    """Les chemins (sans https://gamesetalgo.com) d'un plan du site."""
    return [re.sub(r'^https?://[^/]+', '', u) or '/' for u in re.findall(r'<loc>([^<]+)</loc>', str(xml or ''))]
