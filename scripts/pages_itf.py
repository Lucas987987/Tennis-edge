#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pages_itf.py — 1049 (16/12/2026, Lucas : « faire comme Tennis Explorer pour l'audience et le référencement, sans
cotes » : ITF, RÉSULTATS ET CALENDRIER, SANS AUCUN %).

Les pages ITF du site public, construites par scripts/pages_seo.py (qui se passe lui-même en premier argument, comme
pour scripts/open_pages.py) :
  — /itf/tournoi/<adresse>   une page par tournoi ITF et par semaine (édition) : le programme à venir (heure, tour,
                             joueurs), puis les résultats tour par tour (vainqueur, score), la surface, les liens vers
                             les pages joueurs qui existent. PAS une page par match ;
  — /itf/jour/AAAA-MM-JJ     les matchs ITF d'un jour : les JOURS_AVANT derniers jours et les JOURS_APRES prochains ;
  — /resultats-itf           les résultats ITF du jour (et de la veille), le programme du jour ;
  — /itf                     les tournois ITF de la semaine, puis les semaines précédentes.
Sources : resultats_itf/ et resultats_itf_femmes/ (scripts/resultats_itf.py, vainqueur et score) et itf_a_venir.json
(scripts/calendrier_itf.py, hors dépôt : le programme d'aujourd'hui à + 3 jours et les matchs terminés du jour).

1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces ») : SEULES /itf et /resultats-itf restent dans
Google ; les pages d'un tournoi et d'un jour restent en ligne pour les visiteurs, avec « noindex, follow » et hors du
plan du site (scripts/seo_qualite.py, règle R3). Le worker ajoute aussi l'en-tête X-Robots-Tag à ces adresses.

