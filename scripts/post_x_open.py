#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
post_x_open.py — paquet 1108 (21/12/2026, Lucas : « préparer l'Open d'Australie 2027, le plus gros pic d'audience de
l'hiver »). LES BROUILLONS X DE L'OPEN D'AUSTRALIE 2027, envoyés sur le Telegram PRIVÉ de Lucas — RIEN n'est publié tout
seul. Lancé par .github/workflows/post_x_open.yml (sous scripts/discret.py : le journal public ne montre que des nombres).

RÈGLE (écrite le 21/12/2026, AVANT le code) :
  * L'ALGO SEUL. Jamais de cote, de prix, de book, de conseil ; jamais l'ITF (le tournoi n'a que les tableaux ATP et WTA).
    Garde-fou : un brouillon qui contient un mot interdit (MOTS_INTERDITS de basket/post_offerts.py, plus MOTS_EN_PLUS)
    n'est pas envoyé.
  * LES CONVENTIONS DU SITE : le % d'un match À VENIR n'est jamais écrit (il est gratuit avec un compte, sur le site) ;
    les % d'un match TERMINÉ (bilan public) et le TOP 3 des chances de titre (version libre du tableau simulé, déjà
    publique) peuvent l'être ; le reste du tableau tour par tour reste à l'accès Plus. Avant le tirage : les favoris de
    l'algo selon sa note Elo sur dur (classement public /classement-algo), SANS % de titre.
  * CHAQUE BROUILLON : au plus 280 caractères comptés comme X (un lien vaut 23), le post sans lien puis la réponse avec le
    lien (897, post_x_tennis.brouillon_x). Lien : https://gamesetalgo.com/<page>?source=x&p=<id>, id = « ao-… » (au plus
    20 caractères, [a-z0-9-] : même forme que le paramètre source, pour le suivi des posts).
  * LE CALENDRIER (dates du dépôt : scripts/pages_seo.GRANDS_CHELEMS, simulateur/tableau_tournoi.TOURNOIS) :
      - favoris      : les mardis 22/12, 29/12, 05/01 et 12/01, dès 9 h (Paris) : le top 3 de l'algo sur dur, ATP et WTA ;
      - tirage_arena : une fois, dès que le tirage officiel est lu (places ou inscrits, aucun %) : choisis ton champion
                       contre l'algo dans l'Arena avant le premier match ;
      - tirage       : une fois, dès que le tableau simulé est complet (statut « pret ») : le top 3 des chances de titre ;
      - veille       : le 16/01, dès 9 h : le favori de l'algo de chaque tableau (n° 1 des chances de titre si le
                       tableau est calculé, sinon n° 1 de la note sur dur), dernier appel de l'Arena ;
      - serres / ecarts : pour la journée de Melbourne J+1, dès 12 h (Paris) le jour J (le programme de la nuit est
                       connu) : les 3 matchs les plus serrés selon l'algo (|p − 50 %| le plus petit), puis les 3 plus gros
                       écarts de niveau (le favori de l'algo nommé en premier) — SANS AUCUN % ; moins de 3 matchs (demies,
                       finales) : « l'affiche de la nuit », toujours sans % ;
      - bilan        : la journée J jugée (✅ / ❌) dès 15 h (Paris) le jour J si tous ses matchs connus ont un résultat,
                       sinon dès 8 h le lendemain ; « x sur n », un % seulement à partir de 30 matchs ; la plus grosse
                       surprise (favori annoncé à 60 % ou plus, battu) ; une carte image de cette surprise (images_partage) ;
      - titre        : après le bilan de J, quand le tableau simulé a pris en compte la journée (publié ce jour-là ou après,
                       chaque perdant du jour éliminé dans le tirage public, aucun joueur de son top 3 battu ce jour-là) :
                       le top 3 des chances de titre et le nombre
                       de joueurs encore en lice (« les derniers en lice » à partir des quarts) ;
      - champion     : une fois par tableau, quand il est terminé : le vainqueur et sa place dans le top 3 de l'algo au
                       premier jour du tableau simulé (journal public algo/tableau_journal.json).
    La journée d'un match = la journée de Melbourne (UTC + 11 h), comme les pages du tournoi (pages_seo.jour_tournoi).
    Le tableau final seulement (journées du 17 au 31 janvier).
  * CARTES IMAGES (si Pillow est là, scripts/images_partage.carte) : « serres » → le match le plus serré, SANS %
    (« Qui va gagner ? ») ; « bilan » → la plus grosse surprise (match terminé : le % annoncé est public). Sans Pillow :
    le texte seul.
  * SOURCES : le fichier du site au coffre (site/algo/site.json, sinon algo/donnees.json du dépôt) pour les matchs à
    venir ; les résultats jugés (Tennis_Edge_Lab/live/pronostics_resultats.json, au coffre puis dans le dépôt, sinon le
    bilan du site) ; le tableau
    simulé, version libre (site/algo/tableau_ao_libre.json) ; les favoris (site/algo/grand-chelem/<slug>/favoris.json,
    écrit par scripts/pages_seo.py). État (un envoi par sorte et par jour) : prive/tennis/post_x_open.json au coffre.
    Sans coffre : rien n'est envoyé (on enverrait à chaque passage).
