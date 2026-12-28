#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/vestiaire.py — LE VESTIAIRE DE L'ALGO (27/12/2026, paquet 1136), le Telegram public t.me/VestiaireAlgo.

Lucas, 27/12/2026 : « J'ai ce groupe Telegram […] on peut le renommer », « Il faut partager un peu plus de vidéos sur YouTube »,
« il y a 2 matchs par jour gratuits pour le tennis, le foot et le basket », « ils viennent chercher déjà l'information ».

RÈGLE (écrite avant le code)
  MATCHS : seulement ceux déjà offerts en entier à tous sur le site, à venir (45 min au moins), dans les 24 h : tennis (match du
    jour et second offert), foot (« offerts »), EuroLeague / EuroCup et NBA (« offert »). Rien de réservé à Plus ne sort ici.
  CHAQUE LANCEMENT fait UNE seule chose, la première pas encore faite ce jour-là (heure de Paris), pour étaler la journée :
    1. « hier » : « IL L'AVAIT DIT — HIER », dès 9 h. 1143 (28/12/2026, Lucas : « ça va être relou si on envoie le récap global tous
       les jours […] là on voit quasiment pas le résultat d'hier » ; choix : le grand chiffre « hier, quand l'algo était sûr », et
       plus jamais le récap depuis le lancement dans ce message) : SEULEMENT LA JOURNÉE D'HIER (heure de Paris). Le grand chiffre :
       les favoris d'hier à SUR (70 %) ou plus, « X sur Y » (au moins SUR_MIN matchs ; sinon tous les matchs d'hier) ; puis tous
       les matchs d'hier et le détail par sport (le foot : l'issue la plus probable des trois, « 3 issues ») ; puis les trois
       favoris au plus haut % qui ont gagné et, TOUJOURS, celui au plus haut % qui a perdu. Le même modèle tous les jours, bons
       ou mauvais. Moins de MIN_HIER matchs jugés hier : rien.
    2. « infos » : « LES INFOS DU JOUR », dès 10 h (les fichiers du matin sont écrits) : tous les matchs offerts, le favori, son %.
    3. « info » : « L'INFO DU MATCH », dès 11 h, une par match offert, dans l'ordre des horaires, une par lancement. Les matchs qui ont déjà
       leur vidéo « l'algo rejoue le match » (match du jour de tennis, premier match offert du basket) n'en ont pas une seconde.
       L'INFO montrée, par une règle fixe : foot, la victoire du favori si elle fait 50 % ou plus, sinon le plus probable de « les
       deux équipes marquent » et « au moins 3 buts » s'il fait 50 % ou plus, sinon « au moins 2 buts » ; tennis et basket, le favori.
  Rien à faire : l'état le dit et le worker ne relance plus de la journée après 19 h.
  ENVOIS : le vestiaire (vidéo et texte), YouTube (Short) ; Instagram pour « infos » seulement. État par jour au coffre :
    prive/video/vestiaire.json. Un envoi raté n'empêche pas les autres ; une vidéo publiée quelque part n'est jamais refaite.
  MOTS : jamais de cote, de mise ni de conseil : un texte qui en contient n'est pas envoyé (MOTS_INTERDITS).