RÉSULTATS SEULEMENT : l'algo ne publie aucun pronostic ITF — aucune de ces pages ne porte un %, une cote ni un conseil.
Taille : seules les éditions dont le dernier match date de moins de JOURS_PAGES jours ont une page (≈ 50 tournois par
semaine en saison × 8 semaines ≈ 300 à 400 pages par langue), pas tout l'historique depuis 2024.
"""
import collections
import datetime as dt
import glob
import gzip
import json
import os

FICHIER_A_VENIR = 'itf_a_venir.json'
DOSSIERS = ('resultats_itf', 'resultats_itf_femmes')
JOURS_PAGES = 56            # une page par édition finie depuis moins de 8 semaines
JOURS_AVANT = 14            # pages des 14 derniers jours
JOURS_APRES = 3             # et des 3 prochains (le programme)
ECART_EDITION_J = 9         # deux matchs d'un même tournoi à plus de 9 jours : deux éditions
PERIME_H = 36               # programme plus vieux que 36 h : ses matchs « à venir » ne sont plus montrés
EN_COURS_H = 6              # un match « en cours » ou « à venir » commencé depuis plus de 6 h n'est plus montré
ORDRE_TOURS = ('Final', 'Semifinals', 'Quarterfinals', 'Round of 16', 'Round of 32', 'Round of 64', 'Round of 128',
               'Qualification Final', 'Qualification Round 3', 'Qualification Round 2', 'Qualification Round 1', 'Qualifications')
TOURS = {'fr': {'Final': 'Finale', 'Semifinals': 'Demi-finales', 'Quarterfinals': 'Quarts de finale',
                'Round of 16': 'Huitièmes de finale', 'Round of 32': 'Seizièmes de finale', 'Round of 64': '1er tour (64)',
                'Round of 128': '1er tour (128)', 'Qualifications': 'Qualifications', 'Qualification Final': 'Qualifications, dernier tour',
                'Qualification Round 1': 'Qualifications, 1er tour', 'Qualification Round 2': 'Qualifications, 2e tour',
                'Qualification Round 3': 'Qualifications, 3e tour', '': 'Autres matchs'},
         'en': {'Final': 'Final', 'Semifinals': 'Semi-finals', 'Quarterfinals': 'Quarter-finals', 'Round of 16': 'Round of 16',
                'Round of 32': 'Round of 32', 'Round of 64': 'Round of 64', 'Round of 128': 'Round of 128',
                'Qualifications': 'Qualifying', 'Qualification Final': 'Qualifying, final round',
                'Qualification Round 1': 'Qualifying, round 1', 'Qualification Round 2': 'Qualifying, round 2',
                'Qualification Round 3': 'Qualifying, round 3', '': 'Other matches'}}
TOURS_COURTS = {'fr': {'Final': 'finale', 'Semifinals': 'demie', 'Quarterfinals': 'quart', 'Round of 16': '8e', 'Round of 32': '16e',
                       'Round of 64': '32e', 'Round of 128': '64e'},
                'en': {'Final': 'F', 'Semifinals': 'SF', 'Quarterfinals': 'QF', 'Round of 16': 'R16', 'Round of 32': 'R32',
                       'Round of 64': 'R64', 'Round of 128': 'R128'}}
TI = {
    'fr': {'note': 'Résultats seulement : l’algo ne publie aucun pronostic ITF.',
           'menu': 'Résultats ITF', 'hommes': 'ITF hommes', 'femmes': 'ITF femmes', 'salle': 'salle',
           'bat': 'bat', 'ab': 'ab.', 'forfait': 'forfait', 'en_cours': 'en cours', 'vs': '{h} – {a}',
           'heures': 'Heures de Paris.', 'maj': 'Programme relevé le {d} à {h} (heure de Paris).',
           't_titre': 'ITF {n} {y} : résultats, scores et programme | Game Set Algo',
           't_desc': 'ITF {n} {y} ({c}, {s}) : les résultats tour par tour avec les scores{v} et le programme des matchs à venir. Résultats seulement, aucun pronostic.',
           't_desc_v': ', le titre pour {g}',
           't_h1': 'ITF {n} {y}', 't_sub': '{c} · {s} · du {d1} au {d2}', 't_sub1': '{c} · {s} · {d1}',
           't_vainqueur': 'Titre : {g}', 't_finale': 'finale gagnée contre {p}, {sc}',
           't_programme': 'Programme', 't_resultats': 'Résultats', 't_vide': 'Aucun match connu pour ce tournoi.',
           't_n': '{n} matchs joués', 't_n1': '1 match joué', 't_av': '{n} à venir',
           'j_titre': 'Résultats ITF du {d} : scores hommes et femmes | Game Set Algo',
           'j_titre_v': 'Programme ITF du {d} : matchs hommes et femmes | Game Set Algo',
           'j_desc': 'Tous les matchs ITF du {d}, hommes et femmes, tournoi par tournoi : {r} résultats avec les scores, {v} matchs au programme. Résultats seulement, aucun pronostic.',
           'j_h1': 'Résultats ITF du {d}', 'j_h1_v': 'Programme ITF du {d}',
           'j_sub': '{r} résultats · {v} matchs au programme · {t} tournois',
           'j_vide': 'Aucun match ITF connu pour ce jour.', 'j_autres': 'Autres jours', 'j_veille': '← {d}', 'j_lendemain': '{d} →',
           'd_titre': 'Résultats ITF du jour : scores et matchs à venir | Game Set Algo',
           'd_desc': "Les résultats ITF d'aujourd'hui et d'hier, hommes et femmes, tournoi par tournoi, avec les scores, et le programme du jour. Résultats seulement, aucun pronostic.",
           'd_h1': 'Résultats ITF du jour', 'd_sub': "Les matchs ITF d'aujourd'hui, puis ceux d'hier. Scores seulement, jamais de pronostic ITF.",
           'd_retard': "Les résultats du jour arrivent au fil des relevés (toutes les deux heures environ) ; ceux des jours passés sont complétés deux fois par jour.",
           'l_titre': 'Tournois ITF de la semaine : résultats et calendrier | Game Set Algo',
           'l_desc': 'Les tournois ITF de la semaine, hommes et femmes : résultats tour par tour, scores, programme des prochains jours, et les tournois des semaines précédentes.',
           'l_h1': 'ITF : résultats et calendrier', 'l_sub': 'Chaque tournoi ITF, hommes et femmes : son programme et ses résultats, tour par tour.',
           'l_semaine': 'Cette semaine', 'l_sem_du': 'Semaine du {d}', 'l_vide': 'Aucun tournoi ITF connu ces dernières semaines.',
           'l_jours': 'Jour par jour', 'l_du_jour': 'Résultats ITF du jour →', 'l_tous': 'Tous les tournois ITF →',
           'l_res': 'Tous les résultats tennis (ATP, WTA, Challenger) →', 'l_titre_v': 'titre : {g}', 'l_encours': 'en cours',
           'l_avenir': 'débute le {d}',
           'jt_titre': 'Ses tournois ITF récents', 'jt_tout': 'Tous les tournois ITF →',
           'cta_txt': "L'algo analyse chaque jour les matchs ATP, WTA et Challenger — pas l'ITF."},
    'en': {'note': 'Results only: the algo publishes no ITF predictions.',
           'menu': 'ITF results', 'hommes': 'ITF men', 'femmes': 'ITF women', 'salle': 'indoor',
           'bat': 'def.', 'ab': 'ret.', 'forfait': 'walkover', 'en_cours': 'in progress', 'vs': '{h} vs {a}',
           'heures': 'Times in UTC.', 'maj': 'Schedule read on {d} at {h} UTC.',
           't_titre': 'ITF {n} {y}: results, scores and schedule | Game Set Algo',
           't_desc': 'ITF {n} {y} ({c}, {s}): round-by-round results with scores{v} and the schedule of upcoming matches. Results only, no predictions.',
           't_desc_v': ', the title for {g}',
           't_h1': 'ITF {n} {y}', 't_sub': '{c} · {s} · {d1} to {d2}', 't_sub1': '{c} · {s} · {d1}',
           't_vainqueur': 'Title: {g}', 't_finale': 'won the final against {p}, {sc}',
           't_programme': 'Schedule', 't_resultats': 'Results', 't_vide': 'No known match for this event.',
           't_n': '{n} matches played', 't_n1': '1 match played', 't_av': '{n} upcoming',
           'j_titre': 'ITF results for {d}: men’s and women’s scores | Game Set Algo',
           'j_titre_v': 'ITF schedule for {d}: men’s and women’s matches | Game Set Algo',
           'j_desc': 'Every ITF match on {d}, men and women, event by event: {r} results with scores, {v} scheduled matches. Results only, no predictions.',
           'j_h1': 'ITF results for {d}', 'j_h1_v': 'ITF schedule for {d}',
           'j_sub': '{r} results · {v} scheduled matches · {t} events',
           'j_vide': 'No known ITF match for this day.', 'j_autres': 'Other days', 'j_veille': '← {d}', 'j_lendemain': '{d} →',
           'd_titre': 'Today’s ITF results: scores and upcoming matches | Game Set Algo',
           'd_desc': 'Today’s and yesterday’s ITF results, men and women, event by event, with scores, and today’s schedule. Results only, no predictions.',
           'd_h1': 'Today’s ITF results', 'd_sub': 'Today’s ITF matches, then yesterday’s. Scores only, never an ITF prediction.',
           'd_retard': 'Today’s results come in with each reading (about every two hours); those of the previous days are completed twice a day.',
           'l_titre': 'ITF events this week: results and schedule | Game Set Algo',
           'l_desc': 'This week’s ITF events, men and women: round-by-round results, scores, the schedule of the next days, and the events of the previous weeks.',
           'l_h1': 'ITF: results and schedule', 'l_sub': 'Every ITF event, men and women: its schedule and its results, round by round.',
           'l_semaine': 'This week', 'l_sem_du': 'Week of {d}', 'l_vide': 'No known ITF event in the last weeks.',
           'l_jours': 'Day by day', 'l_du_jour': 'Today’s ITF results →', 'l_tous': 'All ITF events →',
           'l_res': 'All tennis results (ATP, WTA, Challenger) →', 'l_titre_v': 'title: {g}', 'l_encours': 'in progress',
           'l_avenir': 'starts {d}',
           'jt_titre': 'Recent ITF events', 'jt_tout': 'All ITF events →',
           'cta_txt': 'Every day the algo analyses the ATP, WTA and Challenger matches — not ITF.'}}


def nom_court(n):
    """« ITF M15 Yanagawa City Men » → « M15 Yanagawa City » (comme le bloc ITF des pages joueurs, paquet 745)."""
    n = str(n or '').strip()
    n = n[4:] if n.upper().startswith('ITF ') else n
    for fin in (' Men', ' Women'):
        n = n[:-len(fin)] if n.endswith(fin) else n
    return n.strip()


def _sets(r):
    h, a = (r.get('score_home') or {}).get('sets') or [], (r.get('score_away') or {}).get('sets') or []
    return [(x, y) for x, y in zip(h, a) if x is not None and y is not None]


def normaliser(r, cle, maintenant=None, programme_frais=True):
    """Une fiche (resultats_itf/ ou itf_a_venir.json) → match des pages ITF, ou None (double, annulé, illisible, périmé).
    etat : 'fini' (vainqueur connu), 'a_venir', 'en_cours'. Le score est écrit du côté du vainqueur."""
    h, a = (r.get('home') or {}).get('nom'), (r.get('away') or {}).get('nom')
    jour = str(r.get('jour') or '')[:10]
    cat = r.get('categorie')
    if not h or not a or len(jour) != 10 or cat not in ('ITF Men', 'ITF Women') or not r.get('id') or not r.get('tournoi'):
        return None
    if '/' in h + a:                                             # jamais de double
        return None
    kh, ka = cle(h), cle(a)
    if not kh or not ka or kh == ka:
        return None
    st = r.get('statut') or {}
    typ, txt = str(st.get('type') or '').lower(), str(st.get('texte') or '').lower()
    g = r.get('vainqueur')
    m = {'id': r['id'], 'jour': jour, 'debut': r.get('debut') if isinstance(r.get('debut'), (int, float)) else None,
         'cat': cat, 'fem': cat == 'ITF Women', 'tournoi': str(r['tournoi']), 'tn': nom_court(r['tournoi']),
         'tour': str(r.get('tour') or ''), 'surface': r.get('surface'), 'h': h, 'a': a, 'kh': kh, 'ka': ka,
         'g': None, 'score': '', 'forfait': False, 'ab': False}
    if typ in ('finished', '') and g in (1, 2):
        m['etat'], m['g'] = 'fini', g
        m['forfait'] = 'walkover' in txt
        m['ab'] = not m['forfait'] and txt not in ('ended', 'finished', '')
        if not m['forfait']:
            m['score'] = ' '.join(f'{x}-{y}' if g == 1 else f'{y}-{x}' for x, y in _sets(r))
        return m
    if typ not in ('notstarted', 'inprogress') or not programme_frais or m['debut'] is None:
        return None                                              # annulé, reporté, interrompu, ou programme trop ancien
    if maintenant is not None and m['debut'] < maintenant.timestamp() - EN_COURS_H * 3600:
        return None                                              # « à venir » d'il y a plus de 6 h : fiche jamais mise à jour
    m['etat'] = 'a_venir' if typ == 'notstarted' else 'en_cours'
    return m


class Itf:
    """Tout ce que les pages ITF montrent : matchs, éditions (un tournoi, une semaine), jours, liens."""

    def __init__(self, matchs=(), jour=None, maj=None, slug=None):
        self.jour = jour or dt.datetime.now(dt.timezone.utc).date()
        self.maj = maj
        self.matchs = sorted(matchs, key=lambda m: (m['jour'], m['debut'] or 0, m['id']))
        self.editions, self.edition_de, self.lien = {}, {}, {}
        self.par_jour = collections.defaultdict(list)
        self.par_joueur = collections.defaultdict(list)
        slug = slug or (lambda s: str(s).lower().replace(' ', '-'))
        par_nom = collections.defaultdict(list)
        for m in self.matchs:
            par_nom[(m['cat'], m['tournoi'])].append(m)
        groupes = []
        for (cat, nom), ms in par_nom.items():
            cour = [ms[0]]
            for m in ms[1:]:
                if (dt.date.fromisoformat(m['jour']) - dt.date.fromisoformat(cour[-1]['jour'])).days > ECART_EDITION_J:
                    groupes.append(cour)
                    cour = [m]
                else:
                    cour.append(m)
            groupes.append(cour)
        limite = (self.jour - dt.timedelta(days=JOURS_PAGES)).isoformat()
        groupes = [g for g in groupes if g[-1]['jour'] >= limite and slug(g[0]['tn'])]
        nb = collections.Counter((slug(g[0]['tn']), g[0]['jour'][:4]) for g in groupes)
        for g in sorted(groupes, key=lambda g: (g[0]['jour'], g[0]['tournoi'])):
            base, an = slug(g[0]['tn']), g[0]['jour'][:4]
            s = f'{base}-{an}' if nb[(base, an)] == 1 else f"{base}-{g[0]['jour']}"
            if s in self.editions:
                continue
            surf = collections.Counter(str(m['surface']) for m in g if m.get('surface')).most_common(1)
            finale = next((m for m in g if m['tour'] == 'Final' and m['etat'] == 'fini'), None)
            self.editions[s] = {'slug': s, 'nom': g[0]['tn'], 'cat': g[0]['cat'], 'fem': g[0]['fem'], 'annee': an, 'matchs': g,
                                'debut': g[0]['jour'], 'fin': g[-1]['jour'], 'surface': surf[0][0] if surf else None,
                                'finale': finale, 'n_finis': sum(1 for m in g if m['etat'] == 'fini'),
                                'n_venir': sum(1 for m in g if m['etat'] != 'fini')}
            for m in g:
                self.edition_de[m['id']] = s
                self.lien[(m['tn'], m['jour'])] = s
                for k in (m['kh'], m['ka']):
                    if not self.par_joueur[k] or self.par_joueur[k][-1] != s:
                        self.par_joueur[k].append(s)
        for m in self.matchs:
            if m['id'] in self.edition_de:
                self.par_jour[m['jour']].append(m)

    def jours_pages(self):
        """Les jours qui ont une page : des JOURS_AVANT derniers jours aux JOURS_APRES prochains."""
        return [(self.jour + dt.timedelta(days=k)).isoformat() for k in range(-JOURS_AVANT, JOURS_APRES + 1)]


def lire(racine, cle, slug, aujourdhui=None, maintenant=None):
    """Les résultats ITF récents (resultats_itf/, resultats_itf_femmes/) et le programme (itf_a_venir.json) → Itf.
    Un match déjà dans les résultats n'est jamais repris du programme (même identifiant TennisApi)."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    auj = aujourdhui or maintenant.date()
    debut = auj - dt.timedelta(days=JOURS_PAGES + ECART_EDITION_J + 3)     # les éditions entières, pas des morceaux
    fin = (auj + dt.timedelta(days=JOURS_APRES)).isoformat()
    vus, out = set(), []
    for dos in DOSSIERS:
        for f in sorted(glob.glob(os.path.join(racine, dos, '20??-??.jsonl.gz'))):
            if os.path.basename(f)[:7] < debut.isoformat()[:7]:
                continue
            try:
                with gzip.open(f, 'rt', encoding='utf-8') as fh:
                    lignes = [l for l in fh if l.strip()]
            except OSError:
                continue
            for l in lignes:
                try:
                    r = json.loads(l)
                except ValueError:
                    continue
                if r.get('id') in vus or str(r.get('jour') or '') < debut.isoformat() or str(r.get('jour') or '') > fin:
                    continue
                m = normaliser(r, cle)
                if m and m['etat'] == 'fini':
                    vus.add(m['id'])
                    out.append(m)
    maj = None
    try:
        with open(os.path.join(racine, FICHIER_A_VENIR), encoding='utf-8') as f:
            doc = json.load(f)
        maj = dt.datetime.fromisoformat(str(doc.get('maj')).replace('Z', '+00:00'))
        maj = maj if maj.tzinfo else maj.replace(tzinfo=dt.timezone.utc)
        programme = [r for r in doc.get('matchs') or [] if isinstance(r, dict)]
    except (OSError, ValueError, TypeError, AttributeError):
        maj, programme = None, []
    frais = maj is not None and (maintenant - maj).total_seconds() < PERIME_H * 3600
    for r in programme:
        if r.get('id') in vus or not debut.isoformat() <= str(r.get('jour') or '') <= fin:
            continue
        m = normaliser(r, cle, maintenant, frais)                # un programme ancien ne garde que ses matchs terminés
        if m:
            vus.add(m['id'])
            out.append(m)
    return Itf(out, auj, maj, slug)


