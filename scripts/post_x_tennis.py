#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
post_x_tennis.py — LE POST X DU JOUR, TENNIS (28/11/2026, paquet 538, Lucas : « plus de visibilité »).

Chaque jour, après 8 h (Paris), deux brouillons (chacun envoyé une fois, dès qu'il est prêt) prêts à copier-coller sur X arrivent sur le Telegram PRIVÉ de
Lucas (TELEGRAM_TOKEN, TELEGRAM_CHAT_ID) — rien n'est publié tout seul :
  1. le match offert du jour : les deux joueurs, le % de l'algo (public : c'est le match offert), le lien de sa page
     (son image d'aperçu, paquet 537) ;
  2. le bilan d'hier : vainqueurs trouvés sur les matchs jugés hier (au moins 10), ratés compris, et le match offert
     d'hier (juste ou surprise), avec le lien des bilans.
04/12/2026 (paquet 698, Lucas : « le post quotidien avec la plus grosse erreur », « un fil par semaine », « spécialiste
Challenger 1 fois par semaine ») :
  - le bilan d'hier nomme aussi LA PLUS GROSSE SURPRISE (le favori le plus haut annoncé qui a perdu, 65 % ou plus) ;
  - le LUNDI, un 3e brouillon : la semaine passée sur le circuit Challenger (bilan public, compte exact) ;
  - le DIMANCHE, le FIL de la semaine (scripts/fils_x.py), un message à part, un tweet par bloc.
Chaque brouillon tient dans 280 caractères (un lien compte 23 caractères sur X). Jamais de conseil de pari, ni de cote.
11/12/2026 (paquet 884, Lucas : « un post X automatique chaque semaine avec un chiffre du circuit ») : le VENDREDI, un
brouillon « chiffre du circuit » tiré de l'historique tennis-data (historique/tennis_data.csv.gz : ATP et WTA depuis
2010, cotes de fin) — le seul où le mot « cote » est permis (Lucas l'a autorisé sur X le 11/12, sans jamais dire de
parier) ; un thème par semaine, à tour de rôle (THEMES_CIRCUIT). Une information, jamais un conseil.
12/12/2026 (paquet 898, Lucas : « les décalages du jour ») : chaque jour, un brouillon « décalage du jour » : le décalage
OFFERT (celui que voient les comptes gratuits), lu dans le coffre (prive/site/decalages/libre.json) — joueur, situation,
ce qu'il fait vraiment, ce que la cote annonce, le nombre de matchs, et le lien de la page en réponse. Seulement s'il se
joue dans les 24 heures et n'a pas commencé. Jamais d'ITF, jamais « à jouer » : une information, pas un conseil.
Données : les fichiers publics du site (site.json, site_plus.json), sinon algo/donnees.json du dépôt.
État (une fois par jour) : prive/tennis/post_x.json dans R2. Le journal n'affiche que ce qui a été fait, pas le texte.
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)
import fils_x  # noqa: E402  (698 : le fil de la semaine)
PARIS = ZoneInfo('Europe/Paris')
SITE = 'https://gamesetalgo.com'
HEURE_POST = 8
MIN_BILAN = 10
SURPRISE_MIN = 0.65                       # 698 : la plus grosse surprise d'hier, si le favori était annoncé à 65 % ou plus
MIN_CHALLENGER = 30                       # 698 : semaine Challenger publiée à partir de 30 matchs jugés
CLE_ETAT = 'prive/tennis/post_x.json'
CLE_DECALAGE = 'prive/site/decalages/libre.json'   # 898
DECALAGE_X = False   # 982 (Lucas) : plus de brouillon X ni de vidéo « décalage du jour » (rejeu 2015-2025)
QUESTIONS_X = {'prono': 'Et toi, qui l’emporte ?', 'bilan': 'Une surprise que tu avais vue venir ?',   # 897
               'challenger': 'Tu suis le circuit Challenger ?', 'nerfs': 'Ça t’étonne ?', 'circuit': 'Ça t’étonne ?', 'decalage': 'Ça t’étonne ?'}
