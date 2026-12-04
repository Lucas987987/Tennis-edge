#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ia_arena.py — deux IA jouent l'Arena (04/12/2026, paquet 690, Lucas : « une IA qui regarde les matchs pour construire
son propre avis » → version réaliste : une IA qui LIT l'actualité ; « Haiku contre Sonnet » → les deux, côte à côte).

Chaque jour, pour les 5 matchs de tennis du défi (site.json → defi), « 🤖 Haiku » (claude-haiku-5-5) et « 🤖 Sonnet »
(claude-sonnet-5-5) cherchent l'actualité récente des deux joueurs (blessures, forfaits, abandons, résultats de la
semaine, enchaînement de matchs, voyage, surface) avec la recherche web de l'API Claude, puis choisissent un vainqueur
avec deux raisons courtes. Leur choix est écrit AVANT le match (au moins MARGE_MIN minutes avant le début) dans leur
fiche de joueur de l'Arena (arena/u/ia_haiku.json, arena/u/ia_sonnet.json, marquées « ia ») et noté comme celui des
humains. Les raisons vont dans arena/ia/<jour>.json, montrées une fois le match commencé (comme le choix de l'algo).

Garde-fous :
  • jamais de cotes ni de pronostics d'autrui : les sites de paris, de cotes et de pronostics sont BLOQUÉS dans la
    recherche (BLOQUES), et la consigne l'interdit — sinon l'IA recopierait l'avis des autres au lieu de lire les faits ;
  • l'IA ne touche JAMAIS au % de l'algo ; elle ne compte ni dans la « foule » des humains, ni pour le lot du mois ;
  • coût borné : MAX_RECHERCHES recherches et MAX_TOKENS jetons de réponse par match, 5 matchs par modèle et par jour
    (≈ 2 $/mois Haiku, ≈ 7 $/mois Sonnet) ; Lucas pose en plus un plafond de dépenses sur la Console.
  • la clé (ANTHROPIC_API_KEY, secret du dépôt) n'est jamais écrite ni affichée. Sans clé : rien ne se passe.

Usage : python scripts/ia_arena.py      (R2 : R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_ENDPOINT ; ANTHROPIC_API_KEY)
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
API = 'https://api.anthropic.com/v1/messages'
MODELES = (('ia_haiku', 'claude-haiku-5-5', '🤖 Haiku'), ('ia_sonnet', 'claude-sonnet-5-5', '🤖 Sonnet'))
# 04/12/2026 (2e passage : Haiku arrêté « max_tokens » sans un mot) — sur les modèles 5.5, la réflexion est active par
# défaut et compte dans max_tokens. Haiku 5.5 l'accepte désactivée (thinking « disabled », effort par défaut) : il lit et
# répond directement. Sonnet 5.5 refuse « disabled » : il garde sa réflexion, avec plus de place pour répondre.
REGLAGES = {'claude-haiku-5-5': {'max_tokens': 1200, 'thinking': {'type': 'disabled'}},
            'claude-sonnet-5-5': {'max_tokens': 4000}}
PRIX = {'claude-haiku-5-5': (0.10, 0.50), 'claude-sonnet-5-5': (2.0, 10.0)}     # $ par million de jetons (entrée, sortie)
PRIX_RECHERCHE = 0.01
MAX_RECHERCHES, MAX_TOKENS, MAX_MATCHS, MARGE_MIN, GARDE_J = 2, 1200, 5, 20, 120
# 04/12/2026 (1er passage : Haiku 4 échecs sur 4, coût ≈ 2 fois l'estimation) : 2 recherches au lieu de 3, plus de place
# pour la réponse, une relance SANS recherche quand le JSON manque (l'IA reprend son propre texte, presque gratuit),
# et au plus MAX_ESSAIS tentatives payantes par match (un échec n'est plus repayé à chaque passage).
MAX_ESSAIS = 2
SITE_R2 = 'site/algo/site.json'
BLOQUES = ['gamesetalgo.com', 'courtvaluetennis.com', 'oddsportal.com', 'oddschecker.com', 'betexplorer.com', 'tennisexplorer.com',
           'flashscore.com', 'flashscore.fr', 'sofascore.com', 'pinnacle.com', 'bet365.com', 'betfair.com', 'williamhill.com',
           'bwin.com', 'unibet.fr', 'unibet.com', 'betclic.fr', 'winamax.fr', 'parionssport.fdj.fr', 'zebet.fr', 'pmu.fr',
           'sportytrader.com', 'pronosoft.com', 'forebet.com', 'predictz.com', 'olbg.com', 'betshoot.com', 'tipstrr.com',
           'pickswise.com', 'covers.com', 'sportsgambler.com', 'oddsshark.com', 'tennistonic.com', 'tennisabstract.com',
           'tennispredict.com', 'betensured.com', 'tipsterarea.com', 'vitibet.com', 'oddstrader.com']
SYSTEME = ("Tu joues l'Arena de Game Set Algo : tu choisis le vainqueur d'un match de tennis AVANT qu'il commence, à partir "
           "des FAITS récents sur les deux joueurs. Cherche leur actualité des deux dernières semaines : blessures, forfaits, "
           "abandons, résultats et scores récents, enchaînement de matchs, voyage, changement de surface, déclarations. "
           "N'utilise JAMAIS de cotes, de sites de paris, ni les pronostics d'autres personnes ou d'autres algorithmes : "
           "seulement des faits. Si tu trouves peu de choses, dis-le et choisis quand même. Réponds UNIQUEMENT par un objet "
           "JSON, en français : {\"choix\": \"home\" ou \"away\", \"confiance\": entier de 50 à 95, \"raisons\": [une ou deux "
           "phrases factuelles de 30 mots au plus chacune, complètes, sans nom de site de paris]}.")


def demande(m):
    return (f"Match : {m['home']} (home) contre {m['away']} (away). Tournoi : {m.get('tournoi') or '?'} "
            f"({m.get('circuit') or '?'}), début {str(m.get('debut_utc') or m.get('debut'))[:16].replace('T', ' ')} UTC. "
            "Quel joueur gagne ? JSON seulement.")


RAISON_MAX = 400


def couper(t, n=RAISON_MAX):
    """04/12/2026 (Lucas : « le texte n'est pas complet ») — jamais au milieu d'un mot : à la fin de la dernière phrase
    entière si possible, sinon au dernier espace, avec « … »."""
    t = ' '.join(t.split())
    if len(t) <= n:
        return t
    x = t[:n]
    k = max(x.rfind('. '), x.rfind(' ; '), x.rfind(' : '))
    if k >= n // 2:
        return x[:k + 1].rstrip(' ;:') if x[k] == '.' else x[:k].rstrip() + '…'
    return x[:x.rfind(' ')].rstrip(' ,;:(') + '…'


def lire_reponse(r):
    """Le dernier objet JSON du texte de la réponse → {c, confiance, raisons} ou None."""
    txt = ''.join(b.get('text', '') for b in (r or {}).get('content') or [] if b.get('type') == 'text')
    txt = re.sub(r'```(?:json)?', '', txt)
    for brut in reversed(re.findall(r'\{[^{}]*\}', txt, re.S)):
        try:
            x = json.loads(brut)
        except ValueError:
            continue
        c = str(x.get('choix', '')).strip().lower()
        if c not in ('home', 'away'):
            continue
        try:
            conf = max(50, min(95, int(x.get('confiance', 50))))
        except (TypeError, ValueError):
            conf = 50
        raisons = [couper(str(s).strip()) for s in (x.get('raisons') or []) if str(s).strip()][:2]
        return {'c': c, 'confiance': conf, 'raisons': raisons}
    return None


def cout(modele, usage):
    pe, ps = PRIX.get(modele, (0, 0))
    u = usage or {}
    rech = ((u.get('server_tool_use') or {}).get('web_search_requests')) or 0
    return (u.get('input_tokens', 0) * pe + u.get('output_tokens', 0) * ps) / 1e6 + rech * PRIX_RECHERCHE, rech


def appeler(cle, modele, m, ouvrir=urllib.request.urlopen):
    R_ = REGLAGES.get(modele, {'max_tokens': MAX_TOKENS})
    corps = {'model': modele, **R_, 'system': SYSTEME, 'messages': [{'role': 'user', 'content': demande(m)}],
             'tools': [{'type': 'web_search_20250305', 'name': 'web_search', 'max_uses': MAX_RECHERCHES, 'blocked_domains': BLOQUES}]}
    r = _poster(cle, corps, ouvrir, modele)
    if r is None:
        return None, None
    usage = dict(r.get('usage') or {})
    rep = lire_reponse(r)
    if rep is None:
        # relance SANS outil : l'IA ne reçoit que son propre texte (pas les pages lues) et doit rendre le JSON
        txt = ''.join(b.get('text', '') for b in r.get('content') or [] if b.get('type') == 'text').strip()
        print(f"   {modele} : pas de JSON (arrêt « {r.get('stop_reason')} », {len(txt)} caractères) → relance sans recherche")
        corps2 = {'model': modele, **R_, 'system': SYSTEME, 'messages': [
            {'role': 'user', 'content': demande(m)},
            {'role': 'assistant', 'content': txt or "Je n'ai pas trouvé d'actualité utile sur ces deux joueurs."},
            {'role': 'user', 'content': 'Donne maintenant ta réponse finale : uniquement le JSON demandé, rien d’autre.'}]}
        r2 = _poster(cle, corps2, ouvrir, modele)
        if r2 is not None:
            rep = lire_reponse(r2)
            for k in ('input_tokens', 'output_tokens'):
                usage[k] = usage.get(k, 0) + (r2.get('usage') or {}).get(k, 0)
    return rep, usage


def _poster(cle, corps, ouvrir, modele):
    req = urllib.request.Request(API, data=json.dumps(corps).encode(), method='POST',
                                 headers={'x-api-key': cle, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'})
    try:
        with ouvrir(req, timeout=120) as f:
            return json.loads(f.read().decode())
    except urllib.error.HTTPError as e:                  # le corps d'erreur ne contient jamais la clé
        print(f'   {modele} : erreur HTTP {e.code}')
    except Exception as e:  # noqa: BLE001
        print(f'   {modele} : {type(e).__name__}')
    return None


def t_utc(m):
    s = str(m.get('debut_utc') or m.get('debut') or '')
    try:
        t = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def jouer(defi, fiches, raisons, cle, maintenant, appel=appeler):
    """Choix des deux IA pour les matchs du défi pas encore commencés. Modifie fiches et raisons ; rend le bilan."""
    jour = (defi or {}).get('jour')
    bilan = {}
    matchs = [m for m in ((defi or {}).get('matchs') or []) if m.get('uid') and (m.get('sport') or 'tennis') == 'tennis'][:MAX_MATCHS]
    limite = (maintenant - dt.timedelta(days=GARDE_J)).date().isoformat()
    for ident, modele, pseudo in MODELES:
        f = fiches.setdefault(ident, {})
        f.update({'pseudo': pseudo, 'ia': True, 'modele': modele})
        f.setdefault('cree', maintenant.isoformat(timespec='seconds'))
        ch = f.setdefault('choix', {})
        for k in [k for k, x in ch.items() if str(x.get('jour') or '') < limite]:
            del ch[k]
        b = bilan.setdefault(ident, {'choisis': 0, 'deja': 0, 'trop_tard': 0, 'echecs': 0, 'abandonnes': 0, 'recherches': 0, 'cout': 0.0})
        essais = f.setdefault('essais', {})
        for k in [k for k in essais if k[:10] < limite]:
            del essais[k]
        for m in matchs:
            if m['uid'] in ch:
                b['deja'] += 1
                continue
            if essais.get(m['uid'], 0) >= MAX_ESSAIS:                # déjà tenté (et payé) assez : on laisse ce match
                b['abandonnes'] += 1
                continue
            t = t_utc(m)
            if not t or (t - maintenant).total_seconds() < MARGE_MIN * 60:
                b['trop_tard'] += 1
                continue
            essais[m['uid']] = essais.get(m['uid'], 0) + 1
            rep, usage = appel(cle, modele, m)
            c_, rech = cout(modele, usage)
            b['cout'] += c_
            b['recherches'] += rech
            if not rep:
                b['echecs'] += 1
                continue
            ch[m['uid']] = {'c': rep['c'], 'le': maintenant.isoformat(timespec='seconds'), 'jour': jour, 'p': False}
            raisons.setdefault(m['uid'], {})[ident] = {'c': rep['c'], 'confiance': rep['confiance'], 'raisons': rep['raisons']}
            b['choisis'] += 1
    return bilan


def main():
    cle = os.environ.get('ANTHROPIC_API_KEY', '').strip()
    if not cle:
        print('ANTHROPIC_API_KEY absent : les IA ne jouent pas aujourd\'hui (secret du dépôt à créer).')
        return 0
    sys.path.insert(0, ICI)
    import r2_io
    r2 = r2_io.client()
    site = json.loads(r2.get(SITE_R2) or b'{}')
    defi = site.get('defi') or {}
    if not defi.get('matchs'):
        print('pas de défi du jour')
        return 0
    maintenant = dt.datetime.now(dt.timezone.utc)
    fiches, etags = {}, {}
    for ident, _, _ in MODELES:
        x = r2.get_with_etag(f'arena/u/{ident}.json')
        fiches[ident], etags[ident] = (json.loads(x[0]), x[1]) if x else ({}, None)
    k_r = f"arena/ia/{defi['jour']}.json"
    x = r2.get_with_etag(k_r)
    raisons, etag_r = (json.loads(x[0]), x[1]) if x else ({}, None)
    bilan = jouer(defi, fiches, raisons, cle, maintenant)
    for ident, _, _ in MODELES:
        data = json.dumps(fiches[ident], ensure_ascii=False).encode()
        r2.put(f'arena/u/{ident}.json', data, content_type='application/json', **({'if_match': etags[ident]} if etags[ident] else {'create_only': True}))
    r2.put(k_r, json.dumps(raisons, ensure_ascii=False).encode(), content_type='application/json',
           **({'if_match': etag_r} if etag_r else {'create_only': True}))
    total = 0.0
    for ident, b in bilan.items():
        total += b['cout']
        print(f"{ident} : {b['choisis']} choisis, {b['deja']} déjà faits, {b['trop_tard']} trop tard, {b['echecs']} échecs, {b['abandonnes']} laissés · "
              f"{b['recherches']} recherches · ≈ {b['cout']:.3f} $")
    print(f'coût du passage ≈ {total:.3f} $')
    return 0


if __name__ == '__main__':
    sys.exit(main())