# ------------------------------------------------------------------ rendu
def _surface(P, brut, L):
    s = P.PSA.surface_site(brut)
    if not s:
        return ''
    t = P.T[L]['surfaces'].get(s, s)
    return f"{t} ({TI[L]['salle']})" if 'indoor' in str(brut).lower() else t


def _heure(P, m, L):
    """« 14:30 » : heure de Paris en français, UTC en anglais (comme les autres pages)."""
    if m.get('debut') is None:
        return ''
    d = dt.datetime.fromtimestamp(int(m['debut']), dt.timezone.utc)
    return f"{(d.astimezone(P._PARIS) if L == 'fr' else d):%H:%M}"


def _lien_j(P, S, k, nom, L, gras=False):
    sl = (getattr(S, 'slug_k', None) or {}).get(k)
    x = f'<a href="{P.pre(L)}/joueur/{sl}"{"" if gras else P.LEGER}>{P.e(nom)}</a>' if sl else P.e(nom)
    return f'<b>{x}</b>' if gras and not sl else x


def _li(P, S, m, L, avec_tour=False, avec_heure=True):
    """Une ligne : « ✓ Vainqueur bat Perdant · 6-4 6-3 » ou « 14:30 · A – B » (jamais de %)."""
    X = TI[L]
    tour = f'<small>{P.e(TOURS[L].get(m["tour"], m["tour"]))}</small>' if avec_tour and m['tour'] else ''
    if m['etat'] == 'fini':
        g = m['g']
        gn, gk, pn, pk = (m['h'], m['kh'], m['a'], m['ka']) if g == 1 else (m['a'], m['ka'], m['h'], m['kh'])
        sc = X['forfait'] if m['forfait'] else (m['score'] + (' ' + X['ab'] if m['ab'] else '')).strip()
        return (f'<li><span>✓ {_lien_j(P, S, gk, gn, L, True)} {P.e(X["bat"])} {_lien_j(P, S, pk, pn, L)}</span>'
                f'<span class="sc">{P.e(sc)}</span>{tour}</li>')
    quand = X['en_cours'] if m['etat'] == 'en_cours' else (_heure(P, m, L) if avec_heure else '')
    duo = P.e(X['vs']).format(h=_lien_j(P, S, m['kh'], m['h'], L, True), a=_lien_j(P, S, m['ka'], m['a'], L, True))
    return f'<li><span>{duo}</span><span class="sc">{P.e(quand)}</span>{tour}</li>'