CIRCUITS_PAGES = ('ATP', 'WTA', 'CH')
URL = re.compile(r'https?://\S+')


def longueur_x(texte):
    """Longueur comptée par X : chaque lien vaut 23 caractères."""
    return len(URL.sub('x' * 23, texte))


# 897 (12/12/2026, Lucas : « fais A ») — règle écrite avant : sur X, un post qui contient un lien est bien moins diffusé.
# Chaque brouillon X devient donc DEUX messages : le POST, sans aucun lien, terminé par une question (pour lancer les
# réponses) s'il reste la place (≤ 280), puis la RÉPONSE à mettre sous le post, avec le lien et sa phrase d'annonce.
# Une ligne qui contient un lien part dans la réponse ; si la ligne d'avant finit par « : », sa dernière phrase (ou la
# ligne entière) part avec. Les autres canaux (Telegram public) ne changent pas.
def scinder_x(texte, question=None, limite=280):
    """→ (post sans lien, réponse avec le(s) lien(s) ou '')."""
    out, rep = [], []
    for ligne in str(texte).split('\n'):
        if not URL.search(ligne):
            out.append(ligne)
            continue
        avant = ligne[:URL.search(ligne).start()]
        if URL.sub('', ligne).strip():
            i = max(avant.rfind('. '), avant.rfind('! '), avant.rfind('? '))
            if i >= 0:                                  # « 24 derniers mois. Toutes les curiosités : lien » : la 1re phrase reste
                out.append(avant[:i + 1])
                rep.append(ligne[i + 2:].strip())
            else:
                rep.append(ligne.strip())
            continue
        annonce = ''
        if out and out[-1].rstrip().endswith(':'):
            prec = out.pop().rstrip()
            i = max(prec.rfind('. '), prec.rfind('! '), prec.rfind('? '))
            if i >= 0:
                out.append(prec[:i + 1])
                annonce = prec[i + 2:]
            else:
                annonce = prec
        rep.append((annonce + ' ' if annonce else '') + ligne.strip())
    while out and not out[-1].strip():
        out.pop()
    post = '\n'.join(out)
    if question and not post.rstrip().endswith('?') and longueur_x(post + '\n\n' + question) <= limite:
        post += '\n\n' + question
    return post, '\n'.join(rep)


def brouillon_x(texte, question=None):
    """Le texte envoyé sur le Telegram privé : le post, puis la réponse à mettre dessous (897)."""
    post, rep = scinder_x(texte, question)
    return post + (f'\n\n↪️ En réponse sous ton post (le lien) :\n{rep}' if rep else '')


def pc(x):
    # 06/12/2026 (paquet 720) : demis au pair après effacement du bruit des flottants — les deux % font 100
    return f'{int(round(round(100 * x, 6)))} %'


def lien_match(m):
    if m.get('circuit') in CIRCUITS_PAGES and re.match(r'^[a-z0-9_-]{5,140}$', str(m.get('uid') or '')):
        return f"{SITE}/match/{m['uid']}"
    return f"{SITE}/#match={m.get('uid')}"