Usage : python scripts/post_x_open.py [racine]
        python scripts/post_x_open.py . --essai AAAA-MM-JJTHH:MM   (affiche les brouillons de ce moment, n'envoie rien)
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for _d in (ICI, os.path.join(RACINE, 'basket')):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import post_x_tennis as PXT  # noqa: E402 — 897 : post sans lien + réponse avec le lien ; longueur X
import post_offerts as PO  # noqa: E402 — les mots interdits des brouillons publics

PARIS = ZoneInfo('Europe/Paris')
SITE = 'https://gamesetalgo.com'
SLUG = 'open-australie-2027'
CLE_TABLEAU = 'ao-2027'
NOM = "Open d'Australie"
MOTIF = re.compile(r'australian open|open d.australie', re.I)
QUALIFS, DEBUT, FIN = '2027-01-11', '2027-01-17', '2027-01-31'
VEILLE = '2027-01-16'
FENETRE = ('2026-12-22', '2027-02-01')
DATES_FAVORIS = ('2026-12-22', '2026-12-29', '2027-01-05', '2027-01-12')
PREMIER_MATCH = "dimanche 17 janvier à 1 h, heure de Paris"
UTC_H = 11                                    # Melbourne en janvier
H_FAVORIS, H_PROGRAMME, H_BILAN_JOUR, H_BILAN_LENDEMAIN = 9, 12, 15, 8
SURPRISE_MIN = 0.60
SEUIL_PC = 30                                 # pas de % de réussite sous 30 matchs jugés
LIMITE = 280
CLE_ETAT = 'prive/tennis/post_x_open.json'
CLE_SITE = ('site/algo/site.json', 'prive/pronostics_complets/algo/donnees.json')
CLE_RESULTATS = 'prive/pronostics_complets/Tennis_Edge_Lab/live/pronostics_resultats.json'   # R2 fait foi (photo git toutes les 2 h)
CLE_LIBRE = 'site/algo/tableau_ao_libre.json'
CLE_FAVORIS = f'site/algo/grand-chelem/{SLUG}/favoris.json'
PAGE = f'/grand-chelem/{SLUG}'
ID_OK = re.compile(r'^[a-z0-9-]{1,20}$')
MOTS_EN_PLUS = re.compile(r'(?<![\wÀ-ÿ])(odds|bets?|betting|bookmakers?|books?|closing|cl[ôo]ture|oddspapi|itf|conseils?|'
                          r'mises?|miser|jouer|gagnant assuré|pronostic sûr)(?![\wÀ-ÿ])', re.I)
QUESTIONS = {'favoris': 'Ton favori à toi ?', 'tirage_arena': 'Tu prends qui ?', 'tirage': "D'accord avec l'algo ?",
             'veille': 'Ton champion ?', 'serres': 'Tu vois qui passer ?', 'ecarts': 'Une surprise en vue ?',
             'bilan': 'Une surprise que tu avais vue venir ?', 'titre': 'Qui la remporte selon toi ?',
             'champion': "L'avais-tu vu venir ?"}


# ------------------------------------------------------------------------------------------------- petits outils
def lien(chemin, pid, ancre=''):
    """https://gamesetalgo.com<chemin>?source=x&p=<pid>[#ancre]."""
    if not ID_OK.match(pid):
        raise ValueError(pid)
    return f"{SITE}{chemin}?source=x&p={pid}" + (f'#{ancre}' if ancre else '')


def mmjj(jour):
    return jour[5:7] + jour[8:10]


def mots_interdits(texte):
    """Les mots interdits trouvés (liste vide : le brouillon peut partir). Les liens ne comptent pas."""
    t = PXT.URL.sub(' ', texte or '')
    return sorted(set(PO.mots_interdits(t)) | {m.group(1).lower() for m in MOTS_EN_PLUS.finditer(t)})


def valide(texte):
    return bool(texte) and PXT.longueur_x(texte) <= LIMITE and not mots_interdits(texte)


def pc_titre(v):
    """Chances de titre déjà en % (tableau libre) : « 34 % », « 7,5 % », « <0,1 % »."""
    v = float(v or 0)
    if v >= 10 or v == 0:
        return f'{int(round(v))} %'
    return ('<0,1' if v < 0.1 else f'{v:.1f}'.replace('.', ',')) + ' %'


def pc(x):
    return f'{int(round(100 * x))} %'


def nom_court(n):
    """« Carlos Alcaraz » → « Alcaraz » (pour tenir dans 280 caractères)."""
    p = str(n or '').split()
    return p[-1] if len(p) > 1 else str(n or '')


def instant(m):
    """Le début du match en UTC (datetime avec fuseau), ou None."""
    v = m.get('debut_utc') or m.get('debut')
    try:
        d = dt.datetime.fromisoformat(str(v).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def jour_melbourne(m):
    d = instant(m)
    return (d + dt.timedelta(hours=UTC_H)).date().isoformat() if d else None


def du_tableau(m):
    """Un match du tableau final de l'Open (simple messieurs ou dames, journées du 17 au 31 janvier)."""
    j = jour_melbourne(m)
    return bool(MOTIF.search(str(m.get('tournoi') or ''))) and m.get('circuit') in ('ATP', 'WTA') and j is not None and DEBUT <= j <= FIN


def num_jour(jour):
    return (dt.date.fromisoformat(jour) - dt.date.fromisoformat(DEBUT)).days + 1


def p_annonce(m):
    """Le % jugé, comme le bilan du site (pages_seo.p_annonce) : le dernier pronostic avant le match, sinon le premier."""
    if isinstance(m.get('p_home'), (int, float)):
        return float(m['p_home'])
    for bloc in ('dernier', 'premier'):
        pr = m.get(bloc) or {}
        for k in ('combinaison', 'simulation', 'stats'):
            if isinstance(pr.get(k), dict) and pr[k].get('p_home') is not None:
                return float(pr[k]['p_home'])
    return float(m['p_affiche']) if isinstance(m.get('p_affiche'), (int, float)) else None


def gagnant(m):
    g = (m.get('reel') or {}).get('gagnant') or m.get('gagnant')
    return g if g in ('home', 'away') else None


def interrompu(m):
    return bool((m.get('reel') or {}).get('interrompu'))


# ------------------------------------------------------------------------------------------------- les données
def lire_coffre(cf, cle):
    if cf is None:
        return None
    try:
        brut = cf.get(cle)
        return json.loads(brut) if brut else None
    except (ValueError, TypeError):
        return None
    except Exception:  # noqa: BLE001 — coffre indisponible : comme absent
        return None


def lire_depot(racine, *chemin):
    try:
        with open(os.path.join(racine, *chemin), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def donnees(racine, cf):
    """{'site', 'resultats', 'libre', 'favoris', 'journal'} — tout ce qu'il faut pour un passage."""
    site = None
    for k in CLE_SITE:
        site = site or lire_coffre(cf, k)
    site = site or lire_depot(racine, 'algo', 'donnees.json') or {}
    res = lire_coffre(cf, CLE_RESULTATS) or lire_depot(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json') or {}
    resultats = res.get('matchs') if isinstance(res, dict) else None
    if not resultats:
        resultats = ((site.get('bilan') or {}).get('derniers')) or []
    return {'site': site, 'resultats': resultats, 'libre': lire_coffre(cf, CLE_LIBRE) or {},
            'favoris': lire_coffre(cf, CLE_FAVORIS) or {}, 'journal': lire_depot(racine, 'algo', 'tableau_journal.json') or {}}


def joues_du_jour(resultats, jour):
    """Les matchs du tableau final joués la journée (de Melbourne) donnée, avec un vainqueur et un % : jugés ou non."""
    out = []
    for m in resultats:
        if du_tableau(m) and jour_melbourne(m) == jour and gagnant(m) and p_annonce(m) is not None:
            out.append(m)
    out.sort(key=lambda m: (instant(m), str(m.get('uid'))))
    return out


def a_venir_du_jour(site, jour, maintenant):
    """Les matchs du tableau final de la journée donnée, pas encore commencés, avec un % de l'algo (jamais écrit)."""
    out = []
    for m in site.get('matchs') or []:
        d = instant(m)
        if du_tableau(m) and jour_melbourne(m) == jour and d and d > maintenant and isinstance(m.get('p_home'), (int, float)) \
                and m.get('home') and m.get('away'):
            out.append(m)
    out.sort(key=lambda m: (instant(m), str(m.get('uid'))))
    return out


def circuits_tableau(libre):
    return {c: b for c, b in ((libre or {}).get('circuits') or {}).items() if c in ('ATP', 'WTA') and isinstance(b, dict)}


def en_lice(bloc):
    """Nombre de joueurs encore en lice d'après le tirage public (places, tours gagnés), ou None."""
    P, A = bloc.get('places') or [], list(bloc.get('avance') or [])
    n = len(P)
    if n < 2 or n & (n - 1):
        return None
    A = (A + [0] * n)[:n]
    return sum(1 for i in range(n) if P[i] and vivant(P, A, i))


# ------------------------------------------------------------------------------------------------- les brouillons
def _ligne_top(c, top, court=False):
    noms = (nom_court if court else str)
    return f"{c} : " + ' · '.join(f"{noms(n)} {pc_titre(v)}" for n, v in top)


def _top_titre(libre):
    out = {}
    for c, b in circuits_tableau(libre).items():
        js = b.get('joueurs') or []
        if js and b.get('statut') in ('pret', 'partiel'):
            out[c] = [(j['n'], j.get('titre')) for j in js[:3]]
    return out


def _finir(lignes, chemin, pid, ancre='', annonce=None):
    """Assemble le brouillon (lignes, puis la phrase d'annonce et le lien sur la dernière ligne)."""
    t = '\n'.join(lignes + ([annonce] if annonce else []) + [lien(chemin, pid, ancre)])
    return t if valide(t) else None


def post_favoris(F, jour):
    """Le mardi d'avant tournoi : le top 3 de l'algo sur dur, ATP et WTA, sans aucun % de titre."""
    C = (F or {}).get('circuits') or {}
    if not C.get('ATP') or not C.get('WTA'):
        return None
    j = (dt.date.fromisoformat(DEBUT) - dt.date.fromisoformat(jour)).days
    for court in (False, True):
        lignes = [f"🇦🇺 {NOM} dans {j} jours : les favoris de l'algo sur dur", '']
        for c in ('ATP', 'WTA'):
            lignes.append(f"{c} : " + ' · '.join(f"{i}. {nom_court(n) if court else n}" for i, (n, _e) in enumerate(C[c][:3], 1)))
        lignes += ['', "Pas de % de titre avant le tirage : le parcours compte autant que le niveau."]
        t = _finir(lignes, PAGE, f'ao-fav-{mmjj(jour)}', 'favoris', "Le classement de l'algo :")
        if t:
            return t
    return None


def post_tirage_arena(libre):
    """Une fois : le tirage officiel est lu (aucun %), l'Arena ouvre le choix des champions."""
    if not any(b.get('places') or b.get('inscrits') for b in circuits_tableau(libre).values()):
        return None
    lignes = [f"🎾 Le tirage de l'{NOM} 2027 est connu.", '',
              "Choisis ton champion et ta championne contre l'algo, avant le premier match "
              f"({PREMIER_MATCH}). Gratuit : le premier qui bat l'algo gagne 1 mois de Plus."]
    return _finir(lignes, '/arena', 'ao-tirage-arena', annonce="L'Arena :")


def post_tirage(libre):
    """Une fois : le tableau simulé est complet — le top 3 des chances de titre (public)."""
    C = circuits_tableau(libre)
    if not C or any(b.get('statut') != 'pret' or not b.get('joueurs') for b in C.values()):
        return None
    top = _top_titre(libre)
    for court in (False, True):
        lignes = [f"🏆 {NOM} 2027 : l'algo a simulé le tableau en entier, chaque match possible.", '',
                  "Les chances de titre :"] + [_ligne_top(c, top[c], court) for c in ('ATP', 'WTA') if c in top]
        t = _finir(lignes, PAGE, 'ao-tableau', 'tableau', 'Le tableau simulé, tour par tour :')
        if t:
            return t
    return None


def post_veille(libre, F):
    """Le 16/01 : le favori de l'algo de chaque tableau, dernier appel de l'Arena."""
    top = _top_titre(libre)
    C = (F or {}).get('circuits') or {}
    for court in (False, True):
        f = nom_court if court else str
        lignes = [f"⏰ L'{NOM} commence cette nuit (1 h, heure de Paris).", '']
        for c in ('ATP', 'WTA'):
            if top.get(c) and circuits_tableau(libre)[c].get('statut') == 'pret':
                n, v = top[c][0]
                lignes.append(f"Favori de l'algo {c} : {f(n)} ({pc_titre(v)} de chances de titre)")
            elif C.get(c):
                lignes.append(f"N° 1 de l'algo sur dur {c} : {f(C[c][0][0])}")
        if len(lignes) < 3:
            return None
        lignes += ['', "Dernier appel : ton champion contre l'algo, avant le 1er match."]
        t = _finir(lignes, '/arena', 'ao-veille', annonce="L'Arena :")
        if t:
            return t
    return None


def post_serres(ms, jour):
    """Les 3 matchs les plus serrés de la journée de Melbourne « jour » selon l'algo — sans aucun %."""
    if not ms:
        return None
    pid = f'ao-{mmjj(jour)}-serres'
    if len(ms) < 3:                                   # demies, finales : l'affiche de la nuit
        finale = jour >= '2027-01-30'
        lignes = [f"🎾 {'La finale' if finale and len(ms) == 1 else 'Cette nuit'} à Melbourne :", '']
        lignes += [f"{m['home']} – {m['away']}" for m in ms]
        lignes += ['', "Qui l'emporte selon l'algo ? Son % est gratuit avec un compte, avant le match."]
        return _finir(lignes, f'{PAGE}/cette-nuit', pid)
    tri = sorted(ms, key=lambda m: (abs(m['p_home'] - 0.5), instant(m)))[:3]
    lignes = [f"⚖️ {NOM}, cette nuit : les 3 matchs les plus serrés selon l'algo", '']
    lignes += [f"• {m['home']} – {m['away']}" for m in tri]
    lignes += ['', "Qui passe ? Le % de l'algo est gratuit avec un compte, avant le match :"]
    t = _finir(lignes, f'{PAGE}/cette-nuit', pid)
    if t:
        return t
    lignes[2:5] = [f"• {nom_court(m['home'])} – {nom_court(m['away'])}" for m in tri]
    return _finir(lignes, f'{PAGE}/cette-nuit', pid)


def post_ecarts(ms, jour):
    """Les 3 plus gros écarts de niveau de la journée selon l'algo, le favori nommé en premier — sans aucun %."""
    if len(ms) < 3:
        return None
    tri = sorted(ms, key=lambda m: (-abs(m['p_home'] - 0.5), instant(m)))[:3]
    duo = [(m['home'], m['away']) if m['p_home'] >= 0.5 else (m['away'], m['home']) for m in tri]
    pid = f'ao-{mmjj(jour)}-ecarts'
    for court in (False, True):
        f = nom_court if court else str
        lignes = [f"📏 {NOM}, cette nuit : les plus gros écarts de niveau selon l'algo (son favori en premier)", '']
        lignes += [f"• {f(a)} face à {f(b)}" for a, b in duo]
        lignes += ['', "Une surprise en vue ? Les % de l'algo sont gratuits avec un compte :"]
        t = _finir(lignes, f'{PAGE}/cette-nuit', pid)
        if t:
            return t
    return None


def plus_grosse_surprise(J):
    rates = [m for m in J if not interrompu(m) and (gagnant(m) == 'home') != (p_annonce(m) >= 0.5)]
    if not rates:
        return None
    m = max(rates, key=lambda x: max(p_annonce(x), 1 - p_annonce(x)))
    return m if max(p_annonce(m), 1 - p_annonce(m)) >= SURPRISE_MIN else None


def post_bilan(J, jour):
    """Le bilan ✅ / ❌ de l'algo sur la journée (matchs jugés : abandons et forfaits écartés)."""
    jug = [m for m in J if not interrompu(m)]
    if not jug:
        return None
    ok = [m for m in jug if (gagnant(m) == 'home') == (p_annonce(m) >= 0.5)]
    n, k = len(jug), len(ok)
    num = num_jour(jour)
    chemin, pid = f'/actu/{SLUG}-jour-{num}', f'ao-{mmjj(jour)}-bilan'
    taux = f" ({pc(k / n)})" if n >= SEUIL_PC else ''
    tete = f"📒 {NOM}, jour {num} : l'algo a trouvé le vainqueur de {k} match{'s' if k > 1 else ''} sur {n}{taux}."

    def ligne(m, court=False):
        f = nom_court if court else str
        g_, p_ = (m['home'], m['away']) if gagnant(m) == 'home' else (m['away'], m['home'])
        return f"{'✅' if m in ok else '❌'} {f(g_)} bat {f(p_)}"
    annonce = 'Chaque pronostic reste en ligne, ratés compris :'
    for court in (False, True):                       # peu de matchs (fin du tournoi) : chacun, dans l'ordre
        t = _finir([tete, ''] + [ligne(m, court) for m in jug], chemin, pid, annonce=annonce)
        if t:
            return t
    s = plus_grosse_surprise(jug)
    milieu = [f"✅ {k} trouvé{'s' if k > 1 else ''} · ❌ {n - k} raté{'s' if n - k > 1 else ''}"]
    if s:
        pf = max(p_annonce(s), 1 - p_annonce(s))
        g_, p_ = (s['home'], s['away']) if gagnant(s) == 'home' else (s['away'], s['home'])
        for f in (str, nom_court):
            x = _finir([tete, ''] + milieu + [f"Plus grosse surprise : {f(g_)} bat {f(p_)}, que l'algo donnait à {pc(pf)}."], chemin, pid, annonce=annonce)
            if x:
                return x
    return _finir([tete, ''] + milieu, chemin, pid, annonce=annonce)


def post_titre(libre, jour):
    """Après la journée : le top 3 des chances de titre (public) et le nombre de joueurs encore en lice."""
    C = circuits_tableau(libre)
    top = {c: v for c, v in _top_titre(libre).items() if C[c].get('tour') != 'termine'}   # un tableau fini : le post champion
    if not top:
        return None
    vivants = {c: en_lice(C[c]) for c in top}
    derniers = all(v is not None and v <= 8 for v in vivants.values())
    num = num_jour(jour)
    titre = (f"🏆 {NOM}, les derniers en lice : leurs chances de titre selon l'algo" if derniers
             else f"🏆 {NOM}, après le jour {num} : les chances de titre selon l'algo")
    reste = [f"{v} {'joueurs' if c == 'ATP' else 'joueuses'}" for c, v in vivants.items() if v]
    for court in (False, True):
        lignes = [titre, ''] + [_ligne_top(c, top[c], court) for c in ('ATP', 'WTA') if c in top]
        if reste:
            lignes += ['', 'Encore en lice : ' + ', '.join(reste) + '.']
        t = _finir(lignes, PAGE, f'ao-{mmjj(jour)}-titre', 'tableau', 'Le tableau simulé :')
        if t:
            return t
    return None


def tableau_a_jour(libre, J, jour):
    """Le tableau simulé a-t-il pris en compte la journée ? Publié ce jour-là ou après (UTC), et chaque perdant de la
    journée retrouvé dans le tirage public y est éliminé ; et aucun joueur du top 3 n'a perdu ce jour-là."""
    if str(libre.get('genere_le') or '')[:10] < jour:
        return False
    import open_pages as OP
    top = _top_titre(libre)
    perdants = [(m.get('circuit'), m['away'] if gagnant(m) == 'home' else m['home']) for m in J if gagnant(m)]
    if not top or any(OP.cle_nom(n) == OP.cle_nom(p) for c in top for n, _v in top[c] for _c, p in perdants):
        return False
    for c, b in circuits_tableau(libre).items():
        P, A = b.get('places') or [], list(b.get('avance') or [])
        if not P:
            continue
        A = (A + [0] * len(P))[:len(P)]
        ou = {OP.cle_nom(x[0]): i for i, x in enumerate(P) if x and x[0]}
        for cc, p in perdants:
            i = ou.get(OP.cle_nom(p)) if cc == c else None
            if i is not None and vivant(P, A, i):
                return False
    return True


def vivant(P, A, i):
    """La place i est-elle encore en lice (aucun adversaire de son bloc n'a gagné plus de tours qu'elle) ?"""
    n = len(P)
    R = n.bit_length() - 1
    av = A[i]
    if av >= R:
        return True
    d = ((i >> av) ^ 1) << av
    return not any(A[j] > av for j in range(d, d + (1 << av)))


def premier_top(journal, c):
    """Le top 3 du premier jour où le tableau simulé de ce circuit était calculé (journal public)."""
    jours = (journal or {}).get(CLE_TABLEAU) or {}
    for d in sorted(jours):
        if not (QUALIFS <= d <= FIN):
            continue
        x = (jours[d] or {}).get(c) or {}
        if x.get('top') and x.get('statut') == 'pret':
            return x['top']
    return None


def post_champion(libre, journal, c):
    """Une fois par tableau terminé : le vainqueur, et où l'algo le plaçait au départ (top 3 public du journal)."""
    b = circuits_tableau(libre).get(c) or {}
    js = b.get('joueurs') or []
    if b.get('tour') != 'termine' or not js:
        return None
    v = js[0]['n']
    depart = premier_top(journal, c) or []
    rang = next((i for i, x in enumerate(depart, 1) if str(x[0]) == v), None)
    lignes = [f"🏆 {v} remporte l'{NOM} 2027 ({'simple messieurs' if c == 'ATP' else 'simple dames'}).", '']
    if rang:
        lignes.append(f"Avant le premier match, l'algo l{'e' if c == 'ATP' else 'a'} classait n° {rang} des chances de titre "
                      f"({pc_titre(depart[rang - 1][2])}).")
    elif depart:
        lignes.append("Avant le premier match, l'algo ne l" + ("e" if c == 'ATP' else "a") + " plaçait pas dans son top 3 des chances de titre.")
    lignes += ['', "Tout le tournoi de l'algo, match par match, ratés compris :"]
    return _finir(lignes, PAGE, f'ao-champion-{c.lower()}')


# ------------------------------------------------------------------------------------------------- Telegram
def envoyer_telegram(texte):
    return PXT.envoyer_telegram(texte)


def envoyer_photo(chemin, legende):
    """La carte et sa légende (le brouillon) sur le Telegram privé. Rien n'est écrit dans le journal."""
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not (tok and chat and chemin and os.path.exists(chemin)):
        return False
    import uuid
    b = uuid.uuid4().hex
    with open(chemin, 'rb') as f:
        img = f.read()
    corps = b''
    for k, v in (('chat_id', chat), ('caption', legende[:1000])):
        corps += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode('utf-8')
    corps += (f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="carte.png"\r\nContent-Type: image/png\r\n\r\n'
              ).encode('utf-8') + img + f'\r\n--{b}--\r\n'.encode('utf-8')
    req = urllib.request.Request(f'https://api.telegram.org/bot{tok}/sendPhoto', data=corps,
                                 headers={'Content-Type': f'multipart/form-data; boundary={b}'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def carte_match(racine, dossier, nom, m, jour, surprise=False):
    """La carte PNG d'un match (images_partage) : sans % pour un match à venir ; le % annoncé pour un match terminé."""
    try:
        import images_partage as IP
        if not IP.disponible():
            return None
        chemin = os.path.join(dossier, f'{nom}.png')
        sous = f"{NOM} 2027 · " + (f"jour {num_jour(jour)}" if surprise else "cette nuit à Melbourne")
        if surprise:
            return IP.carte(chemin, racine, m['home'], m['away'], sous, 'fr', p_home=p_annonce(m), gagnant=gagnant(m), etiquette='OPEN')
        return IP.carte(chemin, racine, m['home'], m['away'], sous, 'fr', etiquette='OPEN')
    except Exception:  # noqa: BLE001 — jamais bloquant : le texte seul
        return None


# ------------------------------------------------------------------------------------------------- le passage
def brouillons(D, maintenant, envoyes=()):
    """[(clé, sorte, texte, carte)] — les brouillons prêts à ce moment et pas encore envoyés. carte : (match, jour, surprise) ou None."""
    local = maintenant.astimezone(PARIS)
    jour, h = local.date().isoformat(), local.hour
    hier = (local.date() - dt.timedelta(days=1)).isoformat()
    demain = (local.date() + dt.timedelta(days=1)).isoformat()
    deja = set(envoyes)
    out = []

    def ajoute(cle, sorte, texte, carte=None):
        if cle not in deja and texte:
            out.append((cle, sorte, texte, carte))
    libre, F = D.get('libre') or {}, D.get('favoris') or {}
    if jour in DATES_FAVORIS and h >= H_FAVORIS:
        ajoute(f'favoris:{jour}', 'favoris', post_favoris(F, jour))
    if '2027-01-08' <= jour <= DEBUT:                 # le tirage (jamais lu avant : les dates du calcul commencent le 9)
        if 'tirage_arena' not in deja and maintenant < dt.datetime(2027, 1, 17, tzinfo=dt.timezone.utc):
            ajoute('tirage_arena', 'tirage_arena', post_tirage_arena(libre))
        ajoute('tirage', 'tirage', post_tirage(libre))
    if jour == VEILLE and h >= H_FAVORIS:
        ajoute('veille', 'veille', post_veille(libre, F))
    if VEILLE <= jour < FIN and h >= H_PROGRAMME:   # le programme de la nuit (journée de Melbourne du lendemain)
        ms = a_venir_du_jour(D.get('site') or {}, demain, maintenant)
        s = post_serres(ms, demain)
        proche = min(ms, key=lambda m: abs(m['p_home'] - 0.5)) if ms else None
        ajoute(f'serres:{demain}', 'serres', s, (proche, demain, False) if proche else None)
        ajoute(f'ecarts:{demain}', 'ecarts', post_ecarts(ms, demain))
    prets_j = []                                      # le bilan de la journée (hier, puis aujourd'hui), puis les chances de titre
    for j in (hier, jour):
        if not (DEBUT <= j <= FIN):
            continue
        if j == jour:
            if h < H_BILAN_JOUR:
                continue
            restants = [m for m in (D.get('site') or {}).get('matchs') or [] if du_tableau(m) and jour_melbourne(m) == j]
            faits = {str(m.get('uid')) for m in D.get('resultats') or [] if gagnant(m) or interrompu(m)}
            if any(str(m.get('uid')) not in faits for m in restants):
                continue
        elif h < H_BILAN_LENDEMAIN and f'bilan:{j}' not in deja:
            continue
        J = joues_du_jour(D.get('resultats') or [], j)
        b = post_bilan(J, j)
        s = plus_grosse_surprise(J)
        ajoute(f'bilan:{j}', 'bilan', b, (s, j, True) if s else None)
        if b or f'bilan:{j}' in deja:
            prets_j.append((j, J))
    if prets_j:                                       # les chances de titre : seulement après la dernière journée jugée
        j, J = prets_j[-1]
        if tableau_a_jour(libre, J, j):
            ajoute(f'titre:{j}', 'titre', post_titre(libre, j))
    if jour >= '2027-01-28':
        for c in ('WTA', 'ATP'):
            ajoute(f'champion:{c}', 'champion', post_champion(libre, D.get('journal') or {}, c))
    return out


def passage(racine, cf, maintenant=None, envoyer=envoyer_telegram, envoyer_img=envoyer_photo, journal=print, dossier=None):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    jour = maintenant.astimezone(PARIS).date().isoformat()
    if not (FENETRE[0] <= jour <= FENETRE[1]):
        journal('post X Open : hors période')
        return 'hors'
    etat = lire_coffre(cf, CLE_ETAT) or {}
    envoyes = dict(etat.get('envoyes') or {})
    D = donnees(racine, cf)
    prets = brouillons(D, maintenant, envoyes)
    if not prets:
        journal('post X Open : 0 brouillon')
        return 'rien'
    dossier = dossier or os.path.join(racine, '_cartes_open')
    n_ok = n_img = 0
    for cle, sorte, texte, carte in prets:
        if mots_interdits(texte) or PXT.longueur_x(texte) > LIMITE:     # garde-fou (déjà vérifié à l'écriture)
            journal('::warning::post X Open : 1 brouillon refusé par le garde-fou')
            continue
        msg = f"📝 Brouillon X — Open d'Australie ({sorte}) — à copier-coller\n\n" + PXT.brouillon_x(texte, QUESTIONS.get(sorte))
        if sorte == 'tirage':
            msg += "\n\n💡 Pour toi : lance la vidéo du tableau simulé (workflow « Vidéo - tableau simulé d'un tournoi »)."
        ok = False
        if carte and carte[0]:
            png = carte_match(racine, dossier, cle.replace(':', '_'), carte[0], carte[1], carte[2])
            if png and len(msg) <= 1000:
                ok = envoyer_img(png, msg)
                n_img += 1 if ok else 0
        ok = ok or envoyer(msg)
        if ok:
            envoyes[cle] = maintenant.isoformat(timespec='seconds')
            n_ok += 1
    if n_ok and cf is not None:
        cf.put(CLE_ETAT, json.dumps({'envoyes': envoyes, 'le': maintenant.isoformat(timespec='seconds')}).encode())
    journal(f'post X Open : {n_ok} brouillon(s) envoyé(s) sur {len(prets)}, {n_img} carte(s)')
    return 'envoye' if n_ok else 'echec'


def main(argv):
    args = [a for a in argv[1:]]
    essai = None
    if '--essai' in args:
        i = args.index('--essai')
        essai = dt.datetime.fromisoformat(args[i + 1]).replace(tzinfo=PARIS).astimezone(dt.timezone.utc)
        del args[i:i + 2]
    racine = args[0] if args else RACINE
    try:
        import r2_io
        cf = r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        cf = None
    if essai is not None:                             # affiche, n'envoie rien, n'écrit rien
        for cle, _s, texte, _c in brouillons(donnees(racine, cf), essai):
            print(f'--- {cle} ({PXT.longueur_x(texte)} car.)\n{texte}\n')
        return 0
    if cf is None:                                    # sans mémoire, on enverrait à chaque passage
        print('::warning::post X Open : coffre R2 indisponible, rien envoyé')
        return 0
    passage(racine, cf)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