def _rang_tour(t):
    return ORDRE_TOURS.index(t) if t in ORDRE_TOURS else len(ORDRE_TOURS)


def _cat(ed_ou_m, L):
    return TI[L]['femmes'] if ed_ou_m['fem'] else TI[L]['hommes']


def _note(P, L):
    return f'<div class="panel"><p style="margin:0"><b>{P.e(TI[L]["note"])}</b></p></div>'


def _maj(P, D, L):
    if not D.maj:
        return ''
    d = D.maj.astimezone(P._PARIS) if L == 'fr' else D.maj
    return f'<p class="sub">{P.e(TI[L]["maj"].format(d=P.date_txt(d.date().isoformat(), L), h=f"{d:%H:%M}"))}</p>'


def _pied(P, L, liste=True):
    X = TI[L]
    p = P.pre(L)
    liens = ([f'<a href="{p}/itf">{P.e(X["l_tous"])}</a>'] if liste else []) + [
        f'<a href="{p}/resultats-itf">{P.e(X["l_du_jour"])}</a>', f'<a href="{p}/resultats-tennis">{P.e(X["l_res"])}</a>']
    return (f'<div class="panel"><p>{P.e(X["cta_txt"])}</p><a class="cta" href="{"/" if L == "fr" else "/?lang=en"}">'
            f'{P.e(P.T[L]["cta"])}</a>{P.bouton_partage(L)}</div><p>{" · ".join(liens)}</p>')