def post_pronostic(site, jour, maintenant=None):
    """Brouillon du match offert du jour, ou None (pas de match offert aujourd'hui, ou pas de %).
    1001 (Open d'Australie) : pendant le tournoi le match offert bascule à midi sur la nuit à venir (son jour est alors
    demain) : il est accepté, annoncé « de cette nuit » ; et avec l'heure (maintenant), un match déjà commencé ne donne
    plus de brouillon (à Melbourne, le match du jour était souvent joué avant 8 h)."""
    md = site.get('match_du_jour') or {}
    demain = (dt.date.fromisoformat(jour) + dt.timedelta(days=1)).isoformat()
    if md.get('jour') not in (jour, demain):
        return None
    m = next((x for x in site.get('matchs') or [] if x.get('uid') == md.get('uid')), None)
    if not m or not isinstance(m.get('p_home'), (int, float)):
        return None
    if maintenant is not None:
        try:
            d = dt.datetime.fromisoformat(str(m.get('debut_utc') or m.get('debut')).replace('Z', '+00:00'))
            d = d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
            if d <= maintenant:
                return None
        except (TypeError, ValueError):
            pass
    nuit = md.get('jour') == demain
    p = float(m['p_home'])
    tour = m.get('tournoi') or m.get('circuit') or ''
    lignes = [f"🎾 Le match offert de cette nuit · {tour}" if nuit else f"🎾 Le match offert du jour · {tour}", '',
              f"{m['home']} {pc(p)} – {pc(1 - p)} {m['away']}", '',
              (f"L'algo a simulé ce match {int(site['simulations']):,} fois.".replace(',', ' ') if isinstance(site.get('simulations'), int)
               else "L'algo a simulé ce match des milliers de fois.") + " L'analyse complète est gratuite :", lien_match(m)]
    t = '\n'.join(lignes)
    if longueur_x(t) > 280:                                   # tournoi trop long : on le retire
        t = '\n'.join(['🎾 Le match offert de cette nuit' if nuit else '🎾 Le match offert du jour', ''] + lignes[2:])
    return t if longueur_x(t) <= 280 else None


def post_bilan(plus, site, hier):
    """Brouillon du bilan d'hier (matchs commencés hier, heure de Paris), ou None sous MIN_BILAN matchs."""
    derniers = ((plus.get('bilan') or site.get('bilan') or {}).get('derniers')) or []
    J = []
    for x in derniers:
        try:
            d = dt.datetime.fromisoformat(str(x.get('debut')).replace('Z', '+00:00'))
        except ValueError:
            continue
        d = d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
        if d.astimezone(PARIS).date().isoformat() == hier and x.get('gagnant') in ('home', 'away') \
                and isinstance(x.get('p_home'), (int, float)):
            J.append(x)
    if len(J) < MIN_BILAN:
        return None
    bons = sum(1 for x in J if (x['gagnant'] == 'home') == (x['p_home'] >= 0.5))
    tete = f"📒 Bilan d'hier : l'algo a trouvé le vainqueur de {bons} matchs sur {len(J)} ({pc(bons / len(J))})."
    offert = None
    v = (site.get('match_du_jour_veille') or {}).get('uid')
    mv = next((x for x in J if x.get('uid') == v), None)
    if mv:
        fav_h = mv['p_home'] >= 0.5
        fav = mv['home'] if fav_h else mv['away']
        pf = mv['p_home'] if fav_h else 1 - mv['p_home']
        juste = (mv['gagnant'] == 'home') == fav_h
        e = 'e' if mv.get('circuit') == 'WTA' else ''      # 737
        offert = f"Match offert : {fav} favori{e} à {pc(pf)}, " + (f'gagné{e} ✅' if juste else f'battu{e} ❌ (surprise)') + '.'
    surprise = plus_grosse_surprise(J)
    pied = ['', 'Chaque pronostic reste en ligne, ratés compris :', f'{SITE}/bilans']
    # 698 : la plus grosse surprise d'abord ; si le post dépasse 280 caractères, le match offert part, puis la surprise
    for milieu in ([surprise, offert], [surprise], [offert], []):
        t = '\n'.join([tete] + [x for x in milieu if x] + pied)
        if longueur_x(t) <= 280:
            return t
    return None


def plus_grosse_surprise(J):
    """698 : « Plus grosse surprise : X, annoncé à 82 %, battu par Y. » — le favori le plus haut annoncé qui a perdu."""
    rates = [x for x in J if (x['gagnant'] == 'home') != (x['p_home'] >= 0.5)]
    if not rates:
        return None
    x = max(rates, key=lambda m: max(m['p_home'], 1 - m['p_home']))
    pf = max(x['p_home'], 1 - x['p_home'])
    if pf < SURPRISE_MIN:
        return None
    fav, vainq = (x['home'], x['away']) if x['p_home'] >= 0.5 else (x['away'], x['home'])
    e = 'e' if x.get('circuit') == 'WTA' else ''          # 737 : « annoncée, battue » pour une joueuse
    return f"Plus grosse surprise : {fav}, annoncé{e} à {pc(pf)}, battu{e} par {vainq} ❌"


