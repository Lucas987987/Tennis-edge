#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""site_leger.py — version légère des données pour les visiteurs du site (21/11/2026, paquet 328, Lucas : « vitesse »).

algo/donnees.json reste le fichier complet (vidéos, cartes, contrôles de la chaîne, fiches figées le lisent). Pour le
visiteur, au moment de publier le site (workflow pages.yml) :
  site.json      — ce que la page affiche en arrivant, sans les champs qu'elle ne lit jamais (distribution complète des
                   scores exacts, feuilles « brutes », horodatages internes…) ;
  site_plus.json — les blocs du bas de page (bilan détaillé, étalonnage, journal des changements, validation de la
                   fiabilité), chargés juste après le premier affichage.
  site_libre.json — 23/11/2026 (paquet 377) : ce que reçoit un visiteur SANS COMPTE (le worker choisit) : les deux matchs
                   offerts complets, les autres matchs réduits à l'affiche (joueurs, tournoi, heure), sans aucun
                   pourcentage avant le match ; les bilans des matchs passés restent publics.
  site_compte.json — 04/12/2026 (paquet 697, Lucas : « que les personnes créent des comptes pour avoir les % ») : ce que
                   reçoit un COMPTE GRATUIT confirmé : la version libre, plus le % de l'algo de chaque match.
La page lit site.json et, s'il manque, donnees.json : rien ne casse si ce script n'a pas tourné.
Usage : python scripts/site_leger.py algo/donnees.json <dossier de sortie>
"""
import datetime as dt
import gzip
import json
import os
import sys

INUTILES_MATCH = ('distribution_scores', 'distribution_reste', 'feuille_prevue_brute', 'feuille_fourchette_brute',
                  'horodatage', 'scores_simules', 'scores_source', 'salle_appliquee', 'commence_garde', 'salle_brut')
INUTILES_HAUT = ('qualite_horodatages', 'styles_descriptifs_source', 'bilan_lignes')
PLUS = ('bilan', 'bilan_30j', 'bilan_7j', 'journal_changements', 'validation_fiabilite')   # 1053 (16/12/2026, Lucas : « 7 derniers jours ») : bilan_7j
APRES_DETAIL = ('ecarts', 'prevu')      # 573 : détail du bilan après match, chargé après le premier affichage
# 23/11/2026 (paquet 380, Lucas) : sections internes (journal des changements, suivi de la fiabilité, données de service,
# rejeu) — jamais dans les fichiers des visiteurs ni des abonnés ; site_admin.json, servi au seul administrateur
INTERNES = ('journal_changements', 'validation_fiabilite', 'desaccords', 'qualite_donnees', 'rejoue',
            'defaites_favoris')   # 581 : pourquoi le favori a perdu (Lucas : « pas en public »)
# 581 : sections internes retirées AUSSI de la copie publique du dépôt (algo/donnees.json, version libre)
HORS_DEPOT = ('defaites_favoris',)
# 377 : champs d'un match réservé gardés dans la version libre (l'affiche seulement)
AFFICHE = ('uid', 'debut', 'debut_utc', 'tournoi', 'circuit', 'surface', 'meilleur_des', 'home', 'away', 'pays', 'en_salle')


def libre(site, maintenant=None, pct=False):
    """Version sans accès Plus : le match du jour complet, les autres matchs à l'affiche et le % de l'algo (« verrou »).
    23/11/2026 (paquet 390, Lucas : « un match commencé ne peut pas avoir toutes les statistiques affichées, juste le %
    de l'algo ») : un match déjà commencé garde en plus le % de l'algo (déjà public dans le bilan), rien d'autre."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    offert = {x.get('uid') for x in (site.get('match_du_jour'), site.get('match_offert')) if isinstance(x, dict) and x.get('uid')}   # 642 : deux offerts
    out = dict(site)
    out.pop('apercu_plus', None)
    for k in HORS_DEPOT:
        out.pop(k, None)

    def reduit(m):
        # 695 (« donner le pronostic, vendre le détail ») puis 697 (« que les personnes créent des comptes pour avoir les
        # % ») : le % de l'algo de chaque match est gratuit AVEC UN COMPTE (pct=True, site_compte.json) ; sans compte,
        # seulement une fois le match commencé (paquet 390). Le reste (scénario, fiabilité, lignes) reste à l'accès Plus.
        r = dict({k: m[k] for k in AFFICHE if k in m}, verrou=True)
        if isinstance(m.get('p_home'), (int, float)) and (pct or commence(m, maintenant)):
            r['p_home'] = m['p_home']
        return r
    out['matchs'] = [m if m.get('uid') in offert else reduit(m) for m in site.get('matchs') or []]
    out['acces'] = 'compte' if pct else 'libre'
    return out


def commence(m, maintenant):
    d = m.get('debut_utc') or m.get('debut')
    try:
        t = dt.datetime.fromisoformat(str(d).replace('Z', '+00:00'))
    except ValueError:
        return False
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)) <= maintenant