def page_tournoi(P, D, s, S, L):
    """Une édition : le programme à venir (heure, tour, joueurs), puis les résultats tour par tour (finale d'abord)."""
    X, ed = TI[L], D.editions[s]
    ms = ed['matchs']
    nom, an = ed['nom'], ed['annee']
    surf = _surface(P, ed['surface'], L) or '—'
    d1, d2 = P.date_txt(ed['debut'], L), P.date_txt(ed['fin'], L)
    sub = (X['t_sub'] if ed['debut'] != ed['fin'] else X['t_sub1']).format(c=_cat(ed, L), s=surf, d1=d1, d2=d2)
    fin = ed['finale']
    titre_bloc = ''
    gagnant = None
    if fin:
        gagnant, perdant = (fin['h'], fin['a']) if fin['g'] == 1 else (fin['a'], fin['h'])
        gk = fin['kh'] if fin['g'] == 1 else fin['ka']
        sc = X['forfait'] if fin['forfait'] else (fin['score'] + (' ' + X['ab'] if fin['ab'] else '')).strip()
        titre_bloc = (f'<div class="panel"><p style="margin:0">🏆 <b>{P.e(X["t_vainqueur"]).format(g=_lien_j(P, S, gk, gagnant, L, True))}</b>'
                      f' <small>{P.e(X["t_finale"].format(p=perdant, sc=sc))}</small></p></div>')
    venir = sorted((m for m in ms if m['etat'] != 'fini'), key=lambda m: (m['debut'] or 0, m['id']))
    bloc_v = ''
    if venir:
        par_jour = collections.OrderedDict()
        for m in venir:
            par_jour.setdefault(m['jour'], []).append(m)
        bloc_v = f'<h2>{P.e(X["t_programme"])}</h2><p class="sub">{P.e(X["heures"])}</p>' + ''.join(
            f'<div class="panel"><p class="fj-t"><a href="{P.pre(L)}/itf/jour/{j}">{P.e(P.date_txt(j, L))}</a></p>'
            f'<ul class="ff-l">{"".join(_li(P, S, m, L, avec_tour=True) for m in x)}</ul></div>' if j in D.jours_pages() else
            f'<div class="panel"><p class="fj-t">{P.e(P.date_txt(j, L))}</p><ul class="ff-l">{"".join(_li(P, S, m, L, avec_tour=True) for m in x)}</ul></div>'
            for j, x in par_jour.items())
    finis = [m for m in ms if m['etat'] == 'fini']
    bloc_r = ''
    if finis:
        par_tour = collections.defaultdict(list)
        for m in finis:
            par_tour[m['tour']].append(m)
        bloc_r = f'<h2>{P.e(X["t_resultats"])}</h2>' + ''.join(
            f'<div class="panel"><p class="fj-t">{P.e(TOURS[L].get(t, t) or TOURS[L][""])} <span>({len(par_tour[t])})</span></p>'
            f'<ul class="ff-l">{"".join(_li(P, S, m, L) for m in sorted(par_tour[t], key=lambda m: (m["jour"], m["debut"] or 0, m["id"]), reverse=True))}</ul></div>'
            for t in sorted(par_tour, key=lambda t: (_rang_tour(t), t)))
    if not venir and not finis:
        bloc_r = f'<div class="panel"><p>{P.e(X["t_vide"])}</p></div>'
    n = (X['t_n1'] if ed['n_finis'] == 1 else X['t_n'].format(n=ed['n_finis'])) + (' · ' + X['t_av'].format(n=ed['n_venir']) if ed['n_venir'] else '')
    corps = (f'<div class="fj-id"><p class="fj-k">{P.e("🎾 " + _cat(ed, L))}</p><h1>{P.e(X["t_h1"].format(n=nom, y=an))}</h1>'
             f'<p style="margin:0;position:relative">{P.e(sub)} · {P.e(n)}</p></div>{_note(P, L)}{titre_bloc}{bloc_v}{_maj(P, D, L) if venir else ""}{bloc_r}{_pied(P, L)}')
    titre = X['t_titre'].format(n=nom, y=an)
    desc = X['t_desc'].format(n=nom, y=an, c=_cat(ed, L), s=surf, v=X['t_desc_v'].format(g=gagnant) if gagnant else '')
    ld = {'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': f'ITF {nom} {an}', 'sport': 'Tennis',
          'startDate': ed['debut'], 'endDate': ed['fin'], 'url': f"{P.SITE}{P.pre(L)}/itf/tournoi/{s}",
          'location': {'@type': 'Place', 'name': nom}}
    fil = P._fil(L, [(X['l_h1'], '/itf'), (f'ITF {nom} {an}', f'/itf/tournoi/{s}')])
    return P.page(L, titre, desc, f'/itf/tournoi/{s}', corps, [ld, fil], famille='itf_tournoi')   # 1065 : R3, hors de Google


