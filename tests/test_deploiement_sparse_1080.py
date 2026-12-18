# -*- coding: utf-8 -*-
"""Paquet 1080 (18/12/2026) : le déploiement du worker (deploy_algo.yml) ne copie qu'une partie du dépôt (sparse, mode
« cone ») puis lance les tests .mjs listés. Un test qui lit un fichier hors de cette copie fait échouer le déploiement
en production : c'est arrivé du paquet 1073 au paquet 1079 (test_basket_resultats_1073.mjs lisait un .yml absent).
Ce test refait la règle du mode cone et vérifie que chaque fichier lu par un test du déploiement est bien copié."""
import os
import posixpath
import re

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF = os.path.join(RACINE, '.github', 'workflows', 'deploy_algo.yml')


def _texte(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def liste_sparse(y):
    lignes = y.split('\n')
    i = next(k for k, l in enumerate(lignes) if l.strip() == 'sparse-checkout: |')
    retrait = len(lignes[i + 1]) - len(lignes[i + 1].lstrip())
    out = []
    for l in lignes[i + 1:]:
        if not l.strip() or len(l) - len(l.lstrip()) < retrait:
            break
        out.append(l.strip())
    return out


def couvert(chemin, entrees):
    """Mode cone : chaque entrée est un dossier, copié en entier ; les fichiers posés directement dans chacun de ses
    dossiers parents (et à la racine) sont copiés aussi."""
    if '/' not in chemin:
        return True
    for e in entrees:
        e = e.strip('/')
        if chemin == e or chemin.startswith(e + '/'):
            return True
        parents, d = {''}, e
        while '/' in d:
            d = d.rsplit('/', 1)[0]
            parents.add(d)
        if posixpath.dirname(chemin) in parents:
            return True
    return False


def fichiers_lus(mjs):
    t = _texte(os.path.join(RACINE, mjs))
    out = set()
    for m in re.finditer(r"new URL\(['`]((?:\.\./)+)([^'`$]+)['`]", t):
        base = posixpath.normpath(posixpath.join('workers/algo', m.group(1) + m.group(2)))
        out.add(base)
    for m in re.finditer(r"new URL\(['`]\./([^'`$]+)['`]", t):
        out.add('workers/algo/' + m.group(1))
    for m in re.finditer(r"path\.join\(ICI((?:\s*,\s*'[^']+')+)\)", t):
        parts = re.findall(r"'([^']+)'", m.group(1))
        out.add(posixpath.normpath(posixpath.join('workers/algo', *parts)))
    return out


def test_tests_du_deploiement_ne_lisent_que_la_copie():
    y = _texte(WF)
    entrees = liste_sparse(y)
    cmd = re.search(r'node --test ([^#\n]+)', y).group(1).split()
    assert cmd, 'liste des tests introuvable'
    manquants = []
    for mjs in cmd:
        assert os.path.exists(os.path.join(RACINE, mjs)), mjs
        for f in fichiers_lus(mjs):
            if not couvert(f, entrees):
                manquants.append((mjs, f))
    assert not manquants, manquants


def test_regle_cone():
    E = ['workers/algo', 'scripts/coffre.py', '.github/workflows/deploy_algo.yml']
    assert couvert('workers/algo/x/y.js', E)
    assert couvert('scripts/coffre.py', E)
    assert couvert('.github/workflows/autre.yml', E)
    assert not couvert('algo/basket.html', E)
    assert not couvert('basket/previsions.py', E)
