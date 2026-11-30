#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
controle_doublons_noms.py — un même joueur rangé sous deux noms ? (30/11/2026, paquet 580, Lucas : « fais le 1 »)

Constat : « Zachary Viiala » (nom de la liste des matchs) avait 0 match pour l'algo, alors que « Zach Viiala » en a 30
dans le classement : l'algo l'a pris pour un inconnu (99 % pour son adversaire, qui a perdu). Les liens existants
(E.unifier : mots inclus ; simulateur/identites.py : même date de naissance) ne voient pas « Zach » / « Zachary ».

CONTRÔLE SEULEMENT : rien n'est fusionné. La liste est montrée à Lucas, qui décide ; une fusion passe ensuite par
simulateur/identites.py (liste MANUELS), avec ses garde-fous.

Deux sources de preuve, de la plus sûre à la moins sûre :
  A. MÊME IDENTIFIANT TennisApi pour deux noms qui donnent deux classements différents (feuilles de match, résultats
     ITF hommes et femmes, UTR) : c'est le même joueur, à coup sûr.
  B. NOM DE LA LISTE DES MATCHS peu connu de l'algo (moins de 15 matchs) alors qu'un joueur du classement a le même
     nom de famille, un prénom compatible (même début sur 3 lettres au moins, initiale, ou orthographe proche à 0,75)
     et plus de matchs ; un SEUL candidat possible, sinon rien n'est proposé.
  C. DANS LE CLASSEMENT : deux joueurs classés, même nom de famille, autant de mots, prénoms différents mais compatibles
     (« Darya » / « Daria », « Matt » / « Matthew »), familles de 6 joueurs au plus (noms trop courants écartés). Beaucoup
     sont de vrais doublons (orthographes de l'archive contre TennisApi), mais aussi des frères et sœurs (« Peyton » /
     « Preston » Stearns) : chaque paire est À VÉRIFIER.