def _bloc_jour(P, D, j, S, L):
    """Les matchs d'un jour, hommes puis femmes, tournoi par tournoi (lien vers la page du tournoi)."""
    X = TI[L]
    ms = D.par_jour.get(j) or []
    out = ''
    for fem in (False, True):
        par = collections.defaultdict(list)
        for m in ms:
            if m['fem'] == fem:
                par[D.edition_de[m['id']]].append(m)
        if not par:
            continue
        blocs = ''
        for s in sorted(par, key=lambda s: D.editions[s]['nom']):
            ed = D.editions[s]
            x = sorted(par[s], key=lambda m: (m['etat'] != 'fini', _rang_tour(m['tour']) if m['etat'] == 'fini' else 0, m['debut'] or 0, m['id']))
            surf = _surface(P, ed['surface'], L)
            blocs += (f'<p style="margin:12px 0 2px"><a href="{P.pre(L)}/itf/tournoi/{s}">{P.e(ed["nom"])}</a>'
                      f'<small>{" · " + P.e(surf) if surf else ""} ({len(x)})</small></p>'
                      f'<ul class="ff-l">{"".join(_li(P, S, m, L, avec_tour=True) for m in x)}</ul>')
        out += f'<div class="panel"><p class="fj-t">{P.e(X["femmes"] if fem else X["hommes"])}</p>{blocs}</div>'
    return out or f'<div class="panel"><p>{P.e(X["j_vide"])}</p></div>'


