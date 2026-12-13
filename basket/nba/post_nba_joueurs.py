#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/post_nba_joueurs.py — paquet 915 (13/12/2026, Lucas : « contenu X joueurs NBA »). LE POST DU SOIR, NBA :
les joueurs vus par l'algo pour la nuit.

Comme le post du matin du basket (basket/post_offerts.py, dont il reprend les outils) : chaque jour, après 17 h (Paris),
un brouillon X prêt à copier-coller arrive sur le Telegram PRIVÉ de Lucas — rien n'est publié tout seul. Il est coupé
en deux (897) : le post sans lien, terminé par une question, puis la réponse à mettre dessous, avec le lien.
Contenu : seulement les matchs OFFERTS (ouverts à tous sur le site) qui commencent dans les 18 heures. Les trois
joueurs les plus attendus aux points (valeur centrale de l'algo, « s'il joue »), avec points + rebonds + passes quand
la combinaison est affichée, et le triple-double le plus probable s'il dépasse 5 %. Joueurs « incertains » exclus.
Source : site/algo/nba.json au coffre R2 (basket/nba/previsions_nba.py). Il doit dater du jour (heure de Paris).
État (une fois par jour) : prive/nba/post_joueurs.json. Jamais de prix ni de conseil (garde-fou MOTS_INTERDITS).

