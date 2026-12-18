#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/bilan_joueurs_x.py — paquet 1070 (18/12/2026, Lucas : « la même chose pour le basket européen », et un bilan du
lendemain dans l'esprit de celui publié pour la NBA : « Hier, on demandait qui dépasserait sa projection. Réponse : les
trois. »). LE BILAN DU LENDEMAIN des joueurs du post du soir, commun à l'Europe (basket/post_europe_joueurs.py) et à la
NBA (basket/nba/post_nba_joueurs.py).

RÈGLE (écrite avant) :
  * les joueurs jugés sont ceux du post de la veille, avec la projection PUBLIÉE dans ce post (valeur centrale et
    fourchette « 8 fois sur 10 » du site au même moment) — gardée dans l'état privé du post (« poste »), jamais
    recalculée ensuite ;
  * le réel vient du fichier du site (match terminé, feuille du joueur « r », 18 valeurs) ;
  * ✅ dans la fourchette ; ⚠️ au-dessus ; ❌ en dessous — une ligne honnête quand l'algo s'est trompé (« clairement »
    quand l'écart dépasse la moitié de la largeur de la fourchette) ; un joueur qui n'a pas joué est dit, pas jugé
    (« s'il joue ») ;
  * le triple-double seulement s'il avait été annoncé dans le post (au moins 5 %) : réussi, ou manqué de combien ;
  * jamais de prix, de cote ni de conseil (garde-fou MOTS_INTERDITS de basket/post_offerts.py, appliqué par l'appelant).
"""
import post_offerts as PO

NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
          'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation']
PARTS = {'pts_reb_pas': ('points', 'rebonds', 'passes')}
UNITES = {'points': 'pts', 'pts_reb_pas': 'pts+reb+pas', 'passes': 'passes', 'rebonds': 'rebonds'}
# pour le triple-double manqué : (singulier, pluriel, « un seul » / « une seule »)
CATS_TD = (('points', 'point', 'points', 'un seul'), ('rebonds', 'rebond', 'rebonds', 'un seul'),
           ('passes', 'passe', 'passes', 'une seule'), ('interceptions', 'interception', 'interceptions', 'une seule'),
           ('contres', 'contre', 'contres', 'un seul'))
INTRO = 'Hier, on demandait qui dépasserait sa projection.'
ENCORE = 'Ce soir, on remet ça 👀'


def court(nom):
    """« NUNN, KENDRICK » → « Nunn » (Europe) ; « Jayson Tatum » → « Tatum » (NBA)."""
    n = str(nom or '').strip()
    if ',' in n:
        return PO.nom_joueur(n, court=True)
    p = n.split()
    return p[-1] if p else ''


def triplet(v):
    """[valeur, bas, haut, …] publiés → (valeur, bas, haut) en nombres, ou None."""
    if isinstance(v, (list, tuple)) and len(v) >= 3 and all(PO.nombre(x) for x in v[:3]):
        return float(v[0]), float(v[1]), float(v[2])
    return None


def reel(doc, mid, pid):
    """La feuille du joueur dans le fichier du site : None (match pas encore terminé ou absent du fichier), 'absent'
    (match terminé, le joueur n'a pas joué) ou {statistique: valeur}."""
    m = next((x for x in doc.get('matchs') or [] if x.get('id') == mid), None)
    if not m or m.get('statut') != 'termine':
        return None
    for c in ('dom', 'ext'):
        for j in (m.get('joueurs') or {}).get(c) or []:
            if j.get('id') != pid:
                continue
            r = j.get('r')
            if not isinstance(r, list) or len(r) < len(NOMS18) or not PO.nombre(r[0]) or r[0] <= 0:
                return 'absent'
            return {s: (float(r[i]) if PO.nombre(r[i]) else None) for i, s in enumerate(NOMS18)}
    return 'absent'


def valeur(R, stat):
    if stat in PARTS:
        v = [R.get(p) for p in PARTS[stat]]
        return None if any(x is None for x in v) else sum(v)
    return R.get(stat)


def verdict(r, c, lo, hi):
    """(émoji, phrase) — la ligne honnête quand c'est hors fourchette."""
    marge = (hi - lo) / 2
    if lo <= r <= hi:
        return '✅', ("dans la fourchette de l'algo" if r >= c else "un peu en dessous, mais dans la fourchette de l'algo")
    if r > hi:
        if r - hi > marge:
            return '⚠️', f"Il explose la fourchette ({PO.fr(lo)}–{PO.fr(hi)}), et l'algo l'avait clairement sous-estimé."
        return '⚠️', f"Au-dessus de la fourchette ({PO.fr(lo)}–{PO.fr(hi)}) : l'algo l'avait sous-estimé."
    if lo - r > marge:
        return '❌', f"Bien sous la fourchette ({PO.fr(lo)}–{PO.fr(hi)}) : l'algo l'avait clairement surestimé."
    return '❌', f"Sous la fourchette ({PO.fr(lo)}–{PO.fr(hi)}) : l'algo l'avait surestimé."


def _ligne(titre, r, stat, c, lo, hi, avec_unite, detail=None):
    e, phrase = verdict(r, c, lo, hi)
    u = f' {UNITES.get(stat, stat)}' if avec_unite else ''
    base = f'{e} {titre} : {PO.fr(r)}{u} (projection {PO.fr(c)})'
    if detail and e == '✅':
        return base + ', ' + detail                       # comme l'exemple de Lucas : le détail suffit quand c'est tenu
    return base + (', ' + phrase if e == '✅' else '. ' + phrase)


def _entiers(R, *stats):
    return [int(round(R.get(s) or 0)) for s in stats]


def _detail(R):
    p, rb, pa = _entiers(R, 'points', 'rebonds', 'passes')
    return f'avec {p} pts, {rb} reb et {pa} passes'


def _noms(L):
    return L[0] if len(L) == 1 else ', '.join(L[:-1]) + ' et ' + L[-1]


def ligne_td(td, R):
    """Le triple-double annoncé : réussi, manqué de combien, ou joueur absent."""
    tete = f"🎯 Triple-double de {td['nom']}, donné à {PO.pc(td['p'])}"
    if R == 'absent':
        return tete + " : il n'a pas joué"
    vals = sorted(((R.get(s) or 0, s, un, pl, seul) for s, un, pl, seul in CATS_TD), key=lambda x: -x[0])
    p, rb, pa = _entiers(R, 'points', 'rebonds', 'passes')
    if sum(1 for v in vals if v[0] >= 10) >= 3:
        return tete + f' : réussi ✅ ({p} pts, {rb} reb, {pa} passes)'
    v, _, un, pl, seul = vals[2]
    manque = 10 - int(round(v))
    if manque == 1:
        return tete + f' : manqué pour {seul} {un} 😬'
    if manque <= 3:
        return tete + f' : manqué pour {manque} {pl} 😬'
    return tete + f' : manqué ({p} pts, {rb} reb, {pa} passes)'


def texte_bilan(poste, doc, entete, encore=False, lien=None):
    """→ (texte ou None, complet). `poste` : l'état du post de la veille ({'joueurs': [{'id', 'match', 'nom', 'eq',
    'stat', 'v'}], 'td': {'id', 'match', 'nom', 'p'} ou absent, 'extras': [{…, 'titre'}]}). `complet` : tous les matchs
    du post sont terminés dans le fichier (sinon l'appelant peut attendre le passage suivant). Texte None : aucun
    joueur jugeable. `encore` : il y a encore des matchs offerts ce soir (dernière ligne « Ce soir, on remet ça »)."""
    poste = poste or {}
    J = [x for x in poste.get('joueurs') or [] if isinstance(x, dict) and triplet(x.get('v')) and x.get('nom')]
    td = poste.get('td') if isinstance(poste.get('td'), dict) and PO.nombre((poste.get('td') or {}).get('p')) else None
    X = [x for x in poste.get('extras') or [] if isinstance(x, dict) and triplet(x.get('v')) and x.get('nom')]
    complet, lignes, dessus, joues = True, [], [], 0
    stat_prec = None
    for x in J:
        R = reel(doc, x.get('match'), x.get('id'))
        if R is None:
            complet = False
            continue
        if R == 'absent':
            lignes.append(f"⏸️ {x['nom']} n'a pas joué (projection « s'il joue »)")
            continue
        c, lo, hi = triplet(x['v'])
        r = valeur(R, x.get('stat') or 'points')
        if r is None:
            continue
        joues += 1
        if r > c:
            dessus.append(x['nom'])
        detail = _detail(R) if td and td.get('id') == x.get('id') and x.get('stat') == 'pts_reb_pas' else None
        lignes.append(_ligne(x['nom'], r, x.get('stat') or 'points', c, lo, hi, x.get('stat') != stat_prec, detail))
        stat_prec = x.get('stat')
    if not joues:
        return None, complet
    for x in X:                                           # Europe : le meilleur passeur / rebondeur attendu
        R = reel(doc, x.get('match'), x.get('id'))
        if R is None:
            complet = False
            continue
        if R == 'absent':
            lignes.append(f"⏸️ {x.get('titre', '')}, {x['nom']} : n'a pas joué")
            continue
        r = valeur(R, x.get('stat'))
        if r is not None:
            c, lo, hi = triplet(x['v'])
            lignes.append(_ligne(f"{x.get('titre', '')}, {x['nom']}", r, x.get('stat'), c, lo, hi, True))
    if td:
        R = reel(doc, td.get('match'), td.get('id'))
        if R is None:
            complet = False
        else:
            lignes.append(ligne_td(td, R))
    if not dessus:
        rep = 'aucun.'
    elif len(dessus) == joues and joues in (2, 3):
        rep = 'les deux.' if joues == 2 else 'les trois.'
    elif len(dessus) == 1 and joues > 1:
        rep = f'{dessus[0]} seulement.'
    else:
        rep = _noms(dessus) + '.'
    t = [entete, '', f'{INTRO} Réponse : {rep}'] + lignes
    if encore:
        t += ['', ENCORE]
    if lien:
        t += ['', f'Le bilan complet des projections, depuis le premier jour : {lien}']
    return '\n'.join(t), complet