def scores_qa(m, n_tous=5, n_joueur=3):
    """04/12/2026 (paquet 683, Lucas : « enrichir Demande à l'algo ») — la distribution complète des scores exacts reste
    hors du fichier du site (trop lourde) ; « Demande à l'algo » en garde un résumé : les 5 scores les plus probables et
    les 3 plus probables de chaque joueur, [score (joueur 1 en premier), vainqueur, part des simulations]."""
    D = [x for x in (m.get('distribution_scores') or []) if isinstance(x, dict) and x.get('score') and x.get('vainqueur') in (0, 1)
         and isinstance(x.get('probabilite'), (int, float))]
    if not D:
        return None
    D.sort(key=lambda x: -x['probabilite'])
    garde = D[:n_tous] + [x for v in (0, 1) for x in [y for y in D if y['vainqueur'] == v][:n_joueur]]
    out, vus = [], set()
    for x in sorted(garde, key=lambda x: -x['probabilite']):
        s = ' '.join(f'{a}-{b}' for a, b in x['score'])
        if s not in vus:
            vus.add(s)
            out.append([s, x['vainqueur'], round(x['probabilite'], 5)])
    return out


def decouper(doc):
    site = {k: v for k, v in doc.items() if k not in INUTILES_HAUT and k not in PLUS and k not in INTERNES}
    site['matchs'] = [{k: v for k, v in m.items() if k not in INUTILES_MATCH} for m in doc.get('matchs') or []]
    for m, x in zip(site['matchs'], doc.get('matchs') or []):   # 683
        q = scores_qa(x)
        if q:
            m['scores_qa'] = q
    site['_plus'] = 'site_plus.json'
    plus = {k: doc[k] for k in PLUS if k in doc and k not in INTERNES}
    # 29/11/2026 (paquet 573, Lucas : « vitesse de l'accueil ») : le bilan après match (2/3 des données) arrive au premier
    # affichage sans le détail « prévu contre réel » (le résultat, lui, y reste : matchs terminés, score) ; le détail
    # complet suit dans site_plus.json, chargé juste après le premier affichage.
    if isinstance(doc.get('apres_match'), dict):
        site['apres_match'] = {u: {k: v for k, v in b.items() if k not in APRES_DETAIL} if isinstance(b, dict) else b
                               for u, b in doc['apres_match'].items()}
        plus['apres_match'] = doc['apres_match']
    # 03/12/2026 (paquet 643, Lucas : « le tableau de la calibration doit être public ») : annoncé contre réel, à tous
    site['bilan_calibration'] = (doc.get('bilan') or {}).get('calibration') or []
    # 03/12/2026 (paquet 656, audit PageSpeed) : les deux chiffres de la carte « preuve » du haut de page (vainqueurs trouvés,
    # top 30 %) dès le premier affichage — sans eux la carte attendait site_plus.json et poussait la page vers le bas
    bl = doc.get('bilan') or {}
    g, h = bl.get('global') or {}, (bl.get('top_confiance') or {}).get('haut') or {}
    if g.get('n') and h.get('n'):
        site['bilan_resume'] = {'global': {k: g[k] for k in ('n', 'pct') if k in g},
                                'top_confiance': {'haut': {k: h[k] for k in ('n', 'pct') if k in h}}}
        if bl.get('depuis'):                                  # 905 : la période, écrite à côté du chiffre
            site['bilan_resume']['depuis'] = bl['depuis']
    for kb in ('bilan', 'bilan_30j', 'bilan_7j'):          # 1053 (16/12/2026, Lucas : « 7 derniers jours »)
        if isinstance(plus.get(kb), dict) and 'calibration' in plus[kb]:
            plus[kb] = {k: v for k, v in plus[kb].items() if k != 'calibration'}
    return site, plus


def interne(doc):
    """380 : ce que seul l'administrateur voit (sections internes du bas de page)."""
    out = {k: doc[k] for k in INTERNES if k in doc}
    out['bilan_calibration'] = (doc.get('bilan') or {}).get('calibration') or []
    return out


def main(argv):
    src, dossier = argv[1], argv[2]
    with open(src, encoding='utf-8') as f:
        doc = json.load(f)
    site, plus = decouper(doc)
    os.makedirs(dossier, exist_ok=True)
    for nom, d in (('site.json', site), ('site_plus.json', plus), ('site_libre.json', libre(site)),
                   ('site_compte.json', libre(site, pct=True)),   # 697
                   ('site_admin.json', interne(doc))):
        b = json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        with open(os.path.join(dossier, nom), 'wb') as f:
            f.write(b)
        print(f"{nom} : {len(b) / 1e3:.0f} Ko ({len(gzip.compress(b)) / 1e3:.0f} Ko compressé)")
    b = open(src, 'rb').read()
    print(f"donnees.json : {len(b) / 1e3:.0f} Ko ({len(gzip.compress(b)) / 1e3:.0f} Ko compressé)")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
