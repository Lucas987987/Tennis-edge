#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fils_x.py — LE FIL X DE LA SEMAINE (04/12/2026, paquet 698, Lucas : « créer un fil par semaine pour expliquer les
choses, avec un rappel »).

Chaque dimanche, post_x_tennis.py envoie au Telegram PRIVÉ de Lucas le fil de la semaine, prêt à copier-coller sur X
(un message par tweet, numérotés). Huit fils qui reviennent dans l'ordre, à partir du dimanche 6 décembre 2026. Les
chiffres ({n}, {pct}, {brier}…) viennent du bilan public du jour : jamais un chiffre figé qui vieillit.
Règles : pédagogie seulement ; jamais de conseil de pari, ni de cote, ni le mot « marché » ; chaque tweet tient dans
280 caractères (un lien compte 23 caractères).
"""
import datetime as dt

DEBUT = dt.date(2026, 12, 6)            # premier dimanche
SITE = 'https://gamesetalgo.com'

FILS = [
    ('Comment l’algo calcule un %', [
        "🧵 Comment Game Set Algo calcule le % de victoire d'un match de tennis ?\n\nPas d'intuition, pas d'avis d'expert : deux modèles et une simulation. Explication 👇",
        "1️⃣ Un classement Elo par surface.\n\nBattre un joueur fort rapporte plus que battre un joueur faible, et la terre battue, le dur et le gazon ont chacun leur note.",
        "2️⃣ Un modèle service-retour.\n\nÀ quelle fréquence chacun gagne ses points quand il sert et quand il retourne, corrigé du niveau des adversaires qu'il a rencontrés.",
        "3️⃣ La simulation.\n\nLe match est joué 20 000 fois par l'ordinateur, point après point, avec les vraies règles (jeux décisifs, 2 ou 3 sets gagnants). Le % = la part des 20 000 matchs gagnés par chacun.",
        "4️⃣ Le bilan.\n\nChaque % est publié avant le match, puis compté juste ou faux. Aujourd'hui : {n} matchs, {pct} de vainqueurs trouvés.\n\nTout est expliqué ici :\n" + SITE + "/methode.html",
    ]),
    ('Que veut dire « 70 % » ?', [
        "🧵 Quand l'algo annonce un joueur à 70 %, qu'est-ce que ça veut dire vraiment ?\n\nIndice : ça ne veut pas dire « il va gagner ». 👇",
        "Ça veut dire : sur 10 matchs annoncés à 70 %, le favori doit en gagner à peu près 7… et en perdre 3.\n\nSi le favori gagnait les 10, le % serait faux : l'algo aurait été trop prudent.",
        "C'est ce qu'on appelle la calibration : le % annoncé doit coller à ce qui arrive vraiment.\n\nDire « 70 % », tout le monde peut le faire. Ce qui compte, c'est que ça arrive 7 fois sur 10.",
        "Pour le vérifier, on regroupe tous les matchs par tranche de % annoncé, et on regarde la part réellement gagnée. Chaque tranche d'au moins 30 matchs est publiée.",
        "Le tableau, recalculé chaque jour sur {n} matchs, défaites comprises :\n" + SITE + "/accuracy",
    ]),
    ('Le Brier score', [
        "🧵 Le Brier score : le chiffre qui dit si un % de victoire est honnête.\n\nExplication simple 👇",
        "Pour chaque match : on prend l'écart entre le % annoncé et ce qui s'est passé (100 % pour le vainqueur, 0 % pour le perdant), on le met au carré, puis on fait la moyenne.\n\n0 = parfait.",
        "Répondre 50 % à chaque match donne 0,250.\n\nEt il punit surtout les % très sûrs qui se trompent : impossible d'avoir un bon score en annonçant tout le monde gagnant à 90 %.",
        "Game Set Algo aujourd'hui : {brier} sur {n} matchs.\n\nSur les 30 % de matchs où l'algo est le plus sûr : {top_brier}.",
        "Tous les chiffres, mis à jour chaque jour, ratés compris :\n" + SITE + "/accuracy",
    ]),
    ('Pourquoi on publie les défaites', [
        "🧵 Pourquoi Game Set Algo publie chacune de ses erreurs ?\n\nParce qu'un bilan qu'on trie ne vaut rien. 👇",
        "Chaque % est publié AVANT le match, puis scellé : il ne bouge plus.\n\nAprès le match, il entre dans le bilan, qu'il soit juste ou faux. Rien n'est effacé, rien n'est choisi après coup.",
        "Une série de 10 bons ou 10 mauvais résultats ne veut rien dire.\n\nC'est pour ça que tout est compté : {n} matchs depuis le {depuis}, {pct} de vainqueurs trouvés.",
        "Les plus grosses surprises de chaque semaine sont même listées dans les bilans hebdomadaires. Les voici :\n" + SITE + "/bilans",
    ]),
    ('Les Challengers', [
        "🧵 Pourquoi Game Set Algo analyse autant de matchs Challenger ?\n\nC'est le circuit que presque personne ne suit… et celui où un algo a le plus à dire. 👇",
        "Le Challenger, c'est l'antichambre de l'ATP : des centaines de matchs chaque semaine, des joueurs qui montent, d'autres qui reviennent de blessure.\n\nPeu de télé, peu d'analyses.",
        "L'algo n'a pas besoin de télé : il lit les points gagnés au service et au retour de chaque joueur, sur chaque surface, et simule le match 20 000 fois.",
        "Résultat sur le circuit Challenger : {ch_n} matchs analysés, {ch_pct} de vainqueurs trouvés, toutes les surprises comprises.",
        "Chaque match Challenger du jour, avec le % de l'algo (gratuit avec un compte) :\n" + SITE,
    ]),
    ('Le top 30 %', [
        "🧵 Tous les % de l'algo ne se valent pas.\n\nQuand il est très sûr, il se trompe beaucoup moins. Les chiffres 👇",
        "On prend les 30 % de matchs où le favori de l'algo est annoncé le plus haut ({top_seuil} ou plus).\n\nSur ces {top_n} matchs : {top_pct} de vainqueurs trouvés.",
        "Sur tous les autres matchs, plus serrés : {reste_pct}.\n\nDans les deux cas, ce qui arrive suit ce qui est annoncé : c'est le signe que les % sont honnêtes.",
        "Et même tout en haut, des surprises arrivent : un favori annoncé à 85 % doit perdre environ 15 fois sur 100. C'est le tennis.",
        "Le filtre « Top 30 % » est sur la page des matchs :\n" + SITE,
    ]),
    ('Comment l’algo s’améliore', [
        "🧵 Comment améliorer un algo sans se mentir à soi-même ?\n\nLa règle que suit Game Set Algo 👇",
        "Toute nouvelle idée est apprise sur les matchs de 2018 à 2022.\n\nPuis elle est jugée une seule fois sur 2023 à aujourd'hui : des matchs qu'elle n'a jamais vus.",
        "Elle n'est gardée que si elle améliore la prévision sur au moins 1 000 matchs, et dans le même sens sur les deux périodes.\n\nSinon, elle part à la poubelle, même si elle semblait prometteuse.",
        "Ensuite, elle reste suivie avec et sans elle, et retirée si son bilan devient négatif. Chaque changement est daté dans un journal public.",
        "La méthode complète :\n" + SITE + "/methode.html",
    ]),
    ('Pourquoi un favori à 80 % perd', [
        "🧵 « L'algo donnait 80 % et le favori a perdu. Il est nul ! »\n\nPas forcément. Explication 👇",
        "80 %, c'est 4 chances sur 5. Donc 1 sur 5 de perdre.\n\nSur 100 matchs annoncés à 80 %, il doit y avoir environ 20 surprises. S'il n'y en avait aucune, les % seraient faux.",
        "Une surprise isolée ne dit rien. Ce qui compte : sur des centaines de matchs, les favoris à 80 % gagnent-ils bien environ 80 % du temps ?",
        "Chez Game Set Algo, on publie la réponse, tranche par tranche, sur {n} matchs :\n" + SITE + "/accuracy",
    ]),
]


def fr(x, d=1):
    return f'{x:.{d}f}'.replace('.', ',')


def chiffres(bilan):
    """Les valeurs des fils, depuis le bilan public (site_plus.json → bilan). None si le bilan manque."""
    g = (bilan or {}).get('global') or {}
    t = (bilan or {}).get('top_confiance') or {}
    h, r = t.get('haut') or {}, t.get('reste') or {}
    ch = ((bilan or {}).get('par_circuit') or {}).get('CH') or {}
    if not g.get('n') or not h.get('n') or not ch.get('n'):
        return None
    try:
        depuis = dt.date.fromisoformat(str(bilan.get('depuis'))[:10]).strftime('%d/%m/%Y')
    except ValueError:
        depuis = '?'
    return {'n': f"{g['n']:,}".replace(',', ' '), 'pct': fr(g['pct']) + ' %', 'brier': fr(g['brier'], 3),
            'top_brier': fr(h['brier'], 3) if isinstance(h.get('brier'), (int, float)) else '?',
            'top_seuil': fr(t.get('seuil_pct', 0)) + ' %', 'top_n': f"{h['n']:,}".replace(',', ' '), 'top_pct': fr(h['pct']) + ' %',
            'reste_pct': fr(r.get('pct', 0)) + ' %', 'ch_n': f"{ch['n']:,}".replace(',', ' '), 'ch_pct': fr(ch['pct']) + ' %',
            'depuis': depuis}


def numero(jour):
    """Le fil du dimanche `jour` (date) : 0, 1, 2… puis on recommence."""
    return ((jour - DEBUT).days // 7) % len(FILS)


def fil_de_la_semaine(bilan, jour):
    """(titre, [tweets numérotés]) pour le dimanche `jour`, ou None (bilan absent, pas dimanche)."""
    if jour.weekday() != 6 or jour < DEBUT:
        return None
    c = chiffres(bilan)
    if c is None:
        return None
    titre, tweets = FILS[numero(jour)]
    n = len(tweets)
    return titre, [f'{t.format(**c)}\n\n{i}/{n}' if i > 1 else f'{t.format(**c)}' for i, t in enumerate(tweets, 1)]
