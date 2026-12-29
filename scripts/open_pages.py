#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
open_pages.py — paquet 1001 (14/12/2026, Lucas : « Exception pour l'Open. Je veux tout pour l'Open. »).

Les pages de l'Open d'Australie 2027, sous /grand-chelem/open-australie-2027/…, en français et en anglais, écrites par
scripts/pages_seo.py (ce module ne fait que le contenu ; PS = le module pages_seo, qui met en page) :
  • cette-nuit      — « Cette nuit à Melbourne » : les matchs de la prochaine journée du tournoi, à l'heure de Paris
                      (session de jour : 1 h → 8 h ; session de nuit : dès 9 h), les deux matchs offerts signalés ;
  • reveil          — « Le réveil de l'Open » : les résultats depuis la veille 7 h (heure de Paris), les vainqueurs
                      trouvés par l'algo, la plus grosse surprise, les chances de titre qui bougent (top 3 public) ;
                      + reveil.json, le même résumé pour la notification et l'e-mail du matin (workers/algo/open.js) ;
  • <joueur>        — le parcours de chaque joueur du tableau : sa place, ses adversaires tour par tour (le tirage
                      officiel), ses matchs joués avec le % annoncé, son prochain match ;
  • francais        — « Les Français à l'Open d'Australie 2027 » : programme à l'heure de Paris, résultats, parcours ;
  • qualifications  — les qualifications jour par jour : programme (heure de Paris) et résultats ; 1015 : et le TABLEAU
                      des qualifications dessiné (messieurs et dames, 16 sections de 8, trois tours, un qualifié par
                      section), lu dans le journal public (« _qualifs », écrit par simulateur/tableau_tournoi.py) ;
  • mon-tableau     — le tableau à remplir et à partager (compte gratuit), servi par /arena/api/open.

RÈGLES (les mêmes que les pages du site) : jamais le % d'un match à venir (gratuit avec un compte, sur le site) ; les
chances tour par tour du tableau simulé restent réservées à l'accès Plus — la page les demande à /tableau_ao.json, que
le worker ne sert en entier qu'aux abonnés (les autres voient le top 3, déjà public) ; le tirage officiel (places, têtes
de série, pays, tours gagnés) est public ; aucune cote de bookmaker, aucun conseil ; jamais d'ITF ; aucun logo officiel.
Tout vient du journal public du tableau (algo/tableau_journal.json : « _tableaux » et le top 3 du jour) et des matchs
déjà publiés par le site.

