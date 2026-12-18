#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/post_europe_joueurs.py — paquet 1070 (18/12/2026, Lucas : « avoir pour le basket européen (EuroLeague et EuroCup)
la même chose que pour la NBA »). LE POST DES JOUEURS, EUROPE, et SON BILAN DU LENDEMAIN.

Comme basket/nba/post_nba_joueurs.py (915) : des brouillons X prêts à copier-coller arrivent sur le Telegram PRIVÉ de
Lucas — rien n'est publié tout seul. Chaque brouillon est coupé en deux (897) : le post sans lien, terminé par une
question, puis la réponse à mettre dessous, avec le lien https://gamesetalgo.com/basket?source=x.

RÈGLE (écrite avant) :
  * LE POST DU JOUR (de 12 h à 21 h, heure de Paris ; les matchs européens se jouent en soirée) : seulement les matchs
    OFFERTS (ouverts à tous sur le site), EuroLeague et EuroCup, à venir et qui commencent aujourd'hui (heure de Paris).
    Titre « 🏀 EuroLeague ce soir · les joueurs vus par l'algo » (« EuroCup », ou « EuroLeague & EuroCup » selon les
    matchs). Les trois joueurs les plus attendus aux points (valeur centrale de l'algo, « s'il joue » ; joueurs
    « incertains » exclus), « Nom (Équipe) », avec leurs points, rebonds et passes attendus (ou points + rebonds +
    passes si le site publie cette combinaison pour eux). Puis le triple-double le plus probable s'il est publié et
    dépasse 5 % ; sinon (presque toujours en Europe) le meilleur passeur attendu (valeur déjà publiée), et le meilleur
    rebondeur attendu si tout tient en 280 caractères. Question finale : « Qui dépasse sa projection ce soir ? ». Le post
    peut aller jusqu'à 600 caractères (Lucas publie des posts longs sur X).
  * LE BILAN (le lendemain, de 9 h à 15 h, seulement s'il y a eu un post la veille) : basket/bilan_joueurs_x.py — les
    joueurs du post, leur projection publiée dans le post contre le réel, dans ou hors de la fourchette « 8 fois sur
    10 », une ligne honnête quand l'algo s'est trompé. Il attend que tous les matchs du post soient terminés dans le
    fichier du site ; à partir de 14 h, il part avec ce qu'il a.
  * Source : site/algo/basket.json au coffre R2 (basket/previsions.py), qui doit dater du jour (heure de Paris).
  * État (une fois par jour, par brouillon) : prive/basket/post_joueurs_europe.json — {'jour', 'bilan', 'soir',
    'poste' (ce que le post du jour a montré, pour le bilan du lendemain), 'veille' (le poste de la veille)}.
  * Jamais de prix, de cote ni de conseil (garde-fou MOTS_INTERDITS de basket/post_offerts.py). Le journal (public)
    n'affiche ni le texte ni un nom.
Lancement : le worker Cloudflare (workers/algo/worker.js, basketPostEurope, passage de :07 de 9 h à 14 h, heure de
Paris) lance .github/workflows/basket_post_europe.yml tant que l'état du jour n'est pas réglé ; un cron de secours y
est aussi.

Usage : python basket/post_europe_joueurs.py                    (envoi, une fois par jour et par brouillon)
        python basket/post_europe_joueurs.py --essai basket.json   (affiche le post du jour, n'envoie rien)
"""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import post_offerts as PO  # noqa: E402
import bilan_joueurs_x as BX  # noqa: E402

CLE_DOC = 'site/algo/basket.json'
CLE_ETAT = 'prive/basket/post_joueurs_europe.json'
HEURE_BILAN, FIN_BILAN, BILAN_SANS_ATTENDRE = 9, 15, 14     # heures de Paris
HEURE_SOIR, FIN_SOIR = 12, 21
SEUIL_TD = 5.0
LIEN = PO.SITE + '/basket?source=x'
QUESTION = 'Qui dépasse sa projection ce soir ?'
QUESTION_BILAN = "Qui t'a le plus surpris ?"
LIMITE_COURTE, LIMITE_LONGUE, LIMITE_BILAN = PO.LIMITE_X, 600, 1000
COMPS = ('E', 'U')
EXTRAS = (('passes', '🅰️', 'Meilleur passeur attendu'), ('rebonds', '💪', 'Meilleur rebondeur attendu'))


def titre_comp(L):
    cs = {m.get('comp') for m in L}
    return 'EuroLeague & EuroCup' if cs >= {'E', 'U'} else ('EuroCup' if cs == {'U'} else 'EuroLeague')


def equipe(m, c):
    """Le nom simple de l'équipe (« Fenerbahçe », « ASVEL ») : le nom usuel du fichier (854), sinon le nom."""
    e = m.get(c) or {}
    return str(e.get('usuel') or PO.titre(e.get('nom') or e.get('code') or ''))


def matchs_du_soir(doc, maintenant):
    """Les matchs OFFERTS d'EuroLeague et d'EuroCup qui commencent aujourd'hui (heure de Paris), pas encore commencés."""
    jour = maintenant.astimezone(PO.PARIS).date()
    out = []
    for m in doc.get('matchs') or []:
        d = PO.debut(m)
        if (m.get('offert') and m.get('statut') == 'a_venir' and m.get('comp') in COMPS and d and d.date() == jour
                and d > maintenant):
            out.append(m)
    return sorted(out, key=lambda m: (PO.debut(m), str(m.get('id'))))


def joueurs(L):
    """Les joueurs sûrs (pas « incertains ») des matchs donnés, du plus attendu aux points au moins attendu."""
    out = []
    for m in L:
        for c in ('dom', 'ext'):
            for j in (m.get('joueurs') or {}).get(c) or []:
                s = j.get('s') or {}
                pts = BX.triplet(s.get('points'))
                if j.get('incertain') or not pts or not j.get('nom') or not j.get('id'):
                    continue
                out.append({'id': j['id'], 'match': m.get('id'), 'nom': BX.court(j['nom']), 'eq': equipe(m, c), 'pts': pts,
                            'pra': BX.triplet((j.get('c') or {}).get('pts_reb_pas')), 'reb': BX.triplet(s.get('rebonds')),
                            'pas': BX.triplet(s.get('passes')), 'td': j.get('td') if PO.nombre(j.get('td')) else None})
    return sorted(out, key=lambda x: (-x['pts'][0], x['id']))


def _ligne_joueur(x):
    if x['pra']:
        return f"⭐ {x['nom']} ({x['eq']}) : {PO.fr(x['pts'][0])} pts · {PO.fr(x['pra'][0])} pts+reb+pas"
    parts = [f"{PO.fr(x['pts'][0])} pts"] + [f'{PO.fr(x[k][0])} {k}' for k in ('reb', 'pas') if x[k]]
    return f"⭐ {x['nom']} ({x['eq']}) : " + ' · '.join(parts)


def _texte(titre, top, td, extras):
    lignes = [f"🏀 {titre} ce soir · les joueurs vus par l'algo", ''] + [_ligne_joueur(x) for x in top]
    if td:
        lignes.append(f"🎯 Triple-double le plus probable : {td['nom']} ({td['eq']}) {PO.pc(td['td'])}")
    for stat, emo, lib, x in extras:
        lignes.append(f"{emo} {lib} : {x['nom']} ({x['eq']}), {PO.fr(x[stat[:3]][0])} {stat}")
    lignes += ['', f'Tous les joueurs, match par match : {LIEN}']
    return '\n'.join(lignes)


def soir(doc, maintenant):
    """→ (texte, poste) du post du jour, ou (None, None) sans match offert ce soir (ou moins de 3 joueurs sûrs)."""
    L = matchs_du_soir(doc, maintenant)
    J = joueurs(L)
    if len(J) < 3:
        return None, None
    titre, top = titre_comp(L), J[:3]
    td = max((x for x in J if x['td'] is not None), key=lambda x: x['td'], default=None)
    td = td if td and td['td'] >= SEUIL_TD else None
    meilleurs = []
    if not td:                                            # pas de triple-double publié : une autre ligne utile, déjà publiée
        for stat, emo, lib in EXTRAS:
            x = max((y for y in J if y[stat[:3]]), key=lambda y: (y[stat[:3]][0], y['id']), default=None)
            if x:
                meilleurs.append((stat, emo, lib, x))
    # la ligne du passeur reste (la « ligne utile » demandée) ; celle du rebondeur seulement si tout tient en 280
    choix = None
    for ex, borne in ((meilleurs, LIMITE_COURTE), (meilleurs[:1], LIMITE_LONGUE), ([], LIMITE_LONGUE)):
        t = _texte(titre, top, td, ex)
        post, _ = PO.scinder_x(t, QUESTION, LIMITE_LONGUE)
        if PO.longueur_x(post) <= borne:
            choix = (t, ex)
            break
    if not choix:
        return None, None
    t, ex = choix
    poste = {'jour': maintenant.astimezone(PO.PARIS).date().isoformat(), 'comp': titre,
             'joueurs': [{'id': x['id'], 'match': x['match'], 'nom': x['nom'], 'eq': x['eq'],
                          'stat': 'pts_reb_pas' if x['pra'] else 'points', 'v': list(x['pra'] or x['pts'])} for x in top],
             'extras': [{'id': x['id'], 'match': x['match'], 'nom': x['nom'], 'eq': x['eq'], 'stat': stat,
                         'v': list(x[stat[:3]]), 'titre': lib} for stat, _, lib, x in ex]}
    if td:
        poste['td'] = {'id': td['id'], 'match': td['match'], 'nom': td['nom'], 'p': td['td']}
    return t, poste


def bilan(veille, doc, maintenant):
    """→ (texte ou None, complet, question) du bilan des joueurs du post de la veille."""
    encore = bool(matchs_du_soir(doc, maintenant))
    entete = f"🏀 {(veille or {}).get('comp') or 'EuroLeague'} hier soir · bilan des joueurs vus par l'algo"
    t, complet = BX.texte_bilan(veille, doc, entete, encore, LIEN)
    q = None if encore else QUESTION_BILAN
    if t:
        post, _ = PO.scinder_x(t, q, LIMITE_BILAN)
        if PO.longueur_x(post) > LIMITE_BILAN:
            t = None
    return t, complet, q


def _frais(doc, jour):
    try:
        g = dt.datetime.fromisoformat(str(doc.get('genere_le')).replace('Z', '+00:00'))
    except ValueError:
        return False
    return (g if g.tzinfo else g.replace(tzinfo=dt.timezone.utc)).astimezone(PO.PARIS).date().isoformat() == jour


def passage(cf, maintenant=None, envoyer=PO.envoyer_telegram, journal=print):
    """'tot', 'deja', 'hors_heure', 'attente', 'rien', 'interdit', 'echec' ou 'envoye'."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    local = maintenant.astimezone(PO.PARIS)
    jour, hier, h = local.date().isoformat(), (local.date() - dt.timedelta(days=1)).isoformat(), local.hour
    if h < HEURE_BILAN:
        journal(f'post Europe joueurs : avant {HEURE_BILAN} h, rien à faire')
        return 'tot'
    try:
        etat = json.loads(cf.get(CLE_ETAT) or b'{}')
    except (ValueError, TypeError):
        etat = {}
    if not isinstance(etat, dict):
        etat = {}
    modifie = False
    if etat.get('jour') != jour:                          # nouveau jour : le post d'hier devient la « veille » du bilan
        p = etat.get('poste')
        etat = {'jour': jour}
        if isinstance(p, dict) and p.get('jour') == hier:
            etat['veille'] = p
        modifie = True
    if not etat.get('bilan') and not etat.get('veille'):
        etat['bilan'] = True                              # pas de post hier : pas de bilan
        modifie = True
    faire_bilan = not etat.get('bilan') and h < FIN_BILAN
    faire_soir = not etat.get('soir') and HEURE_SOIR <= h < FIN_SOIR

    def noter():
        etat['le'] = maintenant.isoformat()
        cf.put(CLE_ETAT, json.dumps(etat, ensure_ascii=False).encode())

    if not faire_bilan and not faire_soir:
        if modifie:
            noter()
        fini = etat.get('bilan') and (etat.get('soir') or h < HEURE_SOIR)
        journal("post Europe joueurs : déjà fait aujourd'hui" if fini else 'post Europe joueurs : hors des heures du post')
        return 'deja' if fini else 'hors_heure'
    try:
        doc = json.loads(cf.get(CLE_DOC) or b'{}')
    except (ValueError, TypeError):
        doc = {}
    if not _frais(doc, jour):
        if modifie:
            noter()
        journal("post Europe joueurs : prévisions basket du jour pas encore au coffre, on attend")
        return 'attente'
    textes, attente, poste = {}, False, None
    if faire_bilan:
        t, complet, q = bilan(etat.get('veille'), doc, maintenant)
        if not complet and h < BILAN_SANS_ATTENDRE:
            attente = True                                # un match du post pas encore terminé dans le fichier
        else:
            textes['bilan'] = (t, q)
    if faire_soir:
        t, poste = soir(doc, maintenant)
        textes['soir'] = (t, QUESTION)
    if any(PO.mots_interdits(t) for t, _ in textes.values() if t):
        journal('::warning::post Europe joueurs : brouillon retenu (mot interdit dans le texte)')
        return 'interdit'
    comp = (poste or {}).get('comp') or (etat.get('veille') or {}).get('comp') or 'EuroLeague'
    titres = {'soir': (f'📝 Brouillon X ({comp}, les joueurs du soir) — à copier-coller', LIMITE_LONGUE),
              'bilan': (f"📝 Brouillon X ({comp}, bilan des joueurs d'hier soir) — à copier-coller", LIMITE_BILAN)}
    partis, rates = [], []
    for k in ('bilan', 'soir'):
        if k not in textes:
            continue
        t, q = textes[k]
        if not t:
            etat[k] = True
            continue
        if envoyer(titres[k][0] + '\n\n' + PO.brouillon_x(t, q, titres[k][1])):
            etat[k] = True
            partis.append(k)
            if k == 'soir':
                etat['poste'] = poste                     # pour le bilan de demain
        else:
            rates.append(k)
    noter()
    if partis:
        journal(f"post Europe joueurs : {', '.join(partis)} envoyé au Telegram privé")
        return 'envoye'
    if rates:
        journal('::warning::post Europe joueurs : envoi Telegram impossible')
        return 'echec'
    if attente:
        journal('post Europe joueurs : matchs d’hier pas encore tous terminés dans le fichier, on attend')
        return 'attente'
    journal("post Europe joueurs : ni match offert ce soir, ni bilan à faire — pas de post")
    return 'rien'


def main(argv):
    args = argv[1:]
    if '--essai' in args:
        f = [a for a in args if not a.startswith('--')]
        if not f:
            print('post Europe joueurs (essai) : donner un basket.json local')
            return 0
        with open(f[0], encoding='utf-8') as h:
            doc = json.load(h)
        t, _ = soir(doc, dt.datetime.now(dt.timezone.utc))
        print(PO.brouillon_x(t, QUESTION, LIMITE_LONGUE) if t else 'post Europe joueurs (essai) : pas de post ce soir')
        return 1 if t and PO.mots_interdits(t) else 0
    cf = PO._coffre()
    if cf is None:
        print('::warning::post Europe joueurs : coffre R2 indisponible, rien envoyé')
        return 0
    passage(cf)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
