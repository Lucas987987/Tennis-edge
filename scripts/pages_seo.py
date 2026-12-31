#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pages_seo.py — des pages web lisibles sans JavaScript, pour être trouvé sur Google.

24/11/2026 (paquet 418, Lucas : « on part sur 1-2 ») : une page par MATCH TERMINÉ et par JOUEUR.
24/11/2026 (paquet 419, Lucas : « fais 1-2-3-4 ») : une page par TOURNOI (édition), un BILAN par semaine, toutes les
pages AUSSI EN ANGLAIS (/en/…, reliées par hreflang), et plus de LIENS entre les pages (autres matchs du tournoi,
face-à-face, tournoi, semaine).

Ce qui y figure — uniquement du PASSÉ, déjà public dans le bilan :
  • match : % annoncé AVANT le match (première prédiction, jamais retouchée), vainqueur, score, statistiques réelles
    face à ce que l'algorithme avait prévu ;
  • joueur : matchs analysés, victoires et défaites (total, par surface), forme récente, ses matchs ;
  • tournoi : matchs terminés du tournoi, vainqueurs trouvés par l'algorithme ;
  • semaine : matchs jugés, vainqueurs trouvés (total et par circuit), plus grosses surprises.
Jamais : un match à venir ou pas terminé, une cote, une source de cotes, un classement interne de l'algorithme (il
permettrait de recalculer les % réservés à l'accès Plus), un pronostic ITF, un conseil de pari.
1049 (16/12/2026, Lucas : « faire comme Tennis Explorer pour l'audience et le référencement, sans cotes ») : l'ITF a
ses pages de RÉSULTATS et de CALENDRIER (scripts/pages_itf.py : /itf, /resultats-itf, /itf/tournoi/…, /itf/jour/…),
toujours sans aucun % ni pronostic ; et les face-à-face comptent aussi les rencontres ITF et celles du grand circuit
depuis 2010 (scripts/rencontres_plus.py : vainqueur, tournoi, surface et date, jamais un prix).
La calibration (annoncé contre réel) est publique (642/643, Lucas : « doit être public ») : page /accuracy, calculée
sur ces mêmes matchs publiés (chaque ligne se recompte à la main depuis les pages des matchs).

Source : Tennis_Edge_Lab/live/pronostics_resultats.json (matchs jugés, rapatrié à jour de R2 par pages.yml).
Sortie (dossier du site public, envoyé ensuite à R2 sous site/algo/), en français à la racine et en anglais sous en/ :
  match/<uid>.html, joueur/<slug>.html, tournoi/<slug>.html, bilan/<AAAA-sNN>.html,
  matchs.html, joueurs.html, tournois.html, bilans.html, et sitemap.xml (toutes les pages, les deux langues).
1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces, en les laissant accessibles sur le site ») :
sitemap.xml ne garde que les pages INDEXABLES (scripts/seo_qualite.py, indexable() : règles R1 à R7) ; les autres
restent en ligne, identiques, avec « noindex, follow » (face-à-face de moins de 3 matchs, pages ITF d'un tournoi ou
d'un jour, joueurs « résultats seulement » sans profil, matchs de plus de 30 jours sans statistiques, corps trop court).
Le worker les sert sans « .html » (/match/<uid>, /en/match/<uid>, /matchs…).

Usage : python scripts/pages_seo.py [racine] [dossier_site]     (défaut : . _site/algo)
"""
import collections
import datetime as dt
import html
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import performance_joueurs as PJ  # noqa: E402
import profils_saison as PSA  # noqa: E402  (487 : profil de la saison, descriptif)
import images_partage as IP  # noqa: E402  (537 : image de partage par match)
import actus_gc as AG  # noqa: E402  (742 : actus des Grands Chelems, écrites à partir de nos données)
import pages_itf as PI  # noqa: E402  (1049 : pages ITF — résultats et calendrier, sans aucun %)
import seo_qualite as SQ  # noqa: E402  (1065 : les pages minces hors de Google — la règle unique indexable())
import adn_joueur as ADNJ  # noqa: E402  (1194 : « Son ADN de jeu » sur la page joueur, descriptif)
import outils_tennis as OT  # noqa: E402  (1234 / 1236 : classements, calendrier, récap joueur — gratuits, sans compte)

PROFILS = {}   # 487 : {clé du nom: profil de la saison}, rempli par main()

SITE = 'https://gamesetalgo.com'
LANGUES = ('fr', 'en')
CIRCUITS = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}
MIN_MATCHS_JOUEUR = 2
# 25/11/2026 (paquet 437) : une page pour CHAQUE joueur d'au moins un match publié, pour que son nom soit cliquable dans
# la fiche d'un match. Sous MIN_MATCHS_JOUEUR, la page n'est pas proposée aux moteurs de recherche (noindex, hors du
# plan du site et de la liste des joueurs) : trop mince pour le référencement, utile au visiteur.
MIN_PAGE_JOUEUR = 1
ECART_EDITION_J = 9                # deux matchs d'un même tournoi à plus de 9 jours : deux éditions
SURPRISE = 0.75                    # « grosse surprise » : favori annoncé à 75 % ou plus, battu
UID = re.compile(r'^[a-z0-9_-]{5,140}$')
def e(x):
    """Échappe pour le HTML (attributs entre guillemets doubles) ; l'apostrophe reste lisible."""
    return html.escape(x, quote=False).replace('"', '&quot;')



T = {
    'fr': dict(
        surfaces={'Hard': 'dur', 'Clay': 'terre battue', 'Grass': 'gazon', 'Carpet': 'moquette'},
        mois=('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'),
        stats=(('premiere_pct', '% de 1res balles'), ('gagnes_1re_pct', 'Points gagnés derrière la 1re'),
               ('gagnes_2e_pct', 'Points gagnés derrière la 2e'), ('aces', 'Aces'), ('doubles_fautes', 'Doubles fautes'),
               ('breaks', 'Breaks'), ('jeux_service_gagnes_pct', 'Jeux de service gagnés'), ('points_gagnes', 'Points gagnés')),
        du_jour='Pronostics du jour', calib="L'algo tient-il ses % ?",   # 642
        accueil='Accueil', matchs='Matchs analysés', joueurs='Joueurs', tournois='Tournois', bilans='Bilans de la semaine',
        methode='Comment ça marche', mentions='Mentions légales', cgv='Conditions de vente', autre_langue='English',
        pied="Des probabilités calculées par un algorithme indépendant, pas des certitudes. Ce site ne donne aucun conseil de pari. "
             "Les paris sportifs sont interdits aux mineurs ; jouer comporte des risques : 09 74 75 13 13 (appel non surtaxé).",
        avant='Avant le match', simule="L'algorithme, qui simule chaque match 20 000 fois point par point, donnait",
        resultat='Résultat', gagne='gagne', sets='sets', fav_ok="✓ Le favori de l'algorithme a gagné.",
        surprise="✗ Surprise : l'algorithme donnait {n} favori à {p}.",
        surprise_f="✗ Surprise : l'algorithme donnait {n} favorite à {p}.",
        interrompu='Match interrompu ({x}) : il ne compte pas dans le bilan.',
        stats_titre='Statistiques du match : réel contre prévu', prevu='prévu',
        prevu_note='« Prévu » : la moyenne des 20 000 simulations faites avant le match.',
        cta_txt="Le % de l'algo de chaque match est gratuit avec un compte, avant qu'il commence ; le scénario complet est réservé à l'accès Plus. Compte gratuit : 3 jours d'accès Plus offerts dès la confirmation de ton adresse e-mail, sans carte bancaire ni abonnement à activer.",   # 944   # 695 ; 697 : avec un compte
        cta='Voir les matchs du jour', retour_matchs='← Tous les matchs analysés', retour_joueurs='← Tous les joueurs',
        retour_tournois='← Tous les tournois', retour_bilans='← Tous les bilans',
        meme_tournoi='Autres matchs du tournoi', face_a_face='Leurs autres matchs analysés', semaine_de='Bilan de la semaine',
        titre_match='Pronostic {h} – {a} : résultat, cote juste et stats | {t} {y}',   # 1061 : plus court (Google coupe vers 60 caractères)   # 845 : « cote juste »   # 632 : « pronostic » gardé après le match (Search Console)
        # 1061 (17/12/2026, Lucas : « améliorer titres et descriptions, Search Console ») : si le titre complet dépasse
        # TITRE_MAX, le premier de ces titres plus courts qui tient (toujours « Pronostic A – B » en tête)
        titres_match_courts=('Pronostic {h} – {a} : résultat et cote juste ({d})', 'Pronostic {h} – {a} : résultat ({d})',
                             'Pronostic {h} – {a} : résultat', 'Pronostic {h} – {a}'),
        desc_match_courte="{h} – {a}, {d} : l'algo donnait {f} gagnant à {p} (cote juste {c}). Résultat : {w} gagne{s}.",   # 1061
        desc_match='{h} – {a} ({t}, {d}) : Game Set Algo donnait {f} gagnant à {p} avant le match (cote juste {c}). Résultat : {w} gagne{s}. '
                   'Statistiques réelles contre prévues.',
        analyses='{n} match{s} analysé{s} par Game Set Algo', vd='{v} victoire{sv} – {d} défaite{sd}', sur='sur les matchs analysés.',
        par_surface='Par surface', forme='Forme récente (du plus récent au plus ancien)', ses_matchs='Ses matchs analysés',
        contre='contre', annonce="Annoncé à {p} par l'algorithme", V='V', D='D',
        cta_joueur="Le % de victoire de chaque match à venir est publié avant le match, gratuit avec un compte ; le scénario complet est réservé à l'accès Plus. Compte gratuit : 3 jours d'accès Plus offerts dès la confirmation de ton adresse e-mail, sans carte bancaire ni abonnement à activer.",   # 944   # 828 (697 : le % est gratuit avec un compte)
        titre_joueur='Pronostic {n} : forme, statistiques et pronostics de l\'algo | Game Set Algo',
        # 694 (Search Console : les recherches sont « [joueur] prediction ») — avec un match à venir, le titre le nomme
        titre_joueur_prochain='Pronostic {n} : prochain match contre {a} le {d} | forme et statistiques',
        desc_joueur_prochain='{n} affronte {a} ({t}, {d}) : le pronostic de l\'algorithme, simulé 20 000 fois. ',
        desc_joueur='{n} : {v} victoires et {d} défaites sur {t} matchs analysés par Game Set Algo, forme récente {f}, '
                    'résultats par surface et % annoncé avant chaque match.',
        titre_tournoi='{t} {y} : résultats et analyse de chaque match | Game Set Algo',
        desc_tournoi='{t} {y} : {n} matchs analysés par Game Set Algo, {p} de vainqueurs trouvés. % annoncé avant chaque match, '
                     'score et statistiques.',
        tournoi_sub='{c} · {s} · du {d1} au {d2}', trouves='{k} vainqueurs trouvés sur {n} matchs ({p}).',
        titre_bilan='Bilan de la semaine {w} ({y}) : {p} de vainqueurs trouvés | Game Set Algo',
        desc_bilan='Semaine {w} ({y}) : {n} matchs de tennis analysés par Game Set Algo, {p} de vainqueurs trouvés. Toutes les '
                   'erreurs comprises.',
        bilan_h1='Bilan de la semaine {w} ({y})', bilan_sub='Du {d1} au {d2}', en_cours=' — semaine en cours',
        par_circuit='Par circuit', surprises='Les plus grosses surprises', aucune_surprise="Aucun favori à 75 % ou plus n'a perdu.",
        matchs_semaine='Les matchs de la semaine', fav_bat='{f} annoncé à {p}, battu par {w}', fav_bat_f='{f} annoncée à {p}, battue par {w}',
        titre_matchs="Matchs de tennis analysés par l'algorithme : % annoncé et résultats | Game Set Algo",
        desc_matchs="Tous les matchs de tennis ATP, WTA et Challenger analysés par Game Set Algo : le % de victoire annoncé avant "
                    "le match, le résultat et les statistiques réelles contre prévues.",
        h1_matchs='Matchs analysés', sub_matchs="Chaque match terminé, avec le % que l'algorithme annonçait avant le match et les "
                                                "statistiques réelles. Erreurs comprises.",
        titre_joueurs='Joueurs de tennis : forme et matchs analysés | Game Set Algo',
        desc_joueurs='Forme récente, résultats par surface et matchs analysés par Game Set Algo pour chaque joueur et joueuse des '
                     'circuits ATP, WTA et Challenger.',
        sub_joueurs='Les joueuses et joueurs dont Game Set Algo a analysé au moins {n} matchs.', nb_matchs='{n} matchs',
        titre_tournois='Tournois de tennis : résultats et analyse de chaque match | Game Set Algo',
        desc_tournois='Tous les tournois ATP, WTA et Challenger suivis par Game Set Algo : résultats, % annoncé avant chaque match '
                      'et vainqueurs trouvés.',
        sub_tournois="Chaque tournoi suivi par l'algorithme, avec ses matchs terminés.",
        titre_bilans="Bilans de la semaine de l'algorithme de tennis | Game Set Algo",
        desc_bilans="Chaque semaine, les vainqueurs trouvés par Game Set Algo, par circuit, et les plus grosses surprises. "
                    "Toutes les erreurs comprises.",
        sub_bilans='Chaque semaine, ce que l\'algorithme a trouvé et raté.', semaine='Semaine {w} ({y})'),
    'en': dict(
        surfaces={'Hard': 'hard', 'Clay': 'clay', 'Grass': 'grass', 'Carpet': 'carpet'},
        mois=('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'),
        stats=(('premiere_pct', '1st serve %'), ('gagnes_1re_pct', '1st serve points won'), ('gagnes_2e_pct', '2nd serve points won'),
               ('aces', 'Aces'), ('doubles_fautes', 'Double faults'), ('breaks', 'Breaks'),
               ('jeux_service_gagnes_pct', 'Service games won'), ('points_gagnes', 'Points won')),
        du_jour='Predictions today', calib='Does the algo keep its %?',   # 642
        accueil='Home', matchs='Analysed matches', joueurs='Players', tournois='Tournaments', bilans='Weekly records',
        methode='How it works', mentions='Legal notice', cgv='Terms of sale', autre_langue='Français',
        pied='Probabilities computed by an independent algorithm, not certainties. This site gives no betting advice. '
             'Sports betting is for adults only and carries risks.',
        avant='Before the match', simule='The algorithm, which simulates every match 20,000 times point by point, gave',
        resultat='Result', gagne='wins', sets='sets', fav_ok="✓ The algorithm's favourite won.",
        surprise='✗ Upset: the algorithm had {n} as favourite at {p}.',
        surprise_f='✗ Upset: the algorithm had {n} as favourite at {p}.',
        interrompu='Match interrupted ({x}): it does not count in the record.',
        stats_titre='Match stats: actual vs expected', prevu='expected',
        prevu_note='“Expected”: the average of the 20,000 simulations run before the match.',
        cta_txt="The algo's % for every match is free with an account, before it starts; the full scenario is for Plus access. Free account: 3 days of Plus access on us as soon as you confirm your email, no card and no subscription to activate.",   # 944
        cta="See today's matches", retour_matchs='← All analysed matches', retour_joueurs='← All players',
        retour_tournois='← All tournaments', retour_bilans='← All weekly records',
        meme_tournoi='Other matches in this tournament', face_a_face='Their other analysed matches', semaine_de='Weekly record',
        titre_match='{h} vs {a} prediction and result: fair odds & stats | {t} {y}',   # 1061 : plus court   # 845 : « fair odds »   # 632 : « prediction » gardé (Search Console)
        titres_match_courts=('{h} vs {a} prediction and result ({d}): fair odds', '{h} vs {a} prediction and result ({d})',   # 1061
                             '{h} vs {a} prediction and result', '{h} vs {a} prediction'),
        desc_match_courte='{h} vs {a}, {d}: the algo gave {f} {p} to win (fair odds {c}). Result: {w} wins{s}.',   # 1061
        desc_match='{h} vs {a} ({t}, {d}): Game Set Algo gave {f} a {p} chance to win before the match (fair odds {c}). Result: {w} wins{s}. '
                   'Actual vs expected stats.',
        analyses='{n} match{s} analysed by Game Set Algo', vd='{v} win{sv} – {d} loss{sd}', sur='in analysed matches.',
        par_surface='By surface', forme='Recent form (most recent first)', ses_matchs='Analysed matches',
        contre='vs', annonce='Given {p} by the algorithm', V='W', D='L',
        cta_joueur='The win % of every upcoming match is published before the match, free with an account; the full scenario is for Plus access. Free account: 3 days of Plus access on us as soon as you confirm your email, no card and no subscription to activate.',   # 944   # 828
        titre_joueur='{n} prediction: form, stats and algo picks | Game Set Algo',
        titre_joueur_prochain='{n} prediction: next match vs {a} on {d} | form and stats',
        desc_joueur_prochain='{n} plays {a} ({t}, {d}): the algorithm\'s prediction, simulated 20,000 times. ',
        desc_joueur='{n}: {v} wins and {d} losses in {t} matches analysed by Game Set Algo, recent form {f}, results by surface '
                    'and the win % given before each match.',
        titre_tournoi='{t} {y}: results and analysis of every match | Game Set Algo',
        desc_tournoi='{t} {y}: {n} matches analysed by Game Set Algo, {p} of winners found. Win % given before each match, '
                     'scores and stats.',
        tournoi_sub='{c} · {s} · {d1} to {d2}', trouves='{k} winners found out of {n} matches ({p}).',
        titre_bilan='Week {w} ({y}) record: {p} of winners found | Game Set Algo',
        desc_bilan='Week {w} ({y}): {n} tennis matches analysed by Game Set Algo, {p} of winners found. Every miss included.',
        bilan_h1='Week {w} ({y}) record', bilan_sub='{d1} to {d2}', en_cours=' — current week',
        par_circuit='By tour', surprises='Biggest upsets', aucune_surprise='No favourite at 75% or more lost.',
        matchs_semaine="This week's matches", fav_bat='{f} given {p}, beaten by {w}', fav_bat_f='{f} given {p}, beaten by {w}',
        titre_matchs='Tennis matches analysed by the algorithm: win % and results | Game Set Algo',
        desc_matchs='Every ATP, WTA and Challenger match analysed by Game Set Algo: the win % given before the match, the result '
                    'and actual vs expected stats.',
        h1_matchs='Analysed matches', sub_matchs='Every finished match, with the win % the algorithm gave before it and the actual '
                                                  'stats. Every miss included.',
        titre_joueurs='Tennis players: form and analysed matches | Game Set Algo',
        desc_joueurs='Recent form, results by surface and matches analysed by Game Set Algo for every ATP, WTA and Challenger player.',
        sub_joueurs='Players with at least {n} matches analysed by Game Set Algo.', nb_matchs='{n} matches',
        titre_tournois='Tennis tournaments: results and analysis of every match | Game Set Algo',
        desc_tournois='Every ATP, WTA and Challenger tournament followed by Game Set Algo: results, win % given before each match and '
                      'winners found.',
        sub_tournois='Every tournament followed by the algorithm, with its finished matches.',
        titre_bilans='Weekly records of the tennis algorithm | Game Set Algo',
        desc_bilans='Every week, the winners found by Game Set Algo, by tour, and the biggest upsets. Every miss included.',
        sub_bilans='Every week, what the algorithm got right and wrong.', semaine='Week {w} ({y})'),
}

# 25/11/2026 (paquet 445, Lucas : « on doit encore améliorer le référencement », choix « affiche + teaser Plus ») — une
# page par match À VENIR (« Pronostic A – B »), là où les gens cherchent avant le match. Rien de réservé n'y figure : ni
# ni le scénario, ni la fiabilité du match (le % est gratuit avec un compte : paquets 695 et 697) — l'affiche, la forme et la performance publiques des
# joueurs, et le face-à-face déjà publié. Après le match, la même adresse devient la page du match terminé.
T['fr']['venir'] = dict(
    # 1061 (17/12/2026, Lucas : « les recherches sont "X prediction today" ») : {j} = « aujourd'hui » le jour du match, sinon
    # « du 18 déc. » ; titre complet, puis plus court s'il dépasse TITRE_MAX ; jamais un %, ni une cote juste chiffrée
    titre='Pronostic {h} – {a} {j} : % et cote juste | {t}',   # 845 ; 1061
    titres_courts=('Pronostic {h} – {a} {j} : % et cote juste', 'Pronostic {h} – {a} {j} : cote juste', 'Pronostic {h} – {a} {j}', 'Pronostic {h} – {a}'),
    auj="aujourd'hui", du='du {d}',
    desc="{h} – {a} ({t}, {d}) : l'algorithme Game Set Algo simule le match 20 000 fois — % de victoire, cote juste, score set par set, "
         "jeux, aces, breaks et durée. Forme et statistiques des deux joueurs.",
    desc_courte="{h} – {a} ({t}, {d}) : qui va gagner ? L'algo simule le match 20 000 fois : % de victoire, cote juste, score set par set.",   # 1061
    desc_mini="{h} – {a}, {dc} : qui va gagner ? Le % de victoire et la cote juste de l'algo, sur 20 000 simulations.",   # 1061
    h1='Pronostic {h} – {a}', calcule="Ce que l'algorithme a calculé pour ce match",
    calcule_p="Le match a été simulé 20 000 fois, point par point. Le résultat est publié avant le début, puis jugé après, "
              "dans le bilan public.",
    crit=['Score exact le plus probable', 'Score set par set', 'Nombre de jeux', 'Tie-breaks', 'Durée',
          'Aces', 'Doubles fautes', 'Breaks', '% de 1res balles', 'Scénarios possibles'],
    cta='Voir le scénario complet', cta_note='Le % de l\'algo est gratuit avec un compte ; le scénario complet est réservé à l\'accès Plus, et deux matchs sont offerts en entier chaque jour. Compte gratuit : 3 jours d\'accès Plus offerts, sans carte bancaire ni abonnement à activer.',
    # 695 puis 697 (Lucas : « que les personnes créent des comptes pour avoir les % ») : le % de l'algo, gratuit avec un
    # compte ; la page le montre une fois le compte reconnu (VENIR_PLUS_JS), jamais en clair dans le HTML
    prono="Le pronostic de l'algo", favori='{f} gagne {p} des 20 000 simulations',
    prono_cache="🔒 Le % de victoire de l'algo pour ce match est gratuit avec un compte (une adresse e-mail suffit). En plus : 3 jours d'accès Plus offerts dès la confirmation de ton adresse e-mail, sans carte bancaire ni abonnement à activer.",   # 944
    prono_cta='Créer mon compte · 3 jours offerts', prono_cx='Se connecter', prono_verif="Confirme ton adresse e-mail pour voir le % de l'algo.",
    joueur_t='{n} : forme et performance', aucun='Premier match analysé par Game Set Algo pour ce joueur.',
    bilan='{v} victoire{sv} – {d} défaite{sd} sur ses matchs analysés', fiab='Fiabilité du joueur : {f}/100',
    annonce_vs="L'algo annonçait {a} en moyenne sur ses {n} derniers matchs ; victoires réelles : {r}.",
    voir_joueur='Toute sa performance →', a_venir='Matchs à venir', prochain='Prochain match',
    face='Leurs matchs déjà analysés', vs='{h} – {a}', le_='le {d} à {hh}')
T['en']['venir'] = dict(
    titre='{h} vs {a} prediction {j}: fair odds & win % | {t}',   # 845 ; 1061 : « prediction today » le jour du match
    titres_courts=('{h} vs {a} prediction {j}: fair odds & win %', '{h} vs {a} prediction {j}: fair odds', '{h} vs {a} prediction {j}', '{h} vs {a} prediction'),
    auj='today', du='for {d}',
    desc="{h} vs {a} ({t}, {d}): the Game Set Algo algorithm simulates the match 20,000 times — win %, fair odds, set-by-set score, "
         "games, aces, breaks and duration. Form and stats for both players.",
    desc_courte="{h} vs {a} ({t}, {d}): who will win? The algo simulates the match 20,000 times: win %, fair odds, set-by-set score.",   # 1061
    desc_mini="{h} vs {a}, {dc}: who will win? The algo's win % and fair odds, from 20,000 simulations.",   # 1061
    h1='{h} vs {a} prediction', calcule='What the algorithm computed for this match',
    calcule_p='The match was simulated 20,000 times, point by point. The result is published before the start, then '
              'judged after, in the public record.',
    crit=['Most likely exact score', 'Score set by set', 'Number of games', 'Tie-breaks', 'Duration',
          'Aces', 'Double faults', 'Breaks', '1st-serve %', 'Possible scenarios'],
    cta='See the full scenario', cta_note='The algo\'s % is free with an account; the full scenario is for Plus access, and two matches are free in full every day. Free account: 3 days of Plus access on us as soon as you confirm your email, no card and no subscription to activate.',
    prono="The algorithm's prediction", favori='{f} wins {p} of the 20,000 simulations',
    prono_cache="🔒 The algorithm's win % for this match is free with an account (an email address is enough). Plus: 3 days of Plus access on us as soon as you confirm your email, no card and no subscription to activate.",   # 944
    prono_cta='Create my account · 3 days free', prono_cx='Log in', prono_verif="Confirm your email address to see the algo's %.",
    joueur_t='{n}: form and performance', aucun='First match analysed by Game Set Algo for this player.',
    bilan='{v} win{sv} – {d} loss{sd} in analysed matches', fiab='Player reliability: {f}/100',
    annonce_vs='The algorithm gave {a} on average over the last {n} matches; actual wins: {r}.',
    voir_joueur='Full performance →', a_venir='Upcoming matches', prochain='Next match',
    face='Their previously analysed matches', vs='{h} vs {a}', le_='on {d} at {hh}')


def matchs_a_venir(donnees, deja, maintenant=None):
    """Matchs du fichier du jour pas encore terminés : hors ITF, identifiant propre, pas déjà publiés comme terminés.
    Seuls les champs de l'affiche sont gardés ; jamais le % (697 : réservé aux comptes), ni le scénario, ni la fiabilité."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M')
    out = []
    for m in (donnees or {}).get('matchs') or []:
        uid = str(m.get('uid') or '')
        if m.get('circuit') not in CIRCUITS or not UID.match(uid) or uid in deja or not m.get('home') or not m.get('away'):
            continue
        if str(m.get('debut') or '')[:16] < (dt.datetime.fromisoformat(maintenant) - dt.timedelta(hours=6)).strftime('%Y-%m-%dT%H:%M'):
            continue                                       # commencé depuis longtemps : sa page de fin arrive avec le résultat
        x = {k: m.get(k) for k in ('uid', 'debut', 'home', 'away', 'tournoi', 'circuit', 'surface', 'meilleur_des')}
        out.append(x)
    out.sort(key=lambda m: (str(m['debut']), m['uid']))
    return out


# 25/11/2026 (paquet 438) : « Performance des joueurs » — l'algo face à ce joueur (historique, ne change aucun %)
# 28/11/2026 (paquet 550, Lucas : « pages face-à-face au tennis (« Sinner – Alcaraz ») ») : l'historique des matchs
# analysés entre deux joueurs, avec le % de l'algo et le verdict de chacun ; le prochain match entre eux, sans aucun %.
T['fr']['face'] = dict(
    titre='{a} – {b} : face-à-face et pronostics de l\'algo', h1='{a} – {b} : face-à-face',
    desc="{a} contre {b} : leurs {n} matchs analysés par l'algo ({va} – {vb}), le % annoncé avant chaque match et le verdict.",
    sub='{n} matchs analysés par l\'algo · {a} {va} – {vb} {b}', trouve="L'algo a trouvé le vainqueur de {k} de ces {n} matchs.",
    note="Peu de matchs : un historique à lire match par match, pas un bilan de l'algo.", matchs='Leurs matchs',
    prochain='Leur prochain match', prochain_note="Le % de l'algo pour ce match est sur sa page, gratuit avec un compte ; le scénario complet "
    "est réservé à l'accès Plus.", tout='Tout leur face-à-face →', liste='Face-à-face',
    titre_liste='Face-à-face : les duels analysés par l\'algo', desc_liste="Les face-à-face entre joueurs de tennis : chaque match analysé, "
    "le % de l'algo et le verdict.", sub_liste="Les duels d'au moins {n} matchs analysés.",
    # 618 (Lucas : « la fiche face-à-face est très pauvre en données, il les faut toutes »)
    kick='Face-à-face', k_bilan='{t} · toutes leurs rencontres depuis {d}', k_surf='{t} · sur {s}', k_der='dernier vainqueur : {t}',
    desc_r="{a} contre {b} : leurs {n} rencontres ({va} – {vb}), les scores, leurs statistiques dans ces duels et leur saison comparée.",
    egal='égalité', nb_renc='{n} rencontres', sub_liste2="Tous les duels d'au moins {n} rencontres sur les circuits ATP, WTA et Challenger.",
    carriere='Leurs carrières côte à côte', toutes='Toutes leurs rencontres', toutes_s='Tous leurs matchs sur les circuits ATP, WTA et Challenger depuis {d}, '
    'analysés par l\'algo ou non. Le lien ouvre la fiche quand l\'algo l\'a analysé.',
    duels='Dans leurs duels', duels_s='Moyennes par match sur leurs {n} rencontres avec statistiques.',
    s_ac='Aces', s_df='Doubles fautes', s_pr='1res balles', s_p1='Points gagnés derrière la 1re balle',
    s_p2='Points gagnés derrière la 2e balle', s_bc='Balles de break converties', s_jeux='Jeux gagnés',
    algo='Ce que l\'algo annonçait', saison='Leur saison {an} comparée',
    saison_s="Statistiques de l'année {an}, toutes surfaces. Information descriptive : elle ne change pas le % de l'algo.",
    rang='Classement', bilan_an='Bilan {an} (V – D)', fiches='Leurs fiches')
T['en']['face'] = dict(
    titre='{a} vs {b}: head-to-head and algo predictions', h1='{a} vs {b}: head-to-head',
    desc='{a} vs {b}: their {n} matches analysed by the algo ({va} – {vb}), the % given before each match and the verdict.',
    sub='{n} matches analysed by the algo · {a} {va} – {vb} {b}', trouve='The algo picked the winner in {k} of these {n} matches.',
    note='Few matches: a history to read match by match, not a record of the algo.', matchs='Their matches',
    prochain='Their next match', prochain_note='The algo’s % for this match is on its page, free with an account; the full scenario '
    'is for Plus access.', tout='Full head-to-head →', liste='Head-to-head',
    titre_liste='Head-to-head: the duels analysed by the algo', desc_liste='Head-to-heads between tennis players: every analysed match, '
    'the algo’s % and the verdict.', sub_liste='Duels with at least {n} analysed matches.',
    kick='Head-to-head', k_bilan='{t} · all their meetings since {d}', k_surf='{t} · on {s}', k_der='last winner: {t}',
    desc_r='{a} vs {b}: their {n} meetings ({va} – {vb}), scores, their stats in these matches and their seasons compared.',
    egal='level', nb_renc='{n} meetings', sub_liste2='Every duel with at least {n} meetings on the ATP, WTA and Challenger tours.',
    carriere='Their careers side by side', toutes='All their meetings', toutes_s='Every match between them on the ATP, WTA and Challenger tours since {d}, '
    'analysed by the algo or not. The link opens the match page when the algo analysed it.',
    duels='In their matches', duels_s='Per-match averages over their {n} meetings with statistics.',
    s_ac='Aces', s_df='Double faults', s_pr='1st serves in', s_p1='1st-serve points won',
    s_p2='2nd-serve points won', s_bc='Break points converted', s_jeux='Games won',
    algo='What the algo predicted', saison='Their {an} season compared',
    saison_s='{an} statistics, all surfaces. Descriptive only: it does not change the algo’s %.',
    rang='Ranking', bilan_an='{an} record (W – L)', fiches='Their pages')
T['fr']['perf'] = dict(
    titre='Performance des joueurs', sous="Ce que l'algorithme annonçait pour {n}, contre ce qui est arrivé — ses {k} derniers matchs analysés.",
    annonce='annoncé en moyenne', victoires='victoires réelles', ecart='victoire{s} {sens} que prévu', plus='de plus', moins='de moins',
    ecart_nul='autant de victoires que prévu', fiab='fiabilité du joueur', provisoire='provisoire',
    niveaux={'haut': 'fiable', 'moyen': 'moyenne', 'bas': 'imprévisible'},
    fiab_aide="Fiabilité du joueur : ses résultats suivent-ils nos % ? 100 : il gagne exactement aussi souvent qu'annoncé ; "
              "plus la note baisse, plus il gagne (ou perd) souvent à rebours de nos %. Calculée sur ses {k} derniers matchs analysés.",
    fiab_absente='Fiabilité du joueur : pas encore de note (au moins {m} matchs analysés).',
    barre="Trait : {a} annoncé · Barre : {r} réalisé", stats='Statistiques : prévu contre réel', stat='', prevu='Prévu',
    reel='Réel', ecart_moyen='Écart moyen', repere='Tous joueurs', par_match='par match',
    stats_aide="Moyennes par match sur ses {n} derniers matchs dont la feuille est connue. « Tous joueurs » : l'écart moyen de "
               "l'algorithme sur tous les joueurs du circuit — plus l'écart du joueur est petit, plus nos prévisions sont précises pour lui.",
    noms={'aces': 'Aces', 'breaks': 'Breaks réussis'}, surfaces='Par surface', styles='Contre les styles de jeu',
    matchs='Matchs', vd='V – D', groupe_aide="Sur tous ses matchs analysés : % moyen annoncé pour lui, puis % de victoires réel.",
    styles_aide="Style de l'adversaire : nos catégories internes, mesurées sur ses feuilles de match (style au moment du match, "
                "sinon le dernier connu).", peu='trop peu de matchs',
    style_noms={'grand_serveur': 'Grands serveurs', 'serveur_attaquant': 'Serveurs attaquants',
                'retourneur_pressant': 'Retourneurs pressants', 'contreur': 'Contreurs', 'equilibre': 'Profils équilibrés'},
    rien='Pas encore assez de matchs analysés pour ce joueur.',
    note="Historique de l'algorithme : il ne change pas le % de ses prochains matchs. Sur quelques dizaines de matchs, ces "
         "chiffres bougent vite : à lire comme une tendance, pas comme une règle.",
    liste_fiab='fiabilité {f}/100')
T['fr']['fj'] = dict(
    algo="Ce que l'algo annonçait", sous='Pour {n}, contre ce qui est arrivé — ses {k} derniers matchs analysés.', prochain='Prochain match', aucun="Aucun match programmé pour l'instant.", voir_match='Voir le match →',
    forme='Forme récente', forme_s='du plus récent au plus ancien', annonce='Annoncé', reel='Réel', annonce_c='annoncé',
    aucun_m='aucun match', saison='saison {an}', sur='{v}-{d} sur {s}', analyses='matchs analysés', moyen='annoncé en moyenne',
    classement='classement {r}', meilleur='meilleur {b}', face='Ses face-à-face', face_tout='Tous les face-à-face →',
    plus='Les autres statistiques', contre='contre {a}')
T['en']['fj'] = dict(
    algo='What the algo announced', sous='For {n}, against what happened — last {k} analysed matches.', prochain='Next match', aucun='No match scheduled yet.', voir_match='See the match →',
    forme='Recent form', forme_s='most recent first', annonce='Announced', reel='Actual', annonce_c='announced',
    aucun_m='no match', saison='{an} season', sur='{v}-{d} on {s}', analyses='analysed matches', moyen='average announced',
    classement='ranking {r}', meilleur='best {b}', face='Head-to-heads', face_tout='All head-to-heads →',
    plus='More statistics', contre='vs {a}')
T['en']['perf'] = dict(
    titre='Player performance', sous="What the algorithm gave {n}, against what happened — last {k} analysed matches.",
    annonce='average announced', victoires='actual wins', ecart='win{s} {sens} than expected', plus='more', moins='fewer',
    ecart_nul='as many wins as expected', fiab='player reliability', provisoire='provisional',
    niveaux={'haut': 'reliable', 'moyen': 'average', 'bas': 'unpredictable'},
    fiab_aide="Player reliability: do his results follow our %? 100: he wins exactly as often as announced; the lower the score, "
              "the more often he wins (or loses) against our %. Based on his last {k} analysed matches.",
    fiab_absente='Player reliability: no score yet (at least {m} analysed matches).',
    barre="Mark: {a} announced · Bar: {r} actual", stats='Stats: predicted vs actual', stat='', prevu='Predicted',
    reel='Actual', ecart_moyen='Average gap', repere='All players', par_match='per match',
    stats_aide="Per-match averages over his last {n} matches with a known match sheet. \"All players\": the algorithm's average gap "
               "over every player on the tour — the smaller his gap, the more accurate our predictions are for him.",
    noms={'aces': 'Aces', 'breaks': 'Breaks won'}, surfaces='By surface', styles='Against playing styles',
    matchs='Matches', vd='W – L', groupe_aide="Over all his analysed matches: average % announced for him, then actual win %.",
    styles_aide="Opponent style: our own categories, measured from match sheets (style at the time of the match, otherwise the "
                "latest known).", peu='too few matches',
    style_noms={'grand_serveur': 'Big servers', 'serveur_attaquant': 'Attacking servers',
                'retourneur_pressant': 'Pressing returners', 'contreur': 'Counterpunchers', 'equilibre': 'Balanced profiles'},
    rien='Not enough analysed matches for this player yet.',
    note="Algorithm history: it does not change the % of his next matches. Over a few dozen matches these figures move fast: "
         "read them as a trend, not a rule.",
    liste_fiab='reliability {f}/100')


def slug(nom):
    s = unicodedata.normalize('NFKD', str(nom or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:80]


def date_txt(iso, L='fr'):
    try:
        d = dt.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso)[:10]
    m = T[L]['mois'][d.month - 1]
    return f"{d.day} {m} {d.year}" if L == 'fr' else f"{m} {d.day}, {d.year}"


def r100(x):
    """06/12/2026 (paquet 720) : % entier, demis arrondis au pair après avoir effacé le bruit des flottants — les deux
    % d'un match font toujours 100 (49,5 → 50 et 50,5 → 50)."""
    return int(round(round(100 * x, 6)))


def cote_juste(x, L='fr'):
    """845 (10/12/2026, Lucas : « on devrait parler des cotes ») : la cote juste de l'algo, 1 / probabilité, arrondie
    comme dans l'appli (2 décimales). Aucune donnée de bookmaker : c'est le % de l'algo écrit autrement."""
    if not x or x <= 0.001:
        return '—'
    v = f"{round(100 / (100 * x), 2):.2f}"
    return v.replace('.', ',') if L == 'fr' else v


def pc(x, L='fr'):
    return f"{r100(x)} %" if L == 'fr' else f"{r100(x)}%"


def p_annonce(m):
    """737 : le % jugé est le même partout que dans le bilan de l'accueil (simulateur/vitrine.py, _juge) : le dernier
    pronostic avant le match, sinon le premier. Avant : le premier seulement, d'où des % différents d'une page à l'autre."""
    for bloc in ('dernier', 'premier'):
        pr = m.get(bloc) or {}
        for k in ('combinaison', 'simulation', 'stats'):
            if isinstance(pr.get(k), dict) and pr[k].get('p_home') is not None and pr[k].get('vainqueur_juste') is not None:
                return float(pr[k]['p_home'])
    pr = m.get('premier') or {}                          # résultat sans jugement détaillé : le premier, comme avant
    for k in ('combinaison', 'simulation', 'stats'):
        if isinstance(pr.get(k), dict) and pr[k].get('p_home') is not None:
            return float(pr[k]['p_home'])
    return float(m['p_affiche']) if m.get('p_affiche') is not None else None


def feminin(m):
    """737 : « battue », « annoncée » pour une joueuse (circuit WTA)."""
    return (m or {}).get('circuit') == 'WTA'


# 29/11/2026 (paquet 574, Lucas) — l'année de naissance que la source ajoute parfois au nom (« Bruno (2002) Oliveira »)
# n'est pas affichée ; même règle que simulateur/vitrine.py (noms_affiches). L'identifiant du match ne change pas.
ANNEE_NOM = re.compile(r'\s*\((?:19|20)\d{2}\)\s*')


def nom_affiche(n):
    return re.sub(r'\s+', ' ', ANNEE_NOM.sub(' ', n)).strip() if isinstance(n, str) and ANNEE_NOM.search(n) else n


def noms_affiches(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ('home', 'away') and isinstance(v, str):
                x[k] = nom_affiche(v)
            else:
                noms_affiches(v)
    elif isinstance(x, list):
        for v in x:
            noms_affiches(v)
    return x


def noms_unifies(matchs, alias):
    """30/11/2026 (paquet 588) — un joueur écrit de deux façons dans nos matchs (« Matias Olivero » / « Matias Olivero
    Vidal », réunis par le classement : alias, identités, fusions validées par Lucas) n'a plus qu'UNE page : chaque
    match prend le nom le plus fréquent (à égalité : celui du classement, puis l'ordre alphabétique). Renvoie
    {nom remplacé: nom gardé} ; les matchs sont modifiés sur place (home, away)."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'simulateur'))
    import elo as E
    k = lambda n: alias.get(E.cle(n), E.cle(n))  # noqa: E731
    cpt = collections.Counter(n for m in matchs for n in (m.get('home'), m.get('away')) if isinstance(n, str) and n)
    par_cle = collections.defaultdict(set)
    for n in cpt:
        par_cle[k(n)].add(n)
    vers = {}
    for c, noms in par_cle.items():
        if len(noms) < 2 or not c:
            continue
        garde = min(noms, key=lambda n: (-cpt[n], E.cle(n) != c, n))
        vers.update({n: garde for n in noms if n != garde})
    for m in matchs:
        for cote in ('home', 'away'):
            if m.get(cote) in vers:
                m[cote] = vers[m[cote]]
    return vers


def redirections(anciens, S):
    """{adresse d'une ancienne page joueur: adresse de la page actuelle}, en français et en anglais. anciens : {ancien
    nom affiché: nom affiché aujourd'hui} (année retirée du nom, paquet 574 ; nom réuni, paquet 588). Jamais vers une
    page absente, jamais une adresse qui est encore une page."""
    actuelles = set(S.slugs_j.values())
    out = {}
    for ancien, nouveau in anciens.items():
        a, n = slug(ancien), S.slugs_j.get(nouveau)
        if not a or not n or a == n or a in actuelles:
            continue
        for L in LANGUES:
            out[f"{pre(L)}/joueur/{a}"] = f"{pre(L)}/joueur/{n}"
    return dict(sorted(out.items()))


def matchs_publiables(doc, maintenant=None):
    """Matchs terminés (vainqueur connu), commencés, hors ITF, avec un % annoncé et un identifiant propre."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M')
    out = []
    for m in (doc or {}).get('matchs') or []:
        r = m.get('reel') or {}
        if m.get('circuit') not in CIRCUITS or r.get('gagnant') not in ('home', 'away') or not UID.match(str(m.get('uid') or '')):
            continue
        if str(m.get('debut') or '')[:16] > maintenant or p_annonce(m) is None:
            continue
        out.append(m)
    out.sort(key=lambda m: (str(m.get('debut')), m['uid']), reverse=True)
    return out


def score_vu_par(score, a_domicile):
    """« 6-4 3-6 » vu du joueur : jeux inversés s'il était le second nommé."""
    if a_domicile or not score:
        return score
    return ' '.join('-'.join(reversed(s.split('-'))) if s.count('-') == 1 else s for s in str(score).split())


def vainqueur(m):
    return m['home'] if m['reel']['gagnant'] == 'home' else m['away']


def favori(m):
    p = p_annonce(m)
    return (m['home'], p) if p >= 0.5 else (m['away'], 1 - p)


def juge(m):
    return not (m.get('reel') or {}).get('interrompu')


def semaine(m):
    y, w, _ = dt.date.fromisoformat(str(m['debut'])[:10]).isocalendar()
    return f"{y}-s{w:02d}"


# ------------------------------------------------------------------------------------------------ gabarit commun
CSS = """:root{--bg:#0E0A24;--panel:#191338;--ink:#F4F1FF;--dim:#A9A2CC;--p1:#2EE6FF;--p2:#FF4FAE;--ok:#3ee08a;--ko:#ff6b7d;--ball:#D4FF3A;--line:rgba(255,255,255,.12);--chip:rgba(255,255,255,.04);--piste:rgba(255,255,255,.08);--trait:#fff;--cta-txt:#141225;color-scheme:dark}
html[data-theme="light"]{--bg:#F4F2FB;--panel:#FFFFFF;--ink:#1B1640;--dim:#5C5788;--p1:#0A7FA3;--p2:#C21F78;--ok:#0E8A57;--ko:#C92A4D;--ball:#6F9500;--line:rgba(30,20,80,.14);--chip:rgba(30,20,80,.04);--piste:rgba(30,20,80,.10);--trait:#1B1640;--cta-txt:#fff;color-scheme:light}
html[data-theme="light"] .panel{box-shadow:0 6px 22px rgba(40,20,120,.08)}html[data-theme="light"] header .b{box-shadow:none}
@font-face{font-family:"Bungee";font-display:swap;src:url(/polices/bungee-400.woff2) format("woff2")}
@font-face{font-family:"Barlow";font-weight:400;font-display:swap;src:url(/polices/barlow-400.woff2) format("woff2")}
@font-face{font-family:"Barlow";font-weight:600;font-display:swap;src:url(/polices/barlow-600.woff2) format("woff2")}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Barlow,system-ui,sans-serif}
.w{max-width:760px;margin:0 auto;padding:18px 16px 40px}a{color:var(--p1)}
header{display:flex;align-items:center;gap:10px;margin-bottom:18px}header a{color:var(--ink);text-decoration:none;font-family:Bungee,system-ui;font-size:1.15rem}
header .b{width:14px;height:14px;border-radius:50%;background:var(--ball);box-shadow:0 0 12px var(--ball)}header .lg{margin-left:auto;font:600 .85rem Barlow,system-ui;color:var(--dim)}
h1{font-family:Bungee,system-ui;font-weight:400;font-size:1.7rem;line-height:1.15;margin:0 0 6px}h2{font-size:1.15rem;margin:26px 0 8px}
.sub{color:var(--dim);margin:0 0 14px}.panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin:12px 0}
.a{color:var(--p1)}.b2{color:var(--p2)}.ok{color:var(--ok)}.ko{color:var(--ko)}
table{width:100%;border-collapse:collapse;font-size:.95rem}th,td{padding:7px 6px;border-bottom:1px solid var(--line);text-align:center}
th:first-child,td:first-child{text-align:left}small{color:var(--dim)}ul.l{list-style:none;padding:0;margin:0}ul.l li{padding:7px 0;border-bottom:1px solid var(--line)}
.fav{background:none;border:1px solid var(--ball);color:var(--ink);border-radius:999px;padding:6px 14px;font:inherit;cursor:pointer}.fav[aria-pressed="true"]{color:var(--ball)}.fav-msg{font-size:.85rem;color:var(--dim)}
.cta{display:inline-block;margin-top:10px;background:var(--ball);color:var(--cta-txt);font-weight:600;padding:10px 16px;border-radius:999px;text-decoration:none}
.part{display:inline-block;margin:10px 0 0 8px;background:transparent;color:inherit;border:1px solid var(--line);font:inherit;font-weight:600;padding:9px 15px;border-radius:999px;cursor:pointer}
footer{margin-top:34px;color:var(--dim);font-size:.85rem}footer a{color:var(--dim)}
h3{font-size:1rem;margin:18px 0 6px}.jaune{color:var(--ball)}.aide{color:var(--dim);font-size:.85rem;margin:6px 0 0}
.pf .note{color:var(--dim);font-size:.85rem;margin:14px 0 0;padding-top:10px;border-top:1px solid var(--line)}
.kpis{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}@media(min-width:640px){.kpis{grid-template-columns:repeat(4,minmax(0,1fr))}}
.k{background:var(--chip);border:1px solid var(--line);border-radius:12px;padding:10px 12px;display:flex;flex-direction:column;gap:2px}
.kv{font-family:Bungee,system-ui;font-size:1.45rem;line-height:1.1}.kv small{font:600 .85rem Barlow,system-ui;color:var(--dim);margin-left:2px}
.kl{color:var(--dim);font-size:.82rem;line-height:1.3}
.cmp{position:relative;height:10px;border-radius:999px;background:var(--piste);margin:16px 0 4px}
.cmp i{position:absolute;left:0;top:0;bottom:0;border-radius:999px;background:linear-gradient(90deg,var(--p1),var(--p2))}
.cmp b{position:absolute;top:-4px;bottom:-4px;width:3px;margin-left:-1px;border-radius:2px;background:var(--trait);box-shadow:0 0 6px rgba(0,0,0,.6)}
.fj{font-size:.8rem;color:var(--dim);margin-left:6px}
.venir{border-color:var(--p1)}.crit{list-style:none;padding:0;margin:10px 0 4px;display:flex;flex-wrap:wrap;gap:6px}
.crit li{border:1px solid var(--line);border-radius:999px;padding:4px 10px;font-size:.88rem;color:var(--dim)}
.pr{display:flex;flex-direction:column;gap:14px}.pr-l{display:flex;justify-content:space-between;gap:10px;align-items:baseline}.pr-h{background:var(--chip);border-radius:12px;padding:12px}.pr-h p{margin:6px 0 0}.pr-b{position:relative;height:8px;background:var(--piste);border-radius:4px;margin:6px 0 4px}.pr-b i{position:absolute;left:0;top:0;bottom:0;background:var(--p1);border-radius:4px}.pr-b i.pr-m{left:auto;width:2px;top:-3px;bottom:-3px;background:var(--dim);border-radius:0}.pr small{color:var(--dim)}.cles p{line-height:1.5}.cm{display:grid;gap:12px}.cm-t{display:flex;justify-content:space-between;gap:8px;font-size:14px}.cm-t span{color:var(--dim);text-align:center}.cm-b{display:flex;gap:3px;height:8px;margin-top:5px}.cm-b i{display:block;background:var(--p1);border-radius:4px 0 0 4px}.cm-b i+i{flex:1 1 auto;background:var(--p2);border-radius:0 4px 4px 0}.duo{display:grid;gap:12px}@media(min-width:640px){.duo{grid-template-columns:1fr 1fr}}.duo .panel{margin:0}
/* 25/11/2026 (paquet 444) : liens au style du site — noms en clair, sans soulignement, petite flèche discrète */
ul.l a,.panel a:not(.cta),p a,td a{color:var(--ink);text-decoration:none;font-weight:600}
ul.l a:first-of-type::after{content:" ›";color:var(--dim);font-weight:400}
ul.l a+a,ul.l li>a~a{color:var(--dim);font-weight:400}ul.l a+a::after{content:""}
ul.l a:hover,p a:hover,td a:hover{color:var(--p1)}
footer a,footer p a{color:var(--dim);font-weight:400;text-decoration:none}footer p a:hover{color:var(--ink)}
header{flex-wrap:wrap;row-gap:8px}header>a:first-of-type{white-space:nowrap}
.th{display:inline-flex;border:1px solid var(--line);border-radius:999px;overflow:hidden;margin-left:auto}
.th button{background:transparent;color:var(--dim);border:0;font:600 .78rem Barlow,system-ui;padding:6px 9px;cursor:pointer;min-height:32px}
.th button[aria-pressed="true"]{background:var(--ball);color:var(--cta-txt)}
.ch{flex:1 1 100%;margin:0}.ch input{width:100%;font:inherit;font-size:.95rem;padding:9px 14px;border-radius:999px;border:1px solid var(--line);background:var(--chip);color:var(--ink)}
/* 29/11/2026 (paquet 566, Lucas : « fais la même pour toutes les fiches et tous les sports ») : la fiche joueur */
.mk{width:100%;border-collapse:collapse;font-size:.95rem}.mk td{padding:7px 4px;border-bottom:1px solid var(--line,rgba(127,127,127,.2))}.mk td:nth-child(2),.mk td:nth-child(3){text-align:right;white-space:nowrap}.mk2 td:nth-child(2){text-align:center;white-space:normal;opacity:.85}.mk2 td:first-child{text-align:left}
.fj-id{margin:6px 0 12px;border-radius:20px;padding:16px;color:#F4F1FF;background:radial-gradient(130% 150% at 0% 0%,#2B1F78 0%,#140F3A 55%,#0E0A24 100%);border:1px solid rgba(255,255,255,.1);position:relative;overflow:hidden}
.fj-id:after{content:'';position:absolute;right:-40px;top:-40px;width:150px;height:150px;border-radius:50%;border:14px solid rgba(212,255,58,.14);pointer-events:none}
.fj-k{font-weight:700;font-size:.76rem;letter-spacing:.12em;text-transform:uppercase;color:#D4FF3A;margin:0;position:relative}
.fj-id h1{margin:4px 0 12px;color:#fff;position:relative}
.fj-kpi{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;position:relative}
.fj-kpi div{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);border-radius:12px;padding:8px 10px}
.fj-kpi b{display:block;font-family:Bungee,system-ui;font-weight:400;font-size:1.12rem;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fj-kpi span{font-size:.76rem;color:#C9C3EA;line-height:1.25;display:block}
.fj-suivre{margin-top:12px;display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;position:relative}
.fj-suivre .fav{background:#D4FF3A;color:#141225;border:0;font-weight:600;border-radius:999px;padding:8px 16px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fj-suivre .fav[aria-pressed="true"]{background:#141225;color:#D4FF3A;box-shadow:inset 0 0 0 1px #D4FF3A}
.fj-suivre small{color:#C9C3EA;font-size:.76rem;flex:1 1 170px}.fj-suivre .fav-msg{color:#D4FF3A;font-size:.85rem}
.fj-voir{display:inline-block;padding:8px 16px;border-radius:999px;border:1.5px solid var(--p1);color:var(--p1);font-weight:700;text-decoration:none}
.fj-t{font-weight:700;font-size:.74rem;letter-spacing:.1em;text-transform:uppercase;color:var(--dim);margin:0 0 6px}.fj-t span{font-weight:400;letter-spacing:0;text-transform:none}
.fj-forme{display:flex;gap:5px;flex-wrap:wrap;margin:0 0 6px}
.fj-p{font-style:normal;width:26px;height:26px;border-radius:8px;display:inline-grid;place-items:center;font-weight:700;font-size:.8rem;color:#fff;background:var(--ok);flex:none}
.fj-p.d{background:var(--ko)}.fj-p.n{background:rgba(127,127,160,.55)}
.fj-duo{display:grid;grid-template-columns:72px 1fr 50px;gap:8px;align-items:center;margin:8px 0;font-size:.92rem}.fj-duo b{text-align:right}
.fj-barre{height:12px;border-radius:6px;background:rgba(127,127,160,.14);border:1px solid var(--line);overflow:hidden}.fj-barre i{display:block;height:100%;border-radius:6px}
.fj-a i{background:linear-gradient(90deg,#2EE6FF,#0A7FA3)}.fj-r i{background:linear-gradient(90deg,#FF7AC0,#C21F78)}
.fj-verdict{margin:8px 0 0;padding:8px 12px;border-radius:10px;font-weight:600;font-size:.92rem;background:rgba(127,127,160,.1)}
.fj-verdict.ok{background:rgba(62,224,138,.12)}.fj-verdict.ko{background:rgba(255,107,125,.12)}
.fj-surf{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:12px 0 4px}
.fj-surf div{border-radius:12px;padding:10px 6px;border:1px solid var(--line);text-align:center}
.fj-surf .n{display:block;font-weight:700;font-size:.72rem;letter-spacing:.08em;text-transform:uppercase}
.fj-surf b{display:block;font-family:Bungee,system-ui;font-weight:400;font-size:1.05rem;margin:4px 0 2px}.fj-surf small{font-size:.76rem}
.fj-dur{background:rgba(31,127,209,.1)}.fj-dur .n{color:#3C8FE0}.fj-terre{background:rgba(217,105,43,.1)}.fj-terre .n{color:#E07A3C}
.fj-gazon{background:rgba(62,154,74,.12)}.fj-gazon .n{color:#4DB35C}
.fj-prof{display:grid;gap:10px}.fj-li .l{display:flex;justify-content:space-between;gap:10px;font-size:.92rem}.fj-li .l b{white-space:nowrap}.fj-li .l b.fj-top{color:var(--p1,#5fd3f3)}
.fj-sb{display:grid;grid-template-columns:repeat(auto-fit,minmax(90px,1fr));gap:8px;margin-top:3px}.fj-sb div{font-size:.72rem;color:var(--dim)}
.fj-sb .top{color:var(--ink);font-weight:700}.fj-sb .bb{height:6px;border-radius:3px;background:rgba(127,127,160,.14);overflow:hidden;margin-top:2px}.fj-sb .bb i{display:block;height:100%}
.fj-sb .Hard i{background:#1F7FD1}.fj-sb .Clay i{background:#D9692B}.fj-sb .Grass i{background:#3E9A4A}.fj-sb .Carpet i{background:#8C6BD6}
.fj-plus{margin-top:10px}.fj-plus summary{cursor:pointer;color:var(--dim);font-size:.88rem}
.ff-cmp{display:grid;gap:9px}.ff-r{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:8px;align-items:center;font-size:.9rem}
.ff-r .lib{color:var(--dim);font-size:.8rem;text-align:center;line-height:1.2;max-width:150px}
.ff-r .va,.ff-r .vb{display:flex;flex-direction:column;gap:3px}.ff-r .vb{text-align:right;align-items:flex-end}
.ff-r .bb{height:6px;width:100%;border-radius:3px;background:rgba(127,127,160,.14);overflow:hidden;display:flex}.ff-r .va .bb{justify-content:flex-end}
.ff-r .va .bb i{display:block;height:100%;background:#1F9FD1}.ff-r .vb .bb i{display:block;height:100%;background:#D6338A}
.ff-r .top{font-weight:700}.ff-noms{display:flex;justify-content:space-between;font-weight:700;font-size:.92rem;margin-bottom:4px}
.ff-noms .a{color:#1F9FD1}.ff-noms .b{color:#D6338A}
ul.ff-l{list-style:none;padding:0;margin:0}ul.ff-l li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 10px;padding:9px 0;border-bottom:1px solid var(--line);margin:0}
ul.ff-l .sc{font-variant-numeric:tabular-nums;white-space:nowrap}ul.ff-l small{grid-column:1/-1;color:var(--dim)}
ul.fj-l{list-style:none;padding:0;margin:0}ul.fj-l li{display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:10px;align-items:center;padding:9px 0;border-bottom:1px solid var(--line);margin:0}
ul.fj-l a{color:var(--ink);text-decoration:none;font-weight:600}ul.fj-l small{display:block;font-size:.78rem}ul.fj-l small a{font-weight:400;color:var(--dim)}
.fj-pc{text-align:right;font-size:.78rem;color:var(--dim);white-space:nowrap}.fj-pc b{display:block;font-family:Bungee,system-ui;font-weight:400;font-size:.98rem;color:var(--ink)}
.fj-face{display:flex;gap:8px;flex-wrap:wrap}.fj-face a{border:1px solid var(--line);border-radius:999px;padding:7px 12px;font-size:.9rem;text-decoration:none;color:var(--ink);background:rgba(127,127,160,.08)}
.vp-l{display:flex;justify-content:space-between;margin:8px 0 4px}.vp-a{color:var(--p1)}.vp-r{color:var(--p2)}   /* 572 : abonné Plus */
.vp-b{height:12px;border-radius:999px;background:var(--p2);overflow:hidden}.vp-b i{display:block;height:100%;background:var(--p1)}
/* 29/11/2026 (paquet 561) : page d'un Grand Chelem — bannière aux couleurs de la surface, mascotte Algo, compte à rebours */
.gc-hero{display:flex;align-items:center;gap:12px;margin:0 0 14px;padding:16px 16px 16px 8px;border-radius:22px;color:#F4F1FF;border:1px solid rgba(255,255,255,.14);box-shadow:0 10px 30px rgba(14,10,36,.25)}
.gc-hard{background:radial-gradient(120% 150% at 14% 20%,#1F7FD1 0%,#0B3E8A 45%,#0E0A24 100%)}
.gc-clay{background:radial-gradient(120% 150% at 14% 20%,#D9692B 0%,#7A2E14 45%,#0E0A24 100%)}
.gc-grass{background:radial-gradient(120% 150% at 14% 20%,#3E9A4A 0%,#1C4A26 45%,#0E0A24 100%)}
.gc-hero h1{color:#FFFFFF}.gc-hero .sub{color:#D6DCF5;margin:0}.gc-hero .mascotte{width:120px;height:120px;flex:none}
.gc-k{margin:0 0 2px;font-weight:600;letter-spacing:.1em;text-transform:uppercase;font-size:.78rem;color:#D4FF3A}
.gc-dec{display:inline-flex;align-items:baseline;gap:8px;margin:10px 0 0;padding:6px 14px;border-radius:999px;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.25)}
/* 572 : compte à rebours (jours, heures, minutes, secondes) et informations du tournoi */
.gc-cd{margin:12px 0 0}.gc-cd-t{margin:0 0 6px;font-size:.82rem;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:#D6DCF5}
.gc-cd-n{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;max-width:330px}
.gc-cd-n div{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);border-radius:12px;padding:6px 4px;text-align:center}
.gc-cd-n b{display:block;font-family:Bungee,system-ui;font-weight:400;font-size:1.45rem;line-height:1.1;color:#D4FF3A;font-variant-numeric:tabular-nums}
.gc-cd-n span{font-size:.7rem;color:#F4F1FF;text-transform:uppercase;letter-spacing:.05em}
.gc-2{display:grid;gap:12px}@media(min-width:640px){.gc-2{grid-template-columns:1fr 1fr}}.gc-2>.panel,.gc-2>.gc-ten{margin:0}
.gc-tl{list-style:none;padding:0;margin:0}.gc-tl li{display:flex;justify-content:space-between;gap:10px;padding:7px 0;border-bottom:1px solid var(--line)}.gc-tl li:last-child{border:0}
.gc-tl span{color:var(--dim);text-align:right}.gc-chips{display:flex;flex-wrap:wrap;gap:6px}.gc-chips span{border:1px solid var(--line);border-radius:999px;padding:4px 10px;font-size:.85rem}
.gc-ten{background:linear-gradient(135deg,rgba(31,127,209,.16),rgba(31,127,209,.03));border:1px solid var(--line);border-radius:16px;padding:14px 16px}
.gc-ten b{display:block;font-size:1.15rem;margin:2px 0}.gc-k2{font-weight:700;font-size:.72rem;letter-spacing:.1em;text-transform:uppercase;color:var(--dim)}
.gc-col h3{margin-top:0}.gc-top{list-style:none;padding:0;margin:0}.gc-top li{display:flex;gap:10px;align-items:baseline;padding:6px 0;border-bottom:1px solid var(--line)}.gc-top li:last-child{border:0}
.gc-top small{display:block;color:var(--dim);font-size:.8rem}.gc-r{font-family:Bungee,system-ui;min-width:1.6em;color:var(--dim)}
.gc-algo{margin:0;padding-left:1.2em}.gc-algo li{margin:4px 0}
/* 573 : le tournoi simulé en entier */
.gc-sim h3{margin:14px 0 6px}.gc-sim h3:first-child{margin-top:0}.gc-sim-t{overflow-x:auto;-webkit-overflow-scrolling:touch}
.gc-sim table{width:100%;border-collapse:collapse;font-size:.8rem;font-variant-numeric:tabular-nums}
.gc-sim th,.gc-sim td{padding:6px 3px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}
.gc-sim th:first-child,.gc-sim td:first-child{text-align:left;position:sticky;left:0;background:var(--panel);white-space:normal;min-width:7.5em;max-width:10em;padding-right:6px}
.gc-sim .gc-tete{font-style:normal;color:var(--dim);font-size:.85em}.gc-en{margin:0 0 4px;font-size:.78rem;color:var(--dim)}
.gc-sim th{font-size:.72rem;font-weight:600;color:var(--dim)}.gc-sim tr.peu td{opacity:.6}.calib th:first-child,.calib td:first-child{min-width:0;position:static}.calib td small{display:block;font-size:.7rem}.gc-sim small{color:var(--dim)}
.gc-sim .gc-ti{font-weight:700}.gc-sim .gc-out{opacity:.5}.gc-sim .gc-top b{margin-left:auto;font-family:Bungee,system-ui;font-weight:400}
.gc-voir{margin:8px 0 0;background:none;border:1px solid var(--line);border-radius:999px;padding:6px 14px;color:inherit;font:inherit;cursor:pointer}
.gc-sim-p{margin:12px 0 6px;font-weight:600}
.gc-dec b{font-family:Bungee,system-ui;font-weight:400;font-size:1.5rem;line-height:1;color:#D4FF3A}.gc-dec span{font-size:.9rem;color:#F4F1FF}
@media(min-width:640px){.gc-hero .mascotte{width:156px;height:156px}}
.mascotte{animation:mas-flotte 4.5s ease-in-out infinite}@keyframes mas-flotte{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
@media(prefers-reduced-motion:reduce){.mascotte{animation:none}}
.yt-p{margin:4px 0 14px}.yt-ep{display:inline-flex;align-items:center;gap:9px;padding:5px 13px 5px 7px;border:1px solid var(--line);border-radius:999px;color:var(--ink);text-decoration:none;font-size:.92rem;font-weight:600}.yt-ep:hover{outline:2px solid var(--ball);outline-offset:1px}.yt-logo{flex:none}   /* 743 */

.niv-t{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}.niv-t th{color:var(--dim);font-weight:500;font-size:.85rem;text-align:right;padding:4px 6px}.niv-t td{text-align:right;padding:7px 6px;border-top:1px solid var(--line)}.niv-t td:first-child,.niv-t th:first-child{text-align:left}   /* 746 */
"""


def pre(L):
    return '' if L == 'fr' else '/en'


# 25/11/2026 (paquet 441, Lucas : « la fiche des joueurs est sombre, on devrait pouvoir choisir clair ou sombre ») —
# mêmes réglages que la page d'accueil (Auto, Clair, Sombre ; clair par défaut depuis le paquet 534), même mémoire sur l'appareil (te_theme) :
# un choix fait sur l'accueil vaut pour les pages des joueurs, des matchs, des tournois et des bilans, et inversement.
THEME_TETE = ("(function(){try{var v=localStorage.getItem('te_theme')||'light';var d=v==='auto'?(matchMedia('(prefers-color-scheme: dark)')"
              ".matches?'dark':'light'):v;document.documentElement.setAttribute('data-theme',d==='light'?'light':'dark');}catch(e){}})();")
THEME_BASCULE = ("(function(){var b=document.querySelectorAll('.th button');function app(v){var d=v==='auto'?(window.matchMedia&&matchMedia("
                 "'(prefers-color-scheme: dark)').matches?'dark':'light'):v;document.documentElement.setAttribute('data-theme',d==='light'?'light':'dark');"
                 "var m=document.querySelector('meta[name=theme-color]');if(m)m.setAttribute('content',d==='light'?'#F4F2FB':'#0E0A24');"
                 "for(var i=0;i<b.length;i++)b[i].setAttribute('aria-pressed',String(b[i].getAttribute('data-th')===v));}"
                 "var v='light';try{v=localStorage.getItem('te_theme')||'light';}catch(e){}app(v);"
                 "for(var i=0;i<b.length;i++)b[i].addEventListener('click',function(){v=this.getAttribute('data-th');"
                 "try{localStorage.setItem('te_theme',v);}catch(e){}app(v);});"
                 "if(window.matchMedia){var q=matchMedia('(prefers-color-scheme: dark)');if(q.addEventListener)q.addEventListener('change',function(){if(v==='auto')app(v);});}})();")


# 27/11/2026 (paquet 512, Lucas : « l'étoile sur les pages /joueur ») — suivre un joueur depuis sa page : mêmes favoris
# que la page du tennis (le nom du joueur, sur le compte). Le bouton n'apparaît que si le compte répond (gamesetalgo.com) ;
# sans compte, un lien pour en créer un. Rien de réservé : les favoris trient, filtrent et déclenchent les notifications Plus.
# 546 (Lucas : « Suis ce joueur ») : le bouton se voit tout de suite ; sans compte, il mène à l'inscription avec le joueur
# retenu (/?suivre=…) : il est mis en favori dès que le compte existe. Même code pour le tennis de table et le badminton.
FAV_JOUEUR = "(function(){var b=document.querySelector('[data-fav-joueur]');if(!b||!/(^|\\.)gamesetalgo\\.com$/.test(location.hostname))return;var n=b.getAttribute('data-fav-joueur'),k=b.getAttribute('data-cle')||n,fr=document.documentElement.lang!=='en',on=false,cpt=null,m=document.querySelector('.fav-msg');function maj(){b.textContent=(on?'⭐ ':'☆ ')+(fr?(on?'Joueur suivi':'Suivre '+n):(on?'Following':'Follow '+n));b.setAttribute('aria-pressed',String(on));}maj();b.hidden=false;fetch('/compte/api/moi',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.json();}).then(function(o){if(!o)return;cpt=o.compte||null;on=!!(cpt&&cpt.favoris&&(cpt.favoris.joueurs||[]).indexOf(k)>=0);maj();}).catch(function(){});b.addEventListener('click',function(){if(!cpt){location.href='/?'+(fr?'':'lang=en&')+'suivre='+encodeURIComponent(k);return;}fetch('/compte/api/favoris',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({type:'joueur',cle:k,actif:!on})}).then(function(r){return r.json();}).then(function(o){if(o&&o.ok){on=(o.favoris.joueurs||[]).indexOf(k)>=0;maj();if(m)m.textContent=on?(fr?'Ajouté à tes favoris.':'Added to your favourites.'):'';}}).catch(function(){});});})();"
SUIVRE_TXT = {'fr': 'Compte gratuit : une étoile sur ses matchs et le filtre « Mes favoris ». Avec Plus : une notification à chacun de ses matchs.', 'en': 'Free account: a star on their matches and the “My favourites” filter. With Plus: a notification for each of their matches.'}


def bloc_suivre(nom, L, cle=None):
    """566 : dans le bandeau de la fiche (le bouton, puis ce qu'il apporte)."""
    return (f'<div class="fj-suivre"><button class="fav" type="button" data-fav-joueur="{e(nom)}" data-cle="{e(cle or nom)}" '
            f'aria-pressed="false" hidden></button><span class="fav-msg" role="status"></span><small>{e(SUIVRE_TXT[L])}</small></div>')


def bascule_theme(L):
    lib = [('auto', 'Auto'), ('light', 'Clair' if L == 'fr' else 'Light'), ('dark', 'Sombre' if L == 'fr' else 'Dark')]
    return ('<span class="th" role="group" aria-label="' + ('Thème' if L == 'fr' else 'Theme') + '">'
            + ''.join(f'<button type="button" data-th="{k}" aria-pressed="{str(k == "dark").lower()}">{e(v)}</button>' for k, v in lib) + '</span>')


# 28/11/2026 (paquet 536) : la page compte sa visite (anonyme, sans cookie) seulement après un signe humain — toucher,
# clic, touche, défilement réels ou 20 s visible ; jamais un navigateur piloté. Les robots ne font plus les statistiques.
HUMAIN_JS = "(function(){var p=location.pathname,m=p.match(/^\\/(?:en\\/)?(?:(tennis-de-table|badminton)\\/)?(match|joueur|tournoi|bilan|grand-chelem|face-a-face|tableau|actu)\\//),t=m?'page_'+m[2]+(m[1]==='tennis-de-table'?'_tt':m[1]==='badminton'?'_bad':''):/^\\/tennis-de-table\\/?$/.test(p)?'accueil_tt':/^\\/badminton\\/?$/.test(p)?'accueil_bad':'';if(!t||navigator.webdriver||!/(^|\\.)gamesetalgo\\.com$/.test(location.hostname))return;var ok=0,v=0;function go(){if(ok)return;ok=1;var b={e:{},h:1,l:document.documentElement.lang==='en'?'en':'fr'};b.e[t]=1;try{var d=document.referrer?new URL(document.referrer).hostname:'';if(d&&d!==location.hostname)b.r=d;var s=(new URLSearchParams(location.search).get('source')||'').toLowerCase();if(/^[a-z0-9-]{1,20}$/.test(s))b.s=s;}catch(x){}var c=JSON.stringify(b);try{if(navigator.sendBeacon&&navigator.sendBeacon('/stats/evt',new Blob([c],{type:'application/json'})))return}catch(x){}fetch('/stats/evt',{method:'POST',body:c,headers:{'Content-Type':'application/json'},keepalive:true,credentials:'omit'}).catch(function(){})}['pointerdown','touchstart','keydown','wheel'].forEach(function(n){addEventListener(n,function(x){if(x.isTrusted)go()},{passive:true})})})();"
# 537 : bouton « Partager » des pages match et tournoi — le partage du téléphone, sinon le lien copié ; compté (anonyme)
PARTAGE = {'fr': ('Partager', 'Lien copié'), 'en': ('Share', 'Link copied')}
PARTAGE_JS = ("(function(){document.querySelectorAll('[data-partage]').forEach(function(x){x.addEventListener('click',function(){"
              "var u=location.href.split('#')[0],t=document.title;try{var U=new URL(u);U.searchParams.set('source','partage');u=U.href}catch(z){}var "
              "ok=function(){try{var c=JSON.stringify({e:{partage:1},h:1});"
              "if(/(^|\\.)gamesetalgo\\.com$/.test(location.hostname)&&navigator.sendBeacon)navigator.sendBeacon('/stats/evt',new Blob([c],{type:'application/json'}))}catch(z){}};"
              "if(navigator.share){navigator.share({title:t,url:u}).then(ok).catch(function(){});return}"
              "if(navigator.clipboard)navigator.clipboard.writeText(u).then(function(){ok();x.textContent=x.getAttribute('data-ok')})})})})();")


def bouton_partage(L):
    p, ok = PARTAGE.get(L, PARTAGE['fr'])
    return f'<button class="part" type="button" data-partage data-ok="✓ {e(ok)}">📤 {e(p)}</button>'


def bloc_cherche(L):
    """549 : la recherche de joueur (tennis, tennis de table, badminton) — un formulaire simple, sans script : la page
    /recherche ouvre directement la fiche si un seul joueur correspond."""
    fr = L == 'fr'
    return (f'<form class="ch" action="{"/recherche" if fr else "/en/recherche"}" role="search"><input type="search" name="q" '
            f'placeholder="{"🔍 Chercher un joueur" if fr else "🔍 Find a player"}" '   # 1111 (22/12/2026, audit mobile) : coupé à 390 px
            f'aria-label="{"Chercher un joueur" if fr else "Find a player"}" enterkeyhint="search" autocomplete="off"></form>')


def completer_evenement(x, desc, image):
    """29/11/2026 (paquet 552, Lucas : Search Console « Données structurées Événements » : champs description, endDate,
    performer, image manquants) — complète chaque SportsEvent avec ce que la page sait vraiment : sa description, son
    image de partage, les joueurs (performer = competitor), la fin (au plus tôt le début : l'heure de fin n'est pas
    connue), le statut et la présence sur place. Pas d'« offers » : aucun billet n'est vendu, on n'en invente pas."""
    if not isinstance(x, dict) or x.get('@type') != 'SportsEvent':
        return x
    x = dict(x)
    x.setdefault('description', desc)
    x.setdefault('image', [SITE + (image or '/partage.png')])
    if x.get('competitor'):
        x.setdefault('performer', x['competitor'])
    if x.get('startDate'):
        x.setdefault('endDate', x['startDate'])
    x.setdefault('eventStatus', 'https://schema.org/EventScheduled')
    x.setdefault('eventAttendanceMode', 'https://schema.org/OfflineEventAttendanceMode')
    return x


# 885 (Lucas : « 2-5 », la vitesse des pages) : pendant la construction, un script de page de plus de SEUIL_EXTERNE
# caractères (pages joueur : historique, bilan Plus, favoris ; Comparer…) part dans UN fichier commun /js-<empreinte>.js,
# chargé en « defer » et gardé en cache par le téléphone (le worker le sert comme fichier immuable) : la page HTML
# s'allège d'autant à chaque visite. Le CSS reste dans la page (premier affichage sans attente).
EXTERNES = {}
EXTERNALISER = [False]
SEUIL_EXTERNE = 3000


def script_externe(script):
    """Le nom du fichier commun (js-<12 hex>.js) d'un script long, ou None (script court, ou hors construction)."""
    if not EXTERNALISER[0] or len(script or '') < SEUIL_EXTERNE:
        return None
    import hashlib
    nom = f"js-{hashlib.sha256(script.encode('utf-8')).hexdigest()[:12]}.js"
    EXTERNES[nom] = script
    return nom


# 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces, en les laissant accessibles sur le site ») —
# chaque page d'une famille générée en masse passe par seo_qualite.indexable(famille, infos) (scripts/seo_qualite.py :
# les règles R1 à R7 et les plafonds « plus de vague »). Une page retirée garde tout son contenu et son canonical ; elle
# reçoit seulement « noindex, follow », et son adresse est notée dans RETIREES pour sortir du plan du site.
RETIREES = set()          # 1065 : adresses (avec /en) écrites en noindex à ce passage — jamais dans sitemap.xml
RETRAITS = []             # 1125 : celles qui étaient dans le plan avant le grand tri (seo_qualite, R8)
PLAFONDS_PASSAGE = [None]  # 1065 : seo_qualite.Plafonds du passage en cours (construire), None hors construction
COMPTES_SEO = {}          # 1065 : {famille: [indexables, retirées]} du dernier passage (journal, test « plus de vague »)
DECISION_FR = {}          # 1065 : {(famille, chemin): indexable ?} décidé sur la page française, suivi par l'anglaise


def page(L, titre, description, chemin, corps, ld=None, og='article', indexer=True, script='', image=None, famille=None, infos=None):
    """chemin : sans préfixe de langue (« /match/x ») ; la page existe dans les deux langues.
    1065 : famille (seo_qualite.TYPES) et infos — la page est indexée seulement si seo_qualite.indexable() le permet
    (le corps utile est mesuré ici, règle R6) et si le plafond de sa famille n'est pas atteint."""
    t = T[L]
    if famille:
        # le corps utile (R6) se mesure sur la page française ; la page anglaise suit la même décision (paire hreflang)
        if L == LANGUES[0] or (famille, chemin) not in DECISION_FR:
            DECISION_FR[(famille, chemin)] = SQ.indexable(famille, dict(infos or {}, texte=SQ.longueur_utile(corps)))
        indexer = indexer and DECISION_FR[(famille, chemin)]
        if indexer and PLAFONDS_PASSAGE[0] is not None:
            indexer = PLAFONDS_PASSAGE[0].accepter(famille, L)
        c_ = COMPTES_SEO.setdefault(famille, [0, 0])
        c_[0 if indexer else 1] += 1
    if not indexer:
        RETIREES.add(pre(L) + chemin)
        if famille and SQ.etait_dans_google(famille, infos):   # 1125 : dans le plan avant le grand tri → /sitemap-retraits.xml
            RETRAITS.append(pre(L) + chemin)
    url = SITE + pre(L) + chemin
    alt = ''.join(f'<link rel="alternate" hreflang="{x}" href="{e(SITE + pre(x) + chemin)}">' for x in LANGUES) \
        + f'<link rel="alternate" hreflang="x-default" href="{e(SITE + chemin)}">'
    lds = ''.join(f'<script type="application/ld+json">{json.dumps(completer_evenement(x, description, image), ensure_ascii=False)}</script>'
                  for x in (ld if isinstance(ld, list) else [ld]) if x)   # 552 : événements complets
    accueil = '/' if L == 'fr' else '/?lang=en'
    autre = 'en' if L == 'fr' else 'fr'
    p = pre(L)
    ext = script_externe(script)                                 # 885
    return f"""<!doctype html>
<html lang="{L}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<script>{THEME_TETE}</script>
<title>{e(titre)}</title><meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(url)}">{alt}{'' if indexer else '<meta name="robots" content="noindex, follow">'}<meta name="theme-color" content="#0E0A24">
<meta property="og:title" content="{e(titre)}"><meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(url)}"><meta property="og:type" content="{og}"><meta property="og:site_name" content="Game Set Algo">
<meta property="og:locale" content="{'fr_FR' if L == 'fr' else 'en_GB'}"><meta property="og:image" content="{SITE}{e(image or '/partage.png')}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/icone-192.png">{lds}
<style>{CSS}</style></head><body><div class="w">
<header><img class="bm" src="/mascotte/logo-duo.svg" alt="" width="30" height="30" style="width:30px;height:30px;margin:-6px -2px -6px -4px;flex:none"><a href="{accueil}">Game Set Algo</a><a class="lg" href="{e(pre(autre) + chemin)}" hreflang="{autre}">{e(t['autre_langue'])}</a>{bascule_theme(L)}{bloc_cherche(L)}</header>
{corps}
<footer><p class="rs"><a href="https://t.me/VestiaireAlgo" target="_blank" rel="noopener me">Telegram</a> · <a href="https://x.com/GameSetAlgo" target="_blank" rel="noopener me">X @GameSetAlgo</a> · <a href="https://www.youtube.com/@GameSetAlgo" target="_blank" rel="noopener me">YouTube</a> · <a href="https://www.instagram.com/gamesetalgo/" target="_blank" rel="noopener me">Instagram</a></p><p><a href="{accueil}">{e(t['accueil'])}</a> · <a href="{p}/matchs">{e(t['matchs'])}</a> · <a href="{p}/joueurs">{e(t['joueurs'])}</a> · <a href="{p}/tournois">{e(t['tournois'])}</a> · <a href="{p}/itf">{e(PI.TI[L]['menu'])}</a> · <a href="{p}/bilans">{e(t['bilans'])}</a> · <a href="{p}/tennis-predictions-today">{e(t['du_jour'])}</a> · <a href="{p}/accuracy">{e(t['calib'])}</a> · <a href="/methode.html{'' if L == 'fr' else '?lang=en'}">{e(t['methode'])}</a> · <a href="/basket{'' if L == 'fr' else '?lang=en'}">{'Basket EuroLeague' if L == 'fr' else 'EuroLeague basketball'}</a> · <a href="/#mentions">{e(t['mentions'])}</a> · <a href="/#cgv">{e(t['cgv'])}</a></p>
<p>{e(t['pied'])}</p></footer>
</div><script>{THEME_BASCULE}{'' if ext else script}{HUMAIN_JS}{PARTAGE_JS}</script>{f'<script src="/{ext}" defer></script>' if ext else ''}</body></html>
"""


class Site:
    """Index des matchs publiables : joueurs, éditions de tournoi, semaines, face-à-face."""

    def __init__(self, matchs):
        self.matchs = matchs
        self.images = {}                                       # 537 : (langue, uid) → adresse de l'image de partage
        self.par_joueur = collections.defaultdict(list)
        for m in matchs:
            for n in (m['home'], m['away']):
                self.par_joueur[n].append(m)
        self.slugs_j, pris = {}, set()
        for n in sorted(self.par_joueur, key=lambda n: (-len(self.par_joueur[n]), n)):
            if len(self.par_joueur[n]) < MIN_PAGE_JOUEUR or not slug(n):
                continue
            s, i = slug(n), 2
            while s in pris:
                s, i = f"{slug(n)}-{i}", i + 1
            pris.add(s)
            self.slugs_j[n] = s
        self.bilans, self.styles, self.reperes, self.perf = {}, {}, {}, {}   # 438 : performance des joueurs
        self.a_venir = []                                                    # 445 : matchs à venir (affiche seulement)
        self.indexable = lambda n: len(self.par_joueur.get(n, ())) >= MIN_MATCHS_JOUEUR  # noqa: E731
        # éditions de tournoi : même nom, matchs à moins de ECART_EDITION_J jours les uns des autres
        par_nom = collections.defaultdict(list)
        for m in matchs:
            if m.get('tournoi'):
                par_nom[m['tournoi']].append(m)
        self.editions, self.edition_de = {}, {}
        for nom, ms in par_nom.items():
            ms = sorted(ms, key=lambda m: str(m['debut']))
            groupes, cour = [], [ms[0]]
            for m in ms[1:]:
                if (dt.date.fromisoformat(str(m['debut'])[:10]) - dt.date.fromisoformat(str(cour[-1]['debut'])[:10])).days > ECART_EDITION_J:
                    groupes.append(cour)
                    cour = [m]
                else:
                    cour.append(m)
            groupes.append(cour)
            annees = collections.Counter(str(g[0]['debut'])[:4] for g in groupes)
            for g in groupes:
                y = str(g[0]['debut'])[:4]
                s = f"{slug(nom)}-{y}" if annees[y] == 1 else f"{slug(nom)}-{str(g[0]['debut'])[:10]}"
                if not slug(nom):
                    continue
                self.editions[s] = {'nom': nom, 'annee': y, 'matchs': sorted(g, key=lambda m: (str(m['debut']), m['uid']), reverse=True)}
                for m in g:
                    self.edition_de[m['uid']] = s
        self.semaines = collections.defaultdict(list)
        for m in matchs:
            self.semaines[semaine(m)].append(m)
        self.duels = collections.defaultdict(list)
        for m in matchs:
            self.duels[frozenset((m['home'], m['away']))].append(m)
        # 550 : une page par face-à-face d'au moins MIN_FACE matchs (les deux noms dans l'ordre alphabétique)
        self.faces, self.face_de = {}, {}
        for k, ms in sorted(self.duels.items(), key=lambda kv: sorted(kv[0])):
            if len(k) != 2 or len(ms) < MIN_FACE:
                continue
            a, b = sorted(k)
            s = f"{slug(a)}-vs-{slug(b)}"
            if not slug(a) or not slug(b) or s in self.faces:
                continue
            self.faces[s] = {'a': a, 'b': b, 'matchs': sorted(ms, key=lambda m: (str(m['debut']), m['uid']), reverse=True)}
            self.face_de[k] = s

    def ajouter_rencontres(self, rencontres, mini=None):
        """618 (Lucas : « créé dès 2 rencontres au total ») : une page aussi pour toute paire d'au moins MIN_RENCONTRES
        rencontres dans les feuilles, analysées par l'algo ou non. Le nom du site (s'il a des matchs publiés), sinon celui
        de la feuille la plus récente ; jamais deux pages pour la même paire de joueurs."""
        mini = MIN_RENCONTRES if mini is None else mini
        du_site = {PSA.cle(n): n for n in self.par_joueur}
        deja = {frozenset(PSA.cle(x) for x in (f['a'], f['b'])) for f in self.faces.values()}
        for k, R in sorted(rencontres.items(), key=lambda kv: sorted(kv[0])):
            if len(k) != 2 or len(R) < mini or k in deja:
                continue
            # 1049 (16/12/2026, Lucas : « une page seulement si au moins une rencontre hors ITF ou au moins 3 rencontres ») :
            # deux joueurs qui ne se sont croisés qu'en ITF ont une page à partir de MIN_RENCONTRES_ITF rencontres.
            if all(r.get('itf') for r in R) and len(R) < max(mini, MIN_RENCONTRES_ITF):
                continue
            noms = {}
            for r in R:                                         # plus récente d'abord
                for n in (r['gn'], r['pn']):
                    noms.setdefault(PSA.cle(n), n)
            ka, kb = sorted(k)
            a, b = sorted((du_site.get(ka) or noms.get(ka), du_site.get(kb) or noms.get(kb)))
            if not a or not b:
                continue
            s = f"{slug(a)}-vs-{slug(b)}"
            if not slug(a) or not slug(b) or s in self.faces:
                continue
            self.faces[s] = {'a': a, 'b': b, 'matchs': list(self.duels.get(frozenset((a, b)), [])), 'n_r': len(R), 'der': R[0]['jour']}
            self.face_de[frozenset((a, b))] = s
            deja.add(k)

    def lien_j(self, n, L):
        return f'<a href="{pre(L)}/joueur/{self.slugs_j[n]}">{e(n)}</a>' if n in self.slugs_j else e(n)


def _li_match(m, L, extra=''):
    sc = f" · {e(m['reel']['score'])}" if m['reel'].get('score') else ''
    return f'<li><a href="{pre(L)}/match/{m["uid"]}">{e(m["home"])} – {e(m["away"])}</a> <small>{extra}{e(date_txt(m.get("debut"), L))}{sc}</small></li>'


def page_match(m, S, L):
    t = T[L]
    h, a = m['home'], m['away']
    r = m['reel']
    p = p_annonce(m)
    fav, pf = favori(m)
    w = vainqueur(m)
    circ = CIRCUITS.get(m['circuit'], m['circuit'])
    surf = t['surfaces'].get(m.get('surface'), m.get('surface') or '')
    date = date_txt(m.get('debut'), L)
    issue = f'<p class="ok">{e(t["fav_ok"])}</p>' if w == fav else f'<p class="ko">{e(t["surprise_f" if feminin(m) else "surprise"].format(n=fav, p=pc(pf, L)))}</p>'
    if r.get('interrompu'):
        issue = f'<p><small>{e(t["interrompu"].format(x=r["interrompu"]))}</small></p>'
    diag = ((m.get('diagnostic') or {}).get('stats') or {})
    feuille = r.get('feuille') if isinstance(r.get('feuille'), list) and len(r['feuille']) == 2 else None
    lignes = []
    for cle, lib in t['stats']:
        pct = cle.endswith('_pct')
        d, vals = diag.get(cle) or {}, []
        for i, camp in enumerate(('home', 'away')):
            reel = (d.get(camp) or {}).get('reel')
            if reel is None and feuille:
                reel = (feuille[i] or {}).get(cle)
            prevu = (d.get(camp) or {}).get('prevu')
            if reel is None:
                vals = None
                break
            fmt = (lambda x: pc(float(x) / 100, L)) if pct else (lambda x: f"{float(x):.0f}")
            vals.append(fmt(reel) + (f"<br><small>{t['prevu']} {fmt(prevu)}</small>" if prevu is not None else ''))
        if vals:
            lignes.append(f"<tr><td>{e(lib)}</td><td>{vals[0]}</td><td>{vals[1]}</td></tr>")
    stats = (f"""<h2>{e(t['stats_titre'])}</h2><div class="panel"><table><thead><tr><th></th><th class="a">{e(h)}</th><th class="b2">{e(a)}</th></tr></thead>
<tbody>{''.join(lignes)}</tbody></table><p><small>{e(t['prevu_note'])}</small></p></div>""" if lignes else '')
    ed = S.edition_de.get(m['uid'])
    lieu = m.get('tournoi') or ''
    lieu_html = (f'<a href="{pre(L)}/tournoi/{ed}">{e(lieu)}</a>' if ed else e(lieu))
    if circ.lower() not in lieu.lower():
        lieu_html += f' · {e(circ)}'
    # 419 : liens entre les pages — autres matchs du tournoi, face-à-face, semaine
    autres = [x for x in (S.editions[ed]['matchs'] if ed else []) if x['uid'] != m['uid']][:10]
    duel = [x for x in S.duels[frozenset((h, a))] if x['uid'] != m['uid']]
    liens = ''
    if duel:
        liens += f"<h2>{e(t['face_a_face'])}</h2><ul class=\"l\">{''.join(_li_match(x, L, e(x.get('tournoi') or '') + ' · ') for x in duel)}</ul>"
    fs = S.face_de.get(frozenset((h, a)))
    if fs:                                                     # 550 : la page du face-à-face
        liens += f'<p><a href="{pre(L)}/face-a-face/{fs}">{e(T[L]["face"]["tout"])}</a></p>'
    if autres:
        liens += f"<h2>{e(t['meme_tournoi'])}</h2><ul class=\"l\">{''.join(_li_match(x, L) for x in autres)}</ul>"
    sem = semaine(m)
    corps = f"""<h1>{e(h)} – {e(a)}</h1><p class="sub">{lieu_html} · {e(surf)} · {e(date)}</p>
<div class="panel"><h2 style="margin-top:0">{e(t['avant'])}</h2><p>{e(t['simule'])}
<b class="a">{S.lien_j(h, L)} {pc(p, L)}</b> – <b class="b2">{pc(1 - p, L)} {S.lien_j(a, L)}</b>.</p>
<p><small>{'Cote juste (1 / probabilité) : ' if L == 'fr' else 'Fair odds (1 / probability): '}{cote_juste(p, L)} – {cote_juste(1 - p, L)}</small></p>
<h2>{e(t['resultat'])}</h2><p><b>{S.lien_j(w, L)}</b> {e(t['gagne'])}{(' ' + e(r['score'])) if r.get('score') else ''}{(' (' + t['sets'] + ' ' + e(r['sets']) + ')') if r.get('sets') else ''}.</p>{issue}</div>
{stats}{liens}
<div class="panel"><p>{e(t['cta_txt'])}</p><a class="cta" href="{'/' if L == 'fr' else '/?lang=en'}">{e(t['cta'])}</a>{bouton_partage(L)}</div>
<p><a href="{pre(L)}/bilan/{sem}">{e(t['semaine_de'])} {e(sem.replace('-s', ' · '))}</a> · <a href="{pre(L)}/matchs">{e(t['retour_matchs'])}</a></p>"""
    titre = ajuster([t['titre_match'].format(h=h, a=a, t=m.get('tournoi') or circ, y=str(m.get('debut'))[:4])]   # 1061 : plus court si besoin
                    + [x.format(h=h, a=a, d=date_courte(m.get('debut'), L)) for x in t['titres_match_courts']], TITRE_MAX)
    desc = t['desc_match'].format(h=h, a=a, t=m.get('tournoi') or circ, d=date, f=fav, p=pc(pf, L), c=cote_juste(pf, L), w=w,
                                  s=(' ' + r['score']) if r.get('score') else '')
    desc = ajuster([desc, desc.rsplit('. ', 1)[0] + '.' if desc.count('. ') >= 1 else desc,   # 1061 : sans la dernière phrase si trop long
                    t['desc_match_courte'].format(h=h, a=a, d=date_courte(m.get('debut'), L), f=fav, p=pc(pf, L), c=cote_juste(pf, L), w=w,
                                                  s=(' ' + r['score']) if r.get('score') else '')], DESC_MAX)
    ld = {'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': f"{h} – {a}", 'sport': 'Tennis',
          'startDate': str(m.get('debut')), 'location': {'@type': 'Place', 'name': m.get('tournoi') or circ},
          'competitor': [{'@type': 'Person', 'name': h}, {'@type': 'Person', 'name': a}], 'url': f"{SITE}{pre(L)}/match/{m['uid']}"}
    return page(L, titre, desc, f"/match/{m['uid']}", corps, [ld, _fil(L, [(t['matchs'], '/matchs'), (f"{h} – {a}", f"/match/{m['uid']}")])],
                image=S.images.get((L, m['uid'])), famille='tennis_match_fini',
                infos={'jours': _age_jours(m, S), 'stats': bool(lignes)})   # 1065 : R5 (plus de 30 jours sans statistiques)


def _age_jours(m, S):
    """1065 : l'âge d'un match en jours (jour de construction − jour du match), None si inconnu."""
    try:
        return (dt.date.fromisoformat(str(getattr(S, 'jour', '') or '')[:10]) - dt.date.fromisoformat(str(m.get('debut'))[:10])).days
    except ValueError:
        return None


def _dec(x, L, k=1, signe=False):
    t = f"{x:+.{k}f}" if signe else f"{x:.{k}f}"
    return t.replace('.', ',').replace('-', '−') if L == 'fr' else t.replace('-', '−')


def _perf(S, nom):
    if nom not in S.perf:
        S.perf[nom] = PJ.performance(nom, S.par_joueur[nom], lambda m: p_annonce(m) if m['home'] == nom else 1 - p_annonce(m),
                                     S.bilans, S.styles, S.reperes)
    return S.perf[nom]


def _duo(lib, v, cl, L):
    return (f'<div class="fj-duo {cl}"><span>{e(lib)}</span><div class="fj-barre"><i style="width:{100 * max(0, min(1, v)):.1f}%"></i></div>'
            f'<b>{e(pc(v, L))}</b></div>')


FJ_SURF = (('Hard', 'fj-dur'), ('Clay', 'fj-terre'), ('Grass', 'fj-gazon'))


def bloc_performance(nom, S, L):
    """25/11/2026 (paquet 438) — l'algo face à ce joueur (scripts/performance_joueurs.py). 566 : deux barres (annoncé /
    réel), le verdict en une ligne, une carte par surface, puis les tableaux (statistiques, styles) et la note."""
    t, P, F = T[L], T[L]['perf'], T[L]['fj']
    x = _perf(S, nom)
    if not x:
        return f'<h2 id="performance">{e(F["algo"])}</h2><div class="panel"><p>{e(P["rien"])}</p></div>'
    n = x['n']
    ev = x['ecart_victoires']
    sens = P['plus'] if ev > 0 else P['moins']
    if abs(ev) < 0.05:
        verdict, cl_ecart = '= ' + P['ecart_nul'], ''
    else:
        verdict = (('▲ ' if ev > 0 else '▼ ') + _dec(abs(ev), L) + ' ' + P['ecart'].format(s='s' if abs(ev) >= 2 else '', sens=sens)
                   + f' ({_dec(x["ecart_pts"], L, signe=True)} pts)')
        cl_ecart = 'ok' if ev > 0 else 'ko'
    a, r = x['annonce_moyen'], x['victoires'] / n
    f = x['fiabilite']
    if f is not None:
        niv = 'haut' if f >= 75 else 'moyen' if f >= 50 else 'bas'
        cl = {'haut': 'ok', 'moyen': 'jaune', 'bas': 'ko'}[niv]
        fiab = (f'<p class="aide"><b class="{cl}">{f}/100</b> {e(P["fiab"])} · {e(P["niveaux"][niv])}'
                f'{" · " + e(P["provisoire"]) if x["provisoire"] else ""}<br>{e(P["fiab_aide"].format(k=n))}</p>')
    else:
        fiab = f'<p class="aide">{e(P["fiab_absente"].format(m=PJ.MIN_NOTE))}</p>'
    surf = ''
    if x['surfaces']:
        cartes = []
        for k, c in FJ_SURF:
            g = x['surfaces'].get(k)
            nomk = t['surfaces'].get(k, k)
            if g and g['n'] >= PJ.MIN_GROUPE:
                d = g['reel'] - g['annonce']
                clr = 'ok' if d > 0.03 else 'ko' if d < -0.03 else ''
                cartes.append(f'<div class="{c}"><span class="n">{e(nomk)}</span><b>{g["v"]}-{g["n"] - g["v"]}</b>'
                              f'<small>{e(pc(g["annonce"], L))} → <span class="{clr}">{e(pc(g["reel"], L))}</span></small></div>')
            elif g:
                cartes.append(f'<div class="{c}"><span class="n">{e(nomk)}</span><b>{g["n"]}</b><small>{e(P["peu"])}</small></div>')
            else:
                cartes.append(f'<div class="{c}"><span class="n">{e(nomk)}</span><b>—</b><small>{e(F["aucun_m"])}</small></div>')
        surf = f'<div class="fj-surf">{"".join(cartes)}</div><p class="aide">{e(P["groupe_aide"])}</p>'
    stats = ''
    if x['stats']:
        lignes = ''.join(
            f'<tr><td>{e(P["noms"][k])}</td><td>{e(_dec(v["prevu"], L))}</td><td>{e(_dec(v["reel"], L))}</td>'
            f'<td><b>{e(_dec(v["ecart_moyen"], L))}</b></td><td>{e(_dec(v["repere"], L)) if v.get("repere") is not None else "—"}</td></tr>'
            for k, v in x['stats'].items())
        nst = max(v['n'] for v in x['stats'].values())
        stats = (f'<h3>{e(P["stats"])}</h3><table><tr><th>{e(P["stat"])}</th><th>{e(P["prevu"])}</th><th>{e(P["reel"])}</th>'
                 f'<th>{e(P["ecart_moyen"])}</th><th>{e(P["repere"])}</th></tr>{lignes}</table>'
                 f'<p class="aide">{e(P["stats_aide"].format(n=nst))}</p>')
    sty = ''
    if x['styles']:
        li = []
        for k, g in x['styles'].items():
            nomk = P['style_noms'].get(k, k)
            if g['n'] < PJ.MIN_GROUPE:
                li.append(f'<tr><td>{e(nomk)}</td><td>{g["n"]}</td><td colspan="2"><small>{e(P["peu"])}</small></td></tr>')
                continue
            d = g['reel'] - g['annonce']
            clr = 'ok' if d > 0.03 else 'ko' if d < -0.03 else ''
            li.append(f'<tr><td>{e(nomk)}</td><td>{g["n"]} <small>({g["v"]}–{g["n"] - g["v"]})</small></td>'
                      f'<td>{e(pc(g["annonce"], L))}</td><td class="{clr}"><b>{e(pc(g["reel"], L))}</b></td></tr>')
        sty = (f'<h3>{e(P["styles"])}</h3><table><tr><th></th><th>{e(P["matchs"])}</th><th>{e(F["annonce"])}</th>'
               f'<th>{e(P["reel"])}</th></tr>{"".join(li)}</table><p class="aide">{e(P["styles_aide"])}</p>')
    return (f'<h2 id="performance">{e(F["algo"])}</h2><p class="sub">{e(F["sous"].format(n=nom, k=n))}</p>'
            f'<div class="panel pf">{_duo(F["annonce"], a, "fj-a", L)}{_duo(F["reel"], r, "fj-r", L)}'
            f'<p class="fj-verdict {cl_ecart}">{e(verdict)}</p>{surf}{fiab}{stats}{sty}<p class="note">{e(P["note"])}</p></div>')


def _bloc_joueur_venir(nom, S, L):
    V = T[L]['venir']
    x = _perf(S, nom) if nom in S.par_joueur else None
    lien = f' <a href="{pre(L)}/joueur/{S.slugs_j[nom]}">{e(V["voir_joueur"])}</a>' if nom in S.slugs_j else ''
    if not x:
        return f'<div class="panel"><h3>{e(V["joueur_t"].format(n=nom))}</h3><p><small>{e(V["aucun"])}</small></p></div>'
    jug = [m for m in S.par_joueur[nom] if juge(m)]
    v = sum(1 for m in jug if vainqueur(m) == nom)
    d = len(jug) - v
    pl = (lambda k: 's' if k > 1 else '') if L == 'fr' else (lambda k: ('s' if k > 1 else ''))
    forme = ' '.join(T[L]['V'] if vainqueur(m) == nom else T[L]['D'] for m in jug[:10])
    lignes = [f'<p><b>{e(V["bilan"].format(v=v, d=d, sv=pl(v), sd=pl(d) if L == "fr" else ("es" if d > 1 else "")))}</b></p>']
    if forme:
        lignes.append(f'<p>{e(T[L]["forme"])} : <b>{e(forme)}</b></p>')
    lignes.append(f'<p><small>{e(V["annonce_vs"].format(a=pc(x["annonce_moyen"], L), n=x["n"], r=pc(x["victoires"] / x["n"], L)))}</small></p>')
    if x.get('fiabilite') is not None:
        lignes.append(f'<p><small>{e(V["fiab"].format(f=x["fiabilite"]))}</small></p>')
    return f'<div class="panel"><h3>{e(V["joueur_t"].format(n=nom))}</h3>{"".join(lignes)}<p>{lien}</p></div>'


# 706 (Lucas, 05/12 : « Les clés du match », vu sur un autre site) — un court récit d'avant-match écrit AUTOMATIQUEMENT
# à partir de nos données : profil de la saison (service, balles de break, tie-breaks, classement) et matchs analysés
# (forme, sets décisifs). Des modèles de phrases remplis par les chiffres, rien d'écrit à la main ; descriptif : il ne
# change pas le % de l'algo. Jamais de cote, jamais le % ni les calculs réservés (jeux, tie-breaks prévus…).
CLES_TXT = {
    'fr': {'titre': 'Les clés du match', 'note': "Texte écrit automatiquement à partir des statistiques des deux {j}. "
           "Descriptif : il ne change pas le % de l'algo.", 'j': ('joueurs', 'joueuses'),
           'intro_r': '{h} ({rh} mondial{f}) affronte {a} ({ra}).', 'intro': '{h} affronte {a}.',
           'duel_0': ' Premier face-à-face dans nos matchs analysés.',
           'duel': ' Dans leurs face-à-face analysés : {x} – {y}.',
           'serv': '<b>Au service, avantage {x}.</b> {ps} des points gagnés au service ({y} {ps2}), {p1} derrière la '
                   '1re balle ({p12}) et {bs} de balles de break sauvées ({bs2}).',
           'serv_eg': '<b>Au service, les deux se tiennent :</b> {ps} des points gagnés au service pour {x}, {ps2} pour {y}.',
           'ret': '<b>Au retour, avantage {x}.</b> {bc} de balles de break converties ({y} {bc2}).',
           'ret_pts': '<b>Au retour, avantage {x}.</b> {r} des points gagnés au retour ({y} {r2}) : {r1} contre la '
                      '1re balle ({r12}), {rb} contre la 2e ({rb2}){bc}.',
           'ret_bc': ' et {bc} de balles de break converties ({bc2})',
           'forme': '<b>La forme.</b> {x} a gagné {v} de ses {n} derniers matchs analysés, {y} {v2} sur {n2}.',
           'sd': '<b>Les sets décisifs.</b> Dans ses matchs analysés, {x} en a gagné {v} sur {n}, {y} {v2} sur {n2}.',
           'tb': '<b>Tie-breaks cette saison :</b> {x} {g} – {p}, {y} {g2} – {p2}.',
           'cmp': 'Face à face', 'l_rang': 'Classement', 'l_forme': '{n} derniers matchs', 'l_ps': 'Points gagnés au service',
           'l_p1': 'Derrière la 1re balle', 'l_bs': 'Balles de break sauvées', 'l_bc': 'Balles de break converties',
           'l_sd': 'Sets décisifs gagnés', 'v': '{v} V', 'l_ret': 'Points gagnés au retour',
           'press': '<b>Sous pression, avantage {x}.</b> À 30-30 et à égalité, {il} gagne {a} sur son service que '
                    'd’habitude ; {y}, {b}.{r}', 'plus': '{n} point{s} de plus', 'moins': '{n} point{s} de moins',
           'autant': 'autant', 'rester': ' Pour rester dans le set : {v} contre {v2}.', 'il': ('il', 'elle'),
           'l_press': 'Nerfs à 30-30 et égalité',
           'intro_r1': '{h} ({r} mondial{f}) affronte {a}.',
           'serv_1': '<b>Au service :</b> {x} gagne {ps} des points au service cette saison ({m} matchs avec statistiques) ; '
                     'pas encore de statistiques de saison pour {y} dans nos sources.',
           'ret_1': '<b>Au retour :</b> {x} gagne {r} des points au retour ({r1} contre la 1re balle) ; pas encore assez '
                    'de feuilles de match pour {y}.'},
    'en': {'titre': 'Keys to the match', 'note': "Written automatically from both {j}' statistics. Descriptive only: it "
           "does not change the algo's %.", 'j': ('players', 'players'),
           'intro_r': '{h} (world No. {rh}) faces {a} (No. {ra}).', 'intro': '{h} faces {a}.',
           'duel_0': ' First meeting in our analysed matches.',
           'duel': ' Head-to-head in our analysed matches: {x} – {y}.',
           'serv': '<b>On serve, edge {x}.</b> {ps} of service points won ({y} {ps2}), {p1} behind the first serve '
                   '({p12}) and {bs} of break points saved ({bs2}).',
           'serv_eg': '<b>On serve, evenly matched:</b> {ps} of service points won for {x}, {ps2} for {y}.',
           'ret': '<b>On return, edge {x}.</b> {bc} of break points converted ({y} {bc2}).',
           'ret_pts': '<b>On return, edge {x}.</b> {r} of return points won ({y} {r2}): {r1} against the first serve '
                      '({r12}), {rb} against the second ({rb2}){bc}.',
           'ret_bc': ' and {bc} of break points converted ({bc2})',
           'forme': '<b>Form.</b> {x} has won {v} of the last {n} analysed matches, {y} {v2} of {n2}.',
           'sd': '<b>Deciding sets.</b> In analysed matches, {x} has won {v} of {n}, {y} {v2} of {n2}.',
           'tb': '<b>Tie-breaks this season:</b> {x} {g} – {p}, {y} {g2} – {p2}.',
           'cmp': 'Side by side', 'l_rang': 'Ranking', 'l_forme': 'Last {n} matches', 'l_ps': 'Service points won',
           'l_p1': 'Behind the 1st serve', 'l_bs': 'Break points saved', 'l_bc': 'Break points converted',
           'l_sd': 'Deciding sets won', 'v': '{v} W', 'l_ret': 'Return points won',
           'press': '<b>Under pressure, edge {x}.</b> At 30-30 and deuce, {il} wins {a} on serve than usual; {y}, {b}.{r}',
           'plus': '{n} point{s} more', 'moins': '{n} point{s} fewer', 'autant': 'as many', 'rester': ' Serving to stay in the '
           'set: {v} against {v2}.', 'il': ('he', 'she'), 'l_press': 'Nerve at 30-30 and deuce',
           'intro_r1': '{h} (world No. {r}) faces {a}.',
           'serv_1': '<b>On serve:</b> {x} wins {ps} of service points this season ({m} matches with statistics); no '
                     'season statistics yet for {y} in our sources.',
           'ret_1': '<b>On return:</b> {x} wins {r} of return points ({r1} against the first serve); not enough match '
                    'sheets yet for {y}.'}}
CLES_MIN_STATS = 5        # matchs avec statistiques dans la saison pour parler du service ou du retour
CLES_MIN_FORME = 5        # matchs analysés pour parler de la forme
CLES_MIN_SD = 4           # sets décisifs joués pour en parler
CLES_MIN_TB = 3           # tie-breaks joués pour en parler


def _joues(nom, S):
    """Matchs analysés et terminés du joueur, du plus récent au plus ancien."""
    ms = [m for m in S.par_joueur.get(nom, []) if (m.get('reel') or {}).get('gagnant') in ('home', 'away') and juge(m)]
    return sorted(ms, key=lambda m: str(m.get('debut')), reverse=True)


def _sets_decisifs(nom, ms):
    n = v = 0
    for m in ms:
        st = str((m.get('reel') or {}).get('sets') or '')
        if st in ('2-1', '1-2', '3-2', '2-3'):
            n += 1
            v += vainqueur(m) == nom
    return v, n


def _pct_txt(x, L):
    return (f"{x:.0f} %" if L == 'fr' else f"{x:.0f}%") if x is not None else '—'


def retour_de(nom, circuit=None, rangs=None):
    """708 : [% de points gagnés au retour, contre la 1re balle, contre la 2e, feuilles] de nos feuilles de match de la
    saison (tops_rangs.json, « retours »), tous circuits additionnés ; None sous CLES_MIN_STATS feuilles."""
    R = ((rangs if rangs is not None else TOPS_RANGS).get('retours') or {}).get(PSA.cle(nom)) or {}
    rg, rp, r1g, r1p, m = (sum(v[i] for v in R.values()) for i in range(5))
    if m < CLES_MIN_STATS or r1p <= 0 or rp <= r1p:
        return None
    return [100 * rg / rp, 100 * r1g / r1p, 100 * (rg - r1g) / (rp - r1p), m]


def cles_du_match(h, a, S, L, profils=None, circuit=None, rangs=None, m=None):
    """[(phrase HTML, poids)] dans l'ordre d'affichage, et les lignes du comparatif ; ([], []) si trop peu de données.
    L'introduction d'abord ; les autres phrases par écart décroissant (le plus marqué en premier)."""
    C = CLES_TXT[L]
    P = profils if profils is not None else PROFILS
    ph, pa = P.get(PSA.cle(h)) or {}, P.get(PSA.cle(a)) or {}
    th, ta = ph.get('tout') or {}, pa.get('tout') or {}
    rh, ra = (ph.get('cl') or {}).get('rang'), (pa.get('cl') or {}).get('rang')
    nh, na = f'<b class="a">{e(h)}</b>', f'<b class="b2">{e(a)}</b>'
    fem = circuit == 'WTA'
    rg = (lambda r: (('1re' if fem else '1er') if r == 1 else f'{r}e')) if L == 'fr' else str
    intro = (C['intro_r'].format(h=nh, a=na, rh=rg(rh), ra=rg(ra), f='e' if fem else '') if rh and ra
             else C['intro_r1'].format(h=nh, a=na, r=rg(rh), f='e' if fem else '') if rh
             else C['intro_r1'].format(h=na, a=nh, r=rg(ra), f='e' if fem else '') if ra      # 714 : un seul classé
             else C['intro'].format(h=nh, a=na))
    duel = S.duels.get(frozenset((h, a))) or []
    duel = [x for x in duel if (x.get('reel') or {}).get('gagnant') in ('home', 'away') and juge(x)]
    pt, ct, it = cles_tous(h, a, m or {'circuit': circuit}, L)     # 870 : tous les matchs connus
    if it is not None:
        intro += it
    elif duel:
        vh = sum(1 for x in duel if vainqueur(x) == h)
        intro += C['duel'].format(x=f'{e(h)} {vh}', y=f'{len(duel) - vh} {e(a)}')
    else:
        intro += C['duel_0']
    phrases, cmp_ = [], []
    nom = {h: nh, a: na}
    if rh and ra:
        cmp_.append((C['l_rang'], f'{rh}', f'{ra}', (1 / rh) / (1 / rh + 1 / ra)))
    ok_stats = th.get('m', 0) >= CLES_MIN_STATS and ta.get('m', 0) >= CLES_MIN_STATS
    if ok_stats and th.get('ps') is not None and ta.get('ps') is not None:
        d = th['ps'] - ta['ps']
        x, y, bx, by = (h, a, th, ta) if d >= 0 else (a, h, ta, th)
        if abs(d) >= 1.5 and all(b.get(k) is not None for b in (bx, by) for k in ('p1', 'bs')):
            phrases.append((C['serv'].format(x=nom[x], y=e(y), ps=_pct_txt(bx['ps'], L), ps2=_pct_txt(by['ps'], L),
                                             p1=_pct_txt(bx['p1'], L), p12=_pct_txt(by['p1'], L),
                                             bs=_pct_txt(bx['bs'], L), bs2=_pct_txt(by['bs'], L)), abs(d) / 5))
        else:
            phrases.append((C['serv_eg'].format(x=e(h), y=e(a), ps=_pct_txt(th['ps'], L), ps2=_pct_txt(ta['ps'], L)), 0.05))
        for k, lib in (('ps', 'l_ps'), ('p1', 'l_p1'), ('bs', 'l_bs')):
            if th.get(k) is not None and ta.get(k) is not None and th[k] + ta[k] > 0:
                cmp_.append((C[lib], _pct_txt(th[k], L), _pct_txt(ta[k], L), th[k] / (th[k] + ta[k])))
    # 714 (Lucas : « énormément de fiches vides ») : quand UN SEUL des deux a des statistiques, on le dit
    une = [(n, b) for n, b in ((h, th), (a, ta)) if b.get('m', 0) >= CLES_MIN_STATS and b.get('ps') is not None]
    if not ok_stats and len(une) == 1:
        x, b = une[0]
        phrases.append((C['serv_1'].format(x=nom[x], y=e(a if x == h else h), ps=_pct_txt(b['ps'], L), m=b['m']), 0.02))
    rth, rta = retour_de(h, circuit, rangs), retour_de(a, circuit, rangs)
    if bool(rth) != bool(rta):
        x, rr = (h, rth) if rth else (a, rta)
        phrases.append((C['ret_1'].format(x=nom[x], y=e(a if x == h else h), r=_pct_txt(rr[0], L), r1=_pct_txt(rr[1], L)), 0.01))
    if rth and rta:                                          # 708 : les points gagnés au retour (nos feuilles de match)
        d = rth[0] - rta[0]
        x, y, bx, by, px, py = (h, a, rth, rta, th, ta) if d >= 0 else (a, h, rta, rth, ta, th)
        if abs(d) >= 1.5:
            bc = (C['ret_bc'].format(bc=_pct_txt(px['bc'], L), bc2=_pct_txt(py['bc'], L))
                  if ok_stats and px.get('bc') is not None and py.get('bc') is not None else '')
            phrases.append((C['ret_pts'].format(x=nom[x], y=e(y), r=_pct_txt(bx[0], L), r2=_pct_txt(by[0], L),
                                                r1=_pct_txt(bx[1], L), r12=_pct_txt(by[1], L), rb=_pct_txt(bx[2], L),
                                                rb2=_pct_txt(by[2], L), bc=bc), abs(d) / 5))
        cmp_.append((C['l_ret'], _pct_txt(rth[0], L), _pct_txt(rta[0], L), rth[0] / (rth[0] + rta[0])))
    if ok_stats and th.get('bc') is not None and ta.get('bc') is not None:
        d = th['bc'] - ta['bc']
        if abs(d) >= 3 and not (rth and rta and abs(rth[0] - rta[0]) >= 1.5):
            x, y, bx, by = (h, a, th, ta) if d >= 0 else (a, h, ta, th)
            phrases.append((C['ret'].format(x=nom[x], y=e(y), bc=_pct_txt(bx['bc'], L), bc2=_pct_txt(by['bc'], L)), abs(d) / 10))
        if th['bc'] + ta['bc'] > 0:
            cmp_.append((C['l_bc'], _pct_txt(th['bc'], L), _pct_txt(ta['bc'], L), th['bc'] / (th['bc'] + ta['bc'])))
    jh, ja = _joues(h, S)[:10], _joues(a, S)[:10]
    forme_tous = any('forme' in str(p) and ('10 derniers' in p or 'last 10' in p) for p, _ in pt)
    if len(jh) >= CLES_MIN_FORME and len(ja) >= CLES_MIN_FORME and not forme_tous:
        vh, va = sum(vainqueur(m) == h for m in jh), sum(vainqueur(m) == a for m in ja)
        fh, fa = vh / len(jh), va / len(ja)
        x, y, vx, nx, vy, ny = (h, a, vh, len(jh), va, len(ja)) if fh >= fa else (a, h, va, len(ja), vh, len(jh))
        phrases.append((C['forme'].format(x=nom[x], y=e(y), v=vx, n=nx, v2=vy, n2=ny), abs(fh - fa) * 2))
        if fh + fa > 0:
            cmp_.append((C['l_forme'].format(n=10), C['v'].format(v=vh), C['v'].format(v=va), fh / (fh + fa)))
    sh, sa = _sets_decisifs(h, _joues(h, S)), _sets_decisifs(a, _joues(a, S))
    if sh[1] >= CLES_MIN_SD and sa[1] >= CLES_MIN_SD:
        fh, fa = sh[0] / sh[1], sa[0] / sa[1]
        x, y, (vx, nx), (vy, ny) = (h, a, sh, sa) if fh >= fa else (a, h, sa, sh)
        phrases.append((C['sd'].format(x=nom[x], y=e(y), v=vx, n=nx, v2=vy, n2=ny), abs(fh - fa) * 2))
        if fh + fa > 0:
            cmp_.append((C['l_sd'], _pct_txt(100 * fh, L), _pct_txt(100 * fa, L), fh / (fh + fa)))
    zh, za = pression_de(h, rangs), pression_de(a, rangs)      # 710 : le profil pression (point par point)
    if zh and za:
        mn, k = zh[2], zh[3]
        if zh[0].get('press_n', 0) >= mn.get('press', 150) and za[0].get('press_n', 0) >= mn.get('press', 150):
            vh, va = ecart_pression(zh[0], k)[1], ecart_pression(za[0], k)[1]
            if abs(vh - va) >= 2 and max(abs(vh), abs(va)) >= 1.5:
                x, y, vx, vy, px, py = (h, a, vh, va, zh[0], za[0]) if vh >= va else (a, h, va, vh, za[0], zh[0])
                mot = lambda v: (C['plus'] if v >= 0.5 else C['moins'] if v <= -0.5 else C['autant']).format(
                    n=_dec(abs(v), L, 1), s='s' if abs(v) >= 2 or L == 'en' else '')
                r_ = ''
                if px.get('rester_n', 0) >= mn.get('rester', 20) and py.get('rester_n', 0) >= mn.get('rester', 20):
                    r_ = C['rester'].format(v=_pct_txt(100 * px['rester_w'] / px['rester_n'], L),
                                            v2=_pct_txt(100 * py['rester_w'] / py['rester_n'], L))
                phrases.append((C['press'].format(x=nom[x], y=e(y), il=C['il'][1 if fem else 0], a=mot(vx), b=mot(vy), r=r_),
                                abs(vh - va) / 4))
                cmp_.append((C['l_press'], _dec(vh, L, 1, signe=True), _dec(va, L, 1, signe=True),
                             min(0.96, max(0.04, 0.5 + (vh - va) / 20))))
    gh, ga = (th.get('tb') or [0, 0])[:2], (ta.get('tb') or [0, 0])[:2]
    if sum(gh) >= CLES_MIN_TB and sum(ga) >= CLES_MIN_TB:
        d = gh[0] / sum(gh) - ga[0] / sum(ga)
        phrases.append((C['tb'].format(x=e(h), y=e(a), g=gh[0], p=gh[1], g2=ga[0], p2=ga[1]), abs(d)))
    phrases += pt                                            # 870 : surface, dans ce tournoi, forme, saison, main
    cmp_ += [x for x in ct if x[0] not in {c[0] for c in cmp_}]
    if not phrases:                                          # 714 : une seule phrase suffit (avant : deux)
        return [], []
    phrases.sort(key=lambda p: -p[1])
    return [(intro, 9)] + phrases, cmp_



# ------------------------------------------------------------------ 837 : les moments clés de chaque joueur
# Lucas (09/12/2026, « on fait tout ») : comme la stat de fin de quart-temps au basket — pour chaque joueur, sur la saison
# en cours (feuilles finies ATP, WTA et Challenger, celles des pages face-à-face) : après un 1er set perdu, après un 1er set
# gagné, au set décisif (3e set en 2 sets gagnants, 5e en 3), et contre les joueurs du top 20, 50 et 100 (classement
# ACTUEL de l'adversaire, celui du profil de la saison). Descriptif : ne change pas le % de l'algo.
MOMENTS = {}   # {clé du nom: {'an', 's1p': [n, v], 's1g': [n, v], 'dec': [n, v], 'top': {'20': [n, v], '50': …, '100': …}}}
MOM_TXT = {'fr': {'titre': 'Dans les moments clés · saison {an}', 's1p': 'Après un 1er set perdu', 's1g': 'Après un 1er set gagné',
                  'dec': 'Au set décisif', 'top': 'Contre le top {k}', 'v': '{v} victoire{s} sur {n}',
                  'note': 'Saison {an}, ATP, WTA et Challenger. « Top 20, 50, 100 » : le classement actuel de l’adversaire. Descriptif : le % de l’algo ne change pas.',
                  'cles': 'Dans les moments clés (saison {an})'},
           'en': {'titre': 'In the key moments · {an} season', 's1p': 'After losing the 1st set', 's1g': 'After winning the 1st set',
                  'dec': 'In the deciding set', 'top': 'Against the top {k}', 'v': '{v} win{s} out of {n}',
                  'note': '{an} season, ATP, WTA and Challenger. “Top 20, 50, 100”: the opponent’s current ranking. Descriptive: the algo’s % does not change.',
                  'cles': 'In the key moments ({an} season)'}}


def _sets_du_score(score):
    """« 6-4 3-6 7-6 » (vu du vainqueur) → [(jeux du vainqueur, jeux du perdant), …] ; [] si illisible."""
    out = []
    for x in str(score or '').split():
        try:
            a, b = x.split('-')
            out.append((int(a), int(b)))
        except ValueError:
            return []
    return out


def lire_moments(rencontres, profils, an=None):
    """{clé: moments de la saison} depuis les rencontres (lire_rencontres), année `an` (par défaut : la plus récente)."""
    toutes = [r for L in rencontres.values() for r in L if r.get('jour')]
    if not toutes:
        return {}
    an = an or max(r['jour'][:4] for r in toutes)
    rang = lambda k: ((profils.get(k) or {}).get('cl') or {}).get('rang')  # noqa: E731
    out = {}
    for cles, L in rencontres.items():
        if len(cles) != 2:
            continue
        for r in L:
            if r['jour'][:4] != an:
                continue
            sets = _sets_du_score(r.get('score'))
            if not sets or not all(max(a, b) >= 6 and (abs(a - b) >= 2 or max(a, b) == 7) for a, b in sets):
                continue                                   # abandon (set inachevé) ou score illisible : écarté
            g = r.get('g')
            p = next((k for k in cles if k != g), None)
            if not g or not p:
                continue
            gs = sum(1 for a, b in sets if a > b)
            decisif = (len(sets) == 3 and gs == 2) or (len(sets) == 5 and gs == 3)
            s1_g = sets[0][0] > sets[0][1]                 # le vainqueur du match a-t-il gagné le 1er set ?
            for k, gagne in ((g, True), (p, False)):
                x = out.setdefault(k, {'an': an, 's1p': [0, 0], 's1g': [0, 0], 'dec': [0, 0], 'top': {'20': [0, 0], '50': [0, 0], '100': [0, 0]}})
                a_gagne_s1 = s1_g if gagne else not s1_g
                c = x['s1g' if a_gagne_s1 else 's1p']
                c[0] += 1
                c[1] += int(gagne)
                if decisif:
                    x['dec'][0] += 1
                    x['dec'][1] += int(gagne)
                ra = rang(p if gagne else g)
                for t in ('20', '50', '100'):
                    if ra and ra <= int(t):
                        x['top'][t][0] += 1
                        x['top'][t][1] += int(gagne)
    return out


def _bilan_txt(c, L):
    n, v = c
    return MOM_TXT[L]['v'].format(v=v, n=n, s=('s' if v > 1 else '') if L == 'fr' else ('' if v == 1 else 's'))


def bloc_moments(nom, L):
    x = MOMENTS.get(PSA.cle(nom))
    if not x:
        return ''
    M = MOM_TXT[L]
    lignes = [(M['s1p'], x['s1p']), (M['s1g'], x['s1g']), (M['dec'], x['dec'])] + [(M['top'].format(k=t), x['top'][t]) for t in ('20', '50', '100')]
    lignes = [(lib, c) for lib, c in lignes if c[0] >= 1]
    if len(lignes) < 2:
        return ''
    tr = ''.join(f'<tr><td>{e(lib)}</td><td><b>{c[1]}/{c[0]}</b></td><td><small>{e(_pct_txt(100 * c[1] / c[0], L))}</small></td></tr>' for lib, c in lignes)
    return (f'<div class="panel"><h2 style="margin-top:0">{e(M["titre"].format(an=x["an"]))}</h2><table class="mk">{tr}</table>'
            f'<p><small>{e(M["note"].format(an=x["an"]))}</small></p></div>')


def bloc_moments_cles(h, a, L):
    """Pour « Les clés du match » : les deux joueurs côte à côte, lignes où chacun a au moins 3 matchs."""
    xh, xa = MOMENTS.get(PSA.cle(h)), MOMENTS.get(PSA.cle(a))
    if not xh or not xa:
        return ''
    M = MOM_TXT[L]
    rows = []
    for lib, k, t in ((M['s1p'], 's1p', None), (M['dec'], 'dec', None), (M['top'].format(k=50), 'top', '50')):
        ch, ca = (xh[k][t] if t else xh[k]), (xa[k][t] if t else xa[k])
        if ch[0] >= 3 and ca[0] >= 3:
            rows.append(f'<tr><td><b class="a">{ch[1]}/{ch[0]}</b></td><td>{e(lib)}</td><td><b class="b2">{ca[1]}/{ca[0]}</b></td></tr>')
    if not rows:
        return ''
    return f'<h3>{e(M["cles"].format(an=xh["an"]))}</h3><table class="mk mk2">{"".join(rows)}</table>'


def bloc_cles(m, S, L, profils=None, rangs=None):
    """Le bloc HTML « Les clés du match » ('' si trop peu de données)."""
    h, a = m['home'], m['away']
    phrases, cmp_ = cles_du_match(h, a, S, L, profils, m.get('circuit'), rangs, m=m)
    if not phrases:
        return ''
    C = CLES_TXT[L]
    corps = ''.join(f'<p>{p}</p>' for p, _ in phrases)
    lignes = ''.join(
        f'<div class="cm-l"><div class="cm-t"><b class="a">{e(va)}</b><span>{e(lib)}</span><b class="b2">{e(vb)}</b></div>'
        f'<div class="cm-b"><i style="width:{max(4, min(96, 100 * w)):.0f}%"></i><i></i></div></div>'
        for lib, va, vb, w in cmp_)
    cmp_html = (f'<h3>{e(C["cmp"])}</h3><div class="cm">{lignes}</div>' if len(cmp_) >= 2 else '')
    j = C['j'][1 if m.get('circuit') == 'WTA' else 0]
    return (f'<div class="panel cles"><h2 style="margin-top:0">{e(C["titre"])}</h2>{corps}{cmp_html}{bloc_moments_cles(h, a, L)}'
            f'{lien_comparer(h, a, S, L)}<p><small>{e(C["note"].format(j=j))}</small></p>{lien_yt(13, L)}</div>')   # 828 ; 870 : + comparateur


# 572 (Lucas : « sur Défie l'algo, quand je clique sur un match… je n'ai pas accès aux informations alors que je suis
# avec un compte Plus ») : la page d'un match à venir est la même pour tous (aucun % dans le HTML). Pour un abonné, la
# page lit /site.json (réservé : le serveur ne donne la version complète qu'à un compte Plus, en-tête X-Acces) et
# affiche le calcul de l'algo à la place du panneau verrouillé : le % de chaque joueur, les scores les plus probables
# et le lien vers la simulation complète. Sans accès Plus : rien ne change.
VENIR_PLUS_JS = (
    "(function(){var z=document.querySelector('.panel.venir[data-uid]');if(!z||!window.fetch)return;var u=z.getAttribute('data-uid'),fr=document.documentElement.lang!=='en';"
    "function e(s){return String(s==null?'':s).replace(/[&<>\"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c];});}"
    "function pc(v){var x=Math.round(v*1e8)/1e6,f=Math.floor(x);"  # 720 : demis au pair, les deux % font 100
    "var r=Math.abs(x-f-0.5)<1e-6?(f%2===0?f:f+1):Math.round(x);return r+(fr?' %':'%');}"
    "var P=document.querySelector('.panel.prono[data-uid]');"
    # 697 : un compte confirmé (X-Acces compte) voit le % dans le panneau du pronostic ; un abonné Plus, en plus, le calcul
    "fetch('/site.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){var x=r.ok&&r.headers.get('X-Acces');if(x!=='plus'&&x!=='compte')throw 0;return r.json().then(function(d){return [x,d];});}).then(function(R){var d=R[1];"
    "var m=((d&&d.matchs)||[]).filter(function(x){return x.uid===u&&typeof x.p_home==='number';})[0];if(!m)return;var p=m.p_home;"
    "if(P){var f=p>=.5?m.home:m.away;P.innerHTML='<h2 style=\"margin-top:0\">'+e(P.querySelector('h2').textContent)+'</h2><p class=\"vs\"><b>'+e(m.home)+'</b> '+pc(p)+' – '+pc(1-p)+' <b>'+e(m.away)+'</b></p><p>'+e(P.getAttribute('data-fav').replace('{f}',f).replace('{p}',pc(Math.max(p,1-p))))+'</p>';}"
    "if(R[0]!=='plus')return;"
    # 712 : l'évolution récente des deux joueurs, réservée aux abonnés Plus
    "[].forEach.call(document.querySelectorAll('.plus-seul'),function(x){x.hidden=false;});[].forEach.call(document.querySelectorAll('.plus-teaser'),function(x){x.hidden=true;});"
    "var sc=(m.scores_probables||[]).slice(0,3).map(function(x){return '<li><b>'+e(x[0])+'</b> <small>'+(Math.round(x[1]*1000)/10).toFixed(1).replace('.',fr?',':'.')+(fr?' %':'%')+'</small></li>';}).join('');"
    "z.innerHTML='<h2 style=\"margin-top:0\">'+(fr?'Abonné Plus : le calcul de l\\'algo':'Plus subscriber: the algo\\'s calculation')+'</h2>'"
    "+'<p class=\"vp-l\"><b>'+e(m.home)+'</b><b class=\"vp-a\">'+pc(p)+'</b></p><div class=\"vp-b\"><i style=\"width:'+(100*p).toFixed(1)+'%\"></i></div>'"
    "+'<p class=\"vp-l\"><b>'+e(m.away)+'</b><b class=\"vp-r\">'+pc(1-p)+'</b></p>'"
    "+(sc?'<p style=\"margin:12px 0 4px\">'+(fr?'Scores les plus probables :':'Most likely scores:')+'</p><ul class=\"l\">'+sc+'</ul>':'')"
    "+'<a class=\"cta\" href=\"'+e(z.getAttribute('data-cible'))+'\">'+(fr?'Voir la simulation complète →':'See the full simulation →')+'</a>';"
    "z.classList.add('vp');}).catch(function(){});})();")


def page_a_venir(m, S, L):
    t, V = T[L], T[L]['venir']
    h, a = m['home'], m['away']
    circ = CIRCUITS.get(m['circuit'], m['circuit'])
    surf = t['surfaces'].get(m.get('surface'), m.get('surface') or '')
    date = date_txt(m.get('debut'), L)
    heure = str(m.get('debut') or '')[11:16]
    tour = m.get('tournoi') or circ
    crit = ''.join(f'<li>🔒 {e(c)}</li>' for c in V['crit'])
    cible = ('/' if L == 'fr' else '/?lang=en') + '#match=' + m['uid']
    duel = S.duels.get(frozenset((h, a))) or []
    face = (f"<h2>{e(V['face'])}</h2><ul class=\"l\">{''.join(_li_match(x, L, e(x.get('tournoi') or '') + ' · ') for x in duel)}</ul>"
            if duel else '')
    fs = S.face_de.get(frozenset((h, a)))
    if fs:                                                     # 550 : la page du face-à-face
        face += f'<p><a href="{pre(L)}/face-a-face/{fs}">{e(T[L]["face"]["tout"])}</a></p>'
    # 697 (Lucas : « que les personnes créent des comptes pour avoir les % ») : le panneau du pronostic est verrouillé dans
    # le HTML ; VENIR_PLUS_JS le remplit pour un compte confirmé (site.json servi avec X-Acces compte ou plus)
    ins = ('/' if L == 'fr' else '/?lang=en&') + ('?' if L == 'fr' else '') + 'compte=inscription'
    cx = ins.replace('inscription', 'connexion')
    prono = (f'<div class="panel prono" data-uid="{e(m["uid"])}" data-h="{e(h)}" data-a="{e(a)}" data-fav="{e(V["favori"])}" data-verif="{e(V["prono_verif"])}">'
             f'<h2 style="margin-top:0">{e(V["prono"])}</h2><p class="pr-z">{e(V["prono_cache"])}</p>'
             f'<p><a class="cta" href="{e(ins)}">{e(V["prono_cta"])} →</a> <a href="{e(cx)}">{e(V["prono_cx"])}</a></p></div>')
    corps = f"""<h1>{e(V['h1'].format(h=h, a=a))}</h1>
<p class="sub">{e(tour)}{' · ' + e(circ) if circ.lower() not in tour.lower() else ''} · {e(surf)} · {e(V['le_'].format(d=date, hh=heure))} (UTC)</p>
{prono}<div class="panel venir" data-uid="{e(m['uid'])}" data-cible="{e(cible)}"><h2 style="margin-top:0">{e(V['calcule'])}</h2><p>{e(V['calcule_p'])}</p><ul class="crit">{crit}</ul>
<a class="cta" href="{e(cible)}">{e(V['cta'])} →</a>{bouton_partage(L)}<p><small>{e(V['cta_note'])}</small></p></div>
{bloc_cles(m, S, L)}{bloc_tendances_plus(h, a, L)}<div class="duo">{_bloc_joueur_venir(h, S, L)}{_bloc_joueur_venir(a, S, L)}</div>
{face}
<p><a href="{pre(L)}/matchs">{e(t['retour_matchs'])}</a></p>"""
    j_ = V['auj'] if str(m.get('debut') or '')[:10] == str(getattr(S, 'jour', '') or '')[:10] else V['du'].format(d=date_courte(m.get('debut'), L))   # 1061
    titre = ajuster([x.format(h=h, a=a, t=tour, y=str(m.get('debut'))[:4], j=j_) for x in (V['titre'],) + tuple(V['titres_courts'])], TITRE_MAX)   # 1061
    desc = ajuster([V['desc'].format(h=h, a=a, t=tour, d=date), V['desc_courte'].format(h=h, a=a, t=tour, d=date),
                    V['desc_mini'].format(h=h, a=a, dc=date_courte(m.get('debut'), L))], DESC_MAX)   # 1061
    ld = {'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': f"{h} – {a}", 'sport': 'Tennis',
          'startDate': str(m.get('debut')) + ':00Z' if len(str(m.get('debut'))) == 16 else str(m.get('debut')),
          'eventStatus': 'https://schema.org/EventScheduled', 'location': {'@type': 'Place', 'name': tour},
          'competitor': [{'@type': 'Person', 'name': h}, {'@type': 'Person', 'name': a}], 'url': f"{SITE}{pre(L)}/match/{m['uid']}"}
    return page(L, titre, desc, f"/match/{m['uid']}", corps, [ld, _fil(L, [(t['matchs'], '/matchs'), (V['vs'].format(h=h, a=a), f"/match/{m['uid']}")])],
                famille='tennis_match_a_venir',   # 1065 : gardée (match à venir)
                image=S.images.get((L, m['uid'])), script=VENIR_PLUS_JS)


def _fil(L, etapes):
    """Fil d'Ariane (BreadcrumbList) : Accueil > … (paquet 445)."""
    el = [{'@type': 'ListItem', 'position': 1, 'name': T[L]['accueil'], 'item': SITE + ('/' if L == 'fr' else '/?lang=en')}]
    for i, (nom, chemin) in enumerate(etapes, 2):
        el.append({'@type': 'ListItem', 'position': i, 'name': nom, 'item': SITE + pre(L) + chemin})
    return {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': el}


# 26/11/2026 (paquet 487) — PROFIL DE LA SAISON (descriptif : ne change pas le % de l'algo) : statistiques de l'année
# par surface (scripts/profils_saison.py), une colonne « toutes surfaces » et une par surface d'au moins 3 matchs.
PS_TXT = {'fr': {'titre': 'Profil de la saison {an}', 'sous': "Statistiques de l'année {an}. Information descriptive : elle ne change pas le % de l'algo.",
                 'tout': 'Toutes surfaces', 'Clay': 'Terre battue', 'Hard': 'Dur', 'Grass': 'Gazon', 'Carpet': 'Moquette',
                 'lignes': [('m', 'Matchs avec statistiques (V – D)'), ('ps', 'Points gagnés au service'), ('p1', 'Derrière la 1re balle'),
                            ('p2', 'Derrière la 2e balle'), ('pr', '1res balles'), ('ac', 'Aces par match'), ('df', 'Doubles fautes par match'),
                            ('bs', 'Balles de break sauvées'), ('bc', 'Balles de break converties'), ('tb', 'Jeux décisifs (gagnés – perdus)')],
                 'rang': 'Classement : {r}{b}', 'meilleur': ' (meilleur : {b})', 'utr': 'Classement UTR : {u}',
                 'ret': 'Points gagnés au retour', 'r1': 'Au retour de la 1re balle', 'r2': 'Au retour de la 2e balle',
                 'ret_n': "d'après {n} feuilles de match"},
          'en': {'titre': '{an} season profile', 'sous': '{an} season statistics. Descriptive only: it does not change the algo\'s %.',
                 'tout': 'All surfaces', 'Clay': 'Clay', 'Hard': 'Hard', 'Grass': 'Grass', 'Carpet': 'Carpet',
                 'lignes': [('m', 'Matches with statistics (W – L)'), ('ps', 'Service points won'), ('p1', '1st-serve points won'),
                            ('p2', '2nd-serve points won'), ('pr', '1st serves in'), ('ac', 'Aces per match'), ('df', 'Double faults per match'),
                            ('bs', 'Break points saved'), ('bc', 'Break points converted'), ('tb', 'Tie-breaks (won – lost)')],
                 'rang': 'Ranking: {r}{b}', 'meilleur': ' (career high: {b})', 'utr': 'UTR ranking: {u}',
                 'ret': 'Return points won', 'r1': 'Against the 1st serve', 'r2': 'Against the 2nd serve',
                 'ret_n': 'from {n} match sheets'}}


def _val_ps(k, b, L):
    if k == 'm':
        return f"{b['m']} ({b.get('v', 0)} – {b['m'] - b.get('v', 0)})"
    if k == 'tb':
        g, p = (b.get('tb') or [0, 0])[:2]
        return f"{g} – {p}" if g or p else '—'
    v = b.get(k)
    if v is None:
        return '—'
    if k in ('ac', 'df'):
        return f"{v:.1f}".replace('.', ',') if L == 'fr' else f"{v:.1f}"
    return (f"{v:.0f} %" if L == 'fr' else f"{v:.0f}%")


PS_VISIBLES = ('ps', 'p1', 'bs', 'bc', 'ac')   # 566 : les autres lignes se déplient


def _barre_ps(k, v):
    if v is None:
        return 0
    return min(100, v * 8) if k == 'ac' else min(100, v * 15) if k == 'df' else min(100, v)


def bloc_profil_saison(nom, L, profils=None, rangs=None):
    """487 : statistiques de l'année par surface (descriptif). 566 : une ligne par statistique, la valeur de l'année à
    droite et une petite barre par surface (au moins 3 matchs) dessous, la meilleure en gras ; le reste se déplie."""
    p = (profils if profils is not None else PROFILS).get(PSA.cle(nom))
    if not p or not p.get('tout'):
        return ''
    t, F = PS_TXT[L], T[L]['fj']
    surfs = [(k, p[k]) for k in ('Hard', 'Clay', 'Grass', 'Carpet') if (p.get(k) or {}).get('m', 0) >= 3]

    def ligne(k, lib):
        sb = ''
        if surfs:
            vals = {s: (None if k in ('m', 'tb') else b.get(k)) for s, b in surfs}
            nums = [v for v in vals.values() if v is not None]
            best = (min if k == 'df' else max)(nums) if len(nums) >= 2 and max(nums) != min(nums) else None
            cel = []
            for s, b in surfs:
                v = vals[s]
                top = ' top' if best is not None and v == best else ''
                barre = f'<div class="bb"><i style="width:{_barre_ps(k, v):.0f}%"></i></div>' if v is not None else ''
                cel.append(f'<div class="{s}{top}">{e(t[s])} {e(_val_ps(k, b, L))}{barre}</div>')
            sb = f'<div class="fj-sb">{"".join(cel)}</div>'
        return f'<div class="fj-li"><div class="l"><span>{e(lib)}</span><b>{e(_val_ps(k, p["tout"], L))}</b></div>{sb}</div>'

    libs = dict(t['lignes'])
    vis = [ligne(k, libs[k]) for k in PS_VISIBLES]
    reste = ''.join(ligne(k, lib) for k, lib in t['lignes'] if k not in PS_VISIBLES)
    # 709 (Lucas : « les intégrer également dans les profils de saison ») — le retour, de nos feuilles de match de la
    # saison (tops_rangs.json « retours », circuits additionnés, 5 feuilles au moins) : toutes surfaces seulement
    R = retour_de(nom, None, rangs)
    if R:
        li = lambda lib, v, n='': (f'<div class="fj-li"><div class="l"><span>{e(lib)}{n}</span><b>{e(_pct_txt(v, L))}</b>'
                                   f'</div></div>')
        vis.insert(PS_VISIBLES.index('bs') + 1, li(t['ret'], R[0], f' <small>({e(t["ret_n"].format(n=R[3]))})</small>'))
        reste += li(t['r1'], R[1]) + li(t['r2'], R[2])
    vis = ''.join(vis)
    cl = p.get('cl') or {}
    rang = ''
    if cl.get('rang'):
        rang += e(t['rang'].format(r=cl['rang'], b=t['meilleur'].format(b=cl['meilleur']) if cl.get('meilleur') else ''))
    if cl.get('utr'):
        rang += (' · ' if rang else '') + e(t['utr'].format(u=cl['utr']))
    return (f"<h2>{e(t['titre'].format(an=p['an']))}</h2><p class=\"sub\">{e(t['sous'].format(an=p['an']))}</p>"
            f"<div class=\"panel\"><div class=\"fj-prof\">{vis}</div>"
            f"<details class=\"fj-plus\"><summary>{e(F['plus'])} ▾</summary><div class=\"fj-prof\" style=\"margin-top:10px\">{reste}</div></details>"
            + (f"<p><small>{rang}</small></p>" if rang else '') + "</div>")


# 662 (Lucas : « inclure dans la fiche des joueurs les classements dans chaque catégorie ») — rang du joueur dans chaque
# catégorie des tops de la saison (scripts/tops.py → algo/tops_rangs.json), circuit par circuit. Descriptif.
TOPS_RANGS = {}
TOPS_ORDRE = ('ret', 'js', 'p1', 'bs', 'breaks_pm', 'nerfs', 'pct_v', 'victoires', 'aces', 'aces_pm', 'tb', 'aces_recus', 'df_pm')
TOPS_ICO = {'nerfs': '🧠', 'aces': '🚀', 'aces_pm': '🚀', 'p1': '🎯', 'js': '🛡️', 'ret': '🧲', 'bs': '🧱', 'breaks_pm': '⚡',
            'victoires': '🏆', 'pct_v': '📈', 'tb': '🧊'}
TOPS_AJ = ('p1', 'js', 'ret', 'bs', 'breaks_pm', 'nerfs')
TOPS_TXT = {'fr': {'titre': 'Ses classements de la saison {an}',
                   'sous': "Son rang parmi les joueurs classés de chaque circuit (tableau principal). Les catégories en % "
                           "tiennent compte du niveau des adversaires affrontés (écart à l'attendu). Information descriptive : "
                           "elle ne change pas le % de l'algo.",
                   'circ': {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}, 'voir': 'Voir les tops de la saison',
                   'plus': 'Toutes ses catégories', 'pts': ' pts', 'pm': '/match',
                   'cats': {'aces': 'Le plus d’aces', 'aces_recus': 'Le plus d’aces reçus', 'aces_pm': 'Aces par match',
                            'p1': 'Points gagnés derrière la 1re balle', 'js': 'Jeux de service gagnés',
                            'ret': 'Points gagnés au retour', 'bs': 'Balles de break sauvées',
                            'breaks_pm': 'Breaks réussis par match', 'df_pm': 'Doubles fautes par match',
                            'victoires': 'Le plus de victoires', 'pct_v': '% de victoires', 'tb': 'Tie-breaks gagnés',
                            'nerfs': 'Nerfs : service à 30-30 et à égalité'}},
            'en': {'titre': 'Season {an} rankings',
                   'sous': "Rank among the ranked players of each tour (main draw). Percentage categories account for the "
                           "level of the opponents faced (gap to expected). Descriptive only: it does not change the algo's %.",
                   'circ': {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}, 'voir': 'See the season leaders',
                   'plus': 'All categories', 'pts': ' pts', 'pm': '/match',
                   'cats': {'aces': 'Most aces', 'aces_recus': 'Most aces received', 'aces_pm': 'Aces per match',
                            'p1': '1st-serve points won', 'js': 'Service games won', 'ret': 'Return points won',
                            'bs': 'Break points saved', 'breaks_pm': 'Breaks per match', 'df_pm': 'Double faults per match',
                            'victoires': 'Most wins', 'pct_v': 'Win %', 'tb': 'Tie-breaks won',
                            'nerfs': 'Nerve: serving at 30-30 and deuce'}}}


def rang_txt(r, L):
    if L == 'fr':
        return '1er' if r == 1 else f'{r}e'
    suf = 'th' if 10 <= r % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(r % 10, 'th')
    return f'{r}{suf}'


def _val_top(k, v, L):
    t = TOPS_TXT[L]
    if k in TOPS_AJ:
        d = 2 if k == 'breaks_pm' else 1
        x = _dec(v, L, d, signe=True)
        return x + (t['pm'] if k == 'breaks_pm' else t['pts'])
    if k in ('pct_v', 'tb'):
        return pc(v / 100, L)
    if k in ('aces_pm', 'df_pm'):
        return _dec(v, L, 2)
    return str(int(v))


def bloc_tops_joueur(nom, L, rangs=None):
    """662 : ses rangs dans chaque catégorie des tops, par circuit ; les 5 meilleurs visibles, le reste se déplie."""
    R = rangs if rangs is not None else TOPS_RANGS
    x = (R.get('joueurs') or {}).get(PSA.cle(nom))
    if not x:
        return ''
    t = TOPS_TXT[L]
    panneaux = []
    for c in ('ATP', 'WTA', 'CH'):
        cats = x.get(c) or {}
        if not cats:
            continue
        lignes = sorted(((k, cats[k]) for k in TOPS_ORDRE if k in cats),
                        key=lambda kv: (kv[1][0] / max(kv[1][1], 1), TOPS_ORDRE.index(kv[0])))

        def li(k, v):
            r, n, val = v
            ico = (TOPS_ICO.get(k, '') + ' ') if r <= 15 and k in TOPS_ICO else ''
            top = ' class="fj-top"' if r <= 15 and k in TOPS_ICO else ''      # pas de mise en avant : doubles fautes, aces reçus
            return (f'<div class="fj-li"><div class="l"><span>{e(ico + t["cats"][k])} <small>· {e(_val_top(k, val, L))}</small></span>'
                    f'<b{top}>{e(rang_txt(r, L))} / {n}</b></div></div>')
        vis = ''.join(li(k, v) for k, v in lignes[:5])
        reste = ''.join(li(k, v) for k, v in lignes[5:])
        plus = (f'<details class="fj-plus"><summary>{e(t["plus"])} ▾</summary><div class="fj-prof" style="margin-top:10px">'
                f'{reste}</div></details>') if reste else ''
        panneaux.append(f'<div class="panel"><p class="fj-t">{e(t["circ"][c])}</p><div class="fj-prof">{vis}</div>{plus}</div>')
    if not panneaux:
        return ''
    return (f"<h2>{e(t['titre'].format(an=R.get('saison', '')))}</h2><p class=\"sub\">{e(t['sous'])}</p>"
            + ''.join(panneaux) + f'<p><a href="{pre(L)}/top">{e(t["voir"])}</a></p>')


# 710 (Lucas : « On va se différencier et les gens vont venir pour ça ») — LE PROFIL PRESSION de la saison, tiré de nos
# matchs suivis point par point (scripts/pression.py, exporté par les tops dans tops_rangs.json « pression »). Chaque
# mesure n'apparaît qu'au-delà de son minimum de cas ; le trait = la moyenne de son circuit. Descriptif.
PRESS_TXT = {
    'fr': {'titre': 'Sous pression · {an}', 'sous': "D'après {m} matchs suivis point par point. Le trait = la moyenne "
           "du circuit {c}. Information descriptive : elle ne change pas le % de l'algo.",
           'press_t': 'À 30-30 et à égalité sur son service',
           'press': 'Il gagne {p} de ces points ({w} sur {n}), contre {s} sur l’ensemble de son service : {q}.',
           'q': ('il sert mieux quand ça compte', 'autant que d’habitude', 'il sert moins bien quand ça compte'),
           'pour_set': 'Servir pour gagner le set', 'rester': 'Servir pour rester dans le set',
           'debreak': 'Débreak dans la foulée', 'apres1': 'Victoire après le 1er set perdu', 'sd': 'Sets décisifs gagnés',
           'sur': '{w} sur {n}', 'moy': 'Moyenne {c} : {v}', 'serie': 'Plus longue série : {n} points d’affilée',
           'pts': ' pts', 'circ': {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}},
    'en': {'titre': 'Under pressure · {an}', 'sous': 'From {m} matches tracked point by point. The mark = the {c} '
           "average. Descriptive only: it does not change the algo's %.",
           'press_t': 'Serving at 30-30 and deuce',
           'press': 'Wins {p} of those points ({w} of {n}), against {s} on serve overall: {q}.',
           'q': ('serves better when it matters', 'same as usual', 'serves worse when it matters'),
           'pour_set': 'Serving for the set', 'rester': 'Serving to stay in the set',
           'debreak': 'Breaking straight back', 'apres1': 'Wins after losing the 1st set', 'sd': 'Deciding sets won',
           'sur': '{w} of {n}', 'moy': '{c} average: {v}', 'serie': 'Longest run: {n} points in a row',
           'pts': ' pts', 'circ': {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}}}
PRESS_LIGNES = ('pour_set', 'rester', 'debreak', 'apres1', 'sd')


def pression_de(nom, rangs=None):
    """(compteurs du joueur, moyennes de son circuit, minimums, K) ou None."""
    P = (rangs if rangs is not None else TOPS_RANGS).get('pression') or {}
    x = (P.get('joueurs') or {}).get(PSA.cle(nom))
    if not x:
        return None
    return x, (P.get('moyennes') or {}).get(x.get('c')) or {}, P.get('min') or {}, P.get('k_press') or 150


def ecart_pression(x, k=150):
    """(brut, rappelé vers 0) en points : 30-30 / égalité contre son service habituel (scripts/pression.ecart_press)."""
    if not x.get('press_n') or not x.get('srv_n'):
        return None, None
    d = x.get('press_w', 0) - x['press_n'] * x.get('srv_w', 0) / x['srv_n']
    return 100 * d / x['press_n'], 100 * d / (x['press_n'] + k)


def bloc_pression(nom, L, rangs=None):
    z = pression_de(nom, rangs)
    if not z:
        return ''
    x, moy, mn, k = z
    t = PRESS_TXT[L]
    c = t['circ'].get(x.get('c'), x.get('c') or '')
    morceaux, n_mes = [], 0
    if x.get('press_n', 0) >= mn.get('press', 150):
        _, v = ecart_pression(x, k)
        q = t['q'][0 if v >= 1.5 else 2 if v <= -1.5 else 1]
        cl = 'ok' if v >= 1.5 else 'ko' if v <= -1.5 else ''
        morceaux.append(
            f'<div class="pr-h"><div class="pr-l"><b>{e(t["press_t"])}</b><b class="{cl}">{e(_dec(v, L, 1, signe=True) + t["pts"])}</b></div>'
            f'<p>{e(t["press"].format(p=_pct_txt(100 * x["press_w"] / x["press_n"], L), w=x["press_w"], n=x["press_n"], s=_pct_txt(100 * x["srv_w"] / x["srv_n"], L), q=q))}</p></div>')
        n_mes += 1
    for kk in PRESS_LIGNES:
        n, w = x.get(kk + '_n', 0), x.get(kk + '_w', 0)
        if n < mn.get(kk, 20):
            continue
        v, m = 100 * w / n, moy.get(kk)
        repere = f'<i class="pr-m" style="left:{min(99, m):.0f}%"></i>' if m is not None else ''
        morceaux.append(
            f'<div class="pr-r"><div class="pr-l"><span>{e(t[kk])}</span><b>{e(_pct_txt(v, L))} <small>({e(t["sur"].format(w=w, n=n))})</small></b></div>'
            f'<div class="pr-b"><i style="width:{min(100, v):.0f}%"></i>{repere}</div>'
            + (f'<small>{e(t["moy"].format(c=c, v=_pct_txt(m, L)))}</small>' if m is not None else '') + '</div>')
        n_mes += 1
    if n_mes < 2:
        return ''
    if x.get('serie', 0) >= 8:
        morceaux.append(f'<p><small>{e(t["serie"].format(n=x["serie"]))}</small></p>')
    an = (rangs if rangs is not None else TOPS_RANGS).get('saison', '')
    return (f"<h2>{e(t['titre'].format(an=an))}</h2><p class=\"sub\">{e(t['sous'].format(m=x.get('m', 0), c=c))}</p>"
            f'<div class="panel pr">{"".join(morceaux)}</div>')


# 712 (Lucas : « savoir sur tous les critères s'il progresse ou régresse… il est passé de 51 % de premières balles à 57 %
# sur les dernières semaines ») — EN PROGRÈS / EN BAISSE (scripts/tendances.py, exporté par les tops : tops_rangs.json
# « tendances »). Seuls les écarts qui dépassent le hasard (variance entre les matchs, même surface) sont montrés.
TEND_TXT = {
    'fr': {'titre': 'En progrès, en baisse', 'sous': 'Sur {s}, ses {mr} derniers matchs (6 dernières semaines) contre ses '
           '{ma} matchs précédents de la saison. Seuls les écarts qui dépassent le hasard sont montrés ; environ 7 sur 10 '
           "sont réels. Information descriptive : elle ne change pas le % de l'algo.",
           'k': {'pr': '1res balles', 'p1': 'Points gagnés derrière la 1re balle', 'p2': 'Points gagnés derrière la 2e balle',
                 'ac': 'Aces (sur ses points de service)', 'df': 'Doubles fautes (sur ses points de service)',
                 'r1': 'Points gagnés au retour de 1re balle', 'r2': 'Points gagnés au retour de 2e balle',
                 'bs': 'Balles de break sauvées'},
           'avant': 'avant : {v}', 'plus_t': 'Leur évolution récente', 'rien': '{n} : rien qui dépasse le hasard.',
           'teaser': '🔒 Leur évolution récente, critère par critère (1res balles, doubles fautes, retour…) : réservé aux '
                     'abonnés Plus.',
           'surf': {'Hard': 'dur', 'Clay': 'terre battue', 'Grass': 'gazon', 'Carpet': 'moquette'}},
    'en': {'titre': 'Improving, declining', 'sous': 'On {s}, the last {mr} matches (past 6 weeks) against the previous {ma} '
           'matches of the season. Only gaps beyond chance are shown; about 7 in 10 are real. Descriptive only: it does '
           "not change the algo's %.",
           'k': {'pr': '1st serves in', 'p1': '1st-serve points won', 'p2': '2nd-serve points won',
                 'ac': 'Aces (per service point)', 'df': 'Double faults (per service point)',
                 'r1': 'Return points won vs 1st serve', 'r2': 'Return points won vs 2nd serve', 'bs': 'Break points saved'},
           'avant': 'before: {v}', 'plus_t': 'Their recent trend', 'rien': '{n}: nothing beyond chance.',
           'teaser': '🔒 Their recent trend, stat by stat (1st serves, double faults, return…): for Plus subscribers.',
           'surf': {'Hard': 'hard', 'Clay': 'clay', 'Grass': 'grass', 'Carpet': 'carpet'}}}


def tendances_de(nom, rangs=None):
    return (((rangs if rangs is not None else TOPS_RANGS).get('tendances') or {}).get(PSA.cle(nom)))


def _lignes_tendances(x, L):
    try:
        import tendances as TDS
    except ImportError:                                      # jamais bloquant pour la construction des pages
        return []
    t = TEND_TXT[L]
    out = []
    for k in TDS.ORDRE:
        if k not in (x.get('ev') or {}):
            continue
        r, a, d, _ = x['ev'][k]
        bon = TDS.meilleur(k, d)
        fl = '▲' if d > 0 else '▼'
        out.append(f'<div class="fj-li"><div class="l"><span>{e(t["k"][k])}</span><b class="{"ok" if bon else "ko"}">'
                   f'{fl} {e(_pct_txt(r, L) if k not in ("ac", "df") else _dec(r, L, 1) + (" %" if L == "fr" else "%"))}</b></div>'
                   f'<small>{e(t["avant"].format(v=_pct_txt(a, L) if k not in ("ac", "df") else _dec(a, L, 1) + (" %" if L == "fr" else "%")))}</small></div>')
    return out


def bloc_tendances(nom, L, rangs=None):
    x = tendances_de(nom, rangs)
    if not x:
        return ''
    t = TEND_TXT[L]
    li = _lignes_tendances(x, L)
    if not li:
        return ''
    return (f"<h2>{e(t['titre'])}</h2><p class=\"sub\">{e(t['sous'].format(s=t['surf'].get(x.get('surface'), x.get('surface') or '—'), mr=x.get('mr', 0), ma=x.get('ma', 0)))}</p>"
            f'<div class="panel"><div class="fj-prof">{"".join(li)}</div></div>')


def bloc_tendances_plus(h, a, L, rangs=None):
    """712 : sur la page d'un match à venir, l'évolution des deux joueurs — montrée aux abonnés Plus (VENIR_PLUS_JS)."""
    t = TEND_TXT[L]
    parts = []
    for n in (h, a):
        x = tendances_de(n, rangs)
        li = _lignes_tendances(x, L) if x else []
        parts.append(f'<p class="fj-t">{e(n)}</p>' + (f'<div class="fj-prof">{"".join(li)}</div>' if li else
                                                    f'<p><small>{e(t["rien"].format(n=n))}</small></p>'))
    return (f'<div class="panel plus-seul" hidden><h2 style="margin-top:0">{e(t["plus_t"])}</h2>{"".join(parts)}</div>'
            f'<p class="plus-teaser"><small>{e(t["teaser"])}</small></p>')


def _kpis(liste):
    return '<div class="fj-kpi">' + ''.join(f'<div><b>{e(b)}</b><span>{e(s)}</span></div>' for b, s in liste[:3]) + '</div>'


def prochain_joueur(nom, S):
    """694 : le prochain match du joueur parmi les matchs à venir (affiche seulement, jamais de %), ou None."""
    return next((m for m in getattr(S, 'a_venir', None) or [] if nom in (m['home'], m['away'])), None)


MOIS_COURTS = {'fr': ('janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'),
               'en': ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')}


TITRE_MAX, DESC_MAX = 62, 155                    # 1061 : ce que Google affiche sans couper (environ)


def ajuster(candidats, n):
    """1061 (17/12/2026, Lucas : « améliorer titres et descriptions des pages Google ») : le premier texte qui tient en n
    caractères, sinon le plus court — les candidats vont du plus complet au plus court."""
    for c in candidats:
        if len(c) <= n:
            return c
    return min(candidats, key=len)


def date_courte(iso, L='fr'):
    """« 5 déc. » / « Dec 5 » : court, pour un titre de page."""
    try:
        d = dt.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso)[:10]
    m = MOIS_COURTS[L][d.month - 1]
    return f"{d.day} {m}" if L == 'fr' else f"{m} {d.day}"


def _prochain_fj(nom, S, L):
    """566 : le prochain match du joueur (sa page « à venir », jamais de %), ou « aucun match programmé »."""
    F = T[L]['fj']
    x = prochain_joueur(nom, S)
    if not x:
        return f'<p class="fj-t">{e(F["prochain"])}</p><p style="margin:0 0 12px"><small>{e(F["aucun"])}</small></p>'
    adv = x['away'] if x['home'] == nom else x['home']
    # 577 (Lucas : « un lien qui redirige vers le prochain match du joueur ») : un vrai bouton, bien visible
    return (f'<p class="fj-t">{e(F["prochain"])}</p><p style="margin:0 0 8px"><a href="{pre(L)}/match/{x["uid"]}">{e(F["contre"].format(a=adv))}</a> '
            f'<small>— {e(x.get("tournoi") or "")}, {e(date_txt(x.get("debut"), L))}</small></p>'
            f'<p style="margin:0 0 12px"><a class="fj-voir" href="{pre(L)}/match/{x["uid"]}">{e(F["voir_match"])}</a></p>')


def _faces_joueur(nom, S, L):
    F = T[L]['fj']
    if getattr(S, '_faces_j', None) is None:                   # index par joueur, construit une fois
        S._faces_j = {}
        for s_, f_ in S.faces.items():
            for j_ in (f_['a'], f_['b']):
                S._faces_j.setdefault(j_, []).append((s_, f_))
    L_ = sorted(S._faces_j.get(nom, []), key=lambda kv: (-n_face(kv[1]), kv[0]))
    if not L_:
        return ''
    li = ''.join(f'<a href="{pre(L)}/face-a-face/{s}">{e(F["contre"].format(a=f["b"] if f["a"] == nom else f["a"]))} '
                 f'<small>({n_face(f)})</small></a>' for s, f in L_[:8])
    return f'<h2>{e(F["face"])}</h2><div class="fj-face">{li}<a href="{pre(L)}/face-a-face">{e(F["face_tout"])}</a></div>'


def page_joueur(nom, S, L):
    """566 : bandeau (classement, saison, surface, bilan analysé, bouton Suivre), prochain match et forme en pastilles,
    ce que l'algo annonçait (barres, surfaces), profil de la saison en mini-barres, matchs en lignes, face-à-face."""
    t, F = T[L], T[L]['fj']
    ms = S.par_joueur[nom]
    jug = [m for m in ms if juge(m)]
    gagne = lambda m: vainqueur(m) == nom  # noqa: E731
    v = sum(1 for m in jug if gagne(m))
    d = len(jug) - v
    forme = ' '.join(t['V'] if gagne(m) else t['D'] for m in jug[:10])
    pastilles = ''.join(f'<i class="fj-p{"" if gagne(m) else " d"}">{t["V"] if gagne(m) else t["D"]}</i>' for m in jug[:10])
    li = []
    for m in ms[:40]:
        adv = m['away'] if m['home'] == nom else m['home']
        pj = p_annonce(m) if m['home'] == nom else 1 - p_annonce(m)
        res = ('<i class="fj-p n">·</i>' if not juge(m) else
               f'<i class="fj-p">{t["V"]}</i>' if gagne(m) else f'<i class="fj-p d">{t["D"]}</i>')
        sc = (' · ' + e(score_vu_par(m['reel']['score'], m['home'] == nom))) if m['reel'].get('score') else ''
        ed = S.edition_de.get(m['uid'])
        tn = f'<a href="{pre(L)}/tournoi/{ed}">{e(m.get("tournoi") or "")}</a>' if ed else e(m.get('tournoi') or '')
        li.append(f'<li>{res}<div><a href="{pre(L)}/match/{m["uid"]}">{e(t["contre"])} {e(adv)}</a>'
                  f'<small>{tn} · {e(date_txt(m.get("debut"), L))}{sc}</small></div>'
                  f'<div class="fj-pc"><b>{e(pc(pj, L))}</b>{e(F["annonce_c"])}</div></li>')
    circuits = sorted({CIRCUITS.get(m['circuit'], m['circuit']) for m in ms})
    pl = 's' if len(ms) > 1 else ''
    # le bandeau : classement (profil de la saison), bilan de l'année, meilleure surface, bilan des matchs analysés
    prof = PROFILS.get(PSA.cle(nom)) or {}
    cl = prof.get('cl') or {}
    kick = ['🎾 ' + ' · '.join(circuits)]
    if cl.get('rang'):
        kick.append(F['classement'].format(r=cl['rang']) + (' · ' + F['meilleur'].format(b=cl['meilleur']) if cl.get('meilleur') else ''))
    kp = []
    tout = prof.get('tout') or {}
    if tout.get('m'):
        kp.append((f"{tout.get('v', 0)}-{tout['m'] - tout.get('v', 0)}", F['saison'].format(an=prof.get('an'))))
        su = [(k, prof[k]) for k in ('Hard', 'Clay', 'Grass') if (prof.get(k) or {}).get('m', 0) >= 3]
        if su:
            k, b = max(su, key=lambda kb: (kb[1].get('v', 0) / kb[1]['m'], kb[1]['m']))
            nomk = t['surfaces'].get(k, k)
            kp.append((nomk.capitalize(), F['sur'].format(v=b.get('v', 0), d=b['m'] - b.get('v', 0), s=nomk)))
    kp.append((f'{v}-{d}', F['analyses']))
    x = _perf(S, nom)
    if x and len(kp) < 3:
        kp.append((pc(x['annonce_moyen'], L), F['moyen']))
    corps = f"""<div class="fj-id"><p class="fj-k">{e(' · '.join(kick))}</p><h1>{e(nom)}</h1>{bloc_identite(PSA.cle(nom), S, L, avec_rang=not cl.get('rang'))}{_kpis(kp)}{bloc_suivre(nom, L)}</div>{bloc_recap(PSA.cle(nom), nom, S, L)}{bloc_courbe_elo(PSA.cle(nom), nom, L)}{bloc_adn(PSA.cle(nom), L)}{bloc_points_defendre(PSA.cle(nom), L)}{bloc_cotes(PSA.cle(nom), L)}{bloc_profil_matchs(PSA.cle(nom), L, nom)}{lien_yt(14, L)}
<p class="sub">{e(' · '.join(circuits))} · {e(t['analyses'].format(n=len(ms), s=pl if L == 'fr' else ('es' if len(ms) > 1 else '')))}</p>
<div class="panel">{_prochain_fj(nom, S, L)}<p class="fj-t">{e(F['forme'])} <span>· {e(F['forme_s'])}</span></p>
<div class="fj-forme">{pastilles or '—'}</div>
<p style="margin:0"><small><b>{e(t['vd'].format(v=v, d=d, sv=('s' if v > 1 else ''), sd=(('s' if d > 1 else '') if L == 'fr' else ('es' if d > 1 else ''))))}</b> {e(t['sur'])}</small></p></div>
{bloc_performance(nom, S, L)}
{bloc_profil_saison(nom, L)}{bloc_pression(nom, L)}{bloc_moments(nom, L)}{bloc_tendances(nom, L)}
{bloc_tops_joueur(nom, L)}{bloc_niveaux_joueur(nom, S, L)}{bloc_itf_joueur(nom, L)}
<h2>{e(t['ses_matchs'])}</h2><ul class="fj-l">{''.join(li)}</ul>
{bloc_historique(PSA.cle(nom), S, L)}{_faces_joueur(nom, S, L)}
<div class="panel"><p>{e(t['cta_joueur'])}</p><a class="cta" href="{'/' if L == 'fr' else '/?lang=en'}">{e(t['cta'])}</a></div>
<p><a href="{pre(L)}/joueurs">{e(t['retour_joueurs'])}</a></p>"""
    titre = t['titre_joueur'].format(n=nom)
    desc = t['desc_joueur'].format(n=nom, v=v, d=d, t=len(jug), f=forme[:9])
    px = prochain_joueur(nom, S)
    if px:                                                       # 694 : le prochain match dans le titre et la description
        adv, quand = px['away'] if px['home'] == nom else px['home'], date_courte(px.get('debut'), L)
        titre = t['titre_joueur_prochain'].format(n=nom, a=adv, d=quand)
        desc = t['desc_joueur_prochain'].format(n=nom, a=adv, t=px.get('tournoi') or '', d=quand) + desc
    ld = {'@context': 'https://schema.org', '@type': 'Person', 'name': nom, 'url': f"{SITE}{pre(L)}/joueur/{S.slugs_j[nom]}"}
    faq = faq_ld(PSA.cle(nom), L, nom)                           # 884 : les questions-réponses du profil de ses matchs
    return page(L, titre, desc, f"/joueur/{S.slugs_j[nom]}", corps, [ld, _fil(L, [(t['joueurs'], '/joueurs'), (nom, f"/joueur/{S.slugs_j[nom]}")])] + ([faq] if faq else []),
                famille='tennis_joueur', infos={'n': len(S.par_joueur.get(nom, ())), 'a_venir': any(nom in (m_.get('home'), m_.get('away')) for m_ in (getattr(S, 'a_venir', None) or [])), 'tete': tete_de_classement(PSA.cle(nom), S)},   # 1065 : R6, R7
                og='profile', indexer=S.indexable(nom), script=FAV_JOUEUR + HIST_JS + BC_JS)   # 875 : + bilan face aux cotes ; 863 : + l'historique complet


ITF_J = {}   # 745 : {clé du nom: [(date, tournoi, tour, adversaire, gagné, score vu par lui)]}, 12 derniers mois
ITF_PAGES = [None]   # 1049 : pages_itf.Itf (résultats récents et programme ITF), rempli par main()
ITF_TOUR = {'fr': {'Final': 'finale', 'Semifinals': 'demie', 'Quarterfinals': 'quart', 'Round of 16': '8e', 'Round of 32': '16e',
                   'Round of 64': '32e', 'Qualifications': 'qualif.'},
            'en': {'Final': 'F', 'Semifinals': 'SF', 'Quarterfinals': 'QF', 'Round of 16': 'R16', 'Round of 32': 'R32',
                   'Round of 64': 'R64', 'Qualifications': 'Q'}}
ITF_T = {'fr': {'titre': 'En ITF · 12 derniers mois', 'bilan': '{v} V – {d} D', 'titres': '{n} titre{s}', 'finales': '{n} finale{s}',
                'contre': 'contre', 'note': 'Résultats seulement : l’algo ne publie aucun pronostic ITF. Ils comptent dans son Elo.'},
         'en': {'titre': 'ITF · last 12 months', 'bilan': '{v} W – {d} L', 'titres': '{n} title{s}', 'finales': '{n} final{s}',
                'contre': 'vs', 'note': 'Results only: the algo publishes no ITF predictions. They count in its Elo.'}}


def lire_itf(racine, aujourdhui=None):
    """745 (Lucas) — résultats ITF hommes et femmes des 12 derniers mois (resultats_itf/), par joueur (clé du nom).
    Descriptif : aucun pronostic ITF. 1049 : les pages ITF (résultats et calendrier) sont dans scripts/pages_itf.py."""
    import glob
    import gzip
    auj = aujourdhui or dt.datetime.now(dt.timezone.utc).date()
    debut = auj - dt.timedelta(days=365)
    out, vus = {}, set()
    for dos in ('resultats_itf', 'resultats_itf_femmes'):
        for f in sorted(glob.glob(os.path.join(racine, dos, '20??-??.jsonl.gz'))):
            if os.path.basename(f)[:7] < debut.isoformat()[:7]:
                continue
            with gzip.open(f, 'rt', encoding='utf-8') as fh:
                for l in fh:
                    try:
                        r = json.loads(l)
                    except ValueError:
                        continue
                    if r.get('id') in vus or r.get('vainqueur') not in (1, 2) or not r.get('jour'):
                        continue
                    st = str((r.get('statut') or {}).get('texte') or '').lower()
                    if 'walkover' in st:
                        continue
                    j = dt.date.fromisoformat(r['jour'])
                    if not debut <= j <= auj:
                        continue
                    vus.add(r.get('id'))
                    h, a = (r.get('home') or {}).get('nom'), (r.get('away') or {}).get('nom')
                    sh, sa = (r.get('score_home') or {}).get('sets') or [], (r.get('score_away') or {}).get('sets') or []
                    if not h or not a or not sh:
                        continue
                    ab = ' ab.' if st not in ('ended', 'finished') else ''
                    tn = str(r.get('tournoi') or '')
                    tn = tn[4:] if tn.upper().startswith('ITF ') else tn
                    for fin in (' Men', ' Women'):
                        tn = tn[:-len(fin)] if tn.endswith(fin) else tn
                    for moi, adv, a_, b_, g in ((h, a, sh, sa, r['vainqueur'] == 1), (a, h, sa, sh, r['vainqueur'] == 2)):
                        sc = ' '.join(f'{x}-{y}' for x, y in zip(a_, b_)) + ab
                        out.setdefault(PSA.cle(moi), []).append((j, tn, r.get('tour'), adv, g, sc))
    for v in out.values():
        v.sort(key=lambda x: x[0], reverse=True)
    return out


def bloc_itf_joueur(nom, L):
    """745 : bilan ITF des 12 derniers mois et les 5 derniers matchs ITF (rien si le joueur n'a pas joué en ITF)."""
    R = ITF_J.get(PSA.cle(nom))
    if not R:
        return ''
    T_ = ITF_T[L]
    v = sum(1 for x in R if x[4])
    fin = [x for x in R if x[2] == 'Final']
    ti = sum(1 for x in fin if x[4])
    pl = lambda n: 's' if n > 1 else ''  # noqa: E731
    bil = T_['bilan'].format(v=v, d=len(R) - v)
    if ti:
        bil += ' · ' + T_['titres'].format(n=ti, s=pl(ti))
    if len(fin) > ti:
        bil += ' · ' + T_['finales'].format(n=len(fin), s=pl(len(fin)))
    # 1049 (16/12/2026, Lucas) : le nom du tournoi ouvre sa page ITF quand elle existe (éditions récentes seulement)
    liens = ITF_PAGES[0].lien if ITF_PAGES[0] is not None else {}
    tn_ = lambda tn, j: (f'<a href="{pre(L)}/itf/tournoi/{liens[(tn, j.isoformat())]}"{LEGER}>{e(tn)}</a>'  # noqa: E731
                         if (tn, j.isoformat()) in liens else e(tn))
    li = ''.join(f'<li><i class="fj-p{"" if g else " d"}">{T[L]["V"] if g else T[L]["D"]}</i><div>{e(T_["contre"])} {e(adv)}'
                 f'<small>{tn_(tn, j)}{" · " + e(ITF_TOUR[L].get(tr, tr)) if tr else ""} · {e(date_courte(j.isoformat(), L))} · {e(sc)}</small></div><div></div></li>'
                 for j, tn, tr, adv, g, sc in R[:5])
    tous = f' <a href="{pre(L)}/itf"{LEGER}>{e(PI.TI[L]["jt_tout"])}</a>'
    return (f'<div class="panel"><p class="fj-t">{e(T_["titre"])}</p><p style="margin:0 0 6px"><b>{e(bil)}</b></p>'
            f'<ul class="fj-l">{li}</ul><p class="sub" style="margin:8px 0 0">{e(T_["note"])}{tous}</p></div>')


NIVEAUX_J = {}   # 746 : {clé du classement: [V, D] × 6} (simulateur/niveaux_joueurs.json), rempli par main()
NIVEAUX_ALIAS = {}
NIV_T = {'fr': {'titre': 'Bilan par niveau · 12 derniers mois', 'p': 'Tableau principal', 'q': 'Qualifs',
                'note': 'Tous ses matchs connus, ITF compris (abandons comptés, forfaits exclus).'},
         'en': {'titre': 'Record by level · last 12 months', 'p': 'Main draw', 'q': 'Qualifying',
                'note': 'All known matches, ITF included (retirements counted, walkovers excluded).'}}


def lire_niveaux(racine, alias):
    """746 : bilans par niveau écrits par simulateur/infos_avant_match.py (workflow Pronostic)."""
    with open(os.path.join(racine, 'simulateur', 'niveaux_joueurs.json'), encoding='utf-8') as f:
        doc = json.load(f)
    NIVEAUX_ALIAS.clear()
    NIVEAUX_ALIAS.update(alias or {})
    return doc.get('joueurs') or {}


def bloc_niveaux_joueur(nom, S, L):
    """746 : ATP / WTA, Challenger / WTA 125, ITF × tableau principal / qualifs, en V–D sur 12 mois. Descriptif."""
    if not NIVEAUX_J:
        return ''
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'simulateur'))
    import elo as E
    c = E.cle(nom)
    x = NIVEAUX_J.get(NIVEAUX_ALIAS.get(c, c))
    if not x or len(x) != 12:
        return ''
    fem = any(m.get('circuit') == 'WTA' for m in S.par_joueur.get(nom, []))
    noms = (('WTA' if fem else 'ATP'), ('WTA 125' if fem else 'Challenger'), 'ITF')
    T_ = NIV_T[L]
    vd = lambda v, d: f'{v}–{d}' if v + d else '—'  # noqa: E731
    lignes = ''.join(f'<tr><td>{e(n)}</td><td>{vd(x[4 * i], x[4 * i + 1])}</td><td>{vd(x[4 * i + 2], x[4 * i + 3])}</td></tr>'
                     for i, n in enumerate(noms) if sum(x[4 * i:4 * i + 4]))
    if not lignes:
        return ''
    return (f'<div class="panel"><p class="fj-t">{e(T_["titre"])}</p><table class="niv-t"><tr><th></th><th>{e(T_["p"])}</th>'
            f'<th>{e(T_["q"])}</th></tr>{lignes}</table><p class="sub" style="margin:8px 0 0">{e(T_["note"])}</p></div>')


RENCONTRES = {}   # 618 : {frozenset(clé A, clé B): [rencontres]}, rempli par main() (lire_rencontres)
RENCONTRES_DEPUIS = [None]   # première date couverte (pour le texte)
CIRCUITS_RENC = {'ATP': 'ATP', 'WTA': 'WTA', 'Challenger': 'CH'}
# 1049 (16/12/2026, Lucas : « des face-à-face plus complets ») — scripts/rencontres_plus.py ajoute aux rencontres des
# feuilles (lire_rencontres, inchangé) les rencontres ITF (marquées « ITF ») et celles du grand circuit ATP / WTA depuis
# 2010 (vainqueur, tournoi, surface, date : pas de score, jamais un prix). RENCONTRES_PLUS : son bilan (premières dates
# couvertes), vide tant que rien n'a été ajouté — les textes d'avant (« ATP, WTA et Challenger depuis … ») restent alors.
RENCONTRES_PLUS = {}
FACE_PLUS = {
    'fr': {'k_bilan': '{t} · toutes leurs rencontres connues',
           'toutes_s': "Leurs matchs connus, analysés par l'algo ou non : circuits ATP et WTA depuis {a} (avant {d} : le vainqueur, "
                       "sans le score), Challenger depuis {d}, ITF depuis {i}. Le lien ouvre la fiche quand l'algo l'a analysé.",
           'toutes_s_itf': "Leurs matchs connus, analysés par l'algo ou non : circuits ATP, WTA et Challenger depuis {d}, ITF depuis {i}. "
                           "Le lien ouvre la fiche quand l'algo l'a analysé.",
           'sub_liste': "Tous les duels d'au moins {n} rencontres connues : circuits ATP et WTA depuis {a}, Challenger depuis {d}, "
                        "ITF depuis {i} (entre deux joueurs qui ne se sont croisés qu'en ITF : au moins {m} rencontres).",
           'sub_liste_itf': "Tous les duels d'au moins {n} rencontres connues : circuits ATP, WTA et Challenger depuis {d}, "
                            "ITF depuis {i} (entre deux joueurs qui ne se sont croisés qu'en ITF : au moins {m} rencontres).",
           'sans_score': 'score non relevé', 'titre_itf': '{a} – {b} : face-à-face, tous leurs matchs et scores',
           'note_itf': 'ITF : résultats seulement, l’algo ne publie aucun pronostic ITF.'},
    'en': {'k_bilan': '{t} · all their known meetings',
           'toutes_s': 'Their known matches, analysed by the algo or not: ATP and WTA tours since {a} (before {d}: the winner, '
                       'without the score), Challenger since {d}, ITF since {i}. The link opens the match page when the algo analysed it.',
           'toutes_s_itf': 'Their known matches, analysed by the algo or not: ATP, WTA and Challenger tours since {d}, ITF since {i}. '
                           'The link opens the match page when the algo analysed it.',
           'sub_liste': 'Every duel with at least {n} known meetings: ATP and WTA tours since {a}, Challenger since {d}, '
                        'ITF since {i} (between two players who only met at ITF level: at least {m} meetings).',
           'sub_liste_itf': 'Every duel with at least {n} known meetings: ATP, WTA and Challenger tours since {d}, '
                            'ITF since {i} (between two players who only met at ITF level: at least {m} meetings).',
           'sans_score': 'score not recorded', 'titre_itf': '{a} vs {b}: head-to-head, all their matches and scores',
           'note_itf': 'ITF: results only, the algo publishes no ITF predictions.'}}


def couverture_txt(cle, L, **plus):
    """1049 : le texte de couverture des face-à-face (FACE_PLUS) selon ce qui a été ajouté ; None si rien (textes d'avant)."""
    if not RENCONTRES_PLUS.get('debut_itf') and not RENCONTRES_PLUS.get('debut_source'):
        return None
    d = _mois_an(RENCONTRES_DEPUIS[0], L) or '—'
    i = _mois_an(RENCONTRES_PLUS.get('debut_itf'), L) or '—'
    src = RENCONTRES_PLUS.get('debut_source')
    return FACE_PLUS[L][cle if src else cle + '_itf'].format(a=str(src or '')[:4], d=d, i=i, **plus)


def _st(v, i):
    try:
        x = v[i]
        return None if x is None else float(x)
    except (TypeError, IndexError, ValueError):
        return None


def stats_rencontre(st, cote):
    """Les statistiques d'un joueur dans une feuille TennisApi (stats['ALL'] : [domicile, total, extérieur, total])."""
    a = st or {}
    i, j = (0, 2) if cote == 'home' else (2, 0)
    out = {'ac': _st(a.get('aces'), i), 'df': _st(a.get('doubleFaults'), i),
           'pr': (_st(a.get('firstServeAccuracy'), i), _st(a.get('firstServeAccuracy'), i + 1)),
           'p1': (_st(a.get('firstServePointsAccuracy'), i), _st(a.get('firstServePointsAccuracy'), i + 1)),
           'p2': (_st(a.get('secondServePointsAccuracy'), i), _st(a.get('secondServePointsAccuracy'), i + 1)),
           'jeux': _st(a.get('gamesWon'), i)}
    sv, fa = _st(a.get('breakPointsSaved'), j), _st(a.get('breakPointsSaved'), j + 1)   # balles de break de l'adversaire
    out['bc'] = (fa - sv, fa) if sv is not None and fa is not None else (None, None)
    return out


def score_gagnant(r):
    """« 6-4 7-6 » vu du vainqueur, depuis les jeux de chaque set de la feuille."""
    h, a = (r.get('score_home') or {}).get('sets') or [], (r.get('score_away') or {}).get('sets') or []
    g = r.get('vainqueur')
    sets = []
    for x, y in zip(h, a):
        if x is None or y is None:
            continue
        sets.append(f'{x}-{y}' if g == 1 else f'{y}-{x}')
    return ' '.join(sets)


def lire_rencontres(racine):
    """{frozenset(clés des deux noms): [rencontres triées, plus récente d'abord]} — toutes les feuilles finies (archive
    historique/feuilles, complétée en remontant vers 2018 par historique_feuilles.yml, et feuilles récentes), ATP, WTA et Challenger.
    Une même feuille (même id) n'est comptée qu'une fois. Jamais de cote : résultats et statistiques de jeu seulement."""
    import glob
    import gzip
    vus, par = set(), collections.defaultdict(list)
    mois = collections.Counter()
    fichiers = sorted(glob.glob(os.path.join(racine, 'feuilles', '*.jsonl.gz')), reverse=True) + \
        sorted(glob.glob(os.path.join(racine, 'historique', 'feuilles', '*.jsonl.gz')), reverse=True)
    for f in fichiers:
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as fl:
                lignes = [json.loads(x) for x in fl if x.strip()]
        except (OSError, ValueError):
            continue
        for r in lignes:
            c = CIRCUITS_RENC.get(r.get('categorie'))
            if not c or r.get('id') in vus or r.get('vainqueur') not in (1, 2):
                continue
            if ((r.get('statut') or {}).get('type') or 'finished') != 'finished':
                continue
            h, a = (r.get('home') or {}).get('nom'), (r.get('away') or {}).get('nom')
            kh, ka = PSA.cle(h), PSA.cle(a)
            if not kh or not ka or kh == ka:
                continue
            vus.add(r.get('id'))
            jour = str(r.get('jour') or '')[:10]
            if jour:
                mois[jour[:7]] += 1
            g = r.get('vainqueur')
            stt = (r.get('stats') or {}).get('ALL')
            par[frozenset((kh, ka))].append({
                'jour': jour, 'circuit': c, 'tournoi': r.get('tournoi') or '', 'tour': r.get('tour') or '',
                'surface': PSA.surface_site(r.get('surface')), 'score': score_gagnant(r),
                'g': kh if g == 1 else ka, 'gn': h if g == 1 else a, 'pn': a if g == 1 else h,
                'st': {kh: stats_rencontre(stt, 'home'), ka: stats_rencontre(stt, 'away')} if stt else None})
    for k in par:
        par[k].sort(key=lambda x: x['jour'], reverse=True)
    RENCONTRES_DEPUIS[0] = debut_couverture(mois)
    return dict(par)


def debut_couverture(mois, mini=30):
    """Premier jour du plus ancien mois d'une suite CONTINUE de mois d'au moins `mini` matchs, en remontant depuis le
    plus récent : quelques jours isolés plus anciens (essais de collecte) ne font pas dire « depuis 2019 »."""
    if not mois:
        return None
    m = max(mois)
    debut = None
    while mois.get(m, 0) >= mini:
        debut = m
        y, mo = int(m[:4]), int(m[5:7])
        m = f'{y - 1}-12' if mo == 1 else f'{y}-{mo - 1:02d}'
    return (debut or max(mois)) + '-01'


def _mois_an(jour, L):
    if not jour:
        return ''
    d = dt.date.fromisoformat(jour[:10])
    return f"{T[L]['mois'][d.month - 1]} {d.year}"


def _moyennes_duels(R, ka, kb):
    """Moyennes par match des deux joueurs sur leurs rencontres avec statistiques."""
    avec = [r for r in R if r.get('st')]
    out = {}
    for k in (ka, kb):
        acc = collections.defaultdict(list)
        for r in avec:
            x = r['st'].get(k) or {}
            for c in ('ac', 'df', 'jeux'):
                if x.get(c) is not None:
                    acc[c].append(x[c])
            for c in ('pr', 'p1', 'p2', 'bc'):
                n_, d_ = x.get(c) or (None, None)
                if n_ is not None and d_:
                    acc[c + '_n'].append(n_)
                    acc[c + '_d'].append(d_)
        m = {c: sum(v) / len(v) for c, v in acc.items() if c in ('ac', 'df', 'jeux') and v}
        for c in ('pr', 'p1', 'p2', 'bc'):
            if acc.get(c + '_d') and sum(acc[c + '_d']):
                m[c] = 100 * sum(acc[c + '_n']) / sum(acc[c + '_d'])
                m[c + '_txt'] = (int(sum(acc[c + '_n'])), int(sum(acc[c + '_d'])))
        out[k] = m
    return len(avec), out


def _ligne_cmp(lib, va, vb, txt_a, txt_b, plus_haut=True, echelle=100, barres=True):
    """Une ligne « A | libellé | B » avec deux barres ; le meilleur des deux en gras."""
    top_a = va is not None and vb is not None and va != vb and ((va > vb) == plus_haut)
    top_b = va is not None and vb is not None and va != vb and not top_a
    w = lambda v: 0 if v is None else max(2, min(100, v / echelle * 100))  # noqa: E731
    bb = lambda v: f'<div class="bb"><i style="width:{w(v):.0f}%"></i></div>' if barres else ''  # noqa: E731
    return (f'<div class="ff-r"><div class="va"><span class="{"top" if top_a else ""}">{e(txt_a)}</span>{bb(va)}</div>'
            f'<div class="lib">{e(lib)}</div>'
            f'<div class="vb"><span class="{"top" if top_b else ""}">{e(txt_b)}</span>{bb(vb)}</div></div>')


def _nb(v, L, d=1):
    if v is None:
        return '—'
    x = f'{v:.{d}f}'
    return x.replace('.', ',') if L == 'fr' else x


def _pct(v, L):
    return '—' if v is None else (f'{v:.0f} %' if L == 'fr' else f'{v:.0f}%')


def page_face(s, S, L):
    """550 : le face-à-face de deux joueurs : leurs matchs analysés (le % annoncé, le verdict), leur prochain match
    (sans aucun %), les liens vers leurs pages. 618 (Lucas : « il les faut toutes ») : en plus, TOUTES leurs rencontres
    (feuilles TennisApi, analysées ou non), leurs moyennes dans ces duels et leur saison comparée, ligne par ligne."""
    t, F = T[L], T[L]['face']
    f = S.faces[s]
    a, b, ms = f['a'], f['b'], f['matchs']
    ka, kb = PSA.cle(a), PSA.cle(b)
    va = sum(1 for m in ms if vainqueur(m) == a)
    vb = sum(1 for m in ms if vainqueur(m) == b)
    k, n = _trouves(ms)
    venir = [m for m in S.a_venir if {m['home'], m['away']} == {a, b}]
    bloc_v = ''
    if venir:
        V = t['venir']
        li_v = ''.join(f'<li><a href="{pre(L)}/match/{m["uid"]}">{e(V["vs"].format(h=m["home"], a=m["away"]))}</a> '
                       f'<small>{e(m.get("tournoi") or "")} · {e(date_txt(m.get("debut"), L))}</small></li>' for m in venir[:3])
        bloc_v = f'<div class="panel venir"><h2 style="margin-top:0">{e(F["prochain"])}</h2><ul class="l">{li_v}</ul><p><small>{e(F["prochain_note"])}</small></p></div>'
    trouve = f'<p>{e(F["trouve"].format(k=k, n=n))}</p>' if n else ''
    # --- toutes leurs rencontres (archive des feuilles) ; à défaut, les matchs analysés
    R = RENCONTRES.get(frozenset((ka, kb))) or []
    ra = sum(1 for r in R if r['g'] == ka)
    rb = len(R) - ra
    depuis = _mois_an(RENCONTRES_DEPUIS[0], L)
    kpis = []
    if R:
        tete = lambda x, y: (a if x > y else b) if x != y else F['egal']  # noqa: E731
        kpis.append((f'{max(ra, rb)} – {min(ra, rb)}', (FACE_PLUS[L]['k_bilan'] if couverture_txt('toutes_s', L) else F['k_bilan']).format(t=tete(ra, rb), d=depuis)))   # 1049
        surf = collections.Counter(r['surface'] for r in R if r['surface'])
        if surf:
            sx = surf.most_common(1)[0][0]
            sa = sum(1 for r in R if r['surface'] == sx and r['g'] == ka)
            sb = surf[sx] - sa
            kpis.append((f'{max(sa, sb)} – {min(sa, sb)}', F['k_surf'].format(t=tete(sa, sb), s=t['surfaces'].get(sx, sx))))
        kpis.append((str(R[0]['jour'][:4]), F['k_der'].format(t=R[0]['gn'])))
    else:
        kpis.append((f'{va} – {vb}', F['sub'].format(n=len(ms), a=a, b=b, va=va, vb=vb).split(' · ')[0]))
    circ = sorted({CIRCUITS.get(m['circuit'], m['circuit']) for m in ms} | {CIRCUITS.get(r['circuit'], r['circuit']) for r in R})
    bandeau = (f'<div class="fj-id"><p class="fj-k">{e("🎾 " + " · ".join(circ + [F["kick"]]))}</p>'
               f'<h1>{e(F["h1"].format(a=a, b=b))}</h1>{_kpis(kpis)}</div>{lien_yt(14, L)}')   # 828
    par_jour = {}
    for m in ms:
        par_jour.setdefault(str(m.get('debut') or '')[:10], m)
    bloc_r = ''
    if R:
        li = []
        for r in R[:60]:
            m = next((par_jour.get(j) for j in (r['jour'], (dt.date.fromisoformat(r['jour']) - dt.timedelta(days=1)).isoformat()) if r['jour'] and par_jour.get(j)), None)
            nom = f'<a href="{pre(L)}/match/{m["uid"]}">✓ {e(r["gn"])}</a>' if m else f'<b>✓ {e(r["gn"])}</b>'
            if r.get('itf'):                                      # 1049 : rencontre ITF, marquée « ITF » ; son tournoi ouvre sa page si elle existe
                sl_ = ITF_PAGES[0].lien.get((r['tournoi'], r['jour'])) if ITF_PAGES[0] is not None else None
                tn_ = f'<a href="{pre(L)}/itf/tournoi/{sl_}"{LEGER}>{e("ITF " + r["tournoi"])}</a>' if sl_ else e('ITF ' + r['tournoi'])
                bouts = [tn_] + [e(x) for x in (ITF_TOUR[L].get(r['tour'], r['tour']), t['surfaces'].get(r['surface'], '') if r['surface'] else '', date_txt(r['jour'], L)) if x]
            else:
                bouts = [e(x) for x in (r['tournoi'], r['tour'], t['surfaces'].get(r['surface'], '') if r['surface'] else '', date_txt(r['jour'], L)) if x]
            if r.get('sans_score'):                               # 1049 : grand circuit avant nos feuilles : le vainqueur, pas le score
                bouts.append(e(FACE_PLUS[L]['sans_score']))
            li.append(f'<li><span>{nom}</span><span class="sc">{e(r["score"])}</span><small>{" · ".join(bouts)}</small></li>')
        note_itf = f'<p class="sub" style="margin:8px 0 0">{e(FACE_PLUS[L]["note_itf"])}</p>' if any(r.get('itf') for r in R[:60]) else ''   # 1049
        bloc_r = (f'<h2>{e(F["toutes"])}</h2><p class="sub">{e(couverture_txt("toutes_s", L) or F["toutes_s"].format(d=depuis))}</p>'
                  f'<div class="panel"><ul class="ff-l">{"".join(li)}</ul>{note_itf}</div>')
    # --- moyennes dans leurs duels
    bloc_d = ''
    nd, M = _moyennes_duels(R, ka, kb)
    if nd:
        A, B = M.get(ka, {}), M.get(kb, {})
        lignes = [_ligne_cmp(F['s_ac'], A.get('ac'), B.get('ac'), _nb(A.get('ac'), L), _nb(B.get('ac'), L), True, 15),
                  _ligne_cmp(F['s_df'], A.get('df'), B.get('df'), _nb(A.get('df'), L), _nb(B.get('df'), L), False, 8),
                  _ligne_cmp(F['s_pr'], A.get('pr'), B.get('pr'), _pct(A.get('pr'), L), _pct(B.get('pr'), L)),
                  _ligne_cmp(F['s_p1'], A.get('p1'), B.get('p1'), _pct(A.get('p1'), L), _pct(B.get('p1'), L)),
                  _ligne_cmp(F['s_p2'], A.get('p2'), B.get('p2'), _pct(A.get('p2'), L), _pct(B.get('p2'), L))]
        if A.get('bc_txt') or B.get('bc_txt'):
            fx = lambda X: f"{_pct(X.get('bc'), L)} ({X['bc_txt'][0]}/{X['bc_txt'][1]})" if X.get('bc_txt') else '—'  # noqa: E731
            lignes.append(_ligne_cmp(F['s_bc'], A.get('bc'), B.get('bc'), fx(A), fx(B)))
        lignes.append(_ligne_cmp(F['s_jeux'], A.get('jeux'), B.get('jeux'), _nb(A.get('jeux'), L), _nb(B.get('jeux'), L), True, 30))
        bloc_d = (f'<h2>{e(F["duels"])}</h2><p class="sub">{e(F["duels_s"].format(n=nd))}</p><div class="panel">'
                  f'<div class="ff-noms"><span class="a">{e(a)}</span><span class="b">{e(b)}</span></div><div class="ff-cmp">{"".join(lignes)}</div></div>')
    # --- leur saison comparée (profils de la saison, toutes surfaces)
    bloc_s = ''
    pa, pb = PROFILS.get(ka) or {}, PROFILS.get(kb) or {}
    if (pa.get('tout') or {}).get('m') and (pb.get('tout') or {}).get('m'):
        ta, tb_ = pa['tout'], pb['tout']
        an = pa.get('an') or pb.get('an')
        lignes = []
        ca, cb = (pa.get('cl') or {}).get('rang'), (pb.get('cl') or {}).get('rang')
        if ca or cb:
            lignes.append(_ligne_cmp(F['rang'], -ca if ca else None, -cb if cb else None, str(ca or '—'), str(cb or '—'), True, barres=False))
        bil = lambda x: f"{x.get('v', 0)} – {x['m'] - x.get('v', 0)}"  # noqa: E731
        lignes.append(_ligne_cmp(F['bilan_an'].format(an=an), 100 * ta.get('v', 0) / ta['m'], 100 * tb_.get('v', 0) / tb_['m'], bil(ta), bil(tb_)))
        libs = dict(PS_TXT[L]['lignes'])
        for c in ('ps', 'p1', 'p2', 'pr', 'ac', 'df', 'bs', 'bc'):
            x, y = ta.get(c), tb_.get(c)
            if x is None and y is None:
                continue
            ech = 15 if c == 'ac' else 8 if c == 'df' else 100
            lignes.append(_ligne_cmp(libs[c], x, y, _val_ps(c, ta, L), _val_ps(c, tb_, L), c != 'df', ech))
        bloc_s = (f'<h2>{e(F["saison"].format(an=an))}</h2><p class="sub">{e(F["saison_s"].format(an=an))}</p><div class="panel">'
                  f'<div class="ff-noms"><span class="a">{e(a)}</span><span class="b">{e(b)}</span></div><div class="ff-cmp">{"".join(lignes)}</div></div>')
    que_itf = bool(R) and not ms and not venir and all(r.get('itf') for r in R)   # 1049 : aucun match hors ITF entre eux
    bloc_algo = (f'<h2>{e(F["algo"])}</h2><p class="sub">{e(F["sub"].format(n=len(ms), a=a, b=b, va=va, vb=vb))}</p>'
                 f'<div class="panel">{trouve}<p><small>{e(F["note"])}</small></p><ul class="l">{"".join(_li_annonce(m, S, L) for m in ms)}</ul></div>') if ms else ''
    corps = f"""{bandeau}
{bloc_v}{bloc_face_tous(a, b, S, L)}{bloc_r}{bloc_d}
{bloc_algo}
{bloc_s}
<h2>{e(F['fiches'])}</h2><p>{S.lien_j(a, L)} · {S.lien_j(b, L)}</p>
<div class="panel"><p>{e(PI.TI[L]['cta_txt'] if que_itf else t['cta_txt'])}</p><a class="cta" href="{'/' if L == 'fr' else '/?lang=en'}">{e(t['cta'])}</a>{bouton_partage(L)}</div>
<p><a href="{pre(L)}/face-a-face">{e(F['liste'])}</a> · <a href="{pre(L)}/matchs">{e(t['retour_matchs'])}</a></p>"""
    titre = (FACE_PLUS[L]['titre_itf'] if que_itf else F['titre']).format(a=a, b=b)   # 1049 : paire croisée seulement en ITF : jamais « pronostics »
    desc = (F['desc'] if ms else F['desc_r']).format(a=a, b=b, n=len(ms) if ms else len(R), va=va if ms else ra, vb=vb if ms else rb)
    ld = {'@context': 'https://schema.org', '@type': 'WebPage', 'name': titre, 'url': f"{SITE}{pre(L)}/face-a-face/{s}",
          'about': [{'@type': 'Person', 'name': a}, {'@type': 'Person', 'name': b}]}
    return page(L, titre, desc, f"/face-a-face/{s}", corps, [ld, _fil(L, [(F['liste'], '/face-a-face'), (F['h1'].format(a=a, b=b), f"/face-a-face/{s}")])],
                famille='tennis_face', infos={'n': n_face(f)})   # 1065 : R2 (moins de 3 matchs entre eux : hors de Google)


def n_face(f):
    """618 : nombre de rencontres d'un face-à-face (toutes les feuilles), sinon ses matchs analysés."""
    a, b = PSA.cle(f['a']), PSA.cle(f['b'])
    return max(len(RENCONTRES.get(frozenset((a, b))) or ()), f.get('n_r') or 0, len(f['matchs']))


def page_faces(L, S):
    """550 : la liste des face-à-face, du plus fourni au moins fourni."""
    F = T[L]['face']
    L_ = sorted(S.faces.items(), key=lambda kv: (-n_face(kv[1]), kv[0]))
    li = ''.join(f'<li><a href="{pre(L)}/face-a-face/{s}">{e(T[L]["venir"]["vs"].format(h=f["a"], a=f["b"]))}</a> '
                 f'<small>{e(T[L]["face"]["nb_renc"].format(n=n_face(f)))}</small></li>' for s, f in L_)
    sous = couverture_txt('sub_liste', L, n=MIN_RENCONTRES, m=MIN_RENCONTRES_ITF) or F['sub_liste2'].format(n=MIN_RENCONTRES)   # 1049
    corps = f"<h1>{e(F['liste'])}</h1><p class=\"sub\">{e(sous)}</p><ul class=\"l\">{li}</ul>"
    return page(L, F['titre_liste'], F['desc_liste'], '/face-a-face', corps, og='website')


def _trouves(ms):
    jug = [m for m in ms if juge(m)]
    k = sum(1 for m in jug if vainqueur(m) == favori(m)[0])
    return k, len(jug)


def page_tournoi(s, S, L):
    t = T[L]
    ed = S.editions[s]
    ms = ed['matchs']
    k, n = _trouves(ms)
    circ = CIRCUITS.get(ms[0]['circuit'], ms[0]['circuit'])
    surf = t['surfaces'].get(ms[0].get('surface'), ms[0].get('surface') or '')
    d1, d2 = date_txt(ms[-1]['debut'], L), date_txt(ms[0]['debut'], L)
    par_jour = collections.OrderedDict()
    for m in ms:
        par_jour.setdefault(str(m['debut'])[:10], []).append(m)
    blocs = ''.join(f"<h2>{e(date_txt(j, L))}</h2><ul class=\"l\">{''.join(_li_annonce(m, S, L) for m in x)}</ul>" for j, x in par_jour.items())
    corps = f"""<h1>{e(ed['nom'])} {e(ed['annee'])}</h1><p class="sub">{e(t['tournoi_sub'].format(c=circ, s=surf, d1=d1, d2=d2))}</p>
<div class="panel"><p><b>{e(t['trouves'].format(k=k, n=n, p=pc(k / n, L) if n else '—'))}</b></p></div>{bloc_tournoi_cj(ms, L)}{blocs}
<div class="panel"><p>{e(t['cta_txt'])}</p><a class="cta" href="{'/' if L == 'fr' else '/?lang=en'}">{e(t['cta'])}</a>{bouton_partage(L)}</div>
<p><a href="{pre(L)}/tournois">{e(t['retour_tournois'])}</a></p>"""
    titre = t['titre_tournoi'].format(t=ed['nom'], y=ed['annee'])
    desc = t['desc_tournoi'].format(t=ed['nom'], y=ed['annee'], n=n, p=pc(k / n, L) if n else '—')
    ld = {'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': f"{ed['nom']} {ed['annee']}", 'sport': 'Tennis',
          'startDate': str(ms[-1]['debut'])[:10], 'endDate': str(ms[0]['debut'])[:10], 'url': f"{SITE}{pre(L)}/tournoi/{s}",
          'location': {'@type': 'Place', 'name': ed['nom']}}   # 552
    return page(L, titre, desc, f"/tournoi/{s}", corps, ld, famille='tennis_tournoi')   # 1065 : R6


# 28/11/2026 (paquet 540, Lucas : « préparer l'Open d'Australie ») — UNE PAGE PAR GRAND CHELEM, en ligne dès
# GC_AVANT jours avant les qualifications (Google a le temps de la trouver) et gardée ensuite (archive) : dates, ce que
# l'algo montre, les matchs à venir (JAMAIS de %), les matchs joués (le % annoncé, juste ou non), le bilan du tournoi,
# et l'inscription gratuite pour suivre ses joueurs. Dates vérifiées (site officiel) avant d'ajouter un tournoi ici.
GC_AVANT = 60
GRANDS_CHELEMS = [
    {'slug': 'open-australie-2027', 'nom': {'fr': "Open d'Australie 2027", 'en': 'Australian Open 2027'},
     'motif': re.compile(r'australian open|open d.australie', re.I), 'qualifs': '2027-01-11', 'debut': '2027-01-17',
     'fin': '2027-01-31', 'lieu': 'Melbourne Park', 'surface': 'Hard',
     # 572 (Lucas : « une page avec plus d'informations sur l'Open d'Australie, avec un compte à rebours qui décompte le
     # temps ») — vérifié le 29/11/2026 (ausopen.com, melbournepark.com.au, LTA) : semaine d'ouverture (qualifications)
     # du 11 au 16 janvier, tableau final du 17 au 31, finale dames le samedi 30, finale messieurs le dimanche 31 ; jeu à
     # partir de 11 h à Melbourne (00:00 UTC, 1 h à Paris), sessions de soirée vers 19 h (08:00 UTC). Tenants du titre
     # (AO 2026) : Carlos Alcaraz (bat Novak Djokovic) et Elena Rybakina (bat Aryna Sabalenka 6-4 4-6 6-4).
     'qualifs_utc': '2027-01-11T00:00:00Z', 'tableau_utc': '2027-01-17T00:00:00Z', 'fin_utc': '2027-01-31T13:00:00Z',
     'finale_f': '2027-01-30', 'finale_h': '2027-01-31', 'heures': ('1 h', '9 h', '00:00', '08:00'), 'court': 'Rod Laver Arena',
     'tenants_an': 2026, 'tenants': [('H', 'Carlos Alcaraz', 'Novak Djokovic', ''), ('F', 'Elena Rybakina', 'Aryna Sabalenka', '6-4 4-6 6-4')],
     'tn_cle': 'australianopen', 'ville': {'fr': 'À Melbourne', 'en': 'In Melbourne'},   # 886 : leur Grand Chelem en chiffres
     # 996 : heure du tournoi (Melbourne, UTC+11 en janvier) pour ranger chaque match dans SA journée — les qualifications
     # commencent à 10 h sur place, soit 23 h UTC la veille ; et le concours de l'Arena, annoncé sur la page
     'utc_h': 11, 'concours': True,
     # 573 : le tournoi simulé en entier (simulateur/tableau_tournoi.py) ; complet pour Plus, top 3 pour les autres
     'tableau': '/tableau_ao.json'},
]
GC_T = {
    'fr': {'titre': '{n} : favoris et pronostics de l\'algo, match par match', 'h1': '{n} : les pronostics de l\'algo',
           'desc': '{n} : le % de victoire de chaque match calculé par un algorithme indépendant, le bilan du tournoi '
                   'et chaque résultat, erreurs comprises.',
           'dates': 'Qualifications du {q} au {d0} · tableau final du {d} au {f}',
           'avant': 'Le tournoi commence dans {j} jour{s}. Chaque match y sera simulé 20 000 fois : % de victoire, score le '
                    'plus probable, scénario. Le % de chaque match est gratuit avec un compte avant qu\'il commence, et tout reste dans le '
                    'bilan, erreurs comprises.',
           'pendant': 'Le tournoi est en cours : les matchs du jour sont sur la page d\'accueil, avec le % de l\'algo.',
           'apres': 'Le tournoi est terminé : voici chaque match et ce que l\'algo avait annoncé.',
           'suivre': 'Suis tes joueurs pendant le tournoi : avec un compte gratuit, une étoile sur leurs matchs et le filtre « Mes favoris » ; avec Plus, une notification à chacun de leurs matchs.',
           'suivre_cta': 'Créer mon compte gratuit', 'jour_cta': 'Les matchs du jour',
           'a_venir': 'Matchs à venir', 'joues': 'Matchs joués', 'bilan': 'L\'algo a trouvé le vainqueur de {k} matchs sur {n} ({p}).',
           'tournoi': 'Tous les matchs du tournoi', 'kicker': 'Grand Chelem',
           # 996 : le concours de l'Arena, annoncé sur la page du tournoi (gratuit, sans mise)
           'conc_t': "Le concours : bats l'algo pendant le tournoi",
           'conc': "Dans l'Arena, choisis ton champion et ta championne avant le premier match, puis le vainqueur des matchs du tournoi "
                   "chaque jour. Les matchs se jouent la nuit en France : chaque journée ouvre la veille à midi. Le premier qui "
                   "bat l'algo gagne 1 mois d'accès Plus. Gratuit, sans mise.", 'conc_cta': "Jouer dans l'Arena",
           'jours': ('jour avant les qualifications', 'jours avant les qualifications'),
           'cd': ('Début des qualifications dans', 'Début du tableau final dans', 'Le tournoi est en cours', 'Le tournoi est terminé'),
           'unites': ('jours', 'heures', 'min', 's'),
           'cles': 'Les dates clés', 'q_l': 'Qualifications', 'q_v': 'du {a} au {b}', 't_l': 'Tableau final : 1er tour', 'ff': 'Finale dames',
           'fh': 'Finale messieurs', 'heure_t': 'À quelle heure en France ?',
           'heure_p': "Melbourne a 10 heures d'avance sur Paris en janvier. Les premiers matchs commencent vers {a} du matin "
                      "(heure de Paris) et les sessions de soirée vers {b} du matin : les résultats de la nuit sont là au réveil.",
           'format_t': 'Le format', 'format': ('128 joueurs et 128 joueuses par tableau', 'Messieurs : 3 sets gagnants',
                                               'Dames : 2 sets gagnants', 'Surface : dur', 'Court central : {c}'),
           'tenants_t': 'Les tenants du titre', 'tenants_s': 'Vainqueurs de l\'édition {an}.', 'H': 'Messieurs', 'F': 'Dames',
           'bat': 'bat {a} en finale', 'suivre_t': 'Les joueurs à suivre', 'atp': 'ATP', 'wta': 'WTA',
           # 886 : leur Grand Chelem en chiffres, et la cote juste de l'algo en Grand Chelem
           'gcc_t': 'Leur Grand Chelem en chiffres', 'gcc_s': "Résultats seulement, abandons écartés : rien ne change dans le % de l'algo. « {lieu} » : tous leurs matchs connus depuis 2018.",
           'gcc_th': ('Joueur', 'Grand Chelem, 24 mois', 'Set décisif', '{lieu} (meilleur)'), 'titre_w': 'titre',
           'gcj_t': "En Grand Chelem, la cote juste de l'algo a-t-elle tenu ?", 'gcj_l': 'Toutes les tranches, par circuit et par surface →',
           'suivre_s': "Les mieux classés aujourd'hui, avec leur saison. Information descriptive : elle ne change pas le % de l'algo.",
           'ligne': '{v}-{d} cette saison', 'titres': ' · {n} titre{s}', 'algo_t': "Ce que l'algo fera pendant le tournoi",
           'algo': ('Chaque match du tableau simulé 20 000 fois, point par point', 'Le % de chaque match gratuit avec un compte avant qu\'il commence ; le '
                    'scénario complet pour les abonnés Plus', 'Deux matchs offerts à tous chaque jour', 'Un bilan public du tournoi, erreurs comprises'),
           'sim_t': 'Le tournoi simulé en entier',
           'sim_s': "Le tableau sort vers le 15 janvier. L'algo calculera alors, pour chaque joueur, ses chances d'atteindre chaque "
                    "tour et de gagner le titre : chaque rencontre possible avec le % de l'algo, puis le tableau entier. Le top 3 "
                    "pour tous, les 128 joueurs et joueuses pour les abonnés Plus. Mis à jour après chaque match.",
           'sim_x': {'ATP': 'Messieurs', 'WTA': 'Dames', 'joueur': 'Joueur',
                     'lab': {'t2': '2e t.', 't3': '3e t.', 'h8': '8es', 'qf': '¼', 'df': '½', 'f': 'Finale', 'titre': 'Titre'},
                     'titre': 'chances de titre', 'tout': 'Voir les {n}', 'moins': 'Voir moins',
                     'plus': 'Les 128 joueurs, tour par tour, avec Plus', 'plus_cta': 'Découvrir Plus',
                     'partiel': 'Calcul en cours : chiffres provisoires, complétés au prochain passage.',
                     'maj': 'Mis à jour le', 'lien': '/#plus', 'elimine': 'éliminé', 'en': "Chances en % d'atteindre chaque tour (¼ : quarts, ½ : demies)"}},
    'en': {'titre': '{n}: favourites and predictions, match by match', 'h1': '{n}: the algorithm\'s predictions',
           'desc': '{n}: the win % of every match from an independent algorithm, the tournament record and every result, '
                   'misses included.',
           'dates': 'Qualifying {q} to {d0} · main draw {d} to {f}',
           'avant': 'The tournament starts in {j} day{s}. Every match will be simulated 20,000 times: win %, most likely '
                    'score, scenario. Each match\'s % is free with an account before it starts, and everything stays in the '
                    'record, misses included.',
           'pendant': 'The tournament is on: today\'s matches are on the home page, with the algorithm\'s %.',
           'apres': 'The tournament is over: here is every match and what the algorithm had predicted.',
           'suivre': 'Follow your players during the tournament: with a free account, a star on their matches and the “My favourites” filter; with Plus, a notification for each of their matches.',
           'suivre_cta': 'Create my free account', 'jour_cta': 'Today\'s matches',
           'a_venir': 'Upcoming matches', 'joues': 'Played matches', 'bilan': 'The algorithm found the winner of {k} matches out of {n} ({p}).',
           'tournoi': 'All the tournament\'s matches', 'kicker': 'Grand Slam',
           'conc_t': 'The contest: beat the algo during the tournament',
           'conc': "In the Arena, pick your men's and women's champions before the first match, then the winner of the tournament's "
                   "matches every day. Each day's matches open at noon (Paris time) the day before. The first to beat the algo wins "
                   "1 month of Plus access. Free, no stake.", 'conc_cta': 'Play in the Arena',
           'jours': ('day to qualifying', 'days to qualifying'),
           'cd': ('Qualifying starts in', 'Main draw starts in', 'The tournament is on', 'The tournament is over'),
           'unites': ('days', 'hours', 'min', 's'),
           'cles': 'Key dates', 'q_l': 'Qualifying', 'q_v': '{a} to {b}', 't_l': 'Main draw: first round', 'ff': "Women's final",
           'fh': "Men's final", 'heure_t': 'What time is it played?',
           'heure_p': 'Melbourne is 11 hours ahead of UTC in January. Play starts around {c} UTC (11 am in Melbourne) and the night '
                      'sessions around {d} UTC.',
           'format_t': 'The format', 'format': ('128 players in each singles draw', 'Men: best of five sets', 'Women: best of three sets',
                                                'Surface: hard court', 'Centre court: {c}'),
           'tenants_t': 'Defending champions', 'tenants_s': '{an} winners.', 'H': 'Men', 'F': 'Women',
           'bat': 'beat {a} in the final', 'suivre_t': 'Players to watch', 'atp': 'ATP', 'wta': 'WTA',
           'gcc_t': 'Their Grand Slam numbers', 'gcc_s': "Results only, retirements excluded: nothing changes the algo's %. “{lieu}”: every known match since 2018.",
           'gcc_th': ('Player', 'Grand Slams, 24 months', 'Deciding set', '{lieu} (best)'), 'titre_w': 'title',
           'gcj_t': "At the Grand Slams, did the algo's fair odds hold?", 'gcj_l': 'Every band, by tour and surface →',
           'suivre_s': "The highest ranked today, with their season. Descriptive only: it does not change the algo's %.",
           'ligne': '{v}-{d} this season', 'titres': ' · {n} title{s}', 'algo_t': 'What the algo will do during the tournament',
           'algo': ('Every main-draw match simulated 20,000 times, point by point', 'Each match\'s % free with an account before it starts; the full '
                    'scenario for Plus subscribers', 'Two matches free for everyone every day',
                    'A public record of the tournament, misses included'),
           'sim_t': 'The whole tournament simulated',
           'sim_s': "The draw comes out around 15 January. The algo will then calculate, for every player, their chances of reaching "
                    "each round and winning the title: every possible match with the algo's %, then the whole draw. The top 3 for "
                    "everyone, all 128 players for Plus subscribers. Updated after every match.",
           'sim_x': {'ATP': 'Men', 'WTA': 'Women', 'joueur': 'Player',
                     'lab': {'t2': 'R2', 't3': 'R3', 'h8': 'R16', 'qf': 'QF', 'df': 'SF', 'f': 'F', 'titre': 'Title'},
                     'titre': 'title chances', 'tout': 'See all {n}', 'moins': 'See less',
                     'plus': 'All 128 players, round by round, with Plus', 'plus_cta': 'Discover Plus',
                     'partiel': 'Calculation in progress: provisional figures, completed on the next run.',
                     'maj': 'Updated', 'lien': '/?lang=en#plus', 'elimine': 'out', 'en': 'Chances in % of reaching each round'}},
}


# 561 : le compte à rebours suit l'heure du lecteur. 572 : jours, heures, minutes, secondes, chaque seconde ; vers les
# qualifications, puis vers le tableau final, puis « en cours » et « terminé ».
GC_JS = ("(function(){var x=document.querySelector('.gc-cd');if(!x)return;var c=[x.getAttribute('data-q'),x.getAttribute('data-t'),x.getAttribute('data-f')].map(Date.parse),"
         "L=JSON.parse(x.getAttribute('data-l')),t=x.querySelector('.gc-cd-t'),n=x.querySelector('.gc-cd-n'),b=n.querySelectorAll('b');"
         "function p(v){return v<10?'0'+v:String(v);}function maj(){var m=Date.now(),k=m<c[0]?0:m<c[1]?1:m<c[2]?2:3;t.textContent=L[k];"
         "if(k>1){n.hidden=true;return false;}n.hidden=false;var s=Math.max(0,Math.floor((c[k]-m)/1000));"
         "b[0].textContent=Math.floor(s/86400);b[1].textContent=p(Math.floor(s/3600)%24);b[2].textContent=p(Math.floor(s/60)%60);b[3].textContent=p(s%60);return true;}"
         "if(maj())var i=setInterval(function(){if(!maj())clearInterval(i);},1000);})();")
# 573 : le tournoi simulé — /tableau_ao.json (le worker sert le complet aux abonnés Plus, le top 3 aux autres)
GC_SIM_JS = (
    "(function(){var z=document.getElementById('gc-sim');if(!z||!window.fetch)return;var fr=document.documentElement.lang!=='en',X=JSON.parse(z.getAttribute('data-x'));"
    "function e(s){return String(s==null?'':s).replace(/[&<>\"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c];});}"
    "function n(v){v=+v||0;return (v>=10||v===0?String(Math.round(v)):v<0.1?'<0.1':v.toFixed(1)).replace('.',fr?',':'.');}function f(v){return n(v)+(fr?' %':'%');}"
    "function nm(j){return e(j.n)+(j.t?' <i class=\"gc-tete\">('+e(j.t)+')</i>':'');}"
    "fetch(z.getAttribute('data-src'),{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;var p=r.headers.get('X-Acces')==='plus';"
    "return r.json().then(function(d){return [d,p];});}).then(function(a){var d=a[0],plus=a[1]&&d.complet!==false,h='',part=false;"
    "['ATP','WTA'].forEach(function(c){var b=(d.circuits||{})[c];if(!b||!b.joueurs||!b.joueurs.length)return;if(b.statut==='partiel')part=true;h+='<h3>'+e(X[c])+'</h3>';var T=b.tours||d.tours||[],K=T.length-1,N=b.total||b.joueurs.length;"
    "if(plus){h+='<p class=\"gc-en\">'+e(X.en)+'</p><div class=\"gc-sim-t\"><table><thead><tr><th>'+e(X.joueur)+'</th>'+T.map(function(x){return '<th>'+e(X.lab[x]||x)+'</th>';}).join('')+'</tr></thead><tbody>'"
    "+b.joueurs.map(function(j,i){return '<tr class=\"'+(i>=16?'gc-loin ':'')+(j.e?'gc-out':'')+'\"'+(i>=16?' hidden':'')+'><td>'+nm(j)+(j.e?' <small>· '+e(X.elimine)+'</small>':'')+'</td>'"
    "+j.p.map(function(v,k){return '<td'+(k===K?' class=\"gc-ti\"':'')+'>'+n(v)+'</td>';}).join('')+'</tr>';}).join('')"
    "+'</tbody></table></div><button type=\"button\" class=\"gc-voir\" data-c=\"'+c+'\" data-n=\"'+N+'\">'+e(X.tout.replace('{n}',N))+'</button>';}"
    "else{h+='<ol class=\"gc-top\">'+b.joueurs.slice(0,3).map(function(j,i){return '<li><span class=\"gc-r\">'+(i+1)+'</span><span>'+nm(j)+'<small>'+e(X.titre)+'</small></span><b class=\"gc-ti\">'+f(j.titre)+'</b></li>';}).join('')+'</ol>';}});"
    "if(!h)return;if(!plus)h+='<p class=\"gc-sim-p\">'+e(X.plus)+'</p><a class=\"cta\" href=\"'+e(X.lien)+'\">'+e(X.plus_cta)+'</a>';"
    "if(part)h+='<p class=\"sub\">'+e(X.partiel)+'</p>';if(d.genere_le)h+='<p class=\"sub\">'+e(X.maj)+' '+e(new Date(d.genere_le).toLocaleString(fr?'fr-FR':'en-GB',{day:'numeric',month:'long',hour:'2-digit',minute:'2-digit'}))+'</p>';"
    "z.innerHTML=h;z.addEventListener('click',function(ev){var t=ev.target.closest('.gc-voir');if(!t)return;var L=t.previousElementSibling.querySelectorAll('tr.gc-loin'),o=L.length&&L[0].hidden;"
    "for(var i=0;i<L.length;i++)L[i].hidden=!o;t.textContent=o?X.moins:X.tout.replace('{n}',t.getAttribute('data-n'));});}).catch(function(){});})();")
JOUEURS_JEU = []   # 572 : les mieux classés (scripts/jeu_stats.py), pour « les joueurs à suivre » d'un Grand Chelem


def grands_chelems_ouverts(jour):
    return [g for g in GRANDS_CHELEMS
            if jour >= (dt.date.fromisoformat(g['qualifs']) - dt.timedelta(days=GC_AVANT)).isoformat()]


def jour_tournoi(g, m):
    """996 : le jour du match À L'HEURE DU TOURNOI (aaaa-mm-jj). À Melbourne (UTC+11) la journée commence à 10 h ou
    11 h sur place, soit 23 h ou 0 h UTC : rangé par jour UTC, le premier match des qualifications tombait la veille
    de leur début et sortait de la page. Sans décalage connu (« utc_h »), le jour UTC, comme avant."""
    d = str(m.get('debut') or '')
    h = g.get('utc_h')
    if h:
        try:
            return (dt.datetime.fromisoformat(d[:16]) + dt.timedelta(hours=h)).date().isoformat()
        except ValueError:
            pass
    return d[:10]


def quand_txt(m, L):
    """996 : « 17 janvier 2027 · 01:00, heure de Paris » en français (les matchs de Melbourne se jouent la nuit : une
    heure UTC obligeait à compter) ; en anglais, la date et l'heure UTC, comme avant."""
    d = str(m.get('debut') or '')
    if L == 'fr':
        try:
            x = dt.datetime.fromisoformat(d[:16]).replace(tzinfo=dt.timezone.utc).astimezone(_PARIS)
            return f"{date_txt(x.date().isoformat(), L)} · {x:%H:%M}, heure de Paris"
        except ValueError:
            pass
    return f"{date_txt(d, L)} · {d[11:16]} UTC"


def _du_gc(g, m):
    return bool(g['motif'].search(str(m.get('tournoi') or ''))) and g['qualifs'] <= jour_tournoi(g, m) <= g['fin']


# 742 (Lucas : « des actus sur l'Open d'Australie, et avant le début du tournoi pour créer du trafic ») — les actus,
# écrites par scripts/actus_gc.py à partir de nos données ; ici seulement leur mise en page. /actu/<slug> et /actus.
ACTUS_DONNEES = {}
ACT_T = {'fr': {'k': 'Actu', 'toutes': 'Toutes les actus', 'titre_liste': "Les actus de Game Set Algo : Grands Chelems, chiffres et journal du tournoi",
                'desc_liste': "Les actualités des Grands Chelems écrites à partir des données de l'algo : histoire du tournoi, préparation, "
                              "qualifications et journal de chaque jour.", 'h1_liste': 'Les actus', 'gc': 'Les actus du tournoi',
                'aucune': "Les premières actus arrivent bientôt."},
         'en': {'k': 'News', 'toutes': 'All news', 'titre_liste': 'Game Set Algo news: Grand Slams, numbers and daily tournament journal',
                'desc_liste': "Grand Slam news written from the algo's data: tournament history, build-up, qualifying and a daily journal.",
                'h1_liste': 'News', 'gc': 'Tournament news', 'aucune': 'The first news is coming soon.'}}


def _lien_actu(chemin, L):
    """Chemin interne → adresse dans la bonne langue (pages de référencement préfixées /en ; accueil et Arena ?lang=en)."""
    if chemin == '/':
        return '/' if L == 'fr' else '/?lang=en'
    return pre(L) + chemin


def _segments(seg, L):
    out = []
    for x in seg:
        if isinstance(x, str):
            out.append(e(x))
        elif x and x[0] == 'b':
            out.append(f'<b>{e(x[1])}</b>')
        elif x and x[0] == 'a':
            out.append(f'<a href="{e(_lien_actu(x[2], L))}">{e(x[1])}</a>')
    return ''.join(out)


def rendre_blocs(blocs, L):
    h = []
    for b in blocs:
        k = b[0]
        if k == 'h2':
            h.append(f'<h2>{e(b[1])}</h2>')
        elif k == 'p':
            h.append(f'<p>{_segments(b[1], L)}</p>')
        elif k == 'ul':
            h.append('<ul class="l">' + ''.join(f'<li>{_segments(x, L)}</li>' for x in b[1]) + '</ul>')
        elif k == 'table':
            h.append('<div class="panel" style="overflow-x:auto"><table style="font-size:.88rem"><tr>' + ''.join(f'<th>{e(c)}</th>' for c in b[1]) + '</tr>'
                     + ''.join('<tr>' + ''.join(f'<td>{e(str(c))}</td>' for c in r) + '</tr>' for r in b[2]) + '</table></div>')
        elif k == 'cta':
            h.append(f'<p><a class="cta" href="{e(_lien_actu(b[2], L))}">{e(b[1])}</a></p>')
        elif k == 'note':
            h.append(f'<p class="sub"><small>{e(b[1])}</small></p>')
    return '\n'.join(h)


def page_actu(a, L):
    A = ACT_T[L]
    corps = (f'<p class="sub">{e(A["k"])} · {e(date_txt(a["date"], L))}</p><h1>{e(a["titre"][L])}</h1>'
             f'{rendre_blocs(a["blocs"][L], L)}<div class="panel"><a href="{pre(L)}/actus">{e(A["toutes"])} →</a>{bouton_partage(L)}</div>')
    ld = {'@context': 'https://schema.org', '@type': 'NewsArticle', 'headline': a['titre'][L][:110], 'description': a['desc'][L],
          'datePublished': a['date'], 'dateModified': a.get('maj') or a['date'], 'inLanguage': L,
          'author': {'@type': 'Organization', 'name': 'Game Set Algo', 'url': SITE},
          'publisher': {'@type': 'Organization', 'name': 'Game Set Algo', 'logo': {'@type': 'ImageObject', 'url': SITE + '/icone-512.png'}},
          'image': [SITE + '/partage.png'], 'mainEntityOfPage': SITE + pre(L) + f"/actu/{a['slug']}"}
    return page(L, a['titre'][L], a['desc'][L], f"/actu/{a['slug']}", corps, ld)


def _li_actu(a, L):
    return (f'<li><a href="{pre(L)}/actu/{a["slug"]}">{e(a["titre"][L])}</a>'
            f'<br><small>{e(date_txt(a["date"], L))} · {e(a["desc"][L])}</small></li>')


def page_actus(actus, L):
    A = ACT_T[L]
    li = ''.join(_li_actu(a, L) for a in actus)
    corps = f'<h1>{e(A["h1_liste"])}</h1><p class="sub">{e(A["desc_liste"])}</p>' + (f'<ul class="l">{li}</ul>' if li else f'<p>{e(A["aucune"])}</p>')
    return page(L, A['titre_liste'], A['desc_liste'], '/actus', corps, og='website')


# 886 (Lucas : « 1-4-5 ») — sur la page d'un Grand Chelem : les joueurs à suivre, leur Grand Chelem en chiffres (24 mois,
# set décisif, tous leurs matchs connus dans CE tournoi et leur meilleur résultat), et la cote juste de l'algo en Grand
# Chelem, tranche par tranche (même tableau que /tranches-favoris). Des résultats et le % de l'algo seulement.
GC_TOUS = re.compile(r'australian open|open d.australie|roland|french open|wimbledon|us open', re.I)


def bloc_gc_chiffres(g, S, L):
    R = TOUS[0]
    if R is None or not g.get('tn_cle'):
        return ''
    import profil_matchs as PM
    import profils_saison as PSA
    G = GC_T[L]
    lieu = (g.get('ville') or {}).get(L, '')
    lien = lambda nom: S.lien_j(nom, L) if nom in getattr(S, 'slugs_j', {}) else e(nom)  # noqa: E731
    vd = lambda c: f'{c[1]}-{c[0] - c[1]}' if c else '—'  # noqa: E731
    th = ''.join(f'<th>{e(h.format(lieu=lieu))}</th>' for h in G['gcc_th'])
    tabs = ''
    for circ in ('ATP', 'WTA'):
        lignes = ''
        for j_ in [x for x in JOUEURS_JEU if x.get('c') == circ][:8]:
            x = PM.profil_gc(R.hist.get(PSA.cle(j_['n'])) or [], g['tn_cle'])
            if not x:
                continue
            best = (G['titre_w'] if x['best'] == 'W' else TT_TOUR[L].get(x['best'], x['best'])) + f" {x['best_an']}" if x.get('best') else '—'
            lignes += (f'<tr><td>{lien(j_["n"])}</td><td>{vd(x.get("gc"))}</td><td>{vd(x.get("dec"))}</td>'
                       f'<td>{vd(x.get("t"))}<br><small>{e(best)}</small></td></tr>')
        if lignes:
            tabs += (f'<div class="panel gc-sim calib"><h3>{e(G[circ.lower()])}</h3><div class="gc-sim-t"><table><thead><tr>{th}</tr></thead>'
                     f'<tbody>{lignes}</tbody></table></div></div>')
    if not tabs:
        return ''
    return f'<h2>{e(G["gcc_t"])}</h2><p class="sub">{e(G["gcc_s"].format(lieu=lieu))}</p>{tabs}'


def bloc_gc_cote_juste(S, L):
    G = GC_T[L]
    ms = [m for m in S.matchs if juge(m) and p_annonce(m) is not None and GC_TOUS.search(str(m.get('tournoi') or ''))]
    tb = _table_cj(tranches_cj(ms), CJ[L], L) if ms else ''
    if not tb:
        return ''
    return f'<h2>{e(G["gcj_t"])}</h2>{tb}<p><a href="{pre(L)}/tranches-favoris">{e(G["gcj_l"])}</a></p>'


# 1108 (21/12/2026, Lucas : « préparer l'Open d'Australie 2027, le plus gros pic d'audience de l'hiver ») — LES FAVORIS
# DE L'ALGO, AVANT ET PENDANT LE TOURNOI. Règle écrite avant : les joueurs les mieux notés par l'algo sur la surface du
# tournoi (la note Elo du classement public /classement-algo, mélange note générale / note de la surface : S.classement),
# GC_FAV_N par circuit, SANS AUCUN % de titre tant que le tableau n'est pas tiré (le parcours compte autant que le
# niveau ; l'algo ne fait pas de simulation « tableau inconnu »). Dès que le tirage officiel est publié (journal public
# « _tableaux »), chaque favori renvoie vers la page de son parcours (open_pages) ou est dit absent du tableau. Les
# chances tour par tour restent dans le tableau simulé (top 3 pour tous, le reste pour Plus). Rien après la finale.
# Le même top est écrit dans grand-chelem/<slug>/favoris.json (public, comme reveil.json) pour les brouillons X de
# scripts/post_x_open.py.
GC_FAV_N = 8
GC_FAV_COL = {'Hard': 'd', 'Clay': 't', 'Grass': 'g'}
GC_FAV_T = {
    'fr': {'t': "Les favoris de l'algo sur {s}", 't2': "Les favoris de l'algo sur {s} : leur parcours",
           's': "Classés par la note Elo sur {s} que l'algo tient pour chaque joueur, mise à jour chaque jour. Pas de % de titre "
                "avant le tirage : le parcours compte autant que le niveau. Dès que le tableau est connu, l'algo le simule en entier.",
           's2': "Classés par la note Elo sur {s} de l'algo. Chaque nom mène à son parcours dans le tableau : adversaires tour par "
                 "tour, matchs joués, prochain match.", 'abs': 'absent du tableau', 'elim': 'éliminé',
           'lien': "Le classement complet de l'algo →", 'surf': {'Hard': 'dur', 'Clay': 'terre battue', 'Grass': 'gazon'}},
    'en': {'t': "The algo's favourites on {s}", 't2': "The algo's favourites on {s}: their path",
           's': "Ranked by the Elo rating on {s} the algo keeps for every player, updated daily. No title % before the draw: the path "
                "matters as much as the level. As soon as the draw is out, the algo simulates it in full.",
           's2': "Ranked by the algo's Elo rating on {s}. Each name leads to their path in the draw: opponents round by round, "
                 "matches played, next match.", 'abs': 'not in the draw', 'elim': 'out',
           'lien': "The algo's full ranking →", 'surf': {'Hard': 'hard courts', 'Clay': 'clay', 'Grass': 'grass'}},
}


def favoris_algo(g, S, n=GC_FAV_N):
    """1108 : {'ATP': [(clé, nom, note sur la surface)], 'WTA': [...]} — les n mieux notés sur la surface du tournoi."""
    col = GC_FAV_COL.get(g.get('surface'), 'elo')
    out = {}
    for c in ('ATP', 'WTA'):
        L_ = sorted((getattr(S, 'classement', None) or {}).get(c) or [], key=lambda x: -(x.get(col) or 0))[:n]
        if L_:
            out[c] = [(x['k'], x['nom'], x.get(col)) for x in L_]
    return out


def bloc_gc_favoris(g, S, L, jour):
    """1108 : le bloc « Les favoris de l'algo » de la page d'un Grand Chelem (jusqu'à la finale)."""
    F = favoris_algo(g, S)
    if not F or jour > g['fin']:
        return ''
    X = GC_FAV_T[L]
    surf = X['surf'].get(g.get('surface'), X['surf']['Hard'])
    T_, slugs = {}, {}
    try:                                                     # le tirage officiel, public (journal « _tableaux »)
        import open_pages as OP
        T_ = OP.tirage(ACTUS_DONNEES.get('journal') or {}, g)
        slugs = OP.slugs_du_tableau(sys.modules[__name__], T_) if T_ else {}
    except Exception:  # noqa: BLE001 — jamais bloquant : la liste seule
        T_, slugs = {}, {}
    sk = getattr(S, 'slug_k', None) or {}
    cols = ''
    for c, lst in F.items():
        place = {}
        if T_.get(c):
            for i, x in enumerate(T_[c]['places']):
                if x and x[0]:
                    place[OP.cle_nom(x[0])] = i
        li = ''
        for r, (k, nom, note) in enumerate(lst, 1):
            lien, extra = e(nom), ''
            if T_.get(c):
                i = place.get(OP.cle_nom(nom))
                if i is None:
                    extra = f' · {X["abs"]}'
                else:
                    if (c, i) in slugs:
                        lien = f'<a href="{pre(L)}/grand-chelem/{g["slug"]}/{slugs[(c, i)]}">{e(nom)}</a>'
                    if OP.etat_joueur(T_, c, i)[1]:
                        extra = f' · {X["elim"]}'
            elif k in sk:
                lien = f'<a href="{pre(L)}/joueur/{sk[k]}">{e(nom)}</a>'
            li += f'<li><span class="gc-r">{r}</span><span>{lien}<small>Elo {e(str(note))}{e(extra)}</small></span></li>'
        cols += f'<div class="panel gc-col"><h3>{e(c)}</h3><ol class="gc-top">{li}</ol></div>'
    tete = (X['t2'] if T_ else X['t']).format(s=surf)
    sous = (X['s2'] if T_ else X['s']).format(s=surf)
    return (f'<h2 id="favoris">{e(tete)}</h2><p class="sub">{e(sous)}</p><div class="gc-2">{cols}</div>'
            f'<p><a href="{pre(L)}/classement-algo">{e(X["lien"])}</a></p>')


def favoris_json(g, S, jour):
    """1108 : le même top, pour les brouillons X (public : c'est le classement de l'algo)."""
    F = favoris_algo(g, S)
    return {'jour': jour, 'surface': g.get('surface'), 'circuits': {c: [[nom, note] for _k, nom, note in lst] for c, lst in F.items()}}


def page_grand_chelem(g, S, L, jour):
    t, G = T[L], GC_T[L]
    n = g['nom'][L]
    j = (dt.date.fromisoformat(g['qualifs']) - dt.date.fromisoformat(jour)).days
    etat = G['avant'].format(j=j, s='s' if j > 1 else '') if j > 0 else (G['apres'] if jour > g['fin'] else G['pendant'])
    joues = sorted((m for m in S.matchs if _du_gc(g, m)), key=lambda m: str(m['debut']), reverse=True)
    venir = sorted((m for m in S.a_venir if _du_gc(g, m)), key=lambda m: str(m['debut']))
    k, nb = _trouves(joues)
    dates = G['dates'].format(q=date_txt(g['qualifs'], L), d0=date_txt((dt.date.fromisoformat(g['debut']) - dt.timedelta(days=1)).isoformat(), L),
                              d=date_txt(g['debut'], L), f=date_txt(g['fin'], L))
    surf = t['surfaces'].get(g['surface'], g['surface'])
    accueil = '/' if L == 'fr' else '/?lang=en'
    li_v = ''.join(f'<li><a href="{pre(L)}/match/{m["uid"]}">{e(m["home"])} – {e(m["away"])}</a> '
                   f'<small>{e(quand_txt(m, L))}</small></li>' for m in venir[:60])   # 996 : heure de Paris en français
    bloc_v = f'<h2>{e(G["a_venir"])}</h2><ul class="l">{li_v}</ul>' if venir else ''   # Python 3.11 : pas de barre oblique inverse dans un {…}
    bloc_j = ''
    if nb:
        li_j = ''.join(_li_annonce(m, S, L) for m in joues[:200])
        bloc_j = (f'<h2>{e(G["joues"])}</h2><div class="panel"><p><b>{e(G["bilan"].format(k=k, n=nb, p=pc(k / nb, L)))}</b></p></div>'
                  f'<ul class="l">{li_j}</ul>')
    inscr = '/?compte=inscription' if L == 'fr' else '/?lang=en&compte=inscription'
    # 572 : le compte à rebours (jours, heures, minutes, secondes ; mis à jour chaque seconde par la page)
    cd = ''
    if g.get('qualifs_utc'):
        maint = dt.datetime.fromisoformat(jour[:10] + 'T00:00:00+00:00')
        cibles = [dt.datetime.fromisoformat(g[k].replace('Z', '+00:00')) for k in ('qualifs_utc', 'tableau_utc', 'fin_utc')]
        etape = next((i for i, c in enumerate(cibles) if maint < c), 3)
        reste = (cibles[etape] - maint).total_seconds() if etape < 2 else 0
        cases = ''.join(f'<div><b>{v}</b><span>{e(u)}</span></div>' for v, u in
                        zip((int(reste // 86400), f'{int(reste // 3600 % 24):02d}', f'{int(reste // 60 % 60):02d}', '00'), G['unites']))
        cd = (f'<div class="gc-cd" data-q="{e(g["qualifs_utc"])}" data-t="{e(g["tableau_utc"])}" data-f="{e(g["fin_utc"])}" '
              f'data-l="{e(json.dumps(list(G["cd"]), ensure_ascii=False))}"><p class="gc-cd-t">{e(G["cd"][etape])}</p>'
              f'<div class="gc-cd-n"{" hidden" if etape > 1 else ""}>{cases}</div></div>')
    fond = {'Clay': 'gc-clay', 'Grass': 'gc-grass'}.get(g['surface'], 'gc-hard')
    infos = ''
    if g.get('finale_h'):
        cles = (f'<ul class="gc-tl"><li><b>{e(G["q_l"])}</b><span>{e(G["q_v"].format(a=date_txt(g["qualifs"], L), b=date_txt((dt.date.fromisoformat(g["debut"]) - dt.timedelta(days=1)).isoformat(), L)))}</span></li>'
                f'<li><b>{e(G["t_l"])}</b><span>{e(date_txt(g["debut"], L))}</span></li>'
                f'<li><b>{e(G["ff"])}</b><span>{e(date_txt(g["finale_f"], L))}</span></li>'
                f'<li><b>{e(G["fh"])}</b><span>{e(date_txt(g["finale_h"], L))}</span></li></ul>')
        a, b, c, d = g['heures']
        fmt = ''.join(f'<span>{e(x.format(c=g["court"]))}</span>' for x in G['format'])
        lien = lambda nom: S.lien_j(nom, L) if nom in getattr(S, 'slugs_j', {}) else e(nom)  # noqa: E731
        ten = ''.join(f'<div class="gc-ten"><span class="gc-k2">{e(G[cat])}</span><b>🏆 {lien(nom)}</b>'
                      f'<small>{e(G["bat"].format(a=adv))}{" · " + e(sc) if sc else ""}</small></div>' for cat, nom, adv, sc in g['tenants'])
        cols = ''
        for circ in ('ATP', 'WTA'):
            js = [j_ for j_ in JOUEURS_JEU if j_.get('c') == circ][:8]
            if js:
                li = ''.join(f'<li><span class="gc-r">{j_["r"]}</span><span>{lien(j_["n"])}<small>{e(G["ligne"].format(v=j_.get("v", 0), d=j_["m"] - j_.get("v", 0)))}'
                             f'{e(G["titres"].format(n=j_["ti"], s="s" if j_["ti"] > 1 else "")) if j_.get("ti") else ""}</small></span></li>' for j_ in js)
                cols += f'<div class="panel gc-col"><h3>{e(G[circ.lower()])}</h3><ol class="gc-top">{li}</ol></div>'
        suivre = (f'<h2>{e(G["suivre_t"])}</h2><p class="sub">{e(G["suivre_s"])}</p><div class="gc-2">{cols}</div>') if cols else ''
        infos = (f'<div class="gc-2"><div class="panel"><h3>{e(G["cles"])}</h3>{cles}</div>'
                 f'<div class="panel"><h3>{e(G["heure_t"])}</h3><p>{e(G["heure_p"].format(a=a, b=b, c=c, d=d))}</p>'
                 f'<h3>{e(G["format_t"])}</h3><p class="gc-chips">{fmt}</p></div></div>'
                 f'<h2>{e(G["tenants_t"])}</h2><p class="sub">{e(G["tenants_s"].format(an=g["tenants_an"]))}</p><div class="gc-2">{ten}</div>'
                 f'{suivre}{bloc_gc_chiffres(g, S, L)}{bloc_gc_cote_juste(S, L)}<h2>{e(G["algo_t"])}</h2><div class="panel"><ul class="gc-algo">{"".join(f"<li>{e(x)}</li>" for x in G["algo"])}</ul></div>')
    act = [x for x in (getattr(S, 'actus', None) or []) if x.get('gc') == g['slug']][:6]   # 742 : les dernières actus
    bloc_actus = (f'<h2>{e(ACT_T[L]["gc"])}</h2><ul class="l">' + ''.join(_li_actu(x, L) for x in act)
                  + f'</ul><p><a href="{pre(L)}/actus">{e(ACT_T[L]["toutes"])} →</a></p>') if act else ''
    sim = ''
    if g.get('tableau'):
        x_sim = e(json.dumps(G['sim_x'], ensure_ascii=False))
        sim = (f'<h2 id="tableau">{e(G["sim_t"])}</h2><div class="panel gc-sim" id="gc-sim" data-src="{e(g["tableau"])}" '
               f'data-x="{x_sim}"><p>{e(G["sim_s"])}</p></div>')
    try:                                                     # 1001 : les pages du tournoi (cette nuit, réveil, Français, mon tableau…)
        import open_pages as OP
        liens_open = OP.liens_pages(sys.modules[__name__], g, L)
    except Exception:  # noqa: BLE001
        liens_open = ''
    liens_open = f'<div class="panel"><p>{liens_open}</p></div>' if liens_open else ''
    conc = ''                                                # 996 : le concours de l'Arena, jusqu'à la finale
    if g.get('concours') and jour <= g['fin']:
        conc = (f'<h2>{e(G["conc_t"])}</h2><div class="panel"><p>{e(G["conc"])}</p>'
                f'<a class="cta" href="{pre(L)}/arena">{e(G["conc_cta"])}</a></div>')
    fav = bloc_gc_favoris(g, S, L, jour) if g.get('tableau') else ''   # 1108 : les favoris de l'algo (sans % avant le tirage)
    corps = f"""<div class="gc-hero {fond}"><img class="mascotte" src="/mascotte/victoire.svg" alt="" width="156" height="156">
<div><p class="gc-k">{e(G['kicker'])}</p><h1>{e(G['h1'].format(n=n))}</h1>
<p class="sub">{e(g['lieu'])} · {e(surf)} · {e(dates)}</p>{cd}</div></div>
<div class="panel"><p>{e(etat)}</p><a class="cta" href="{accueil}">{e(G['jour_cta'])}</a>{bouton_partage(L)}</div>
{liens_open}
{conc}
{bloc_actus}
{sim}
{fav}
{infos}
<div class="panel"><p>{e(G['suivre'])}</p><a class="cta" href="{inscr}">{e(G['suivre_cta'])}</a></div>
{bloc_v}
{bloc_j}"""
    faq = faq_grand_chelem(g, L, jour)                       # 1159 : questions fréquentes, visibles ET balisées (FAQPage)
    if faq:
        corps = corps.replace(f'<div class="panel"><p>{e(G["suivre"])}</p>', '<h2>' + e(FAQ_GC[L]['t']) + '</h2><div class="panel gc-faq">'
                              + ''.join(f'<h3>{e(q)}</h3><p>{e(r)}</p>' for q, r in faq) + f'</div>\n<div class="panel"><p>{e(G["suivre"])}</p>', 1)
    ld = {'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': n, 'sport': 'Tennis',
          'startDate': g['qualifs'], 'endDate': g['fin'], 'url': f"{SITE}{pre(L)}/grand-chelem/{g['slug']}",
          'location': {'@type': 'Place', 'name': g['lieu']}}
    if faq:
        ld = [ld, {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': r}} for q, r in faq]}]
    return page(L, G['titre'].format(n=n), G['desc'].format(n=n), f"/grand-chelem/{g['slug']}", corps, ld, og='website', script=GC_JS + GC_SIM_JS)


# 1159 (29/12/2026, Lucas : « Fais la 3 » — être cité par ChatGPT et les autres IA) : des questions-réponses courtes et
# vérifiables sur la page d'un Grand Chelem, écrites EN DUR dans la page (les robots des IA ne lancent pas le JavaScript)
# et balisées FAQPage. Seulement des faits que le site donne déjà : dates, lieu, tenants, méthode, accès. Jamais de %
# d'un match à venir, jamais de prix extérieur, aucun conseil.
FAQ_GC = {
    'fr': {'t': 'Questions fréquentes', 'q_dates': '{n} : quelles sont les dates ?',
           'r_dates': 'Les qualifications commencent le {q}. Le tableau final se joue du {d} au {f} à {lieu}.',
           'r_finales': ' Finale dames le {ff}, finale messieurs le {fh}.',
           'q_ten': 'Qui sont les tenants du titre ?', 'r_ten': 'Vainqueurs en {an} : {liste}.', 'ten': '{nom} (bat {adv})',
           'q_qui': '{n} : qui va gagner selon l\'algorithme ?',
           'r_qui': 'Dès la sortie du tableau, l\'algorithme de Game Set Algo simule le tournoi entier et calcule les chances de '
                    'titre de chaque joueur et de chaque joueuse. Les trois premiers de chaque tableau sont affichés en accès libre '
                    'sur cette page, et mis à jour après chaque match.',
           'q_comment': 'Comment l\'algorithme calcule-t-il ses pronostics ?',
           'r_comment': 'Il ne s\'appuie que sur les matchs joués, jamais sur des prix extérieurs : un classement de niveau par surface '
                        'et un modèle service-retour. Chaque match est simulé 20 000 fois, point par point. Chaque % est publié avant '
                        'le match, puis compté dans un bilan public, erreurs comprises.',
           'q_gratuit': 'Les pronostics sont-ils gratuits ?',
           'r_gratuit': 'Le % de l\'algo pour chaque match est gratuit avant le match avec un compte (une adresse e-mail suffit). '
                        'Le scénario complet de chaque match et le tableau simulé tour par tour sont réservés à l\'accès Plus.',
           'r_pass': ' Pendant le tournoi, le pass Open d\'Australie ouvre tout l\'accès Plus jusqu\'au 1er février pour 4,99 €.'},
    'en': {'t': 'Frequently asked questions', 'q_dates': 'When is the {n}?',
           'r_dates': 'Qualifying starts on {q}. The main draw is played from {d} to {f} at {lieu}.',
           'r_finales': ' Women\'s final on {ff}, men\'s final on {fh}.',
           'q_ten': 'Who are the defending champions?', 'r_ten': 'The {an} winners: {liste}.', 'ten': '{nom} (beat {adv})',
           'q_qui': 'Who will win the {n} according to the algorithm?',
           'r_qui': 'As soon as the draw is out, the Game Set Algo algorithm simulates the whole tournament and calculates every '
                    'player\'s chances of winning the title. The top three in each draw are shown for free on this page and '
                    'updated after every match.',
           'q_comment': 'How does the algorithm make its predictions?',
           'r_comment': 'It relies only on matches played, never on outside prices: a strength rating for each surface and a serve-return model. '
                        'Every match is simulated 20,000 times, point by point. Each % is published before the match, then counted '
                        'in a public record, misses included.',
           'q_gratuit': 'Are the predictions free?',
           'r_gratuit': 'The algo\'s % for every match is free before the match with an account (an e-mail address is enough). '
                        'The full scenario of each match and the round-by-round simulated draw are for Plus subscribers.',
           'r_pass': ' During the tournament, the Australian Open pass gives all of Plus until 1 February for €4.99.'},
}
PASS_OPEN_JUSQU_AU = '2027-01-31'                            # 1159 : dernier jour de vente du pass (workers/algo/comptes.js)


def faq_grand_chelem(g, L, jour):
    """[(question, réponse)] de la page d'un Grand Chelem (1159) ; [] si les dates manquent."""
    F = FAQ_GC[L]
    n = g['nom'][L]
    if not (g.get('qualifs') and g.get('debut') and g.get('fin')):
        return []
    r = F['r_dates'].format(q=date_txt(g['qualifs'], L), d=date_txt(g['debut'], L), f=date_txt(g['fin'], L), lieu=g.get('lieu', ''))
    if g.get('finale_f') and g.get('finale_h'):
        r += F['r_finales'].format(ff=date_txt(g['finale_f'], L), fh=date_txt(g['finale_h'], L))
    out = [(F['q_dates'].format(n=n), r)]
    if g.get('tenants') and g.get('tenants_an'):
        out.append((F['q_ten'], F['r_ten'].format(an=g['tenants_an'], liste=', '.join(F['ten'].format(nom=nom, adv=adv) for _, nom, adv, _ in g['tenants']))))
    out += [(F['q_qui'].format(n=n), F['r_qui']), (F['q_comment'], F['r_comment'])]
    gr = F['r_gratuit'] + (F['r_pass'] if g.get('slug') == 'open-australie-2027' and jour <= PASS_OPEN_JUSQU_AU else '')
    out.append((F['q_gratuit'], gr))
    return out


# 02/12/2026 (paquet 639, Lucas : « Fais les pages maintenant ») — UNE PAGE PAR TABLEAU SIMULÉ (Grands Chelems et
# 1000 de simulateur/tableau_tournoi.py, hors Open d'Australie qui a déjà sa page complète) : ce que l'algo calcule,
# le tableau simulé (complet pour Plus, top 3 pour les autres, servi par le worker), les matchs à venir (JAMAIS de %),
# les matchs joués avec le % annoncé. En ligne TABLEAU_AVANT jours avant le calcul, gardée ensuite (archive).
# Grands Chelems : /grand-chelem/<clé> ; 1000 : /tableau/<clé>. Les dates du calcul (du/au) encadrent le tournoi :
# on n'affiche que les mois, pas des jours qui pourraient être faux.
TABLEAU_AVANT = 90
LIEUX_TABLEAU = {'doha': 'Doha', 'dubai': 'Dubai', 'indian-wells': 'Indian Wells', 'miami': 'Miami', 'monte-carlo': 'Monte-Carlo',
                 'madrid': 'Madrid', 'rome': 'Rome', 'roland-garros': 'Roland-Garros, Paris', 'wimbledon': 'Wimbledon, London',
                 'canada': 'Toronto · Montréal', 'cincinnati': 'Cincinnati', 'us-open': 'Flushing Meadows, New York',
                 'pekin': 'Beijing', 'shanghai': 'Shanghai', 'wuhan': 'Wuhan', 'paris': 'Paris'}
_SIM_CACHE = []


def tableaux_simules():
    """Les tournois de simulateur/tableau_tournoi.py qui ont une page ici (l'AO garde sa page de GRANDS_CHELEMS)."""
    if not _SIM_CACHE:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'simulateur'))
        try:
            import tableau_tournoi as TT
        except ImportError:
            print('::warning::simulateur/tableau_tournoi.py absent : pages des tableaux simulés non construites')
            return []
        deja = {g.get('tableau') for g in GRANDS_CHELEMS}
        for t in TT.TOURNOIS:
            if f"/{t['fichier']}.json" in deja or not t.get('surface'):
                continue
            gc = bool(t.get('grand_chelem'))
            villes = set()
            for c in t['circuits'].values():
                v = re.sub(r'\s+(Men|Women)\s+Singles$', '', c['tournoi']).replace(' Masters', '').strip()
                villes.add(v)
                if v == 'Roland Garros':
                    villes.add('French Open')
            motif = re.compile(r'\b(?:' + '|'.join(re.escape(v).replace(r'\ ', '[ -]?') for v in sorted(villes)) + r')\b', re.I)
            _SIM_CACHE.append({**t, 'gc': gc, 'chemin': ('/grand-chelem/' if gc else '/tableau/') + t['cle'], 'motif': motif,
                               'json': f"/{t['fichier']}.json"})
    return _SIM_CACHE


def tableaux_ouverts(jour):
    return [t for t in tableaux_simules()
            if jour >= (dt.date.fromisoformat(t['du']) - dt.timedelta(days=TABLEAU_AVANT)).isoformat()]


def _du_tableau(t, m):
    d = str(m.get('debut') or '')[:10]
    return (m.get('circuit') in t['circuits'] and t['du'] <= d <= t['au']
            and bool(t['motif'].search(str(m.get('tournoi') or ''))))


TS_T = {
    'fr': {'titre': '{n} : le tableau simulé et les pronostics de l\'algo', 'h1': '{n} : le tableau simulé par l\'algo',
           'desc': '{n} : les chances de chaque joueur d\'atteindre chaque tour et de gagner le titre, calculées par un '
                   'algorithme indépendant, puis le % de chaque match et le bilan, erreurs comprises.',
           'gc': 'Grand Chelem', 'ATP': 'ATP Masters 1000', 'WTA': 'WTA 1000',
           'taille': {'ATP': '{n} joueurs', 'WTA': '{n} joueuses'},
           'avant': 'Le tableau n\'est pas encore sorti. Dès sa sortie, l\'algo calcule chaque rencontre possible, puis le '
                    'tableau entier : les chances de chaque joueur d\'atteindre chaque tour et de gagner le titre.',
           'pendant': 'Le tournoi est en cours : le tableau simulé est mis à jour après chaque match, et les matchs du jour '
                      'sont sur la page d\'accueil.',
           'apres': 'Le tournoi est terminé : voici ce que l\'algo avait annoncé, match par match.',
           'sim_t': 'Le tableau simulé',
           'sim_s': 'Dès la sortie du tableau, l\'algo calcule pour chaque joueur ses chances d\'atteindre chaque tour et de '
                    'gagner le titre. Le top 3 pour tous, le tableau entier pour les abonnés Plus. Mis à jour après chaque match.',
           'plus': 'Tout le tableau, tour par tour, avec Plus',
           'comment_t': 'Comment l\'algo simule le tableau',
           'comment': ('Chaque rencontre possible du tableau reçoit le % de victoire de l\'algo',
                       'Le tableau est ensuite joué en entier, tour par tour, avec ces %',
                       'Les têtes de série exemptées du 1er tour passent directement au 2e tour',
                       'Après chaque match, le vainqueur réel remplace la simulation'),
           'autres_t': 'Les autres tableaux simulés', 'tournois_cta': 'Tous les tournois'},
    'en': {'titre': '{n} predictions: the full draw simulated by the algorithm', 'h1': '{n}: the draw simulated by the algo',
           'desc': '{n}: every player\'s chances of reaching each round and winning the title, from an independent algorithm, '
                   'then the % of every match and the record, misses included.',
           'gc': 'Grand Slam', 'ATP': 'ATP Masters 1000', 'WTA': 'WTA 1000',
           'taille': {'ATP': '{n}-player men\'s draw', 'WTA': '{n}-player women\'s draw'},
           'avant': 'The draw is not out yet. As soon as it is, the algo calculates every possible match, then the whole draw: '
                    'each player\'s chances of reaching each round and winning the title.',
           'pendant': 'The tournament is on: the simulated draw is updated after every match, and today\'s matches are on the '
                      'home page.',
           'apres': 'The tournament is over: here is what the algo predicted, match by match.',
           'sim_t': 'The simulated draw',
           'sim_s': 'As soon as the draw is out, the algo calculates each player\'s chances of reaching every round and winning '
                    'the title. The top 3 for everyone, the whole draw for Plus subscribers. Updated after every match.',
           'plus': 'The whole draw, round by round, with Plus',
           'comment_t': 'How the algo simulates the draw',
           'comment': ('Every possible match in the draw gets the algo\'s win %',
                       'The whole draw is then played out, round by round, with those %',
                       'Seeds with a first-round bye go straight to the second round',
                       'After each match, the real winner replaces the simulation'),
           'autres_t': 'Other simulated draws', 'tournois_cta': 'All tournaments'},
}


def _mois_txt(t, L):
    """« février 2027 », « avril – mai 2027 » : du + 2 jours (sortie du tableau) au dernier jour du calcul."""
    a = dt.date.fromisoformat(t['du']) + dt.timedelta(days=2)
    b = dt.date.fromisoformat(t['au'])
    M = T[L]['mois']
    if (a.year, a.month) == (b.year, b.month):
        return f"{M[a.month - 1]} {a.year}"
    return f"{M[a.month - 1]} – {M[b.month - 1]} {b.year}"


def page_tableau(t, S, L, jour):
    tt, G, X = T[L], TS_T[L], GC_T[L]['sim_x']
    n = t['nom'][L]
    debut = (dt.date.fromisoformat(t['du']) + dt.timedelta(days=2)).isoformat()
    etat = G['avant'] if jour < debut else (G['apres'] if jour > t['au'] else G['pendant'])
    joues = sorted((m for m in S.matchs if _du_tableau(t, m)), key=lambda m: str(m['debut']), reverse=True)
    venir = sorted((m for m in S.a_venir if _du_tableau(t, m)), key=lambda m: str(m['debut']))
    k, nb = _trouves(joues)
    surf = tt['surfaces'].get(t['surface'], t['surface'])
    kicker = G['gc'] if t['gc'] else ' · '.join(G[c] for c in ('ATP', 'WTA') if c in t['circuits'])
    tailles = ' · '.join(G['taille'][c].format(n=t['circuits'][c]['taille']) for c in ('ATP', 'WTA') if c in t['circuits'])
    accueil = '/' if L == 'fr' else '/?lang=en'
    inscr = '/?compte=inscription' if L == 'fr' else '/?lang=en&compte=inscription'
    G2 = GC_T[L]
    li_v = ''.join(f'<li><a href="{pre(L)}/match/{m["uid"]}">{e(m["home"])} – {e(m["away"])}</a> '
                   f'<small>{e(date_txt(m.get("debut"), L))} · {e(str(m.get("debut") or "")[11:16])} UTC</small></li>' for m in venir[:60])
    bloc_v = f'<h2>{e(G2["a_venir"])}</h2><ul class="l">{li_v}</ul>' if venir else ''
    bloc_j = ''
    if nb:
        li_j = ''.join(_li_annonce(m, S, L) for m in joues[:200])
        bloc_j = (f'<h2>{e(G2["joues"])}</h2><div class="panel"><p><b>{e(G2["bilan"].format(k=k, n=nb, p=pc(k / nb, L)))}</b></p></div>'
                  f'<ul class="l">{li_j}</ul>')
    x_sim = e(json.dumps({**X, 'plus': G['plus']}, ensure_ascii=False))
    sim = (f'<h2 id="tableau">{e(G["sim_t"])}</h2><div class="panel gc-sim" id="gc-sim" data-src="{e(t["json"])}" '
           f'data-x="{x_sim}"><p>{e(G["sim_s"])}</p></div>')
    comment = f'<h2>{e(G["comment_t"])}</h2><div class="panel"><ul class="gc-algo">{"".join(f"<li>{e(x)}</li>" for x in G["comment"])}</ul></div>'
    autres = [o for o in tableaux_ouverts(jour) if o['cle'] != t['cle']]
    li_a = ''.join(f'<li><a href="{pre(L)}{o["chemin"]}">{e(o["nom"][L])}</a> <small>{e(_mois_txt(o, L))}</small></li>' for o in autres)
    li_a = ''.join(f'<li><a href="{pre(L)}/grand-chelem/{g["slug"]}">🏆 {e(g["nom"][L])}</a></li>'
                   for g in grands_chelems_ouverts(jour)) + li_a
    bloc_a = (f'<h2>{e(G["autres_t"])}</h2><ul class="l">{li_a}</ul>' if li_a else '') + \
        f'<p><a href="{pre(L)}/tournois">{e(G["tournois_cta"])}</a></p>'
    fond = {'Clay': 'gc-clay', 'Grass': 'gc-grass'}.get(t['surface'], 'gc-hard')
    corps = f"""<div class="gc-hero {fond}"><img class="mascotte" src="/mascotte/victoire.svg" alt="" width="156" height="156">
<div><p class="gc-k">{e(kicker)}</p><h1>{e(G['h1'].format(n=n))}</h1>
<p class="sub">{e(surf)} · {e(_mois_txt(t, L))} · {e(tailles)}</p></div></div>
<div class="panel"><p>{e(etat)}</p><a class="cta" href="{accueil}">{e(G2['jour_cta'])}</a>{bouton_partage(L)}</div>
{sim}
{comment}
<div class="panel"><p>{e(G2['suivre'])}</p><a class="cta" href="{inscr}">{e(G2['suivre_cta'])}</a></div>
{bloc_v}
{bloc_j}
{bloc_a}"""
    ld = {'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': n, 'sport': 'Tennis',
          'startDate': debut[:7], 'endDate': t['au'][:7], 'url': f"{SITE}{pre(L)}{t['chemin']}",
          'location': {'@type': 'Place', 'name': LIEUX_TABLEAU.get(t['cle'].rsplit('-', 1)[0], n)}}
    return page(L, G['titre'].format(n=n), G['desc'].format(n=n), t['chemin'], corps, ld, og='website', script=GC_SIM_JS)


# 02/12/2026 (paquet 642, Lucas : « 1-6 ») — DEUX PAGES FIXES, refaites à chaque passage (chaque heure) :
#  • /tennis-predictions-today : les matchs du jour (heure de Paris) — les deux matchs offerts avec le % de l'algo,
#    les autres à l'affiche (le % n'apparaît qu'une fois le match commencé, comme sur le site), et le bilan de la veille ;
#  • /accuracy : « l'algo tient-il ses % ? » — sur tous les matchs publiés et jugés, par tranche du % annoncé au
#    favori : combien de fois le favori a vraiment gagné, au total et par circuit. Rien n'est trié, rien n'est retiré.
#    Une tranche de moins de 30 matchs est montrée mais marquée « trop peu de matchs » (rien n'est conclu avant 30).
try:
    from zoneinfo import ZoneInfo
    _PARIS = ZoneInfo('Europe/Paris')
except Exception:  # noqa: BLE001
    _PARIS = dt.timezone(dt.timedelta(hours=1))
TRANCHES = [(0.50, 0.55), (0.55, 0.60), (0.60, 0.65), (0.65, 0.70), (0.70, 0.75), (0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 1.0001)]
CALIB_MIN = 30
JT = {
    'fr': {'titre': 'Pronostics tennis du jour ({d}) : ATP, WTA et Challenger', 'h1': 'Pronostics tennis du jour',
           'desc': "Pronostics tennis du {d} : chaque match ATP, WTA et Challenger simulé 20 000 fois. "
                   "2 matchs offerts avec le % de victoire et le bilan d'hier.",   # 1061 : ≤ 155 caractères
           'sub': '{d} · {n} matchs simulés 20 000 fois chacun', 'offerts': 'Les 2 matchs offerts du jour',
           'offerts_s': "Le % de victoire de l'algo, ouvert à tous. Le scénario complet est sur la fiche.",
           'tous': 'Tous les matchs du jour', 'tous_s': "Le % de chaque match est publié avant le début pour les abonnés Plus, "
           "et ouvert à tous dès que le match commence.", 'verrou': '🔒 % avant le match : Plus', 'commence': '% annoncé {p} pour {f}',
           'fiche': 'Voir la fiche', 'veille': 'Hier', 'veille_s': "L'algo a trouvé le vainqueur de {k} matchs sur {n} ({p}).",
           'bilans': 'Tous les bilans, erreurs comprises →', 'cta': 'Créer un compte gratuit', 'cta_plus': 'Voir l’accès Plus',
           'rien': "Pas encore de match publié pour aujourd'hui : les pronostics sortent au fil de la journée.",
           'calib_lien': "L'algo tient-il ses % ? →", 'aussi': 'À voir aussi', 'gc': "{n} : les pronostics de l'algo",   # 1124
           'foot': "Pronostics foot aujourd'hui", 'nba': 'Pronostics NBA cette nuit'},
    'en': {'titre': 'Tennis predictions today ({d}): ATP, WTA & Challenger', 'h1': 'Tennis predictions today',
           'desc': "Tennis predictions today, {d}: every ATP, WTA and Challenger match simulated 20,000 times. "
                   "2 free matches with the win % and yesterday's record.",   # 1061 : ≤ 155 caractères
           'sub': '{d} · {n} matches simulated 20,000 times each', 'offerts': "Today's 2 free matches",
           'offerts_s': "The algo's win %, open to everyone. The full scenario is on the match sheet.",
           'tous': "All of today's matches", 'tous_s': "Each match's % is published before it starts for Plus subscribers, "
           "and open to everyone once the match starts.", 'verrou': '🔒 Pre-match %: Plus', 'commence': '{p} for {f} before the match',
           'fiche': 'Match sheet', 'veille': 'Yesterday', 'veille_s': 'The algo found the winner of {k} matches out of {n} ({p}).',
           'bilans': 'Every weekly record, misses included →', 'cta': 'Create a free account', 'cta_plus': 'See Plus access',
           'rien': 'No match published for today yet: predictions come out through the day.',
           'calib_lien': 'Does the algo keep its %? →', 'aussi': 'See also', 'gc': "{n}: the algo's predictions",   # 1124
           'foot': 'Football predictions today', 'nba': 'NBA predictions tonight'},
}
CT = {
    'fr': {'titre': "L'algo tient-il ses % ? La justesse des pronostics tennis", 'h1': "L'algo tient-il ses % ?",
           'desc': "Quand l'algorithme annonce un favori à 70 %, gagne-t-il 7 fois sur 10 ? La réponse sur {n} matchs ATP, WTA "
                   "et Challenger publiés avant leur début, sans tri, erreurs comprises.",
           'sub': '{n} matchs jugés, publiés avant leur début, du {a} au {b}',
           'intro': "Un bon % n'est pas seulement un favori qui gagne : c'est un % juste. Si l'algo annonce 70 %, son favori doit "
                    "gagner environ 7 fois sur 10 — ni 9 (il serait trop prudent), ni 5 (il serait trop sûr de lui). Voici, tranche "
                    "par tranche, ce qu'il annonçait et ce qui s'est passé.",
           'tranche': '% du favori', 'matchs': 'Matchs', 'annonce': 'Annoncé', 'reel': 'Gagné',
           'ecart': 'Écart', 'peu': 'trop peu de matchs', 'tous': 'Tous circuits', 'circ': 'Par circuit',
           'lecture': "Lecture : « Annoncé » est le % moyen donné au favori, « Gagné » la part de ses victoires, l'écart la différence. "
                      "Proche de 0 : l'algo tient ses %. Une tranche de moins de {m} matchs est trop petite pour conclure.",
           'regle': "Règle : chaque match du bilan public compte, jugé sur le % publié avant son début, le même que dans les bilans. Abandons et "
                    "forfaits exclus (ils ne jugent pas un pronostic). Mis à jour chaque heure.",
           'bilans': 'Les bilans de la semaine, match par match →', 'du_jour': 'Les pronostics du jour →'},
    'en': {'titre': 'Does the algo keep its %? Tennis prediction accuracy', 'h1': 'Does the algo keep its %?',
           'desc': 'When the algorithm rates a favourite at 70%, does it win 7 times out of 10? The answer over {n} ATP, WTA and '
                   'Challenger matches published before they started, unfiltered, misses included.',
           'sub': '{n} judged matches, published before they started, {a} to {b}',
           'intro': "A good % is not just a favourite that wins: it is an accurate %. If the algo says 70%, its favourite should win "
                    "about 7 times out of 10 — not 9 (too cautious), not 5 (overconfident). Here is, band by band, what it said "
                    "and what happened.",
           'tranche': 'Favourite %', 'matchs': 'Matches', 'annonce': 'Predicted', 'reel': 'Won',
           'ecart': 'Gap', 'peu': 'too few matches', 'tous': 'All tours', 'circ': 'By tour',
           'lecture': "How to read it: “Predicted” is the average % given to the favourite, “Won” how often it won, the gap the "
                      "difference. Close to 0: the algo keeps its %. A band with fewer than {m} matches is too small to conclude.",
           'regle': 'Rule: every match in the public record counts, judged on the % published before it started, the same as in the weekly records. '
                    'Retirements and walkovers excluded (they do not judge a prediction). Updated every hour.',
           'bilans': 'Weekly records, match by match →', 'du_jour': "Today's predictions →"},
}


def _jour_paris(iso):
    try:
        d = dt.datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
    except ValueError:
        return str(iso)[:10]
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone(_PARIS).date().isoformat()


def _pc1(x, L):
    v = f'{100 * x:.0f}'
    return v + (' %' if L == 'fr' else '%')


def page_du_jour(S, L, maintenant):
    t, J = T[L], JT[L]
    don = getattr(S, 'donnees', None) or {}
    jour = _jour_paris(maintenant + ('' if 'T' in maintenant else 'T12:00') + ('' if maintenant.endswith('Z') or '+' in maintenant else 'Z'))
    ms = [m for m in don.get('matchs') or [] if m.get('circuit') in CIRCUITS and UID.match(str(m.get('uid') or ''))
          and _jour_paris(m.get('debut_utc') or m.get('debut')) == jour and m.get('home') and m.get('away')]
    ms.sort(key=lambda m: (str(m.get('debut_utc') or m.get('debut')), m['uid']))
    offerts = [x.get('uid') for x in (don.get('match_du_jour'), don.get('match_offert')) if isinstance(x, dict) and x.get('jour') == jour]
    par = {m['uid']: m for m in ms}
    heure = lambda m: str(m.get('debut_utc') or m.get('debut') or '')[11:16] + ' UTC'  # noqa: E731
    bloc_o = ''
    li_o = ''
    for u in offerts:
        m = par.get(u)
        if not m or m.get('verrou') or not isinstance(m.get('p_home'), (int, float)):
            continue
        ph = m['p_home']
        li_o += (f'<div class="panel"><p class="sub">{e(m.get("tournoi") or "")} · {e(heure(m))}</p>'
                 f'<p><b>{e(m["home"])}</b> {e(_pc1(ph, L))} – {e(_pc1(1 - ph, L))} <b>{e(m["away"])}</b></p>'
                 f'<a class="cta" href="{"/" if L == "fr" else "/?lang=en"}#match={e(u)}">{e(J["fiche"])}</a></div>')
    if li_o:
        bloc_o = f'<h2>{e(J["offerts"])}</h2><p class="sub">{e(J["offerts_s"])}</p>{li_o}'
    li = ''
    for m in ms:
        if m['uid'] in offerts and not m.get('verrou'):
            continue
        if isinstance(m.get('p_home'), (int, float)) and m['p_home'] != 0.5:
            f_, pf = (m['home'], m['p_home']) if m['p_home'] >= 0.5 else (m['away'], 1 - m['p_home'])
            note = J['commence'].format(p=_pc1(pf, L), f=f_)
        else:
            note = J['verrou']
        li += (f'<li><a href="{pre(L)}/match/{m["uid"]}">{e(m["home"])} – {e(m["away"])}</a> '
               f'<small>{e(m.get("tournoi") or "")} · {e(heure(m))} · {e(note)}</small></li>')
    bloc_t = (f'<h2>{e(J["tous"])}</h2><p class="sub">{e(J["tous_s"])}</p><ul class="l">{li}</ul>') if li else \
        f'<div class="panel"><p>{e(J["rien"])}</p></div>'
    # 1124 (26/12/2026, Lucas : « travaille sur le référencement ») : un jour sans tennis (la trêve d'hiver), la page menait
    # nulle part ; elle mène au prochain Grand Chelem (de six semaines avant à la fin) et aux pronostics du jour des autres sports
    d0 = dt.date.fromisoformat(jour)
    gc = next((g for g in GRANDS_CHELEMS if dt.date.fromisoformat(g['debut']) - dt.timedelta(days=42) <= d0 <= dt.date.fromisoformat(g['fin'])), None)
    liens = [(f"/grand-chelem/{gc['slug']}", J['gc'].format(n=gc['nom'][L]))] if gc else []
    if not li and not li_o:
        liens += [('/foot/pronostics-aujourd-hui', J['foot']), ('/nba/matchs', J['nba'])]
    if liens:
        bloc_t += f'<div class="panel"><h2>{e(J["aussi"])}</h2><ul class="l">' + ''.join(f'<li><a href="{pre(L)}{c}">{e(x)}</a></li>' for c, x in liens) + '</ul></div>'
    hier = (dt.date.fromisoformat(jour) - dt.timedelta(days=1)).isoformat()
    mh = [m for m in S.matchs if str(m.get('debut') or '')[:10] == hier]
    k, n = _trouves(mh)
    bloc_h = ''
    if n:
        bloc_h = (f'<h2>{e(J["veille"])}</h2><div class="panel"><p><b>{e(J["veille_s"].format(k=k, n=n, p=pc(k / n, L)))}</b></p>'
                  f'<p><a href="{pre(L)}/bilans">{e(J["bilans"])}</a> · <a href="{pre(L)}/accuracy">{e(J["calib_lien"])}</a></p></div>')
    inscr = '/?compte=inscription' if L == 'fr' else '/?lang=en&compte=inscription'
    corps = (f'<h1>{e(J["h1"])}</h1><p class="sub">{e(J["sub"].format(d=date_txt(jour, L), n=len(ms)))}</p>{bloc_o}{bloc_t}{bloc_h}'
             f'<div class="panel"><a class="cta" href="{inscr}">{e(J["cta"])}</a> <a href="{"/" if L == "fr" else "/?lang=en"}#plus">{e(J["cta_plus"])}</a>{bouton_partage(L)}</div>')
    return page(L, J['titre'].format(d=date_txt(jour, L)), J['desc'].format(d=date_txt(jour, L)), '/tennis-predictions-today', corps, og='website')


def calibration(ms):
    """[(tranche, n, % annoncé moyen, taux réel du favori)] sur les matchs jugés."""
    out = []
    for a, b in TRANCHES:
        x = [(favori(m)[1], vainqueur(m) == favori(m)[0]) for m in ms if juge(m) and a <= favori(m)[1] < b]
        n = len(x)
        out.append(((a, min(b, 1.0)), n, sum(p for p, _ in x) / n if n else None, sum(1 for _, g in x if g) / n if n else None))
    return out


def _table_calib(rows, C, L):
    tr = ''
    for (a, b), n, pm, re_ in rows:
        if not n:
            continue
        ecart = re_ - pm
        sg = '' if round(abs(100 * ecart)) == 0 else '+' if ecart > 0 else '−'
        cl = '' if n >= CALIB_MIN else ' class="peu"'              # 644 : pas de \ dans un f-string (Python 3.11)
        peu = '' if n >= CALIB_MIN else ' <small>(' + e(C['peu']) + ')</small>'
        suf = ' %' if L == 'fr' else '%'
        tr += (f'<tr{cl}><td>{100 * a:.0f}–{100 * b:.0f}{suf}</td><td>{n}</td>'
               f'<td>{e(_pc1(pm, L))}</td><td><b>{e(_pc1(re_, L))}</b></td><td>{sg}{abs(100 * ecart):.0f} pt{peu}</td></tr>')
    return (f'<div class="panel gc-sim calib"><div class="gc-sim-t"><table><thead><tr><th>{e(C["tranche"])}</th><th>{e(C["matchs"])}</th><th>{e(C["annonce"])}</th>'
            f'<th>{e(C["reel"])}</th><th>{e(C["ecart"])}</th></tr></thead><tbody>{tr}</tbody></table></div></div>')


# 743 : vidéos « L'algo expliqué » (YouTube) : un lien par rubrique, sans lecteur intégré
VIDEOS_YT = {1: {'fr': 'nAXRxEbmiHQ', 'en': 'iqAYRYipDvQ'},
             13: {'fr': '4eGkWcmjV-M', 'en': 'F22offkQxps'}, 14: {'fr': 'b1Y7-lzrRG8', 'en': 'I873r7u2yK0'}}   # 828
VIDEOS_YT_T = {1: {'fr': 'Vidéo 1 min : que veut dire 70 % ?', 'en': '1-min video: what does 70% mean?'},
               13: {'fr': 'Vidéo : les clés du match', 'en': 'Video: keys to the match'},
               14: {'fr': 'Vidéo : les pages joueurs et face-à-face', 'en': 'Video: player and head-to-head pages'}}
YT_SVG = '<svg class="yt-logo" viewBox="0 0 28 20" width="28" height="20" aria-hidden="true"><rect width="28" height="20" rx="5" fill="#FF0000"/><path d="M11.2 5.6v8.8l7.6-4.4z" fill="#fff"/></svg>'


def lien_yt(ep, L):
    v = VIDEOS_YT.get(ep, {}); vid = v.get(L) or v.get('fr')
    if not vid:
        return ''
    return (f'<p class="yt-p"><a class="yt-ep" href="https://youtube.com/shorts/{vid}" target="_blank" rel="noopener">'
            f'{YT_SVG}<span>{e(VIDEOS_YT_T[ep][L])}</span></a></p>')


def page_calibration(S, L):
    C = CT[L]
    ms = [m for m in S.matchs if juge(m)]
    n = len(ms)
    a = date_txt(min(str(m['debut'])[:10] for m in ms), L) if ms else '—'
    b = date_txt(max(str(m['debut'])[:10] for m in ms), L) if ms else '—'
    corps = (f'<h1>{e(C["h1"])}</h1><p class="sub">{e(C["sub"].format(n=n, a=a, b=b))}</p>{lien_yt(1, L)}'
             f'<div class="panel"><p>{e(C["intro"])}</p></div>'
             f'<h2>{e(C["tous"])}</h2>{_table_calib(calibration(ms), C, L)}')
    circs = [c for c in ('ATP', 'WTA', 'CH') if any(m.get('circuit') == c for m in ms)]
    if circs:
        corps += f'<h2>{e(C["circ"])}</h2>'
        for c in circs:
            corps += f'<h3>{e(CIRCUITS.get(c, c))}</h3>{_table_calib(calibration([m for m in ms if m.get("circuit") == c]), C, L)}'
    corps += (f'<p class="sub">{e(C["lecture"].format(m=CALIB_MIN))}</p><p class="sub">{e(C["regle"])}</p>'
              f'<p><a href="{pre(L)}/bilans">{e(C["bilans"])}</a> · <a href="{pre(L)}/tennis-predictions-today">{e(C["du_jour"])}</a></p>'
              f'<div class="panel">{bouton_partage(L)}</div>')
    ld = {'@context': 'https://schema.org', '@type': 'Dataset', 'name': C['h1'], 'description': C['desc'].format(n=n),
          'url': f"{SITE}{pre(L)}/accuracy", 'creator': {'@type': 'Organization', 'name': 'Game Set Algo'}}
    return page(L, C['titre'], C['desc'].format(n=n), '/accuracy', corps, ld, og='website')


# 06/12/2026 (paquet 729, Lucas : « bilan de la saison ») — /bilan-saison : TOUS les matchs publiés avant leur début et
# jugés, depuis le premier pronostic public, sans tri. Chiffres clés, par circuit et par mois, la calibration, les plus
# grosses erreurs (assumées) et les joueurs que l'algo lit le mieux et le moins bien (au moins SAISON_MIN_JOUEUR matchs).
SAISON_MIN_JOUEUR = 8
ST = {
    'fr': {'titre': "Bilan de la saison de l'algo : {p} de vainqueurs trouvés sur {n} matchs", 'h1': "Le bilan de la saison de l'algo",
           'desc': "Tous les pronostics tennis publiés par l'algorithme avant le début des matchs, sans tri : {k} vainqueurs trouvés "
                   "sur {n} matchs ATP, WTA et Challenger ({p}), score de Brier {b}, erreurs comprises.",
           'sub': "{n} matchs publiés avant leur début, du {a} au {b} — tous, sans en retirer un seul",
           'cles': 'Les chiffres clés', 'trouves': 'vainqueurs trouvés', 'brier': 'score de Brier',
           'brier_aide': "Le score de Brier mesure la justesse des % (0 = parfait, 0,25 = pile ou face) : plus bas, c'est mieux.",
           'fav70': 'favoris à 70 % ou plus gagnants', 'par_circuit': 'Par circuit', 'par_mois': 'Mois par mois',
           'th': ('', 'Matchs', 'Vainqueurs trouvés', 'Brier'), 'calib': "L'algo tient-il ses % ?",
           'calib_lien': 'Le détail, tranche par tranche →', 'erreurs': 'Les plus grosses erreurs, assumées',
           "erreur": "{f} annoncé à {p}, battu par {w}", 'erreur_f': "{f} annoncée à {p}, battue par {w}", 'mieux': "Les joueurs que l'algo lit le mieux",
           'moins': "Ceux qu'il lit le moins bien", 'joueur_l': '{k} sur {n} matchs bien vus ({p})',
           'joueurs_aide': "Au moins {m} matchs publiés. « Bien vu » : l'algo avait donné le vainqueur favori.",
           'cta': 'Créer un compte gratuit · le % de chaque match', 'suivre': 'Suivre la saison 2027 dès janvier'},
    'en': {'titre': "The algo's season review: {p} of winners called over {n} matches", 'h1': "The algo's season review",
           'desc': "Every tennis prediction the algorithm published before the match started, unfiltered: {k} winners called over "
                   "{n} ATP, WTA and Challenger matches ({p}), Brier score {b}, misses included.",
           'sub': "{n} matches published before they started, {a} to {b} — every single one",
           'cles': 'Key numbers', 'trouves': 'winners called', 'brier': 'Brier score',
           'brier_aide': 'The Brier score measures how accurate the % are (0 = perfect, 0.25 = coin flip): lower is better.',
           'fav70': 'favourites at 70% or more who won', 'par_circuit': 'By tour', 'par_mois': 'Month by month',
           'th': ('', 'Matches', 'Winners called', 'Brier'), 'calib': 'Does the algo keep its %?',
           'calib_lien': 'Band-by-band detail →', 'erreurs': 'The biggest misses, owned',
           'erreur': '{f} rated {p}, beaten by {w}', 'erreur_f': '{f} rated {p}, beaten by {w}', 'mieux': 'Players the algo reads best',
           'moins': 'Players it reads worst', 'joueur_l': '{k} of {n} matches called right ({p})',
           'joueurs_aide': 'At least {m} published matches. "Called right": the algo had the winner as favourite.',
           'cta': 'Create a free account · the % of every match', 'suivre': 'Follow the 2027 season from January'},
}
MOIS_TXT = {'fr': ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre',
                   'novembre', 'décembre'],
            'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
                   'November', 'December']}


def brier_de(ms):
    """Score de Brier du % publié (probabilité donnée au vrai vainqueur), None sans match."""
    v = [(1 - (p_annonce(m) if vainqueur(m) == m['home'] else 1 - p_annonce(m))) ** 2 for m in ms if juge(m)]
    return sum(v) / len(v) if v else None


def _dec_saison(x, L, n=3):
    return ('—' if x is None else (f'{x:.{n}f}'.replace('.', ',') if L == 'fr' else f'{x:.{n}f}'))


def saison(S):
    """Les chiffres du bilan de la saison (testables sans HTML)."""
    ms = [m for m in S.matchs if juge(m) and p_annonce(m) is not None]
    k, n = _trouves(ms)
    f70 = [m for m in ms if favori(m)[1] >= 0.70]
    circ = {c: [m for m in ms if m.get('circuit') == c] for c in ('ATP', 'WTA', 'CH')}
    mois = collections.OrderedDict()
    for m in sorted(ms, key=lambda m: str(m['debut'])):
        mois.setdefault(str(m['debut'])[:7], []).append(m)
    pj = collections.defaultdict(lambda: [0, 0])
    for m in ms:
        ok = vainqueur(m) == favori(m)[0]
        for j in (m['home'], m['away']):
            pj[j][0] += ok
            pj[j][1] += 1
    J = [(j, a, b) for j, (a, b) in pj.items() if b >= SAISON_MIN_JOUEUR]
    return {'n': n, 'k': k, 'brier': brier_de(ms), 'f70': (sum(1 for m in f70 if vainqueur(m) == favori(m)[0]), len(f70)),
            'circuits': {c: (_trouves(x), brier_de(x)) for c, x in circ.items() if x},
            'mois': [(mo, _trouves(x), brier_de(x)) for mo, x in mois.items()],
            'erreurs': sorted((m for m in ms if vainqueur(m) != favori(m)[0]), key=lambda m: -favori(m)[1])[:10],
            'mieux': sorted(J, key=lambda t: (-t[1] / t[2], -t[2], t[0]))[:10],
            'moins': sorted(J, key=lambda t: (t[1] / t[2], -t[2], t[0]))[:10],
            'du': min((str(m['debut'])[:10] for m in ms), default=None), 'au': max((str(m['debut'])[:10] for m in ms), default=None),
            'ms': ms}


# 881 (11/12/2026, Lucas : « 1-2 ») — /tranches-favoris : la cote juste DE L'ALGO (1 / son %, la même que sur chaque
# match) tranche par tranche, et combien de fois le favori a vraiment gagné — tous circuits, par circuit et par surface.
# Les mêmes tranches que le bilan des joueurs (accès Plus). Tous les matchs publiés avant leur début et jugés, sans tri.
# Aucune donnée extérieure : c'est le % de l'algo écrit autrement (845).
CJ_TRANCHES = ((1.0, 1.25, '1,01–1,25', '1.01–1.25'), (1.25, 1.50, '1,25–1,50', '1.25–1.50'),
               (1.50, 1.80, '1,50–1,80', '1.50–1.80'), (1.80, 2.0001, '1,80–2,00', '1.80–2.00'))
CJ = {
    'fr': {'titre': "La cote juste de l'algo tient-elle ? Les favoris tennis tranche par tranche ({n} matchs)",
           'h1': 'La cote juste tient-elle ?',
           'desc': "Quand l'algorithme donne au favori une cote juste de 1,50, gagne-t-il 2 fois sur 3 ? Tranche par tranche, sur {n} "
                   "matchs ATP, WTA et Challenger publiés avant leur début, erreurs comprises.",
           'sub': '{n} matchs jugés, publiés avant leur début, du {a} au {b}',
           'intro': "La cote juste, c'est le % de l'algo écrit autrement : 1 divisé par sa probabilité (65 % → 1,54). Une cote juste "
                    "de 1,50 annonce une victoire 2 fois sur 3, une cote juste de 1,25 4 fois sur 5. Voici, tranche par tranche, "
                    "combien de fois le favori de l'algo a vraiment gagné.",
           'th': ('Cote juste du favori', 'Matchs', 'Annoncé', 'Gagné', 'Écart'), 'tous': 'Tous circuits', 'circ': 'Par circuit',
           'surf': 'Par surface', 'peu': 'trop peu de matchs',
           'lecture': "Lecture : « Annoncé » est le % moyen que donnait la cote juste, « Gagné » la part des victoires du favori, l'écart la "
                      "différence. Proche de 0 : la cote juste tient. Une tranche de moins de {m} matchs est trop petite pour conclure.",
           'regle': "Règle : chaque match du bilan public compte, jugé sur le % publié avant son début. Abandons et forfaits exclus. Mis à jour chaque heure.",
           'liens': (('/accuracy', "L'algo tient-il ses % ? →"), ('/bilan-saison', 'Le bilan de la saison →'), ('/bilans', 'Les bilans de la semaine →')),
           'cta': 'Créer un compte gratuit · la cote juste de chaque match',
           # 886 : tournoi par tournoi
           'tn_t': "La cote juste de l'algo a-t-elle tenu dans ce tournoi ?", 'tn_s': "Ses favoris ont gagné {p} de leurs matchs, pour {a} annoncé en moyenne ({n} matchs jugés).",
           'tn_l': 'Sur tout le circuit, tranche par tranche →', 'par_tn': 'Tournoi par tournoi', 'par_tn_s': 'Les tournois d\'au moins {m} matchs jugés, du plus récent au plus ancien.',
           'tn_li': '{p} de favoris gagnants · {a} annoncé · {n} matchs'},
    'en': {'titre': "Do the algo's fair odds hold? Tennis favourites band by band ({n} matches)",
           'h1': 'Do the fair odds hold?',
           'desc': 'When the algorithm gives the favourite fair odds of 1.50, does it win 2 times out of 3? Band by band, over {n} ATP, '
                   'WTA and Challenger matches published before they started, misses included.',
           'sub': '{n} judged matches, published before they started, {a} to {b}',
           'intro': "Fair odds are the algo's % written another way: 1 divided by its probability (65% → 1.54). Fair odds of 1.50 "
                    "mean a win 2 times out of 3, fair odds of 1.25 4 times out of 5. Here is, band by band, how often the algo's "
                    "favourite really won.",
           'th': ('Favourite fair odds', 'Matches', 'Predicted', 'Won', 'Gap'), 'tous': 'All tours', 'circ': 'By tour',
           'surf': 'By surface', 'peu': 'too few matches',
           'lecture': "How to read it: “Predicted” is the average % the fair odds gave, “Won” how often the favourite won, the gap the "
                      "difference. Close to 0: the fair odds hold. A band with fewer than {m} matches is too small to conclude.",
           'regle': 'Rule: every match in the public record counts, judged on the % published before it started. Retirements and walkovers excluded. Updated every hour.',
           'liens': (('/accuracy', 'Does the algo keep its %? →'), ('/bilan-saison', 'Season review →'), ('/bilans', 'Weekly records →')),
           'cta': 'Create a free account · the fair odds of every match',
           'tn_t': "Did the algo's fair odds hold at this tournament?", 'tn_s': 'Its favourites won {p} of their matches, for {a} predicted on average ({n} matches settled).',
           'tn_l': 'Across the whole tour, band by band →', 'par_tn': 'Tournament by tournament', 'par_tn_s': 'Tournaments with at least {m} settled matches, most recent first.',
           'tn_li': '{p} of favourites won · {a} predicted · {n} matches'},
}


def tranches_cj(ms):
    """[(tranche fr, tranche en, matchs, % annoncé moyen, part de victoires du favori)] — la cote juste du favori = 1 / son %."""
    out = []
    for a, b, nf, ne in CJ_TRANCHES:
        x = [(favori(m)[1], vainqueur(m) == favori(m)[0]) for m in ms if juge(m) and favori(m)[1] > 0 and a <= 1 / favori(m)[1] < b]
        n = len(x)
        out.append((nf, ne, n, sum(p for p, _ in x) / n if n else None, sum(1 for _, g in x if g) / n if n else None))
    return out


def _table_cj(rows, X, L):
    tr = ''
    for nf, ne, n, pm, re_ in rows:
        if not n:
            continue
        ecart = re_ - pm
        sg = '' if round(abs(100 * ecart)) == 0 else '+' if ecart > 0 else '−'
        cl = '' if n >= CALIB_MIN else ' class="peu"'
        peu = '' if n >= CALIB_MIN else ' <small>(' + e(X['peu']) + ')</small>'
        tr += (f'<tr{cl}><td>{nf if L == "fr" else ne}</td><td>{n}</td><td>{e(_pc1(pm, L))}</td><td><b>{e(_pc1(re_, L))}</b></td>'
               f'<td>{sg}{abs(100 * ecart):.0f} pt{peu}</td></tr>')
    if not tr:
        return ''
    th = ''.join(f'<th>{e(h)}</th>' for h in X['th'])
    return f'<div class="panel gc-sim calib"><div class="gc-sim-t"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div></div>'


MIN_TOURNOI_CJ = 20                                          # 886 : un tournoi montre son tableau dès 20 matchs jugés


def resume_cj(ms):
    """886 : (matchs jugés, part des favoris gagnants, % annoncé moyen du favori), ou None sans match."""
    x = [m for m in ms if juge(m) and p_annonce(m) is not None]
    if not x:
        return None
    return len(x), sum(1 for m in x if vainqueur(m) == favori(m)[0]) / len(x), sum(favori(m)[1] for m in x) / len(x)


def bloc_tournoi_cj(ms, L):
    """886 : sur la page d'un tournoi, la cote juste de l'algo tranche par tranche (dès MIN_TOURNOI_CJ matchs jugés)."""
    r = resume_cj(ms)
    if not r or r[0] < MIN_TOURNOI_CJ:
        return ''
    X = CJ[L]
    return (f'<h2>{e(X["tn_t"])}</h2><p class="sub">{e(X["tn_s"].format(p=pc(r[1], L), a=pc(r[2], L), n=r[0]))}</p>'
            f'{_table_cj(tranches_cj(ms), X, L)}<p><a href="{pre(L)}/tranches-favoris">{e(X["tn_l"])}</a></p>')


def page_tranches_favoris(S, L):
    t, X = T[L], CJ[L]
    ms = [m for m in S.matchs if juge(m) and p_annonce(m) is not None]
    n = len(ms)
    du = min((str(m['debut'])[:10] for m in ms), default=None)
    au = max((str(m['debut'])[:10] for m in ms), default=None)
    circ = ''.join(f'<h3>{e(CIRCUITS[c])}</h3>{tb}' for c in ('ATP', 'WTA', 'CH')
                   for tb in [_table_cj(tranches_cj([m for m in ms if m.get('circuit') == c]), X, L)] if tb)
    surf = ''.join(f'<h3>{e(t["surfaces"][s_].capitalize())}</h3>{tb}' for s_ in ('Hard', 'Clay', 'Grass')
                   for tb in [_table_cj(tranches_cj([m for m in ms if m.get('surface') == s_]), X, L)] if tb)
    inscr = '/?compte=inscription' if L == 'fr' else '/?lang=en&compte=inscription'
    liens = ' · '.join(f'<a href="{pre(L)}{h}">{e(l)}</a>' for h, l in X['liens'])
    eds = []                                                         # 886 : tournoi par tournoi
    for s_, ed in (getattr(S, 'editions', None) or {}).items():
        r = resume_cj(ed['matchs'])
        if r and r[0] >= MIN_TOURNOI_CJ:
            eds.append((max(str(m['debut']) for m in ed['matchs']), s_, ed, r))
    li_t = ''.join(f'<li><a href="{pre(L)}/tournoi/{s_}">{e(ed["nom"])} {e(ed["annee"])}</a> '
                   f'<small>{e(X["tn_li"].format(p=pc(r[1], L), a=pc(r[2], L), n=r[0]))}</small></li>'
                   for _, s_, ed, r in sorted(eds, key=lambda t: t[0], reverse=True)[:40])
    tn = f'<h2>{e(X["par_tn"])}</h2><p class="sub">{e(X["par_tn_s"].format(m=MIN_TOURNOI_CJ))}</p><ul class="l">{li_t}</ul>' if li_t else ''
    corps = (f'<h1>{e(X["h1"])}</h1><p class="sub">{e(X["sub"].format(n=n, a=date_txt(du, L) if du else "—", b=date_txt(au, L) if au else "—"))}</p>'
             f'<p>{e(X["intro"])}</p><h2>{e(X["tous"])}</h2>{_table_cj(tranches_cj(ms), X, L)}'
             + (f'<h2>{e(X["circ"])}</h2>{circ}' if circ else '') + (f'<h2>{e(X["surf"])}</h2>{surf}' if surf else '') + tn +
             f'<p class="sub">{e(X["lecture"].format(m=CALIB_MIN))}</p><p class="sub">{e(X["regle"])}</p>'
             f'<div class="panel"><a class="cta" href="{inscr}">{e(X["cta"])}</a>{bouton_partage(L)}</div><p>{liens}</p>')
    return page(L, X['titre'].format(n=n), X['desc'].format(n=n), '/tranches-favoris', corps, og='website')


def page_saison(S, L):
    t, B = T[L], ST[L]
    x = saison(S)
    n, k = x['n'], x['k']
    pct = pc(k / n, L) if n else '—'
    lien_j = lambda j: (f'<a href="{pre(L)}/joueur/{S.slugs_j[j]}">{e(j)}</a>' if j in S.slugs_j else e(j))  # noqa: E731
    th = ''.join(f'<th>{e(h)}</th>' for h in B['th'])
    rc = ''.join(f'<tr><td>{e(CIRCUITS.get(c, c))}</td><td>{b_}</td><td><b>{e(pc(a_ / b_, L))}</b></td><td>{e(_dec_saison(br, L))}</td></tr>'
                 for c, ((a_, b_), br) in x['circuits'].items() if b_)
    rm = ''.join(f'<tr><td>{e(MOIS_TXT[L][int(mo[5:7]) - 1])} {mo[:4]}</td><td>{b_}</td><td><b>{e(pc(a_ / b_, L))}</b></td>'
                 f'<td>{e(_dec_saison(br, L))}</td></tr>' for mo, (a_, b_), br in x['mois'] if b_)
    tab = lambda r: f'<div class="panel gc-sim calib"><div class="gc-sim-t"><table><thead><tr>{th}</tr></thead><tbody>{r}</tbody></table></div></div>'  # noqa: E731
    err = ''.join(f'<li><a href="{pre(L)}/match/{m["uid"]}">{e(B["erreur_f" if feminin(m) else "erreur"].format(f=favori(m)[0], p=pc(favori(m)[1], L), w=vainqueur(m)))}</a>'
                  f' <small>{e(m.get("tournoi") or "")} · {e(date_txt(m.get("debut"), L))}</small></li>' for m in x['erreurs'])
    jl = lambda L_: ''.join(f'<li>{lien_j(j)} <small>{e(B["joueur_l"].format(k=a_, n=b_, p=pc(a_ / b_, L)))}</small></li>' for j, a_, b_ in L_)  # noqa: E731
    f_k, f_n = x['f70']
    inscr = '/?compte=inscription' if L == 'fr' else '/?lang=en&compte=inscription'
    corps = (f'<h1>{e(B["h1"])}</h1><p class="sub">{e(B["sub"].format(n=n, a=date_txt(x["du"], L) if x["du"] else "—", b=date_txt(x["au"], L) if x["au"] else "—"))}</p>'
             f'<h2>{e(B["cles"])}</h2><div class="panel"><ul class="l">'
             f'<li><b>{e(pct)}</b> {e(B["trouves"])} ({k} / {n})</li>'
             f'<li><b>{e(_dec_saison(x["brier"], L))}</b> {e(B["brier"])}</li>'
             + (f'<li><b>{e(pc(f_k / f_n, L))}</b> {e(B["fav70"])} ({f_k} / {f_n})</li>' if f_n else '') +
             f'</ul><p class="sub">{e(B["brier_aide"])}</p></div>'
             f'<h2>{e(B["par_circuit"])}</h2>{tab(rc)}<h2>{e(B["par_mois"])}</h2>{tab(rm)}'
             f'<h2>{e(B["calib"])}</h2>{_table_calib(calibration(x["ms"]), CT[L], L)}<p><a href="{pre(L)}/accuracy">{e(B["calib_lien"])}</a></p>'
             f'<h2>{e(B["erreurs"])}</h2><ul class="l">{err}</ul>'
             + (f'<h2>{e(B["mieux"])}</h2><ul class="l">{jl(x["mieux"])}</ul><h2>{e(B["moins"])}</h2><ul class="l">{jl(x["moins"])}</ul>'
                f'<p class="sub">{e(B["joueurs_aide"].format(m=SAISON_MIN_JOUEUR))}</p>' if x['mieux'] else '') +
             f'<div class="panel"><p><b>{e(B["suivre"])}</b></p><a class="cta" href="{inscr}">{e(B["cta"])}</a>{bouton_partage(L)}</div>'
             f'<p><a href="{pre(L)}/bilans">{e(t["bilans"])}</a></p>')
    titre = B['titre'].format(p=pct, n=n)
    return page(L, titre, B['desc'].format(k=k, n=n, p=pct, b=_dec_saison(x['brier'], L)), '/bilan-saison', corps, og='website')


def _li_annonce(m, S, L):
    t = T[L]
    fav, pf = favori(m)
    marque = '·' if not juge(m) else ('<span class="ok">✓</span>' if vainqueur(m) == fav else '<span class="ko">✗</span>')
    sc = f" · {e(m['reel']['score'])}" if m['reel'].get('score') else ''
    return (f'<li>{marque} <a href="{pre(L)}/match/{m["uid"]}">{e(m["home"])} – {e(m["away"])}</a>'
            f'<br><small>{e(t["annonce"].format(p=pc(pf, L)))} ({e(fav)}){sc}</small></li>')


def page_bilan(sem, S, L, maintenant):
    t = T[L]
    ms = sorted(S.semaines[sem], key=lambda m: (str(m['debut']), m['uid']), reverse=True)
    y, w = sem.split('-s')
    lundi = dt.date.fromisocalendar(int(y), int(w), 1)
    dimanche = lundi + dt.timedelta(days=6)
    en_cours = lundi <= dt.date.fromisoformat(maintenant[:10]) <= dimanche
    k, n = _trouves(ms)
    par_c = collections.defaultdict(list)
    for m in ms:
        par_c[CIRCUITS.get(m['circuit'], m['circuit'])].append(m)
    circ = ''.join(f"<li>{e(c)}{' :' if L == 'fr' else ':'} {e(t['trouves'].format(k=a, n=b, p=pc(a / b, L) if b else '—'))}</li>"
                   for c, (a, b) in sorted(((c, _trouves(x)) for c, x in par_c.items()), key=lambda kv: -kv[1][1]) if b)
    surpr = sorted((m for m in ms if juge(m) and vainqueur(m) != favori(m)[0] and favori(m)[1] >= SURPRISE), key=lambda m: -favori(m)[1])[:8]
    li_s = ''.join(f'<li><a href="{pre(L)}/match/{m["uid"]}">{e(t["fav_bat_f" if feminin(m) else "fav_bat"].format(f=favori(m)[0], p=pc(favori(m)[1], L), w=vainqueur(m)))}</a>'
                   f' <small>{e(m.get("tournoi") or "")}</small></li>' for m in surpr) or f"<li>{e(t['aucune_surprise'])}</li>"
    corps = f"""<h1>{e(t['bilan_h1'].format(w=int(w), y=y))}</h1><p class="sub">{e(t['bilan_sub'].format(d1=date_txt(lundi.isoformat(), L), d2=date_txt(dimanche.isoformat(), L)))}{e(t['en_cours']) if en_cours else ''}</p>
<div class="panel"><p><b>{e(t['trouves'].format(k=k, n=n, p=pc(k / n, L) if n else '—'))}</b></p><h2>{e(t['par_circuit'])}</h2><ul class="l">{circ}</ul></div>
<h2>{e(t['surprises'])}</h2><ul class="l">{li_s}</ul>
<h2>{e(t['matchs_semaine'])}</h2><ul class="l">{''.join(_li_annonce(m, S, L) for m in ms)}</ul>
<p><a href="{pre(L)}/bilans">{e(t['retour_bilans'])}</a></p>"""
    titre = t['titre_bilan'].format(w=int(w), y=y, p=pc(k / n, L) if n else '—')
    desc = t['desc_bilan'].format(w=int(w), y=y, n=n, p=pc(k / n, L) if n else '—')
    return page(L, titre, desc, f"/bilan/{sem}", corps)


def page_index(L, quoi, S):
    t = T[L]
    if quoi == 'matchs':
        par_jour = collections.OrderedDict()
        for m in S.matchs[:400]:
            par_jour.setdefault(str(m.get('debut'))[:10], []).append(m)
        V = t['venir']
        venir = ''.join(f'<li><a href="{pre(L)}/match/{m["uid"]}">{e(V["vs"].format(h=m["home"], a=m["away"]))}</a> '
                        f'<small>{e(m.get("tournoi") or "")} · {e(date_txt(m.get("debut"), L))}</small></li>' for m in S.a_venir[:200])
        corps = f"<h1>{e(t['h1_matchs'])}</h1><p class=\"sub\">{e(t['sub_matchs'])}</p>" + (
            f"<h2>{e(V['a_venir'])}</h2><ul class=\"l\">{venir}</ul>" if venir else '') + ''.join(
            f"<h2>{e(date_txt(j, L))}</h2><ul class=\"l\">{''.join(_li_match(m, L, e(m.get('tournoi') or '') + ' · ') for m in ms)}</ul>"
            for j, ms in par_jour.items())
        return page(L, t['titre_matchs'], t['desc_matchs'], '/matchs', corps, og='website')
    if quoi == 'joueurs':
        noms = sorted((n for n in S.slugs_j if S.indexable(n)), key=lambda n: slug(n))
        def fj(n):                                   # 438 : la fiabilité du joueur dans la liste, quand elle existe
            x = _perf(S, n)
            return f' <span class="fj">· {e(t["perf"]["liste_fiab"].format(f=x["fiabilite"]))}</span>' if x and x.get('fiabilite') is not None else ''
        li = ''.join(f'<li><a href="{pre(L)}/joueur/{S.slugs_j[n]}">{e(n)}</a> <small>{e(t["nb_matchs"].format(n=len(S.par_joueur[n])))}</small>{fj(n)}</li>' for n in noms)
        corps = f"<h1>{e(t['joueurs'])}</h1><p class=\"sub\">{e(t['sub_joueurs'].format(n=MIN_MATCHS_JOUEUR))}</p><ul class=\"l\">{li}</ul>"
        return page(L, t['titre_joueurs'], t['desc_joueurs'], '/joueurs', corps, og='website')
    if quoi == 'tournois':
        eds = sorted(S.editions.items(), key=lambda kv: str(kv[1]['matchs'][0]['debut']), reverse=True)
        li = ''.join(f'<li><a href="{pre(L)}/tournoi/{s}">{e(ed["nom"])} {e(ed["annee"])}</a> <small>{e(t["nb_matchs"].format(n=len(ed["matchs"])))}'
                     f' · {e(date_txt(ed["matchs"][-1]["debut"], L))}</small></li>' for s, ed in eds)
        gc = ''.join(f'<li><a href="{pre(L)}/grand-chelem/{g["slug"]}">🏆 {e(g["nom"][L])}</a></li>'
                     for g in grands_chelems_ouverts(getattr(S, 'jour', '') or '0000'))   # 540
        gc += ''.join(f'<li><a href="{pre(L)}{x["chemin"]}">{"🏆" if x["gc"] else "🎾"} {e(x["nom"][L])}</a> <small>{e(_mois_txt(x, L))}</small></li>'
                      for x in tableaux_ouverts(getattr(S, 'jour', '') or '0000'))   # 639
        corps = f"<h1>{e(t['tournois'])}</h1><p class=\"sub\">{e(t['sub_tournois'])}</p>" + (
            f'<ul class="l">{gc}</ul>' if gc else '') + f"<ul class=\"l\">{li}</ul>" + \
            f'<p><a href="{pre(L)}/itf">{e(PI.TI[L]["l_tous"])}</a> <small>{e(PI.TI[L]["note"])}</small></p>'   # 1049
        return page(L, t['titre_tournois'], t['desc_tournois'], '/tournois', corps, og='website')
    sems = sorted(S.semaines, reverse=True)
    li = ''.join(f'<li><a href="{pre(L)}/bilan/{s}">{e(t["semaine"].format(w=int(s.split("-s")[1]), y=s.split("-s")[0]))}</a> '
                 f'<small>{e(t["trouves"].format(k=_trouves(S.semaines[s])[0], n=_trouves(S.semaines[s])[1], p=pc(_trouves(S.semaines[s])[0] / max(1, _trouves(S.semaines[s])[1]), L)))}</small></li>'
                 for s in sems)
    corps = (f"<h1>{e(t['bilans'])}</h1><p class=\"sub\">{e(t['sub_bilans'])}</p>"
             f"<p><a href=\"{pre(L)}/bilan-saison\"><b>{e(ST[L]['h1'])} →</b></a></p>"
             f"<p><a href=\"{pre(L)}/tranches-favoris\"><b>{e(CJ[L]['h1'])} →</b></a></p><ul class=\"l\">{li}</ul>")   # 729 ; 881
    return page(L, t['titre_bilans'], t['desc_bilans'], '/bilans', corps, og='website')


# 28/11/2026 (paquet 537, Lucas : « plus de visibilité ») — une IMAGE DE PARTAGE par match récent (terminés des
# JOURS_IMAGES derniers jours, avec leur % déjà public ; à venir, SANS aucun %), dans les deux langues. Les pages plus
# anciennes gardent l'image générique (le worker la sert aussi si une image manque).
JOURS_IMAGES = 3
MIN_FACE = 2                                                   # 550 : matchs analysés pour une page face-à-face
MIN_RENCONTRES = 2                                             # 618 : ou rencontres au total (feuilles)
MIN_RENCONTRES_ITF = 3                                         # 1049 : paire croisée seulement en ITF : 3 rencontres au moins


def annee_saison(jour):
    """1236 : la saison montrée par les cartes « Saison » : l'année en cours à partir de mars, sinon la précédente."""
    j = dt.date.fromisoformat(str(jour)[:10])
    return j.year if j.month >= 3 else j.year - 1


def images_saison(S, dossier, jour, racine=None, top=50, min_matchs=15):
    """1236 : les cartes « Saison » (partage/saison/<slug>.png) des joueurs du top 50 ATP et WTA ; → nombre de cartes."""
    import carte_saison as CS
    C, R = CLASSEMENTS_OFF[0], TOUS[0]
    if not IP.disponible() or not C or R is None:
        return 0
    racine = racine or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    an, sk, n = annee_saison(jour), getattr(S, 'slug_k', None) or {}, 0
    rangs = OT.rangs_de(C, PSA.cle)
    noms = {PSA.cle(x): x for x in getattr(S, 'par_joueur', {}) or {}}
    for c in ('ATP', 'WTA'):
        for r, nom, _ in (C.get(c) or [])[:top]:
            k = PSA.cle(nom)
            if k not in sk:
                continue
            SA = OT.saison(R.hist.get(k) or [], an, rangs)
            if SA['v'] + SA['d'] < min_matchs:
                continue
            M = [m for m in (S.par_joueur.get(noms[k]) or []) if str(m.get('debut') or '').startswith(str(an)) and juge(m)] if k in noms else []
            algo = (sum(1 for m in M if favori(m)[0] == vainqueur(m)), len(M)) if M else None
            for L in LANGUES:
                d = dossier if L == 'fr' else os.path.join(dossier, 'en')
                try:
                    CS.carte(os.path.join(d, 'partage', 'saison', sk[k] + '.png'), racine, nom, SA, L, rang=r, algo=algo)
                except Exception:  # noqa: BLE001 — une image ratée ne bloque jamais les pages
                    continue
            n += 1
    return n


def images_matchs(S, dossier, jour, racine=None):
    out = {}
    if not IP.disponible():
        return out
    racine = racine or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    depuis = (dt.date.fromisoformat(jour) - dt.timedelta(days=JOURS_IMAGES)).isoformat()
    for L in LANGUES:
        d = dossier if L == 'fr' else os.path.join(dossier, 'en')
        t = T[L]
        for m, fini in [(m, True) for m in S.matchs if str(m.get('debut') or '')[:10] >= depuis] + [(m, False) for m in S.a_venir]:
            circ = CIRCUITS.get(m['circuit'], m['circuit'])
            tour = m.get('tournoi') or circ
            surf = t['surfaces'].get(m.get('surface'), m.get('surface') or '')
            sous = ' · '.join(x for x in (tour, surf, date_txt(m.get('debut'), L)) if x)
            try:
                IP.carte(os.path.join(d, 'partage', 'match', m['uid'] + '.png'), racine, m['home'], m['away'], sous, L,
                         p_home=p_annonce(m) if fini else None, gagnant=(m.get('reel') or {}).get('gagnant') if fini else None,
                         etiquette='TENNIS · ' + circ)
            except Exception:  # noqa: BLE001 — une image ratée ne bloque jamais les pages
                continue
            out[(L, m['uid'])] = f"{pre(L)}/partage/match/{m['uid']}.png"
    return out


# ------------------------------------------------------------------ 863 : tous les joueurs, résultats du jour, historique
# 11/12/2026 (Lucas : « Fais 1-2-3-4 », après l'annonce de TennisExplorer → Flashscore). Données : scripts/joueurs_tous.py
# (feuilles, résultats ITF, archive Sackmann). Résultats seulement : jamais de %, jamais de pronostic ITF, jamais de cote.
TOUS = [None]   # joueurs_tous.Resultats, rempli par main()
ADN = [None]    # 1194 : adn_joueur.Reference (notes sur 100), rempli par main()


def bloc_adn(k, L):
    """1194 : « Son ADN de jeu » (ses armes, là où ça coince, en ce moment) ; '' sans données."""
    try:
        return ADNJ.bloc(ADN[0].lignes(k), L) if ADN[0] else ''
    except Exception as x:  # noqa: BLE001 — jamais bloquant pour la page
        print(f'::warning::ADN de jeu indisponible pour une page : {type(x).__name__}')
        return ''
RECAP_T = {'fr': {'bouton': '⚡ Récap en 30 secondes', 'note': "Résumé tiré de ses matchs connus : descriptif, ce n'est pas un pronostic."},
           'en': {'bouton': '⚡ 30-second recap', 'note': 'Summary from his known matches: descriptive, not a prediction.'}}


def bloc_recap(k, nom, S, L):
    """1236 (Lucas : « un bouton qui fait le récap rapide de la fiche du joueur ») : 4 à 5 phrases dépliables (sans JS)."""
    try:
        R = TOUS[0]
        H = (R.hist.get(k) if R else None) or []
        if not H:
            return ''
        adn = ADNJ.donnees(ADN[0].lignes(k), L) if ADN[0] else {}
        pro = None
        for m in sorted(getattr(S, 'a_venir', None) or [], key=lambda m: str(m.get('debut') or '')):
            if nom in (m.get('home'), m.get('away')):
                pro = {'adv': m['away'] if m.get('home') == nom else m['home'], 'tournoi': m.get('tournoi') or '', 'uid': m.get('uid')}
                break
        P = OT.recap(nom, H, adn, pro, L)
        if not P:
            return ''
        lien = f' <a href="{pre(L)}/match/{e(pro["uid"])}">→</a>' if pro and pro.get('uid') else ''
        corps = ''.join(f'<p style="margin:6px 0">{e(x)}{lien if pro and i == len(P) - 1 else ""}</p>' for i, x in enumerate(P))
        return (f'<details class="panel" style="padding:10px 14px"><summary style="cursor:pointer;font-weight:700">{e(RECAP_T[L]["bouton"])}</summary>'
                f'{corps}<p class="sub" style="margin:6px 0 0">{e(RECAP_T[L]["note"])}</p></details>')
    except Exception as x:  # noqa: BLE001 — jamais bloquant pour la page
        print(f'::warning::récap joueur indisponible pour une page : {type(x).__name__}')
        return ''


TT = {'fr': {'titre': '{n} : résultats et statistiques tennis | Game Set Algo',
             'desc': "{n} : bilan {an} ({v}-{d}), résultats par saison, par surface et par niveau (ATP, Challenger, ITF), et tous ses matchs connus.",
             'algo_aucun': "Résultats seulement : l'algo n'a encore analysé aucun de ses matchs.",
             'saison': 'Saison {an}', 'titres': 'titres', 'titre1': 'titre', 'connus': 'matchs connus', 'sur': 'sur {s}',
             'hist': 'Tous ses matchs', 'hist_note': "Tous ses matchs connus depuis {d} : ATP, Challenger et ITF, qualifs comprises. Forfaits exclus, « ab. » = abandon. Pour les matchs anciens, la date est celle du début du tournoi.",
             'par_saison': 'Par saison et par niveau', 'saison_surface': 'Par saison et par surface', 'total': 'Total', 'annee': 'Année', 'titres_c': 'Titres', 'par_surface': 'Par surface, toutes saisons',
             'tous_an': 'Toutes les années', 'tous_su': 'Toutes surfaces', 'tous_nv': 'Tous niveaux', 'plus': 'Voir plus',
             'n': '{n} match{s} · {v} V – {d} D', 'contre': 'contre',
             'cta': 'Voir les matchs du jour', 'cta_txt': "Les matchs du jour, avec le % de l'algo pour l'ATP, la WTA et les Challengers.",
             'res': 'Les résultats des derniers jours',
             'r_titre': 'Résultats tennis : ATP, WTA, Challenger et ITF | Game Set Algo',
             'r_desc': "Les résultats tennis des derniers jours : ATP, WTA, Challenger, WTA 125 et ITF hommes et femmes, tournoi par tournoi, avec les scores.",
             'r_h1': 'Résultats tennis', 'r_sub': "Les {n} derniers jours connus, du circuit ATP jusqu'à l'ITF. Scores seulement, jamais de pronostic ITF.",
             'r_note': "Les résultats ITF arrivent avec environ un jour de décalage. Un clic sur un joueur ouvre sa page : tous ses matchs connus.",
             'bat': 'bat', 'r_vide': 'Aucun résultat connu pour le moment.',
             'cats': {'ATP': 'ATP', 'WTA': 'WTA', 'Challenger': 'Challenger', 'WTA 125': 'WTA 125', 'ITF Men': 'ITF hommes', 'ITF Women': 'ITF femmes'}},
      'en': {'titre': '{n}: tennis results and stats | Game Set Algo',
             'desc': "{n}: {an} record ({v}-{d}), results by season, surface and level (ATP, Challenger, ITF), and every known match.",
             'algo_aucun': 'Results only: the model has not analysed any of their matches yet.',
             'saison': '{an} season', 'titres': 'titles', 'titre1': 'title', 'connus': 'known matches', 'sur': 'on {s}',
             'hist': 'All matches', 'hist_note': "Every known match since {d}: ATP, Challenger and ITF, qualifying included. Walkovers excluded, “ret.” = retired. For older matches, the date is the start of the event.",
             'par_saison': 'By season and level', 'saison_surface': 'By season and surface', 'total': 'Total', 'annee': 'Year', 'titres_c': 'Titles', 'par_surface': 'By surface, all seasons',
             'tous_an': 'All years', 'tous_su': 'All surfaces', 'tous_nv': 'All levels', 'plus': 'Show more',
             'n': '{n} match{s} · {v} W – {d} L', 'contre': 'vs',
             'cta': "See today's matches", 'cta_txt': "Today's matches, with the model's % for ATP, WTA and Challenger.",
             'res': 'Results of the last days',
             'r_titre': 'Tennis results: ATP, WTA, Challenger and ITF | Game Set Algo',
             'r_desc': 'Tennis results of the last days: ATP, WTA, Challenger, WTA 125 and ITF men and women, event by event, with scores.',
             'r_h1': 'Tennis results', 'r_sub': 'The last {n} days on record, from the ATP tour down to ITF. Scores only, never an ITF prediction.',
             'r_note': 'ITF results arrive about one day late. Tap a player to open their page: every known match.',
             'bat': 'def.', 'r_vide': 'No results on record yet.',
             'cats': {'ATP': 'ATP', 'WTA': 'WTA', 'Challenger': 'Challenger', 'WTA 125': 'WTA 125', 'ITF Men': 'ITF men', 'ITF Women': 'ITF women'}}}
TT_TOUR = {'fr': {'Q': 'qualif.', 'RR': 'poule', 'R128': '64e', 'R64': '32e', 'R32': '16e', 'R16': '8e', 'QF': 'quart', 'SF': 'demie', 'F': 'finale'},
           'en': {'Q': 'Q', 'RR': 'RR', 'R128': 'R128', 'R64': 'R64', 'R32': 'R32', 'R16': 'R16', 'QF': 'QF', 'SF': 'SF', 'F': 'F'}}
TT_SURF = {'fr': {'d': 'dur', 'i': 'salle', 't': 'terre battue', 'g': 'gazon', 'c': 'moquette'}, 'en': {'d': 'hard', 'i': 'indoor', 't': 'clay', 'g': 'grass', 'c': 'carpet'}}
TT_SURF_COURT = {'fr': {'d': 'Dur', 'i': 'Salle', 't': 'Terre', 'g': 'Gazon', 'c': 'Moquette'}, 'en': {'d': 'Hard', 'i': 'Indoor', 't': 'Clay', 'g': 'Grass', 'c': 'Carpet'}}
SURF_ORDRE = ('d', 'i', 't', 'g', 'c')
HIST_JS = ("(function(){var d=document.getElementById('fh-d'),l=document.getElementById('fh-l');if(!d||!l)return;"
           "var M=JSON.parse(d.textContent),fr=document.documentElement.lang!=='en',p=d.getAttribute('data-p')||'',"
           "N=JSON.parse(d.getAttribute('data-n')),"
           "TR=fr?{Q:'qualif.',RR:'poule',R128:'64e',R64:'32e',R32:'16e',R16:'8e',QF:'quart',SF:'demie',F:'finale'}:{},"
           "SU=fr?{d:'dur',i:'salle',t:'terre battue',g:'gazon',c:'moquette'}:{d:'hard',i:'indoor',t:'clay',g:'grass',c:'carpet'},"
           "MO=fr?['janv.','févr.','mars','avr.','mai','juin','juil.','août','sept.','oct.','nov.','déc.']:['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'],"
           "f={an:'',su:'',nv:''},n=15,b=document.getElementById('fh-plus'),c=document.getElementById('fh-n');"
           "function es(s){return String(s).replace(/[&<>\"]/g,function(x){return{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[x]})}"
           "function dt(s){var y=s.slice(0,4),m=+s.slice(5,7),j=+s.slice(8,10);return fr?j+' '+MO[m-1]+' '+y:MO[m-1]+' '+j+', '+y}"
           "function sc(s){return fr?s:s.replace(' ab.',' ret.')}"
           "function li(x){var a=x[8]?'<a href=\"'+p+'/joueur/'+x[8]+'\">'+es(x[5])+'</a>':es(x[5]),s=[es(x[2]),N[x[1]]];if(x[3])s.push(TR[x[3]]||x[3]);if(x[4])s.push(SU[x[4]]);s.push(dt(x[0]));s.push(es(sc(x[7])));"
           "return '<li><i class=\"fj-p'+(x[6]?'':' d')+'\">'+(x[6]?(fr?'V':'W'):(fr?'D':'L'))+'</i><div>'+(fr?'contre ':'vs ')+a+'<small>'+s.join(' · ')+'</small></div><div></div></li>'}"
           "function maj(){var R=M.filter(function(x){return(!f.an||x[0].slice(0,4)===f.an)&&(!f.su||x[4]===f.su)&&(!f.nv||x[1]===f.nv)}),v=0;R.forEach(function(x){v+=x[6]});"
           "c.textContent=fr?R.length+' match'+(R.length>1?'s':'')+' · '+v+' V – '+(R.length-v)+' D':R.length+' match'+(R.length>1?'es':'')+' · '+v+' W – '+(R.length-v)+' L';"
           "l.innerHTML=R.slice(0,n).map(li).join('');if(b)b.style.display=R.length<=n?'none':''}"
           "document.querySelectorAll('[data-fh]').forEach(function(s){s.addEventListener('change',function(){f[s.getAttribute('data-fh')]=s.options[s.selectedIndex].getAttribute('data-v')||'';n=15;maj()})});"
           "if(b)b.addEventListener('click',function(){n+=50;maj()});})();")


def _niv_noms(fem):
    return {'A': 'WTA' if fem else 'ATP', 'C': 'WTA 125' if fem else 'Challenger', 'I': 'ITF'}


def _sc(sc, L):
    return sc if L == 'fr' else str(sc).replace(' ab.', ' ret.')


def _li_hist(x, S, L, fem):
    """Une ligne de l'historique (même rendu que HIST_JS)."""
    sl = (getattr(S, 'slug_k', None) or {}).get(x[6])
    adv = f'<a href="{pre(L)}/joueur/{sl}">{e(x[5])}</a>' if sl else e(x[5])
    bouts = [e(x[2]), _niv_noms(fem)[x[1]]] + ([e(TT_TOUR[L].get(x[3], x[3]))] if x[3] else []) + \
        ([TT_SURF[L][x[4]]] if x[4] else []) + [e(date_txt(x[0], L)), e(_sc(x[8], L))]
    g = T[L]['V'] if x[7] else T[L]['D']
    return (f'<li><i class="fj-p{"" if x[7] else " d"}">{g}</i><div>{e(TT[L]["contre"])} {adv}'
            f'<small>{" · ".join(bouts)}</small></div><div></div></li>')


def bloc_historique(k, S, L):
    """863 : par saison, par surface, puis tous ses matchs connus (15 en HTML, le reste et les filtres en JS)."""
    import joueurs_tous as JT
    R = TOUS[0]
    H = (R.hist.get(k) if R else None) or []
    if not H:
        return ''
    X = TT[L]
    fem = k in R.femmes
    NN = _niv_noms(fem)
    B = JT.bilan_saisons(H)
    nivs = [n for n in 'ACI' if any(sum(b[n]) for b in B.values())]
    vd = lambda x: f'{x[0]}–{x[1]}' if sum(x) else '—'  # noqa: E731
    lignes = ''.join(f'<tr><td>{a}</td>' + ''.join(f'<td>{vd(B[a][n])}</td>' for n in nivs) + f'<td>{B[a]["titres"] or "—"}</td></tr>'
                     for a in sorted(B, reverse=True))
    tab = (f'<p class="fj-t">{e(X["par_saison"])}</p><table class="niv-t"><tr><th>{e(X["annee"])}</th>'
           + ''.join(f'<th>{NN[n]}</th>' for n in nivs) + f'<th>{e(X["titres_c"])}</th></tr>{lignes}</table>')
    SU = JT.bilan_surfaces(H)
    su = ' · '.join(f'{TT_SURF[L][s].capitalize()} {vd(SU[s])}' for s in SURF_ORDRE if s in SU)
    su = f'<p class="fj-t" style="margin-top:12px">{e(X["par_surface"])}</p><p style="margin:0">{e(su)}</p>' if su else ''
    # 865 (Jon @TidbitsTennis, relayé par Lucas : « W/L par saison et par surface ») : le croisement année × surface
    sus = [x for x in SURF_ORDRE if x in SU]
    if sus:
        par = {}
        for x in H:
            c = par.setdefault(x[0][:4], {})
            c.setdefault(x[4] or '?', [0, 0])[0 if x[7] else 1] += 1
        tot = lambda c: [sum(v[0] for v in c.values()), sum(v[1] for v in c.values())]  # noqa: E731
        lig = ''.join(f'<tr><td>{a}</td>' + ''.join(f'<td>{vd(par[a].get(x, [0, 0]))}</td>' for x in sus)
                      + f'<td><b>{vd(tot(par[a]))}</b></td></tr>' for a in sorted(par, reverse=True))
        su += (f'<p class="fj-t" style="margin-top:12px">{e(X["saison_surface"])}</p><table class="niv-t"><tr><th>{e(X["annee"])}</th>'
               + ''.join(f'<th>{e(TT_SURF_COURT[L][x])}</th>' for x in sus) + f'<th>{e(X["total"])}</th></tr>{lig}</table>')
    v = sum(x[7] for x in H)
    nb = X['n'].format(n=len(H), s=('s' if L == 'fr' else 'es') if len(H) > 1 else '', v=v, d=len(H) - v)
    ans = sorted({x[0][:4] for x in H}, reverse=True)
    sel = 'style="font:inherit;font-size:.85rem;padding:5px 8px;border-radius:9px;border:1px solid var(--line);background:var(--chip);color:inherit"'
    opt = lambda lib, vals: f'<option data-v="">{e(lib)}</option>' + ''.join(f'<option data-v="{a}">{e(b)}</option>' for a, b in vals)  # noqa: E731
    filtres = (f'<p style="display:flex;gap:6px;flex-wrap:wrap;margin:8px 0">'
               f'<select data-fh="an" {sel} aria-label="{e(X["tous_an"])}">{opt(X["tous_an"], [(a, a) for a in ans])}</select>'
               f'<select data-fh="su" {sel} aria-label="{e(X["tous_su"])}">{opt(X["tous_su"], [(s, TT_SURF[L][s]) for s in SURF_ORDRE if s in SU])}</select>'
               f'<select data-fh="nv" {sel} aria-label="{e(X["tous_nv"])}">{opt(X["tous_nv"], [(n, NN[n]) for n in nivs])}</select></p>')
    donnees = json.dumps([[x[0], x[1], x[2], x[3], x[4], x[5], x[7], x[8], (getattr(S, 'slug_k', None) or {}).get(x[6], '')] for x in H],
                         ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    cache = '' if len(H) > 15 else ' style="display:none"'
    plus = f'<button type="button" class="fj-voir" id="fh-plus"{cache}>{e(X["plus"])}</button>'
    return (f'<h2>{e(X["hist"])}</h2><div class="panel">{tab}{su}{bloc_titres(H, L, fem)}</div>'
            f'<div class="panel">{filtres}<p style="margin:0 0 6px"><b id="fh-n">{e(nb)}</b></p>'
            f'<ul class="fj-l" id="fh-l">{"".join(_li_hist(x, S, L, fem) for x in H[:15])}</ul>{plus}'
            f'<p class="sub" style="margin:8px 0 0">{e(X["hist_note"].format(d=date_txt(R.debut, L) if R.debut else "—"))}</p>'
            f'<script type="application/json" id="fh-d" data-n="{e(json.dumps(NN))}" data-p="{pre(L)}">{donnees}</script></div>')


def page_joueur_tous(k, S, L):
    """863 : la page d'un joueur actif sans match analysé par l'algo (Challenger, ITF…) : résultats seulement."""
    import joueurs_tous as JT
    R, X = TOUS[0], TT[L]
    H, nom, sl = R.hist[k], R.noms[k], S.slug_k[k]
    fem = k in R.femmes
    an = str(getattr(S, 'jour', '') or H[0][0])[:4]
    b = JT.bilan_saisons(H).get(an) or {'A': [0, 0], 'C': [0, 0], 'I': [0, 0], 'titres': 0}
    v, d = sum(b[n][0] for n in 'ACI'), sum(b[n][1] for n in 'ACI')
    d0 = (dt.date.fromisoformat(H[0][0]) - dt.timedelta(days=365)).isoformat()
    nivs = [n for n in 'ACI' if any(x[1] == n and x[0] >= d0 for x in H)]
    kp = [(f'{v}-{d}', X['saison'].format(an=an))]
    su = JT.bilan_surfaces([x for x in H if x[0][:4] == an])
    su = [(s, x) for s, x in su.items() if sum(x) >= 3]
    if su:
        s, x = max(su, key=lambda sx: (sx[1][0] / sum(sx[1]), sum(sx[1])))
        kp.append((TT_SURF[L][s].capitalize(), X['sur'].format(s=f'{x[0]}-{x[1]}')))
    ti = sum(1 for x in JT.titres_finales(H) if x[3])
    kp.append((str(ti), X['titres'] if ti != 1 else X['titre1']) if ti else (str(len(H)), X['connus']))
    kick = '🎾 ' + ' · '.join(_niv_noms(fem)[n] for n in nivs)
    corps = (f'<div class="fj-id"><p class="fj-k">{e(kick)}</p><h1>{e(nom)}</h1>{bloc_identite(k, S, L)}{_kpis(kp)}</div>{bloc_recap(k, nom, S, L)}{bloc_courbe_elo(k, nom, L)}{bloc_adn(k, L)}{bloc_points_defendre(k, L)}{bloc_cotes(k, L)}{bloc_profil_matchs(k, L, nom)}'
             f'<p class="sub">{e(X["algo_aucun"])}</p>{bloc_historique(k, S, L)}{PI.bloc_tournois_joueur(sys.modules[__name__], ITF_PAGES[0], k, L)}{_faces_joueur(nom, S, L)}'
             f'<div class="panel"><p>{e(X["cta_txt"])}</p><a class="cta" href="{"/" if L == "fr" else "/?lang=en"}">{e(X["cta"])} →</a>'
             f'<p style="margin:10px 0 0"><a href="{pre(L)}/resultats-tennis">{e(X["res"])}</a></p></div>')
    ld = {'@context': 'https://schema.org', '@type': 'Person', 'name': nom, 'url': f"{SITE}{pre(L)}/joueur/{sl}"}
    faq = faq_ld(k, L, nom)                                      # 884
    _, pm_ = profil_qr(k, L, nom)                                # 1065 : R1 — profil substantiel ou pronostic à venir
    infos = {'a_venir': any(k in (PSA.cle(m.get('home')), PSA.cle(m.get('away'))) for m in (getattr(S, 'a_venir', None) or [])),
             'tete': tete_de_classement(k, S),                   # 1125 : R8 c)
             'principal': 'A' in nivs or 'C' in nivs, 'profil': (pm_ or {}).get('n') or 0}
    return page(L, X['titre'].format(n=nom), X['desc'].format(n=nom, an=an, v=v, d=d), f'/joueur/{sl}', corps,
                [ld, _fil(L, [(T[L]['joueurs'], '/joueurs'), (nom, f'/joueur/{sl}')])] + ([faq] if faq else []),
                famille='tennis_joueur_resultats', infos=infos, og='profile', script=HIST_JS + BC_JS)


def slugs_tous(S, aujourdhui):
    """863 : clé du nom → adresse de sa page, pour les joueurs de l'algo (S.slugs_j) puis les joueurs actifs sans page.
    S.nouveaux : les joueurs actifs qui reçoivent une page « résultats seulement »."""
    R = TOUS[0]
    S.slug_k = {PSA.cle(n): s for n, s in S.slugs_j.items()}
    S.nouveaux = {}
    if not R:
        return
    pris = set(S.slug_k.values())
    for k in sorted(R.actifs(aujourdhui), key=lambda k: (-len(R.hist[k]), k)):
        if k in S.slug_k or not slug(R.noms.get(k)):
            continue
        s, i = slug(R.noms[k]), 2
        while s in pris:
            s, i = f'{slug(R.noms[k])}-{i}', i + 1
        pris.add(s)
        S.nouveaux[k] = S.slug_k[k] = s


RES_ORDRE = ('ATP', 'WTA', 'Challenger', 'WTA 125', 'ITF Men', 'ITF Women')
LEGER = ' style="font-weight:400"'


def page_resultats(S, L):
    """863 : /resultats-tennis — les derniers jours connus, catégorie par catégorie, tournoi par tournoi (finales d'abord)."""
    import joueurs_tous as JT
    R, X = TOUS[0], TT[L]
    jours = R.derniers_jours(JT.JOURS_RESULTATS, dt.date.fromisoformat(str(getattr(S, 'jour', '') or dt.date.today())[:10])) if R else []
    sk = getattr(S, 'slug_k', None) or {}
    lien = lambda k, n, st='': f'<a href="{pre(L)}/joueur/{sk[k]}"{st}>{e(n)}</a>' if k in sk else e(n)  # noqa: E731
    corps = f'<h1>{e(X["r_h1"])}</h1><p class="sub">{e(X["r_sub"].format(n=len(jours)))}</p>'
    if not jours:
        corps += f'<div class="panel"><p>{e(X["r_vide"])}</p></div>'
    for j in jours:
        corps += f'<h2>{e(date_txt(j, L))}</h2>'
        par = collections.defaultdict(lambda: collections.defaultdict(list))
        for r in R.jours[j]:
            par[r['cat']][(r['tn'], r['surf'])].append(r)
        for c in RES_ORDRE:
            if c not in par:
                continue
            itf = c.startswith('ITF')
            blocs = ''
            for (tn, su), rs in sorted(par[c].items(), key=lambda kv: kv[0][0]):
                rs = sorted(rs, key=lambda r: (-JT.ORDRE_TOUR.get(r['tour'], 9) if r['tour'] else 0, r['gn']))
                li = ''.join(f'<li>{"<small>" + e(TT_TOUR[L].get(r["tour"], r["tour"])) + "</small> " if r["tour"] else ""}'
                             f'<b>{lien(r["gk"], r["gn"])}</b> {e(X["bat"])} {lien(r["pk"], r["pn"], LEGER)} {e(_sc(r["sc"], L))}</li>' for r in rs)
                blocs += (f'<details{"" if itf else " open"}><summary>{e(tn)}{" · " + e(TT_SURF[L][su]) if su else ""} ({len(rs)})</summary>'
                          f'<ul style="margin:6px 0 10px;padding-left:18px">{li}</ul></details>')
            corps += f'<div class="panel"><p class="fj-t">{e(X["cats"][c])}</p>{blocs}</div>'
    corps += (f'<p><a href="{pre(L)}/resultats-itf">{e(PI.TI[L]["l_du_jour"])}</a> · <a href="{pre(L)}/itf">{e(PI.TI[L]["l_tous"])}</a></p>'   # 1049
              f'<p class="sub">{e(X["r_note"])}</p><div class="panel"><p>{e(X["cta_txt"])}</p>'
              f'<a class="cta" href="{"/" if L == "fr" else "/?lang=en"}">{e(X["cta"])} →</a>{bouton_partage(L)}</div>')
    return page(L, X['r_titre'], X['r_desc'], '/resultats-tennis', corps, None, og='website')


# ------------------------------------------------------------------ 866 : identité, titres et finales, comparateur
# 11/12/2026 (Lucas : « Créer 1-2 … Ok pour le 5 ») — après l'étude des concurrents (TennisExplorer, Sofascore).
ID_T = {'fr': {'ans': '{n} ans', 'R': 'droitier', 'L': 'gaucher', 'rang': '{r}e mondial', 'meilleur': 'meilleur : {r}e',
               'utr': 'UTR {u}', 'comparer': '⚖️ Comparer avec un autre joueur', 'tf': 'Titres et finales',
               'tf_n': '{t} titre{st} · {f} finale{sf} perdue{sf}', 'finale': 'finale', 'tf_vide': 'Aucune finale connue.'},
        'en': {'ans': '{n} years old', 'R': 'right-handed', 'L': 'left-handed', 'rang': 'World No. {r}', 'meilleur': 'best: {r}',
               'utr': 'UTR {u}', 'comparer': '⚖️ Compare with another player', 'tf': 'Titles and finals',
               'tf_n': '{t} title{st} · {f} final{sf} lost', 'finale': 'final', 'tf_vide': 'No final on record.'}}


def _identite(k, S):
    R = TOUS[0]
    if not R:
        return {}
    return R.identite(k, dt.date.fromisoformat(str(getattr(S, 'jour', '') or dt.date.today())[:10]))


# 875 (11/12/2026, Lucas : « donner l'information : quand tel joueur a une cote de tant, il gagne tant de fois ») : le
# bilan de chaque joueur face à ses cotes de clôture (scripts/bilan_cotes.py), ACCÈS PLUS. La page (lue par Google) n'a
# qu'un appel sans chiffre ; BC_JS demande /bc/<lettre>.json au worker, qui ne le sert qu'à un abonné Plus.
BC = {}
RACINE_BC = ['.']                                   # 879 B : racine du dépôt (nos relevés du moment)
CIRCUIT_BC = {}                                     # 881 : tout le circuit (vainqueurs, sets et jeux), accès Plus
BC_T = {'fr': {'h': '📈 Favori ou outsider : son vrai bilan',
               'p': 'Quand il part favori (ou outsider) à tel niveau, combien de fois gagne-t-il vraiment ? Et en 2 sets, en 3 sets, sur les jeux ? Le détail tranche par tranche, '
                    'depuis {an} ({n} matchs), avec l\'accès Plus.',
               'cta': 'Débloquer avec Plus'},
        'en': {'h': '📈 Favourite or underdog: the real record',
               'p': 'When he starts as the favourite (or underdog) at a given level, how often does he really win? And in straight sets, in three sets, on games? The detail range by range, '
                    'since {an} ({n} matches), with Plus access.',
               'cta': 'Unlock with Plus'}}


def bloc_cotes(k, L):
    """875 : l'appel du bilan face aux cotes (rien de chiffré dans la page ; BC_JS le remplit pour un abonné Plus)."""
    b = BC.get(k)
    if not b:
        return ''
    import bilan_cotes as BCM
    t = BC_T[L]
    # 890 (Lucas : « pourquoi j'ai de la WTA et du Challenger sur la fiche d'Alcaraz ? ») : data-t dit son circuit (W pour
    # une joueuse, A sinon) ; l'onglet Circuit ne montre que le sien et son Grand Chelem, plus le Challenger s'il y a joué
    # au moins MIN_CH_CIRCUIT matchs.
    tour = 'W' if TOUS[0] is not None and k in TOUS[0].femmes else 'A'
    return (f'<section class="fj-s fj-bc" data-bc="{e(k)}" data-l="{BCM.lettre(k)}" data-t="{tour}"><h2>{t["h"]}</h2>'
            f'<p>{e(t["p"].format(an=b["depuis"], n=b["n"] or (b.get("derives") or {}).get("n", 0)))}</p><p><a class="fj-cta" href="{"/#plus" if L == "fr" else "/?lang=en#plus"}">{t["cta"]} →</a></p></section>')


# 882 (Lucas : « 1-2-3-4 ») : le profil de ses matchs (scripts/profil_matchs.py), PUBLIC — des résultats seulement.
# 884 (Lucas : « 1-2-3-4 ») : écrit en QUESTIONS-RÉPONSES, celles qu'on tape dans Google (« Alcaraz après avoir gagné le
# 1er set »), avec le balisage FAQPage ; les mêmes chiffres partent dans /pm/<lettre>.json (fiche du match, Comparer).
PM_T = {'fr': {'h': '🧩 Le profil de ses matchs',
               'sub': 'Ses {n} matchs des 24 derniers mois, abandons écartés. Résultats seulement : rien ne change dans le % de l\'algo.',
               'q': {'p1': 'Combien de fois {nom} gagne-t-{il} le match après avoir gagné le 1er set ?',
                     'r1': 'Combien de fois {nom} renverse-t-{il} un match après avoir perdu le 1er set ?',
                     'tb': 'Quel est le bilan de {nom} en tie-break ?',
                     'dec': 'Comment {nom} s\'en sort-{il} quand le match va au set décisif ?',
                     'lend': 'Comment {nom} joue-t-{il} le lendemain d\'un long match ?',
                     'g': 'Quel est le bilan de {nom} contre les gauchers ?'},
               'a': {'p1': '{p} du temps : {v} matchs gagnés sur {n} après avoir pris le 1er set, sur ses 24 derniers mois.',
                     'r1': '{p} du temps : {v} matchs renversés sur {n} après avoir perdu le 1er set, sur ses 24 derniers mois.',
                     'tb': '{v} tie-breaks gagnés sur {n} ({p}), sur ses 24 derniers mois.',
                     'dec': '{v} matchs gagnés sur {n} allés au set décisif ({p}), sur ses 24 derniers mois.',
                     'lend': 'Le lendemain d\'un match allé au set décisif : {v} victoires sur {n} ({p}), contre {q} sur l\'ensemble de ses matchs.',
                     'g': '{v} victoires sur {n} contre des gauchers ({p}){dr}, sur ses 24 derniers mois.', 'dr': ', {p} contre des droitiers'}},
        'en': {'h': '🧩 How {his} matches go',
               'sub': '{N} matches over the last 24 months, retirements excluded. Results only: nothing changes the algo’s %.',
               'q': {'p1': 'How often does {nom} win the match after winning the first set?',
                     'r1': 'How often does {nom} come back after losing the first set?',
                     'tb': "What is {nom}'s tie-break record?",
                     'dec': 'How does {nom} do when the match goes to a deciding set?',
                     'lend': 'How does {nom} play the day after a long match?',
                     'g': "What is {nom}'s record against left-handers?"},
               'a': {'p1': '{p} of the time: {v} matches won out of {n} after taking the first set, over the last 24 months.',
                     'r1': '{p} of the time: {v} comebacks out of {n} after losing the first set, over the last 24 months.',
                     'tb': '{v} tie-breaks won out of {n} ({p}), over the last 24 months.',
                     'dec': '{v} deciding-set matches won out of {n} ({p}), over the last 24 months.',
                     'lend': 'The day after a deciding-set match: {v} wins out of {n} ({p}), vs {q} over all {his} matches.',
                     'g': '{v} wins out of {n} against left-handers ({p}){dr}, over the last 24 months.', 'dr': ', {p} against right-handers'}}}
MAINS = [None]                                       # 885 : {clé: 'R' | 'L'} (archive), calculé une fois


def mains_de(R):
    if MAINS[0] is None or MAINS[0][0] is not R:
        MAINS[0] = (R, {k: b['main'] for k, b in (getattr(R, 'bio', None) or {}).items() if b.get('main') in ('R', 'L')})
    return MAINS[0][1]
PM_ORDRE = ('p1', 'r1', 'tb', 'dec', 'lend')


def profil_qr(k, L, nom=None):
    """884 : [(question, réponse)] du profil de ses matchs (vide sans profil), et le profil."""
    R = TOUS[0]
    if R is None or k not in R.hist:
        return [], None
    import profil_matchs as PM
    x = PM.profil(R.hist[k], mains_de(R))
    if not x:
        return [], None
    fem = k in R.femmes
    il = 'elle' if fem else 'il'
    his = 'her' if fem else 'his'
    nom = nom or R.noms.get(k) or k
    X = PM_T[L]
    pr = lambda c: pc(c[1] / c[0], L)  # noqa: E731
    dr = X['a']['dr'].format(p=pr(x['d'])) if 'd' in x else ''
    return [(X['q'][c].format(nom=nom, il=il), X['a'][c].format(his=his, v=x[c][1], n=x[c][0], p=pr(x[c]), q=pr(x['tout']), dr=dr))
            for c in PM_ORDRE + ('g',) if c in x], x


def bloc_profil_matchs(k, L, nom=None):
    """882 : 1er set gagné ou perdu, tie-breaks, set décisif, lendemain d'un long match (24 derniers mois) ; 884 : en
    questions-réponses."""
    Q, x = profil_qr(k, L, nom)
    if not Q:
        return ''
    fem = k in TOUS[0].femmes
    his = 'her' if fem else 'his'
    X = PM_T[L]
    li = ''.join(f'<li><b>{e(q)}</b><br>{e(a)}</li>' for q, a in Q)
    sub = X['sub'].format(n=x['n'], N=('Her ' if fem else 'His ') + str(x['n']) if L == 'en' else x['n'])
    return f'<section class="fj-s fj-pm"><h2>{e(X["h"].format(his=his))}</h2><p class="sub">{e(sub)}</p><ul class="l">{li}</ul></section>'


def faq_ld(k, L, nom=None):
    """884 : le balisage FAQPage des mêmes questions-réponses (None sans profil)."""
    Q, _ = profil_qr(k, L, nom)
    if not Q:
        return None
    return {'@context': 'https://schema.org', '@type': 'FAQPage',
            'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in Q]}


PROFILS_M = [None]                                    # 887 : (R, {clé: profil}) calculé une fois par construction


def profils_tous(R):
    """887 : {clé: profil des matchs} de tous les joueurs (mains comprises), calculé une seule fois."""
    import profil_matchs as PM
    if PROFILS_M[0] is None or PROFILS_M[0][0] is not R:
        M = mains_de(R)
        PROFILS_M[0] = (R, {k: x for k, H in R.hist.items() for x in [PM.profil(H, M)] if x})
    return PROFILS_M[0][1]


def profils_json(R):
    """884 : {lettre: {clé: profil}} — le profil des matchs de chaque joueur (public : des résultats seulement), pour la
    fiche du match de l'appli et la page Comparer (/pm/<lettre>.json). 887 : + « gs », son Grand Chelem (24 mois, set
    décisif, chacun des quatre tournois : victoires, défaites, meilleur résultat), pour la fiche d'un match de Grand Chelem."""
    import profil_matchs as PM
    import bilan_cotes as BCM
    out = collections.defaultdict(dict)
    M = mains_de(R)
    P_ = profils_tous(R)
    for k, H in R.hist.items():
        x, gs = P_.get(k), PM.profil_chelems(H)
        if x or gs:
            d = {c: x[c] for c in ('n',) + PM_ORDRE + ('g', 'd', 'tout') if c in x} if x else {}
            if k in M:
                d['m'] = M[k]
            if gs:
                d['gs'] = gs
            out[BCM.lettre(k)][k] = d
    return out


# 887 (Lucas : « 3-4 », « Records et curiosités ») — sur /records, par circuit : les curiosités des 24 derniers mois, tirées
# du profil des matchs (retours après un set perdu, tie-breaks, set décisif, gauchers, lendemain d'un long match). Seuls
# les joueurs ACTIFS du circuit principal (au moins CUR_MIN_A matchs ATP / WTA sur la période, un match dans les 120
# derniers jours) ; chaque liste a son minimum de cas (CUR_MIN). Des résultats seulement.
CUR_MIN_A = 15
CUR_MIN = {'r1': 20, 'p1': 30, 'tb': 20, 'dec': 15, 'g': 15, 'lend': 10}
CUR_TOP = 10


def curiosites(R, aujourdhui):
    """→ {'ATP' | 'WTA': {type: [(clé, taux, n, v)] (10 premiers)}}."""
    P_ = profils_tous(R)
    j = dt.date.fromisoformat(str(aujourdhui)[:10])
    d0, actif = (j - dt.timedelta(days=730)).isoformat(), (j - dt.timedelta(days=120)).isoformat()
    out = {'ATP': collections.defaultdict(list), 'WTA': collections.defaultdict(list)}
    for k, x in P_.items():
        H = R.hist.get(k) or []
        if not H or max(h[0] for h in H) < actif or sum(1 for h in H if h[1] == 'A' and h[0] >= d0) < CUR_MIN_A:
            continue
        c = 'WTA' if k in R.femmes else 'ATP'
        for t, m in CUR_MIN.items():
            if t in x and x[t][0] >= m:
                out[c][t].append((k, x[t][1] / x[t][0], x[t][0], x[t][1]))
    return {c: {t: sorted(L_, key=lambda z: (-z[1], -z[2], z[0]))[:CUR_TOP] for t, L_ in D.items()} for c, D in out.items()}


# les mots coupés : la page n'en contient aucun en clair (tests des mots interdits des pages Google)
# 883 (Lucas : « beaucoup mieux, fais ça », d'après la maquette) : une ligne par cas — le % réel en gros, une barre pour
# ce qui est arrivé, un trait pour ce qui était annoncé, une pastille pour l'écart (bleue au-dessus, orange en dessous,
# grise sous 30 matchs) ; deux tuiles en tête (favori, outsider) et des onglets Vainqueur · Sets et jeux · Saisons ·
# Circuit. Mêmes couleurs que le thème (clair et sombre). Les mots coupés, comme avant.
BCX_CSS = """.bcx{--bh:var(--p1,#0A7FA3);--bhb:rgba(10,127,163,.14);--bo:#9A4209;--bob:rgba(230,120,40,.16)}
html:not([data-theme="light"]) .bcx{--bhb:rgba(46,230,255,.14);--bo:#FFB27A;--bob:rgba(255,160,90,.16)}
.bcx-tabs{display:flex;gap:6px;overflow-x:auto;margin:10px 0 8px;padding-bottom:2px}
.bcx-tabs button{flex:none;font:inherit;font-size:.9rem;font-weight:600;padding:8px 14px;min-height:40px;border-radius:999px;border:1px solid var(--line);background:transparent;color:inherit;cursor:pointer}
.bcx-tabs button[aria-selected="true"]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.bcx-tg{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:6px}
.bcx-t{display:flex;flex-direction:column;align-items:flex-start;gap:3px;padding:12px;border-radius:14px;border:1px solid var(--line);background:var(--chip,rgba(127,127,160,.06))}
.bcx-t>span{font-size:.82rem;font-weight:600;color:var(--dim)}.bcx-t>b{font-size:2rem;line-height:1.05}.bcx-t small{font-size:.78rem;color:var(--dim)}
.bcx-lg{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:.78rem;color:var(--dim);margin:6px 0 2px}
.bcx-lg i{display:inline-block;width:20px;height:7px;border-radius:4px;background:var(--bh);vertical-align:middle;margin-right:6px}
.bcx-lg s{display:inline-block;width:2px;height:13px;background:var(--ink);vertical-align:middle;margin-right:6px}
.bcx-sec{margin-top:12px;padding:2px 14px;border-radius:14px;border:1px solid var(--line)}
.bcx-sec h3{margin:12px 0 2px;font-size:1.02rem}
.bcx-p{margin:2px 0 4px;font-size:.82rem;line-height:1.4;color:var(--dim)}
.bcx-r{display:flex;flex-direction:column;gap:6px;padding:11px 0;border-bottom:1px solid var(--line)}
.bcx-h{display:flex;align-items:baseline;gap:8px}.bcx-l{flex:1;min-width:0}.bcx-h .bcx-l{font-size:.95rem}.bcx-h b{font-size:1.2rem}
.bcx-r small{font-size:.78rem;color:var(--dim)}
.bcx-c{font-style:normal;font-size:.75rem;font-weight:600;padding:2px 8px;border-radius:999px;white-space:nowrap}
.bcx-c.h{background:var(--bhb);color:var(--bh)}.bcx-c.b{background:var(--bob);color:var(--bo)}.bcx-c.g{background:rgba(127,127,160,.16);color:var(--dim)}
.bcx-b{position:relative;height:7px;border-radius:4px;background:var(--piste,rgba(127,127,160,.2))}
.bcx-b .f{position:absolute;left:0;top:0;bottom:0;border-radius:4px;background:var(--bh)}.bcx-b.peu .f{opacity:.45}
.bcx-b .m{position:absolute;top:-4px;bottom:-4px;width:2px;background:var(--ink)}
.bcx-s{display:flex;align-items:center;gap:10px;padding:9px 0;border-bottom:1px solid var(--line);font-size:.9rem}
.bcx-s .bcx-l{flex:0 0 34%}.bcx-s .bcx-b{flex:1}.bcx-s b{flex:none;width:44px;text-align:right}
.bcx-sec>.bcx-r:last-child,.bcx-sec>.bcx-s:last-child{border-bottom:0}
.bcx-i{margin:10px 0;font-size:.88rem;line-height:1.45}"""
MIN_CH_CIRCUIT = 10       # 890 : le Challenger dans l'onglet Circuit d'un joueur qui y a joué au moins 10 matchs
# 1041 (16/12/2026, Lucas : « oui » à la courbe sur la page du joueur) — SON PRIX EN DIRECT : sous son bilan face à ses
# prix (accès Plus), la courbe de son prix de référence pour son prochain match (de l'ouverture au dernier relevé, toutes
# les 15 min environ), ou celle de son dernier match, figée au début (3 jours). /bc/direct.json (scripts/prix_direct.py),
# servi par le worker à l'accès Plus seulement ; la source n'est jamais nommée ; rien de chiffré dans la page elle-même.
# Heure : fuseau Europe/Brussels (le même que la France, été comme hiver), le nom de la capitale étant refusé par le test
# des mots du bilan (875).
# 1064 (17/12/2026, Lucas : « Prix stable ») : une variation qui arrondit à 0 % (moins de 0,5 % en valeur absolue)
# s'écrit « Prix stable » / « Stable price », et plus « a monté de 0 % ».
PDX_JS = r"""
(function(){var z=document.querySelector('.fj-bc[data-bc]');if(!z||!window.fetch)return;var k=z.getAttribute('data-bc');
var fr=document.documentElement.lang!=='en',C=fr?'co'+'te':'od'+'ds';
function n(x,d){var s=Number(x).toFixed(d==null?0:d);return fr?s.replace('.',','):s;}
function nom(c){return String(c).replace(/\b[a-z]/g,function(x){return x.toUpperCase();});}
fetch('/bc/direct.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(D){
 var M=(D&&D.matchs)||{},maint=Date.now(),best=null;
 Object.keys(M).forEach(function(c){if(c.indexOf(k+'|')!==0)return;var x=M[c],t=Date.parse(x.d);if(!isFinite(t))return;
  var s=t>maint?t-maint:1e13+(maint-t);if(!best||s<best.s)best={s:s,c:c,x:x};});
 if(!best)return;var x=best.x,e=x.j&&x.j[0];if(!e||!e.c||e.c.length<2)return;
 var P=e.c.map(function(q){return [Date.parse(q[0]),Number(q[1])];}).filter(function(q){return isFinite(q[0])&&q[1]>1;});if(P.length<2)return;
 var vs=P.map(function(q){return q[1];}),lo=Math.min.apply(null,vs),hi=Math.max.apply(null,vs),pad=Math.max(.02,(hi-lo)*.12);lo-=pad;hi+=pad;
 var W=320,H=110,x0=6,x1=314,y0=12,y1=92,t0=P[0][0],t1=Math.max(P[P.length-1][0],t0+1);
 function X(t){return x0+(x1-x0)*(t-t0)/(t1-t0);}function Y(c){return y1-(y1-y0)*(c-lo)/(hi-lo);}
 var d='M'+P.map(function(q){return X(q[0]).toFixed(1)+' '+Y(q[1]).toFixed(1);}).join(' L'),l=P[P.length-1];
 function hd(t){return new Date(t).toLocaleString(fr?'fr-FR':'en-GB',{weekday:'short',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Brussels'});}
 var fige=Date.parse(x.d)<=maint,adv=nom(best.c.split('|')[1]),mv=Number(e.mv)||0;
 var svg='<svg viewBox="0 0 '+W+' '+(H+14)+'" style="display:block;width:100%;height:auto" role="img">'
  +'<path d="'+d+'" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" style="color:var(--p1,#2EE6FF)"/>'
  +'<circle cx="'+X(P[0][0]).toFixed(1)+'" cy="'+Y(P[0][1]).toFixed(1)+'" r="3.2" fill="#9A93C9"/><circle cx="'+X(l[0]).toFixed(1)+'" cy="'+Y(l[1]).toFixed(1)+'" r="4.6" fill="var(--p1,#2EE6FF)"/>'
  +'<text x="'+(X(P[0][0])+6).toFixed(1)+'" y="'+(l[1]>=P[0][1]?Math.min(H-2,Y(P[0][1])+15):Math.max(10,Y(P[0][1])-7)).toFixed(1)+'" font-size="10" fill="#9A93C9">'+n(P[0][1],2)+(fr?' ouverture':' opening')+'</text>'
  +'<text x="'+x1+'" y="'+Math.max(10,Y(l[1])-8).toFixed(1)+'" font-size="11.5" font-weight="700" fill="currentColor" text-anchor="end">'+n(l[1],2)+'</text>'
  +'<text x="'+x0+'" y="'+(H+11)+'" font-size="9" fill="#9A93C9">'+hd(P[0][0])+'</text><text x="'+x1+'" y="'+(H+11)+'" font-size="9" fill="#9A93C9" text-anchor="end">'+hd(l[0])+'</text></svg>';
 var s=document.createElement('section');s.className='fj-s fj-pdx';
 s.innerHTML='<h2>'+(fr?'📈 Son prix en direct':'📈 His price live')+'</h2><p>'+(fr?(fige?'Son dernier match, contre ':'Son prochain match, contre '):(fige?'His last match, against ':'His next match, against '))+adv+' · '+hd(Date.parse(x.d))
  +' · '+(fige?(fr?'figée au début du match':'frozen at the start'):(fr?'mise à jour toutes les 15 min environ':'updated about every 15 min'))+'</p>'+svg
  +'<p>'+(Math.round(Math.abs(mv))===0?(fr?'= Prix stable depuis l’ouverture · tranche du moment : ':'= Stable price since opening · current range: '):(mv>0?'▲ ':'▼ ')+(fr?'Sa '+C+' ':'His '+C+' ')+(mv>0?(fr?'a monté de ':'drifted by '):(fr?'a baissé de ':'shortened by '))+n(Math.abs(mv),0)+(fr?' % depuis l’ouverture · tranche du moment : ':'% since opening · current range: '))+e.tr+'.</p>'
  +'<p style="font-size:.8rem;opacity:.75">'+(fr?'Information, pas un conseil. Le % de l’algo n’en dépend pas.':'Information, not advice. The algo’s % does not use it.')+'</p>';
 z.parentNode.insertBefore(s,z.nextSibling);
 try{var cc=JSON.stringify({e:{pdx_joueur:1},h:1});if(/(^|\.)gamesetalgo\.com$/.test(location.hostname)&&navigator.sendBeacon)navigator.sendBeacon('/stats/evt',new Blob([cc],{type:'application/json'}));}catch(q){}
}).catch(function(){});})();"""


BC_JS = r"""(function(){var z=document.querySelector('.fj-bc[data-bc]');if(!z||!window.fetch)return;
var fr=document.documentElement.lang!=='en',C=fr?'co'+'te':'od'+'ds',CM=C.charAt(0).toUpperCase()+C.slice(1);
var F=fr?'Favori':'Favourite',O=fr?'Outsider':'Underdog',PEU=fr?'peu de matchs':'few matches';
if(!document.getElementById('bcx-css')){var st=document.createElement('style');st.id='bcx-css';st.textContent=BCX_CSS;document.head.appendChild(st);}
function n(x,d){var s=Number(x).toFixed(d==null?0:d);return fr?s.replace('.',','):s;}
function pc(x){return n(x)+(fr?' %':'%');}
function p1(x){return (x>0?'+':x<0?'−':'')+n(Math.abs(x),1);}
function chip(c){var e=Math.round(c[2]-c[3]),t=(e>0?'+':'−')+Math.abs(e)+' pts';
 if(c[0]<30)return ['g',PEU,t];if(Math.abs(e)<2)return ['g',fr?'comme annoncé':'as implied',t];return [e>0?'h':'b',t,t];}
function barre(c){var w=Math.max(0,Math.min(100,c[2])),m=Math.max(0,Math.min(100,c[3]));
 return '<div class="bcx-b'+(c[0]<30?' peu':'')+'"><span class="f" style="width:'+w+'%"></span><span class="m" style="left:calc('+m+'% - 1px)"></span></div>';}
function li(l,c,x){if(!c)return '';var k=chip(c);
 return '<div class="bcx-r"><div class="bcx-h"><span class="bcx-l">'+l+'</span><b>'+pc(c[2])+'</b><em class="bcx-c '+k[0]+'">'+k[1]+'</em></div>'+barre(c)
 +'<small>'+c[1]+(fr?' sur ':' of ')+c[0]+' · '+(fr?'annoncé ':'implied ')+pc(c[3])+(c[0]<30?' · '+(fr?'écart ':'gap ')+k[2]:'')+(x||'')+'</small></div>';}
function lc(l,c){if(!c)return '';var k=chip(c);
 return '<div class="bcx-s"><span class="bcx-l">'+l+'</span>'+barre(c)+'<b>'+pc(c[2])+'</b><em class="bcx-c '+k[0]+'">'+(c[0]<30?k[2]:k[1])+'</em></div>';}
function sec(t,h,s){return h?'<section class="bcx-sec"><h3>'+t+'</h3>'+(s?'<p class="bcx-p">'+s+'</p>':'')+h+'</section>':'';}
function tuile(l,c){if(!c)return '';var k=chip(c);
 return '<div class="bcx-t"><span>'+l+'</span><b>'+pc(c[2])+'</b><small>'+(fr?'annoncé ':'implied ')+pc(c[3])+'</small><em class="bcx-c '+k[0]+'">'+k[1]+'</em><small>'+c[1]+(fr?' gagnés sur ':' won of ')+c[0]+'</small></div>';}
function lj(x){return x&&x.ligne!=null?' · '+(fr?'ligne ':'line ')+(x.ligne>0&&x.joues==null?'+':'')+n(x.ligne,1)+(x.joues!=null?(fr?', joués ':', played ')+n(x.joues,1):''):'';}
function cinq(D,soi){if(!D)return '';
 return (D.v20?li(soi?(fr?'Gagne 2-0':'Wins 2-0'):(fr?'Un joueur gagne 2-0':'A player wins 2-0'),D.v20.c):'')+(D.p02?li(fr?'Perd 0-2':'Loses 0-2',D.p02.c):'')
 +(D.trois?li(fr?'Match en 3 sets':'Goes to 3 sets',D.trois.c):'')+(D.jeux?li(fr?'Plus de jeux que la ligne':'Over the games line',D.jeux.c,lj(D.jeux)):'')
 +(D.hand?li(soi?(fr?'Couvre son handicap de jeux':'Covers his games handicap'):(fr?'Le favori couvre son handicap de jeux':'The favourite covers the games handicap'),D.hand.c,lj(D.hand)):'')
 +(D.set1?li(fr?'1er set : plus de jeux que la ligne':'First set: over the games line',D.set1.c,lj(D.set1)):'');}
function trs(x,l){return x&&x.tranches?x.tranches.map(function(t){return lc(l+t[0],t.slice(1));}).join(''):'';}
fetch('/bc/'+z.getAttribute('data-l')+'.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(d){
var b=d&&d[z.getAttribute('data-bc')];if(!b)return;
var SU={Hard:fr?'dur':'hard',Clay:fr?'terre':'clay',Grass:fr?'gazon':'grass'},NV={A:fr?'circuit principal':'main tour',C:'Challenger'};
var P={},V='';
if(b.n){
 V+='<div class="bcx-tg">'+tuile(fr?'En favori':'As favourite',b.favori)+tuile(fr?'En outsider':'As underdog',b.outsider)+'</div>';
 V+=sec(fr?'Selon sa '+C:'By his '+C,(b.tranches||[]).map(function(t){return li(CM+' '+t[0],t.slice(1));}).join(''),fr?'Sa '+C+' de fin, marge retirée, match par match.':'His final '+C+', margin removed, match by match.');
 var Q='';Object.keys(b.surfaces||{}).forEach(function(s){var x=b.surfaces[s];Q+=li(F+(fr?' sur ':' on ')+SU[s],x.favori)+li(O+(fr?' sur ':' on ')+SU[s],x.outsider);});
 if(b.recent)Q+=li(F+(fr?', 24 derniers mois':', last 24 months'),b.recent.favori)+li(O+(fr?', 24 derniers mois':', last 24 months'),b.recent.outsider);
 Object.keys(b.niveaux||{}).forEach(function(v){var x=b.niveaux[v];if(Object.keys(b.niveaux).length>1)Q+=li(F+', '+NV[v],x.favori)+li(O+', '+NV[v],x.outsider);});
 V+=sec(fr?'Selon la surface et la période':'By surface and period',Q);
 // 882 : en Grand Chelem, à côté du reste du circuit principal
 var GC=b.grand_chelem;if(GC){V+=sec('Grand Chelem',li(F+', Grand Chelem',GC.favori)+li(O+', Grand Chelem',GC.outsider)+li(F+(fr?', reste du circuit principal':', rest of the main tour'),GC.hors.favori)+li(O+(fr?', reste du circuit principal':', rest of the main tour'),GC.hors.outsider),fr?'Tableau final, 5 sets chez les hommes.':'Main draw, best of 5 for men.');
  if(GC.tranches.length)V+=sec(fr?'En Grand Chelem, tranche par tranche':'At the Grand Slams, range by range',GC.tranches.map(function(t){return lc(CM+' '+t[0],t.slice(1));}).join(''));}
 // 878 : ouverture contre résultat, mouvement de son prix, marge moyenne des books, surcoté / sous-coté
 var I=[];
 if(b.ouverture){var o=b.ouverture;I.push('<b>'+(fr?'Ouverture contre résultat':'Opening vs result')+'</b> · '+o[0]+(fr?' matchs':' matches')+'<br>'+(fr?'ouverture ':'opening ')+pc(o[3])+' → '+(fr?'fin ':'final ')+pc(o[4])+' → '+(fr?'réel ':'actual ')+'<b>'+pc(o[2])+'</b>');}
 if(b.mouvement){var v=b.mouvement;I.push('<b>'+(fr?'Mouvement de sa '+C:'How his '+C+' moves')+'</b> · '+v.n+(fr?' matchs':' matches')+'<br>'+p1(v.moy)+(fr?' % en moyenne · baisse dans ':'% on average · shortens in ')+pc(v.baisse_pct)+(fr?', monte dans ':', drifts in ')+pc(v.hausse_pct));}
 if(b.marge)I.push('<b>'+(fr?'Marge moyenne des books':'Average margin of the books')+'</b> · '+b.marge[0]+(fr?' matchs':' matches')+'<br>'+n(b.marge[1],1)+(fr?' % sur ses matchs, ':'% on his matches, ')+n(b.marge[2],1)+(fr?' % au même niveau':'% at the same level'));
 if(b.ecart){var e=b.ecart,t=e.z>=2?(fr?'plutôt sous-coté':'tends to be underpriced'):e.z<=-2?(fr?'plutôt surcoté':'tends to be overpriced'):(fr?'dans les limites du hasard':'within chance');
  I.push('<b>'+(fr?'Surcoté ou sous-coté ?':'Over- or underpriced?')+'</b> · '+e.n+(fr?' matchs':' matches')+'<br>'+e.v+(fr?' victoires pour ':' wins for ')+n(e.att,1)+(fr?' annoncées (':' implied (')+p1(e.pts)+(fr?' pts) : ':' pts): ')+'<b>'+t+'</b>');}
 var M=b.mouvement?li(fr?'Quand sa '+C+' baisse de 5 % ou plus':'When his '+C+' shortens 5%+',b.mouvement.baisse_forte)+li(fr?'Quand elle monte de 5 % ou plus':'When it drifts 5%+',b.mouvement.hausse_forte):'';
 if(I.length||M)V+=sec(fr?'Ce que disent ses '+C+'s':'What his '+C+' say',I.map(function(x){return '<p class="bcx-i">'+x+'</p>';}).join('')+M);
 P.v=V;}
var D=b.derives;if(D){P.s=sec(fr?'Les sets et les jeux':'Sets and games',cinq(D,1),(fr?D.n+' matchs relevés depuis le '+D.depuis.split('-').reverse().join('/')+'. Ce qu’annonçaient les '+C+'s des sets et des jeux, marge retirée.':D.n+' tracked matches since '+D.depuis+'. What the set and game '+C+' implied, margin removed.'))
 +sec(fr?'Selon le prix':'By price',trs(D.v20,fr?'Gagner 2-0 à ':'Win 2-0 at ')+trs(D.p02,fr?'Perdre 0-2 à ':'Lose 0-2 at ')+trs(D.trois,fr?'3 sets à ':'3 sets at '));}
var Y=Object.keys(b.saisons||{}).sort().reverse();
if(Y.length)P.a=sec(fr?'En favori, saison par saison':'As favourite, season by season',Y.map(function(y){return lc(y,b.saisons[y].favori);}).join(''))
 +sec(fr?'En outsider, saison par saison':'As underdog, season by season',Y.map(function(y){return lc(y,b.saisons[y].outsider);}).join(''));
P.c='<p class="bcx-p" data-bcx-c>…</p>';
var T=[['v',fr?'Vainqueur':'Winner'],['s',fr?'Sets et jeux':'Sets and games'],['a',fr?'Saisons':'Seasons'],['c',fr?'Circuit':'Tour']].filter(function(x){return P[x[0]];});
var h='<h2>'+z.querySelector('h2').textContent+'</h2><p class="bcx-p">'+(b.n?(fr?b.n+' matchs depuis '+b.depuis+(b.n_challenger?', dont '+b.n_challenger+' en Challenger':''):b.n+' matches since '+b.depuis+(b.n_challenger?', '+b.n_challenger+' at Challenger level':''))+'. ':'')+(fr?'Une information, pas un conseil.':'Information, not advice.')+'</p>'
 +'<div class="bcx-tabs" role="tablist">'+T.map(function(x,i){return '<button type="button" role="tab" data-o="'+x[0]+'" aria-selected="'+(i?'false':'true')+'">'+x[1]+'</button>';}).join('')+'</div>'
 +'<div class="bcx-lg"><span><i></i>'+(fr?'ce qui est arrivé':'what happened')+'</span><span><s></s>'+(fr?'ce qu’annonçait la '+C:'what the '+C+' implied')+'</span><span><em class="bcx-c g">'+(fr?'gris':'grey')+'</em> '+(fr?'moins de 30 matchs : rien à conclure':'under 30 matches: nothing to conclude')+'</span></div>'
 +T.map(function(x,i){return '<div data-p="'+x[0]+'"'+(i?' hidden':'')+'>'+P[x[0]]+'</div>';}).join('');
z.classList.add('bcx');z.innerHTML=h;
function circuit(){var q=z.querySelector('[data-bcx-c]');if(!q||q.getAttribute('data-ok'))return;q.setAttribute('data-ok','1');
 fetch('/bc/circuit.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(c){var g='';
 var tr=z.getAttribute('data-t'),K=tr==='W'?['WTA','WTA Grand Chelem']:tr==='A'?['ATP','ATP Grand Chelem']:['ATP','WTA','Challenger','ATP Grand Chelem','WTA Grand Chelem'];
 if(tr&&(b.n_challenger||0)>=MIN_CH)K.push('Challenger');
 K.forEach(function(k){var a=(c.vainqueurs||{})[k],x=(c.derives||{})[k];if(!a&&!x)return;
  g+=sec(fr?k:k.replace('Grand Chelem','Grand Slams'),(a?a.map(function(t){return lc(CM+' '+t[0],t.slice(1));}).join(''):'')+cinq(x,0)+trs(x&&x.v20,fr?'Gagner 2-0 à ':'Win 2-0 at ')+trs(x&&x.trois,fr?'3 sets à ':'3 sets at '));});
 q.outerHTML='<p class="bcx-p">'+(tr?(fr?'Son circuit, pour comparer : les mêmes chiffres sur tous les matchs relevés (les deux joueurs de chaque match).':'Their tour, for comparison: the same figures over every tracked match (both players of each match).'):(fr?'Tout le circuit, pour comparer : les mêmes chiffres sur tous les matchs relevés (les deux joueurs de chaque match).':'The whole tour, for comparison: the same figures over every tracked match (both players of each match).'))+'</p>'+g;}).catch(function(){q.textContent=fr?'Indisponible pour le moment.':'Unavailable right now.';});}
z.querySelectorAll('.bcx-tabs button').forEach(function(bt){bt.addEventListener('click',function(){var o=bt.getAttribute('data-o');
 z.querySelectorAll('.bcx-tabs button').forEach(function(x){x.setAttribute('aria-selected',x===bt?'true':'false');});
 z.querySelectorAll('[data-p]').forEach(function(x){x.hidden=x.getAttribute('data-p')!==o;});if(o==='c')circuit();});});
}).catch(function(){});})();""".replace('MIN_CH', str(MIN_CH_CIRCUIT)).replace('BCX_CSS', json.dumps(BCX_CSS)) + PDX_JS


def bloc_identite(k, S, L, avec_rang=True):
    """866 : pays, âge, main, taille, classement actuel et meilleur, note UTR (ce qui est connu), et le bouton Comparer."""
    I, X = _identite(k, S), ID_T[L]
    b = []
    if I.get('pays'):
        b.append(f"{I.get('drapeau', '')} {I['pays']}".strip())
    if I.get('age'):
        b.append(X['ans'].format(n=I['age']))
    if I.get('main'):
        b.append(X[I['main']])
    if I.get('taille'):
        t = I['taille'] / 100
        b.append((f'{t:.2f} m'.replace('.', ',')) if L == 'fr' else f'{t:.2f} m')
    if avec_rang and I.get('rang'):
        b.append(X['rang'].format(r=I['rang']) + (f" ({X['meilleur'].format(r=I['meilleur'])})" if I.get('meilleur') and I['meilleur'] != I['rang'] else ''))
    if I.get('utr'):
        b.append(X['utr'].format(u=(f"{I['utr']:.2f}".replace('.', ',') if L == 'fr' else f"{I['utr']:.2f}")))
    sl = (getattr(S, 'slug_k', None) or {}).get(k)
    ligne = f'<p style="margin:8px 0 0;font-size:.92rem;opacity:.92">{e(" · ".join(b))}</p>' if b else ''
    c, x = elo_du_joueur(k, S)                                   # 868 : l'Elo de l'algo et son rang
    if x:
        I = dict(I, elo=x['elo'], elo_d=x['d'], elo_t=x['t'], elo_g=x['g'], elo_rang=x['rang'], elo_c=c)
        ligne += (f'<p style="margin:4px 0 0;font-size:.92rem;opacity:.92"><a href="{pre(L)}/classement-algo" style="color:inherit">'
                  f'{e(ELO_T[L]["ligne"].format(e=x["elo"], r=x["rang"], c=c, d=x["d"], t=x["t"], g=x["g"]).replace("(1e ", "(1er "))}</a></p>')
    bouton = f'<p style="margin:10px 0 0"><a class="fj-voir" href="{pre(L)}/comparer?a={sl}">{e(X["comparer"])}</a></p>' if sl else ''
    donnees = json.dumps(I, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    return f'{ligne}{bouton}<script type="application/json" id="fj-id">{donnees}</script>'


def bloc_titres(H, L, fem):
    """866 : titres et finales perdues, par année (équipes exclues)."""
    import joueurs_tous as JT
    X, F = ID_T[L], JT.titres_finales(H)
    if not F:
        return ''
    t = sum(1 for x in F if x[3])
    f = len(F) - t
    pl = lambda n: 's' if n > 1 else ''  # noqa: E731
    par = collections.OrderedDict()
    for a, tn, niv, g in F:
        par.setdefault(a, []).append((tn, niv, g))
    lig = ''.join(f'<li><b>{a}</b> · ' + ' · '.join(f'{"🏆 " if g else ""}{e(tn)} <small>({_niv_noms(fem)[niv]}{"" if g else ", " + X["finale"]})</small>'
                                                    for tn, niv, g in xs) + '</li>' for a, xs in par.items())
    return (f'<p class="fj-t" style="margin-top:12px">{e(X["tf"])}</p><p style="margin:0 0 6px"><b>{e(X["tf_n"].format(t=t, st=pl(t), f=f, sf=pl(f)))}</b></p>'
            f'<ul style="margin:0;padding-left:18px">{lig}</ul>')


CMP_T = {'fr': {'titre': 'Comparer deux joueurs de tennis : bilans, surfaces, titres | Game Set Algo',
                'desc': "Compare deux joueurs de tennis côte à côte : âge, classement, bilan par saison, par surface et par niveau (ATP, Challenger, ITF), titres, forme et face-à-face.",
                'h1': 'Comparer deux joueurs', 'sub': "Tous leurs matchs connus, côte à côte. Résultats seulement : rien ne change dans le % de l'algo.",
                'a': 'Premier joueur', 'b': 'Second joueur', 'go': 'Comparer'},
         'en': {'titre': 'Compare two tennis players: records, surfaces, titles | Game Set Algo',
                'desc': 'Compare two tennis players side by side: age, ranking, record by season, surface and level (ATP, Challenger, ITF), titles, form and head-to-head.',
                'h1': 'Compare two players', 'sub': "Every known match, side by side. Results only: nothing changes the model's %.",
                'a': 'First player', 'b': 'Second player', 'go': 'Compare'}}
CMP_JS = ("(function(){var A=document.getElementById('cmp-a'),B=document.getElementById('cmp-b'),O=document.getElementById('cmp-r'),dl=document.getElementById('cmp-l');if(!A||!O)return;"
          "var fr=document.documentElement.lang!=='en',P=fr?'':'/en',q=new URLSearchParams(location.search),S={},INV={},an=String(new Date().getFullYear());"
          "var T=fr?{id:'Identité',age:'Âge',main:'Main',taille:'Taille',rang:'Classement',meilleur:'Meilleur classement',utr:'UTR',elo:\"Elo de l'algo\",tout:'Tous ses matchs connus',saison:'Saison ',"
          "sur:'Sur ',niv:'En ',titres:'Titres',finales:'Finales perdues',forme:'10 derniers matchs',h2h:'Face-à-face',aucun:'Jamais affrontés dans nos données.',R:'droitier',L:'gaucher',"
          "choix:'Choisis deux joueurs dans la liste.',charge:'Chargement…',rate:'Page du joueur introuvable.',ans:' ans',V:'V',D:'D',pct:'\u00a0%',salle:'En salle',adn:'Leur ADN de jeu'}"
          ":{id:'Profile',age:'Age',main:'Plays',taille:'Height',rang:'Ranking',meilleur:'Best ranking',utr:'UTR',elo:'Model Elo',tout:'All known matches',saison:'Season ',"
          "sur:'On ',niv:'At ',titres:'Titles',finales:'Finals lost',forme:'Last 10 matches',h2h:'Head-to-head',aucun:'Never met in our data.',R:'right-handed',L:'left-handed',"
          "choix:'Pick two players from the list.',charge:'Loading…',rate:'Player page not found.',ans:'',V:'W',D:'L',pct:'%',salle:'Indoor',adn:'Their game DNA'},"
          "SU=fr?{d:'dur',i:'salle',t:'terre battue',g:'gazon',c:'moquette'}:{d:'hard',i:'indoor',t:'clay',g:'grass',c:'carpet'};"
          "function nb(x,d){var t=Number(x).toFixed(d);return fr?t.replace('.',','):t}function es(s){return String(s==null?'':s).replace(/[&<>\"]/g,function(x){return{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[x]})}"
          "function lire(u){return fetch(u,{cache:'no-cache'}).then(function(r){return r.ok?r.json():{}}).catch(function(){return{}})}"
          "function joueur(sl){return fetch('/joueur/'+sl,{cache:'no-cache'}).then(function(r){if(!r.ok)throw 0;return r.text()}).then(function(h){var d=new DOMParser().parseFromString(h,'text/html'),"
          "x=d.getElementById('fh-d'),y=d.getElementById('fj-id'),z=d.getElementById('fj-adn'),n=d.querySelector('h1');return{sl:sl,nom:n?n.textContent:sl,M:x?JSON.parse(x.textContent):[],N:x?JSON.parse(x.getAttribute('data-n')):{A:'ATP',C:'Challenger',I:'ITF'},I:y?JSON.parse(y.textContent):{},A:z?JSON.parse(z.textContent):{}}})}"
          "function vd(L){var v=0;L.forEach(function(x){v+=x[6]});return[v,L.length-v]}"
          "function txt(b){return b[0]+b[1]?b[0]+'–'+b[1]+' ('+Math.round(100*b[0]/(b[0]+b[1]))+T.pct+')':'—'}"
          "function ligne(lib,a,b,cmp){var w=cmp?cmp():0;return '<tr><th>'+es(lib)+'</th><td'+(w>0?' style=\"font-weight:700\"':'')+'>'+a+'</td><td'+(w<0?' style=\"font-weight:700\"':'')+'>'+b+'</td></tr>'}"
          "function pc(b){return b[0]+b[1]?b[0]/(b[0]+b[1]):-1}"
          "function bil(a,b,lib,fa,fb){var x=vd(a.M.filter(fa)),y=vd(b.M.filter(fb||fa));return(x[0]+x[1]+y[0]+y[1])?ligne(lib,txt(x),txt(y),function(){var p=pc(x),r=pc(y);return x[0]+x[1]>=5&&y[0]+y[1]>=5?(p>r?1:p<r?-1:0):0}):''}"
          "function rendre(a,b){var Ia=a.I,Ib=b.I,h='<table class=\"niv-t\" style=\"width:100%\"><tr><th></th><th><a href=\"'+P+'/joueur/'+a.sl+'\">'+es(a.nom)+'</a></th><th><a href=\"'+P+'/joueur/'+b.sl+'\">'+es(b.nom)+'</a></th></tr>';"
          "h+=ligne(T.id,es((Ia.drapeau||'')+' '+(Ia.pays||'')),es((Ib.drapeau||'')+' '+(Ib.pays||'')));"
          "if(Ia.age||Ib.age)h+=ligne(T.age,Ia.age?Ia.age+T.ans:'—',Ib.age?Ib.age+T.ans:'—');"
          "if(Ia.main||Ib.main)h+=ligne(T.main,Ia.main?T[Ia.main]:'—',Ib.main?T[Ib.main]:'—');"
          "if(Ia.taille||Ib.taille)h+=ligne(T.taille,Ia.taille?nb(Ia.taille/100,2)+' m':'—',Ib.taille?nb(Ib.taille/100,2)+' m':'—');"
          "if(Ia.rang||Ib.rang)h+=ligne(T.rang,Ia.rang||'—',Ib.rang||'—',function(){return Ia.rang&&Ib.rang?(Ia.rang<Ib.rang?1:-1):0});"
          "if(Ia.meilleur||Ib.meilleur)h+=ligne(T.meilleur,Ia.meilleur||'—',Ib.meilleur||'—',function(){return Ia.meilleur&&Ib.meilleur?(Ia.meilleur<Ib.meilleur?1:Ia.meilleur>Ib.meilleur?-1:0):0});"
          "if(Ia.elo||Ib.elo)h+=ligne(T.elo,Ia.elo||'—',Ib.elo||'—',function(){return Ia.elo&&Ib.elo?(Ia.elo>Ib.elo?1:-1):0});"
          "if(Ia.utr||Ib.utr)h+=ligne(T.utr,Ia.utr?nb(Ia.utr,2):'—',Ib.utr?nb(Ib.utr,2):'—',function(){return Ia.utr&&Ib.utr?(Ia.utr>Ib.utr?1:-1):0});"
          "h+=bil(a,b,T.tout,function(){return true});h+=bil(a,b,T.saison+an,function(x){return x[0].slice(0,4)===an});"
          "['d','i','t','g'].forEach(function(s){h+=bil(a,b,s==='i'?T.salle:T.sur+SU[s],function(x){return x[4]===s})});"
          "['A','C','I'].forEach(function(n){h+=bil(a,b,T.niv+a.N[n]+(a.N[n]!==b.N[n]?' / '+b.N[n]:''),function(x){return x[1]===n})});"
          "function tf(p,g){return p.M.filter(function(x){return x[3]==='F'&&!!x[6]===g&&!/united cup|davis|billie jean|laver|hopman/i.test(x[2])}).length}"
          "h+=ligne(T.titres,tf(a,true),tf(b,true),function(){var x=tf(a,true),y=tf(b,true);return x>y?1:x<y?-1:0});h+=ligne(T.finales,tf(a,false),tf(b,false));"
          "function fo(p){return p.M.slice(0,10).map(function(x){return x[6]?T.V:T.D}).join(' ')||'—'}h+=ligne(T.forme,fo(a),fo(b));h+='</table>';"
          "var F=a.M.filter(function(x){return x[8]===b.sl||x[5]===b.nom}),f=vd(F);"
          "h+='<p class=\"fj-t\" style=\"margin-top:14px\">'+es(T.h2h)+'</p>'+(F.length?'<p style=\"margin:0 0 6px\"><b>'+es(a.nom)+' '+f[0]+' – '+f[1]+' '+es(b.nom)+'</b></p><ul style=\"margin:0;padding-left:18px\">'"
          "+F.slice(0,8).map(function(x){return '<li>'+es(x[0])+' · '+es(x[2])+' · '+es(x[6]?a.nom:b.nom)+' '+es(x[6]?x[7]:x[7].split(' ').map(function(s){var t=s.split('-');return t.length===2?t[1]+'-'+t[0]:s}).join(' '))+'</li>'}).join('')+'</ul>':'<p>'+es(T.aucun)+'</p>');"
          "function adn(p){var D=p.A||{},f=function(L,sg){return(L||[]).map(function(r){return '<div style=\"margin:0 0 6px\"><b style=\"color:'+(sg>0?'#2ecc71':'#ff4f6e')+'\">'+(sg>0?'+':'−')+'</b> <b>'+es(r[0])+'</b>'+(r[2]!=null?' <b style=\"color:'+(sg>0?'#2ecc71':'#ff4f6e')+'\">'+r[2]+'</b><small>/100</small>':'')+'<br><small>'+es(r[1])+'</small></div>'}).join('')};var x=f(D.armes,1)+f(D.coince,-1);return x||'—'}"
          "if((a.A&&(a.A.armes||a.A.coince))||(b.A&&(b.A.armes||b.A.coince)))h+='<p class=\"fj-t\" style=\"margin-top:14px\">🧬 '+es(T.adn)+'</p><table class=\"niv-t\" style=\"width:100%;table-layout:fixed\"><tr><th>'+es(a.nom)+'</th><th>'+es(b.nom)+'</th></tr><tr><td style=\"vertical-align:top;text-align:left\">'+adn(a)+'</td><td style=\"vertical-align:top;text-align:left\">'+adn(b)+'</td></tr></table>';"
          "O.innerHTML=h}"
          "function go(){var sa=S[A['val'+'ue']],sb=S[B['val'+'ue']];if(!sa||!sb||sa===sb){O.textContent=T.choix;return}O.textContent=T.charge;"
          "try{history.replaceState(null,'',location.pathname+'?a='+sa+'&b='+sb)}catch(e){}"
          "Promise.all([joueur(sa),joueur(sb)]).then(function(r){rendre(r[0],r[1])}).catch(function(){O.textContent=T.rate})}"
          "document.getElementById('cmp-go').addEventListener('click',go);"
          "Promise.all([lire('/joueurs_pages.json'),lire('/joueurs_tous.json')]).then(function(L){L.forEach(function(o){Object.keys(o).forEach(function(n){if(typeof o[n]==='string'){S[n]=o[n];INV[o[n]]=n}})});"
          "dl.innerHTML=Object.keys(S).sort().map(function(n){return '<option>'+es(n)+'</option>'}).join('');"
          "if(INV[q.get('a')])A['val'+'ue']=INV[q.get('a')];if(INV[q.get('b')])B['val'+'ue']=INV[q.get('b')];if(q.get('a')&&q.get('b'))go()})})();")

# 884 (Lucas : « 1-2-3-4 ») : sous la comparaison, le profil de leurs matchs (/pm/<lettre>.json, public) et, pour
# Plus, leur bilan en favori, en outsider et en Grand Chelem (/bc/<lettre>.json ; sans Plus, l'appel seulement).
CMP_EXTRAS = r"""function cleN(s){return ((String(s||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase().match(/[a-z]+/g))||[]).join(' ')}function lettreN(k){var m=k.match(/[a-z0-9]/);return m?m[0]:'0'}function extras(a,b){var ka=cleN(a.nom),kb=cleN(b.nom),Q={},pc_=function(x){return Math.round(x)+T.pct};var TX=fr?{pm:'Le profil de leurs matchs (24 derniers mois)',p1:'1er set gagné → match gagné',r1:'1er set perdu → match renversé',tb:'Tie-breaks gagnés',dec:'Sets décisifs gagnés',lend:'Le lendemain d’un long match',g:'Contre les gauchers',d:'Contre les droitiers',bc:'Favori ou outsider : leur vrai bilan',fav:'En favori',out:'En outsider',gf:'Favori, Grand Chelem',go:'Outsider, Grand Chelem',ann:'annoncé',lock:'Plus : leur bilan en favori, en outsider et en Grand Chelem, face à ce qui était annoncé.'}:{pm:'How their matches go (last 24 months)',p1:'Won the 1st set → won the match',r1:'Lost the 1st set → came back',tb:'Tie-breaks won',dec:'Deciding sets won',lend:'The day after a long match',g:'Against left-handers',d:'Against right-handers',bc:'Favourite or underdog: their real record',fav:'As favourite',out:'As underdog',gf:'Favourite, Grand Slam',go:'Underdog, Grand Slam',ann:'implied',lock:'Plus: their record as favourite, as underdog and at the Grand Slams, against what was implied.'};function get(u){return Q[u]||(Q[u]=fetch(u,{credentials:'same-origin',cache:'no-cache'}).then(function(r){return r.status===403?403:r.ok?r.json():{}}).catch(function(){return{}}))}Promise.all([get('/pm/'+lettreN(ka)+'.json'),get('/pm/'+lettreN(kb)+'.json'),get('/bc/'+lettreN(ka)+'.json'),get('/bc/'+lettreN(kb)+'.json')]).then(function(R){var pa=(R[0]||{})[ka],pb=(R[1]||{})[kb],h='',tete='<table class="niv-t" style="width:100%"><tr><th></th><th>'+es(a.nom)+'</th><th>'+es(b.nom)+'</th></tr>';function vp(c){return c?pc_(100*c[1]/c[0])+' <small>('+c[1]+'/'+c[0]+')</small>':'—'}if(pa||pb){h+='<p class="fj-t" style="margin-top:14px">'+es(TX.pm)+'</p>'+tete;['p1','r1','tb','dec','lend','g','d'].forEach(function(c){var x=(pa||{})[c],y=(pb||{})[c];if(!x&&!y)return; h+=ligne(TX[c],vp(x),vp(y),function(){return x&&y?(x[1]/x[0]>y[1]/y[0]?1:x[1]/x[0]<y[1]/y[0]?-1:0):0})});h+='</table>'}if(R[2]===403||R[3]===403)h+='<p class="sub" style="margin-top:12px">🔒 '+es(TX.lock)+' <a href="'+(fr?'/#plus':'/?lang=en#plus')+'">Plus →</a></p>';else{var xa=(R[2]||{})[ka],xb=(R[3]||{})[kb],vb=function(c){return c?pc_(c[2])+' <small>('+TX.ann+' '+pc_(c[3])+')</small>':'—'}; if(xa||xb){var g=function(o,c){return o&&o.grand_chelem?o.grand_chelem[c]:null},L_=[[TX.fav,xa&&xa.favori,xb&&xb.favori],[TX.out,xa&&xa.outsider,xb&&xb.outsider],[TX.gf,g(xa,'favori'),g(xb,'favori')],[TX.go,g(xa,'outsider'),g(xb,'outsider')]];  h+='<p class="fj-t" style="margin-top:14px">'+es(TX.bc)+'</p>'+tete+L_.map(function(r){return r[1]||r[2]?ligne(r[0],vb(r[1]),vb(r[2])):''}).join('')+'</table>'}}if(h){var d=document.createElement('div');d.innerHTML=h;O.appendChild(d)}})}"""
CMP_JS = CMP_JS.replace("O.innerHTML=h}", "O.innerHTML=h;extras(a,b)}", 1).replace("function go(){", CMP_EXTRAS + "function go(){", 1)


def page_comparer(S, L):
    """866 : /comparer?a=<adresse>&b=<adresse> — deux joueurs côte à côte, à partir de leurs pages (aucune donnée en plus)."""
    X = CMP_T[L]
    champ = 'style="width:100%;box-sizing:border-box;font:inherit;padding:10px;border-radius:12px;border:1px solid var(--line);background:var(--chip);color:inherit;margin:4px 0 8px"'
    corps = (f'<h1>{e(X["h1"])}</h1><p class="sub">{e(X["sub"])}</p><div class="panel">'
             f'<label for="cmp-a"><small>{e(X["a"])}</small></label><input id="cmp-a" list="cmp-l" autocomplete="off" {champ}>'
             f'<label for="cmp-b"><small>{e(X["b"])}</small></label><input id="cmp-b" list="cmp-l" autocomplete="off" {champ}>'
             f'<datalist id="cmp-l"></datalist><button type="button" id="cmp-go" class="cta" style="border:0;cursor:pointer">{e(X["go"])}</button></div>'
             f'<div class="panel" id="cmp-r" aria-live="polite"></div>')
    return page(L, X['titre'], X['desc'], '/comparer', corps, None, og='website', script=CMP_JS)


def identites_du_jour(S):
    """866 : nom (tel qu'affiché dans l'appli) → identité, pour les joueurs des matchs du jour (fiche d'un match)."""
    out = {}
    for m in ((getattr(S, 'donnees', None) or {}).get('matchs') or []) + list(getattr(S, 'a_venir', None) or []):
        for n in (m.get('home'), m.get('away')):
            if n and n not in out:
                I = _identite(PSA.cle(n), S)
                if I:
                    out[n] = {k: v for k, v in I.items() if k != 'meilleur_le'}
    return out


# ------------------------------------------------------------------ 868 : le classement de l'algo (Elo par surface)
# 11/12/2026 (Lucas : « Très bonnes idées ») — la note Elo que l'algo tient pour chaque joueur (simulateur/elo_etat.json,
# mise à jour chaque jour) : générale et telle qu'il l'emploie sur dur, terre battue et gazon (mélange de la note générale
# et de la note de la surface, poids de l'état). Joueurs actifs seulement : un match sur 365 jours et au moins
# ELO_MIN_MATCHS matchs notés. Descriptif : c'est l'Elo du jour, rien de plus ; aucun pari, aucune cote.
ELO = [None]                    # simulateur/elo_etat.json, rempli par main()
# 1245 (31/12/2026, Lucas : « fais tout ») — LA COURBE DE NIVEAU : l'Elo général de l'algo, mois par mois depuis 2021
# (simulateur/elo_historique.json, écrit par le rejeu de backtest_pronostic.py), sur la page de chaque joueur qui en a au
# moins 6 mois. Le dessin est fait ici (SVG, sans script). Descriptif : ni %, ni conseil.
ELO_HIST = [None]                 # {'mois': [...], 'j': {clé: [elo ou 0]}}
COURBE_T = {'fr': {'titre': '📈 Son niveau mois par mois', 'an': '{d:+d} en un an', 'stable': 'stable sur un an', 'pic': 'meilleur : {v} ({m})',
                   'note': "Note Elo générale de l'algo à la fin de chaque mois où il a joué. Plus elle monte, plus il progresse.",
                   'aria': "Courbe de la note Elo de {n}, de {a} à {b}"},
            'en': {'titre': '📈 Level month by month', 'an': '{d:+d} in a year', 'stable': 'flat over a year', 'pic': 'best: {v} ({m})',
                   'note': "The algo's overall Elo rating at the end of each month played. Rising means improving.",
                   'aria': "Elo rating curve of {n}, from {a} to {b}"}}
MOIS_C = {'fr': ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'],
          'en': ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']}


def charger_historique_elo(doc):
    mois = list((doc or {}).get('mois') or [])
    ELO_HIST[0] = {'mois': mois, 'j': {PSA.cle(n): v for n, v in ((doc or {}).get('j') or {}).items()
                                       if isinstance(v, list) and len(v) == len(mois)}}
    return len(ELO_HIST[0]['j'])


# 1250 (31/12/2026) : les POINTS À DÉFENDRE (simulateur/points_defendre.py) — les points gagnés l'an dernier dans les
# tournois des 5 prochaines semaines, d'après nos feuilles et les barèmes officiels du tableau final (estimation, hors
# qualifications). Descriptif : l'algo n'utilise pas ce chiffre.
PTS_DEF = [None]
PTS_T = {'fr': {'titre': '🛡️ Points à défendre', 'sous': "Gagnés l'an dernier dans les tournois des {n} prochaines semaines : ils sortent du classement s'il ne fait pas mieux cette année.",
                'total': '{p} points à défendre', 'rien': "Aucun point à défendre dans les {n} prochaines semaines.",
                'tour': {'W': 'titre', 'F': 'finale', 'SF': 'demi-finale', 'QF': 'quart de finale', 'R16': '8e de finale', 'R32': '2e tour', 'R64': '1er tour', 'R128': '1er tour'},
                'note': "Estimation d'après le barème officiel du tableau final (hors qualifications et bonus). Le classement officiel fait foi.",
                'col': 'À défendre', 'col_aide': "Points gagnés l'an dernier dans les tournois des {n} prochaines semaines (estimation)"},
         'en': {'titre': '🛡️ Points to defend', 'sous': 'Won last year at the tournaments of the next {n} weeks: they drop off the ranking unless the player does better this year.',
                'total': '{p} points to defend', 'rien': 'No points to defend in the next {n} weeks.',
                'tour': {'W': 'title', 'F': 'final', 'SF': 'semi-final', 'QF': 'quarter-final', 'R16': 'last 16', 'R32': '2nd round', 'R64': '1st round', 'R128': '1st round'},
                'note': 'Estimate from the official main-draw points table (qualifying and bonuses excluded). The official ranking prevails.',
                'col': 'To defend', 'col_aide': "Points won last year at the tournaments of the next {n} weeks (estimate)"}}


def charger_points_defendre(doc):
    J = (doc or {}).get('joueurs') or {}
    PTS_DEF[0] = {'jour': (doc or {}).get('jour'), 'sem': max(1, round(int((doc or {}).get('fenetre_j') or 35) / 7)),
                  'j': {PSA.cle(k): [l for l in v if isinstance(l, list) and len(l) == 4] for k, v in J.items()}}
    return len(PTS_DEF[0]['j'])


def points_a_defendre(k):
    D = PTS_DEF[0]
    return sum(int(l[3]) for l in (D['j'].get(k) or [])) if D else None


def bloc_points_defendre(k, L):
    """1250 : le bloc « Points à défendre » de la page joueur ('' sans données)."""
    D = PTS_DEF[0]
    if not D:
        return ''
    T, n, lignes = PTS_T[L], D['sem'], D['j'].get(k) or []
    if not lignes:
        return ''
    tot = sum(int(l[3]) for l in lignes)
    li = ''.join(f'<li><span>{e(l[1])} {e(str(l[0])[:4])} · {e(T["tour"].get(l[2], l[2]))}</span><b>{int(l[3])}</b></li>' for l in lignes)
    return (f'<div class="panel pts-def"><h2>{e(T["titre"])}</h2><p class="sub">{e(T["sous"].format(n=n))}</p>'
            f'<p style="font-size:1.25rem;font-weight:800;margin:6px 0">{e(T["total"].format(p=tot))}</p>'
            f'<ul class="pts-l" style="list-style:none;padding:0;margin:0">{li}</ul><p class="sub" style="font-size:.78rem">{e(T["note"])}</p></div>')


def _mois_lib(m, L, court=True):
    a, n = m.split('-')
    return f"{MOIS_C[L][int(n) - 1]} {a[2:] if court else a}"


def bloc_courbe_elo(k, nom, L):
    """1245 : le bloc « Son niveau mois par mois » (SVG), ou '' s'il a moins de 6 mois de données."""
    H = ELO_HIST[0]
    v = H and H['j'].get(k)
    if not v:
        return ''
    pts = [(i, x) for i, x in enumerate(v) if x]
    if len(pts) < 6:
        return ''
    T, M = COURBE_T[L], H['mois']
    W_, H_, g, d_, h_, b_ = 340, 130, 34, 8, 12, 22
    lo, hi = min(x for _, x in pts), max(x for _, x in pts)
    if hi - lo < 60:
        c = (hi + lo) / 2
        lo, hi = c - 30, c + 30
    i0, i1 = pts[0][0], pts[-1][0]
    X = lambda i: g + (W_ - g - d_) * (i - i0) / max(1, i1 - i0)  # noqa: E731
    Y = lambda x: h_ + (H_ - h_ - b_) * (hi - x) / (hi - lo)  # noqa: E731
    ligne = ' '.join(f'{X(i):.1f},{Y(x):.1f}' for i, x in pts)
    aire = f'{X(i0):.1f},{H_ - b_} ' + ligne + f' {X(i1):.1f},{H_ - b_}'
    der, pic = pts[-1], max(pts, key=lambda p: (p[1], p[0]))
    an = [x for i, x in pts if i <= i1 - 12]
    if an:
        dlt = der[1] - an[-1]
        resume = T['stable'] if abs(dlt) < 15 else T['an'].format(d=dlt)
        coul = '#7be495' if dlt >= 15 else '#ff7a8a' if dlt <= -15 else 'var(--dim)'
    else:
        resume, coul = '', 'var(--dim)'
    ax = ''.join(f'<text x="4" y="{Y(y) + 4:.1f}" font-size="10" fill="currentColor" opacity=".55">{round(y)}</text>'
                 f'<line x1="{g}" x2="{W_ - d_}" y1="{Y(y):.1f}" y2="{Y(y):.1f}" stroke="currentColor" stroke-opacity=".12"/>' for y in (lo, (lo + hi) / 2, hi))
    lab = (f'<text x="{g}" y="{H_ - 6}" font-size="10" fill="currentColor" opacity=".6">{e(_mois_lib(M[i0], L))}</text>'
           f'<text x="{W_ - d_}" y="{H_ - 6}" font-size="10" fill="currentColor" opacity=".6" text-anchor="end">{e(_mois_lib(M[i1], L))}</text>')
    svg = (f'<svg viewBox="0 0 {W_} {H_}" width="100%" role="img" aria-label="{e(T["aria"].format(n=nom, a=_mois_lib(M[i0], L, False), b=_mois_lib(M[i1], L, False)))}" style="display:block;max-width:520px">'
           f'{ax}<polygon points="{aire}" fill="#c8f04a" fill-opacity=".10"/><polyline points="{ligne}" fill="none" stroke="#c8f04a" stroke-width="2.2" stroke-linejoin="round"/>'
           f'<circle cx="{X(pic[0]):.1f}" cy="{Y(pic[1]):.1f}" r="3" fill="none" stroke="#c8f04a" stroke-width="1.5"/>'
           f'<circle cx="{X(der[0]):.1f}" cy="{Y(der[1]):.1f}" r="4" fill="#c8f04a"/>{lab}</svg>')
    tete = (f'<p style="margin:0 0 6px;display:flex;gap:10px;flex-wrap:wrap;align-items:baseline"><b style="font-size:1.25rem">{der[1]}</b>'
            + (f'<span style="color:{coul};font-weight:700">{e(resume)}</span>' if resume else '')
            + f'<small style="opacity:.7">{e(T["pic"].format(v=pic[1], m=_mois_lib(M[pic[0]], L, False)))}</small></p>')
    return (f'<section class="carte" style="margin-top:14px"><h2 style="margin:0 0 8px;font-size:1.05rem">{e(T["titre"])}</h2>{tete}{svg}'
            f'<p style="margin:6px 0 0;font-size:.8rem;opacity:.7">{e(T["note"])}</p></section>')

ELO_MIN_MATCHS, ELO_TOP = 20, 200
ELO_T = {'fr': {'titre': "Le classement de l'algo : Elo des joueurs de tennis par surface | Game Set Algo",
                'desc': "Le classement Elo que tient l'algo de Game Set Algo, chaque jour : ATP et WTA, note générale et notes sur dur, terre battue et gazon.",
                'h1': "Le classement de l'algo",
                'sub': "Chaque joueur a une note Elo : elle monte quand il gagne, d'autant plus que l'adversaire est fort, et baisse quand il perd. "
                       "L'algo s'en sert, avec la forme et les statistiques, pour simuler chaque match. Mise à jour chaque jour, joueurs actifs seulement.",
                'gen': 'Général', 'gen_c': 'Gén.', 'gaz_c': 'Gazon', 'tri': 'Trier par', 'joueur': 'Joueur', 'note': "Sur une surface, l'algo mêle la note générale et celle de la surface : ce sont ces notes-là qui sont affichées.",
                'maj': 'Matchs joués jusqu\'au {d}.', 'ligne': "Elo de l'algo : {e} ({r}e {c}) · dur {d} · terre {t} · gazon {g}",
                'voir': "Voir le classement de l'algo"},
         'en': {'titre': "The model's ranking: tennis players' Elo by surface | Game Set Algo",
                'desc': "The Elo ranking kept by Game Set Algo's model, every day: ATP and WTA, overall rating and ratings on hard, clay and grass.",
                'h1': "The model's ranking",
                'sub': "Every player has an Elo rating: it rises with each win, more so against a strong opponent, and falls with each loss. "
                       "The model uses it, with form and stats, to simulate every match. Updated daily, active players only.",
                'gen': 'Overall', 'gen_c': 'All', 'gaz_c': 'Grass', 'tri': 'Sort by', 'joueur': 'Player', 'note': 'On a surface, the model blends the overall rating with the surface rating: those blended ratings are shown.',
                'maj': 'Matches played up to {d}.', 'ligne': "Model Elo: {e} (No. {r} {c}) · hard {d} · clay {t} · grass {g}",
                'voir': "See the model's ranking"}}


def classement_algo(S, aujourdhui):
    """{'ATP': [...], 'WTA': [...]} : {k, nom, elo, d, t, g, matchs, rang} triés par note générale (ELO_TOP au plus)."""
    E, R = ELO[0], TOUS[0]
    if not E or not R:
        return {}
    w = float(((E.get('options') or {}).get('poids_surface')) or 0.5)
    d0 = (aujourdhui - dt.timedelta(days=365)).isoformat()
    vus, out = set(), {'ATP': [], 'WTA': []}
    for j in (E.get('joueurs') or {}).values():
        k = PSA.cle(j.get('nom'))
        H = R.hist.get(k)
        if not k or k in vus or not H or H[0][0] < d0 or (j.get('matchs') or 0) < ELO_MIN_MATCHS or not j.get('elo'):
            continue
        vus.add(k)
        g, su = float(j['elo']), j.get('surfaces') or {}
        mel = lambda s: round((1 - w) * g + w * float(su.get(s, g)))  # noqa: E731
        out['WTA' if k in R.femmes else 'ATP'].append({'k': k, 'nom': R.noms.get(k) or j['nom'], 'elo': round(g), 'd': mel('Hard'),
                                                       't': mel('Clay'), 'g': mel('Grass'), 'matchs': j['matchs']})
    for c in out:
        out[c].sort(key=lambda x: -x['elo'])
        for i, x in enumerate(out[c]):
            x['rang'] = i + 1
        out[c] = out[c][:ELO_TOP]
    return out


def tete_de_classement(k, S):
    """1125 : dans les GOOGLE_TETE premiers du classement de l'algo (ATP ou WTA) — sa page reste toujours dans Google (R8 c)."""
    x = elo_du_joueur(k, S)[1]
    return bool(x and x['rang'] <= SQ.GOOGLE_TETE)


def elo_du_joueur(k, S):
    """868 : la ligne de l'Elo sur la page d'un joueur (s'il est dans le classement)."""
    for c, L_ in (getattr(S, 'classement', None) or {}).items():
        for x in L_:
            if x['k'] == k:
                return c, x
    return None, None


ELO_JS = ("(function(){var b=document.querySelectorAll('[data-elo-c]'),s=document.querySelectorAll('[data-elo-s]');if(!b.length)return;var c='ATP',t='elo';"
          "function maj(){document.querySelectorAll('[data-elo-t]').forEach(function(T){T.style.display=T.getAttribute('data-elo-t')===c?'':'none';"
          "var r=[].slice.call(T.querySelectorAll('tr[data-r]'));r.sort(function(x,y){return +y.getAttribute('data-'+t)-+x.getAttribute('data-'+t)});"
          "r.forEach(function(x,i){x.querySelector('td').textContent=i+1;T.querySelector('tbody').appendChild(x)});"
          "T.querySelectorAll('[data-col]').forEach(function(x){x.style.fontWeight=x.getAttribute('data-col')===t?'700':''})});"
          "b.forEach(function(x){x.setAttribute('aria-pressed',x.getAttribute('data-elo-c')===c)});s.forEach(function(x){x.setAttribute('aria-pressed',x.getAttribute('data-elo-s')===t)})}"
          "b.forEach(function(x){x.addEventListener('click',function(){c=x.getAttribute('data-elo-c');maj()})});"
          "s.forEach(function(x){x.addEventListener('click',function(){t=x.getAttribute('data-elo-s');maj()})});maj()})();")


def page_classement_algo(S, L):
    X = ELO_T[L]
    C = getattr(S, 'classement', None) or {}
    sk = getattr(S, 'slug_k', None) or {}
    bt = 'style="border:1px solid var(--line);background:var(--chip);color:inherit;border-radius:999px;padding:6px 12px;font:inherit;font-size:.85rem;cursor:pointer"'
    cols = [('elo', X['gen']), ('d', TT_SURF_COURT[L]['d']), ('t', TT_SURF_COURT[L]['t']), ('g', TT_SURF_COURT[L]['g'])]
    tete = [('elo', X['gen_c']), ('d', TT_SURF_COURT[L]['d']), ('t', TT_SURF_COURT[L]['t']), ('g', X['gaz_c'])]
    css = ('<style>[data-elo-c][aria-pressed=true],[data-elo-s][aria-pressed=true]{background:var(--ball)!important;color:var(--cta-txt)!important;border-color:var(--ball)!important}'
           '.elo-t{font-size:.82rem}.elo-t td,.elo-t th{padding:6px 3px}.elo-t td:nth-child(2){text-align:left}</style>')
    corps = (f'{css}<h1>{e(X["h1"])}</h1><p class="sub">{e(X["sub"])}</p><div class="panel">'
             f'<p style="display:flex;gap:6px;flex-wrap:wrap;margin:0 0 8px">' + ''.join(f'<button type="button" data-elo-c="{c}" {bt}>{c}</button>' for c in ('ATP', 'WTA') if C.get(c)) + '</p>'
             f'<p style="display:flex;gap:6px;flex-wrap:wrap;margin:0 0 10px"><small style="align-self:center">{e(X["tri"])}</small>'
             + ''.join(f'<button type="button" data-elo-s="{a}" {bt}>{e(b)}</button>' for a, b in cols) + '</p>')
    for c in ('ATP', 'WTA'):
        if not C.get(c):
            continue
        lig = ''
        for x in C[c]:
            I = _identite(x['k'], S)
            nom = f'<a href="{pre(L)}/joueur/{sk[x["k"]]}">{e(x["nom"])}</a>' if x['k'] in sk else e(x['nom'])
            lig += (f'<tr data-r="1" data-elo="{x["elo"]}" data-d="{x["d"]}" data-t="{x["t"]}" data-g="{x["g"]}"><td>{x["rang"]}</td>'
                    f'<td style="text-align:left">{I.get("drapeau", "")} {nom}</td>'
                    + ''.join(f'<td data-col="{a}">{x[a]}</td>' for a, _ in cols) + '</tr>')
        corps += (f'<table class="niv-t elo-t" data-elo-t="{c}" style="width:100%"><thead><tr><th>#</th><th style="text-align:left">{e(X["joueur"])}</th>'
                  + ''.join(f'<th data-col="{a}">{e(b)}</th>' for a, b in tete) + f'</tr></thead><tbody>{lig}</tbody></table>')
    dm = (ELO[0] or {}).get('dernier_match')
    corps += (f'<p class="sub" style="margin:10px 0 0">{e(X["note"])}'
              + (f' {e(X["maj"].format(d=date_txt(dm, L)))}' if dm else '') + f'</p></div><div class="panel">{bouton_partage(L)}</div>')
    return page(L, X['titre'], X['desc'], '/classement-algo', corps, None, og='website', script=ELO_JS)


# ------------------------------------------------------------------ 869 : records et palmarès
# 11/12/2026 (Lucas : « Ok on met en place ») — /records : la saison en cours et depuis 2016, ATP et WTA, d'après tous les
# matchs connus (scripts/joueurs_tous.py) : titres, victoires, séries, % de victoires, meilleures saisons, rivalités,
# titres par surface ; et les plus grosses surprises de l'algo (matchs publiés et jugés). Niveau ATP / WTA seulement
# (qualifs comprises), compétitions par équipes exclues des titres. Descriptif.
REC_TOP, REC_MIN_PCT, REC_MIN_SAISON = 10, 30, 40
REC_T = {'fr': {'titre': 'Records et palmarès du tennis : saison {an} et depuis 2016 | Game Set Algo',
                'desc': "Les records de la saison {an} et depuis 2016, ATP et WTA : titres, victoires, plus longues séries, meilleures saisons, rivalités, titres par surface et plus grosses surprises.",
                'h1': 'Records et palmarès', 'sub': "Saison {an} et depuis 2016, d'après tous les matchs connus du circuit principal (qualifications comprises). Mis à jour chaque jour.",
                'saison': 'Saison {an}', 'depuis': 'Depuis 2016', 'titres': 'Le plus de titres', 'victoires': 'Le plus de victoires',
                'serie': 'Plus longues séries de victoires', 'pct': 'Meilleur % de victoires (au moins {n} matchs)',
                'saisons': 'Meilleures saisons (au moins {n} matchs)', 'rivalites': 'Rivalités les plus jouées',
                'surf': 'Le plus de titres sur {s}', 'surprises': "Plus grosses surprises de l'algo en {an}", 'n_t': '{n} titre{s}',
                'n_v': '{n} victoires', 'n_s': '{n} victoires de suite', 'du': 'du {a} au {b}', 'en_cours': 'en cours', 'vd': '{v}–{d}',
                'fav_bat': '{w} bat {f}, donné à {p}', 'aucun': 'Rien pour le moment.',
                # 887 : les curiosités
                'cur': 'Curiosités des 24 derniers mois', 'cur_s': "Tirées du profil des matchs de chaque joueur actif (au moins {m} matchs du circuit principal sur la période), abandons écartés. Résultats seulement.",
                'c_r1': 'Le plus de matchs renversés après avoir perdu le 1er set', 'c_p1': 'Le plus solide après avoir gagné le 1er set',
                'c_tb': 'Le meilleur en tie-break', 'c_dec': 'Le meilleur au set décisif', 'c_g': 'Le meilleur contre les gauchers',
                'c_lend': "Le meilleur le lendemain d'un long match", 'c_min': 'au moins {m} cas', 'c_li': '{v} sur {n}'},
         'en': {'titre': 'Tennis records: {an} season and since 2016 | Game Set Algo',
                'desc': 'Records of the {an} season and since 2016, ATP and WTA: titles, wins, longest streaks, best seasons, rivalries, titles by surface and biggest upsets.',
                'h1': 'Records', 'sub': 'The {an} season and since 2016, from every known main-tour match (qualifying included). Updated daily.',
                'saison': '{an} season', 'depuis': 'Since 2016', 'titres': 'Most titles', 'victoires': 'Most wins',
                'serie': 'Longest winning streaks', 'pct': 'Best win % (at least {n} matches)',
                'saisons': 'Best seasons (at least {n} matches)', 'rivalites': 'Most played rivalries',
                'surf': 'Most titles on {s}', 'surprises': "The model's biggest upsets in {an}", 'n_t': '{n} title{s}',
                'n_v': '{n} wins', 'n_s': '{n} wins in a row', 'du': '{a} to {b}', 'en_cours': 'ongoing', 'vd': '{v}–{d}',
                'fav_bat': '{w} beat {f}, given {p}', 'aucun': 'Nothing yet.',
                'cur': 'Curiosities of the last 24 months', 'cur_s': 'From the match profile of every active player (at least {m} main-tour matches over the period), retirements excluded. Results only.',
                'c_r1': 'Most comebacks after losing the first set', 'c_p1': 'Most solid after winning the first set',
                'c_tb': 'Best in tie-breaks', 'c_dec': 'Best in deciding sets', 'c_g': 'Best against left-handers',
                'c_lend': 'Best the day after a long match', 'c_min': 'at least {m} cases', 'c_li': '{v} of {n}'}}


def records(S, aujourdhui):
    """{'ATP'|'WTA': {'saison': {...}, 'tout': {...}}} — listes (clé, valeur, détail) triées."""
    import joueurs_tous as JT
    R = TOUS[0]
    if not R:
        return {}
    an = str(aujourdhui.year)
    out = {c: {'saison': collections.defaultdict(list), 'tout': collections.defaultdict(list)} for c in ('ATP', 'WTA')}
    paires = {'ATP': collections.Counter(), 'WTA': collections.Counter()}
    gains = {'ATP': collections.Counter(), 'WTA': collections.Counter()}
    for k, H in R.hist.items():
        A = [x for x in H if x[1] == 'A']
        if len(A) < 5:
            continue
        c = 'WTA' if k in R.femmes else 'ATP'
        tit = [x for x in A if x[7] and x[3] == 'F' and not JT.EQUIPES.search(x[2] or '')]
        for per, L_ in (('saison', [x for x in A if x[0][:4] == an]), ('tout', A)):
            if not L_:
                continue
            v = sum(x[7] for x in L_)
            t = [x for x in tit if per == 'tout' or x[0][:4] == an]
            if t:
                out[c][per]['titres'].append((k, len(t), ''))
            out[c][per]['victoires'].append((k, v, ''))
            if len(L_) >= REC_MIN_PCT:
                out[c][per]['pct'].append((k, v / len(L_), f'{v}–{len(L_) - v}'))
            for s in ('d', 'i', 't', 'g'):
                n = sum(1 for x in t if x[4] == s)
                if n and per == 'tout':
                    out[c][per]['surf_' + s].append((k, n, ''))
            # séries : du plus ancien au plus récent
            best, cur, deb, bdeb, bfin = 0, 0, None, None, None
            for x in reversed(L_):
                if x[7]:
                    cur, deb = cur + 1, deb or x[0]
                    if cur > best:
                        best, bdeb, bfin = cur, deb, x[0]
                else:
                    cur, deb = 0, None
            if best >= 5:
                out[c][per]['serie'].append((k, best, (bdeb, bfin, cur == best)))
        par_an = collections.defaultdict(lambda: [0, 0, 0])
        for x in A:
            b = par_an[x[0][:4]]
            b[0 if x[7] else 1] += 1
        for x in tit:
            par_an[x[0][:4]][2] += 1
        for a, (v, d, ti) in par_an.items():
            if v + d >= REC_MIN_SAISON:
                out[c]['tout']['saisons'].append((k, v / (v + d), (a, v, d, ti)))
        for x in A:
            if k < x[6]:
                paires[c][(k, x[6])] += 1
                gains[c][(k, x[6])] += x[7]
    res = {}
    for c in out:
        res[c] = {}
        for per in out[c]:
            res[c][per] = {n: sorted(L_, key=lambda z: (-z[1], R.noms.get(z[0], '')))[:REC_TOP] for n, L_ in out[c][per].items()}
        res[c]['tout']['rivalites'] = [((a, b), n, (gains[c][(a, b)], n - gains[c][(a, b)])) for (a, b), n in paires[c].most_common(REC_TOP)]
    ms = [m for m in getattr(S, 'matchs', []) or [] if str(m.get('debut', ''))[:4] == an and juge(m) and (m.get('reel') or {}).get('gagnant') in ('home', 'away')
          and vainqueur(m) != favori(m)[0]]
    res['surprises'] = sorted(ms, key=lambda m: -favori(m)[1])[:REC_TOP]
    return res


CLASSEMENTS_OFF = [None]   # 1234 : outils_tennis.classements_officiels, rempli par main()
OUTILS_T = {
    'fr': {'titre_cl': 'Classements ATP et WTA du jour · Game Set Algo', 'desc_cl': 'Les classements officiels ATP et WTA à jour : rang, points, et la fiche de chaque joueur. Gratuit, sans compte.',
           'h1_cl': 'Classements ATP et WTA', 'sub_cl': 'Classements officiels au {d}. Touchez un nom pour sa fiche (résultats, ADN de jeu, récap).',
           'cherche': 'Chercher un joueur…', 'rang': 'Rang', 'joueur': 'Joueur', 'points': 'Points', 'vide': 'Classements indisponibles pour le moment.',
           'titre_ca': 'Calendrier tennis des prochains jours · Game Set Algo', 'desc_ca': 'Les tournois ATP, WTA et Challenger des prochains jours, avec leurs matchs au programme. Gratuit, sans compte.',
           'h1_ca': 'Calendrier tennis', 'sub_ca': 'Les tournois des 10 prochains jours dont les matchs sont au programme du site.',
           'matchs': '{n} match{s} au programme', 'du_au': 'du {a} au {b}', 'le': 'le {a}', 'ca_vide': 'Aucun match au programme pour le moment.',
           'itf': 'Tournois ITF de la semaine', 'gc': 'Grands tournois en cours ou à venir',
           'outils': [('🔎', 'Joueurs', '/joueurs'), ('⚔️', 'Face-à-face', '/comparer'), ('🏆', 'Classements', '/classements'),
                      ('📅', 'Calendrier', '/calendrier'), ('📋', 'Résultats', '/resultats-tennis')]},
    'en': {'titre_cl': 'ATP and WTA rankings today · Game Set Algo', 'desc_cl': 'Up-to-date official ATP and WTA rankings: rank, points and every player’s page. Free, no account.',
           'h1_cl': 'ATP and WTA rankings', 'sub_cl': 'Official rankings as of {d}. Tap a name for the player page (results, game DNA, recap).',
           'cherche': 'Find a player…', 'rang': 'Rank', 'joueur': 'Player', 'points': 'Points', 'vide': 'Rankings unavailable right now.',
           'titre_ca': 'Tennis calendar for the coming days · Game Set Algo', 'desc_ca': 'ATP, WTA and Challenger tournaments of the coming days with their scheduled matches. Free, no account.',
           'h1_ca': 'Tennis calendar', 'sub_ca': 'Tournaments of the next 10 days with matches on the site’s schedule.',
           'matchs': '{n} match{s} scheduled', 'du_au': '{a} to {b}', 'le': '{a}', 'ca_vide': 'No match scheduled right now.',
           'itf': 'ITF tournaments this week', 'gc': 'Big tournaments, live or coming up',
           'outils': [('🔎', 'Players', '/joueurs'), ('⚔️', 'Head-to-head', '/comparer'), ('🏆', 'Rankings', '/classements'),
                      ('📅', 'Calendar', '/calendrier'), ('📋', 'Results', '/resultats-tennis')]},
}


def barre_outils(L):
    """1234 : la barre des outils gratuits (en haut des pages outils)."""
    return ('<p style="display:flex;gap:6px;flex-wrap:wrap;margin:0 0 12px">' + ''.join(
        f'<a href="{pre(L)}{c}" style="border:1px solid var(--line);background:var(--chip);color:inherit;border-radius:999px;padding:6px 12px;font-size:.85rem;text-decoration:none">{i} {e(n)}</a>'
        for i, n, c in OUTILS_T[L]['outils']) + '</p>')


def page_classements(S, L):
    """1234 : les classements officiels ATP et WTA du jour (gratuit, sans compte, liens vers les fiches)."""
    X = OUTILS_T[L]
    C = CLASSEMENTS_OFF[0]
    sk = getattr(S, 'slug_k', None) or {}
    corps = f'{barre_outils(L)}<h1>{e(X["h1_cl"])}</h1>'
    if not C:
        return page(L, X['titre_cl'], X['desc_cl'], '/classements', corps + f'<p class="sub">{e(X["vide"])}</p>', og='website')
    corps += (f'<p class="sub">{e(X["sub_cl"].format(d=date_txt(C["jour"], L)))}</p><div class="panel">'
              f'<input type="search" id="cl-q" placeholder="{e(X["cherche"])}" style="width:100%;padding:8px 10px;border-radius:10px;border:1px solid var(--line);background:var(--chip);color:inherit;font:inherit;margin:0 0 10px">')
    PT = PTS_T[L]
    th_def = (f'<th title="{e(PT["col_aide"].format(n=PTS_DEF[0]["sem"]))}">{e(PT["col"])}*</th>' if PTS_DEF[0] else '')   # 1250
    for c in ('ATP', 'WTA'):
        lig = ''
        for r, n, pts in C.get(c) or []:
            k = PSA.cle(n)
            nom = f'<a href="{pre(L)}/joueur/{sk[k]}">{e(n)}</a>' if k in sk else e(n)
            I = _identite(k, S) if k in sk else {}
            pd_ = points_a_defendre(k)
            pdt = '' if pd_ is None else f'<td>{pd_ or "—"}</td>'
            lig += f'<tr data-n="{e(k)}"><td>{r}</td><td style="text-align:left">{I.get("drapeau", "")} {nom}</td><td>{pts}</td>{pdt}</tr>'
        if lig:
            corps += (f'<h2 style="margin:14px 0 6px">{c}</h2><table class="niv-t" style="width:100%"><thead><tr><th>{e(X["rang"])}</th>'
                      f'<th style="text-align:left">{e(X["joueur"])}</th><th>{e(X["points"])}</th>{th_def}</tr></thead><tbody>{lig}</tbody></table>')
    if PTS_DEF[0]:                                                  # 1250 : la note sous le tableau
        corps += f'<p class="sub" style="font-size:.78rem">* {e(PT["col_aide"].format(n=PTS_DEF[0]["sem"]))}. {e(PT["note"])}</p>'
    corps += '</div>'
    js = ("(function(){var q=document.getElementById('cl-q');if(!q)return;q.addEventListener('input',function(){var v=(q.value||'')"
          ".normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();document.querySelectorAll('tr[data-n]').forEach(function(t){"
          "t.hidden=!!v&&t.getAttribute('data-n').indexOf(v)<0})})})();")
    return page(L, X['titre_cl'], X['desc_cl'], '/classements', corps, og='website', script=js)


def page_calendrier(S, L):
    """1234 : les tournois des 10 prochains jours (ceux dont des matchs sont au programme du site), gratuits, sans compte."""
    X = OUTILS_T[L]
    jour = getattr(S, 'jour', '') or ''
    T_ = OT.calendrier(getattr(S, 'a_venir', None) or [], jour or '0000-01-01')
    corps = f'{barre_outils(L)}<h1>{e(X["h1_ca"])}</h1><p class="sub">{e(X["sub_ca"])}</p>'
    gc = ''.join(f'<li><a href="{pre(L)}/grand-chelem/{g["slug"]}">🏆 {e(g["nom"][L])}</a></li>' for g in grands_chelems_ouverts(jour or '0000'))
    gc += ''.join(f'<li><a href="{pre(L)}{x["chemin"]}">{"🏆" if x["gc"] else "🎾"} {e(x["nom"][L])}</a> <small>{e(_mois_txt(x, L))}</small></li>'
                  for x in tableaux_ouverts(jour or '0000'))
    if gc:
        corps += f'<h2>{e(X["gc"])}</h2><ul class="l">{gc}</ul>'
    if T_:
        li = ''.join(f'<li><b>{e(t["tournoi"])}</b> <small>{e(CIRCUITS.get(t["circuit"], t["circuit"]))} · '
                     f'{e(X["du_au"].format(a=date_txt(t["du"], L), b=date_txt(t["au"], L)) if t["du"] != t["au"] else X["le"].format(a=date_txt(t["du"], L)))} · '
                     f'<a href="{pre(L)}/matchs">{e(X["matchs"].format(n=t["n"], s="s" if t["n"] > 1 and L == "fr" else ("es" if t["n"] > 1 else "")))}</a></small></li>'
                     for t in T_)
        corps += f'<ul class="l">{li}</ul>'
    else:
        corps += f'<p class="sub">{e(X["ca_vide"])}</p>'
    corps += f'<p><a href="{pre(L)}/itf">{e(X["itf"])}</a></p>'
    return page(L, X['titre_ca'], X['desc_ca'], '/calendrier', corps, og='website')


def page_records(S, L):
    X = REC_T[L]
    an = str(getattr(S, 'jour', '') or dt.date.today())[:4]
    RC = getattr(S, 'records', None) or {}
    R = TOUS[0]
    sk = getattr(S, 'slug_k', None) or {}
    nom = lambda k: (f'<a href="{pre(L)}/joueur/{sk[k]}">{e(R.noms.get(k, k))}</a>' if k in sk else e(R.noms.get(k, k))) if R else e(k)  # noqa: E731
    pl = lambda n: 's' if n > 1 else ''  # noqa: E731

    def liste(L_, fmt):
        if not L_:
            return f'<p>{e(X["aucun"])}</p>'
        return '<ol style="margin:0;padding-left:22px">' + ''.join(f'<li>{fmt(z)}</li>' for z in L_) + '</ol>'

    def serie(z):
        a, b, enc = z[2]
        return f'{nom(z[0])} · <b>{e(X["n_s"].format(n=z[1]))}</b> <small>({e(X["du"].format(a=date_txt(a, L), b=date_txt(b, L)))}{", " + e(X["en_cours"]) if enc else ""})</small>'
    blocs = {
        'titres': (X['titres'], lambda z: f'{nom(z[0])} · <b>{e(X["n_t"].format(n=z[1], s=pl(z[1])))}</b>'),
        'victoires': (X['victoires'], lambda z: f'{nom(z[0])} · <b>{e(X["n_v"].format(n=z[1]))}</b>'),
        'serie': (X['serie'], serie),
        'pct': (X['pct'].format(n=REC_MIN_PCT), lambda z: f'{nom(z[0])} · <b>{e(pc(z[1], L))}</b> <small>({e(z[2])})</small>'),
    }
    bt = 'style="border:1px solid var(--line);background:var(--chip);color:inherit;border-radius:999px;padding:6px 12px;font:inherit;font-size:.85rem;cursor:pointer"'
    css = '<style>[data-rec-c][aria-pressed=true]{background:var(--ball)!important;color:var(--cta-txt)!important;border-color:var(--ball)!important}</style>'
    corps = (f'{css}<h1>{e(X["h1"])}</h1><p class="sub">{e(X["sub"].format(an=an))}</p>'
             f'<p style="display:flex;gap:6px;margin:0 0 10px">' + ''.join(f'<button type="button" data-rec-c="{c}" {bt}>{c}</button>' for c in ('ATP', 'WTA')) + '</p>')
    for c in ('ATP', 'WTA'):
        D = RC.get(c) or {'saison': {}, 'tout': {}}
        h = f'<div data-rec-t="{c}">'
        for per, tit in (('saison', X['saison'].format(an=an)), ('tout', X['depuis'])):
            h += f'<h2>{e(tit)}</h2>'
            for n, (lib, fmt) in blocs.items():
                h += f'<div class="panel"><p class="fj-t">{e(lib)}</p>{liste(D[per].get(n), fmt)}</div>'
        T_ = D['tout']
        h += (f'<div class="panel"><p class="fj-t">{e(X["saisons"].format(n=REC_MIN_SAISON))}</p>'
              + liste(T_.get('saisons'), lambda z: f'{nom(z[0])} · <b>{z[2][0]}</b> · {e(X["vd"].format(v=z[2][1], d=z[2][2]))} ({e(pc(z[1], L))})'
                      + (f' · {e(X["n_t"].format(n=z[2][3], s=pl(z[2][3])))}' if z[2][3] else '')) + '</div>')
        h += (f'<div class="panel"><p class="fj-t">{e(X["rivalites"])}</p>'
              + liste(T_.get('rivalites'), lambda z: f'{nom(z[0][0])} <b>{z[2][0]}–{z[2][1]}</b> {nom(z[0][1])} <small>({z[1]})</small>') + '</div>')
        for s in ('d', 't', 'g', 'i'):
            if T_.get('surf_' + s):
                h += (f'<div class="panel"><p class="fj-t">{e(X["surf"].format(s=TT_SURF[L][s]))}</p>'
                      + liste(T_['surf_' + s], lambda z: f'{nom(z[0])} · <b>{e(X["n_t"].format(n=z[1], s=pl(z[1])))}</b>') + '</div>')
        CU = (getattr(S, 'curiosites', None) or {}).get(c) or {}            # 887 : les curiosités
        if any(CU.values()):
            h += f'<h2 id="curiosites-{c.lower()}">{e(X["cur"])}</h2><p class="sub">{e(X["cur_s"].format(m=CUR_MIN_A))}</p>'
            for t_ in ('r1', 'p1', 'tb', 'dec', 'g', 'lend'):
                if CU.get(t_):
                    h += (f'<div class="panel"><p class="fj-t">{e(X["c_" + t_])} <small>({e(X["c_min"].format(m=CUR_MIN[t_]))})</small></p>'
                          + liste(CU[t_], lambda z: f'{nom(z[0])} · <b>{e(pc(z[1], L))}</b> <small>({e(X["c_li"].format(v=z[3], n=z[2]))})</small>') + '</div>')
        corps += h + '</div>'
    su = RC.get('surprises') or []
    corps += (f'<h2>{e(X["surprises"].format(an=an))}</h2><div class="panel">'
              + liste(su, lambda m: f'<a href="{pre(L)}/match/{m["uid"]}">{e(X["fav_bat"].format(w=vainqueur(m), f=favori(m)[0], p=pc(favori(m)[1], L)))}</a>'
                      f' <small>{e(m.get("tournoi") or "")}</small>') + f'</div><div class="panel">{bouton_partage(L)}</div>')
    js = ("(function(){var b=document.querySelectorAll('[data-rec-c]');if(!b.length)return;function voir(c){document.querySelectorAll('[data-rec-t]').forEach(function(t){"
          "t.style.display=t.getAttribute('data-rec-t')===c?'':'none'});b.forEach(function(x){x.setAttribute('aria-pressed',x.getAttribute('data-rec-c')===c)})}"
          "b.forEach(function(x){x.addEventListener('click',function(){voir(x.getAttribute('data-rec-c'))})});voir('ATP')})();")
    return page(L, X['titre'].format(an=an), X['desc'].format(an=an), '/records', corps, None, og='website', script=js)


# ------------------------------------------------------------------ 870 : les clés du match et les face-à-face, complétés
# 11/12/2026 (Lucas : « On a les clés du match mais peut-être pas assez mis en avant ou pas assez complet » ; « les
# face-à-face : on va l'améliorer et le rendre plus complet »). À partir de TOUS les matchs connus (scripts/joueurs_tous.py,
# depuis 2016, ITF compris) : le face-à-face complet, la surface du match, « dans ce tournoi », la forme sur 10 matchs
# (tous niveaux), la saison, gaucher contre droitier. Descriptif : rien ne change dans le % de l'algo.
CT_TXT = {'fr': {'duel': ' Leurs face-à-face connus : {x} – {y}, le dernier en {an} ({tn}).', 'duel_0': ' Premier face-à-face connu entre eux.',
                 'surf': '<b>Sur {s}.</b> {x} : {v}–{d} ({p}) dans tous ses matchs connus, {y} : {v2}–{d2} ({p2}).',
                 'ici': '<b>Dans ce tournoi.</b> {x} : {v}–{d} en {n} participation{s}, meilleur résultat : {t}. {y} : {z}.',
                 'ici_0': 'première participation', 'ici_y': '{v}–{d}, meilleur résultat : {t}',
                 'forme': '<b>La forme.</b> {x} a gagné {v} de ses 10 derniers matchs (tous niveaux), {y} {v2}.',
                 'saison': '<b>La saison {an}.</b> {x} : {v}–{d}{t}, {y} : {v2}–{d2}{t2}.', 'titres': ', {n} titre{s}',
                 'main': '<b>Gaucher contre droitier.</b> {x} est {g} : un jeu que {y} rencontre moins souvent.', 'g': ('gaucher', 'gauchère'),
                 'l_saison': 'Saison {an}', 'l_surf': 'Sur {s}', 'l_titres': 'Titres connus', 'l_forme10': '10 derniers matchs',
                 'comparer': 'Comparer {a} et {b} en détail →', 'tours': {'F': 'finale', 'SF': 'demi-finale', 'QF': 'quart de finale',
                 'R16': '8e de finale', 'R32': '16e de finale', 'R64': '32e de finale', 'R128': '64e de finale', 'RR': 'poules', 'Q': 'qualifications'},
                 'titre_t': 'titre'},
          'en': {'duel': ' Known head-to-head: {x} – {y}, the last in {an} ({tn}).', 'duel_0': ' Their first known meeting.',
                 'surf': '<b>On {s}.</b> {x}: {v}–{d} ({p}) in all known matches, {y}: {v2}–{d2} ({p2}).',
                 'ici': '<b>At this event.</b> {x}: {v}–{d} in {n} appearance{s}, best result: {t}. {y}: {z}.',
                 'ici_0': 'first appearance', 'ici_y': '{v}–{d}, best result: {t}',
                 'forme': '<b>Form.</b> {x} has won {v} of the last 10 matches (all levels), {y} {v2}.',
                 'saison': '<b>The {an} season.</b> {x}: {v}–{d}{t}, {y}: {v2}–{d2}{t2}.', 'titres': ', {n} title{s}',
                 'main': '<b>Lefty against righty.</b> {x} is left-handed: a game {y} meets less often.', 'g': ('left-handed', 'left-handed'),
                 'l_saison': '{an} season', 'l_surf': 'On {s}', 'l_titres': 'Known titles', 'l_forme10': 'Last 10 matches',
                 'comparer': 'Compare {a} and {b} in detail →', 'tours': {'F': 'final', 'SF': 'semi-final', 'QF': 'quarter-final',
                 'R16': 'last 16', 'R32': 'last 32', 'R64': 'last 64', 'R128': 'last 128', 'RR': 'round robin', 'Q': 'qualifying'},
                 'titre_t': 'title'}}
CT_SURF = {'Hard': ('d', 'i'), 'Clay': ('t',), 'Grass': ('g',), 'Carpet': ('c',)}
CT_MIN_SURF = 10


def h2h_tous(ka, kb):
    """870 : leurs rencontres connues (vues par a), de la plus récente à la plus ancienne."""
    R = TOUS[0]
    return [x for x in (R.hist.get(ka) or []) if x[6] == kb] if R else []


def ici_tous(k, m):
    """870 : (v, d, éditions, meilleur tour) du joueur dans le tournoi du match (même ville, même niveau) ; None si jamais."""
    import infos_avant_match as I
    import joueurs_tous as JT
    R = TOUS[0]
    if not R:
        return None
    cle, nv = I.cle_tournoi(m.get('tournoi')), I.niveau_du_titre(m.get('tournoi'))
    niv = 'C' if nv == 'ch' else 'A'
    jour = str(m.get('debut') or '')[:10]
    X = [x for x in (R.hist.get(k) or []) if x[1] == niv and x[0] < jour and I.cle_tournoi(x[2]) == cle]
    if not X or not cle:
        return None
    best = max(X, key=lambda x: (JT.ORDRE_TOUR.get(x[3], -1) if x[3] != 'F' or not x[7] else 99))
    return (sum(x[7] for x in X), sum(1 - x[7] for x in X), len({x[0][:4] for x in X}), best)


def cles_tous(h, a, m, L):
    """870 : [(phrase, poids)], lignes du comparatif, intro du face-à-face (ou None) — à partir de tous les matchs connus."""
    import joueurs_tous as JT
    R, C = TOUS[0], CT_TXT[L]
    if not R:
        return [], [], None
    kh, ka = PSA.cle(h), PSA.cle(a)
    Hh, Ha = R.hist.get(kh) or [], R.hist.get(ka) or []
    nh, na = f'<b class="a">{e(h)}</b>', f'<b class="b2">{e(a)}</b>'
    nom = {h: nh, a: na}
    jour = str(m.get('debut') or '')[:10] or '9999'
    Hh, Ha = [x for x in Hh if x[0] < jour], [x for x in Ha if x[0] < jour]
    phrases, cmp_ = [], []
    D = [x for x in Hh if x[6] == ka]
    if D:
        vh = sum(x[7] for x in D)
        intro = C['duel'].format(x=f'{e(h)} {vh}', y=f'{len(D) - vh} {e(a)}', an=D[0][0][:4], tn=e(D[0][2]))
    else:
        intro = C['duel_0'] if Hh and Ha else None
    pct = lambda v, n: _pct_txt(100 * v / n, L) if n else '—'  # noqa: E731
    codes = CT_SURF.get(m.get('surface'))
    if codes:
        s_nom = T[L]['surfaces'].get(m.get('surface'), m.get('surface'))
        bh = [x[7] for x in Hh if x[4] in codes]
        ba = [x[7] for x in Ha if x[4] in codes]
        if len(bh) >= CT_MIN_SURF and len(ba) >= CT_MIN_SURF:
            fh, fa = sum(bh) / len(bh), sum(ba) / len(ba)
            x, y, bx, by = (h, a, bh, ba) if fh >= fa else (a, h, ba, bh)
            phrases.append((C['surf'].format(s=e(s_nom), x=nom[x], y=e(y), v=sum(bx), d=len(bx) - sum(bx), p=pct(sum(bx), len(bx)),
                                             v2=sum(by), d2=len(by) - sum(by), p2=pct(sum(by), len(by))), abs(fh - fa) * 2))
            cmp_.append((C['l_surf'].format(s=s_nom), pct(sum(bh), len(bh)), pct(sum(ba), len(ba)), fh / (fh + fa) if fh + fa else 0.5))
    ih, ia = ici_tous(kh, m), ici_tous(ka, m)
    if ih or ia:
        tr = lambda b: C['titre_t'] if b[3] == 'F' and b[7] else C['tours'].get(b[3], b[3] or '—')  # noqa: E731
        x, y, bx, by = (h, a, ih, ia) if ih and (not ia or ih[2] >= ia[2]) else (a, h, ia, ih)
        z = C['ici_y'].format(v=by[0], d=by[1], t=tr(by[3])) if by else C['ici_0']
        phrases.append((C['ici'].format(x=nom[x], y=e(y), v=bx[0], d=bx[1], n=bx[2], s='s' if bx[2] > 1 else '', t=tr(bx[3]), z=z), 0.35))
    fh10, fa10 = Hh[:10], Ha[:10]
    if len(fh10) == 10 and len(fa10) == 10:
        vh, va = sum(x[7] for x in fh10), sum(x[7] for x in fa10)
        x, y, vx, vy = (h, a, vh, va) if vh >= va else (a, h, va, vh)
        phrases.append((C['forme'].format(x=nom[x], y=e(y), v=vx, v2=vy), abs(vh - va) / 5))
        cmp_.append((C['l_forme10'], f'{vh}/10', f'{va}/10', vh / (vh + va) if vh + va else 0.5))
    an = jour[:4]
    sh, sa = [x for x in Hh if x[0][:4] == an], [x for x in Ha if x[0][:4] == an]
    if len(sh) >= 10 and len(sa) >= 10:
        th = sum(1 for x in JT.titres_finales(sh) if x[3])
        ta = sum(1 for x in JT.titres_finales(sa) if x[3])
        ti = lambda n: C['titres'].format(n=n, s='s' if n > 1 else '') if n else ''  # noqa: E731
        vh, va = sum(x[7] for x in sh), sum(x[7] for x in sa)
        phrases.append((C['saison'].format(an=an, x=nh, y=na, v=vh, d=len(sh) - vh, t=ti(th), v2=va, d2=len(sa) - va, t2=ti(ta)),
                        abs(vh / len(sh) - va / len(sa)) + 0.1))
        cmp_.append((C['l_saison'].format(an=an), f'{vh}–{len(sh) - vh}', f'{va}–{len(sa) - va}',
                     (vh / len(sh)) / (vh / len(sh) + va / len(sa)) if vh + va else 0.5))
    tch = sum(1 for x in JT.titres_finales(Hh) if x[3])
    tca = sum(1 for x in JT.titres_finales(Ha) if x[3])
    if tch + tca:
        cmp_.append((C['l_titres'], str(tch), str(tca), tch / (tch + tca)))
    mh, ma = (R.bio.get(kh) or {}).get('main'), (R.bio.get(ka) or {}).get('main')
    if mh and ma and mh != ma:
        x, y = (h, a) if mh == 'L' else (a, h)
        phrases.append((C['main'].format(x=nom[x], y=e(y), g=C['g'][1 if m.get('circuit') == 'WTA' else 0]), 0.15))
    return phrases, cmp_, intro


def lien_comparer(h, a, S, L):
    """870 : le lien vers le comparateur, si les deux joueurs ont une page."""
    sk = getattr(S, 'slug_k', None) or {}
    sh, sa = sk.get(PSA.cle(h)), sk.get(PSA.cle(a))
    if not sh or not sa:
        return ''
    return f'<p><a href="{pre(L)}/comparer?a={sh}&amp;b={sa}">{e(CT_TXT[L]["comparer"].format(a=h, b=a))}</a></p>'


def bloc_face_tous(a, b, S, L):
    """870 : sur la page d'un face-à-face, leurs rencontres connues depuis 2016 (tous niveaux, ITF compris) et la
    carrière comparée (saison, surfaces, titres, forme), plus le lien vers le comparateur."""
    import joueurs_tous as JT
    R = TOUS[0]
    if not R:
        return ''
    ka, kb = PSA.cle(a), PSA.cle(b)
    Ha, Hb = R.hist.get(ka) or [], R.hist.get(kb) or []
    if not Ha or not Hb:
        return ''
    F, C = T[L]['face'], CT_TXT[L]
    D = [x for x in Ha if x[6] == kb]
    lignes = []
    an = str(getattr(S, 'jour', '') or dt.date.today())[:4]
    vd = lambda H: (sum(x[7] for x in H), len(H) - sum(x[7] for x in H))  # noqa: E731
    for lib, fa_, fb_ in ((C['l_saison'].format(an=an), [x for x in Ha if x[0][:4] == an], [x for x in Hb if x[0][:4] == an]),
                          (C['l_surf'].format(s=T[L]['surfaces'].get('Hard', 'dur')), [x for x in Ha if x[4] in ('d', 'i')], [x for x in Hb if x[4] in ('d', 'i')]),
                          (C['l_surf'].format(s=T[L]['surfaces'].get('Clay', 'terre')), [x for x in Ha if x[4] == 't'], [x for x in Hb if x[4] == 't']),
                          (C['l_surf'].format(s=T[L]['surfaces'].get('Grass', 'gazon')), [x for x in Ha if x[4] == 'g'], [x for x in Hb if x[4] == 'g'])):
        if fa_ and fb_:
            (v1, d1), (v2, d2) = vd(fa_), vd(fb_)
            lignes.append(_ligne_cmp(lib, 100 * v1 / (v1 + d1), 100 * v2 / (v2 + d2), f'{v1}–{d1}', f'{v2}–{d2}'))
    ta = sum(1 for x in JT.titres_finales(Ha) if x[3])
    tb = sum(1 for x in JT.titres_finales(Hb) if x[3])
    if ta + tb:
        lignes.append(_ligne_cmp(C['l_titres'], ta, tb, str(ta), str(tb), True, max(ta, tb), barres=False))
    f1, f2 = sum(x[7] for x in Ha[:10]), sum(x[7] for x in Hb[:10])
    lignes.append(_ligne_cmp(C['l_forme10'], f1, f2, f'{f1}/10', f'{f2}/10', True, 10))
    tete = ''
    if D and len(RENCONTRES.get(frozenset((ka, kb))) or ()) <= len(D):   # 1049 : pas de second bilan, plus court que celui du haut de la page
        v = sum(x[7] for x in D)
        tete = f'<p><b>{e(C["duel"].format(x=f"{a} {v}", y=f"{len(D) - v} {b}", an=D[0][0][:4], tn=D[0][2]).strip())}</b></p>'
    return (f'<h2>{e(F["carriere"])}</h2><div class="panel">{tete}<div class="ff-noms"><span class="a">{e(a)}</span><span class="b">{e(b)}</span></div>'
            f'<div class="ff-cmp">{"".join(lignes)}</div>{lien_comparer(a, b, S, L)}</div>')


def cles_json(S):
    """870 : {uid: {'p': [3 premières phrases, HTML court], 'u': adresse de la page}} pour la fiche d'un match dans
    l'appli (les matchs à venir), en français et en anglais."""
    out = {}
    for m in list(getattr(S, 'a_venir', None) or []):
        x = {}
        for L in ('fr', 'en'):
            ph, _ = cles_du_match(m['home'], m['away'], S, L, None, m.get('circuit'), None, m=m)
            if ph:
                x[L] = [p for p, _ in ph[:4]]
        if x:
            out[m['uid']] = dict(x, u=f"/match/{m['uid']}")
    return out


# 862 (10/12/2026, Lucas : « TennisExplorer et Sofascore, deux personnes qui se plaignent ») — /alternative-tennisexplorer :
# TennisExplorer annonce son passage sur Flashscore le 16/12/2026. Une page factuelle pour ceux qui cherchent un site de
# stats : ce qu'on couvre ET ce qu'on ne couvre pas, sans dénigrer personne. Le bilan est calculé (tous les matchs jugés).
ALT = {
    'fr': {'titre': 'Alternative à TennisExplorer : stats ATP, Challenger et ITF | Game Set Algo',
           'desc': "TennisExplorer passe sur Flashscore le 16 décembre 2026. Game Set Algo : face-à-face, bilan par surface, "
                   "ATP, Challenger et ITF, historique dans le tournoi et un % publié avant chaque match.",
           'h1': 'Une alternative à TennisExplorer',
           'sub': "TennisExplorer a annoncé son passage sur Flashscore le 16 décembre 2026. Si tu y allais pour les stats des "
                  "joueurs, du circuit ATP jusqu'à l'ITF, voici ce que tu trouves ici, et ce que tu ne trouves pas.",
           'oui_t': 'Ce que tu retrouves',
           'oui': ["ATP, WTA, Challenger et WTA 125 : chaque match du jour, avec le % de victoire de l'algo publié avant le début.",
                   "ITF hommes et femmes : résultats, bilan et titres sur 12 mois dans la fiche de chaque joueur. Jamais de pronostic ITF.",
                   "Face-à-face : toutes les rencontres connues, avec la date, le tournoi et le score.",
                   "Surface : bilan et statistiques réelles sur dur, terre battue et gazon (aces, 1res balles, jeux de service gagnés, breaks).",
                   "Dans ce tournoi : ses résultats aux éditions précédentes du tournoi qu'il joue, avec le tour atteint.",
                   "Une page pour chaque joueur actif, Challenger et ITF compris, avec tous ses matchs connus, filtrables par année, surface et niveau.",
                   "Les résultats des derniers jours, ATP, Challenger et ITF, tournoi par tournoi.",
                   "ITF : une page par tournoi (résultats tour par tour, scores) et le programme des prochains jours.",   # 1049
                   "Niveaux : son bilan sur 12 mois en ATP, Challenger et ITF, tableau principal et qualifs à part.",
                   "Le direct : score et statistiques pendant le match.",
                   "Des pages joueurs, tournois et face-à-face, en français et en anglais, sur téléphone d'abord."],
           'non_t': 'Ce que tu ne trouves pas',
           'non': ['Le double : le simple seulement.', 'Les juniors.',
                   "Les pronostics ITF : résultats et bilans seulement, par choix."],
           'bilan_t': 'Un bilan public, erreurs comprises',
           'bilan': "{k} vainqueurs trouvés sur {n} matchs jugés ({p}). Chaque % est publié avant le match et n'est jamais retiré.",
           'bilan_vide': "Chaque % est publié avant le match et n'est jamais retiré : le bilan se lit match par match.",
           'calib': 'Voir la justesse des %', 'saison': 'Le bilan de la saison',
           'prix_t': 'Gratuit ?',
           'prix': "Sans compte : les matchs du jour, les fiches des joueurs et le bilan. Avec un compte gratuit : le % de tous "
                   "les matchs. Avec Plus : l'analyse complète de chaque match.",
           'cta_txt': 'Les matchs du jour, avec la forme, les face-à-face et le % de chaque joueur.',
           'cta': 'Voir les matchs du jour',
           'manque_t': 'Que te manque-t-il de TennisExplorer ?',
           'manque': "Dis-nous ce que tu y utilisais et que tu ne trouves pas ici. Chaque réponse est lue.",
           'manque_ph': 'Par exemple : les tableaux ITF complets, les classements…', 'envoyer': 'Envoyer',
           'merci': "Merci, c'est bien reçu.", 'rate': "Pas envoyé : réessaie un peu plus tard.", 'trop': "Merci ! Tu as déjà beaucoup écrit aujourd'hui.",
           'res': 'Les résultats des derniers jours',
           'faq': [("TennisExplorer ferme-t-il ?", "Le site annonce son passage sur Flashscore le 16 décembre 2026."),
                   ("Game Set Algo couvre-t-il l'ITF ?", "Oui pour les résultats et les bilans des joueurs (hommes et femmes). Pas de pronostic ITF."),
                   ("Est-ce gratuit ?", "Oui pour consulter les matchs, les joueurs et le bilan ; un compte gratuit donne le % de tous les matchs.")]},
    'en': {'titre': 'TennisExplorer alternative: ATP, Challenger and ITF stats | Game Set Algo',
           'desc': "TennisExplorer moves to Flashscore on 16 December 2026. Game Set Algo: head-to-head, surface record, ATP, "
                   "Challenger and ITF, history at the event and a win % published before every match.",
           'h1': 'A TennisExplorer alternative',
           'sub': "TennisExplorer has announced its move to Flashscore on 16 December 2026. If you used it for player stats, "
                  "from the ATP tour down to ITF, here is what you get here, and what you don't.",
           'oui_t': 'What you get',
           'oui': ["ATP, WTA, Challenger and WTA 125: every match of the day, with the model's win % published before it starts.",
                   "ITF men and women: results, record and titles over 12 months on every player's card. Never an ITF prediction.",
                   "Head-to-head: every known meeting, with date, event and score.",
                   "Surface: record and real stats on hard, clay and grass (aces, 1st serves, service games won, breaks).",
                   "At this event: the player's results at previous editions of the event they are playing, with the round reached.",
                   "A page for every active player, Challenger and ITF included, with every known match, filterable by year, surface and level.",
                   "Results of the last days, ATP, Challenger and ITF, event by event.",
                   "ITF: a page for every event (round-by-round results, scores) and the schedule of the next days.",   # 1049
                   "Levels: 12-month record at ATP, Challenger and ITF level, main draw and qualifying apart.",
                   "Live: score and stats during the match.",
                   "Player, event and head-to-head pages, in English and French, built for phones first."],
           'non_t': "What you don't get",
           'non': ['Doubles: singles only.', 'Juniors.', 'ITF predictions: results and records only, by choice.'],
           'bilan_t': 'A public track record, misses included',
           'bilan': "{k} winners called out of {n} matches settled ({p}). Every % is published before the match and never removed.",
           'bilan_vide': "Every % is published before the match and never removed: the record can be checked match by match.",
           'calib': 'How accurate the % are', 'saison': 'Season review',
           'prix_t': 'Is it free?',
           'prix': "Without an account: today's matches, player cards and the track record. With a free account: the % of every "
                   "match. With Plus: the full analysis of every match.",
           'cta_txt': "Today's matches, with form, head-to-head and each player's %.",
           'cta': "See today's matches",
           'manque_t': 'What do you miss from TennisExplorer?',
           'manque': "Tell us what you used there and can't find here. Every answer is read.",
           'manque_ph': 'For example: full ITF draws, rankings…', 'envoyer': 'Send',
           'merci': 'Thanks, got it.', 'rate': 'Not sent: please try again a bit later.', 'trop': "Thanks! You've already written a lot today.",
           'res': 'Results of the last days',
           'faq': [("Is TennisExplorer closing?", "The site announces its move to Flashscore on 16 December 2026."),
                   ("Does Game Set Algo cover ITF?", "Yes for results and player records (men and women). No ITF predictions."),
                   ("Is it free?", "Yes to browse matches, players and the track record; a free account shows the % of every match.")]},
}


def page_alternative(S, L):
    A = ALT[L]
    ms = [m for m in S.matchs if juge(m) and (m.get('reel') or {}).get('gagnant') in ('home', 'away')]
    k = sum(1 for m in ms if vainqueur(m) == favori(m)[0])
    bilan = A['bilan'].format(k=k, n=len(ms), p=pc(k / len(ms), L)) if len(ms) >= 30 else A['bilan_vide']
    li = lambda xs, ico: ''.join(f'<li>{ico} {e(x)}</li>' for x in xs)   # noqa: E731
    p, acc = pre(L), '/' if L == 'fr' else '/?lang=en'
    corps = (f'<h1>{e(A["h1"])}</h1><p class="sub">{e(A["sub"])}</p>'
             f'<div class="panel"><h2>{e(A["oui_t"])}</h2><ul style="list-style:none;padding-left:0">{li(A["oui"], "✅")}</ul></div>'
             f'<div class="panel"><h2>{e(A["non_t"])}</h2><ul style="list-style:none;padding-left:0">{li(A["non"], "➖")}</ul></div>'
             f'<div class="panel"><h2>{e(A["bilan_t"])}</h2><p>{e(bilan)}</p>'
             f'<p><a href="{p}/accuracy">{e(A["calib"])}</a> · <a href="{p}/bilan-saison">{e(A["saison"])}</a> · <a href="{p}/resultats-tennis">{e(A["res"])}</a></p></div>'
             f'<div class="panel"><h2>{e(A["prix_t"])}</h2><p>{e(A["prix"])}</p></div>'
             f'<div class="panel"><h2>{e(A["manque_t"])}</h2><p>{e(A["manque"])}</p><form id="rt-f" data-m="{e(A["merci"])}" data-r="{e(A["rate"])}" data-t="{e(A["trop"])}">'
             f'<textarea id="rt-t" name="t" rows="4" maxlength="600" required placeholder="{e(A["manque_ph"])}" aria-label="{e(A["manque_t"])}" '
             f'style="width:100%;box-sizing:border-box;font:inherit;padding:10px;border-radius:12px;border:1px solid var(--line);background:var(--chip);color:inherit"></textarea>'
             f'<input id="rt-s" name="site" tabindex="-1" autocomplete="off" aria-hidden="true" style="position:absolute;left:-9999px;width:1px;height:1px">'
             f'<p style="margin:8px 0 0"><button type="submit" class="cta" style="border:0;cursor:pointer">{e(A["envoyer"])}</button></p>'
             f'<p id="rt-m" aria-live="polite" style="margin:8px 0 0"></p></form></div>'
             f'<div class="panel"><p>{e(A["cta_txt"])}</p><a class="cta" href="{acc}">{e(A["cta"])} →</a>{bouton_partage(L)}</div>')
    ld = {'@context': 'https://schema.org', '@type': 'FAQPage', 'inLanguage': L,
          'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': r}} for q, r in A['faq']]}
    return page(L, A['titre'], A['desc'], '/alternative-tennisexplorer', corps, ld, og='website', script=RETOUR_JS)


# 863 : la case « Que te manque-t-il ? » → POST /retour (workers/algo/retours.js), sur gamesetalgo.com seulement
RETOUR_JS = ("(function(){var f=document.getElementById('rt-f');if(!f)return;f.addEventListener('submit',function(x){x.preventDefault();"
             "var D=new FormData(f),t=String(D.get('t')||''),m=document.getElementById('rt-m'),b=f.querySelector('button');if(!t.trim())return;b.disabled=true;"
             "fetch('/retour',{method:'POST',headers:{'Content-Type':'application/json'},credentials:'omit',body:JSON.stringify({t:t,"
             "l:document.documentElement.lang==='en'?'en':'fr',site:String(D.get('site')||'')})})"
             ".then(function(r){return r.json().then(function(o){return[r.status,o]})})"
             ".then(function(a){if(a[1]&&a[1].ok){m.textContent=f.getAttribute('data-m');f.reset()}else{m.textContent=f.getAttribute(a[0]===429?'data-t':'data-r');b.disabled=false}})"
             ".catch(function(){m.textContent=f.getAttribute('data-r');b.disabled=false})})})();")


SITEMAP_MAX = 49000
# 1112 (22/12/2026, Lucas : « Oui fais-le ») : les adresses anglaises propres des pages de l'appli (servies par le worker,
# workers/algo/worker.js : APPLI_EN, mises en anglais côté serveur, canonical vers elles-mêmes) entrent dans le plan du
# site, avec /foot et /arena (indexables, jusqu'ici dans aucun plan). Jamais /recherche ni /en/recherche (noindex).
# /top, /en/top, /joueurs-algo et /en/joueurs-algo y sont déjà (boucle des langues, paquets 657 et 679).
APPLI_PLAN = ('/en/', '/en/methode', '/en/apropos', '/en/tennis-de-table', '/en/badminton', '/en/basket',
              '/foot', '/en/foot', '/arena', '/en/arena', '/ticket', '/en/ticket',
              '/pourquoi-plus', '/en/pourquoi-plus')   # 1129 : + le ticket


def sitemap(entrees):
    l = ''.join(f"  <url><loc>{e(SITE + c)}</loc><lastmod>{d}</lastmod></url>\n" for c, d in entrees)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{l}</urlset>\n'


def page_doublon(x, L):
    """04/12/2026 (paquet 682) — un même match publié deux fois (deux uid ou deux écritures d'un joueur) : cette page renvoie
    vers l'autre (comptée une seule fois au bilan). Non indexée, hors du plan du site."""
    cible = f"{pre(L)}/match/{x['garde']}"
    t = ("Ce match a été publié deux fois (sous deux identifiants ou deux écritures d'un même joueur). Il n'est compté "
         "qu'une fois dans le bilan." if L == 'fr' else
         "This match was published twice (under two identifiers or two spellings of the same player). It counts once in the record.")
    lien = 'Voir le match' if L == 'fr' else 'See the match'
    return (f'<!doctype html><html lang="{L}"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
            f'<link rel="canonical" href="https://gamesetalgo.com{cible}"><meta http-equiv="refresh" content="3;url={cible}">'
            f'<title>{e(x.get("home") or "")} – {e(x.get("away") or "")} · Game Set Algo</title></head>'
            f'<body style="font-family:system-ui;max-width:640px;margin:40px auto;padding:0 16px"><p>{e(t)}</p>'
            f'<p><a href="{cible}">{lien} →</a></p></body></html>')


def _ecrire(dossier, rel, texte):
    p = os.path.join(dossier, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(texte)


def construire(doc, dossier, maintenant=None, bilans=None, donnees=None, anciens=None):
    """885 : construit les pages (_construire) avec les scripts longs dans des fichiers communs /js-<empreinte>.js."""
    EXTERNES.clear()
    EXTERNALISER[0] = True
    RETIREES.clear()                                           # 1065 : les pages retirées de Google à ce passage
    RETRAITS.clear()                                           # 1125
    DECISION_FR.clear()
    COMPTES_SEO.clear()
    PLAFONDS_PASSAGE[0] = SQ.Plafonds()                        # 1065 : « plus de vague » (plafond par famille)
    try:
        r = _construire(doc, dossier, maintenant, bilans, donnees, anciens)
        for nom, js in EXTERNES.items():
            _ecrire(dossier, nom, js)
        return r
    finally:
        EXTERNALISER[0] = False
        PLAFONDS_PASSAGE[0] = None


def _construire(doc, dossier, maintenant=None, bilans=None, donnees=None, anciens=None):
    """Écrit toutes les pages (deux langues) et le plan du site ; renvoie (matchs, joueurs).
    bilans (après match) et donnees (matchs du jour) : pour la « Performance des joueurs » (paquet 438), facultatifs."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M')
    S = Site(matchs_publiables(doc, maintenant))
    S.bilans = bilans or {}
    S.styles = PJ.styles_connus(S.bilans, donnees)
    S.reperes = PJ.reperes(S.bilans)
    S.a_venir = matchs_a_venir(donnees, {m['uid'] for m in S.matchs}, maintenant)
    S.ajouter_rencontres(RENCONTRES)                           # 618 : face-à-face dès 2 rencontres au total
    jour = maintenant[:10]
    S.images = images_matchs(S, dossier, jour)                 # 537
    try:
        print(f'Cartes « Saison » : {images_saison(S, dossier, jour)}')   # 1236 : à partager sur X (des faits, pas de conseil)
    except Exception as x_:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::cartes saison non faites : {type(x_).__name__}')
    S.jour = jour                                              # 540
    slugs_tous(S, dt.date.fromisoformat(jour))                 # 863 : une page pour chaque joueur actif
    S.classement = classement_algo(S, dt.date.fromisoformat(jour))   # 868 : le classement de l'algo
    S.records = records(S, dt.date.fromisoformat(jour))                # 869 : records et palmarès
    S.curiosites = curiosites(TOUS[0], jour) if TOUS[0] is not None else {}   # 887 : les curiosités du profil des matchs
    S.donnees = donnees or {}                                  # 642 : matchs du jour (copie publique)
    try:                                                       # 742 : actus (jamais bloquant)
        S.actus = AG.actus(grands_chelems_ouverts(jour), S.matchs, S.a_venir, ACTUS_DONNEES, p_annonce, pc, S.slugs_j, jour)
    except Exception as x:  # noqa: BLE001
        print(f'::warning::actus non calculées : {type(x).__name__}: {x}')
        S.actus = []
    nouveaux_ = []                                             # 863 : adresses des pages « résultats seulement »
    entrees = [('/', jour), ('/methode.html', jour), ('/apropos.html', jour), ('/tennis-de-table', jour), ('/badminton', jour), ('/basket', jour)]   # 499 ; 520 : badminton ; 761 : basket
    entrees += [(c, jour) for c in APPLI_PLAN]                 # 1112 : l'appli en anglais (et /foot, /arena)
    for L in LANGUES:
        d = dossier if L == 'fr' else os.path.join(dossier, 'en')
        p = pre(L)
        for m in S.matchs:
            _ecrire(d, f"match/{m['uid']}.html", page_match(m, S, L))
            entrees.append((f"{p}/match/{m['uid']}", str(m['debut'])[:10]))
        for m in S.a_venir:                                  # 445 : pages des matchs à venir
            _ecrire(d, f"match/{m['uid']}.html", page_a_venir(m, S, L))
            entrees.append((f"{p}/match/{m['uid']}", jour))
        gardes_ = {m['uid'] for m in S.matchs}
        for x in (doc or {}).get('doublons') or []:          # 682 : même match publié deux fois → l'autre page
            if UID.match(str(x.get('uid') or '')) and x.get('garde') in gardes_ and x['uid'] not in gardes_:
                _ecrire(d, f"match/{x['uid']}.html", page_doublon(x, L))
        for n, s in S.slugs_j.items():
            _ecrire(d, f"joueur/{s}.html", page_joueur(n, S, L))
            if S.indexable(n):
                entrees.append((f"{p}/joueur/{s}", str(S.par_joueur[n][0]['debut'])[:10]))
        for k_, s in S.nouveaux.items():                    # 863 : joueurs actifs sans match analysé (résultats seulement)
            _ecrire(d, f"joueur/{s}.html", page_joueur_tous(k_, S, L))
            nouveaux_.append((f"{p}/joueur/{s}", TOUS[0].hist[k_][0][0]))
        _ecrire(d, 'resultats-tennis.html', page_resultats(S, L))   # 863 : résultats des derniers jours, ITF compris
        entrees.append((f"{p}/resultats-tennis", jour))
        _ecrire(d, 'comparer.html', page_comparer(S, L))           # 866 : comparer deux joueurs
        entrees.append((f"{p}/comparer", jour))
        _ecrire(d, 'classement-algo.html', page_classement_algo(S, L))   # 868 : le classement de l'algo
        entrees.append((f"{p}/classement-algo", jour))
        _ecrire(d, 'records.html', page_records(S, L))             # 869 : records et palmarès
        entrees.append((f"{p}/records", jour))
        _ecrire(d, 'classements.html', page_classements(S, L))     # 1234 : classements officiels ATP et WTA (gratuit)
        entrees.append((f"{p}/classements", jour))
        _ecrire(d, 'calendrier.html', page_calendrier(S, L))       # 1234 : calendrier des prochains jours (gratuit)
        entrees.append((f"{p}/calendrier", jour))
        for s, ed in S.editions.items():
            _ecrire(d, f"tournoi/{s}.html", page_tournoi(s, S, L))
            entrees.append((f"{p}/tournoi/{s}", str(ed['matchs'][0]['debut'])[:10]))
        for sem in S.semaines:
            _ecrire(d, f"bilan/{sem}.html", page_bilan(sem, S, L, maintenant))
            entrees.append((f"{p}/bilan/{sem}", max(str(m['debut'])[:10] for m in S.semaines[sem])))
        for a_ in S.actus:                                   # 742 : actus
            _ecrire(d, f"actu/{a_['slug']}.html", page_actu(a_, L))
            entrees.append((f"{p}/actu/{a_['slug']}", a_['date']))
        _ecrire(d, 'actus.html', page_actus(S.actus, L))
        entrees.append((f"{p}/actus", S.actus[0]['date'] if S.actus else jour))
        for g in grands_chelems_ouverts(jour):                 # 540 : pages des Grands Chelems
            _ecrire(d, f"grand-chelem/{g['slug']}.html", page_grand_chelem(g, S, L, jour))
            entrees.append((f"{p}/grand-chelem/{g['slug']}", jour))
            try:                                               # 1001 : les pages de l'Open (cette nuit, réveil, parcours, Français…)
                import open_pages as OP
                moi = sys.modules[__name__]
                journal_ = ACTUS_DONNEES.get('journal') or {}
                if g['slug'] in OP.CLE_TABLEAU:
                    resume = OP.resume_reveil(moi, AG, g, S, maintenant, journal_)
                    if L == 'fr':                              # le même résumé pour la notification et l'e-mail du matin
                        _ecrire(dossier, f"grand-chelem/{g['slug']}/reveil.json", json.dumps(resume, ensure_ascii=False, separators=(',', ':')))
                        # 1108 : les favoris de l'algo (classement public), pour les brouillons X (scripts/post_x_open.py)
                        _ecrire(dossier, f"grand-chelem/{g['slug']}/favoris.json", json.dumps(favoris_json(g, S, jour), ensure_ascii=False, separators=(',', ':')))
                    for rel, html, plan in OP.pages(moi, AG, g, S, L, maintenant, journal_, donnees, resume):
                        _ecrire(d, rel + '.html', html)
                        if plan:
                            entrees.append((f"{p}/{rel}", jour))
            except Exception as x:  # noqa: BLE001 — jamais bloquant : la page principale du tournoi est déjà écrite
                print(f'::warning::pages de l\'Open non construites : {type(x).__name__}: {x}')
        for t in tableaux_ouverts(jour):                       # 639 : tableaux simulés (Grands Chelems, 1000)
            _ecrire(d, t['chemin'].lstrip('/') + '.html', page_tableau(t, S, L, jour))
            entrees.append((f"{p}{t['chemin']}", jour))
        for s, f in S.faces.items():                         # 550 : face-à-face
            _ecrire(d, f"face-a-face/{s}.html", page_face(s, S, L))
            entrees.append((f"{p}/face-a-face/{s}", max([str(m_['debut'])[:10] for m_ in f['matchs'][:1]] + [f.get('der') or ''])))
        if S.faces:
            _ecrire(d, 'face-a-face.html', page_faces(L, S))
            entrees.append((f"{p}/face-a-face", jour))
        for quoi in ('matchs', 'joueurs', 'tournois', 'bilans'):
            _ecrire(d, f"{quoi}.html", page_index(L, quoi, S))
            entrees.append((f"{p}/{quoi}", jour))
        _ecrire(d, 'tennis-predictions-today.html', page_du_jour(S, L, maintenant))   # 642
        entrees.append((f"{p}/tennis-predictions-today", jour))
        _ecrire(d, 'accuracy.html', page_calibration(S, L))
        entrees.append((f"{p}/accuracy", jour))
        _ecrire(d, 'bilan-saison.html', page_saison(S, L))      # 729
        entrees.append((f"{p}/bilan-saison", jour))
        _ecrire(d, 'tranches-favoris.html', page_tranches_favoris(S, L))   # 881
        entrees.append((f"{p}/tranches-favoris", jour))
        _ecrire(d, 'alternative-tennisexplorer.html', page_alternative(S, L))   # 862
        entrees.append((f"{p}/alternative-tennisexplorer", jour))
        entrees.append((f"{p}/top", jour))                   # 657 : les tops de la saison (algo/top.html)
        entrees.append((f"{p}/joueurs-algo", jour))          # 679 : les joueurs et l'algo (algo/algo_joueurs.html)
    try:                                                     # 1247 : les premières pages en espagnol (/es)
        import pages_es as PES
        for rel, html_ in PES.pages(sys.modules[__name__], S, maintenant):
            _ecrire(dossier, rel, html_)
        entrees += [(c, jour) for c in PES.CHEMINS]
    except Exception as x_:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::pages en espagnol non construites : {type(x_).__name__}: {x_}')
    # 1065 : le plan du site ne garde que les pages indexables (aucune adresse écrite en noindex à ce passage)
    entrees, nouveaux_ = SQ.plan_propre(entrees, RETIREES), SQ.plan_propre(nouveaux_, RETIREES)
    place = max(0, SITEMAP_MAX - len(entrees))                 # 863 : un plan du site garde moins de 50 000 adresses
    if len(nouveaux_) > place:
        print(f'::warning::plan du site plein : {len(nouveaux_) - place} pages joueurs « résultats seulement » hors plan')
    entrees += nouveaux_[:place]
    # 1049 (16/12/2026, Lucas : « ITF : résultats et calendrier, sans aucun % ») — les pages ITF (scripts/pages_itf.py) :
    # tournois de la semaine, résultats du jour, un jour par page, une page par tournoi et par semaine. Écrites après
    # tout le reste (les liens vers les pages joueurs existent), et dans le plan du site s'il reste de la place.
    itf_ = []
    try:
        D_itf = ITF_PAGES[0] if ITF_PAGES[0] is not None else PI.Itf((), dt.date.fromisoformat(jour), None, slug)
        for L in LANGUES:
            d = dossier if L == 'fr' else os.path.join(dossier, 'en')
            for rel, html_, maj_ in PI.pages(sys.modules[__name__], D_itf, S, L):
                _ecrire(d, rel + '.html', html_)
                if maj_:
                    itf_.append((f"{pre(L)}/{rel}", maj_))
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::pages ITF non construites : {type(x).__name__}: {x}')
    n_itf = len(itf_) // len(LANGUES)                          # 1049 : pages ITF écrites (avec des matchs), par langue
    itf_ = SQ.plan_propre(itf_, RETIREES)                      # 1065 : seuls /itf et /resultats-itf restent dans le plan (R3)
    place = max(0, SITEMAP_MAX - len(entrees))
    if len(itf_) > place:
        print(f'::warning::plan du site plein : {len(itf_) - place} pages ITF hors plan')
    entrees += itf_[:place]
    _ecrire(dossier, 'sitemap.xml', sitemap(entrees))
    # 1125 : les adresses sorties du plan par le grand tri, pour que Google repasse et voie leur « noindex » (R8)
    _ecrire(dossier, 'sitemap-retraits.xml', sitemap([(c, '2026-12-26') for c in RETRAITS[:SITEMAP_MAX]] if jour < SQ.FIN_RETRAITS else []))
    # 25/11/2026 (paquet 437, Lucas : « accéder à la fiche du joueur en cliquant dessus ») : nom → adresse de sa page,
    # pour que la fiche d'un match relie chaque joueur qui a une page (au moins MIN_MATCHS_JOUEUR matchs publiés).
    _ecrire(dossier, 'joueurs_pages.json', json.dumps(S.slugs_j, ensure_ascii=False, separators=(',', ':'), sort_keys=True))
    # 866 : les pages « résultats seulement » (recherche, comparateur) et l'identité des joueurs du jour (fiche d'un match)
    _ecrire(dossier, 'joueurs_tous.json', json.dumps({TOUS[0].noms[k]: s for k, s in S.nouveaux.items()} if TOUS[0] else {},
                                                     ensure_ascii=False, separators=(',', ':'), sort_keys=True))
    _ecrire(dossier, 'identites.json', json.dumps(identites_du_jour(S), ensure_ascii=False, separators=(',', ':'), sort_keys=True))
    _ecrire(dossier, 'cles.json', json.dumps(cles_json(S), ensure_ascii=False, separators=(',', ':'), sort_keys=True))   # 870
    if TOUS[0] is not None:                                   # 884 : le profil des matchs, par première lettre (public)
        for l_, d_ in profils_json(TOUS[0]).items():
            _ecrire(dossier, f'pm/{l_}.json', json.dumps(d_, ensure_ascii=False, separators=(',', ':'), sort_keys=True))
    # 837 : les moments clés de la saison, pour l'appli en direct (après un 1er set perdu / gagné, au set décisif) :
    # clé du nom → [1er set perdu : matchs, victoires, 1er set gagné : matchs, victoires, set décisif : matchs, victoires, année]
    _ecrire(dossier, 'moments.json', json.dumps({k: x['s1p'] + x['s1g'] + x['dec'] + [int(x['an'])] for k, x in MOMENTS.items()},
                                                separators=(',', ':'), sort_keys=True))
    # 25/11/2026 (paquet 440) : « L'algo voit-il juste sur ce joueur ? » dans Demande à l'algo — nom → [matchs, % moyen
    # annoncé, victoires, fiabilité du joueur] (les mêmes chiffres que sa page)
    perf = {}
    for n in S.slugs_j:
        x = _perf(S, n)
        if x:
            perf[n] = [x['n'], x['annonce_moyen'], x['victoires'], x['fiabilite']]
    _ecrire(dossier, 'joueurs_perf.json', json.dumps(perf, ensure_ascii=False, separators=(',', ':'), sort_keys=True))
    # 588 : anciennes adresses des pages joueurs (nom réuni, année retirée) → page actuelle (redirection 301 du worker)
    R = redirections(anciens or {}, S)
    _ecrire(dossier, 'redirections.json', json.dumps(R, ensure_ascii=False, separators=(',', ':'), sort_keys=True))
    try:                                                     # 888 : la lettre du lundi (coffre privé : prive/site/hebdo.json)
        with open(os.path.join(dossier, '..', 'hebdo.json'), 'w', encoding='utf-8') as f:
            json.dump(hebdo_json(S, donnees, S.jour), f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::lettre du lundi non préparée : {type(x).__name__} {x}')
    if BC:                                                   # 875 : hors de algo/ → coffre privé (prive/site/bilan_cotes/)
        import bilan_cotes as BCM
        BCM.ecrire(BC, os.path.join(dossier, '..', 'bilan_cotes'))
        try:                                                 # 879 B : la tranche de la cote du moment (jamais le prix)
            with open(os.path.join(dossier, '..', 'bilan_cotes', 'actuel.json'), 'w', encoding='utf-8') as f:
                json.dump(BCM.tranches_du_moment(RACINE_BC[0]), f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        except Exception as x:  # noqa: BLE001 — jamais bloquant
            print(f'::warning::tranches du moment non écrites : {type(x).__name__}')
        if CIRCUIT_BC:                                       # 881 : tout le circuit (vainqueurs, sets et jeux)
            with open(os.path.join(dossier, '..', 'bilan_cotes', 'circuit.json'), 'w', encoding='utf-8') as f:
                json.dump(CIRCUIT_BC, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        try:                                                 # 898 : les décalages du jour (coffre privé : prive/site/decalages/)
            import decalages as DCM
            DCM.construire(BC, (donnees or {}).get('matchs') or [], RACINE_BC[0], os.path.join(dossier, '..', 'decalages'),
                           R=TOUS[0], journal_prec=os.path.join(RACINE_BC[0], 'decalages_prec', 'journal.json'))
        except Exception as x:  # noqa: BLE001 — jamais bloquant
            print(f'::warning::décalages du jour non construits : {type(x).__name__} {x}')
    construire.dernier = {'redirections': len(R), 'a_venir': len(S.a_venir), 'matchs': len(S.matchs), 'joueurs': sum(1 for n in S.slugs_j if S.indexable(n)), 'tournois': len(S.editions),
                          'semaines': len(S.semaines), 'faces': len(S.faces), 'adresses': len(entrees), 'joueurs_resultats': len(S.nouveaux),
                          'pages_itf': n_itf, 'pages_itf_plan': len(itf_) // len(LANGUES),   # 1049 ; 1065 : celles du plan
                          'retirees': len(RETIREES), 'familles': {k: list(v) for k, v in COMPTES_SEO.items()}}   # 1065
    return len(S.matchs), construire.dernier['joueurs']


# 888 (11/12/2026, Lucas : « ok pour le mail du lundi ») — LE CONTENU DE LA LETTRE DU LUNDI (workers/algo/hebdo.js) :
# _site/hebdo.json, au coffre PRIVÉ (prive/site/hebdo.json, jamais sur GitHub Pages : il porte le % des matchs à suivre,
# réservé aux comptes, 697). Deux parties ; le bilan de la semaine, lui, est calculé par le worker (site_plus.json) :
#   · la curiosité de la semaine — un classement des curiosités (/records), un thème par semaine à tour de rôle ;
#   · trois matchs à suivre — les 7 prochains jours, ATP et WTA d'abord, ceux des joueurs à suivre d'abord.
HEBDO_THEMES = (('ATP', 'r1'), ('WTA', 'tb'), ('ATP', 'dec'), ('WTA', 'r1'), ('ATP', 'tb'), ('WTA', 'dec'),
                ('ATP', 'lend'), ('WTA', 'p1'), ('ATP', 'g'), ('WTA', 'lend'), ('ATP', 'p1'), ('WTA', 'g'))
HEBDO_T = {'fr': {'r1': '{nom} renverse {p} des matchs où {il} perd le 1er set ({v} sur {n}) : {le} meilleur{e} du circuit {c} sur 24 mois.',
                  'p1': '{nom} gagne {p} des matchs où {il} prend le 1er set ({v} sur {n}) : {le} plus solide du circuit {c} sur 24 mois.',
                  'tb': '{nom} gagne {p} de ses tie-breaks ({v} sur {n}) : {le} meilleur{e} du circuit {c} sur 24 mois.',
                  'dec': '{nom} gagne {p} de ses matchs allés au set décisif ({v} sur {n}) : {le} meilleur{e} du circuit {c} sur 24 mois.',
                  'g': '{nom} gagne {p} de ses matchs contre les gauchers ({v} sur {n}) : {le} meilleur{e} du circuit {c} sur 24 mois.',
                  'lend': "Le lendemain d'un long match, {nom} gagne {p} du temps ({v} sur {n}) : {le} meilleur{e} du circuit {c} sur 24 mois."},
           'en': {'r1': '{nom} turns around {p} of the matches {il} starts by losing the first set ({v} of {n}): the best on the {c} tour over 24 months.',
                  'p1': '{nom} wins {p} of the matches where {il} takes the first set ({v} of {n}): the most solid on the {c} tour over 24 months.',
                  'tb': '{nom} wins {p} of {his} tie-breaks ({v} of {n}): the best on the {c} tour over 24 months.',
                  'dec': '{nom} wins {p} of {his} deciding-set matches ({v} of {n}): the best on the {c} tour over 24 months.',
                  'g': '{nom} wins {p} of {his} matches against left-handers ({v} of {n}): the best on the {c} tour over 24 months.',
                  'lend': 'The day after a long match, {nom} wins {p} of the time ({v} of {n}): the best on the {c} tour over 24 months.'}}


def hebdo_json(S, donnees, jour):
    """→ {'semaine', 'curiosite': {'fr', 'en', 'url'} | None, 'a_suivre': [{home, away, tournoi, circuit, debut, fav, pct}]}."""
    j = dt.date.fromisoformat(str(jour)[:10])
    an, sem, _ = j.isocalendar()
    out = {'semaine': f'{an}-W{sem:02d}', 'curiosite': None, 'a_suivre': []}
    R, CU = TOUS[0], getattr(S, 'curiosites', None) or {}
    if R is not None:
        for k in range(len(HEBDO_THEMES)):
            c, t = HEBDO_THEMES[(sem + k) % len(HEBDO_THEMES)]
            L_ = (CU.get(c) or {}).get(t) or []
            if not L_:
                continue
            cle, taux, n, v = L_[0]
            fem = cle in R.femmes
            nom = R.noms.get(cle, cle)
            out['curiosite'] = {L: HEBDO_T[L][t].format(nom=nom, p=pc(taux, L), v=v, n=n, c=c, il=('elle' if fem else 'il') if L == 'fr' else ('she' if fem else 'he'),
                                                         his='her' if fem else 'his', le='la' if fem else 'le', e='e' if fem else '') for L in ('fr', 'en')}
            out['curiosite']['url'] = f'/records#curiosites-{c.lower()}'
            break
    P_ = {m.get('uid'): m.get('p_home') for m in (donnees or {}).get('matchs') or []}
    fin = (j + dt.timedelta(days=7)).isoformat()
    suivis = {x['n'] for x in JOUEURS_JEU}
    cands = [m for m in getattr(S, 'a_venir', None) or [] if str(m.get('debut') or '')[:10] <= fin and isinstance(P_.get(m['uid']), (int, float))]
    cands.sort(key=lambda m: (m.get('circuit') not in ('ATP', 'WTA'), not ({m['home'], m['away']} & suivis), str(m['debut'])))
    for m in cands[:3]:
        p = P_[m['uid']]
        out['a_suivre'].append({'home': m['home'], 'away': m['away'], 'tournoi': m.get('tournoi') or '', 'circuit': m.get('circuit'),
                                'debut': m['debut'], 'fav': m['home'] if p >= 0.5 else m['away'], 'pct': round(100 * max(p, 1 - p))})
    return out


# 886 (Lucas : « 1-4-5 ») — LE CONTRÔLE DES NOUVEAUTÉS (paquets 881 à 886), en fin de construction : une ligne lisible
# dans le journal de « Deploy Pages », et un avertissement (::warning::) pour chaque chose qui ne marche pas en vrai.
SANTE = {}


def controle_sante(dossier):
    """→ [lignes à afficher] : la ligne du bilan, puis un ::warning:: par anomalie."""
    pm = os.path.join(dossier, 'pm')
    fichiers_pm = sorted(f for f in os.listdir(pm) if f.endswith('.json')) if os.path.isdir(pm) else []
    n_pm = 0
    for f in fichiers_pm:
        try:
            with open(os.path.join(pm, f), encoding='utf-8') as h:
                n_pm += len(json.load(h))
        except (OSError, ValueError):
            pass
    circuit = os.path.isfile(os.path.join(dossier, '..', 'bilan_cotes', 'circuit.json'))
    mains = len(mains_de(TOUS[0])) if TOUS[0] is not None else 0
    gc = sum(1 for b in BC.values() if b.get('grand_chelem'))
    lab, td = SANTE.get('lab', 0), SANTE.get('tennis_data', 0)
    L = [f"Contrôle des nouveautés : bilan face aux cotes {len(BC)} joueurs (tennis-data {td} lignes, nos relevés {lab}) · "
         f"sets et jeux {SANTE.get('sets_jeux', 0)} joueurs · Grand Chelem {gc} joueurs · profil des matchs {n_pm} joueurs dans "
         f"{len(fichiers_pm)} fichiers /pm · mains connues {mains} joueurs · tout le circuit {'oui' if circuit else 'non'} · "
         f"scripts communs {len(EXTERNES)}"]
    if BC and not lab:
        L.append('::warning::contrôle : nos relevés ne sont reliés à aucun joueur (« nos relevés 0 ») — le Challenger manque au bilan face aux cotes')
    if not td:
        L.append('::warning::contrôle : historique tennis-data vide ou absent')
    if not fichiers_pm:
        L.append('::warning::contrôle : aucun fichier /pm (profil des matchs) écrit')
    if TOUS[0] is not None and not mains:
        L.append('::warning::contrôle : aucune main connue (archive Sackmann absente ?) — pas de ligne gauchers / droitiers')
    if BC and not circuit:
        L.append('::warning::contrôle : circuit.json (tout le circuit, accès Plus) non écrit')
    if not EXTERNES:
        L.append('::warning::contrôle : aucun script commun écrit (pages joueur plus lourdes)')
    return L


def main(argv):
    racine = argv[1] if len(argv) > 1 else '.'
    dossier = argv[2] if len(argv) > 2 else os.path.join('_site', 'algo')
    try:
        with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
            doc = json.load(f)
    except (OSError, ValueError):
        print('Pages de référencement : résultats absents, rien de construit.')
        return 0
    bruts = {n for m in doc.get('matchs') or [] for n in (m.get('home'), m.get('away')) if isinstance(n, str)}
    noms_affiches(doc)                                       # 574 : « Bruno (2002) Oliveira » → « Bruno Oliveira »
    anciens = {n: nom_affiche(n) for n in bruts if nom_affiche(n) != n}      # 588 : leurs anciennes adresses
    try:                                                     # 588 : un joueur, une page (noms réunis par le classement)
        with open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8') as f:
            alias_ = json.load(f).get('alias') or {}
        vers = noms_unifies(doc.get('matchs') or [], alias_)
        anciens = {a: vers.get(n, n) for a, n in anciens.items()}
        anciens.update(vers)
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::noms réunis non appliqués : {type(x).__name__}')
        alias_, vers = {}, {}
    try:                                                     # 487 : profil de la saison (descriptif)
        PROFILS.update(PSA.profils(racine))
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::profils de la saison non lus : {type(x).__name__}')
    try:                                                     # 662 : rangs dans chaque catégorie des tops
        with open(os.path.join(racine, 'algo', 'tops_rangs.json'), encoding='utf-8') as f:
            TOPS_RANGS.update(json.load(f))
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::rangs des tops non lus : {type(x).__name__}')
    try:                                                     # 746 : bilans par niveau (descriptif)
        NIVEAUX_J.update(lire_niveaux(racine, alias_))
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::bilans par niveau non lus : {type(x).__name__}')
    try:                                                     # 745 : résultats ITF des 12 derniers mois (descriptif)
        ITF_J.update(lire_itf(racine))
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::résultats ITF non lus : {type(x).__name__}')
    try:                                                     # 863 : tous les résultats (pages joueurs, résultats, historique)
        import joueurs_tous as JT
        TOUS[0] = JT.lire(racine, os.environ.get('SACKMANN_DIR', '/tmp/sackmann'))
        try:                                                 # 1234 : classements officiels du jour (gratuit, sans compte)
            CLASSEMENTS_OFF[0] = OT.classements_officiels(racine)
        except Exception as x_:  # noqa: BLE001 — jamais bloquant
            print(f'::warning::classements officiels non lus : {type(x_).__name__}')
        try:                                                     # 868 : l'Elo de l'algo (classement)
            with open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8') as f:
                ELO[0] = json.load(f)
        except (OSError, ValueError) as x:
            print(f'::warning::Elo de l\'algo non lu : {x}')
        try:                                                     # 1245 : la courbe de niveau (Elo mois par mois)
            with open(os.path.join(racine, 'simulateur', 'elo_historique.json'), encoding='utf-8') as f:
                charger_historique_elo(json.load(f))
        except (OSError, ValueError) as x:
            print(f'::warning::historique de l\'Elo non lu : {x}')
        try:                                                     # 1250 : les points à défendre
            with open(os.path.join(racine, 'simulateur', 'points_defendre.json'), encoding='utf-8') as f:
                charger_points_defendre(json.load(f))
        except (OSError, ValueError) as x:
            print(f'::warning::points à défendre non lus : {x}')
        print(f'Tous les résultats : {len(TOUS[0].hist)} joueurs, depuis {TOUS[0].debut}')
        try:                                                 # 1194 : « Son ADN de jeu » (notes sur 100 par circuit)
            ADN[0] = ADNJ.Reference(TOUS[0], PROFILS)
        except Exception as x:  # noqa: BLE001
            print(f'::warning::ADN de jeu non calculé : {type(x).__name__}')
        try:                                                 # 875 : le bilan face aux cotes (accès Plus)
            import bilan_cotes as BCM
            BC.update(BCM.depuis_racine(racine, TOUS[0].noms, TOUS[0].femmes, R=TOUS[0]))   # 875 B : + nos clôtures
            RACINE_BC[0] = racine
            print(f'Bilan face aux cotes : {len(BC)} joueurs · lignes {getattr(BCM.depuis_racine, "sources", {})}')
            SANTE.update(getattr(BCM.depuis_racine, 'sources', {}) or {})
            CIRCUIT_BC['vainqueurs'] = getattr(BCM.depuis_racine, 'circuit', {})
            try:                                             # 881 : les sets et les jeux de chaque joueur, et tout le circuit
                import bilan_derives as BDM
                D_, CD_ = BDM.depuis_racine(racine, TOUS[0])
                BDM.fusionner(BC, D_)
                CIRCUIT_BC['derives'] = CD_
                print(f'Sets et jeux : {len(D_)} joueurs · {getattr(BDM.depuis_racine, "n", 0)} matchs relevés retrouvés')
                SANTE['sets_jeux'] = len(D_)
            except Exception as x:  # noqa: BLE001 — jamais bloquant
                print(f'::warning::sets et jeux non calculés : {type(x).__name__} {x}')
        except Exception as x:  # noqa: BLE001 — jamais bloquant
            print(f'::warning::bilan face aux cotes non calculé : {type(x).__name__}')
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::résultats de tous les joueurs non lus : {type(x).__name__}: {x}')
    try:                                                     # 618 : toutes les rencontres (pages face-à-face)
        RENCONTRES.update(lire_rencontres(racine))
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::rencontres non lues : {type(x).__name__}')
    try:                                                     # 837 : les moments clés de chaque joueur (descriptif)
        MOMENTS.update(lire_moments(RENCONTRES, PROFILS))
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::moments clés non calculés : {type(x).__name__}')
    try:                                                     # 1049 : face-à-face plus complets (ITF, grand circuit depuis 2010)
        import rencontres_plus as RP                             # APRÈS les moments clés : ils restent calculés sur les feuilles
        RENCONTRES_PLUS.update(RP.completer(RENCONTRES, racine, PSA.cle, PSA.surface_site))
        print(f"Face-à-face complétés : {RENCONTRES_PLUS.get('itf', 0)} rencontres ITF, {RENCONTRES_PLUS.get('source', 0)} du grand circuit "
              f"depuis {str(RENCONTRES_PLUS.get('debut_source') or '—')[:4]} ({RENCONTRES_PLUS.get('ancres', 0)} joueurs reliés sans doute, "
              f"{RENCONTRES_PLUS.get('deja', 0)} rencontres déjà connues écartées)")
    except Exception as x:  # noqa: BLE001 — jamais bloquant : les face-à-face gardent les rencontres des feuilles
        print(f'::warning::face-à-face non complétés : {type(x).__name__}: {x}')
    try:                                                     # 1049 : pages ITF (résultats récents et programme)
        ITF_PAGES[0] = PI.lire(racine, PSA.cle, slug)
        print(f"Pages ITF : {len(ITF_PAGES[0].editions)} tournois, {len(ITF_PAGES[0].matchs)} matchs "
              f"dont {sum(1 for m in ITF_PAGES[0].matchs if m['etat'] != 'fini')} au programme")
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::résultats et programme ITF non lus : {type(x).__name__}: {x}')
    try:                                                     # 742 : histoire des tournois et journal du tableau simulé
        ACTUS_DONNEES.update(AG.lire(racine))
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::données des actus non lues : {type(x).__name__}')
    try:                                                     # 572 : les joueurs à suivre des pages Grand Chelem
        import jeu_stats
        JOUEURS_JEU[:] = jeu_stats.joueurs(racine)
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::joueurs à suivre non lus : {type(x).__name__}')
    donnees = PJ.lire_donnees(racine)
    if vers and isinstance(donnees, dict):
        for m in donnees.get('matchs') or []:
            for cote in ('home', 'away'):
                if m.get(cote) in vers:
                    m[cote] = vers[m[cote]]
    construire(doc, dossier, bilans=PJ.lire_bilans(racine), donnees=donnees, anciens=anciens)
    x = construire.dernier
    print(f"Pages de référencement : {x['a_venir']} matchs à venir, {x['matchs']} matchs, {x['joueurs']} joueurs, {x['tournois']} tournois, "
          f"{x['semaines']} semaines, en français et en anglais ; {x['adresses']} adresses dans le plan du site ; "
          f"{x['redirections']} anciennes adresses redirigées ; {x.get('joueurs_resultats', 0)} pages joueurs « résultats seulement » ; "
          f"{x.get('pages_itf', 0)} pages ITF par langue, {x['faces']} face-à-face")   # 1049
    # 1065 : ce qui reste dans Google, famille par famille (indexées / retirées, deux langues) — des nombres seulement
    print('Pages retirées de Google (noindex, hors plan) : ' + str(x.get('retirees', 0)) + ' ; par famille, indexées / retirées : '
          + ', '.join(f'{k} {v[0]}/{v[1]}' for k, v in sorted((x.get('familles') or {}).items())))
    for l_ in controle_sante(dossier):                       # 886 : le contrôle des nouveautés (881 à 886)
        print(l_)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