def _compte_jour(D, j):
    ms = D.par_jour.get(j) or []
    r = sum(1 for m in ms if m['etat'] == 'fini')
    return r, len(ms) - r, len({D.edition_de[m['id']] for m in ms})


def _nav_jours(P, D, L, courant=None):
    X = TI[L]
    li = ' · '.join(f'<b>{P.e(P.date_courte(j, L))}</b>' if j == courant else
                    f'<a href="{P.pre(L)}/itf/jour/{j}"{P.LEGER}>{P.e(P.date_courte(j, L))}</a>' for j in reversed(D.jours_pages()))
    return f'<h2>{P.e(X["j_autres"] if courant else X["l_jours"])}</h2><p>{li}</p>'


def page_jour(P, D, j, S, L):
    X = TI[L]
    r, v, t = _compte_jour(D, j)
    futur = j > D.jour.isoformat() or (r == 0 and v > 0)
    d = P.date_txt(j, L)
    jours = D.jours_pages()
    i = jours.index(j)
    cote = lambda k, cle: f'<a href="{P.pre(L)}/itf/jour/{jours[k]}">{P.e(X[cle].format(d=P.date_courte(jours[k], L)))}</a>' if 0 <= k < len(jours) else ''  # noqa: E731
    nav = ' · '.join(x for x in (cote(i - 1, 'j_veille'), cote(i + 1, 'j_lendemain')) if x)
    corps = (f'<h1>{P.e((X["j_h1_v"] if futur else X["j_h1"]).format(d=d))}</h1><p class="sub">{P.e(X["j_sub"].format(r=r, v=v, t=t))}'
             f'{" · " + P.e(X["heures"]) if v else ""}</p><p>{nav}</p>{_note(P, L)}{_bloc_jour(P, D, j, S, L)}'
             f'{_maj(P, D, L) if v else ""}{_nav_jours(P, D, L, j)}{_pied(P, L)}')
    fil = P._fil(L, [(X['l_h1'], '/itf'), ((X['j_h1_v'] if futur else X['j_h1']).format(d=d), f'/itf/jour/{j}')])
    return P.page(L, (X['j_titre_v'] if futur else X['j_titre']).format(d=d), X['j_desc'].format(d=d, r=r, v=v),
                  f'/itf/jour/{j}', corps, fil, og='website', indexer=bool(r or v), famille='itf_jour')   # 1065 : R3, hors de Google


def page_du_jour(P, D, S, L):
    """/resultats-itf : aujourd'hui (résultats déjà relevés et programme), puis la veille."""
    X = TI[L]
    auj, hier = D.jour.isoformat(), (D.jour - dt.timedelta(days=1)).isoformat()
    corps = f'<h1>{P.e(X["d_h1"])}</h1><p class="sub">{P.e(X["d_sub"])} {P.e(X["heures"])}</p>{_note(P, L)}'
    for j in (auj, hier):
        r, v, t = _compte_jour(D, j)
        corps += (f'<h2><a href="{P.pre(L)}/itf/jour/{j}">{P.e(P.date_txt(j, L))}</a></h2>'
                  f'<p class="sub">{P.e(X["j_sub"].format(r=r, v=v, t=t))}</p>{_bloc_jour(P, D, j, S, L)}')
    corps += f'{_maj(P, D, L)}<p class="sub">{P.e(X["d_retard"])}</p>{_nav_jours(P, D, L)}{_pied(P, L)}'
    return P.page(L, X['d_titre'], X['d_desc'], '/resultats-itf', corps, None, og='website', famille='itf_resultats')   # 1065 : gardée