15/12/2026 (paquet 1015, Lucas : « je veux tout pour l'Open ») — LE TABLEAU DES QUALIFICATIONS et LES FRANÇAIS EN
QUALIFICATIONS. Mêmes règles d'accès que le reste du site, sans rien de nouveau dans le worker :
  • public, dans la page : le tirage (noms, têtes de série, pays), les résultats, les scores, les qualifiés, et pour un
    match JOUÉ ce que l'algo avait annoncé (déjà public partout) ;
  • le % d'un match À VENIR n'est jamais écrit dans la page : elle le demande à /site.json, que le worker ne remplit
    que pour un compte (gratuit confirmé, ou Plus) — sans compte, le lien vers le match et l'invitation à créer un compte ;
  • le chemin probable de chaque section (qui l'algo voit se qualifier, avec ses chances) vient de
    /tableau_ao-qualifs.json, servi comme le tableau simulé : entier pour un abonné Plus, les trois joueurs les plus
    proches de se qualifier pour les autres.
Un résultat connu du site avant d'être recopié sur la page du tableau fait avancer le joueur tout de suite.
"""
import datetime as dt
import json
import re
import unicodedata

CLE_TABLEAU = {'open-australie-2027': 'ao-2027'}
SOUS_PAGES = ('cette-nuit', 'reveil', 'francais', 'qualifications', 'mon-tableau')
PAYS_MAISON = 'FRA'
try:                                # 1157 (29/12/2026, Lucas : « Oui ») : les pages anglaises donnent l'heure de Melbourne et GMT
    from zoneinfo import ZoneInfo
    _MELBOURNE = ZoneInfo('Australia/Melbourne')
except Exception:  # noqa: BLE001 — sans base des fuseaux : l'heure d'été de Melbourne en janvier (UTC+11)
    _MELBOURNE = dt.timezone(dt.timedelta(hours=11))
REVEIL_UTC_H = 6                    # 7 h à Paris en janvier
SESSION_NUIT_UTC_H = 8              # la session de nuit commence à 19 h à Melbourne : 8 h UTC, 9 h à Paris
TOURS = {'fr': ['1er tour', '2e tour', '3e tour', '8es de finale', 'quarts de finale', 'demi-finales', 'finale'],
         'en': ['first round', 'second round', 'third round', 'fourth round', 'quarter-finals', 'semi-finals', 'final']}
# calendrier prévu du tableau final (site officiel : 1er tour sur trois jours, demi-finales dames le jeudi, messieurs le vendredi)
CALENDRIER = {'ATP': [('2027-01-17', '2027-01-19'), ('2027-01-20', '2027-01-21'), ('2027-01-22', '2027-01-23'), ('2027-01-24', '2027-01-25'),
                      ('2027-01-26', '2027-01-27'), ('2027-01-29', '2027-01-29'), ('2027-01-31', '2027-01-31')],
              'WTA': [('2027-01-17', '2027-01-19'), ('2027-01-20', '2027-01-21'), ('2027-01-22', '2027-01-23'), ('2027-01-24', '2027-01-25'),
                      ('2027-01-26', '2027-01-27'), ('2027-01-28', '2027-01-28'), ('2027-01-30', '2027-01-30')]}
MOIS = {'fr': ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'],
        'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}

TX = {
    'fr': {
        'k': 'Open d\'Australie 2027', 'retour': '← Tout sur l\'Open d\'Australie 2027', 'h': 'Messieurs', 'f': 'Dames',
        'paris': 'heure de Paris', 'compte': 'Créer mon compte gratuit', 'arena': 'Jouer dans l\'Arena', 'tete': 'tête de série {t}',
        'sans_pct': "Le % de l'algo pour chaque match est gratuit avec un compte, avant le match ; le scénario complet est réservé à l'accès Plus, ou au pass Open d'Australie (4,99 € pour tout le tournoi).",
        'voir': {'cette-nuit': 'Cette nuit à Melbourne', 'reveil': 'Le réveil de l\'Open', 'francais': 'Les Français', 'qualifications': 'Les qualifications',
                 'mon-tableau': 'Mon tableau à remplir'},
        # cette nuit
        'n_titre': 'Cette nuit à Melbourne : le programme de l\'Open d\'Australie 2027 à l\'heure française',
        'n_desc': "Open d'Australie 2027 : les matchs de la nuit à l'heure de Paris, session de jour et session de nuit, et les deux matchs offerts par l'algo.",
        'n_h1': 'Cette nuit à Melbourne', 'n_sub': 'Le programme du {d}, à l\'heure de Paris. Melbourne a 10 heures d\'avance : la journée se joue de 1 h à midi environ.',
        'n_jour': 'Session de jour · à partir de 1 h', 'n_nuit': 'Session de nuit · à partir de 9 h', 'n_offert': '🎁 match offert : le % et l\'analyse complète, gratuits',
        'n_vide': "Le programme de la prochaine journée n'est pas encore connu. Pendant le tournoi (du 17 au 31 janvier), il arrive chaque jour vers midi.",
        'n_arena': "Avant de dormir : choisis tes vainqueurs dans l'Arena. La journée du défi ouvre à midi, les matchs se jouent pendant la nuit.",
        'n_reveil': 'Et demain matin, les résultats de la nuit dans « Le réveil de l\'Open ».',
        # réveil
        'r_titre': 'Le réveil de l\'Open d\'Australie 2027 : les résultats de la nuit',
        'r_desc': "Open d'Australie 2027 : les résultats de la nuit, les vainqueurs trouvés par l'algo, la plus grosse surprise et les chances de titre qui bougent.",
        'r_h1': 'Le réveil de l\'Open', 'r_sub': 'Les matchs commencés depuis hier 7 h (heure de Paris) · {d}', 'r_nuit': 'nuit du {a} au {b}',
        'r_bilan': 'L\'algo a trouvé le vainqueur de {k} matchs sur {n} ({p}).', 'r_surprise': 'La plus grosse surprise : {g} bat {x}, que l\'algo donnait à {p}.',
        'r_res': 'Les résultats', 'r_vide': "Pas encore de résultat. Le réveil arrive chaque matin du tournoi, à partir du 17 janvier.",
        'r_titre_ch': 'Les chances de titre', 'r_suite': 'Les matchs de la nuit prochaine →',
        'r_prefs': 'Recevoir le réveil', 'r_prefs_s': 'Chaque matin du tournoi. Connecte-toi pour choisir.',
        'r_p1': 'Par e-mail', 'r_p2': 'Par notification', 'r_p3': 'Alertes de mes favoris aussi la nuit (de 23 h à 7 h)',
        'r_p3_s': 'Pendant le tournoi, les alertes des favoris se taisent la nuit, sauf si tu coches cette case.',
        'r_ok': 'Enregistré.', 'r_cx': 'Connecte-toi (compte gratuit) pour choisir.', 'r_stop': "Tu t'es désinscrit des e-mails d'annonce : l'e-mail du réveil reste coupé.",
        # parcours
        'p_titre': '{n} à l\'Open d\'Australie 2027 : son tableau, ses adversaires, son parcours',
        'p_desc': "{n} à l'Open d'Australie 2027 : sa place dans le tableau, ses adversaires possibles tour par tour, ses matchs et ce que l'algo avait annoncé.",
        'p_h1': '{n} à l\'Open d\'Australie 2027', 'p_sub': 'Tableau {c} · {q}', 'p_quart': 'section {s} du tableau',
        'p_route': 'Sa route, tour par tour', 'p_th': ('Tour', 'Dates prévues', 'Adversaire'), 'p_gagne': 'gagné contre {x}', 'p_perdu': 'éliminé par {x}',
        'p_contre': 'contre {x}', 'p_possibles': 'possibles : {l}', 'p_autres': 'et {n} autres', 'p_autre': 'et {n} autre', 'p_qualifie': 'un qualifié', 'p_elimine': 'Éliminé au {t}.',
        'p_course': 'Toujours en course : prochain tour, {t}.', 'p_titre_gagne': 'Vainqueur du tournoi.', 'p_matchs': 'Ses matchs dans le tournoi',
        'p_prochain': 'Son prochain match', 'p_chances': 'Ses chances, tour par tour',
        'p_plus': "Les chances d'atteindre chaque tour et l'adversaire le plus probable, calculés sur le tableau entier, sont réservés à l'accès Plus.",
        'p_plus_cta': 'Découvrir Plus', 'p_fiche': 'Sa fiche complète →', 'p_th2': ('Tour', 'Chances d\'y être', 'Adversaire le plus probable'),
        'p_top': 'Chances de titre : {p}', 'p_lien_plus': '/#plus',
        # français
        'f_titre': 'Les Français à l\'Open d\'Australie 2027 : programme, résultats, parcours',
        'f_desc': "Tous les Français et Françaises de l'Open d'Australie 2027, qualifications comprises : leur tableau, leur prochain match à l'heure de Paris, leurs résultats.",
        'f_h1': 'Les Français à l\'Open d\'Australie 2027', 'f_sub': '{n} en lice au départ · {r} encore en course',
        'f_attente': "Le tableau sort vers le 14 janvier : la liste des Français et de leurs premiers adversaires arrive ce jour-là.",
        'f_th': ('Joueur', '1er tour', 'Où en est-il ?'), 'f_prog': 'Leurs prochains matchs', 'f_res': 'Leurs résultats',
        'f_out': 'éliminé ({t})', 'f_in': 'en course ({t})', 'f_gagne': 'vainqueur',
        # qualifications
        'q_titre': 'Qualifications de l\'Open d\'Australie 2027 : tableau, programme et résultats',
        'q_desc': "Les qualifications de l'Open d'Australie 2027 : le tableau messieurs et dames section par section, le programme à l'heure de Paris, les résultats, les qualifiés et ce que l'algo avait annoncé.",
        'q_h1': 'Les qualifications', 'q_sub': 'Du {a} au {b} · 2 sets gagnants, messieurs et dames · 16 places à prendre dans chaque tableau',
        'q_jour': 'Jour {n} · {d}', 'q_venir': 'À venir', 'q_vide': "Les matchs des qualifications arrivent ici dès qu'ils sont programmés (à partir du 11 janvier).",
        'q_bilan': 'Qualifications : l\'algo a trouvé le vainqueur de {k} matchs sur {n} ({p}).',
        # 1015 : le tableau des qualifications
        'qb_h2': 'Le tableau des qualifications', 'qb_circ': 'Tableau {c}',
        'qb_att': "Le tirage des qualifications sort juste avant le premier match (11 janvier) : le tableau, section par section, s'affiche ici dès qu'il est connu.",
        'qb_expl': '16 sections de 8 dans chaque tableau : trois tours à gagner, une place dans le tableau final par section. Heures de Paris.',
        'qb_sec': 'Section {n}', 'qb_tours': ('1er tour', '2e tour', '3e tour'), 'qb_q': {'ATP': 'Qualifié', 'WTA': 'Qualifiée'},
        'qb_qs': {'ATP': 'Les qualifiés ({n} sur 16)', 'WTA': 'Les qualifiées ({n} sur 16)'}, 'qb_cours': 'en cours · {t}', 'qb_attente': 'à connaître',
        'qb_fr': 'avec {n}', 'qb_ouvrir': 'Tout ouvrir', 'qb_fermer': 'Tout fermer', 'qb_final': 'Son parcours dans le tableau final',
        'qb_x': {'voit': "L'algo voit {n} se qualifier ({p})", 'puis': 'puis', 'top': 'Les plus proches de se qualifier, selon l\'algo',
                 'plus': "Dans chaque section, qui l'algo voit se qualifier et les chances de chaque joueur : réservé à l'accès Plus.",
                 'cta': 'Découvrir Plus', 'lien': '/#plus', 'pour': '{p} pour {n}'},
        # 1015 : les Français en qualifications
        'fq_h2': 'En qualifications', 'fq_sub': '{n} au départ · {r} encore en course · {q} dans le tableau final',
        'fq_th': ('Joueur', 'Où en est-il ?'), 'fq_contre': 'contre {x}', 'qb_ann': 'algo : {p} pour {n}', 'fq_out': 'éliminé ({t})', 'fq_out_f': 'éliminée ({t})', 'fq_in': 'en course ({t})',
        'fq_ok': 'qualifié pour le tableau final', 'fq_ok_f': 'qualifiée pour le tableau final', 'fq_qual': 'Qualifiés pour le tableau final',
        'fq_prog': 'Leurs prochains matchs en qualifications', 'fq_res': 'Leurs résultats en qualifications', 'fq_lien': 'Le tableau des qualifications →',
        'fq_tableau': 'Dans le tableau final',
        # mon tableau
        't_titre': 'Mon tableau de l\'Open d\'Australie 2027 : remplis-le, partage-le, bats l\'algo',
        't_desc': "Remplis ton tableau de l'Open d'Australie 2027 avant le premier match : quarts, demies, finale, vainqueur. Gratuit, à partager, comparé à celui de l'algo.",
        't_h1': 'Mon tableau de l\'Open', 't_sub': 'Choisis tes 8 quart-de-finalistes, puis remplis jusqu\'au titre. Gratuit, sans mise : ce n\'est pas un pari.',
    },
    'en': {
        'k': 'Australian Open 2027', 'retour': '← All about the Australian Open 2027', 'h': 'Men', 'f': 'Women',
        'paris': 'Paris time', 'compte': 'Create my free account', 'arena': 'Play in the Arena', 'tete': 'seed {t}',
        'sans_pct': "The algo's % for every match is free with an account, before the match; the full scenario is for Plus subscribers, or with the Australian Open pass (€4.99 for the whole tournament).",
        'voir': {'cette-nuit': 'Tonight in Melbourne', 'reveil': 'The Open wake-up', 'francais': 'The French players', 'qualifications': 'Qualifying',
                 'mon-tableau': 'Fill in my bracket'},
        'n_titre': 'Tonight in Melbourne: the Australian Open 2027 order of play, in Melbourne time and GMT',
        'n_desc': "Australian Open 2027: the next order of play in Melbourne time and GMT, day session and night session, and the algo's two free matches.",
        'n_h1': 'Tonight in Melbourne', 'n_sub': 'Order of play for {d}, in Melbourne time (GMT in brackets). Melbourne is 11 hours ahead of GMT: the day session starts at 11 am there (midnight GMT), the night session at 7 pm (8 am GMT).',
        'n_jour': 'Day session · from 11 am Melbourne', 'n_nuit': 'Night session · from 7 pm Melbourne', 'n_offert': '🎁 free match: the % and the full analysis',
        'n_vide': 'The next order of play is not known yet. During the tournament (17 to 31 January) it arrives every day around 11 am GMT (10 pm in Melbourne).',
        'n_arena': 'Pick your winners in the Arena before play starts. The challenge day opens around 11 am GMT.',
        'n_reveil': 'And tomorrow morning, the night\'s results in “The Open wake-up”.',
        'r_titre': 'The Australian Open 2027 wake-up: last night\'s results',
        'r_desc': "Australian Open 2027: last night's results, the winners the algo picked, the biggest upset and the title chances on the move.",
        'r_h1': 'The Open wake-up', 'r_sub': 'Matches started since 6 am GMT yesterday · {d}', 'r_nuit': 'night of {a} to {b}',
        'r_bilan': 'The algo picked the winner of {k} matches out of {n} ({p}).', 'r_surprise': 'Biggest upset: {g} beat {x}, whom the algo gave {p}.',
        'r_res': 'Results', 'r_vide': 'No result yet. The wake-up arrives every morning of the tournament, from 17 January.',
        'r_titre_ch': 'Title chances', 'r_suite': 'Tonight\'s matches →',
        'r_prefs': 'Get the wake-up', 'r_prefs_s': 'Every morning of the tournament. Sign in to choose.',
        'r_p1': 'By e-mail', 'r_p2': 'By notification', 'r_p3': 'Alerts for my favourites at night too (10 pm to 6 am GMT)',
        'r_p3_s': 'During the tournament, favourites\' alerts stay quiet at night unless you tick this box.',
        'r_ok': 'Saved.', 'r_cx': 'Sign in (free account) to choose.', 'r_stop': 'You unsubscribed from announcement e-mails: the wake-up e-mail stays off.',
        'p_titre': '{n} at the Australian Open 2027: draw, opponents, path',
        'p_desc': "{n} at the Australian Open 2027: draw position, possible opponents round by round, matches and what the algo had predicted.",
        'p_h1': '{n} at the Australian Open 2027', 'p_sub': '{c} draw · {q}', 'p_quart': 'section {s} of the draw',
        'p_route': 'The path, round by round', 'p_th': ('Round', 'Scheduled', 'Opponent'), 'p_gagne': 'won against {x}', 'p_perdu': 'lost to {x}',
        'p_contre': 'against {x}', 'p_possibles': 'possible: {l}', 'p_autres': 'and {n} others', 'p_autre': 'and {n} other', 'p_qualifie': 'a qualifier', 'p_elimine': 'Out in the {t}.',
        'p_course': 'Still in: next round, {t}.', 'p_titre_gagne': 'Tournament winner.', 'p_matchs': 'Matches at the tournament',
        'p_prochain': 'Next match', 'p_chances': 'Chances, round by round',
        'p_plus': 'The chances of reaching each round and the most likely opponent, computed on the whole draw, are for Plus subscribers.',
        'p_plus_cta': 'Discover Plus', 'p_fiche': 'Full player page →', 'p_th2': ('Round', 'Chances of being there', 'Most likely opponent'),
        'p_top': 'Title chances: {p}', 'p_lien_plus': '/?lang=en#plus',
        'f_titre': 'The French players at the Australian Open 2027: schedule, results, paths',
        'f_desc': 'Every French player at the Australian Open 2027, qualifying included: their draw, their next match in Melbourne time and GMT, their results.',
        'f_h1': 'The French players at the Australian Open 2027', 'f_sub': '{n} at the start · {r} still in',
        'f_attente': 'The draw comes out around 14 January: the list of French players and their first opponents arrives that day.',
        'f_th': ('Player', 'First round', 'Status'), 'f_prog': 'Their next matches', 'f_res': 'Their results',
        'f_out': 'out ({t})', 'f_in': 'still in ({t})', 'f_gagne': 'winner',
        'q_titre': 'Australian Open 2027 qualifying: draw, schedule and results',
        'q_desc': "Australian Open 2027 qualifying: the men's and women's draws section by section, the schedule in Melbourne time and GMT, the results, the qualifiers and what the algo had predicted.",
        'q_h1': 'Qualifying', 'q_sub': '{a} to {b} · best of three sets, men and women · 16 main-draw places in each draw',
        'q_jour': 'Day {n} · {d}', 'q_venir': 'Upcoming', 'q_vide': 'Qualifying matches appear here as soon as they are scheduled (from 11 January).',
        'q_bilan': 'Qualifying: the algo picked the winner of {k} matches out of {n} ({p}).',
        'qb_h2': 'The qualifying draw', 'qb_circ': '{c} draw',
        'qb_att': 'The qualifying draw comes out just before the first match (11 January): the draw, section by section, appears here as soon as it is known.',
        'qb_expl': '16 sections of 8 in each draw: three rounds to win, one main-draw place per section. Melbourne time (GMT).',
        'qb_sec': 'Section {n}', 'qb_tours': ('Round 1', 'Round 2', 'Final round'), 'qb_q': {'ATP': 'Qualified', 'WTA': 'Qualified'},
        'qb_qs': {'ATP': 'Qualifiers ({n} of 16)', 'WTA': 'Qualifiers ({n} of 16)'}, 'qb_cours': 'in progress · {t}', 'qb_attente': 'to be decided',
        'qb_fr': 'with {n}', 'qb_ouvrir': 'Open all', 'qb_fermer': 'Close all', 'qb_final': 'Main-draw path',
        'qb_x': {'voit': 'The algo sees {n} qualifying ({p})', 'puis': 'then', 'top': 'Closest to qualifying, according to the algo',
                 'plus': 'In each section, who the algo sees qualifying and every player\'s chances: for Plus subscribers.',
                 'cta': 'Discover Plus', 'lien': '/?lang=en#plus', 'pour': '{p} for {n}'},
        'fq_h2': 'In qualifying', 'fq_sub': '{n} at the start · {r} still in · {q} into the main draw',
        'fq_th': ('Player', 'Status'), 'fq_contre': 'against {x}', 'qb_ann': 'algo: {p} for {n}', 'fq_out': 'out ({t})', 'fq_out_f': 'out ({t})', 'fq_in': 'still in ({t})',
        'fq_ok': 'qualified for the main draw', 'fq_ok_f': 'qualified for the main draw', 'fq_qual': 'Qualified for the main draw',
        'fq_prog': 'Their next qualifying matches', 'fq_res': 'Their qualifying results', 'fq_lien': 'The qualifying draw →',
        'fq_tableau': 'In the main draw',
        't_titre': 'My Australian Open 2027 bracket: fill it in, share it, beat the algo',
        't_desc': 'Fill in your Australian Open 2027 bracket before the first match: quarters, semis, final, winner. Free, shareable, compared with the algo\'s.',
        't_h1': 'My Open bracket', 't_sub': 'Pick your 8 quarter-finalists, then fill in up to the title. Free, no stake: this is not a bet.',
    },
}


# ------------------------------------------------------------------------------------------------- outils
def cle_nom(n):
    """Un nom sans accents ni ponctuation, mots triés : le tableau (Wikipédia) et le site n'écrivent pas pareil."""
    s = ''.join(c for c in unicodedata.normalize('NFD', str(n or '')) if unicodedata.category(c) != 'Mn')
    return ' '.join(sorted(re.findall(r'[a-z]+', s.lower())))


def _d(iso, L):
    d = dt.date.fromisoformat(str(iso)[:10])
    return f"{d.day} {MOIS[L][d.month - 1]}"


def _periode(a, b, L):
    if a == b:
        return _d(a, L)
    return f"{dt.date.fromisoformat(a).day}–{_d(b, L)}" if a[:7] == b[:7] else f"{_d(a, L)} – {_d(b, L)}"


def _utc(m):
    try:
        return dt.datetime.fromisoformat(str(m.get('debut') or '')[:16])
    except ValueError:
        return None


def tirage(journal, g):
    """{circuit: {'places': [[nom, tête, pays] | None] × 128, 'avance': [tours gagnés]}} — le tirage officiel, public."""
    T = ((journal or {}).get('_tableaux') or {}).get(CLE_TABLEAU.get(g['slug'])) or {}
    out = {}
    for c in ('ATP', 'WTA'):
        b = T.get(c) or {}
        P = b.get('places') or []
        if len(P) == 128:
            A = list(b.get('avance') or []) + [0] * 128
            out[c] = {'places': P, 'avance': A[:128]}
    return out


def slugs_du_tableau(PS, T):
    """{(circuit, place): adresse} — une adresse par joueur du tableau, sans collision ni nom réservé."""
    pris, out = set(SOUS_PAGES), {}
    for c in ('ATP', 'WTA'):
        for i, x in enumerate((T.get(c) or {}).get('places') or []):
            if not x or not x[0] or not PS.slug(x[0]):
                continue
            s, k = PS.slug(x[0]), 2
            while s in pris:
                s, k = f"{PS.slug(x[0])}-{k}", k + 1
            pris.add(s)
            out[(c, i)] = s
    return out


def bloc_adverse(i, r):
    """Les places que la place i peut rencontrer au tour r (0 = 1er tour)."""
    d = ((i >> r) ^ 1) << r
    return range(d, d + (1 << r))


def etat_joueur(T, c, i):
    """(tours gagnés, éliminé ?, tour de l'élimination ou du prochain match)."""
    A = T[c]['avance']
    av = A[i]
    if av >= 7:
        return av, False, 7
    elimine = any(A[j] > av for j in bloc_adverse(i, av))
    return av, elimine, av


def liens_pages(PS, g, L, ici=None):
    """Les liens vers les pages du tournoi (pour la page principale du Grand Chelem et le bas de chaque page)."""
    if g['slug'] not in CLE_TABLEAU:
        return ''
    t = TX[L]
    base = f"{PS.pre(L)}/grand-chelem/{g['slug']}"
    return ' · '.join(f'<a href="{base}/{s}">{PS.e(t["voir"][s])}</a>' for s in SOUS_PAGES if s != ici)


def _nav(PS, g, L, ici=None):
    t = TX[L]
    base = f"{PS.pre(L)}/grand-chelem/{g['slug']}"
    return f'<div class="panel"><p><a href="{base}">{PS.e(t["retour"])}</a></p><p>{liens_pages(PS, g, L, ici)}</p></div>'


def _page(PS, g, L, sous, titre, desc, corps, script='', indexer=True):
    return PS.page(L, titre, desc, f"/grand-chelem/{g['slug']}/{sous}", corps + _nav(PS, g, L, sous), og='website', script=script, indexer=indexer)


def _du_tournoi(PS, g, S):
    joues = [m for m in S.matchs if PS._du_gc(g, m)]
    venir = [m for m in S.a_venir if PS._du_gc(g, m)]
    return joues, venir


def quand(PS, m, L):
    """« 17 janvier 2027 · 01:00, heure de Paris » dans les deux langues : ces pages donnent tout à l'heure de Paris."""
    d = _utc(m)
    if d is None:
        return ''
    if L == 'en':                                     # 1157 : en anglais, l'heure de Melbourne et l'heure GMT
        x = d.replace(tzinfo=dt.timezone.utc).astimezone(_MELBOURNE)
        return f"{PS.date_txt(x.date().isoformat(), L)} · {x:%H:%M} Melbourne ({d:%H:%M} GMT)"
    x = d.replace(tzinfo=dt.timezone.utc).astimezone(PS._PARIS)
    return f"{PS.date_txt(x.date().isoformat(), L)} · {x:%H:%M}, {TX[L]['paris']}"


def _li_venir(PS, m, L, offerts=(), extra=''):
    t = TX[L]
    cadeau = f' <small>{PS.e(t["n_offert"])}</small>' if m['uid'] in offerts else ''
    return (f'<li><a href="{PS.pre(L)}/match/{m["uid"]}">{PS.e(m["home"])} – {PS.e(m["away"])}</a>{cadeau}'
            f'<br><small>{PS.e(quand(PS, m, L))}{extra}</small></li>')


# ------------------------------------------------------------------------------------------------- 1. cette nuit
def page_cette_nuit(PS, g, S, L, maintenant, offerts=()):
    t = TX[L]
    _, venir = _du_tournoi(PS, g, S)
    venir = [m for m in venir if str(m.get('debut') or '')[:16] > maintenant[:16] and PS.jour_tournoi(g, m) >= g['debut']]
    corps = f'<p class="sub">{PS.e(t["k"])}</p><h1>{PS.e(t["n_h1"])}</h1>'
    if not venir:
        corps += f'<div class="panel"><p>{PS.e(t["n_vide"])}</p></div>'
    else:
        jour = min(PS.jour_tournoi(g, m) for m in venir)
        ms = sorted((m for m in venir if PS.jour_tournoi(g, m) == jour), key=lambda m: (str(m['debut']), m['uid']))
        corps += f'<p class="sub">{PS.e(t["n_sub"].format(d=_d(jour, L)))}</p>'
        for titre, garde in ((t['n_jour'], lambda m: (_utc(m) or dt.datetime.min).hour < SESSION_NUIT_UTC_H),
                             (t['n_nuit'], lambda m: (_utc(m) or dt.datetime.min).hour >= SESSION_NUIT_UTC_H)):
            L_ = [m for m in ms if garde(m)]
            if L_:
                corps += (f'<h2>{PS.e(titre)} ({len(L_)})</h2><ul class="l">'
                          + ''.join(_li_venir(PS, m, L, offerts, ' · ' + PS.e(t['f'] if m.get('circuit') == 'WTA' else t['h'])) for m in L_) + '</ul>')
        corps += f'<div class="panel"><p>{PS.e(t["sans_pct"])}</p><a class="cta" href="{"/?compte=inscription" if L == "fr" else "/?lang=en&compte=inscription"}">{PS.e(t["compte"])}</a></div>'
    corps += (f'<div class="panel"><p>{PS.e(t["n_arena"])}</p><a class="cta" href="{PS.pre(L)}/arena">{PS.e(t["arena"])}</a>{PS.bouton_partage(L)}</div>'
              f'<p class="sub">{PS.e(t["n_reveil"])}</p>')
    return _page(PS, g, L, 'cette-nuit', t['n_titre'], t['n_desc'], corps)


# ------------------------------------------------------------------------------------------------- 2. le réveil
def fenetre_reveil(maintenant):
    """(début, fin, jour) : les matchs commencés de la veille 7 h au jour 7 h (heure de Paris en janvier : 6 h UTC)."""
    m = dt.datetime.fromisoformat(maintenant[:16])
    fin = m.replace(hour=REVEIL_UTC_H, minute=0)
    if m < fin:
        fin -= dt.timedelta(days=1)
    return fin - dt.timedelta(days=1), fin, fin.date().isoformat()


def resume_reveil(PS, AG, g, S, maintenant, journal):
    """Le résumé public du matin (page, notification, e-mail) : rien de réservé, aucune cote."""
    debut, fin, jour = fenetre_reveil(maintenant)
    joues, _ = _du_tournoi(PS, g, S)
    ms = [m for m in joues if PS.jour_tournoi(g, m) >= g['debut'] and _utc(m) and debut <= _utc(m) < fin]
    ms.sort(key=lambda m: (str(m['debut']), m['uid']))
    if not ms or jour < g['debut'] or jour > (dt.date.fromisoformat(g['fin']) + dt.timedelta(days=1)).isoformat():
        return {'jour': None, 'matchs': []}
    k, n, pire = AG._bilan(ms, PS.p_annonce)
    lignes = []
    for m in ms:
        p = PS.p_annonce(m)
        gagnant, perdant = AG._gagnant(m), AG._perdant(m)
        ok = None
        if p is not None and p != 0.5 and not (m.get('reel') or {}).get('interrompu'):
            ok = (m['home'] if p > 0.5 else m['away']) == gagnant
        lignes.append({'uid': m['uid'], 'g': gagnant, 'p': perdant, 's': (m.get('reel') or {}).get('score') or '', 'ok': ok, 'c': m.get('circuit')})
    cle = CLE_TABLEAU.get(g['slug'])
    J = AG.journal_du_tournoi(journal or {}, cle, g)
    jours = sorted(d for d in (J.get(cle) or {}) if d <= jour)
    top = (J.get(cle) or {}).get(jours[-1]) if jours else {}
    avant = (J.get(cle) or {}).get(jours[-2]) if len(jours) > 1 else {}
    veille = (dt.date.fromisoformat(jour) - dt.timedelta(days=1)).isoformat()
    R = {'jour': jour, 'jour_txt': {L: TX[L]['r_nuit'].format(a=dt.date.fromisoformat(veille).day if veille[:7] == jour[:7] else _d(veille, L), b=_d(jour, L))
                                    for L in ('fr', 'en')},
         'k': k, 'n': n, 'matchs': lignes, 'titre': {c: (top.get(c) or {}).get('top') or [] for c in ('ATP', 'WTA') if (top or {}).get(c)},
         'avant': {c: (avant.get(c) or {}).get('top') or [] for c in ('ATP', 'WTA') if (avant or {}).get(c)}}
    if pire:
        R['surprise'] = {'uid': pire[0]['uid'], 'gagnant': AG._gagnant(pire[0]), 'perdant': AG._perdant(pire[0]), 'p': round(pire[1], 3)}
    return R


PREFS_JS = ("(function(){var z=document.getElementById('op-prefs');if(!z||!window.fetch)return;var X=JSON.parse(z.getAttribute('data-x')),m=z.querySelector('.op-msg');"
            "function dire(t){m.textContent=t;}"
            "fetch('/arena/api/open',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.json();}).then(function(o){"
            "if(!o||!o.ok||!o.prefs){dire(X.cx);return;}var P=o.prefs,B=z.querySelectorAll('input[type=checkbox]');"
            "B[0].checked=!!P.reveil_mail;B[1].checked=!!P.reveil_notif;B[2].checked=!!P.nuit;if(!P.annonces){B[0].disabled=true;dire(X.stop);}"
            "for(var i=0;i<B.length;i++){B[i].disabled=B[i].disabled||false;B[i].addEventListener('change',function(){"
            "fetch('/arena/api/open_prefs',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},"
            "body:JSON.stringify({reveil_mail:B[0].checked,reveil_notif:B[1].checked,nuit:B[2].checked})}).then(function(r){return r.json();})"
            ".then(function(q){dire(q&&q.ok?X.ok:(q&&q.erreur==='annonces'?X.stop:X.cx));}).catch(function(){dire(X.cx);});});}"
            "z.querySelector('.op-cases').hidden=false;}).catch(function(){dire(X.cx);});})();")


def page_reveil(PS, AG, g, S, L, maintenant, journal, R=None):
    t = TX[L]
    R = R if R is not None else resume_reveil(PS, AG, g, S, maintenant, journal)
    corps = f'<p class="sub">{PS.e(t["k"])}</p><h1>{PS.e(t["r_h1"])}</h1>'
    if not R.get('jour'):
        corps += f'<div class="panel"><p>{PS.e(t["r_vide"])}</p></div>'
    else:
        corps += f'<p class="sub">{PS.e(t["r_sub"].format(d=R["jour_txt"][L]))}</p><div class="panel">'
        if R.get('n'):
            corps += f'<p><b>{PS.e(t["r_bilan"].format(k=R["k"], n=R["n"], p=PS.pc(R["k"] / R["n"], L)))}</b></p>'
        if R.get('surprise'):
            x = R['surprise']
            corps += (f'<p><a href="{PS.pre(L)}/match/{x["uid"]}">' + PS.e(t['r_surprise'].format(g=x['gagnant'], x=x['perdant'], p=PS.pc(x['p'], L)))
                      + '</a></p>')
        corps += f'{PS.bouton_partage(L)}</div>'
        if R.get('titre'):
            blocs = AG._bloc_top3(L, {c: {'top': v} for c, v in R['titre'].items()}, {c: {'top': v} for c, v in (R.get('avant') or {}).items()}, AG.H_pc)
            corps += PS.rendre_blocs(blocs, L)
        par_uid = {m['uid']: m for m in S.matchs}
        li = ''.join(PS._li_annonce(par_uid[x['uid']], S, L) for x in R['matchs'] if x['uid'] in par_uid)
        corps += f'<h2>{PS.e(t["r_res"])} ({len(R["matchs"])})</h2><ul class="l">{li}</ul>'
    base = f"{PS.pre(L)}/grand-chelem/{g['slug']}"
    corps += f'<p><a href="{base}/cette-nuit">{PS.e(t["r_suite"])}</a></p>'
    x = PS.e(json.dumps({'ok': t['r_ok'], 'cx': t['r_cx'], 'stop': t['r_stop']}, ensure_ascii=False))
    corps += (f'<h2>{PS.e(t["r_prefs"])}</h2><div class="panel" id="op-prefs" data-x="{x}"><p>{PS.e(t["r_prefs_s"])}</p>'
              f'<div class="op-cases" hidden><p><label><input type="checkbox"> {PS.e(t["r_p1"])}</label></p>'
              f'<p><label><input type="checkbox"> {PS.e(t["r_p2"])}</label></p>'
              f'<p><label><input type="checkbox"> {PS.e(t["r_p3"])}</label><br><small>{PS.e(t["r_p3_s"])}</small></p></div>'
              f'<p class="op-msg sub" role="status"></p></div>')
    return _page(PS, g, L, 'reveil', t['r_titre'], t['r_desc'], corps, script=PREFS_JS)


# ------------------------------------------------------------------------------------------------- 3. parcours d'un joueur
CHANCES_JS = ("(function(){var z=document.getElementById('op-ch');if(!z||!window.fetch)return;var X=JSON.parse(z.getAttribute('data-x')),fr=document.documentElement.lang!=='en',"
              "c=z.getAttribute('data-c'),I=+z.getAttribute('data-i'),nom=z.getAttribute('data-n');"
              "function e(s){return String(s==null?'':s).replace(/[&<>\"]/g,function(k){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[k];});}"
              "function n(v){v=+v||0;return (v>=10||v===0?String(Math.round(v)):v<0.1?'<0.1':v.toFixed(1)).replace('.',fr?',':'.')+(fr?' %':'%');}"
              "fetch(z.getAttribute('data-src'),{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;var p=r.headers.get('X-Acces')==='plus';"
              "return r.json().then(function(d){return [d,p];});}).then(function(a){var b=((a[0].circuits||{})[c])||{},J=b.joueurs||[],plus=a[1]&&a[0].complet!==false,h='';"
              "var moi=null;for(var k=0;k<J.length;k++)if(J[k].i===I||J[k].n===nom){moi=J[k];break;}"
              "if(plus&&moi&&moi.p){h='<div class=\"gc-sim-t\"><table><thead><tr>'+X.th.map(function(x){return '<th>'+e(x)+'</th>';}).join('')+'</tr></thead><tbody>';"
              "for(var r=1;r<7;r++){var d=((I>>r)^1)<<r,best=null;for(var q=0;q<J.length;q++){var j=J[q];if(j.i>=d&&j.i<d+(1<<r)&&(!best||j.p[r-1]>best.p[r-1]))best=j;}"
              "h+='<tr><td>'+e(X.tours[r])+'</td><td>'+n(moi.p[r-1])+'</td><td>'+(best&&best.p[r-1]>0?e(best.n)+' <small>('+n(best.p[r-1])+')</small>':'—')+'</td></tr>';}"
              "h+='<tr><td><b>'+e(X.titre)+'</b></td><td><b>'+n(moi.p[6])+'</b></td><td></td></tr></tbody></table></div>';}"
              "else{var t=null;for(var k2=0;k2<Math.min(3,J.length);k2++)if(J[k2].n===nom)t=J[k2].titre;"
              "h=(t!=null?'<p><b>'+e(X.top.replace('{p}',n(t)))+'</b></p>':'')+'<p>'+e(X.plus)+'</p><a class=\"cta\" href=\"'+e(X.lien)+'\">'+e(X.cta)+'</a>';}"
              "z.innerHTML=h;}).catch(function(){});})();")


def page_parcours(PS, g, S, L, T, slugs, c, i, tableau_json='/tableau_ao.json'):
    t = TX[L]
    P, A = T[c]['places'], T[c]['avance']
    nom, tete, pays = (P[i] + [None, None])[:3]
    base = f"{PS.pre(L)}/grand-chelem/{g['slug']}"
    k_moi = cle_nom(nom)

    def lien(j):
        x = P[j]
        if not x:
            return PS.e(t['p_qualifie'])
        s = slugs.get((c, j))
        txt = PS.e(x[0]) + (f' <small>({PS.e(str(x[1]))})</small>' if x[1] else '')
        return f'<a href="{base}/{s}">{txt}</a>' if s else txt
    joues, venir = _du_tournoi(PS, g, S)
    miens = sorted((m for m in joues if k_moi in (cle_nom(m['home']), cle_nom(m['away'])) and PS.jour_tournoi(g, m) >= g['debut']),
                   key=lambda m: str(m['debut']))
    prochain = next((m for m in sorted(venir, key=lambda m: str(m['debut']))
                     if k_moi in (cle_nom(m['home']), cle_nom(m['away'])) and PS.jour_tournoi(g, m) >= g['debut']), None)
    av, elimine, tour = etat_joueur(T, c, i)
    def sorti(j):                                   # éliminé : quelqu'un de son bloc adverse est allé plus loin que lui
        return A[j] < 7 and any(A[q] > A[j] for q in bloc_adverse(j, A[j]))
    lignes = ''
    for r in range(7):
        bloc = list(bloc_adverse(i, r))
        arrives = [j for j in bloc if P[j] and A[j] >= r]                     # déjà qualifié(s) pour ce tour
        possibles = [j for j in bloc if P[j] and (A[j] >= r or not sorti(j))]
        if r < av:
            adv = t['p_gagne'].format(x='§').replace('§', lien(arrives[0])) if arrives else PS.e(t['p_qualifie'])
        elif r == av and elimine:
            adv = t['p_perdu'].format(x='§').replace('§', lien(next((j for j in bloc if P[j] and A[j] > r), bloc[0])))
        elif elimine:
            adv = '—'
        elif r == 0 and not P[bloc[0]]:
            adv = PS.e(t['p_qualifie'])
        elif len(arrives) == 1 and (r == 0 or len(possibles) == 1):
            adv = t['p_contre'].format(x='§').replace('§', lien(arrives[0]))
        else:
            tetes = sorted((j for j in possibles if P[j][1] and str(P[j][1]).isdigit()), key=lambda j: int(P[j][1]))[:4]
            reste = len(possibles) + sum(1 for j in bloc if not P[j]) - len(tetes)
            noms = ', '.join(lien(j) for j in tetes)
            if reste > 0:
                autres = (t['p_autre'] if reste == 1 else t['p_autres']).format(n=reste)
                noms += (', ' if noms else '') + PS.e(autres if tetes else autres.split(' ', 1)[-1])
            adv = t['p_possibles'].format(l='§').replace('§', noms)
        a, b = CALENDRIER[c][r]
        cls = ' style="opacity:.55"' if (r > av and elimine) else ''
        lignes += f'<tr{cls}><td>{PS.e(TOURS[L][r])}</td><td>{PS.e(_periode(a, b, L))}</td><td style="text-align:left">{adv}</td></tr>'
    if av >= 7:
        etat = t['p_titre_gagne']
    elif elimine:
        etat = t['p_elimine'].format(t=TOURS[L][tour])
    else:
        etat = t['p_course'].format(t=TOURS[L][tour])
    circ = t['f'] if c == 'WTA' else t['h']
    quart = t['p_quart'].format(s=i // 16 + 1) + (f" · {t['tete'].format(t=tete)}" if tete else '') + (f' · {pays}' if pays else '')
    fiche = next((n_ for n_ in getattr(S, 'slugs_j', {}) if cle_nom(n_) == k_moi), None)
    th = ''.join(f'<th>{PS.e(x)}</th>' for x in t['p_th'])
    corps = (f'<p class="sub">{PS.e(t["k"])}</p><h1>{PS.e(t["p_h1"].format(n=nom))}</h1><p class="sub">{PS.e(t["p_sub"].format(c=circ, q=quart))}</p>'
             f'<div class="panel"><p><b>{PS.e(etat)}</b></p>'
             + (f'<p><a href="{PS.pre(L)}/joueur/{S.slugs_j[fiche]}">{PS.e(t["p_fiche"])}</a></p>' if fiche else '') + f'{PS.bouton_partage(L)}</div>')
    if prochain:
        corps += f'<h2>{PS.e(t["p_prochain"])}</h2><ul class="l">{_li_venir(PS, prochain, L)}</ul><p class="sub">{PS.e(t["sans_pct"])}</p>'
    corps += (f'<h2>{PS.e(t["p_route"])}</h2><div class="panel gc-sim"><div class="gc-sim-t"><table><thead><tr>{th}</tr></thead><tbody>{lignes}</tbody></table></div></div>')
    x = PS.e(json.dumps({'th': list(t['p_th2']), 'tours': TOURS[L], 'titre': 'Titre' if L == 'fr' else 'Title',
                         'plus': t['p_plus'], 'cta': t['p_plus_cta'], 'lien': t['p_lien_plus'], 'top': t['p_top']}, ensure_ascii=False))
    corps += (f'<h2>{PS.e(t["p_chances"])}</h2><div class="panel gc-sim" id="op-ch" data-src="{PS.e(tableau_json)}" data-c="{c}" data-i="{i}" '
              f'data-n="{PS.e(nom)}" data-x="{x}"><p>{PS.e(t["p_plus"])}</p></div>')
    if miens:
        corps += f'<h2>{PS.e(t["p_matchs"])}</h2><ul class="l">{"".join(PS._li_annonce(m, S, L) for m in reversed(miens))}</ul>'
    s = slugs[(c, i)]
    ld = {'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': t['p_h1'].format(n=nom), 'sport': 'Tennis',
          'startDate': g['debut'], 'endDate': g['fin'], 'url': f"{PS.SITE}{base}/{s}", 'location': {'@type': 'Place', 'name': g['lieu']},
          'competitor': [{'@type': 'Person', 'name': nom}]}
    return PS.page(L, t['p_titre'].format(n=nom), t['p_desc'].format(n=nom), f"/grand-chelem/{g['slug']}/{s}", corps + _nav(PS, g, L), ld,
                   og='website', script=CHANCES_JS)


# ------------------------------------------------------------------------------------------------- 1015 : le tableau des qualifications
Q_PLACES, Q_SECTIONS, Q_TOURS, Q_CONNUS_MIN = 128, 16, 3, 96
CSS_QUALIFS = (
    ".oq-s{border:1px solid var(--line);border-radius:14px;background:var(--panel);margin:8px 0;padding:0 12px}"
    ".oq-s>summary{cursor:pointer;padding:11px 0}.oq-s>summary small{display:block;margin-top:2px}"
    ".oq-b{display:flex;gap:10px;overflow-x:auto;-webkit-overflow-scrolling:touch;padding:0 0 12px}"
    ".oq-r{flex:0 0 150px;display:flex;flex-direction:column;gap:6px}.oq-c{flex:1;display:flex;flex-direction:column;justify-content:space-around;gap:8px}"
    ".oq-r h4{margin:0;font-size:.72rem;color:var(--dim);font-weight:600;text-transform:uppercase;letter-spacing:.05em}"
    ".oq-m{border:1px solid var(--line);border-radius:10px;padding:6px 8px;background:var(--chip);font-size:.82rem}"
    ".oq-j{display:flex;justify-content:space-between;gap:6px;padding:2px 0}.oq-j span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}"
    ".oq-j i{font-style:normal;color:var(--dim);font-size:.85em;font-weight:400}.oq-g{font-weight:700}.oq-x{opacity:.55}"
    ".oq-i{margin:3px 0 0;font-size:.74rem;color:var(--dim);overflow-wrap:anywhere}.oq-i a{color:inherit}.oq-q{color:var(--ok);font-weight:700}"
    ".oq-ch{margin:0 0 10px;font-size:.85rem}.oq-ch:empty,.oq-top:empty{display:none}.oq-top{margin:8px 0}"
    ".oq-tout{margin:0 0 4px;background:none;border:1px solid var(--line);border-radius:999px;padding:6px 14px;color:inherit;font:inherit;cursor:pointer}")
# le % d'un match à venir (/site.json : le worker ne le donne qu'à un compte) et le chemin probable de chaque section
# (/tableau_ao-qualifs.json : entier pour un abonné Plus, les trois plus proches de se qualifier pour les autres)
QUALIFS_JS = ("(function(){var z=document.getElementById('oq');if(!z||!window.fetch)return;var X=JSON.parse(z.getAttribute('data-x')),fr=document.documentElement.lang!=='en';"
              "function e(s){return String(s==null?'':s).replace(/[&<>\"]/g,function(k){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[k];});}"
              "function n(v){v=+v||0;return (v>=10||v===0?String(Math.round(v)):v<0.1?'<0.1':v.toFixed(1)).replace('.',fr?',':'.')+(fr?' %':'%');}"
              "var b=document.querySelector('.oq-tout');if(b)b.addEventListener('click',function(){var D=z.querySelectorAll('details'),o=b.getAttribute('data-o')!=='1';"
              "for(var i=0;i<D.length;i++)D[i].open=o;b.setAttribute('data-o',o?'1':'0');b.textContent=o?X.fermer:X.ouvrir;});"
              "var P=z.querySelectorAll('.oq-p[data-u]');if(P.length)fetch('/site.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;"
              "var a=r.headers.get('X-Acces');return r.json().then(function(d){return [d,a];});}).then(function(a){var M={},k=0;(a[0].matchs||[]).forEach(function(m){if(m&&m.uid)M[m.uid]=m;});"
              "for(var i=0;i<P.length;i++){var m=M[P[i].getAttribute('data-u')];if(!m||typeof m.p_home!=='number')continue;var h=m.p_home>=0.5;"
              "P[i].textContent=' · '+X.pour.replace('{p}',n(100*(h?m.p_home:1-m.p_home))).replace('{n}',h?m.home:m.away);k++;}"
              "var c=document.getElementById('oq-compte');if(c&&k&&a[1]&&a[1]!=='libre')c.hidden=true;}).catch(function(){});"
              "fetch(z.getAttribute('data-src'),{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;var p=r.headers.get('X-Acces')==='plus';"
              "return r.json().then(function(d){return [d,p];});}).then(function(a){var d=a[0],plus=a[1]&&d.complet!==false,libre=false;"
              "['ATP','WTA'].forEach(function(c){var B=(d.circuits||{})[c];if(!B)return;"
              "if(plus){(B.sections||[]).forEach(function(S){var J=(S.joueurs||[]).filter(function(j){return !j.e&&j.p&&j.p[2]>0;});if(!J.length||J[0].p[2]>=100)return;"
              "var el=z.querySelector('.oq-ch[data-c=\"'+c+'\"][data-s=\"'+S.s+'\"]');if(!el)return;"
              "el.innerHTML='🔮 <b>'+e(X.voit.replace('{n}',J[0].n).replace('{p}',n(J[0].p[2])))+'</b>'+(J.length>1?' · '+e(X.puis)+' '+J.slice(1,4).map(function(j){return e(j.n)+' <small>'+n(j.p[2])+'</small>';}).join(', '):'');});}"
              "else if(B.top&&B.top.length){var t=document.getElementById('oq-top-'+c);if(!t)return;libre=true;"
              "t.innerHTML='<div class=\"panel gc-sim\"><p><b>'+e(X.top)+'</b></p><ol class=\"gc-top\">'+B.top.slice(0,3).map(function(j,i){return '<li><span class=\"gc-r\">'+(i+1)+'</span><span>'+e(j.n)"
              "+(j.t?' <i class=\"gc-tete\">('+e(j.t)+')</i>':'')+'</span><b class=\"gc-ti\">'+n(j.q)+'</b></li>';}).join('')+'</ol></div>';}});"
              "var pl=document.getElementById('oq-plus');if(pl&&libre)pl.hidden=false;}).catch(function(){});})();")


def qualifs(journal, g):
    """{circuit: {'places': [[nom, tête, pays] | None] × 128, 'avance': [tours gagnés, 3 = qualifié], 'scores': {'tour-match': score}}}
    — le tirage des qualifications et ses résultats, publics (journal « _qualifs »). Rien tant que le tirage n'est pas connu."""
    B = ((journal or {}).get('_qualifs') or {}).get(CLE_TABLEAU.get(g['slug'])) or {}
    out = {}
    for c in ('ATP', 'WTA'):
        b = B.get(c) or {}
        P = b.get('places') or []
        if len(P) == Q_PLACES and sum(1 for x in P if x and x[0]) >= Q_CONNUS_MIN:
            A = [int(v or 0) for v in list(b.get('avance') or [])[:Q_PLACES]] + [0] * Q_PLACES
            out[c] = {'places': P, 'avance': A[:Q_PLACES], 'scores': dict(b.get('scores') or {})}
    return out


def _paires_qualifs(PS, g, S):
    """({paire de noms: match joué}, {paire: match à venir}) pour les matchs des qualifications publiés par le site."""
    joues, venir = _du_tournoi(PS, g, S)
    cle = lambda m: frozenset((cle_nom(m['home']), cle_nom(m['away'])))  # noqa: E731
    J = {cle(m): m for m in sorted(joues, key=lambda m: str(m['debut'])) if PS.jour_tournoi(g, m) < g['debut']}
    V = {cle(m): m for m in sorted(venir, key=lambda m: str(m['debut']), reverse=True) if PS.jour_tournoi(g, m) < g['debut']}
    return J, V


def matchs_qualifs(PS, Qc, J=None, V=None):
    """Les matchs du tableau des qualifications, tour par tour : ([[{'r', 'm', 'a', 'b', 'g', 'score', 'joue', 'venir'}] × 3],
    avance). a, b : les places des deux joueurs (None tant qu'ils ne sont pas connus), g : la place du vainqueur. Un
    résultat que le site connaît déjà (J) et que la page du tableau n'a pas encore fait avancer le joueur tout de suite."""
    P, A = Qc['places'], list(Qc['avance'])
    J, V = J or {}, V or {}
    tours = []
    for r in range(Q_TOURS):
        ligne = []
        for m in range(Q_PLACES >> (r + 1)):
            lo, mi, hi = m << (r + 1), (m << (r + 1)) + (1 << r), (m + 1) << (r + 1)
            a = next((i for i in range(lo, mi) if P[i] and P[i][0] and A[i] >= r), None)
            b = next((i for i in range(mi, hi) if P[i] and P[i][0] and A[i] >= r), None)
            gagnant = next((i for i in (a, b) if i is not None and A[i] > r), None)
            x = {'r': r, 'm': m, 'a': a, 'b': b, 'g': gagnant, 'score': str(Qc['scores'].get(f'{r}-{m}') or ''), 'joue': None, 'venir': None}
            if a is not None and b is not None:
                k = frozenset((cle_nom(P[a][0]), cle_nom(P[b][0])))
                x['joue'], x['venir'] = J.get(k), V.get(k)
                mj = x['joue']
                if mj is not None and (mj.get('reel') or {}).get('gagnant') in ('home', 'away'):
                    if gagnant is None:
                        x['g'] = a if cle_nom(PS.vainqueur(mj)) == cle_nom(P[a][0]) else b
                        A[x['g']] = max(A[x['g']], r + 1)
                    if not x['score']:
                        x['score'] = str((mj.get('reel') or {}).get('score') or '')
                    x['venir'] = None
                elif gagnant is not None:
                    x['venir'] = None
            ligne.append(x)
        tours.append(ligne)
    return tours, A


def _heure_courte(PS, m, L):
    d = _utc(m)
    if d is None:
        return ''
    if L == 'en':                                     # 1157 : Melbourne (GMT)
        x = d.replace(tzinfo=dt.timezone.utc).astimezone(_MELBOURNE)
        return f"{x.day} {MOIS[L][x.month - 1][:3]} · {x:%H:%M} ({d:%H:%M} GMT)"
    x = d.replace(tzinfo=dt.timezone.utc).astimezone(PS._PARIS)
    return f"{x.day} {MOIS[L][x.month - 1][:3 if L == 'en' else 4].rstrip('.')}{'.' if L == 'fr' and len(MOIS[L][x.month - 1]) > 4 else ''} · {x:%H:%M}"


def _nom_q(PS, x):
    return PS.e(x[0]) + (f' <i>({PS.e(str(x[1]))})</i>' if x[1] else '') + (f' <i>{PS.e(str(x[2]))}</i>' if len(x) > 2 and x[2] else '')


def _case_qualifs(PS, S, L, c, P, x):
    """Un match du tableau : les deux joueurs, le vainqueur en gras, le score ; match joué : ce que l'algo avait annoncé
    (public) ; match à venir : l'heure de Paris, le lien, et la place du % (rempli pour un compte, jamais écrit ici)."""
    t = TX[L]
    lignes = ''
    for i in (x['a'], x['b']):
        if i is None:
            lignes += f'<div class="oq-j oq-x"><span>{PS.e(t["qb_attente"])}</span></div>'
            continue
        cls = ' oq-g' if x['g'] == i else (' oq-x' if x['g'] is not None else '')
        coche = ('<b class="oq-q">✓</b>' if x['r'] == Q_TOURS - 1 else '<b>✓</b>') if x['g'] == i else ''
        lignes += f'<div class="oq-j{cls}"><span>{_nom_q(PS, P[i])}</span>{coche}</div>'
    info = []
    mj, mv = x['joue'], x['venir']
    if x['score']:
        sc = x['score'].replace('ab.', 'ret.') if L == 'en' else x['score']
        info.append(f'<a href="{PS.pre(L)}/match/{mj["uid"]}">{PS.e(sc)}</a>' if mj else PS.e(sc))
    if mj is not None and x['g'] is not None:
        try:
            fav, pf = PS.favori(mj)
            marque = '·' if not PS.juge(mj) else ('<span class="ok">✓</span>' if PS.vainqueur(mj) == fav else '<span class="ko">✗</span>')
            info.append(f'{marque} {PS.e(t["qb_ann"].format(p=PS.pc(pf, L), n=fav))}')
        except (KeyError, TypeError, ValueError):       # match publié sans % : le résultat seul
            pass
    elif mv is not None:
        info.append(f'<a href="{PS.pre(L)}/match/{mv["uid"]}">{PS.e(_heure_courte(PS, mv, L))}</a><span class="oq-p" data-u="{PS.e(mv["uid"])}"></span>')
    if x['r'] == Q_TOURS - 1 and x['g'] is not None:
        info.insert(0, f'<span class="oq-q">{PS.e(t["qb_q"][c])}</span>')
    return f'<div class="oq-m">{lignes}' + (f'<p class="oq-i">{" · ".join(info)}</p>' if info else '') + '</div>'


def bloc_tableau_qualifs(PS, g, S, L, Q, T=None, slugs=None, pays=PAYS_MAISON):
    """Le tableau des qualifications dessiné : par tableau (messieurs, dames), les qualifiés, puis 16 sections dépliables,
    chacune en trois colonnes (défilement horizontal sur téléphone). Sans tirage : le texte d'attente, pas de tableau vide."""
    t = TX[L]
    if not Q:
        return f'<h2 id="tableau">{PS.e(t["qb_h2"])}</h2><div class="panel"><p>{PS.e(t["qb_att"])}</p></div>', False
    base = f"{PS.pre(L)}/grand-chelem/{g['slug']}"
    J, V = _paires_qualifs(PS, g, S)
    final = {(c, cle_nom(x[0])): slugs.get((c, i)) for c in ('ATP', 'WTA') for i, x in enumerate(((T or {}).get(c) or {}).get('places') or [])
             if x and x[0] and (slugs or {}).get((c, i))}
    src = (g.get('tableau') or '/tableau_ao.json')[:-5] + '-qualifs.json'
    xj = PS.e(json.dumps({**t['qb_x'], 'ouvrir': t['qb_ouvrir'], 'fermer': t['qb_fermer']}, ensure_ascii=False))
    h = (f'<h2 id="tableau">{PS.e(t["qb_h2"])}</h2><p class="sub">{PS.e(t["qb_expl"])}</p>'
         f'<div id="oq" data-src="{PS.e(src)}" data-x="{xj}">'
         f'<div class="panel" id="oq-compte"><p>{PS.e(t["sans_pct"])}</p><a class="cta" href="{"/?compte=inscription" if L == "fr" else "/?lang=en&compte=inscription"}">{PS.e(t["compte"])}</a></div>'
         f'<div class="panel" id="oq-plus" hidden><p>{PS.e(t["qb_x"]["plus"])}</p><a class="cta" href="{PS.e(t["qb_x"]["lien"])}">{PS.e(t["qb_x"]["cta"])}</a></div>'
         f'<p><button type="button" class="oq-tout" data-o="0">{PS.e(t["qb_ouvrir"])}</button></p>')
    for c in ('ATP', 'WTA'):
        if c not in Q:
            continue
        P = Q[c]['places']
        tours, A = matchs_qualifs(PS, Q[c], J, V)
        circ = t['f'] if c == 'WTA' else t['h']
        h += f'<h3 id="tableau-{c.lower()}">{PS.e(t["qb_circ"].format(c=circ))}</h3>'
        qualifies = [i for i in range(Q_PLACES) if P[i] and A[i] >= Q_TOURS]
        if qualifies:
            noms = []
            for i in qualifies:
                s_ = final.get((c, cle_nom(P[i][0])))
                noms.append((f'<a href="{base}/{s_}" title="{PS.e(t["qb_final"])}">{PS.e(P[i][0])}</a>' if s_ else PS.e(P[i][0]))
                            + (f' <small>{PS.e(str(P[i][2]))}</small>' if P[i][2] else ''))
            h += f'<div class="panel"><p><b class="oq-q">✓ {PS.e(t["qb_qs"][c].format(n=len(qualifies)))}</b></p><p>{" · ".join(noms)}</p></div>'
        h += f'<div class="oq-top" id="oq-top-{c}"></div>'
        for s in range(Q_SECTIONS):
            lo = 8 * s
            dedans = [i for i in range(lo, lo + 8) if P[i] and P[i][0]]
            tete = next((i for i in dedans if P[i][1] and str(P[i][1]).isdigit()), dedans[0] if dedans else None)
            maison = [P[i][0] for i in dedans if len(P[i]) > 2 and P[i][2] == pays]
            dernier = tours[2][s]
            if dernier['g'] is not None:
                etat = f'<span class="oq-q">✓ {PS.e(t["qb_q"][c])} : {PS.e(P[dernier["g"]][0])}</span>'
            else:
                r_ = next((r for r in range(Q_TOURS) if any(x['g'] is None for x in tours[r][s << (2 - r):(s + 1) << (2 - r)])), 0)
                etat = PS.e(t['qb_cours'].format(t=t['qb_tours'][r_]))
            sous = ' · '.join(([_nom_q(PS, P[tete][:2])] if tete is not None else []) + ([PS.e(t['qb_fr'].format(n=', '.join(maison)))] if maison else []))
            h += (f'<details class="oq-s" id="q-{c.lower()}-{s + 1}"{" open" if maison else ""}><summary><b>{PS.e(t["qb_sec"].format(n=s + 1))}</b> · {etat}'
                  f'<small>{sous}</small></summary><p class="oq-ch" data-c="{c}" data-s="{s}"></p><div class="oq-b">')
            for r in range(Q_TOURS):
                cases = ''.join(_case_qualifs(PS, S, L, c, P, x) for x in tours[r][s << (2 - r):(s + 1) << (2 - r)])
                h += f'<div class="oq-r"><h4>{PS.e(t["qb_tours"][r])}</h4><div class="oq-c">{cases}</div></div>'
            h += '</div></details>'
    return h + '</div>', True


def _avec_css(html, css=CSS_QUALIFS):
    """Le style du tableau des qualifications, dans l'en-tête de la page (premier affichage sans attente)."""
    return html.replace('</style></head>', css + '</style></head>', 1)


def bloc_francais_qualifs(PS, g, S, L, Q, T=None, slugs=None, pays=PAYS_MAISON):
    """Les Français et Françaises des qualifications : où en est chacun, son prochain adversaire, puis leurs prochains
    matchs (heure de Paris, jamais de %), leurs résultats (ce que l'algo avait annoncé) et ceux qui rejoignent le tableau
    final. '' s'il n'y en a pas (ou si le tirage des qualifications n'est pas connu)."""
    t = TX[L]
    base = f"{PS.pre(L)}/grand-chelem/{g['slug']}"
    J, V = _paires_qualifs(PS, g, S)
    final = {(c, cle_nom(x[0])): slugs.get((c, i)) for c in ('ATP', 'WTA') for i, x in enumerate(((T or {}).get(c) or {}).get('places') or [])
             if x and x[0] and (slugs or {}).get((c, i))}
    tables, n, en_course, cles, venir, joues, qualifies = '', 0, 0, set(), {}, {}, []
    for c in ('ATP', 'WTA'):
        if c not in (Q or {}):
            continue
        P = Q[c]['places']
        eux = [i for i in range(Q_PLACES) if P[i] and len(P[i]) > 2 and P[i][2] == pays]
        if not eux:
            continue
        tours, A = matchs_qualifs(PS, Q[c], J, V)
        lignes = ''
        for i in eux:
            n += 1
            cles.add(cle_nom(P[i][0]))
            nom = PS.e(P[i][0]) + (f' <small>({PS.e(str(P[i][1]))})</small>' if P[i][1] else '')
            if A[i] >= Q_TOURS:
                s_ = final.get((c, cle_nom(P[i][0])))
                qualifies.append(f'<a href="{base}/{s_}">{PS.e(P[i][0])}</a>' if s_ else PS.e(P[i][0]))
                lignes += f'<tr><td>{nom}</td><td style="white-space:normal"><b class="oq-q">✓ {PS.e(t["fq_ok_f" if c == "WTA" else "fq_ok"])}</b></td></tr>'
                continue
            x = tours[A[i]][i >> (A[i] + 1)]
            tour = t['qb_tours'][A[i]]
            autre = x['b'] if x['a'] == i else x['a']
            if x['g'] is not None and x['g'] != i:
                lignes += (f'<tr style="opacity:.55"><td>{nom}</td><td>{PS.e(t["fq_out_f" if c == "WTA" else "fq_out"].format(t=tour))}</td></tr>')
                continue
            en_course += 1
            adv = ''
            if autre is not None:
                adv = '<br><small>' + PS.e(t['fq_contre'].format(x=P[autre][0] + (f' ({P[autre][1]})' if P[autre][1] else '')))
                if x['venir'] is not None:
                    adv += f' · <a href="{PS.pre(L)}/match/{x["venir"]["uid"]}">{PS.e(_heure_courte(PS, x["venir"], L))}</a>'
                adv += '</small>'
            lignes += f'<tr><td>{nom}</td><td style="white-space:normal">{PS.e(t["fq_in"].format(t=tour))}{adv}</td></tr>'
        th = ''.join(f'<th>{PS.e(x_)}</th>' for x_ in t['fq_th'])
        tables += (f'<h3>{PS.e(t["f"] if c == "WTA" else t["h"])} ({len(eux)})</h3><div class="panel gc-sim"><div class="gc-sim-t"><table><thead><tr>{th}</tr></thead>'
                   f'<tbody>{lignes}</tbody></table></div></div>')
    if not n:
        return ''
    for k, m in V.items():
        if k & cles and k not in J:
            venir[m['uid']] = m
    for k, m in J.items():
        if k & cles:
            joues[m['uid']] = m
    h = (f'<h2 id="qualifications">{PS.e(t["fq_h2"])}</h2><p class="sub">{PS.e(t["fq_sub"].format(n=n, r=en_course, q=len(qualifies)))}</p>')
    if qualifies:
        h += f'<div class="panel"><p><b class="oq-q">✓ {PS.e(t["fq_qual"])}</b></p><p>{" · ".join(qualifies)}</p></div>'
    h += tables + f'<p><a href="{base}/qualifications#tableau">{PS.e(t["fq_lien"])}</a></p>'
    v = sorted(venir.values(), key=lambda m: str(m['debut']))
    if v:
        h += f'<h3>{PS.e(t["fq_prog"])}</h3><ul class="l">{"".join(_li_venir(PS, m, L) for m in v[:40])}</ul><p class="sub">{PS.e(t["sans_pct"])}</p>'
    j = sorted(joues.values(), key=lambda m: str(m['debut']), reverse=True)
    if j:
        h += f'<h3>{PS.e(t["fq_res"])}</h3><ul class="l">{"".join(PS._li_annonce(m, S, L) for m in j[:80])}</ul>'
    return h


# ------------------------------------------------------------------------------------------------- 5. les Français, les qualifications
def page_francais(PS, g, S, L, T, slugs, pays=PAYS_MAISON, Q=None):
    """1015 : Q = le tirage des qualifications (qualifs()) — les Français des qualifications, avant le tableau final
    tant qu'il n'est pas sorti, après lui ensuite."""
    t = TX[L]
    bloc_q = bloc_francais_qualifs(PS, g, S, L, Q, T, slugs, pays) if Q else ''
    base = f"{PS.pre(L)}/grand-chelem/{g['slug']}"
    corps = f'<p class="sub">{PS.e(t["k"])}</p><h1>{PS.e(t["f_h1"])}</h1>'
    eux = [(c, i) for c in ('ATP', 'WTA') for i, x in enumerate((T.get(c) or {}).get('places') or []) if x and len(x) > 2 and x[2] == pays]
    if not eux:
        corps += bloc_q + (f'<h2>{PS.e(t["fq_tableau"])}</h2>' if bloc_q else '') + f'<div class="panel"><p>{PS.e(t["f_attente"])}</p></div>'
        if bloc_q:
            corps += f'<div class="panel">{PS.bouton_partage(L)}</div>'
        return _avec_css(_page(PS, g, L, 'francais', t['f_titre'], t['f_desc'], corps)) if bloc_q else _page(PS, g, L, 'francais', t['f_titre'], t['f_desc'], corps)
    etats = {k: etat_joueur(T, *k) for k in eux}
    en_course = sum(1 for av, el, _ in etats.values() if not el)
    corps += f'<p class="sub">{PS.e(t["f_sub"].format(n=len(eux), r=en_course))}</p>'
    cles = set()
    for c in ('ATP', 'WTA'):
        L_ = [k for k in eux if k[0] == c]
        if not L_:
            continue
        lignes = ''
        for (_, i) in L_:
            P = T[c]['places']
            x, adv = P[i], P[i ^ 1]
            cles.add(cle_nom(x[0]))
            av, el, tour = etats[(c, i)]
            ou = t['f_gagne'] if av >= 7 else (t['f_out'] if el else t['f_in']).format(t=TOURS[L][tour])
            s_adv = slugs.get((c, i ^ 1))
            a_txt = (f'<a href="{base}/{s_adv}">{PS.e(adv[0])}</a>' if s_adv else PS.e(adv[0])) + (f' <small>({PS.e(str(adv[1]))})</small>' if adv[1] else '') \
                if adv else PS.e(t['p_qualifie'])
            lignes += (f'<tr{" style=opacity:.55" if el else ""}><td><a href="{base}/{slugs[(c, i)]}">{PS.e(x[0])}</a>'
                       + (f' <small>({PS.e(str(x[1]))})</small>' if x[1] else '') + f'</td><td>{a_txt}</td><td>{PS.e(ou)}</td></tr>')
        th = ''.join(f'<th>{PS.e(h)}</th>' for h in t['f_th'])
        corps += (f'<h2>{PS.e(t["f"] if c == "WTA" else t["h"])} ({len(L_)})</h2><div class="panel gc-sim"><div class="gc-sim-t"><table><thead><tr>{th}</tr></thead>'
                  f'<tbody>{lignes}</tbody></table></div></div>')
    joues, venir = _du_tournoi(PS, g, S)
    des_leurs = lambda m: (cle_nom(m['home']) in cles or cle_nom(m['away']) in cles) and PS.jour_tournoi(g, m) >= g['debut']  # noqa: E731
    v = sorted((m for m in venir if des_leurs(m)), key=lambda m: str(m['debut']))
    if v:
        corps += f'<h2>{PS.e(t["f_prog"])}</h2><ul class="l">{"".join(_li_venir(PS, m, L) for m in v[:40])}</ul><p class="sub">{PS.e(t["sans_pct"])}</p>'
    j = sorted((m for m in joues if des_leurs(m)), key=lambda m: str(m['debut']), reverse=True)
    if j:
        corps += f'<h2>{PS.e(t["f_res"])}</h2><ul class="l">{"".join(PS._li_annonce(m, S, L) for m in j[:80])}</ul>'
    corps += bloc_q + f'<div class="panel">{PS.bouton_partage(L)}</div>'
    return _avec_css(_page(PS, g, L, 'francais', t['f_titre'], t['f_desc'], corps)) if bloc_q else _page(PS, g, L, 'francais', t['f_titre'], t['f_desc'], corps)


def page_qualifications(PS, g, S, L, Q=None, T=None, slugs=None):
    """1015 : Q = le tirage des qualifications (qualifs()) : le tableau dessiné, avant le programme et les résultats."""
    t = TX[L]
    joues, venir = _du_tournoi(PS, g, S)
    q_j = [m for m in joues if PS.jour_tournoi(g, m) < g['debut']]
    q_v = sorted((m for m in venir if PS.jour_tournoi(g, m) < g['debut']), key=lambda m: str(m['debut']))
    fin_q = (dt.date.fromisoformat(g['debut']) - dt.timedelta(days=3)).isoformat()
    corps = (f'<p class="sub">{PS.e(t["k"])}</p><h1>{PS.e(t["q_h1"])}</h1>'
             f'<p class="sub">{PS.e(t["q_sub"].format(a=_d(g["qualifs"], L), b=_d(fin_q, L)))}</p>')
    if not q_j and not q_v:
        corps += f'<div class="panel"><p>{PS.e(t["q_vide"])}</p></div>'
    if q_j:
        k, n = PS._trouves(q_j)
        if n:
            corps += f'<div class="panel"><p><b>{PS.e(t["q_bilan"].format(k=k, n=n, p=PS.pc(k / n, L)))}</b></p>{PS.bouton_partage(L)}</div>'
    tableau, dessine = bloc_tableau_qualifs(PS, g, S, L, Q, T, slugs)
    corps += tableau
    if q_v:
        corps += f'<h2>{PS.e(t["q_venir"])}</h2><ul class="l">{"".join(_li_venir(PS, m, L) for m in q_v[:120])}</ul><p class="sub">{PS.e(t["sans_pct"])}</p>'
    par_jour = {}
    for m in q_j:
        par_jour.setdefault(PS.jour_tournoi(g, m), []).append(m)
    for d in sorted(par_jour, reverse=True):
        num = (dt.date.fromisoformat(d) - dt.date.fromisoformat(g['qualifs'])).days + 1
        ms = sorted(par_jour[d], key=lambda m: (str(m.get('circuit')), str(m['debut'])))
        corps += f'<h2>{PS.e(t["q_jour"].format(n=num, d=_d(d, L)))} ({len(ms)})</h2><ul class="l">{"".join(PS._li_annonce(m, S, L) for m in ms)}</ul>'
    html = _page(PS, g, L, 'qualifications', t['q_titre'], t['q_desc'], corps, script=QUALIFS_JS if dessine else '')
    return _avec_css(html) if dessine else html


# ------------------------------------------------------------------------------------------------- 4. mon tableau
TABLEAU_T = {
    'fr': {'attente': "Le tableau sort vers le 14 janvier : tu pourras le remplir dès ce jour-là, jusqu'au premier match (17 janvier, 1 h, heure de Paris).",
           'cx': 'Crée ton compte gratuit (une adresse e-mail suffit) pour enregistrer ton tableau.', 'cx_cta': 'Créer mon compte gratuit', 'verif': "Confirme d'abord ton adresse (lien reçu par e-mail).",
           'limite': 'Modifiable jusqu\'au {l} (heure de Paris).', 'ferme': 'Tableaux verrouillés : le tournoi a commencé.', 'sec': 'Section {n}', 'qf': 'Tes 8 quart-de-finalistes',
           'df': 'Tes demi-finalistes', 'f': 'Tes finalistes', 't': 'Ton vainqueur', 'choisir': '— choisir —', 'qualifie': 'qualifié à venir', 'enreg': 'Enregistrer mon tableau',
           'ok': 'Tableau enregistré.', 'incomplet': 'Remplis toutes les cases avant d\'enregistrer.', 'err': 'Enregistrement impossible, réessaie.', 'image': 'Image à partager',
           'moi': 'Mon tableau', 'algo': 'Le tableau de l\'algo', 'algo_att': "Le tableau de l'algo sera montré au premier match.", 'pts': '{p} points', 'class': 'Classement des tableaux',
           'class_th': ['#', 'Joueur', 'Points', '🏆'], 'class_algo': 'Algo', 'rang': 'Ton rang : {r} sur {n}', 'bar': '1 point par quart-de-finaliste trouvé, 2 par demi-finaliste, 4 par finaliste, 8 par vainqueur.',
           'H': 'Messieurs', 'F': 'Dames', 'img_t': 'Mon tableau · Open d\'Australie 2027', 'img_v': 'Vainqueur', 'img_f': 'Finale', 'img_d': 'Demies', 'img_q': 'Quarts',
           'regl': 'Gratuit, sans mise, sans obligation d\'achat : ce n\'est pas un pari. Les lots du concours de l\'Arena ne changent pas.', 'vide': 'Pas encore de tableau.'},
    'en': {'attente': 'The draw comes out around 14 January: you can fill in your bracket from that day until the first match (17 January, 11 am Melbourne, midnight GMT).',
           'cx': 'Create your free account (an e-mail address is enough) to save your bracket.', 'cx_cta': 'Create my free account', 'verif': 'First confirm your address (link sent by e-mail).',
           'limite': 'Editable until {l} (GMT).', 'ferme': 'Brackets are locked: the tournament has started.', 'sec': 'Section {n}', 'qf': 'Your 8 quarter-finalists',
           'df': 'Your semi-finalists', 'f': 'Your finalists', 't': 'Your winner', 'choisir': '— pick —', 'qualifie': 'qualifier to come', 'enreg': 'Save my bracket',
           'ok': 'Bracket saved.', 'incomplet': 'Fill in every box before saving.', 'err': 'Could not save, try again.', 'image': 'Image to share',
           'moi': 'My bracket', 'algo': "The algo's bracket", 'algo_att': "The algo's bracket will be shown at the first match.", 'pts': '{p} points', 'class': 'Bracket ranking',
           'class_th': ['#', 'Player', 'Points', '🏆'], 'class_algo': 'Algo', 'rang': 'Your rank: {r} of {n}', 'bar': '1 point per quarter-finalist found, 2 per semi-finalist, 4 per finalist, 8 per winner.',
           'H': 'Men', 'F': 'Women', 'img_t': 'My bracket · Australian Open 2027', 'img_v': 'Winner', 'img_f': 'Final', 'img_d': 'Semis', 'img_q': 'Quarters',
           'regl': 'Free, no stake, no purchase needed: this is not a bet. The Arena contest prizes do not change.', 'vide': 'No bracket yet.'},
}
TABLEAU_JS = r"""(function(){var z=document.getElementById('op-tab');if(!z||!window.fetch)return;var X=JSON.parse(z.getAttribute('data-x')),fr=document.documentElement.lang!=='en',E=null,M={},MSG={};
function e(s){return String(s==null?'':s).replace(/[&<>"]/g,function(k){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[k];});}
function nomC(c){return c==='WTA'?X.F:X.H;}
function vide(){return {qf:['','','','','','','',''],df:['','','',''],f:['',''],t:''};}
function propre(c){var t=M[c];for(var k=0;k<4;k++)if(t.df[k]!==t.qf[2*k]&&t.df[k]!==t.qf[2*k+1])t.df[k]='';for(k=0;k<2;k++)if(t.f[k]!==t.df[2*k]&&t.f[k]!==t.df[2*k+1])t.f[k]='';if(t.t!==t.f[0]&&t.t!==t.f[1])t.t='';}
function sel(c,quoi,k,opts,val){return '<select data-c="'+c+'" data-q="'+quoi+'" data-k="'+k+'" style="width:100%;margin:3px 0;padding:8px;border-radius:10px;border:1px solid var(--line);background:transparent;color:inherit;font:inherit"><option value="">'+e(X.choisir)+'</option>'+opts.map(function(o){return '<option value="'+e(o[0])+'"'+(o[0]===val?' selected':'')+'>'+e(o[0])+(o[1]?' ('+e(o[1])+')':'')+'</option>';}).join('')+'</select>';}
function ordre(S){return S.filter(Boolean).slice().sort(function(a,b){var x=/^\d+$/.test(a[1]||'')?+a[1]:999,y=/^\d+$/.test(b[1]||'')?+b[1]:999;return x-y||a[0].localeCompare(b[0]);});}
function ligne(t,R,quoi,titre){var L=quoi==='t'?[t.t]:t[quoi];var ok=function(n){if(!R)return '';var S=quoi==='t'?[R.t]:R[quoi];return S.indexOf(n)>=0?' ✅':(S.filter(Boolean).length===S.length||true)&&R._fini&&R._fini[quoi]?' ❌':'';};
 return '<p style="margin:4px 0"><small>'+e(titre)+'</small><br>'+L.map(function(n){return e(n||'—')+ok(n);}).join(' · ')+'</p>';}
function carte(c,t,R,titre,pts){if(!t)return '';return '<div class="panel"><h3 style="margin-top:0">'+e(titre)+' · '+e(nomC(c))+(pts?' · '+e(X.pts.replace('{p}',pts.pts)):'')+'</h3>'+ligne(t,R,'t',X.img_v)+ligne(t,R,'f',X.img_f)+ligne(t,R,'df',X.img_d)+ligne(t,R,'qf',X.img_q)+'</div>';}
function rendre(){var h='';if(!E.connu){z.innerHTML='<p>'+e(X.attente)+'</p>';return;}
 var lim=new Date(E.limite).toLocaleString(fr?'fr-FR':'en-GB',{day:'numeric',month:'long',hour:'2-digit',minute:'2-digit',timeZone:fr?'Europe/Paris':'UTC'});
 if(E.ouvert){h+='<p class="sub">'+e(X.limite.replace('{l}',lim))+' '+e(X.bar)+'</p>';
  if(!E.connecte)h+='<div class="panel"><p>'+e(X.cx)+'</p><a class="cta" href="'+(fr?'/?compte=inscription':'/?lang=en&compte=inscription')+'">'+e(X.cx_cta)+'</a></div>';
  else if(!E.verifie)h+='<div class="panel"><p>'+e(X.verif)+'</p></div>';
  Object.keys(E.circuits).forEach(function(c){var C=E.circuits[c];if(!C.sections)return;var t=M[c];h+='<h2>'+e(nomC(c))+'</h2><div class="panel"><h3 style="margin-top:0">'+e(X.qf)+'</h3>';
   for(var k=0;k<8;k++)h+='<label><small>'+e(X.sec.replace('{n}',k+1))+'</small>'+sel(c,'qf',k,ordre(C.sections[k]),t.qf[k])+'</label>';
   h+='<h3>'+e(X.df)+'</h3>';for(k=0;k<4;k++)h+=sel(c,'df',k,[t.qf[2*k],t.qf[2*k+1]].filter(Boolean).map(function(n){return [n,''];}),t.df[k]);
   h+='<h3>'+e(X.f)+'</h3>';for(k=0;k<2;k++)h+=sel(c,'f',k,[t.df[2*k],t.df[2*k+1]].filter(Boolean).map(function(n){return [n,''];}),t.f[k]);
   h+='<h3>'+e(X.t)+'</h3>'+sel(c,'t',0,t.f.filter(Boolean).map(function(n){return [n,''];}),t.t);
   if(E.verifie)h+='<p><button type="button" class="cta" data-enreg="'+c+'" style="border:0;cursor:pointer">'+e(X.enreg)+'</button></p>';
   h+='<p class="sub" role="status">'+e(MSG[c]||'')+'</p></div>';});
  h+='<p class="sub">'+e(X.algo_att)+'</p>';}
 else{h+='<p class="sub">'+e(X.ferme)+' '+e(X.bar)+'</p>';var R=E.resultats||{};
  Object.keys(E.circuits).forEach(function(c){var r=R[c]||null;h+=carte(c,(E.moi||{})[c],r,X.moi,(E.mes_points||{})[c])+carte(c,(E.algo||{})[c],r,X.algo,(E.algo_points||{})[c]);});
  if(!Object.keys(E.moi||{}).length)h+='<p>'+e(X.vide)+'</p>';
  var K=E.classement;if(K&&K.n){h+='<h2>'+e(X.class)+'</h2>'+(K.moi?'<p><b>'+e(X.rang.replace('{r}',K.moi.rang).replace('{n}',K.n))+'</b></p>':'')+'<div class="panel gc-sim"><div class="gc-sim-t"><table><thead><tr>'+X.class_th.map(function(x){return '<th>'+e(x)+'</th>';}).join('')+'</tr></thead><tbody>'
   +(K.algo!=null?'<tr><td></td><td><b>'+e(X.class_algo)+'</b></td><td>'+K.algo+'</td><td></td></tr>':'')+K.joueurs.map(function(x){return '<tr><td>'+x.rang+'</td><td>'+e(x.pseudo)+(x.plus?' <small>★</small>':'')+'</td><td>'+x.pts+'</td><td>'+(x.titres||'')+'</td></tr>';}).join('')+'</tbody></table></div></div>';}}
 if(Object.keys(E.moi||{}).length)h+='<p><button type="button" class="cta" data-image="1" style="border:0;cursor:pointer">'+e(X.image)+'</button></p>';
 h+='<p class="sub">'+e(X.regl)+'</p>';z.innerHTML=h;}
function image(){var W=1080,H=1350,cv=document.createElement('canvas');cv.width=W;cv.height=H;var g=cv.getContext('2d');
 g.fillStyle='#0E0A24';g.fillRect(0,0,W,H);g.fillStyle='#D4FF3A';g.font='bold 58px system-ui,sans-serif';g.fillText(X.img_t,60,110);
 g.fillStyle='#A9A2CC';g.font='34px system-ui,sans-serif';g.fillText((E.pseudo||'')+' · gamesetalgo.com',60,165);var y=250;
 Object.keys(E.circuits).forEach(function(c){var t=(E.moi||{})[c];if(!t)return;g.fillStyle='#2EE6FF';g.font='bold 44px system-ui,sans-serif';g.fillText(nomC(c),60,y);y+=64;
  [[X.img_v,[t.t],'bold 50px','#F4F1FF'],[X.img_f,t.f,'40px','#F4F1FF'],[X.img_d,t.df,'32px','#F4F1FF'],[X.img_q,t.qf,'26px','#A9A2CC']].forEach(function(l){
   g.fillStyle='#A9A2CC';g.font='26px system-ui,sans-serif';g.fillText(l[0],60,y);y+=10;g.fillStyle=l[3];g.font=l[2]+' system-ui,sans-serif';
   var mots=l[1],lig='';y+=parseInt(l[2].replace(/\D/g,''),10);for(var i=0;i<mots.length;i++){var x=lig?lig+' · '+mots[i]:mots[i];if(g.measureText(x).width>W-120&&lig){g.fillText(lig,60,y);y+=parseInt(l[2].replace(/\D/g,''),10)+8;lig=mots[i];}else lig=x;}
   g.fillText(lig,60,y);y+=38;});y+=40;});
 cv.toBlob(function(b){if(!b)return;var f=new File([b],'mon-tableau-open-australie-2027.png',{type:'image/png'});
  if(navigator.canShare&&navigator.canShare({files:[f]})){navigator.share({files:[f],title:X.img_t,url:location.href}).catch(function(){});return;}
  var a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=f.name;document.body.appendChild(a);a.click();a.remove();},'image/png');}
function charger(){fetch('/arena/api/open',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.json();}).then(function(o){if(!o||!o.ok){z.innerHTML='<p>'+e(X.attente)+'</p>';return;}E=o;
 Object.keys(E.circuits).forEach(function(c){var t=(E.moi||{})[c];M[c]=t?{qf:t.qf.slice(),df:t.df.slice(),f:t.f.slice(),t:t.t}:vide();});
 if(E.resultats)Object.keys(E.resultats).forEach(function(c){var r=E.resultats[c];r._fini={qf:r.qf.every(Boolean),df:r.df.every(Boolean),f:r.f.every(Boolean),t:!!r.t};});rendre();}).catch(function(){z.innerHTML='<p>'+e(X.attente)+'</p>';});}
z.addEventListener('change',function(ev){var s=ev.target.closest('select');if(!s)return;var c=s.getAttribute('data-c'),q=s.getAttribute('data-q'),k=+s.getAttribute('data-k');
 if(q==='t')M[c].t=s.value;else M[c][q][k]=s.value;propre(c);MSG[c]='';rendre();});
z.addEventListener('click',function(ev){var b=ev.target.closest('[data-enreg]');if(ev.target.closest('[data-image]')){image();return;}if(!b)return;var c=b.getAttribute('data-enreg'),t=M[c];
 if(t.qf.concat(t.df,t.f,[t.t]).some(function(x){return !x;})){MSG[c]=X.incomplet;rendre();return;}b.disabled=true;
 fetch('/arena/api/open_tableau',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({circuit:c,qf:t.qf,df:t.df,f:t.f,t:t.t})})
 .then(function(r){return r.json();}).then(function(o){if(o&&o.ok){E.moi=E.moi||{};E.moi[c]={qf:t.qf.slice(),df:t.df.slice(),f:t.f.slice(),t:t.t};if(o.pseudo)E.pseudo=o.pseudo;MSG[c]=X.ok;}else MSG[c]=X.err;rendre();}).catch(function(){MSG[c]=X.err;rendre();});});
charger();})();"""


def page_mon_tableau(PS, g, L):
    t = TX[L]
    x = PS.e(json.dumps(TABLEAU_T[L], ensure_ascii=False))
    corps = (f'<p class="sub">{PS.e(t["k"])}</p><h1>{PS.e(t["t_h1"])}</h1><p class="sub">{PS.e(t["t_sub"])}</p>'
             f'<div id="op-tab" data-x="{x}"><div class="panel"><p>{PS.e(TABLEAU_T[L]["attente"])}</p></div></div>'
             f'<div class="panel">{PS.bouton_partage(L)}</div>')
    return _page(PS, g, L, 'mon-tableau', t['t_titre'], t['t_desc'], corps, script=TABLEAU_JS)


# ------------------------------------------------------------------------------------------------- tout
def offerts_de(donnees):
    return {x.get('uid') for x in ((donnees or {}).get('match_du_jour'), (donnees or {}).get('match_offert')) if isinstance(x, dict) and x.get('uid')}


def pages(PS, AG, g, S, L, maintenant, journal, donnees=None, resume=None):
    """[(chemin sous la langue, sans « .html », html, dans le plan du site ?)] pour un Grand Chelem qui a ses pages (CLE_TABLEAU)."""
    if g['slug'] not in CLE_TABLEAU:
        return []
    base = f"grand-chelem/{g['slug']}"
    T = tirage(journal, g)
    slugs = slugs_du_tableau(PS, T)
    try:                                               # 1015 : le tirage des qualifications, jamais bloquant
        Q = qualifs(journal, g)
    except Exception:  # noqa: BLE001
        Q = {}
    out = [(f'{base}/cette-nuit', page_cette_nuit(PS, g, S, L, maintenant, offerts_de(donnees)), True),
           (f'{base}/reveil', page_reveil(PS, AG, g, S, L, maintenant, journal, resume), True),
           (f'{base}/francais', page_francais(PS, g, S, L, T, slugs, Q=Q), True),
           (f'{base}/qualifications', page_qualifications(PS, g, S, L, Q, T, slugs), True),
           (f'{base}/mon-tableau', page_mon_tableau(PS, g, L), True)]
    for (c, i), s in sorted(slugs.items()):
        out.append((f'{base}/{s}', page_parcours(PS, g, S, L, T, slugs, c, i, g.get('tableau') or '/tableau_ao.json'), True))
    return out