def post_nerfs(racine, jour):
    """710 : le mercredi, le top « nerfs » d'un circuit (ATP, WTA, Challenger à tour de rôle, selon la semaine) — service
    à 30-30 et à égalité, au-delà de son propre service, d'après le point par point (algo/tops.json). None sinon."""
    d = dt.date.fromisoformat(jour)
    if d.weekday() != 2:
        return None
    try:
        with open(os.path.join(racine, 'algo', 'tops.json'), encoding='utf-8') as f:
            T = json.load(f)
    except (OSError, ValueError):
        return None
    c = ('ATP', 'WTA', 'CH')[d.isocalendar()[1] % 3]
    L = (((T.get('circuits') or {}).get(c) or {}).get('tops') or {}).get('nerfs') or []
    if len(L) < 3:
        return None
    nom = {'ATP': "l'ATP", 'WTA': 'la WTA', 'CH': 'Challenger'}[c]
    v = lambda x: ('+' if x['val'] >= 0 else '−') + f"{abs(x['val']):.1f}".replace('.', ',')   # noqa: E731
    for k in (3, 2):
        t = '\n'.join([f"🧠 Les nerfs les plus solides {'du circuit ' + nom if c == 'CH' else 'de ' + nom} en {T.get('saison')}, "
                        "d'après le point par point :", '',
                        f"À 30-30 et à égalité sur son service, {L[0]['nom']} gagne {v(L[0])[1:]} points de plus que "
                        "d'habitude. " + ', '.join(f"{x['nom']} {v(x)}" for x in L[1:k]) + '.', '',
                        f'Le classement complet : {SITE}/top#{c}-nerfs'])
        if longueur_x(t) <= 280:
            return t
    return None


def post_challenger(plus, site, jour):
    """698 : le lundi, la semaine passée (lundi → dimanche) sur le circuit Challenger, depuis la courbe du bilan public
    (cumul jour par jour, compte exact « v » ; à défaut, arrondi du %). None si moins de MIN_CHALLENGER matchs."""
    d = dt.date.fromisoformat(jour)
    if d.weekday() != 0:
        return None
    b = plus.get('bilan') or site.get('bilan') or {}
    ch = (b.get('par_circuit') or {}).get('CH') or {}
    C = [x for x in ch.get('courbe') or [] if isinstance(x, dict) and x.get('jour') and isinstance(x.get('n'), int)]
    fin, debut = (d - dt.timedelta(days=1)).isoformat(), (d - dt.timedelta(days=8)).isoformat()
    a = [x for x in C if x['jour'] <= fin]
    z = [x for x in C if x['jour'] <= debut]
    if not a or not ch.get('n'):
        return None
    vv = lambda x: x['v'] if isinstance(x.get('v'), int) else round(x['n'] * x['pct'] / 100)   # noqa: E731
    n1, v1 = a[-1]['n'], vv(a[-1])
    n0, v0 = (z[-1]['n'], vv(z[-1])) if z else (0, 0)
    n, v = n1 - n0, v1 - v0
    if n < MIN_CHALLENGER:
        return None
    br, nb = ch.get('brier'), f"{ch['n']:,}".replace(',', ' ')
    try:
        depuis = dt.date.fromisoformat(str(b.get('depuis'))[:10]).strftime('%d/%m')
    except ValueError:
        depuis = '21/10'
    lignes = ["🎾 Challenger, le terrain de l'algo", '',
              f"Semaine passée : {v} vainqueurs trouvés sur {n} matchs ({pc(v / n)}).",
              f"Depuis le {depuis} : {nb} matchs, {str(ch.get('pct')).replace('.', ',')} %"
              + (', Brier ' + f'{br:.3f}'.replace('.', ',') + ' (0,250 = pile ou face).' if isinstance(br, (int, float)) else '.'),
              '', "Le circuit que peu de sites suivent, ratés compris :", f'{SITE}/bilans']
    t = '\n'.join(lignes)
    return t if longueur_x(t) <= 280 else None


