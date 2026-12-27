#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/post_offerts.py — LE POST DU MATIN, BASKET (08/12/2026, paquet 765, Lucas : « publier les 2 matchs offerts chaque
matin sur X et Telegram, comme au tennis »).

Comme au tennis (scripts/post_x_tennis.py, tennis_de_table/pronostics_tt.py « post du jour ») : chaque matin, après 8 h
(Paris), deux brouillons prêts à copier-coller arrivent sur le Telegram PRIVÉ de Lucas (TELEGRAM_TOKEN, TELEGRAM_CHAT_ID,
envoi par simulateur/telegram_envoi.py) — rien n'est publié tout seul :
  1. le post X (280 caractères au plus ; un lien compte 23, un émoji 2, comme scripts/carte_bilan_x.py) ;
  2. le post plus complet pour le canal Telegram.
Contenu : les matchs offerts du jour (heure de Paris, équipes, le favori de l'algo et son %, le score attendu, le joueur
le plus attendu aux points — « s'il joue », les compositions ne sont pas connues avant le match), puis, s'il y a eu des
matchs la veille, le bilan de la veille sur les % PUBLIÉS avant chaque match (p_publie, figé par basket/previsions.py),
et l'adresse de la page. Sans match offert aujourd'hui : le bilan de la veille seul s'il existe, sinon pas de post.

Source : site/algo/basket.json au coffre R2 (écrit par basket/previsions.py, 4 passages par jour). Le post attend le
passage du matin (genere_le du jour, heure de Paris) : sinon « attente », et le passage suivant du workflow réessaie.
État (une fois par jour, par brouillon) : prive/basket/post_matin.json dans R2. Sans coffre : rien n'est envoyé.
Jamais de conseil, jamais de prix : un garde-fou (MOTS_INTERDITS) refuse d'envoyer un texte qui en parlerait.
Le journal (public) n'affiche que ce qui a été fait, jamais le texte ni un secret.

1022 (15/12/2026, Lucas : « la NBA, un moteur de flux ») — LE POST DU MATIN, NBA : --nba. Règle écrite avant :
  * source site/algo/nba.json (basket/nba/previsions_nba.py) ; état à part : prive/basket/post_matin_nba.json ;
  * les matchs : ceux marqués « offert », à venir, avec un %, qui commencent dans les 24 h qui suivent le post (la NBA
    se joue la nuit, heure de Paris : « les matchs offerts de la nuit ») ;
  * le bilan : les matchs commencés dans les 24 h avant le post, jugés sur le % PUBLIÉ avant le match (p_publie) ;
  * l'algo NBA est en rodage : le post Telegram le dit, avec le bilan depuis le lancement s'il existe ;
  * noms courts sur X (« Lakers »), noms complets sur Telegram ; adresse : /nba ;
  * fraîcheur : le fichier NBA doit avoir été écrit dans les 18 h ; sinon « attente » ;
  * mêmes garde-fous que l'Europe (mots interdits, une fois par jour, rien de publié tout seul).

Usage : python basket/post_offerts.py              (envoi, une fois par jour)
        python basket/post_offerts.py --nba        (le post NBA, une fois par jour)
        python basket/post_offerts.py --essai [basket.json local]   (affiche les deux textes, n'envoie rien, ne note rien)
        python basket/post_offerts.py --essai --nba [nba.json local]
"""
import datetime as dt
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
PARIS = ZoneInfo('Europe/Paris')
SITE = 'https://gamesetalgo.com'
PAGE = SITE + '/basket'
CLE_DOC = 'site/algo/basket.json'              # le fichier complet : les matchs offerts y portent « offert »
CLE_ETAT = 'prive/basket/post_matin.json'      # {'jour', 'x', 'telegram', 'le'} — comme prive/tennis/post_x.json
HEURE_POST = 8                                 # heure de Paris à partir de laquelle le post part
LIMITE_X = 280
QUESTIONS_X = {'x': 'Et toi, qui gagne ce soir ?', 'mardi': 'Ça t’étonne ?'}   # 897 : les brouillons X (pas le Telegram public)
COMPS = {'E': 'EuroLeague', 'U': 'EuroCup'}
URL = re.compile(r'https?://\S+')
# Mots qui n'ont rien à faire dans un texte public du basket (aucun prix, aucun conseil). Mots entiers : « Paris »
# (Paris Basketball, heure de Paris) n'est pas « pari ».
MOTS_INTERDITS = ('cote', 'cotes', 'pari', 'parier', 'pariez', 'marché', 'marchés', 'marche', 'pinnacle', 'value', 'mise',
                  'mises', 'miser', 'misez', 'bookmaker', 'bookmakers')
_INTERDIT = re.compile(r'(?<![\wÀ-ÿ])(' + '|'.join(MOTS_INTERDITS) + r')(?![\wÀ-ÿ])', re.I)


# ------------------------------------------------------------------------------------------------- petits outils
def longueur_x(texte):
    """Longueur comptée par X : un lien vaut 23, un émoji 2 (même calcul que scripts/carte_bilan_x.py)."""
    t = URL.sub('x' * 23, texte)
    return len(t) + sum(1 for ch in t if ord(ch) >= 0x1F000)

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


def brouillon_x(texte, question=None, limite=LIMITE_X):
    """Le texte envoyé sur le Telegram privé : le post, puis la réponse à mettre dessous (897). 1070 (18/12/2026, Lucas :
    « la même chose pour le basket européen ») : `limite` (280 par défaut, inchangé) — les posts longs du bilan des
    joueurs gardent leur question de fin."""
    post, rep = scinder_x(texte, question, limite)
    if rep:
        rep += '\n' + ESSAI_X                                    # 944 : l'offre du compte gratuit, dans la réponse avec le lien
    return post + (f'\n\n↪️ En réponse sous ton post (le lien) :\n{rep}' if rep else '')


ESSAI_X = "🎁 Compte gratuit : 3 jours d'accès Plus offerts, sans carte bancaire ni abonnement à activer."
# 1136 (27/12/2026, Lucas : « faudra le mettre aussi dans des messages X ») : dans la réponse de certains posts (question du midi,
# résultats du foot), pas de tous : la même ligne sous chaque post lasserait.
VESTIAIRE_X = "💬 Les matchs offerts et les vidéos du jour, sur Telegram : t.me/VestiaireAlgo"


def mots_interdits(texte):
    """Les mots interdits trouvés dans le texte (liste vide : le texte peut partir)."""
    return sorted({m.group(1).lower() for m in _INTERDIT.finditer(texte or '')})


def titre(s):
    """« REAL MADRID » → « Real Madrid » (même règle que la page : algo/basket.html, fonction titre)."""
    return re.sub(r"(^|[\s\-'’.])\S", lambda m: m.group(0).upper(), str(s or '').strip().lower())


def nom_joueur(n, court=False):
    """« NUNN, KENDRICK » → « Kendrick Nunn » (court, pour X : « Nunn »), comme nomJ de la page."""
    p = [x.strip() for x in str(n or '').split(',')]
    if len(p) > 1 and p[0] and p[1]:
        return titre(p[0]) if court else titre(p[1]) + ' ' + titre(p[0])
    return titre(p[0])


def fr(x):
    """17.4 → « 17,4 » ; 17.0 → « 17 »."""
    return f'{float(x):.1f}'.replace('.0', '').replace('.', ',')


def pc(p):
    return f'{int(round(round(float(p), 6)))} %'


def debut(m):
    try:
        d = dt.datetime.fromisoformat(str(m.get('debut')).replace('Z', '+00:00'))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone(PARIS)


def heure_fr(d):
    return f'{d.hour} h {d.minute:02d}'


def nombre(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


# ------------------------------------------------------------------------------------------------- ce qu'on publie
def offerts_du_jour(doc, jour):
    """Les matchs offerts qui se jouent aujourd'hui (heure de Paris), pas encore terminés, dans l'ordre des horaires.
    (« offert » reste posé 3 jours sur les matchs des jours passés, et peut désigner un jour à venir : on filtre.)"""
    L = []
    for m in doc.get('matchs') or []:
        d = debut(m)
        if m.get('offert') and m.get('statut') == 'a_venir' and nombre(m.get('p_dom')) and d and d.date().isoformat() == jour:
            L.append((d, str(m.get('id')), m))
    return [m for _, _, m in sorted(L, key=lambda x: x[:2])]


def favori(m):
    """(nom du favori de l'algo, son % de victoire)."""
    p = float(m['p_dom'])
    return (titre(m['dom']['nom']), p) if p >= 50 else (titre(m['ext']['nom']), 100 - p)


def score_attendu(m):
    """« 88-87 » : 1076 (18/12/2026, Lucas : « lorsqu'un % de matchs comme le 53-47, que ça ne fasse pas égalité sur
    le score proposé ») — jamais d'égalité, toujours dans le sens du % (basket/score_affiche.py, importé ici seulement :
    le reste du module garde zéro dépendance pour les workflows en checkout partiel)."""
    if nombre(m.get('score_dom')) and nombre(m.get('score_ext')):
        if ICI not in sys.path:
            sys.path.insert(0, ICI)
        try:
            import score_affiche as SA
        except ImportError:                     # checkout partiel sans le module : l'arrondi simple d'avant, jamais d'échec
            return f"{round(float(m['score_dom']))}-{round(float(m['score_ext']))}"
        return SA.texte(m)
    return None


def plus_attendu(m):
    """Le joueur le plus attendu aux points du match, les deux équipes confondues : (nom brut, équipe, points) ou None."""
    mieux = None
    for cote in ('dom', 'ext'):
        for j in (m.get('joueurs') or {}).get(cote) or []:
            s = (j.get('s') or {}).get('points')
            if isinstance(s, (list, tuple)) and s and nombre(s[0]) and j.get('nom') and (mieux is None or s[0] > mieux[2]):
                mieux = (j['nom'], titre(m[cote]['nom']), float(s[0]))
    return mieux


def bilan_veille(doc, hier):
    """{'n', 'ok'} des matchs joués la veille (heure de Paris), jugés sur le % PUBLIÉ avant le match ; None sans match."""
    n = ok = 0
    for m in doc.get('matchs') or []:
        d = debut(m)
        if (m.get('statut') != 'termine' or not d or d.date().isoformat() != hier or not nombre(m.get('p_publie'))
                or not nombre(m.get('pd')) or not nombre(m.get('pe')) or m['pd'] == m['pe']):
            continue
        n += 1
        ok += int((m['p_publie'] >= 50) == (m['pd'] > m['pe']))
    return {'n': n, 'ok': ok} if n else None


def bilan_lancement(doc):
    """{'n', 'ok', 'depuis'} depuis le lancement (bilan_direct de previsions.py : % publiés seulement) ; None sans match."""
    B = doc.get('bilan_direct') or {}
    n = sum(b.get('n', 0) for b in B.values() if isinstance(b, dict))
    ok = sum(b.get('ok', 0) for b in B.values() if isinstance(b, dict))
    return {'n': n, 'ok': ok, 'depuis': str(B.get('depuis') or '')} if n else None


def _phrase_bilan(b):
    if b['n'] == 1:
        return "Hier : 1 match, vainqueur " + ('trouvé.' if b['ok'] else 'manqué.')
    return f"Hier : {b['ok']} vainqueur{'s' if b['ok'] > 1 else ''} trouvé{'s' if b['ok'] > 1 else ''} sur {b['n']} matchs."


def _tete(n):
    return '🏀 Basket · ' + ('le match offert du jour' if n == 1 else f'les {n} matchs offerts du jour')


def post_x(doc, jour, hier):
    """Le post X (≤ 280), ou None (ni match offert aujourd'hui, ni bilan de la veille). Trop long : le joueur part
    d'abord, puis le bilan, puis le score attendu — les matchs, les % et le lien restent."""
    O, b = offerts_du_jour(doc, jour), bilan_veille(doc, hier)
    if not O and not b:
        return None
    if not O:
        return '\n'.join(["🏀 Basket · le bilan d'hier", '', _phrase_bilan(b),
                          'Chaque % est publié avant le match, erreurs comprises :', PAGE])

    def texte(joueurs, bilan, score):
        L = [_tete(len(O)).replace('Basket · l', 'L')]          # « 🏀 Les 2 matchs offerts du jour » : chaque caractère compte
        for m in O:
            p = float(m['p_dom'])
            L += ['', f"{heure_fr(debut(m))} · {titre(m['dom']['nom'])} {pc(p)} – {pc(100 - p)} {titre(m['ext']['nom'])}"]
            sc, j = score_attendu(m) if score else None, plus_attendu(m) if joueurs else None
            bas = ([f'{sc} attendu'] if sc else []) + ([f'{nom_joueur(j[0], court=True)} {fr(j[2])} pts'] if j else [])
            if bas:
                L.append(' · '.join(bas))
        L += [''] + ([_phrase_bilan(b).replace(' matchs.', '.')] if bilan and b else []) + [PAGE]
        return '\n'.join(L)

    for essai in ((True, True, True), (False, True, True), (False, False, True), (False, False, False)):
        t = texte(*essai)
        if longueur_x(t) <= LIMITE_X:
            return t
    return None


def post_telegram(doc, jour, hier):
    """Le post complet pour le canal Telegram, ou None (ni match offert aujourd'hui, ni bilan de la veille)."""
    O, b = offerts_du_jour(doc, jour), bilan_veille(doc, hier)
    if not O and not b:
        return None
    L = [_tete(len(O)) if O else "🏀 Basket · le bilan d'hier"]
    for m in O:
        fav, pf = favori(m)
        sc, j = score_attendu(m), plus_attendu(m)
        L += ['', f"{COMPS.get(m.get('comp'), 'Basket')} · {heure_fr(debut(m))}",
              f"{titre(m['dom']['nom'])} – {titre(m['ext']['nom'])}",
              f"L'algo : {fav} à {pc(pf)}" + (f' · score attendu {sc}' if sc else '')]
        if j:
            L.append(f"Le plus attendu aux points : {nom_joueur(j[0])} ({j[1]}), {fr(j[2])} points s'il joue")
    if b:
        L += ['', _phrase_bilan(b)[:-1] + ' (sur les % publiés avant chaque match).']
        c = bilan_lancement(doc)
        if c and c['n'] > b['n']:
            try:
                depuis = ' (' + dt.date.fromisoformat(c['depuis'][:10]).strftime('%d/%m') + ')'
            except ValueError:
                depuis = ''
            L.append(f"Depuis le lancement{depuis} : {c['ok']} sur {c['n']}.")
    L += ['', "Toutes les prévisions, matchs et joueurs, erreurs comprises :", PAGE]
    return '\n'.join(L)


# ------------------------------------------------------------------------------------------------- NBA (1022)
CLE_DOC_NBA = 'site/algo/nba.json'
CLE_ETAT_NBA = 'prive/basket/post_matin_nba.json'
PAGE_NBA = SITE + '/nba'
FRAIS_NBA_H = 18
QUESTION_NBA = 'Et toi, qui gagne cette nuit ?'


def court(nom):
    """« Los Angeles Lakers » → « Lakers » (le nom de la franchise, comme sur l'accueil)."""
    t = titre(nom).split()
    return t[-1] if t else ''


def offerts_nuit(doc, maintenant):
    """Les matchs NBA offerts, à venir, qui commencent dans les 24 h, dans l'ordre des horaires."""
    L = []
    for m in doc.get('matchs') or []:
        d = debut(m)
        if (m.get('offert') and m.get('statut') == 'a_venir' and nombre(m.get('p_dom')) and d
                and maintenant <= d <= maintenant + dt.timedelta(hours=24)):
            L.append((d, str(m.get('id')), m))
    return [m for _, _, m in sorted(L, key=lambda x: x[:2])]


def bilan_nuit(doc, maintenant):
    """{'n', 'ok'} des matchs commencés dans les 24 h avant le post, jugés sur le % PUBLIÉ ; None sans match."""
    n = ok = 0
    for m in doc.get('matchs') or []:
        d = debut(m)
        if (m.get('statut') != 'termine' or not d or not (maintenant - dt.timedelta(hours=24) <= d < maintenant)
                or not nombre(m.get('p_publie')) or not nombre(m.get('pd')) or not nombre(m.get('pe')) or m['pd'] == m['pe']):
            continue
        n += 1
        ok += int((m['p_publie'] >= 50) == (m['pd'] > m['pe']))
    return {'n': n, 'ok': ok} if n else None


def _phrase_nuit(b):
    if b['n'] == 1:
        return 'La nuit dernière : 1 match, vainqueur ' + ('trouvé.' if b['ok'] else 'manqué.')
    return f"La nuit dernière : {b['ok']} vainqueur{'s' if b['ok'] > 1 else ''} trouvé{'s' if b['ok'] > 1 else ''} sur {b['n']}."


def _tete_nba(n):
    return '🏀 NBA · ' + ('le match offert de la nuit' if n == 1 else f'les {n} matchs offerts de la nuit')


def post_x_nba(doc, maintenant):
    """Le post X NBA (≤ 280), ou None (ni match offert cette nuit, ni bilan de la nuit dernière)."""
    O, b = offerts_nuit(doc, maintenant), bilan_nuit(doc, maintenant)
    if not O and not b:
        return None
    if not O:
        return '\n'.join(['🏀 NBA · le bilan de la nuit', '', _phrase_nuit(b),
                          'Chaque % est publié avant le match, erreurs comprises :', PAGE_NBA])

    def texte(joueurs, bilan, score):
        L = [_tete_nba(len(O))]
        for m in O:
            p = float(m['p_dom'])
            L += ['', f"{heure_fr(debut(m))} · {court(m['dom']['nom'])} {pc(p)} – {pc(100 - p)} {court(m['ext']['nom'])}"]
            sc, j = score_attendu(m) if score else None, plus_attendu(m) if joueurs else None
            bas = ([f'{sc} attendu'] if sc else []) + ([f'{nom_joueur(j[0], court=True)} {fr(j[2])} pts'] if j else [])
            if bas:
                L.append(' · '.join(bas))
        L += [''] + ([_phrase_nuit(b)] if bilan and b else []) + [PAGE_NBA]
        return '\n'.join(L)

    for essai_ in ((True, True, True), (False, True, True), (False, False, True), (False, False, False)):
        t = texte(*essai_)
        if longueur_x(t) <= LIMITE_X:
            return t
    return None


def post_telegram_nba(doc, maintenant):
    """Le post complet NBA pour le canal Telegram, ou None."""
    O, b = offerts_nuit(doc, maintenant), bilan_nuit(doc, maintenant)
    if not O and not b:
        return None
    L = [_tete_nba(len(O)) if O else '🏀 NBA · le bilan de la nuit']
    jour = maintenant.astimezone(PARIS).date()
    for m in O:
        fav, pf = favori(m)
        sc, j = score_attendu(m), plus_attendu(m)
        d = debut(m)
        L += ['', f"{'Cette nuit' if d.date() > jour or d.hour >= 22 else 'Ce soir'} · {heure_fr(d)} (heure de Paris)",
              f"{titre(m['dom']['nom'])} – {titre(m['ext']['nom'])}",
              f"L'algo : {fav} à {pc(pf)}" + (f' · score attendu {sc}' if sc else '')]
        if j:
            L.append(f"Le plus attendu aux points : {nom_joueur(j[0])} ({j[1]}), {fr(j[2])} points s'il joue")
    if b:
        L += ['', _phrase_nuit(b)[:-1] + ' (sur les % publiés avant chaque match).']
    c = bilan_lancement(doc)
    L += ['', "🧪 L'algo NBA est en rodage" + (f" : depuis le lancement, {c['ok']} vainqueurs trouvés sur {c['n']}." if c else '.')]
    L += ['', 'Toutes les prévisions NBA, matchs et joueurs, erreurs comprises :', PAGE_NBA]
    return '\n'.join(L)


def passage_nba(cf, maintenant=None, envoyer=None, journal=print):
    """Un passage du post NBA : 'tot', 'deja', 'attente', 'rien', 'interdit', 'echec' ou 'envoye'."""
    envoyer = envoyer or envoyer_telegram
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    jour = maintenant.astimezone(PARIS).date().isoformat()
    if maintenant.astimezone(PARIS).hour < HEURE_POST:
        journal(f'post NBA : avant {HEURE_POST} h, rien à faire')
        return 'tot'
    try:
        etat = json.loads(cf.get(CLE_ETAT_NBA) or b'{}')
    except (ValueError, TypeError):
        etat = {}
    if not isinstance(etat, dict) or etat.get('jour') != jour:
        etat = {'jour': jour}
    if etat.get('x') and etat.get('telegram'):
        journal("post NBA : déjà envoyé aujourd'hui")
        return 'deja'
    try:
        doc = json.loads(cf.get(CLE_DOC_NBA) or b'{}')
    except (ValueError, TypeError):
        doc = {}
    try:
        g = dt.datetime.fromisoformat(str(doc.get('genere_le')).replace('Z', '+00:00'))
        g = g if g.tzinfo else g.replace(tzinfo=dt.timezone.utc)
        frais = maintenant - dt.timedelta(hours=FRAIS_NBA_H) <= g <= maintenant + dt.timedelta(hours=1)
    except ValueError:
        frais = False
    if not frais:
        journal("post NBA : le fichier NBA n'est pas assez récent, on attend")
        return 'attente'
    textes = {'x': post_x_nba(doc, maintenant), 'telegram': post_telegram_nba(doc, maintenant)}
    if not textes['telegram']:
        journal('post NBA : ni match offert cette nuit, ni match la nuit dernière — pas de post')
        return 'rien'
    for k, t in textes.items():
        if t and mots_interdits(t):
            journal(f'::warning::post NBA : brouillon {k} retenu (mot interdit dans le texte)')
            return 'interdit'
    titres = {'x': '📝 Brouillon pour X (NBA) — à copier-coller',
              'telegram': '📝 Brouillon pour le canal Telegram (NBA) — à copier-coller'}
    partis = []
    for k in ('x', 'telegram'):
        if etat.get(k):
            continue
        if not textes[k]:
            journal('::warning::post NBA : post X trop long, non envoyé')
            etat[k] = True
            continue
        corps_ = brouillon_x(textes[k], QUESTION_NBA if 'offert' in textes[k] else 'Ça t’étonne ?') if k == 'x' else textes[k]
        if envoyer(titres[k] + '\n\n' + corps_):
            etat[k] = True
            partis.append(k)
    if partis or (etat.get('x') and etat.get('telegram')):
        etat['le'] = maintenant.isoformat()
        cf.put(CLE_ETAT_NBA, json.dumps(etat).encode())
    if not partis:
        journal('::warning::post NBA : envoi Telegram impossible')
        return 'echec'
    journal(f"post NBA : {', '.join(partis)} envoyé au Telegram privé")
    return 'envoye'


# ------------------------------------------------------------------------------------------------- envoi
def envoyer_telegram(texte):
    """Au Telegram PRIVÉ, par l'envoi commun du dépôt (simulateur/telegram_envoi.py : un échec n'affiche que le code HTTP)."""
    if not (os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID')):
        return False
    sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))
    import telegram_envoi
    return telegram_envoi.envoyer(texte) > 0


# 894 (12/12/2026, Lucas : « 4 » — un post X basket du mardi) : le MARDI, un troisième brouillon, une curiosité tirée des
# profils de matchs (pages_basket.py l'écrit au coffre privé : prive/basket/curiosites_x.json). Un thème par semaine, à
# tour de rôle (numéro de semaine), parmi ceux qui ont leurs 3 premiers. EuroLeague / EuroCup : « 9 sur 20 (45 %) » ;
# NBA : « 36 sur 68 », sans % (comme ses pages). Des résultats seulement, jamais un conseil.
CLE_CURIO_X = 'prive/basket/curiosites_x.json'
JOUR_MARDI = 1
THEMES_MARDI = (('E', 'mt_r'), ('N', 'mt_r'), ('E', 'serre'), ('N', 'serre'), ('E', 'prol'), ('N', 'b2b'), ('U', 'mt_r'),
                ('E', 'q4'), ('N', 'prol'), ('E', 'mt_v'), ('U', 'q4'), ('N', 'q4'))
TEXTES_MARDI = {
    'mt_r': ('🔄', "qui revient le plus souvent après avoir été mené à la pause ?", 'victoires sur'),
    'serre': ('⏱️', 'la meilleure dans les matchs serrés (5 points ou moins) ?', 'victoires sur'),
    'prol': ('➕', 'la meilleure en prolongation ?', 'victoires sur'),
    'q4': ('🔥', 'qui gagne le plus souvent le 4e quart-temps ?', 'fois sur'),
    'b2b': ('🔋', "la meilleure le lendemain d'un match ?", 'victoires sur'),
    'mt_v': ('🧱', 'la plus solide quand elle mène à la pause ?', 'victoires sur'),
}
NOMS_COMP = {'E': 'EuroLeague', 'U': 'EuroCup', 'N': 'NBA'}


def post_mardi(cx, jour):
    """Le brouillon X du mardi (≤ 280), ou None (autre jour, données absentes, trop long)."""
    d = dt.date.fromisoformat(jour)
    if d.weekday() != JOUR_MARDI or not isinstance(cx, dict):
        return None
    C = cx.get('c') or {}
    themes = [(c, t) for c, t in THEMES_MARDI if len((C.get(c) or {}).get(t) or []) == 3]
    if not themes:
        return None
    c, t = themes[d.isocalendar()[1] % len(themes)]
    (n1, v1, m1), (n2, v2, m2), (n3, v3, m3) = C[c][t]
    emo, q, sur = TEXTES_MARDI[t]
    pc_ = (lambda v, m: f' ({round(100 * v / m)} %)') if c != 'N' else (lambda v, m: '')
    url = SITE + ('/nba/curiosites' if c == 'N' else '/basket/curiosites')
    texte = (f'{emo} {NOMS_COMP[c]} : {q}\n\n{n1} : {v1} {sur} {m1}{pc_(v1, m1)}.\n'
             f'Derrière : {n2} ({v2}/{m2}) et {n3} ({v3}/{m3}).\n\n24 derniers mois. Toutes les curiosités : {url}')
    return texte if longueur_x(texte) <= LIMITE_X else None


def lire_cx(cf):
    try:
        return json.loads(cf.get(CLE_CURIO_X) or b'{}')
    except (ValueError, TypeError, AttributeError):
        return {}


def passage(cf, maintenant=None, envoyer=envoyer_telegram, journal=print):
    """Un passage du workflow : 'tot', 'deja', 'attente', 'rien', 'interdit', 'echec' ou 'envoye'."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    local = maintenant.astimezone(PARIS)
    jour, hier = local.date().isoformat(), (local.date() - dt.timedelta(days=1)).isoformat()
    if local.hour < HEURE_POST:
        journal(f'post basket : avant {HEURE_POST} h, rien à faire')
        return 'tot'
    try:
        etat = json.loads(cf.get(CLE_ETAT) or b'{}')
    except (ValueError, TypeError):
        etat = {}
    if not isinstance(etat, dict) or etat.get('jour') != jour:
        etat = {'jour': jour}
    mardi = None if etat.get('mardi') else post_mardi(lire_cx(cf), jour)   # 894
    if etat.get('x') and etat.get('telegram') and not mardi:
        journal("post basket : déjà envoyé aujourd'hui")
        return 'deja'
    try:
        doc = json.loads(cf.get(CLE_DOC) or b'{}')
    except (ValueError, TypeError):
        doc = {}
    try:
        g = dt.datetime.fromisoformat(str(doc.get('genere_le')).replace('Z', '+00:00'))
        frais = (g if g.tzinfo else g.replace(tzinfo=dt.timezone.utc)).astimezone(PARIS).date().isoformat() == jour
    except ValueError:
        frais = False
    if not frais:
        journal("post basket : le passage du matin du basket n'est pas encore arrivé au coffre, on attend")
        return 'attente'
    textes = {'x': post_x(doc, jour, hier), 'telegram': post_telegram(doc, jour, hier), 'mardi': mardi}
    if not textes['telegram'] and not mardi:
        journal("post basket : ni match offert aujourd'hui, ni match hier — pas de post")
        return 'rien'
    for k, t in textes.items():
        if t and mots_interdits(t):                           # garde-fou : jamais de prix ni de conseil dans un texte public
            journal(f'::warning::post basket : brouillon {k} retenu (mot interdit dans le texte)')
            return 'interdit'
    titres = {'x': '📝 Brouillon pour X (basket) — à copier-coller',
              'telegram': '📝 Brouillon pour le canal Telegram (basket) — à copier-coller',
              'mardi': '📝 Brouillon X du mardi (curiosité basket) — à copier-coller'}
    partis = []
    if not textes['telegram']:                                # 894 : un mardi sans match offert ni match la veille
        etat['x'] = etat['telegram'] = True
    for k in ('x', 'telegram', 'mardi'):
        if etat.get(k) or (k == 'mardi' and not mardi):
            continue
        if not textes[k]:                                     # post X impossible à tenir en 280 : le Telegram part quand même
            journal('::warning::post basket : post X trop long, non envoyé')
            etat[k] = True
            continue
        q = QUESTIONS_X.get(k) if (k != 'x' or 'offert' in textes[k]) else 'Ça t’étonne ?'   # 897 : bilan seul → autre question
        corps_ = brouillon_x(textes[k], q) if k in QUESTIONS_X else textes[k]   # 897 : lien en réponse (X seulement)
        if envoyer(titres[k] + '\n\n' + corps_):
            etat[k] = True
            partis.append(k)
    if partis or (etat.get('x') and etat.get('telegram')):
        etat['le'] = maintenant.isoformat()
        cf.put(CLE_ETAT, json.dumps(etat).encode())
    if not partis:
        journal('::warning::post basket : envoi Telegram impossible')
        return 'echec'
    journal(f"post basket : {', '.join(partis)} envoyé au Telegram privé")
    return 'envoye'


def essai(doc, maintenant=None, sortie=print):
    """--essai : affiche les deux textes du jour, sans rien envoyer ni noter."""
    local = (maintenant or dt.datetime.now(dt.timezone.utc)).astimezone(PARIS)
    jour, hier = local.date().isoformat(), (local.date() - dt.timedelta(days=1)).isoformat()
    x, t = post_x(doc, jour, hier), post_telegram(doc, jour, hier)
    if not t:
        sortie(f"post basket (essai, {jour}) : ni match offert aujourd'hui, ni match hier — pas de post")
        return 0
    sortie(f'--- X ({longueur_x(x)} / {LIMITE_X}) ---\n{x}' if x else '--- X : trop long, pas de post X ---')
    sortie(f'\n--- Telegram ---\n{t}')
    mauvais = mots_interdits((x or '') + '\n' + t)
    if mauvais:
        sortie('\n::warning::mots interdits : ' + ', '.join(mauvais))
        return 1
    return 0


def _coffre():
    sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
    try:
        import r2_io
        return r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        return None


def main(argv):
    args = argv[1:]
    nba = '--nba' in args
    if '--essai' in args:
        fichiers = [a for a in args if not a.startswith('--')]
        if fichiers:
            with open(fichiers[0], encoding='utf-8') as f:
                doc = json.load(f)
        else:
            cf = _coffre()
            if cf is None:
                print('post basket (essai) : coffre R2 indisponible — donner un fichier local')
                return 0
            doc = json.loads(cf.get(CLE_DOC_NBA if nba else CLE_DOC) or b'{}')
        if nba:
            maintenant = dt.datetime.now(dt.timezone.utc)
            x, t = post_x_nba(doc, maintenant), post_telegram_nba(doc, maintenant)
            print(f'--- X ({longueur_x(x)} / {LIMITE_X}) ---\n{x}' if x else '--- X : pas de post ---')
            print(f'\n--- Telegram ---\n{t}')
            return 1 if mots_interdits((x or '') + '\n' + (t or '')) else 0
        return essai(doc)
    cf = _coffre()
    if cf is None:                                            # sans mémoire du jour, on enverrait à chaque passage
        print('::warning::post basket : coffre R2 indisponible, rien envoyé')
        return 0
    if nba:
        passage_nba(cf)
    else:
        passage(cf)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