Usage : python scripts/vestiaire.py [racine]                          (une vidéo, puis fini)
        python scripts/vestiaire.py [racine] --essai hier|infos|info  (rendue dans videos/, rien d'envoyé)
        python scripts/vestiaire.py --envoyer FICHIER "légende"       (une vidéo déjà faite, dans le vestiaire)
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
for _d in (ICI, os.path.join(ICI, '..', 'basket')):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import post_offerts as PO  # noqa: E402
import video_question as VQ  # noqa: E402

CANAL = '@VestiaireAlgo'
LIEN = 'https://t.me/VestiaireAlgo'
NOM = "Le vestiaire de l'algo"
PHRASE = "L'info avant le match."                      # le slogan : à changer ici (et dans algo/, clé « ve_phrase »)
PARIS = VQ.PARIS
CLE_ETAT = 'prive/video/vestiaire.json'
DOCS = {'foot': 'site/algo/foot.json', 'basket': 'site/algo/basket.json', 'nba': 'site/algo/nba.json'}
MARGE = dt.timedelta(minutes=45)
HEURES = {'hier': 9, 'infos': 10, 'info': 11}
FRAIS = dt.timedelta(hours=30)
MIN_HIER, PAR_PAGE = 5, 3
MIN_TOTAL = 100                                       # 1137 : pas de total affiché sous 100 matchs jugés (1143 : plus utilisé ici)
SUR, SUR_MIN = 0.70, 3                                # 1143 : « quand l'algo était sûr » : 70 % ou plus, au moins 3 matchs hier
EMOJI = {'tennis': '🎾', 'foot': '⚽', 'basket': '🏀'}
MOTS_INTERDITS = PO.mots_interdits


def _d(x):
    try:
        d = dt.datetime.fromisoformat(str(x).replace('Z', '+00:00'))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def pc(p):
    return f'{int(round(100 * float(p)))} %'


def heure(d):
    x = d.astimezone(PARIS)
    return f'{x.hour} h {x.minute:02d}'


def _bon(d, maintenant):
    return d is not None and maintenant + MARGE <= d <= maintenant + dt.timedelta(hours=24)


# ───────────────────────────────────────────────────────────────────────────────── les matchs offerts
def offerts_tennis(site, maintenant):
    out = []
    for rang, cle in enumerate(('match_du_jour', 'match_offert')):
        uid = ((site or {}).get(cle) or {}).get('uid')
        m = next((x for x in (site or {}).get('matchs') or [] if uid and x.get('uid') == uid), None)
        d = _d((m or {}).get('debut_utc') or (m or {}).get('debut'))
        if not m or m.get('verrou') or m.get('circuit') == 'ITF' or not isinstance(m.get('p_home'), (int, float)) or not _bon(d, maintenant):
            continue
        p = float(m['p_home'])
        fav, pf = (m['home'], p) if p >= .5 else (m['away'], 1 - p)
        x = {'sport': 'tennis', 'id': str(uid), 'a': m['home'], 'b': m['away'], 'comp': m.get('tournoi') or m['circuit'], 'debut': d, 'fav': fav, 'p': pf,
             'court': VQ._court(fav), 'deja': rang == 0, 'lien': f'{VQ.SITE}/match/{uid}', 'plus': []}
        sc = (m.get('scores_probables') or [None])[0]
        if isinstance(sc, (list, tuple)) and sc and isinstance(sc[0], str):
            s = sc[0] if p >= .5 else ' '.join('-'.join(reversed(v.split('-'))) for v in sc[0].split())
            x['plus'].append(f'Score le plus probable : {s}')
        x['info'] = ('gagne', pf)
        out.append(x)
    return out


def offerts_foot(doc, maintenant):
    out, ids = [], set((doc or {}).get('offerts') or [])
    for m in (doc or {}).get('matchs') or []:
        d, q = _d(m.get('debut')), m.get('p') or {}
        if m.get('id') not in ids or m.get('fini') or m.get('attente') or not _bon(d, maintenant):
            continue
        r = q.get('1n2') or {}
        fav = max('12', key=lambda k: r.get(k, 0)) if r else None
        x = {'sport': 'foot', 'id': str(m['id']), 'a': m['dom'], 'b': m['ext'], 'comp': m.get('comp') or 'Foot', 'debut': d, 'deja': False,
             'lien': f'{VQ.SITE}/foot', 'plus': []}
        if fav:
            x.update(fav=m['dom'] if fav == '1' else m['ext'], p=r[fav])
            x['court'] = x['fav']
        buts = max((k for k in ('btts', 'plus2.5') if isinstance(q.get(k), (int, float))), key=lambda k: q[k], default=None)
        lib = {'btts': 'Les deux équipes marquent', 'plus2.5': 'Au moins 3 buts', 'plus1.5': 'Au moins 2 buts'}
        if fav and r[fav] >= .5:
            x['info'] = ('gagne', r[fav])
        elif buts and q[buts] >= .5:
            x['info'] = (lib[buts], q[buts])
        elif isinstance(q.get('plus1.5'), (int, float)):
            x['info'] = (lib['plus1.5'], q['plus1.5'])
        elif fav:
            x['info'] = ('gagne', r[fav])
        else:
            continue
        # le score le plus probable seulement s'il va dans le sens de la victoire annoncée (1-1 est souvent premier : ça se contredirait)
        s = (m.get('scores') or [None])[0]
        if s and not (x['info'][0] == 'gagne' and (s[0] > s[1]) != (fav == '1') or x['info'][0] == 'gagne' and s[0] == s[1]):
            x['plus'].append(f'Score le plus probable : {s[0]}-{s[1]}')
        for k in ('btts', 'plus2.5'):
            if isinstance(q.get(k), (int, float)) and x['info'][0] != lib[k] and len(x['plus']) < 2:
                x['plus'].append(f'{lib[k]} : {pc(q[k])}')
        out.append(x)
    return out


def offerts_basket(doc, maintenant, nba=False):
    out = []
    for m in (doc or {}).get('matchs') or []:
        d = PO.debut(m)
        if not (m.get('offert') and m.get('statut') == 'a_venir' and PO.nombre(m.get('p_dom')) and _bon(d, maintenant)):
            continue
        fav, p = PO.favori(m)
        x = {'sport': 'basket', 'id': str(m['id']), 'a': PO.titre(m['dom']['nom']), 'b': PO.titre(m['ext']['nom']), 'debut': d, 'fav': fav, 'p': p / 100,
             'comp': 'NBA' if nba else PO.COMPS.get(m.get('comp'), 'Basket'), 'deja': False, 'lien': f'{VQ.SITE}/' + ('nba' if nba else 'basket'), 'plus': [], 'info': ('gagne', p / 100)}
        if nba:
            x['a'], x['b'], x['fav'] = PO.court(m['dom']['nom']), PO.court(m['ext']['nom']), PO.court(fav)
        x['court'] = x['fav']
        sc, j = PO.score_attendu(m), PO.plus_attendu(m)
        if sc:
            x['plus'].append(f'Score attendu : {sc}')
        if j:
            x['plus'].append(f"{PO.nom_joueur(j[0])} : {PO.fr(j[2])} points attendus, s'il joue")
        out.append(x)
    out.sort(key=lambda x: (x['debut'], x['id']))
    return out


def offerts(site, docs, maintenant):
    europe, nba = offerts_basket(docs.get('basket'), maintenant), offerts_basket(docs.get('nba'), maintenant, True)
    for L in (europe or nba,):                         # la vidéo basket du matin : le premier match offert (Europe d'abord)
        if L:
            L[0]['deja'] = True
    return sorted(offerts_tennis(site, maintenant) + offerts_foot(docs.get('foot'), maintenant) + europe + nba, key=lambda x: (x['debut'], x['id']))


# ───────────────────────────────────────────────────────────────────────────────── hier
def hier(site, plus, docs, jour):
    """Les favoris jugés hier (jour de Paris) : [(sport, texte du favori, adversaire, %, gagné)]."""
    J = []
    for x in ((plus or {}).get('bilan') or (site or {}).get('bilan') or {}).get('derniers') or []:
        d = _d(x.get('debut'))
        if d and d.astimezone(PARIS).date() == jour and x.get('gagnant') in ('home', 'away') and isinstance(x.get('p_home'), (int, float)) and x.get('circuit') != 'ITF':
            h = x['p_home'] >= .5
            J.append(('tennis', VQ._court(x['home' if h else 'away']), VQ._court(x['away' if h else 'home']), max(x['p_home'], 1 - x['p_home']), (x['gagnant'] == 'home') == h))
    for m in (docs.get('foot') or {}).get('matchs') or []:
        q, s = (m.get('p') or {}).get('1n2'), m.get('score')
        if not m.get('fini') or m.get('date') != jour.isoformat() or not q or not s:
            continue
        k, r = max('1N2', key=lambda c: q[c]), '1' if s[0] > s[1] else 'N' if s[0] == s[1] else '2'
        if k == 'N':
            continue
        J.append(('foot', m['dom'] if k == '1' else m['ext'], m['ext'] if k == '1' else m['dom'], q[k], k == r))
    for cle in ('basket', 'nba'):
        for m in (docs.get(cle) or {}).get('matchs') or []:
            d = PO.debut(m)
            if m.get('statut') != 'termine' or not d or d.date() != jour or not PO.nombre(m.get('p_publie')) or not PO.nombre(m.get('pd')) or not PO.nombre(m.get('pe')) or m['pd'] == m['pe']:
                continue
            f, h = (PO.court if cle == 'nba' else PO.titre), m['p_publie'] >= 50
            a, b = f(m['dom']['nom']), f(m['ext']['nom'])
            J.append(('basket', a if h else b, b if h else a, max(m['p_publie'], 100 - m['p_publie']) / 100, h == (m['pd'] > m['pe'])))
    return J


def total(site, plus, docs):
    """Depuis le lancement : {'n', 'ok', 'sports': {sport: [ok, n]}, 'top': {'part', 'n', 'ok'} ou None} (top : les 30 % de
    matchs de tennis où l'algo est le plus sûr de lui). Foot : l'issue la plus probable des trois (victoire, nul, défaite), comme sur /foot/bilan."""
    S = {'tennis': [0, 0], 'basket': [0, 0], 'foot': [0, 0]}
    b = (plus or {}).get('bilan') or (site or {}).get('bilan') or {}
    g = b.get('global') or {}
    S['tennis'] = [g.get('vainqueurs') or 0, g.get('n') or 0]
    top = b.get('top_confiance') or {}
    h = top.get('haut') or {}
    for c in ((docs.get('foot') or {}).get('championnats') or {}).values():
        d = (c or {}).get('direct') or {}
        if d.get('n_1n2') and isinstance(d.get('favori_ok'), int):
            S['foot'] = [S['foot'][0] + d['favori_ok'], S['foot'][1] + d['n_1n2']]
    for cle in ('basket', 'nba'):
        x = PO.bilan_lancement(docs.get(cle) or {})
        if x:
            S['basket'] = [S['basket'][0] + x['ok'], S['basket'][1] + x['n']]
    return {'n': sum(x[1] for x in S.values()), 'ok': sum(x[0] for x in S.values()), 'sports': S,
            'top': {'part': top.get('part_pct'), 'n': h['n'], 'ok': h['vainqueurs']} if top.get('part_pct') and (h.get('n') or 0) >= MIN_TOTAL else None}


def bilan_hier(J, T0=None):
    """1143 : la journée d'hier seule. T0 n'est plus utilisé (gardé pour les appels existants)."""
    if len(J) < MIN_HIER or not any(x[4] for x in J):
        return None
    T = sorted(J, key=lambda x: -x[3])
    S = {s: [sum(1 for x in J if x[0] == s and x[4]), sum(1 for x in J if x[0] == s)] for s in ('tennis', 'basket', 'foot')}
    surs = [x for x in J if x[3] >= SUR - 1e-9]
    return {'n': len(J), 'ok': sum(1 for x in J if x[4]), 'sports': {k: v for k, v in S.items() if v[1]},
            'surs': [sum(1 for x in surs if x[4]), len(surs)] if len(surs) >= SUR_MIN else None,
            'bons': [x for x in T if x[4]][:3], 'rate': next((x for x in T if not x[4]), None)}


# ───────────────────────────────────────────────────────────────────────────────── textes
def _pied(lien, source):
    return f'{VQ.avec_source(lien, source)}'


def texte_infos(O, source='telegram'):
    L = ["📋 LES INFOS DU JOUR", '']
    for x in O:
        q, p = x['info']
        dit = f"Victoire {x['fav']} : {pc(p)}" if q == 'gagne' else f'{q} : {pc(p)}'
        L += [f"{EMOJI[x['sport']]} {heure(x['debut'])} · {x['a']} – {x['b']}", f'   {dit}']
    return '\n'.join(L + ['', 'Tout est offert, en entier :', _pied(VQ.SITE + '/', source), '', '💬 Quel match tu regardes ?'])


def texte_info(x, source='telegram'):
    q, p = x['info']
    dit = f"Victoire {x['fav']} : {pc(p)}" if q == 'gagne' else f'{q} : {pc(p)}'
    return '\n'.join([f"{EMOJI[x['sport']]} {x['a']} – {x['b']}", f"{x['comp']} · {heure(x['debut'])}", '', dit] + x['plus'] + ['', 'Le match en entier :', _pied(x['lien'], source)])


def nb(n):
    """1833 → « 1 833 » (espace insécable)."""
    return f'{n:,}'.replace(',', '\u00a0')


NOMS = {'tennis': 'Tennis', 'basket': 'Basket', 'foot': 'Foot'}


def par_sport(T):
    """[(sport, nom, %, ok, n)] : les sports d'au moins 30 matchs jugés (la règle du site : pas de % avant)."""
    return [(s, NOMS[s], pc(a / b), a, b) for s, (a, b) in T['sports'].items() if b >= 30]


def texte_hier(B, source='telegram'):
    """1143 : hier seulement — le grand chiffre « à 70 % ou plus », tous les matchs d'hier, le détail, les trouvés, la surprise."""
    L = ["✅ IL L'AVAIT DIT — HIER", '']
    if B.get('surs'):
        L.append(f"🎯 À {pc(SUR)} ou plus : {B['surs'][0]} sur {B['surs'][1]}")
    L.append(f"📊 Tous les matchs d'hier : {B['ok']} sur {B['n']}")
    L.append('   ' + ' · '.join(f"{EMOJI[s]} {a} sur {n}" for s, (a, n) in B['sports'].items()) + (' (3 issues au foot)' if 'foot' in B['sports'] else ''))
    L += ['', 'Trouvés :'] + [f'✅ {x} à {pc(p)}, contre {y}' for s, x, y, p, _ in B['bons']]
    if B['rate']:
        s, x, y, p, _ = B['rate']
        L += ['', 'La surprise :', f'❌ {x} à {pc(p)}, battu par {y}' if s != 'foot' else f"❌ {x} à {pc(p)}, n'a pas gagné contre {y}"]
    return '\n'.join(L + ['', 'Tout le détail :', _pied(VQ.SITE + '/bilans', source)])


def titre_youtube(genre, x):
    if genre == 'info':
        q, p = x['info']
        t = f"{x['a']} – {x['b']} : " + (f"{x['court']} à {pc(p)}" if q == 'gagne' else f'{q.lower()}, {pc(p)}')
    else:
        t = "Les infos du jour : tennis, foot, basket" if genre == 'infos' else "Il l'avait dit : " + ', '.join(b[1] for b in x['bons'])
    return t[:91].rstrip() + ' #Shorts'


# ───────────────────────────────────────────────────────────────────────────────── vidéo
def page(genre, x, racine):
    """La page animée : (html, scènes). Même décor que la question du jour ; l'info est à l'écran dès la première image."""
    e = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace(' %', '&nbsp;%')   # noqa: E731
    base = VQ.page({'etiquette': '', 'question': '', 'reponse': '', 'lignes': [], 'fin': ('LE VESTIAIRE', 'DE L’ALGO', PHRASE.replace("'", '’'))}, racine)
    style = '''.t{font-family:Bungee;font-size:92px;line-height:1.06;margin-top:300px}.t b{color:#2EE6FF;font-weight:400}
.c{margin-top:34px;background:rgba(255,255,255,.08);border-radius:34px;padding:34px 40px}.c p{margin:0;font-size:40px;color:#ABA3D6}.c h3{margin:8px 0 0;font-size:56px;line-height:1.14;font-weight:600}
.c .v{display:flex;justify-content:space-between;align-items:baseline;gap:24px;margin-top:16px;font-size:48px}.c .v b{font-family:Bungee;font-weight:400;font-size:84px;color:#D4FF3A;white-space:nowrap}
.g{font-family:Bungee;font-size:300px;line-height:1;color:#D4FF3A;margin-top:60px;white-space:nowrap}.s{font-size:76px;line-height:1.16;margin:24px 0 0}.h{margin-top:300px;font-size:46px;color:#ABA3D6}.m{font-family:Bungee;font-size:76px;line-height:1.1;margin:18px 0 0}
.sp{flex:1;background:rgba(255,255,255,.08);border-radius:28px;padding:24px 10px;text-align:center}.sp b{display:block;font-family:Bungee;font-weight:400;font-size:68px;line-height:1.1;color:#2EE6FF;white-space:nowrap}.sp span{display:block;font-size:46px;font-weight:600}.sp small{display:block;font-size:29px;color:#ABA3D6;margin-top:4px}
.k{display:flex;justify-content:space-between;gap:24px;align-items:center;margin-top:30px;background:rgba(255,255,255,.08);border-radius:28px;padding:26px 36px;font-size:52px}.k b{font-family:Bungee;font-weight:400;font-size:62px;color:#D4FF3A;white-space:nowrap}.k.rt b{color:#FF7FC0}'''
    if genre == 'infos':
        P = [x[i:i + PAR_PAGE] for i in range(0, len(x), PAR_PAGE)]
        blocs = [('liste%d' % i, 2.2 + 1.5 * len(L), '<div class="t">LES INFOS<br><b>DU JOUR</b></div>' + ''.join(
            f'<div class="c an"><p>{e(m["comp"])} · {heure(m["debut"])}</p><h3>{e(m["a"])} – {e(m["b"])}</h3><div class="v"><span>{e("Victoire " + m["court"] if m["info"][0] == "gagne" else m["info"][0])}</span><b>{e(pc(m["info"][1]))}</b></div></div>' for m in L)) for i, L in enumerate(P)]
    elif genre == 'info':
        q, p = x['info']
        blocs = [('info', 8.0, f'<p class="h">{e(x["comp"])} · {heure(x["debut"])}</p><div class="m">{e(x["a"])}<br>{e(x["b"])}</div><div class="g">{e(pc(p))}</div><p class="s">{e("Victoire " + x["court"] if q == "gagne" else q)}</p>'
                  + ''.join(f'<p class="l an">{e(v)}</p>' for v in x['plus'][:2]))]
    else:
        lig = [(s, a, p, True) for s, a, _, p, _ in x['bons']] + ([(x['rate'][0], x['rate'][1], x['rate'][3], False)] if x['rate'] else [])
        if x.get('surs'):                                # 1143 : le grand chiffre, d'hier seulement
            ok, n = x['surs']
            haut = (f'<p class="h" style="margin-top:26px">Quand il était sûr (70&nbsp;% ou plus)</p><div class="g" style="font-size:230px;margin-top:4px">{ok}&nbsp;sur&nbsp;{n}</div>'
                    f'<p class="h" style="margin:30px 0 -14px;font-size:40px">Tous les matchs d’hier : {x["ok"]} sur {x["n"]}</p>')
        else:
            haut = (f'<p class="h" style="margin-top:26px">Tous les matchs d’hier</p><div class="g" style="font-size:230px;margin-top:4px">{x["ok"]}&nbsp;sur&nbsp;{x["n"]}</div>'
                    f'<p class="h" style="margin:30px 0 -14px;font-size:40px">Par sport</p>')
        blocs = [('hier', 9.0, f'<div class="t" style="margin-top:220px">HIER, IL<br><b>L’AVAIT DIT</b></div>' + haut
                  + '<div style="display:flex;gap:22px;margin-top:34px">' + ''.join(
                      f'<div class="sp"><b>{a}&nbsp;/&nbsp;{n}</b><span>{NOMS[s]}</span><small>{"3 issues possibles" if s == "foot" else "2 issues possibles"}</small></div>' for s, (a, n) in x['sports'].items()) + '</div>'
                  + '<p class="h" style="margin:40px 0 -8px">Trouvés, et la surprise</p>'
                  + ''.join(f'<div class="k an{"" if ok else " rt"}"><span>{"✓" if ok else "✗"} {e(a)}</span><b>{e(pc(p))}</b></div>' for s, a, p, ok in lig))]
    scenes = ''.join(f'<div class="sc" id="{n}">{h}</div>' for n, _, h in blocs)
    h = base.replace('</style>', style + '</style>').replace('<div class="sc" id="fin">', scenes + '<div class="sc" id="fin">')
    h = h.replace('<div class="url">gamesetalgo.com</div>', '<div class="url">t.me/VestiaireAlgo</div><p class="f2">Les vidéos et les matchs offerts, chaque jour.<br>gamesetalgo.com</p>').replace('margin-top:600px', 'margin-top:480px')
    # la première scène est pleine dès la première image (aperçu et première seconde), puis les lignes arrivent
    h = h.replace("if(s==='reponse')", f"if(s==={json.dumps(blocs[0][0])}&&t<0.3)S.style.opacity=1;S.querySelectorAll('.an').forEach((e,i)=>op(e,i?ease((t-i*0.5)/0.45):1,50));if(s==='reponse')")
    return h, tuple((n, d) for n, d, _ in blocs) + (('fin', 3.0),)


def rendre(genre, x, racine, sortie):
    h, scenes = page(genre, x, racine)
    return VQ.rendre(None, racine, sortie, scenes, h)


# ───────────────────────────────────────────────────────────────────────────────── envois
def _telegram(methode, champs, fichier=None):
    tok = os.environ.get('TELEGRAM_TOKEN')
    if not tok:
        return False
    a = [v for k, x in champs.items() for v in ('--form-string', f'{k}={x}')] + (['-F', f'video=@{fichier}'] if fichier else [])
    r = subprocess.run(['curl', '-sS', '--max-time', '180', *a, f'https://api.telegram.org/bot{tok}/{methode}'], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        d = {}
    if not d.get('ok'):
        print(f"::warning::vestiaire : Telegram a refusé ({str(d.get('description') or 'pas de réponse')[:120]})")
    return bool(d.get('ok'))


def envoyer_video(chemin, legende):
    """Une vidéo prête pour le vestiaire. Jamais d'envoi si la légende contient un mot interdit.
    1145 (28/12/2026, Lucas : « trop de messages arrivent sur le Telegram public […] au pire il faut les envoyer sur le privé
    et je fais le tri ») : la vidéo part au Telegram PRIVÉ (TELEGRAM_CHAT_ID, le canal du site) ; Lucas la transfère dans
    le vestiaire s'il la garde. Plus aucun envoi direct au canal public ; sans canal privé, rien n'est envoyé."""
    if MOTS_INTERDITS(legende):
        print('::warning::vestiaire : mot interdit dans la légende, rien envoyé')
        return False
    chat = os.environ.get('TELEGRAM_CHAT_ID')
    if not chat:
        print('::warning::vestiaire : pas de Telegram privé, rien envoyé')
        return False
    return _telegram('sendVideo', {'chat_id': chat, 'supports_streaming': 'true', 'caption': legende[:1000]}, chemin)


def youtube(chemin, genre, x):
    e = os.environ
    if not all(e.get(k) for k in ('YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_REFRESH_TOKEN')):
        return None
    corps = {'infos': texte_infos, 'info': texte_info, 'hier': texte_hier}[genre](x, 'youtube')
    titre, desc = titre_youtube(genre, x), f"{corps}\n\n{NOM}, sur Telegram : {LIEN}\n#pronostics #foot #tennis #basket #Shorts"
    if MOTS_INTERDITS(titre + ' ' + desc):
        print('::warning::vestiaire : mot interdit, rien sur YouTube')
        return None
    import publier_youtube as PY
    meta = {'snippet': {'title': titre, 'description': desc, 'categoryId': PY.SPORTS, 'defaultLanguage': 'fr', 'tags': ['Game Set Algo', 'algorithme', 'statistiques', 'tennis', 'foot', 'basket']},
            'status': {'privacyStatus': 'public', 'selfDeclaredMadeForKids': False}}
    return PY.envoyer(chemin, meta, PY.jeton(e))


# ───────────────────────────────────────────────────────────────────────────────── le passage
def suivant(etat, O, B, h):
    """(genre, contenu, clé) de la prochaine vidéo, ou None. h : heure de Paris."""
    faits = etat.get('faits') or []
    if B and 'hier' not in faits and h >= HEURES['hier']:
        return 'hier', B, 'hier'
    if O and 'infos' not in faits and h >= HEURES['infos']:
        return 'infos', O, 'infos'
    if h >= HEURES['info']:
        for x in O:
            if not x['deja'] and 'info:' + x['id'] not in faits:
                return 'info', x, 'info:' + x['id']
    return None


def frais(doc, maintenant):
    """Un document trop vieux (collecte en panne) ne donne rien."""
    d = _d((doc or {}).get('genere_le') or (doc or {}).get('maj'))
    return doc if d and maintenant - d <= FRAIS else {}


def passage(racine, cf, maintenant=None, essai=None, journal=print, donnees=None):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    ici = maintenant.astimezone(PARIS)
    lire = lambda c: json.loads(cf.get(c) or b'{}') if cf is not None else {}   # noqa: E731
    import post_x_tennis as PT
    site, plus = donnees or PT.donnees(racine)
    docs = {}
    for k, c in DOCS.items():
        try:
            docs[k] = frais(lire(c), maintenant)
        except (ValueError, TypeError):
            docs[k] = {}
    O, B = offerts(site, docs, maintenant), bilan_hier(hier(site, plus, docs, ici.date() - dt.timedelta(days=1)))   # 1143 : hier seulement
    try:
        etat = lire(CLE_ETAT)
    except (ValueError, TypeError):
        etat = {}
    if etat.get('jour') != ici.date().isoformat():
        etat = {'jour': ici.date().isoformat(), 'faits': []}
    if essai:
        s = {'hier': ('hier', B, 'hier'), 'infos': ('infos', O, 'infos'), 'info': ('info', O[0] if O else None, 'info')}[essai]
        s = s if s[1] else None
    else:
        s = suivant(etat, O, B, ici.hour)
    if not s:
        journal(f'vestiaire : rien à faire ({len(O)} matchs offerts, {len(etat["faits"])} vidéos faites)')
        return 'rien'
    genre, x, cle = s
    sortie = os.path.join(racine, 'videos', f'vestiaire_{genre}.mp4')
    os.makedirs(os.path.dirname(sortie), exist_ok=True)
    texte = {'infos': texte_infos, 'info': texte_info, 'hier': texte_hier}[genre](x)
    if MOTS_INTERDITS(texte):
        journal('::warning::vestiaire : mot interdit, vidéo passée')
    else:
        rendre(genre, x, racine, sortie)
        if essai:
            journal(f'vestiaire (essai) : {sortie}')
            return 'essai'
        tg, yt = envoyer_video(sortie, texte), None
        try:
            yt = youtube(sortie, genre, x)
        except Exception as z:  # noqa: BLE001 — jamais bloquant
            journal(f'::warning::vestiaire : YouTube impossible ({type(z).__name__})')
        if genre == 'infos':
            try:
                import publier_instagram as PI
                PI.main(['', sortie, 'vestiaire', f"{genre}-{etat['jour']}", titre_youtube(genre, x).replace(' #Shorts', ''), VQ.avec_source(VQ.SITE + '/', 'instagram')], cf=cf, maintenant=maintenant)
            except Exception as z:  # noqa: BLE001
                journal(f'::warning::vestiaire : Instagram impossible ({type(z).__name__})')
        journal(f"vestiaire : « {genre} », Telegram {'oui' if tg else 'non'}, YouTube {'oui' if yt else 'non'}")
        if not tg and not yt:
            etat['rates'] = etat.get('rates', 0) + 1
            if etat['rates'] < 3 and cf is not None:         # réessayé au passage suivant, trois fois au plus dans la journée
                cf.put(CLE_ETAT, json.dumps(etat).encode())
                return 'rate'
    etat['faits'] = etat['faits'] + [cle]
    if cf is not None:
        cf.put(CLE_ETAT, json.dumps(etat).encode())
    return 'envoye'


def main(argv):
    if '--envoyer' in argv:
        i = argv.index('--envoyer')
        ok = os.path.isfile(argv[i + 1]) and envoyer_video(argv[i + 1], argv[i + 2])
        print('vestiaire : vidéo ' + ('envoyée' if ok else 'non envoyée'))
        return 0                                                       # jamais bloquant pour le workflow de la vidéo
    essai = argv[argv.index('--essai') + 1] if '--essai' in argv else None
    libres = [a for i, a in enumerate(argv[1:], 1) if not a.startswith('--') and argv[i - 1] != '--essai']
    try:
        import r2_io
        cf = r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        cf = None
    if cf is None:
        print('::warning::vestiaire : coffre R2 indisponible, rien fait')
        return 0
    passage(libres[0] if libres else os.path.join(ICI, '..'), cf, essai=essai)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