def _fr_nb(x):
    return str(int(round(float(x))))


def _phrase_decalage(e):
    """898 : « Sinner, coté entre 1,25 et 1,50, gagne 86 % de ses matchs » — la situation et ce qu'il fait vraiment."""
    j, q, r = e['joueur'], str(e.get('q') or ''), _fr_nb(e['reel']) + ' %'
    t = e.get('type')
    if t == 'tr':
        a, _, b = q.partition('–')
        cote = f'coté entre {a} et {b}' if b else f"coté à {q.rstrip('+')} ou plus"
        return f'{j}, {cote}, gagne {r} de ses matchs'
    if t in ('sf', 'gc'):
        role, _, sf = q.partition('|')
        role = role or q
        lieu = {'Hard': 'sur dur', 'Clay': 'sur terre battue', 'Grass': 'sur gazon'}.get(sf, '') if t == 'sf' else 'en Grand Chelem'
        return f"{j}, {'favori' if role == 'favori' else 'outsider'} {lieu}, gagne {r} de ses matchs"
    verbe = {'v20': 'gagne 2-0', 'p02': 'perd 0-2', 'trois': 'va au 3e set', 'jeux': 'dépasse la ligne de jeux',
             'hand': 'couvre son handicap de jeux', 'set1': 'dépasse la ligne de jeux du 1er set'}.get(t)
    return f'{j} {verbe} dans {r} de ses matchs' if verbe else None


def post_decalage(cf, maintenant):
    """898 : le brouillon du décalage offert, s'il se joue dans les 24 h et n'a pas commencé ; sinon None."""
    if not DECALAGE_X:                                   # 982 : décalages retirés du site (rejeu : ils ne tiennent pas)
        return None
    if cf is None:
        return None
    try:
        brut = cf.get(CLE_DECALAGE)
        e = (json.loads(brut) if brut else {}).get('offert')
    except (ValueError, TypeError, AttributeError):
        return None
    if not isinstance(e, dict) or e.get('circuit') not in CIRCUITS_PAGES:
        return None
    try:
        debut = dt.datetime.strptime(str(e['debut'])[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=dt.timezone.utc)
        n, ann = int(e['n']), float(e['ann'])
        float(e['reel'])
    except (KeyError, ValueError, TypeError):
        return None
    if not (maintenant < debut <= maintenant + dt.timedelta(hours=24)):
        return None
    ph = _phrase_decalage(e)
    if not ph:
        return None
    a = _fr_nb(ann) + ' %'
    co = 'co' + 'te'
    annonce = f"La {co} n'en annonce que {a}." if e.get('sens') == '+' else f'La {co} en annonce {a}.'
    h = debut.astimezone(PARIS)
    adv = str(e.get('adv') or '').split()[-1:] or ['']
    joue = "Aujourd'hui" if h.date() == maintenant.astimezone(PARIS).date() else 'Demain'
    return (f'📊 Décalage du jour : {ph}. {annonce} {n} matchs.\n'
            f"{joue}, {h.hour} h {h.minute:02d} : face à {adv[0]} ({e.get('tournoi') or ''}).\n\n"
            f'Tous les décalages du jour : {SITE}/?source=x#decalages')


def lire_json_url(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'GameSetAlgo-post/1.0 (bot)', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))


def donnees(racine):
    def depot():
        try:
            with open(os.path.join(racine, 'algo', 'donnees.json'), encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}
    try:
        site = lire_json_url(SITE + '/site.json')
    except Exception:  # noqa: BLE001 — secours : le fichier du dépôt
        d = depot()
        return d, d
    try:
        plus = lire_json_url(SITE + '/site_plus.json')
    except Exception:  # noqa: BLE001
        plus = depot()
    return site, plus


def envoyer_telegram(texte):
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not (tok and chat):
        return False
    import urllib.parse
    try:
        corps = urllib.parse.urlencode({'chat_id': chat, 'text': texte, 'disable_web_page_preview': 'true'}).encode()
        with urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', data=corps, timeout=20) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


