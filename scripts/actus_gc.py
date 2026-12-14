#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
actus_gc.py — paquet 742 (07/12/2026, Lucas : « publier des actus sur l'Open d'Australie… et des actus avant le début
du tournoi pour créer du trafic »).

Des actualités ÉCRITES À PARTIR DE NOS DONNÉES, jamais reprises d'un média (droits d'auteur ; Google préfère ce qu'on est
seul à publier). Cinq sortes, chacune publiée à sa date, en français et en anglais (/actu/<slug>, /en/actu/<slug>) :
  1. histoire     — trois articles d'avant tournoi tirés de vingt éditions (algo/actus/<t>_histoire.json : archive
                    publique de Jeff Sackmann) : les favoris gagnent-ils ; 5 sets, remontées, marathons ; palmarès ;
  2. préparation  — chaque lundi des deux semaines d'avant : la semaine écoulée sur les circuits ATP et WTA (résultats,
                    vainqueurs trouvés par l'algo, plus grosse surprise, joueurs les plus victorieux) ;
  3. qualifications — chaque jour des qualifications : résultats, vainqueurs trouvés, surprise ;
  4. tirage       — le jour où le tableau simulé sort : le top 3 des chances de titre (le même que la version publique) ;
  5. journal      — chaque jour du tableau final : résultats, vainqueurs trouvés, plus grosse surprise, top 3 des
                    chances de titre et son évolution depuis la veille, les affiches du lendemain (SANS leur %).