def _li_edition(P, D, s, L):
    X, ed = TI[L], D.editions[s]
    surf = _surface(P, ed['surface'], L)
    auj = D.jour.isoformat()
    if ed['finale']:
        f = ed['finale']
        etat = X['l_titre_v'].format(g=f['h'] if f['g'] == 1 else f['a'])
    elif ed['debut'] > auj:
        etat = X['l_avenir'].format(d=P.date_courte(ed['debut'], L))
    elif ed['fin'] >= (D.jour - dt.timedelta(days=1)).isoformat():
        etat = X['l_encours']
    else:
        etat = X['t_n'].format(n=ed['n_finis'])
    return (f'<li><a href="{P.pre(L)}/itf/tournoi/{s}">{P.e(ed["nom"])}</a> '
            f'<small>{P.e(" · ".join(x for x in (surf, etat) if x))}</small></li>')


def lundi(jour):
    d = dt.date.fromisoformat(str(jour)[:10])
    return d - dt.timedelta(days=d.weekday())


def semaine_edition(ed):
    """Le lundi de la semaine d'une édition ; des qualifications commencées le samedi ou le dimanche : le lundi suivant."""
    a = dt.date.fromisoformat(ed['debut'])
    seule_finale = ed['fin'] == ed['debut'] and ed['finale'] is not None      # une finale jouée seule un dimanche
    return a + dt.timedelta(days=7 - a.weekday()) if a.weekday() >= 5 and not seule_finale else lundi(ed['debut'])


def page_liste(P, D, S, L):
    """/itf : les tournois de la semaine (en cours et à venir), puis les semaines précédentes."""
    X = TI[L]
    cette = lundi(D.jour.isoformat())
    par = collections.defaultdict(list)
    for s, ed in D.editions.items():
        par[semaine_edition(ed)].append(s)
    corps = (f'<h1>{P.e(X["l_h1"])}</h1><p class="sub">{P.e(X["l_sub"])}</p>{_note(P, L)}'
             f'<p><a href="{P.pre(L)}/resultats-itf"><b>{P.e(X["l_du_jour"])}</b></a></p>')
    if not par:
        corps += f'<div class="panel"><p>{P.e(X["l_vide"])}</p></div>'
    for sem in sorted(par, reverse=True):
        h = X['l_semaine'] if sem == cette else X['l_sem_du'].format(d=P.date_txt(sem.isoformat(), L))
        corps += f'<h2>{P.e(h)}</h2>'
        for fem in (False, True):
            eds = sorted((s for s in par[sem] if D.editions[s]['fem'] == fem), key=lambda s: D.editions[s]['nom'])
            if eds:
                corps += (f'<div class="panel"><p class="fj-t">{P.e(X["femmes"] if fem else X["hommes"])} <span>({len(eds)})</span></p>'
                          f'<ul class="l">{"".join(_li_edition(P, D, s, L) for s in eds)}</ul></div>')
    corps += f'{_nav_jours(P, D, L)}{_pied(P, L, liste=False)}'
    return P.page(L, X['l_titre'], X['l_desc'], '/itf', corps, None, og='website', famille='itf_index')   # 1065 : gardée


def pages(P, D, S, L):
    """→ [(adresse sans préfixe de langue, HTML, dernière modification ou None si hors plan du site)]."""
    auj = D.jour.isoformat()
    out = [('itf', page_liste(P, D, S, L), auj), ('resultats-itf', page_du_jour(P, D, S, L), auj)]
    for j in D.jours_pages():
        vide = not D.par_jour.get(j)
        out.append((f'itf/jour/{j}', page_jour(P, D, j, S, L), None if vide else min(j, auj)))
    for s, ed in D.editions.items():
        out.append((f'itf/tournoi/{s}', page_tournoi(P, D, s, S, L), min(ed['fin'], auj)))
    return out


def bloc_tournois_joueur(P, D, k, L, maxi=6):
    """Sur une page joueur : ses tournois ITF récents qui ont une page (liens), du plus récent au plus ancien."""
    if D is None or not D.par_joueur.get(k):
        return ''
    X = TI[L]
    li = ''.join(f'<a href="{P.pre(L)}/itf/tournoi/{s}">{P.e(D.editions[s]["nom"])} <small>({P.e(P.date_courte(D.editions[s]["fin"], L))})</small></a>'
                 for s in reversed(D.par_joueur[k][-maxi:]))
    return (f'<h2>{P.e(X["jt_titre"])}</h2><div class="fj-face">{li}<a href="{P.pre(L)}/itf">{P.e(X["jt_tout"])}</a></div>'
            f'<p class="sub" style="margin:8px 0 0">{P.e(X["note"])}</p>')