# 884 : le chiffre du circuit du vendredi — (circuit, tranche, Grand Chelem ? True / False / None = tout, texte)
THEMES_CIRCUIT = (
    ('ATP', 0, None, "🎾 Sur le circuit ATP, un favori à une cote de 1,01–1,25 gagne {r} de ses matchs. Sa cote annonçait {a}.\n\n"
                     "{n} matchs depuis 2010. Une info, pas un conseil.\n\nLe bilan de chaque joueur face à ses cotes : {site}"),
    ('ATP', 6, None, "📉 Les gros outsiders ATP, à une cote de 5,00 et plus, gagnent {r} du temps. Leur cote annonçait {a}.\n\n"
                     "{n} matchs depuis 2010. Une info, pas un conseil.\n\nLe détail joueur par joueur : {site}"),
    ('ATP', 0, True, "🏆 En Grand Chelem, un favori ATP à 1,01–1,25 gagne {r} de ses matchs (sa cote annonçait {a}). Ailleurs sur le "
                     "circuit : {r2}.\n\nEn 5 sets, le favori surprend moins. {n} matchs depuis 2010.\n\n{site}"),
    ('WTA', 2, None, "🎾 WTA : une favorite à une cote de 1,50–1,80 gagne {r} de ses matchs. Sa cote annonçait {a}.\n\n"
                     "{n} matchs depuis 2010. Une info, pas un conseil.\n\nLe bilan de chaque joueuse : {site}"),
    ('ATP', 3, None, "⚖️ Une cote de 1,80–2,20 sur le circuit ATP, c'est presque pile ou face : {r} de victoires, pour {a} annoncé.\n\n"
                     "Au milieu, les cotes sont justes. C'est aux extrêmes que ça bouge. {n} matchs.\n\n{site}"),
    ('WTA', 1, True, "🏆 En Grand Chelem, une favorite WTA à 1,25–1,50 gagne {r} de ses matchs (sa cote annonçait {a}). Ailleurs sur "
                     "le circuit : {r2}.\n\n{n} matchs depuis 2010. Une info, pas un conseil.\n\n{site}"),
)


def _fr1(x):
    return f'{x:.1f}'.replace('.', ',') + ' %'


def _milliers(n):
    return f'{n:,}'.replace(',', ' ')


def stats_circuit(brut, circuit, i, gc=None):
    """(matchs, victoires, % réel, % annoncé) des joueurs dont la cote de fin tombe dans la tranche i, sur un circuit ;
    gc : True = Grands Chelems seulement, False = hors Grands Chelems, None = tout. None sous 1 000 matchs."""
    import bilan_cotes as BCM
    n = v = 0
    att = 0.0
    for x in brut:
        if x[1] != circuit or (gc is not None and BCM.est_gc(x[8] if len(x) > 8 else '') != gc):
            continue
        cw, cl = x[4], x[5]
        pw = (1 / cw) / (1 / cw + 1 / cl)
        for c, g, p in ((cw, 1, pw), (cl, 0, 1 - pw)):
            if BCM.tranche(c) == i:
                n += 1
                v += g
                att += p
    return (n, v, 100 * v / n, 100 * att / n) if n >= 1000 else None


def post_circuit(racine, jour):
    """884 : le vendredi, un chiffre du circuit (un thème par semaine, à tour de rôle). None sinon."""
    d = dt.date.fromisoformat(jour)
    if d.weekday() != 4:
        return None
    import bilan_cotes as BCM
    brut = BCM.lire_source(os.path.join(racine, 'historique', 'tennis_data.csv.gz'))
    if not brut:
        return None
    circ, i, gc, modele = THEMES_CIRCUIT[d.isocalendar()[1] % len(THEMES_CIRCUIT)]
    x = stats_circuit(brut, circ, i, gc)
    if not x:
        return None
    r2 = ''
    if gc:
        y = stats_circuit(brut, circ, i, False)
        if not y:
            return None
        r2 = _fr1(y[2])
    t = modele.format(r=_fr1(x[2]), a=_fr1(x[3]), n=_milliers(x[0]), r2=r2, site=SITE)
    return t if longueur_x(t) <= 280 else None