Règles : rien de réservé (ni le % d'un match à venir, ni le tableau au-delà du top 3, ni un classement interne de
l'algo), aucune cote, aucun conseil de pari. Les % d'un match TERMINÉ sont ceux, publics, du bilan.

Ce module ne fait que des données (titres, descriptions, « blocs ») : scripts/pages_seo.py les met en page.
Un bloc : ('h2', texte) · ('p', [segments]) · ('ul', [[segments], …]) · ('table', [entêtes], [[cellules], …]) ·
('cta', texte, chemin) ; un segment : texte, ('b', texte) ou ('a', texte, chemin) — chemin sans préfixe de langue.
"""
import collections
import datetime as dt
import json
import os

ACTUS = {
    'open-australie-2027': {
        'histoire': 'ao', 'tableau': 'ao-2027', 'arena': True,
        'dates_histoire': ('2026-12-07', '2026-12-14', '2026-12-21', '2026-12-28'),   # 848 : + dates et horaires
        'preparation': ('2027-01-04', '2027-01-11'),
        'nom_court': {'fr': "l'Open d'Australie", 'en': 'the Australian Open'},
        'ville': 'Melbourne',
    },
}
TOURS_TXT = {
    'fr': {'R128': '1er tour', 'R64': '2e tour', 'R32': '3e tour', 'R16': '8es de finale', 'QF': 'quarts de finale', 'SF': 'demi-finales', 'F': 'finale'},
    'en': {'R128': 'first round', 'R64': 'second round', 'R32': 'third round', 'R16': 'fourth round', 'QF': 'quarter-finals',
           'SF': 'semi-finals', 'F': 'final'},
}
MIN_MATCHS_JOUR = 3
MIN_MATCHS_SEMAINE = 8
SEUIL_SURPRISE = 0.6


def _j(chemin):
    try:
        with open(chemin, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def lire(racine):
    """Les données des actus : l'histoire de chaque tournoi et le journal du tableau simulé (top 3 du jour)."""
    h = {}
    for cfg in ACTUS.values():
        x = _j(os.path.join(racine, 'algo', 'actus', f"{cfg['histoire']}_histoire.json"))
        if x:
            h[cfg['histoire']] = x
    return {'histoire': h, 'journal': _j(os.path.join(racine, 'algo', 'tableau_journal.json')) or {}}


def _mn(m):
    """Une durée en minutes → « 5 h 53 » / « 5h53m »."""
    return m // 60, m % 60


def _gagnant(m):
    return m['home'] if m['reel']['gagnant'] == 'home' else m['away']


def _perdant(m):
    return m['away'] if m['reel']['gagnant'] == 'home' else m['home']


def _jour(m):
    return str(m.get('debut') or '')[:10]


def _jour_gc(g, m):
    """996 : le jour du match à l'heure du tournoi (g['utc_h'], Melbourne : UTC+11) — une journée de Melbourne commence
    à 23 h ou 0 h UTC ; par jour UTC, le début des qualifications tombait la veille. Sans décalage : le jour UTC."""
    d = str(m.get('debut') or '')
    h = g.get('utc_h')
    if h:
        try:
            return (dt.datetime.fromisoformat(d[:16]) + dt.timedelta(hours=h)).date().isoformat()
        except ValueError:
            pass
    return d[:10]


def _bilan(ms, p_de):
    """(vainqueurs trouvés, matchs jugés, plus grosse surprise (match, p du favori) ou None)."""
    k = n = 0
    pire = None
    for m in ms:
        p = p_de(m)
        if p is None or (m.get('reel') or {}).get('interrompu') or p == 0.5:
            continue
        n += 1
        fav_home = p > 0.5
        ok = fav_home == (m['reel']['gagnant'] == 'home')
        k += ok
        pf = max(p, 1 - p)
        if not ok and pf >= SEUIL_SURPRISE and (pire is None or pf > pire[1]):
            pire = (m, pf)
    return k, n, pire


def _lien_j(n, slugs):
    return ('a', n, f'/joueur/{slugs[n]}') if slugs and n in slugs else n


def _fav(m, p_de):
    p = p_de(m)
    return (m['home'], p) if p > 0.5 else (m['away'], 1 - p)


# ----------------------------------------------------------------------------------------------------- 1. histoire
def actus_histoire(g, cfg, H, jour):
    """Trois articles, chacun à sa date ; [] tant que l'histoire n'est pas calculée."""
    if not H:
        return []
    A, W = H['circuits'].get('ATP') or {}, H['circuits'].get('WTA') or {}
    nom, an = g['nom'], g['debut'][:4]
    n_ed = A.get('editions') or W.get('editions') or 20
    de = H.get('de', 2007)
    out = []
    source = {'fr': f"Source : archive publique de Jeff Sackmann (tableaux finals {de}-{H.get('a')}), chiffres calculés par Game Set Algo.",
              'en': f"Source: Jeff Sackmann's public archive (main draws {de}-{H.get('a')}), figures computed by Game Set Algo."}

    def tour_txt(L, t):
        return TOURS_TXT[L].get(t, t)

    # --- 1a. les favoris gagnent-ils ?
    def a1(L):
        fr = L == 'fr'
        fa, fw = A.get('favori_gagne') or {}, W.get('favori_gagne') or {}
        rows = [[tour_txt(L, t), H_pc(fa.get(t, {}).get('pct'), L), H_pc(fw.get(t, {}).get('pct'), L)] for t in ('R128', 'R64', 'R32', 'R16', 'QF', 'SF', 'F')]
        tv_a, tv_w = A.get('tetes_des_vainqueurs') or {}, W.get('tetes_des_vainqueurs') or {}
        pb_a, pb_w = A.get('plus_basse_tete_titree') or {}, W.get('plus_basse_tete_titree') or {}
        qa, qw = A.get('qualifie_le_plus_loin') or {}, W.get('qualifie_le_plus_loin') or {}
        nc_w = W.get('vainqueurs_non_classes') or []
        b = [('p', [(f"Sur {n_ed} éditions ({de}-{H.get('a')}), le joueur le mieux classé a gagné " if fr else
                     f"Over {n_ed} editions ({de}-{H.get('a')}), the higher-ranked player won "),
                    ('b', H_pc(A.get('favori_gagne_tout'), L)),
                    (f" des {N(A.get('matchs_juges'), L)} matchs du tableau masculin, et la mieux classée " if fr else
                     f" of the {N(A.get('matchs_juges'), L)} men's main-draw matches, and the higher-ranked woman "),
                    ('b', H_pc(W.get('favori_gagne_tout'), L)),
                    (f" des {N(W.get('matchs_juges'), L)} matchs du tableau féminin. Les surprises sont donc plus fréquentes chez les femmes : "
                     "le format en deux sets gagnants laisse moins de temps pour revenir." if fr else
                     f" of the {N(W.get('matchs_juges'), L)} women's matches. Upsets are more common in the women's draw: best-of-three "
                     "leaves less time to recover.")]),
             ('h2', 'Le mieux classé gagne, tour par tour' if fr else 'The higher-ranked player wins, round by round'),
             ('table', ['Tour' if fr else 'Round', 'Hommes' if fr else 'Men', 'Femmes' if fr else 'Women'], rows),
             ('h2', 'Qui soulève le trophée ?' if fr else 'Who lifts the trophy?'),
             ('p', [(f"Chez les hommes, {tv_a.get('1', 0)} titres sur {n_ed} sont allés à la tête de série n° 1, et "
                     f"{tv_a.get('1', 0) + tv_a.get('2', 0) + tv_a.get('3-4', 0)} à l'un des quatre premiers. " if fr else
                     f"In the men's draw, {tv_a.get('1', 0)} titles out of {n_ed} went to the top seed, and "
                     f"{tv_a.get('1', 0) + tv_a.get('2', 0) + tv_a.get('3-4', 0)} to one of the top four. "),
                    (f"Chez les femmes, seulement {tv_w.get('1', 0)} pour la n° 1 et "
                     f"{tv_w.get('1', 0) + tv_w.get('2', 0) + tv_w.get('3-4', 0)} pour les quatre premières." if fr else
                     f"In the women's draw, only {tv_w.get('1', 0)} for the top seed and "
                     f"{tv_w.get('1', 0) + tv_w.get('2', 0) + tv_w.get('3-4', 0)} for the top four.")])]
        if pb_a or pb_w:
            seg = []
            if pb_a:
                seg += [(f"La tête de série la plus basse titrée : {pb_a['vainqueur']}, n° {pb_a['tete']} en {pb_a['an']}" if fr else
                         f"Lowest seed to win: {pb_a['vainqueur']}, No. {pb_a['tete']} in {pb_a['an']}")]
            if pb_w:
                seg += [(f" ; chez les femmes, {pb_w['vainqueur']}, n° {pb_w['tete']} en {pb_w['an']}" if fr else
                         f"; in the women's draw, {pb_w['vainqueur']}, No. {pb_w['tete']} in {pb_w['an']}")]
            if nc_w:
                x = nc_w[0]
                seg += [(f", et {x['vainqueur']} a même gagné sans être tête de série en {x['an']}." if fr else
                         f", and {x['vainqueur']} even won unseeded in {x['an']}.")]
            else:
                seg += ['.']
            b.append(('p', seg))
        if qa or qw:
            seg = [('Les qualifiés vont rarement loin. ' if fr else 'Qualifiers rarely go deep. ')]
            if qa:
                seg += [(f"Le meilleur parcours : {qa['nom']}, jusqu'en {tour_txt(L, qa['tour'])} en {qa['an']}" if fr else
                         f"The best run: {qa['nom']}, to the {tour_txt(L, qa['tour'])} in {qa['an']}")]
            if qw:
                seg += [(f" ; chez les femmes, {qw['nom']}, jusqu'en {tour_txt(L, qw['tour'])} en {qw['an']}." if fr else
                         f"; in the women's draw, {qw['nom']}, to the {tour_txt(L, qw['tour'])} in {qw['an']}.")]
            b.append(('p', seg))
        b += [('h2', f"Et en {an} ?" if fr else f"And in {an}?"),
              ('p', [(f"Dès la sortie du tableau, l'algo calcule les chances de chaque joueur d'atteindre chaque tour et de gagner le titre. "
                      "Le top 3 est en accès libre." if fr else
                      "As soon as the draw is out, the algo works out every player's chances of reaching each round and winning "
                      "the title. The top 3 is free to see.")]),
              ('cta', 'Le tableau simulé →' if fr else 'The simulated draw →', f"/grand-chelem/{g['slug']}#tableau"),
              ('note', source[L])]
        return b

    # --- 1b. 5 sets, remontées, marathons
    def a2(L):
        fr = L == 'fr'
        pl_a, pl_w = A.get('plus_long') or {}, W.get('plus_long') or {}
        b = [('p', [(f"À {g.get('ville', 'Melbourne')}, " if fr else f"In {g.get('ville', 'Melbourne')}, "),
                    ('b', H_pc(A.get('manche_decisive_pct'), L)),
                    (" des matchs masculins vont au 5e set, et " if fr else " of men's matches go to a fifth set, and "),
                    ('b', H_pc(W.get('manche_decisive_pct'), L)),
                    (" des matchs féminins au 3e set." if fr else " of women's matches to a third set.")]),
             ('h2', 'Les remontées' if fr else 'Comebacks'),
             ('p', [(f"Revenir de deux sets à zéro reste rare : {A.get('remontees')} fois sur {N(A.get('matchs_complets'), L)} matchs masculins "
                     f"({H_pc(A.get('remontees_pct'), L)}). Chez les femmes, gagner après avoir perdu le premier set arrive bien plus "
                     f"souvent : {W.get('remontees')} fois ({H_pc(W.get('remontees_pct'), L)})." if fr else
                     f"Coming back from two sets down remains rare: {A.get('remontees')} times in {N(A.get('matchs_complets'), L)} men's matches "
                     f"({H_pc(A.get('remontees_pct'), L)}). In the women's draw, winning after losing the first set is far more common: "
                     f"{W.get('remontees')} times ({H_pc(W.get('remontees_pct'), L)}).")]),
             ('h2', 'Les tie-breaks' if fr else 'Tie-breaks'),
             ('p', [(f"Un match masculin sur deux a au moins un tie-break ({H_pc(A.get('matchs_avec_tie_break_pct'), L)}), "
                     f"contre {H_pc(W.get('matchs_avec_tie_break_pct'), L)} chez les femmes." if fr else
                     f"{H_pc(A.get('matchs_avec_tie_break_pct'), L)} of men's matches have at least one tie-break, against "
                     f"{H_pc(W.get('matchs_avec_tie_break_pct'), L)} in the women's draw.")]),
             ('h2', 'Les marathons' if fr else 'Marathons')]
        if A.get('duree_moyenne_min'):
            h, mi = _mn(A['duree_moyenne_min'])
            h2_, mi2 = _mn(W.get('duree_moyenne_min') or 0)
            b.append(('p', [(f"Un match masculin dure en moyenne {h} h {mi:02d}, un match féminin {h2_} h {mi2:02d}." if fr else
                             f"A men's match lasts {h}h{mi:02d} on average, a women's match {h2_}h{mi2:02d}.")]))
        for pl, qui in ((pl_a, 'H'), (pl_w, 'F')):
            if pl:
                h, mi = _mn(pl['minutes'])
                b.append(('p', [(('Le plus long chez les hommes : ' if qui == 'H' else 'Le plus long chez les femmes : ') if fr else
                                 ("Longest men's match: " if qui == 'H' else "Longest women's match: ")),
                                ('b', f"{pl['vainqueur']} – {pl['perdant']}"),
                                (f", {tour_txt(L, pl['tour'])} {pl['an']}, {h} h {mi:02d} ({pl['score']})." if fr else
                                 f", {pl['an']} {tour_txt(L, pl['tour'])}, {h}h{mi:02d} ({pl['score']}).")]))
        if A.get('abandons_par_edition') is not None:
            b.append(('p', [(f"Les abandons : en moyenne {str(A['abandons_par_edition']).replace('.', ',')} par édition chez les hommes "
                             f"et {str(W.get('abandons_par_edition')).replace('.', ',')} chez les femmes." if fr else
                             f"Retirements: on average {A['abandons_par_edition']} per edition in the men's draw "
                             f"and {W.get('abandons_par_edition')} in the women's.")]))
        b += [('p', [("Pour chaque match du tournoi, l'algo simule la rencontre 20 000 fois, point par point : le % de victoire, mais aussi "
                      "la probabilité d'un 5e set ou d'un tie-break." if fr else
                      "For every match of the tournament, the algo simulates the contest 20,000 times, point by point: the win %, "
                      "but also the chance of a fifth set or a tie-break.")]),
              ('cta', 'Les matchs du jour →' if fr else "Today's matches →", '/'),
              ('note', source[L])]
        return b

    # --- 1c. palmarès
    def a3(L):
        fr = L == 'fr'
        b = []
        for C, titre in ((A, 'Hommes' if fr else 'Men'), (W, 'Femmes' if fr else 'Women')):
            ch = C.get('champions') or []
            if not ch:
                continue
            t = C.get('titres') or []
            b.append(('h2', titre))
            if t:
                multi = [f"{n} ({k})" for n, k in t[:4] if k > 1]
                if multi:
                    b.append(('p', [(f"Les plus titrés depuis {de} : " if fr else f"Most titles since {de}: "), ', '.join(multi) + '.']))
            b.append(('table', ['Année' if fr else 'Year', 'Vainqueur (tête de série)' if fr else 'Winner (seed)', 'Finaliste' if fr else 'Runner-up', 'Score'],
                      [[str(c['an']), c['vainqueur'] + (f" ({c['tete']})" if c.get('tete') else ''), c['finaliste'],
                        str(c['score'] or '').replace('-', '\u2011')] for c in ch]))
        tenants = g.get('tenants') or []
        if tenants:
            b.insert(0, ('p', [(f"Les tenants du titre : " if fr else "Defending champions: "),
                               ('b', ' et '.join(x[1] for x in tenants) if fr else ' and '.join(x[1] for x in tenants)), '.']))
        if cfg.get('arena'):
            b += [('h2', 'À toi de jouer' if fr else 'Your turn'),
                  ('p', [("Dans l'Arena, choisis ton champion et ta championne contre l'algo dès le tirage : gratuit." if fr else
                          "In the Arena, pick your men's and women's champions against the algo as soon as the draw is made: free.")]),
                  ('cta', "L'Arena →" if fr else 'The Arena →', '/arena')]
        b.append(('note', source[L]))
        return b

    def a4(L):
        """848 (10/12/2026, Lucas : « préparer la reprise ») : les dates, les horaires en France, le lieu et comment suivre
        le tournoi avec l'algo — ce que les gens cherchent avant le tournoi (« open d'australie 2027 dates / horaires »).
        Tout vient de GRANDS_CHELEMS (vérifié le 29/11/2026 sur le site officiel), rien d'inventé."""
        fr = L == 'fr'
        jf = lambda iso: _d(iso, L)
        h = g.get('heures') or ('1 h', '9 h', '00:00', '08:00')
        veille = (dt.date.fromisoformat(g['debut']) - dt.timedelta(days=1)).isoformat()
        b = [('h2', 'Les dates' if fr else 'The dates'),
             ('ul', [[f"Qualifications : du {jf(g['qualifs'])} au {jf(veille)}" if fr else f"Qualifying: {jf(g['qualifs'])} to {jf(veille)}"],
                     [f"Tableau final : du {jf(g['debut'])} au {jf(g['fin'])}" if fr else f"Main draw: {jf(g['debut'])} to {jf(g['fin'])}"]]
              + ([[f"Finale dames : {jf(g['finale_f'])}" if fr else f"Women's final: {jf(g['finale_f'])}"]] if g.get('finale_f') else [])
              + ([[f"Finale messieurs : {jf(g['finale_h'])}" if fr else f"Men's final: {jf(g['finale_h'])}"]] if g.get('finale_h') else [])),
             ('h2', 'Les horaires en France' if fr else 'Start times in Europe'),
             ('p', [(f"Melbourne a 10 heures d'avance sur Paris en janvier : les premiers matchs commencent vers {h[0]} du matin (heure de Paris), "
                     f"les sessions de soirée vers {h[1]}. La nuit française, c'est la journée à Melbourne." if fr else
                     f"Melbourne is 10 hours ahead of Paris in January: the first matches start around {h[2]} UTC, "
                     f"the night sessions around {h[3]} UTC.")]),
             ('h2', 'Le lieu' if fr else 'The venue'),
             ('p', [(f"{g.get('lieu', 'Melbourne Park')}, à {cfg.get('ville', 'Melbourne')}, sur dur ; le court central est la {g.get('court', 'Rod Laver Arena')}." if fr else
                     f"{g.get('lieu', 'Melbourne Park')}, {cfg.get('ville', 'Melbourne')}, on hard courts; the main court is {g.get('court', 'Rod Laver Arena')}.")])]
        tenants = g.get('tenants') or []
        if tenants:
            b.append(('p', [("Les tenants du titre : " if fr else "Defending champions: "),
                            ('b', ' et '.join(x[1] for x in tenants) if fr else ' and '.join(x[1] for x in tenants)), '.']))
        b += [('h2', "Suivre le tournoi avec l'algo" if fr else 'Follow the tournament with the algo'),
              ('ul', [["Chaque match simulé 20 000 fois, point par point : le % de victoire de chaque match est gratuit avec un compte." if fr else
                       "Every match simulated 20,000 times, point by point: each match's win % is free with an account."],
                      ["Le tableau simulé dès le tirage : les chances de titre (le top 3 pour tous, chaque joueur avec Plus)." if fr else
                       "The draw simulated as soon as it is made: title chances (the top 3 for everyone, every player with Plus)."],
                      ["Chaque jour du tournoi, une actu : les résultats, ce que l'algo avait vu, la plus grosse surprise." if fr else
                       "Every day of the tournament, a news post: results, what the algo saw, the biggest upset."]]),
              ('cta', "La page du tournoi →" if fr else 'The tournament page →', f"/grand-chelem/{g['slug']}")]
        if cfg.get('arena'):
            b += [('p', [("Et dans l'Arena, le concours de l'Open d'Australie : défie l'algo, gratuitement." if fr else
                          "And in the Arena, the Australian Open contest: take on the algo, for free.")]),
                  ('cta', "L'Arena →" if fr else 'The Arena →', '/arena')]
        return b

    defs = [
        (f"{g['slug']}-favoris-histoire", cfg['dates_histoire'][0],
         {'fr': f"{nom['fr']} : les favoris gagnent-ils ? {n_ed} ans de chiffres",
          'en': f"{nom['en']}: do the favourites win? {n_ed} years of numbers"},
         {'fr': f"Le mieux classé gagne {H_pc(A.get('favori_gagne_tout'), 'fr')} des matchs chez les hommes, {H_pc(W.get('favori_gagne_tout'), 'fr')} chez les femmes : "
                f"{n_ed} éditions de l'Open d'Australie en chiffres, tour par tour.",
          'en': f"The higher-ranked player wins {H_pc(A.get('favori_gagne_tout'), 'en')} of men's matches and {H_pc(W.get('favori_gagne_tout'), 'en')} of women's: "
                f"{n_ed} editions of the Australian Open in numbers, round by round."}, a1),
        (f"{g['slug']}-5-sets-remontees-marathons", cfg['dates_histoire'][1],
         {'fr': f"{nom['fr']} : 5 sets, remontées et matchs marathons",
          'en': f"{nom['en']}: five-setters, comebacks and marathon matches"},
         {'fr': "Combien de matchs vont au 5e set, combien de remontées de deux sets à zéro, les plus longs matchs : "
                f"{n_ed} éditions de l'Open d'Australie en chiffres.",
          'en': "How many matches go to five sets, how many comebacks from two sets down, the longest matches: "
                f"{n_ed} editions of the Australian Open in numbers."}, a2),
        (f"{g['slug']}-palmares", cfg['dates_histoire'][2],
         {'fr': f"Palmarès de l'Open d'Australie depuis {de} (hommes et femmes)",
          'en': f"Australian Open winners since {de} (men and women)"},
         {'fr': f"Tous les vainqueurs et finalistes de l'Open d'Australie depuis {de}, avec le score de la finale et la tête de série.",
          'en': f"Every Australian Open winner and runner-up since {de}, with the final score and the seeding."}, a3),
    ]
    if len(cfg['dates_histoire']) > 3:                                # 848
        defs.append((f"{g['slug']}-dates-horaires", cfg['dates_histoire'][3],
                     {'fr': f"{nom['fr']} : dates, horaires en France et programme",
                      'en': f"{nom['en']}: dates, start times and schedule"},
                     {'fr': f"Qualifications, tableau final, finales, horaires en France (la nuit !), lieu et tenants du titre : "
                            f"tout le programme de l'{nom['fr']}.",
                      'en': f"Qualifying, main draw, finals, start times, venue and defending champions: the full "
                            f"{nom['en']} schedule."}, a4))
    for s, d, titre, desc, f in defs:
        if jour >= d:
            out.append({'slug': s, 'date': d, 'type': 'histoire', 'gc': g['slug'], 'titre': titre, 'desc': desc,
                        'blocs': {'fr': f('fr'), 'en': f('en')}})
    return out


def N(x, L):
    """Un entier avec séparateur de milliers : 2 422 / 2,422."""
    try:
        return f"{int(x):,}".replace(',', '\u202f' if L == 'fr' else ',')
    except (TypeError, ValueError):
        return str(x)


def H_pc(x, L):
    """Un pourcentage déjà en % (74.6) → « 74,6 % » / « 74.6% »."""
    if x is None:
        return '—'
    s = f"{x:.1f}".rstrip('0').rstrip('.')
    return (s.replace('.', ',') + ' %') if L == 'fr' else (s + '%')


# ------------------------------------------------------------------------------------- 2-5 : à partir des matchs
def _resultats(ms, L, p_de, pc, slugs, n=40):
    li = []
    for m in sorted(ms, key=lambda m: (str(m['debut']), m['uid']))[:n]:
        p = p_de(m)
        seg = [('a', f"{m['home']} – {m['away']}", f"/match/{m['uid']}")]
        if m['reel'].get('score'):
            seg.append(f" · {m['reel']['score']}")
        if p is not None and p != 0.5 and not (m.get('reel') or {}).get('interrompu'):
            f, pf = _fav(m, p_de)
            ok = f == _gagnant(m)
            seg.append((' ✓ ' if ok else ' ✗ ') + (f"{f} annoncé{'e' if m.get('circuit') == 'WTA' else ''} à {pc(pf, L)}"
                                                    if L == 'fr' else f"{f} given {pc(pf, L)}"))
        li.append(seg)
    return ('ul', li)


def _surprise(pire, L, pc, slugs):
    m, pf = pire
    fem = m.get('circuit') == 'WTA'
    return ('p', [('La plus grosse surprise : ' if L == 'fr' else 'Biggest upset: '), _lien_j(_gagnant(m), slugs),
                  (f" bat {_perdant(m)}, que l'algo donnait gagnant{'e' if fem else ''} à " if L == 'fr' else
                   f" beat {_perdant(m)}, whom the algo gave a "), ('b', pc(pf, L)),
                  ('' if L == 'fr' else ' chance'),
                  (f" ({m['reel']['score']})" if m['reel'].get('score') else ''), '.'])


def _phrase_bilan(k, n, L, pc):
    if L == 'fr':
        return ['L\'algo a trouvé le vainqueur de ', ('b', f"{k} matchs sur {n}"), f" ({pc(k / n, L)})." if n else '.']
    return ['The algo picked the winner of ', ('b', f"{k} of {n} matches"), f" ({pc(k / n, L)})." if n else '.']


def actus_preparation(g, cfg, matchs, p_de, pc, slugs, jour):
    out = []
    for d in cfg.get('preparation') or ():
        if jour < d:
            continue
        d0 = (dt.date.fromisoformat(d) - dt.timedelta(days=7)).isoformat()
        ms = [m for m in matchs if d0 <= _jour(m) < d and m.get('circuit') in ('ATP', 'WTA')
              and not g['motif'].search(str(m.get('tournoi') or ''))]
        if len(ms) < MIN_MATCHS_SEMAINE:
            continue
        k, n, pire = _bilan(ms, p_de)
        tournois = sorted({str(m.get('tournoi')) for m in ms if m.get('tournoi')})
        v = collections.Counter(_gagnant(m) for m in ms if not (m.get('reel') or {}).get('interrompu'))
        semaine = (dt.date.fromisoformat(g['qualifs']) - dt.date.fromisoformat(d)).days

        def blocs(L):
            fr = L == 'fr'
            b = [('p', [(f"À {semaine} jours des qualifications de {cfg['nom_court'][L]}, voici la semaine écoulée sur les circuits "
                         f"ATP et WTA : {len(ms)} matchs analysés par l'algo." if fr else
                         f"{semaine} days before {cfg['nom_court'][L]} qualifying, here is the past week on the ATP and WTA tours: "
                         f"{len(ms)} matches analysed by the algo.")]),
                 ('p', _phrase_bilan(k, n, L, pc))]
            if tournois:
                b.append(('p', [('Tournois : ' if fr else 'Tournaments: ') + ', '.join(tournois[:8]) + '.']))
            if pire:
                b.append(_surprise(pire, L, pc, slugs))
            top = [x for x in v.most_common(8) if x[1] >= 2]
            if top:
                b += [('h2', 'Ceux qui arrivent en forme' if fr else 'In form'),
                      ('ul', [[_lien_j(nm, slugs), f" : {c} victoires" if fr else f": {c} wins"] for nm, c in top])]
            b += [('h2', 'Les résultats' if fr else 'Results'), _resultats(ms, L, p_de, pc, slugs, 30),
                  ('cta', f"Tout sur {g['nom'][L]} →" if fr else f"All about the {g['nom'][L]} →", f"/grand-chelem/{g['slug']}")]
            return b
        out.append({'slug': f"{g['slug']}-preparation-{d}", 'date': d, 'type': 'preparation', 'gc': g['slug'],
                    'titre': {'fr': f"En route vers {g.get('ville', 'Melbourne')} : la semaine du {_d(d0, 'fr')} au {_d((dt.date.fromisoformat(d) - dt.timedelta(days=1)).isoformat(), 'fr')}",
                              'en': f"Road to {g.get('ville', 'Melbourne')}: the week of {_d(d0, 'en')} to {_d((dt.date.fromisoformat(d) - dt.timedelta(days=1)).isoformat(), 'en')}"},
                    'desc': {'fr': f"{len(ms)} matchs ATP et WTA analysés, {k} vainqueurs trouvés sur {n} : qui arrive en forme avant {cfg['nom_court']['fr']}.",
                             'en': f"{len(ms)} ATP and WTA matches analysed, {k} winners picked out of {n}: who is in form before {cfg['nom_court']['en']}."},
                    'blocs': {'fr': blocs('fr'), 'en': blocs('en')}})
    return out


MOIS = {'fr': ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'],
        'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}


def _d(iso, L):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.day} {MOIS[L][d.month - 1]}" if L == 'fr' else f"{d.day} {MOIS[L][d.month - 1]}"


def _top3(J, cle, d):
    return (J.get(cle) or {}).get(d) or {}


def _veille(J, cle, d):
    jours = sorted(x for x in (J.get(cle) or {}) if x < d)
    return J[cle][jours[-1]] if jours else {}


def _bloc_top3(L, lignes, avant, pc_pct):
    fr = L == 'fr'
    b = []
    for c in ('ATP', 'WTA'):
        x = lignes.get(c)
        if not x:
            continue
        av = {n: p for n, _t, p in (avant.get(c) or {}).get('top', [])}
        li = []
        for n, t, p in x['top']:
            seg = [('b', n), (f" (tête de série {t})" if fr else f" (seed {t})") if t else '', f" : {pc_pct(p, L)}" if fr else f": {pc_pct(p, L)}"]
            if n in av and round(p - av[n], 1) != 0:
                dd = round(p - av[n], 1)
                v = f"{abs(dd):.1f}".rstrip('0').rstrip('.')
                v = v.replace('.', ',') if fr else v
                seg.append((f" ({'+' if dd > 0 else '−'}{v} point{'s' if abs(dd) >= 2 else ''} depuis la veille)" if fr else
                            f" ({'+' if dd > 0 else '−'}{v} point{'s' if abs(dd) != 1 else ''} since yesterday)"))
            elif avant.get(c) and n not in av:
                seg.append(' (entre dans le top 3)' if fr else ' (new in the top 3)')
            li.append(seg)
        b += [('h2', (f"Les chances de titre — {'hommes' if c == 'ATP' else 'femmes'}" if fr else
                      f"Title chances — {'men' if c == 'ATP' else 'women'}")), ('ul', li)]
    return b


def actus_tirage(g, cfg, J, jour, pc_pct):
    cle = cfg.get('tableau')
    jours = sorted(d for d, x in (J.get(cle) or {}).items() if x.get('ATP') or x.get('WTA'))
    if not jours or jours[0] > jour:
        return []
    d = jours[0]
    lignes = _top3(J, cle, d)

    def blocs(L):
        fr = L == 'fr'
        return ([('p', [("Le tableau est connu. L'algo a joué chaque rencontre possible, tour après tour, jusqu'au titre : voici "
                         "le top 3 des chances de titre." if fr else
                         "The draw is out. The algo played every possible match, round by round, all the way to the title: here "
                         "is the top 3 of title chances.")])]
                + _bloc_top3(L, lignes, {}, pc_pct)
                + [('cta', 'Le tableau simulé →' if fr else 'The simulated draw →', f"/grand-chelem/{g['slug']}#tableau")]
                + ([('p', [("Dans l'Arena, choisis ton champion et ta championne avant le premier match : gratuit." if fr else
                            "In the Arena, pick your men's and women's champions before the first match: free.")]),
                    ('cta', "L'Arena →" if fr else 'The Arena →', '/arena')] if cfg.get('arena') else []))
    tete = {c: (lignes.get(c) or {}).get('top', [[None]])[0][0] for c in ('ATP', 'WTA')}
    return [{'slug': f"{g['slug']}-tirage", 'date': d, 'type': 'tirage', 'gc': g['slug'],
             'titre': {'fr': f"{g['nom']['fr']} : le tableau est connu, les favoris de l'algo",
                       'en': f"{g['nom']['en']}: the draw is out, the algo's favourites"},
             'desc': {'fr': f"Le tableau simulé par l'algo : {' et '.join(x for x in tete.values() if x)} en tête des chances de titre.",
                      'en': f"The draw simulated by the algo: {' and '.join(x for x in tete.values() if x)} lead the title chances."},
             'blocs': {'fr': blocs('fr'), 'en': blocs('en')}}]


def actus_jours(g, cfg, matchs, a_venir, J, p_de, pc, pc_pct, slugs, jour):
    """Qualifications puis tableau final : une actu par jour joué (au moins MIN_MATCHS_JOUR matchs)."""
    out = []
    du_gc = [m for m in matchs if g['motif'].search(str(m.get('tournoi') or '')) and g['qualifs'] <= _jour_gc(g, m) <= g['fin']]
    par_jour = collections.defaultdict(list)
    for m in du_gc:
        par_jour[_jour_gc(g, m)].append(m)                    # 996 : la journée du tournoi (heure de Melbourne)
    for d in sorted(par_jour):
        if d > jour or len(par_jour[d]) < MIN_MATCHS_JOUR:
            continue
        ms = par_jour[d]
        qualifs = d < g['debut']
        k, n, pire = _bilan(ms, p_de)
        num = (dt.date.fromisoformat(d) - dt.date.fromisoformat(g['qualifs' if qualifs else 'debut'])).days + 1
        lendemain = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()
        demain = [m for m in a_venir if _jour_gc(g, m) == lendemain and g['motif'].search(str(m.get('tournoi') or ''))]
        lignes, avant = ({}, {}) if qualifs else (_top3(J, cfg.get('tableau'), d), _veille(J, cfg.get('tableau'), d))
        finale = [m for m in ms if not qualifs and d >= g.get('finale_f', '9999')]

        def blocs(L, ms=ms, k=k, n=n, pire=pire, demain=demain, lignes=lignes, avant=avant, qualifs=qualifs, num=num):
            fr = L == 'fr'
            b = [('p', [(f"{'Qualifications, jour' if qualifs else 'Jour'} {num} : {len(ms)} matchs analysés par l'algo. " if fr else
                         f"{'Qualifying, day' if qualifs else 'Day'} {num}: {len(ms)} matches analysed by the algo. ")]
                  + _phrase_bilan(k, n, L, pc))]
            if pire:
                b.append(_surprise(pire, L, pc, slugs))
            if lignes:
                b += _bloc_top3(L, lignes, avant, pc_pct)
                b.append(('cta', 'Le tableau simulé →' if fr else 'The simulated draw →', f"/grand-chelem/{g['slug']}#tableau"))
            b += [('h2', 'Les résultats du jour' if fr else "The day's results"), _resultats(ms, L, p_de, pc, slugs)]
            if demain:
                b += [('h2', 'Demain' if fr else 'Tomorrow'),
                      ('ul', [[('a', f"{m['home']} – {m['away']}", f"/match/{m['uid']}")] for m in demain[:12]]),
                      ('p', [("Le % de l'algo pour chaque match est gratuit avec un compte, avant le match." if fr else
                              "The algo's % for every match is free with an account, before the match.")]),
                      ('cta', 'Les matchs du jour →' if fr else "Today's matches →", '/')]
            return b
        if qualifs:
            titre = {'fr': f"{g['nom']['fr']}, qualifications jour {num} : résultats et vainqueurs trouvés par l'algo",
                     'en': f"{g['nom']['en']} qualifying, day {num}: results and the algo's picks"}
        else:
            titre = {'fr': f"{g['nom']['fr']}, jour {num} : résultats, surprises et chances de titre",
                     'en': f"{g['nom']['en']} day {num}: results, upsets and title chances"}
        sur = ''
        if pire:
            sur = f" Plus grosse surprise : {_gagnant(pire[0])} bat {_perdant(pire[0])}."
        out.append({'slug': f"{g['slug']}-{'qualifications' if qualifs else 'jour'}-{num}", 'date': d,
                    'type': 'qualifications' if qualifs else 'journal', 'gc': g['slug'], 'titre': titre,
                    'desc': {'fr': f"{len(ms)} matchs, {k} vainqueurs trouvés sur {n} par l'algo.{sur}",
                             'en': f"{len(ms)} matches, the algo picked {k} winners out of {n}." + (
                                 f" Biggest upset: {_gagnant(pire[0])} beat {_perdant(pire[0])}." if pire else '')},
                    'blocs': {'fr': blocs('fr'), 'en': blocs('en')}, 'finale': bool(finale)})
    return out


JOURNAL_AVANT_J = 7     # 996 : le tableau sort quelques jours avant les qualifications ; rien n'est lu plus tôt


def journal_du_tournoi(J, cle, g):
    """996 — le journal du tableau simulé, réduit aux jours du tournoi (de JOURNAL_AVANT_J jours avant les qualifications
    à la finale). Un jour daté d'avant (essai forcé, test) faisait sortir l'actu « le tableau est connu » des semaines
    trop tôt, avec un faux top 3, et restait ensuite « le jour du tirage » pour toujours."""
    try:
        lo = (dt.date.fromisoformat(g['qualifs']) - dt.timedelta(days=JOURNAL_AVANT_J)).isoformat()
        hi = g['fin']
    except (KeyError, TypeError, ValueError):
        return J
    jours = (J or {}).get(cle)
    if not isinstance(jours, dict):
        return J or {}
    return {**J, cle: {d: x for d, x in jours.items() if lo <= str(d) <= hi}}


def actus(grands_chelems, matchs, a_venir, D, p_de, pc, slugs, jour):
    """Toutes les actus publiées à ce jour, la plus récente d'abord."""
    pc_pct = lambda x, L: H_pc(x, L)  # noqa: E731 — chances de titre déjà en %
    out = []
    for g in grands_chelems:
        cfg = ACTUS.get(g['slug'])
        if not cfg:
            continue
        g = {**g, 'ville': cfg.get('ville')}
        J = journal_du_tournoi(D.get('journal') or {}, cfg.get('tableau'), g)   # 996 : les jours du tournoi seulement
        out += actus_histoire(g, cfg, (D.get('histoire') or {}).get(cfg['histoire']), jour)
        out += actus_preparation(g, cfg, matchs, p_de, pc, slugs, jour)
        out += actus_tirage(g, cfg, J, jour, pc_pct)
        out += actus_jours(g, cfg, matchs, a_venir, J, p_de, pc, pc_pct, slugs, jour)
    out.sort(key=lambda a: (a['date'], {'histoire': 0, 'preparation': 1, 'tirage': 2, 'qualifications': 3, 'journal': 4}[a['type']]), reverse=True)
    return out
