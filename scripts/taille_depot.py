#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
taille_depot.py — taille du dépôt et de ses gros dossiers (29/10/2026), via l'API GitHub (aucun téléchargement).

Pourquoi : journaux après match, résultats ITF, feuilles et points s'ajoutent chaque jour. GitHub recommande de rester
sous 1 Go (alerte ici à 800 Mo) ; au-delà, les vieux mois peuvent partir au coffre R2. Affiché dans le journal du run
du lundi (aucune donnée privée : des tailles seulement).
Usage : GITHUB_TOKEN=… GITHUB_REPOSITORY=propriétaire/dépôt python scripts/taille_depot.py

15/12/2026 (paquet 1014) — trois mesures, pour voir l'effet d'un archivage :
  1. le dépôt chez GitHub, HISTORIQUE COMPRIS (ce que l'alerte regarde) : retirer des fichiers ne le fait pas baisser,
     les anciennes versions restent dans l'historique ;
  2. le CONTENU ACTUEL de la branche (l'arbre git, sans l'historique) et ses 10 plus gros dossiers : c'est lui que
     l'archivage au coffre fait baisser (workflows « Archiver les vieux mois au coffre » et « Historique courbes → R2 ») ;
  3. le DOSSIER DE TRAVAIL de ce run, hors .git, et ses 10 plus gros dossiers : ce que ce run a réellement téléchargé
     (un run à extrait partiel n'a qu'une partie du contenu).
L'avertissement dit lequel des deux pèse : le contenu (à archiver) ou l'historique (l'archivage n'y peut rien).
"""
import json
import os
import sys
import urllib.request

ALERTE_MO = 800
ALERTE_CONTENU_MO = 400      # contenu actuel de la branche : au-delà, il reste des fichiers à envoyer au coffre
TOP = 10


def api(chemin, jeton):
    req = urllib.request.Request(f"https://api.github.com{chemin}", headers={
        'Authorization': f'Bearer {jeton}', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def par_dossier(arbre, profondeur=1):
    """{dossier de tête: octets} depuis un arbre git récursif (blobs seulement)."""
    out = {}
    for e in arbre.get('tree') or []:
        if e.get('type') != 'blob':
            continue
        tete = '/'.join(e['path'].split('/')[:profondeur]) if '/' in e['path'] else '(racine)'
        out[tete] = out.get(tete, 0) + int(e.get('size') or 0)
    return out


def dossier_de_travail(racine='.'):
    """(octets, {dossier de tête: octets}) du dossier de travail, hors .git (liens non suivis)."""
    total, out = 0, {}
    for dossier, sous, fichiers in os.walk(racine):
        if os.path.abspath(dossier) == os.path.abspath(racine):
            sous[:] = [d for d in sous if d != '.git']
        rel = os.path.relpath(dossier, racine)
        tete = '(racine)' if rel == '.' else rel.split(os.sep)[0]
        for f in fichiers:
            try:
                o = os.lstat(os.path.join(dossier, f)).st_size
            except OSError:
                continue
            total += o
            out[tete] = out.get(tete, 0) + o
    return total, out


def lignes_top(D, n=TOP):
    return [f"  {k:<28} {v / 1e6:8.1f} Mo" for k, v in sorted(D.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]


def message_alerte(total_mo, contenu_mo):
    """Le texte de l'avertissement, ou None sous le seuil."""
    if total_mo < ALERTE_MO:
        return None
    tete = (f"Dépôt à {total_mo:.0f} Mo historique compris (alerte {ALERTE_MO} Mo), dont {contenu_mo:.0f} Mo de contenu "
            f"actuel et environ {max(total_mo - contenu_mo, 0):.0f} Mo d'historique")
    if contenu_mo >= ALERTE_CONTENU_MO:
        return tete + (" : envoyer les vieux fichiers au coffre R2 (Actions → « Archiver les vieux mois au coffre », et "
                       "« Historique courbes → R2 (migration) » étape migrer). L'historique, lui, ne baissera pas.")
    return tete + (" : le contenu est déjà allégé, le reste est l'historique git, que l'archivage ne réduit pas "
                   "(seul un dépôt neuf le ferait ; rien d'urgent tant que les runs restent rapides).")


def main():
    travail, T = dossier_de_travail('.')
    print(f"Dossier de travail de ce run (hors .git) : {travail / 1e6:.0f} Mo")
    for ligne in lignes_top(T):
        print(ligne)
    jeton, depot = os.environ.get('GITHUB_TOKEN'), os.environ.get('GITHUB_REPOSITORY')
    if not jeton or not depot:
        print('GITHUB_TOKEN / GITHUB_REPOSITORY absents : rien à mesurer.')
        return 0
    info = api(f"/repos/{depot}", jeton)
    total_mo = info.get('size', 0) / 1024                     # l'API donne des Ko (historique compris)
    arbre = api(f"/repos/{depot}/git/trees/{info.get('default_branch', 'main')}?recursive=1", jeton)
    D = sorted(par_dossier(arbre).items(), key=lambda kv: -kv[1])
    contenu_mo = sum(v for _, v in D) / 1e6
    print(f"Taille du dépôt (historique compris) : {total_mo:.0f} Mo · contenu actuel de la branche : "
          f"{contenu_mo:.0f} Mo{' (arbre tronqué par GitHub)' if arbre.get('truncated') else ''}")
    for ligne in lignes_top(dict(D)):
        print(ligne)
    alerte = message_alerte(total_mo, contenu_mo)
    if alerte:
        print(f"::warning::{alerte}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