def passage(racine, cf, maintenant=None, envoyer=envoyer_telegram, journal=print):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    local = maintenant.astimezone(PARIS)
    jour, hier = local.date().isoformat(), (local.date() - dt.timedelta(days=1)).isoformat()
    if local.hour < HEURE_POST:
        journal(f'post X tennis : avant {HEURE_POST} h, rien à faire')
        return 'tot'
    etat = {}
    if cf is not None:
        try:
            brut = cf.get(CLE_ETAT)
            etat = json.loads(brut) if brut else {}
        except (ValueError, TypeError):
            etat = {}
    if etat.get('jour') != jour:
        etat = {'jour': jour}
    jd = local.date()
    attendus = (['prono', 'bilan'] + (['challenger'] if jd.weekday() == 0 else []) + (['nerfs'] if jd.weekday() == 2 else [])   # 710
                + (['circuit'] if jd.weekday() == 4 else [])   # 884
                + (['fil'] if jd.weekday() == 6 and jd >= fils_x.DEBUT else []))   # 698
    if all(etat.get(k) for k in attendus) and (etat.get('decalage') or not post_decalage(cf, maintenant)):   # 898
        journal("post X tennis : déjà envoyé aujourd'hui")
        return 'deja'
    site, plus = donnees(racine)
    # 698 : le fil de la semaine (dimanche), un message à part : un bloc par tweet
    if 'fil' in attendus and not etat.get('fil'):
        f = fils_x.fil_de_la_semaine(plus.get('bilan') or site.get('bilan'), jd)
        if f and envoyer(f"🧵 Fil X de la semaine — « {f[0]} » ({len(f[1])} tweets, à poster en fil, dans l'ordre)\n\n"
                         + '\n\n— — —\n\n'.join(f[1])):
            etat['fil'] = True
            journal('post X tennis : fil de la semaine envoyé au Telegram privé')
    # chacun des brouillons part dès qu'il est prêt, une seule fois par jour
    neufs = [(k, p) for k, p in (('prono', None if etat.get('prono') else post_pronostic(site, jour, maintenant)),
                                 ('bilan', None if etat.get('bilan') else post_bilan(plus, site, hier)),
                                 ('challenger', None if etat.get('challenger') or 'challenger' not in attendus else post_challenger(plus, site, jour)),
                                 ('nerfs', None if etat.get('nerfs') or 'nerfs' not in attendus else post_nerfs(racine, jour)),
                                 ('circuit', None if etat.get('circuit') or 'circuit' not in attendus else post_circuit(racine, jour)),
                                 ('decalage', None if etat.get('decalage') else post_decalage(cf, maintenant)))   # 898
             if p]
    if not neufs:
        if etat.get('fil') and cf is not None:
            etat['le'] = maintenant.isoformat()
            cf.put(CLE_ETAT, json.dumps(etat).encode())
        journal("post X tennis : rien de nouveau (match offert du jour ou bilan d'hier pas encore prêt)")
        return 'rien'
    texte = ('📝 Brouillon' + ('s' if len(neufs) > 1 else '') + ' pour X (tennis) — à copier-coller\n\n'
             + '\n\n— — —\n\n'.join(brouillon_x(p, QUESTIONS_X.get(k)) for k, p in neufs))   # 897 : lien en réponse
    if not envoyer(texte):
        journal('::warning::post X tennis : envoi Telegram impossible')
        return 'echec'
    for k, _ in neufs:
        etat[k] = True
    etat['le'] = maintenant.isoformat()
    if cf is not None:
        cf.put(CLE_ETAT, json.dumps(etat).encode())
    journal(f"post X tennis : {', '.join(k for k, _ in neufs)} envoyé au Telegram privé")
    return 'envoye'


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..')
    sys.path.insert(0, ICI)
    try:
        import r2_io
        cf = r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        cf = None
    if cf is None:                                          # sans mémoire du jour, on enverrait à chaque passage
        print('::warning::post X tennis : coffre R2 indisponible, rien envoyé')
        return 0
    passage(racine, cf)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
