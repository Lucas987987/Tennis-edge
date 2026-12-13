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
    if isinstance(etat, dict) and etat.get('jour') == jour and etat.get('x'):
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
    t = texte(doc, maintenant)
    if not t:
        journal('post NBA joueurs : pas de match offert cette nuit (ou trop peu de joueurs) — pas de post')
        return 'rien'
    if PO.mots_interdits(t):
        journal('::warning::post NBA joueurs : brouillon retenu (mot interdit dans le texte)')
        return 'interdit'
    if not envoyer('📝 Brouillon X (NBA, les joueurs de la nuit) — à copier-coller\n\n' + PO.brouillon_x(t, QUESTION)):
        journal('::warning::post NBA joueurs : envoi Telegram impossible')
        return 'echec'
    cf.put(CLE_ETAT, json.dumps({'jour': jour, 'x': True, 'le': maintenant.isoformat()}).encode())
    journal('post NBA joueurs : envoyé au Telegram privé')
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
        t = texte(doc, dt.datetime.now(dt.timezone.utc))
        print(PO.brouillon_x(t, QUESTION) if t else 'post NBA joueurs (essai) : pas de post')
        return 1 if t and PO.mots_interdits(t) else 0
    cf = PO._coffre()
    if cf is None:
        print('::warning::post NBA joueurs : coffre R2 indisponible, rien envoyé')
        return 0
    passage(cf)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