Usage : python basket/nba/post_nba_joueurs.py              (envoi, une fois par jour)
        python basket/nba/post_nba_joueurs.py --essai nba.json   (affiche le texte, n'envoie rien)
"""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..'))
import post_offerts as PO  # noqa: E402

CLE_DOC = 'site/algo/nba.json'
CLE_ETAT = 'prive/nba/post_joueurs.json'
HEURE_POST = 17
FENETRE_H = 18
SEUIL_TD = 5.0
LIEN = PO.SITE + '/basket?source=x'
QUESTION = 'Qui dépasse sa projection cette nuit ?'
QUESTION_HIER = "Qui t'a le plus surpris ?"
HIER_N = 4                       # 920 : le brouillon « projections tenues ? » de la nuit passée
CLE_ARENA = 'arena/nba_proj.json'   # 931 : la question « Bats la projection » (basket/nba/arena_proj_nba.py)
QUESTION_ARENA = 'Plus ou moins ?'
LIEN_ARENA = PO.SITE + '/arena?source=x'
CLE_DOC_EUROPE = 'site/algo/basket.json'   # 937 : l'équipe type de l'EuroLeague est dans le fichier de l'Europe
QUESTION_EQUIPE = 'Qui manque dans ce cinq ?'
PAGES_EQUIPE = {'N': PO.SITE + '/nba/equipe-type?source=x', 'E': PO.SITE + '/basket/euroleague/equipe-type?source=x'}


def court(nom):
    """« Jayson Tatum » → « Tatum » ; « Shai Gilgeous-Alexander » → « Gilgeous-Alexander »."""
    p = str(nom or '').split()
    return p[-1] if p else ''


def equipe(m, c):
    """« Boston Celtics » → « Celtics »."""
    n = str((m.get(c) or {}).get('nom') or (m.get(c) or {}).get('code') or '')
    return n.split()[-1] if n else ''


def matchs_de_la_nuit(doc, maintenant):
    out = []
    for m in doc.get('matchs') or []:
        d = PO.debut(m)
        if (m.get('offert') and m.get('statut') == 'a_venir' and d
                and maintenant <= d <= maintenant + dt.timedelta(hours=FENETRE_H)):
            out.append(m)
    return sorted(out, key=lambda m: (PO.debut(m), str(m.get('id'))))


def joueurs(L):
    """[(points, nom, équipe, pts+reb+pas ou None, triple-double % ou None)] des joueurs sûrs des matchs donnés."""
    out = []
    for m in L:
        for c in ('dom', 'ext'):
            for j in (m.get('joueurs') or {}).get(c) or []:
                s = (j.get('s') or {}).get('points')
                if j.get('incertain') or not (isinstance(s, (list, tuple)) and s and PO.nombre(s[0])) or not j.get('nom'):
                    continue
                pra = ((j.get('c') or {}).get('pts_reb_pas') or [None])[0]
                out.append((float(s[0]), j['nom'], equipe(m, c), pra if PO.nombre(pra) else None,
                            j.get('td') if PO.nombre(j.get('td')) else None))
    return sorted(out, key=lambda x: -x[0])


def texte(doc, maintenant):
    L = matchs_de_la_nuit(doc, maintenant)
    J = joueurs(L)
    if len(J) < 3:
        return None
    lignes = ["🏀 NBA cette nuit · les joueurs vus par l'algo", '']
    for pts, nom, eq, pra, _ in J[:3]:
        lignes.append(f'⭐ {court(nom)} ({eq}) : {PO.fr(pts)} pts' + (f' · {PO.fr(pra)} pts+reb+pas' if pra else ''))
    td = max((x for x in J if x[4] is not None), key=lambda x: x[4], default=None)
    if td and td[4] >= SEUIL_TD:
        lignes.append(f'🎯 Triple-double le plus probable : {court(td[1])} {PO.pc(td[4])}')
    lignes += ['', f'Tous les joueurs, match par match : {LIEN}']
    t = '\n'.join(lignes)
    post, _ = PO.scinder_x(t, QUESTION)
    return t if PO.longueur_x(post) <= PO.LIMITE_X else None


def texte_hier(doc, maintenant):
    """920 : les projections PUBLIÉES (figées avant le match) des joueurs les plus attendus de la nuit passée, contre le
    réel : ✅ dans la fourchette « 8 fois sur 10 », ❌ dehors. Tous les matchs NBA de la nuit, pas seulement les offerts
    (ils sont joués : plus rien n'est réservé)."""
    lim = maintenant - dt.timedelta(hours=30)
    L = []
    for x in doc.get('projections_hier') or []:
        d = PO.debut(x)
        if x.get('comp') == 'N' and d and lim <= d <= maintenant:
            L += [z for z in x.get('resume') or [] if len(z) == 5 and z[0] and all(PO.nombre(v) for v in z[1:])]
    if len(L) < 3:
        return None
    L.sort(key=lambda z: -z[1])
    L = L[:HIER_N]
    dedans = sum(1 for z in L if z[2] <= z[4] <= z[3])
    lignes = ["🏀 NBA cette nuit · les projections de l'algo, tenues ?", '']
    for nom, c, lo, hi, r in L:
        lignes.append(f"{'✅' if lo <= r <= hi else '❌'} {court(nom)} : {PO.fr(c)} pts prévus ({PO.fr(lo)}–{PO.fr(hi)}) → {PO.fr(r)}")
    lignes += ['', f'{dedans} sur {len(L)} dans la fourchette « 8 fois sur 10 ».', '', f'Le bilan complet, depuis le premier jour : {LIEN}']
    t = '\n'.join(lignes)
    post, _ = PO.scinder_x(t, QUESTION_HIER)
    return t if PO.longueur_x(post) <= PO.LIMITE_X else None


def texte_arena(A, maintenant):
    """931 : le brouillon de la question « Bats la projection » de la nuit (match qui commence dans les 18 heures, pas
    encore commencé, pas annulée). Le joueur vient d'un match OFFERT : sa projection est déjà publique."""
    lim = maintenant + dt.timedelta(hours=FENETRE_H)
    Q = [q for q in (A or {}).get('questions') or [] if not q.get('annule') and q.get('reel') is None
         and PO.debut(q) and maintenant < PO.debut(q) <= lim and PO.nombre(q.get('v'))]
    if not Q:
        return None
    q = min(Q, key=lambda x: PO.debut(x))
    lignes = ["🏟️ Arena · Bats la projection", '',
              f"Cette nuit : {court(q.get('nom') or '')} ({q.get('equipe') or ''}) contre {q.get('adv') or ''}.",
              f"L'algo projette {PO.fr(q['v'])} points.", '', f"Réponds dans l'Arena, c'est gratuit : {LIEN_ARENA}"]
    t = '\n'.join(lignes)
    post, _ = PO.scinder_x(t, QUESTION_ARENA)
    return t if PO.longueur_x(post) <= PO.LIMITE_X else None


def texte_equipe(ET, comp, nom_comp):
    """937 : le brouillon du lundi « équipe type de la semaine » (note de performance moyenne, sur 100)."""
    X = (ET or {}).get(comp) or {}
    if len(X.get('cinq') or []) < 5:
        return None
    f = lambda d: f'{d[8:10]}/{d[5:7]}'   # noqa: E731
    lignes = [f"⭐ {nom_comp} · équipe type ({f(ET['du'])} – {f(ET['au'])})", 'Note sur 100 · pts/reb/pas par match', '']
    for x in X['cinq']:
        lignes.append(f"{x['note']} · {court(x['nom'])} ({x['equipe']}) {PO.fr(x['pts'])}/{PO.fr(x['reb'])}/{PO.fr(x['pas'])}")
    lignes += ['', f"L'équipe complète et la note de chaque joueur : {PAGES_EQUIPE[comp]}"]
    t = '\n'.join(lignes)
    post, _ = PO.scinder_x(t, QUESTION_EQUIPE)
    return t if PO.longueur_x(post) <= PO.LIMITE_X else None


def passage(cf, maintenant=None, envoyer=PO.envoyer_telegram, journal=print):
    """'tot', 'deja', 'attente', 'rien', 'interdit', 'echec' ou 'envoye'."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    local = maintenant.astimezone(PO.PARIS)
    jour = local.date().isoformat()
    if local.hour < HEURE_POST:
        journal(f'post NBA joueurs : avant {HEURE_POST} h, rien à faire')
        return 'tot'
    try:
        etat = json.loads(cf.get(CLE_ETAT) or b'{}')
    except (ValueError, TypeError):
        etat = {}
    if not isinstance(etat, dict) or etat.get('jour') != jour:
        etat = {'jour': jour}
    if etat.get('x') and etat.get('hier') and etat.get('arena') and (local.weekday() != 0 or (etat.get('equipe_n') and etat.get('equipe_e'))):
        journal("post NBA joueurs : déjà envoyé aujourd'hui")
        return 'deja'
    try:
        doc = json.loads(cf.get(CLE_DOC) or b'{}')
    except (ValueError, TypeError):
        doc = {}
    try:
        g = dt.datetime.fromisoformat(str(doc.get('genere_le')).replace('Z', '+00:00'))
        frais = (g if g.tzinfo else g.replace(tzinfo=dt.timezone.utc)).astimezone(PO.PARIS).date().isoformat() == jour
    except ValueError:
        frais = False
    if not frais:
        journal("post NBA joueurs : prévisions NBA du jour pas encore au coffre, on attend")
        return 'attente'
    try:                                                          # 931
        arena = json.loads(cf.get(CLE_ARENA) or b'{}') if not etat.get('arena') else {}
    except (ValueError, TypeError):
        arena = {}
    textes = {'x': None if etat.get('x') else texte(doc, maintenant), 'hier': None if etat.get('hier') else texte_hier(doc, maintenant),
              'arena': None if etat.get('arena') else texte_arena(arena, maintenant)}
    lundi = local.weekday() == 0                                  # 937 : l'équipe type, le lundi
    if lundi and not etat.get('equipe_n'):
        textes['equipe_n'] = texte_equipe(doc.get('equipe_type'), 'N', 'NBA')
    if lundi and not etat.get('equipe_e'):
        try:
            de = json.loads(cf.get(CLE_DOC_EUROPE) or b'{}')
        except (ValueError, TypeError):
            de = {}
        ete = de.get('equipe_type') or {}
        dimanche = (local.date() - dt.timedelta(days=1)).isoformat()
        textes['equipe_e'] = texte_equipe(ete, 'E', 'EuroLeague') if ete.get('au') == dimanche else None   # la semaine qui vient de finir seulement
    if not any(textes.values()):
        etat.update(x=True, hier=True, arena=True, equipe_n=True, equipe_e=True, le=maintenant.isoformat())
        cf.put(CLE_ETAT, json.dumps(etat).encode())
        journal('post NBA joueurs : ni match offert cette nuit, ni projections de la nuit passée — pas de post')
        return 'rien'
    if any(PO.mots_interdits(t) for t in textes.values() if t):
        journal('::warning::post NBA joueurs : brouillon retenu (mot interdit dans le texte)')
        return 'interdit'
    titres = {'x': ('📝 Brouillon X (NBA, les joueurs de la nuit) — à copier-coller', QUESTION),
              'hier': ('📝 Brouillon X (NBA, projections de la nuit passée tenues ?) — à copier-coller', QUESTION_HIER),
              'arena': ('📝 Brouillon X (Arena, « Bats la projection ») — à copier-coller', QUESTION_ARENA),
              'equipe_n': ('📝 Brouillon X (NBA, équipe type de la semaine) — à copier-coller', QUESTION_EQUIPE),
              'equipe_e': ('📝 Brouillon X (EuroLeague, équipe type de la semaine) — à copier-coller', QUESTION_EQUIPE)}
    partis = []
    for k, t in textes.items():
        if etat.get(k):
            continue
        if not t:
            etat[k] = True
            continue
        if envoyer(titres[k][0] + '\n\n' + PO.brouillon_x(t, titres[k][1])):
            etat[k] = True
            partis.append(k)
    etat['le'] = maintenant.isoformat()
    cf.put(CLE_ETAT, json.dumps(etat).encode())
    if not partis:
        journal('::warning::post NBA joueurs : envoi Telegram impossible')
        return 'echec'
    journal(f"post NBA joueurs : {', '.join(partis)} envoyé au Telegram privé")
    return 'envoye'


def main(argv):
    args = argv[1:]
    if '--essai' in args:
        f = [a for a in args if not a.startswith('--')]
        if not f:
            print('post NBA joueurs (essai) : donner un nba.json local')
            return 0
        with open(f[0], encoding='utf-8') as h:
            doc = json.load(h)
        now = dt.datetime.now(dt.timezone.utc)
        t, h = texte(doc, now), texte_hier(doc, now)
        print(PO.brouillon_x(t, QUESTION) if t else 'post NBA joueurs (essai) : pas de post du soir')
        print(PO.brouillon_x(h, QUESTION_HIER) if h else 'post NBA joueurs (essai) : pas de post « tenues ? »')
        return 1 if any(PO.mots_interdits(x) for x in (t, h) if x) else 0
    cf = PO._coffre()
    if cf is None:
        print('::warning::post NBA joueurs : coffre R2 indisponible, rien envoyé')
        return 0
    passage(cf)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