Sortie : simulateur/controle_doublons_noms.json ; le journal n'affiche que des nombres.
Usage : python scripts/controle_doublons_noms.py [racine]
"""
import collections
import difflib
import glob
import gzip
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))
import elo as E  # noqa: E402

PEU = 15
PROCHE = 0.75
SORTIE = os.path.join('simulateur', 'controle_doublons_noms.json')


def prenom_compatible(a, b):
    """Prénoms (premier mot) : égaux, l'un commence l'autre (3 lettres au moins), initiale, ou orthographe proche."""
    if not a or not b:
        return False
    if a == b:
        return True
    c, l = (a, b) if len(a) <= len(b) else (b, a)
    if len(c) == 1:
        return l.startswith(c)
    if len(c) >= 3 and l.startswith(c):
        return True
    return a[0] == b[0] and difflib.SequenceMatcher(None, a, b).ratio() >= PROCHE      # même initiale (« Ana » ≠ « Ioana »)


def resolveur(etat):
    """582 : les alias du classement seulement (déjà résolus, identités comprises). Le détail « identites » ne sert plus :
    il pouvait relier à rebours (« Anchisa Chanta » signalée alors qu'elle était déjà réunie)."""
    alias = dict(etat.get('alias') or {})
    return lambda n: alias.get(E.cle(n), E.cle(n))


def ids_tennisapi(racine):
    """{identifiant TennisApi: {nom: nombre de fois vu}} depuis nos fichiers de matchs."""
    out = collections.defaultdict(collections.Counter)
    motifs = ('feuilles/*.jsonl.gz', 'resultats_itf/*.jsonl.gz', 'resultats_itf_femmes/*.jsonl.gz', 'resultats_utr/*.jsonl.gz')
    for m in motifs:
        for f in sorted(glob.glob(os.path.join(racine, m))):
            try:
                with gzip.open(f, 'rt', encoding='utf-8') as fh:
                    for l in fh:
                        try:
                            r = json.loads(l)
                        except ValueError:
                            continue
                        for c in ('home', 'away'):
                            j = r.get(c) or {}
                            if isinstance(j, dict) and j.get('id') and j.get('nom'):
                                out[j['id']][j['nom']] += 1
            except OSError:
                continue
    return out


def preuve_a(ids, cle_c, J):
    """Un identifiant, plusieurs classements."""
    out = []
    for i, noms in ids.items():
        par_cle = collections.defaultdict(list)
        for n in noms:
            par_cle[cle_c(n)].append(n)
        if len(par_cle) < 2:
            continue
        lignes = sorted(({'nom': ns[0], 'cle': k, 'matchs': (J.get(k) or {}).get('matchs', 0)} for k, ns in par_cle.items()),
                        key=lambda x: -x['matchs'])
        if sum(1 for x in lignes if x['matchs'] > 0) == 0:
            continue
        out.append({'id_tennisapi': i, 'noms': lignes})
    return sorted(out, key=lambda x: -sum(n['matchs'] for n in x['noms']))


def noms_du_site(racine):
    """{nom: nombre de matchs annoncés} : les noms de la liste des matchs (journal des pronostics)."""
    c = collections.Counter()
    try:
        with open(os.path.join(racine, 'simulateur', 'pronostics_log.jsonl'), encoding='utf-8') as f:
            for l in f:
                try:
                    x = json.loads(l)
                except ValueError:
                    continue
                for k in ('home', 'away'):
                    if x.get(k):
                        c[x[k]] += 1
    except OSError:
        pass
    return c


def preuve_b(noms, cle_c, J):
    par_famille = collections.defaultdict(list)
    for k, v in J.items():
        t = E.mots(v.get('nom') or '')
        if len(t) >= 2:
            par_famille[t[-1]].append((k, t, v.get('matchs', 0)))
    out = []
    for n, vu in noms.items():
        k = cle_c(n)
        mine = (J.get(k) or {}).get('matchs', 0)
        if mine >= PEU:
            continue
        t = E.mots(n)
        if len(t) < 2:
            continue
        cands = [(k2, t2, m2) for k2, t2, m2 in par_famille.get(t[-1], ())
                 if k2 != k and m2 > mine and prenom_compatible(t[0], t2[0]) and set(t[1:-1]) <= set(t2) | set(t)]
        if len(cands) != 1:
            continue
        k2, t2, m2 = cands[0]
        out.append({'nom_site': n, 'matchs_algo': mine, 'vu_dans_les_pronostics': vu,
                    'candidat': (J.get(k2) or {}).get('nom'), 'cle_candidat': k2, 'matchs_candidat': m2})
    return sorted(out, key=lambda x: (-x['vu_dans_les_pronostics'], -x['matchs_candidat']))


def preuve_c(J, famille_max=6):
    fam = collections.defaultdict(list)
    for k, v in J.items():
        t = E.mots(v.get('nom') or '')
        if len(t) >= 2 and v.get('matchs', 0) >= 1:
            fam[t[-1]].append((k, t, v['matchs']))
    out = []
    for L in fam.values():
        if len(L) > famille_max:
            continue
        for i in range(len(L)):
            for j in range(i + 1, len(L)):
                a, b = L[i], L[j]
                if a[1][0] != b[1][0] and len(a[1]) == len(b[1]) and prenom_compatible(a[1][0], b[1][0]):
                    x, y = sorted((a, b), key=lambda z: -z[2])
                    out.append({'garde': J[x[0]].get('nom'), 'matchs_garde': x[2], 'autre': J[y[0]].get('nom'), 'matchs_autre': y[2]})
    return sorted(out, key=lambda z: -z['matchs_autre'])


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.join(ICI, '..')
    with open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8') as f:
        etat = json.load(f)
    J, cle_c = etat['joueurs'], resolveur(etat)
    a = preuve_a(ids_tennisapi(racine), cle_c, J)
    b = preuve_b(noms_du_site(racine), cle_c, J)
    c = preuve_c(J)
    doc = {'regle': ("A : même identifiant TennisApi, deux classements (sûr). B : nom de la liste des matchs à moins de "
                     f"{PEU} matchs, un seul joueur du classement au même nom de famille, prénom compatible, plus de matchs "
                     "(à vérifier). C : deux joueurs classés, même nom de famille, prénoms compatibles (à vérifier : "
                     "frères et sœurs possibles). Rien n'est fusionné."), 'meme_identifiant': a, 'prenom_compatible': b,
           'dans_le_classement': c}
    with open(os.path.join(racine, SORTIE), 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(f"Doublons de noms : {len(a)} identifiants avec deux classements, {len(b)} noms du site à vérifier, "
          f"{len(c)} paires du classement à vérifier.")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
