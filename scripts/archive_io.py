#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
archive_io.py — paquet 1014 (15/12/2026). LIRE UN FICHIER DE DONNÉES ARCHIVÉ AU COFFRE COMME S'IL ÉTAIT ENCORE AU DÉPÔT.

Pourquoi : scripts/archiver_vieux_mois.py envoie les vieux fichiers datés au coffre privé (R2) puis les retire du dépôt.
Un lecteur qui relit TOUT l'historique à chaque passage ne doit pas perdre ces fichiers en silence. Ce module est le
repli commun : « si absent localement, lire au coffre ».

Ce qui fait foi : l'index archives_coffre.json (à la racine du dépôt, petit), écrit par l'archiveur :
    {"schema": 1, "prefixe": "prive/archive/",
     "fichiers": {"<chemin dans le dépôt>": {"cle": "prive/archive/<chemin>", "octets": n, "sha256": "…",
                                              "famille": "…", "periode": "2026-W43", "archive_le": "2026-12-15"}}}

Pour un lecteur :
    import archive_io
    for p in archive_io.chemins('parts/hist_derives_*', racine):   # à la place de sorted(glob.glob(...))
        ...
chemins() rend, triés par chemin dans le dépôt : les fichiers présents localement, puis ceux de l'index qui manquent,
rapatriés dans un cache TEMPORAIRE hors du dépôt (ARCHIVE_CACHE, sinon <dossier temporaire>/archive_coffre) : jamais
dans le dossier de travail, donc jamais repris par un `git add -A`. Chaque fichier rapatrié est contrôlé (taille et
SHA-256 de l'index) ; un fichier du cache qui ne correspond plus est retéléchargé.

Dans un workflow : une étape avec les secrets R2 remplit le cache avant le lecteur, qui n'a alors besoin d'aucun secret :
    python scripts/archive_io.py rapatrier 'parts/hist_derives_*'

Jamais silencieux : un fichier archivé qu'on ne peut pas rapatrier (coffre indisponible, contenu différent) donne un
avertissement avec le nombre de fichiers manquants ; le lecteur continue avec ce qu'il a. Le journal ne montre que des
chemins et des tailles.
"""
import fnmatch
import hashlib
import json
import os
import sys
import tempfile

INDEX = 'archives_coffre.json'
PREFIXE = 'prive/archive/'


def cle(chemin):
    """Clé du coffre d'un chemin du dépôt (toujours avec des « / »)."""
    return PREFIXE + chemin.replace(os.sep, '/').lstrip('/')


def sha256(octets):
    return hashlib.sha256(octets).hexdigest()


def index_vide():
    return {'schema': 1, 'prefixe': PREFIXE, 'fichiers': {}}


def charger_index(racine='.'):
    """L'index du dépôt ; vide s'il est absent ou illisible (un dépôt sans archive se lit comme avant)."""
    try:
        with open(os.path.join(racine, INDEX), encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return index_vide()
    if not isinstance(d, dict) or not isinstance(d.get('fichiers'), dict):
        return index_vide()
    return d


def ecrire_index(index, racine='.'):
    """Écriture atomique, clés triées (deux passages qui ajoutent les mêmes fichiers donnent le même texte)."""
    index = dict(index)
    index['fichiers'] = {k: index['fichiers'][k] for k in sorted(index.get('fichiers') or {})}
    chemin = os.path.join(racine, INDEX)
    tmp = chemin + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(json.dumps(index, indent=1, ensure_ascii=False) + '\n')
    os.replace(tmp, chemin)


def dossier_cache():
    return os.environ.get('ARCHIVE_CACHE') or os.path.join(tempfile.gettempdir(), 'archive_coffre')


def archives(motif, racine='.', index=None):
    """[(chemin, entrée)] de l'index dont le chemin correspond au motif (style glob), triés."""
    index = charger_index(racine) if index is None else index
    return sorted((c, e) for c, e in (index.get('fichiers') or {}).items()
                  if fnmatch.fnmatchcase(c, motif) and isinstance(e, dict))


def _conforme(octets, entree):
    return octets is not None and len(octets) == entree.get('octets') and sha256(octets) == entree.get('sha256')


def _lire(chemin):
    try:
        with open(chemin, 'rb') as f:
            return f.read()
    except OSError:
        return None


def _coffre_par_defaut():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import r2_io
        return r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001 — un coffre impossible ne doit jamais faire tomber un lecteur
        return None


def rapatrier_un(chemin, entree, coffre=None, cache=None):
    """Chemin local (dans le cache) du fichier archivé, contrôlé ; None s'il ne peut pas être rendu à l'identique."""
    cache = cache or dossier_cache()
    cible = os.path.join(cache, *chemin.split('/'))
    if _conforme(_lire(cible), entree):
        return cible
    if coffre is None:
        return None
    try:
        octets = coffre.get(entree.get('cle') or cle(chemin))
    except Exception:  # noqa: BLE001
        return None
    if not _conforme(octets, entree):
        return None
    os.makedirs(os.path.dirname(cible), exist_ok=True)
    tmp = cible + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(octets)
    os.replace(tmp, cible)
    return cible


_INCONNU = object()


def chemins(motif, racine='.', coffre=_INCONNU, cache=None, index=None):
    """Fichiers du motif à lire, dans l'ordre de sorted(glob) : locaux + archivés rapatriés (voir l'en-tête)."""
    import glob
    locaux = {os.path.relpath(p, racine).replace(os.sep, '/'): p
              for p in glob.glob(os.path.join(racine, *motif.split('/')))}
    manquants = [(c, e) for c, e in archives(motif, racine, index) if c not in locaux]
    perdus = 0
    for c, e in manquants:
        p = rapatrier_un(c, e, None, cache)                       # le cache d'abord : aucun secret nécessaire
        if p is None:
            if coffre is _INCONNU:
                coffre = _coffre_par_defaut()
            p = rapatrier_un(c, e, coffre, cache)
        if p is None:
            perdus += 1
        else:
            locaux[c] = p
    if perdus:
        print(f"::warning::archive : {perdus} fichier(s) archivé(s) sur {len(manquants)} introuvable(s) pour "
              f"{motif} (coffre indisponible ?) — lecture partielle")
    return [locaux[c] for c in sorted(locaux)]


def rapatrier(motifs, racine='.', coffre=_INCONNU, cache=None):
    """Remplit le cache pour ces motifs. Rend (trouvés, manquants, octets)."""
    index = charger_index(racine)
    faits = perdus = octets = 0
    for motif in motifs:
        for c, e in archives(motif, racine, index):
            if os.path.exists(os.path.join(racine, *c.split('/'))):
                continue
            if rapatrier_un(c, e, None, cache) is None:
                if coffre is _INCONNU:
                    coffre = _coffre_par_defaut()
                if rapatrier_un(c, e, coffre, cache) is None:
                    perdus += 1
                    print(f"  manquant : {c}")
                    continue
            faits += 1
            octets += int(e.get('octets') or 0)
    return faits, perdus, octets


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2 or argv[0] != 'rapatrier':
        print("Usage : python scripts/archive_io.py rapatrier '<motif>' ['<motif>' …]")
        return 2
    faits, perdus, octets = rapatrier(argv[1:])
    print(f"archive : {faits} fichier(s) archivé(s) prêt(s) dans le cache ({octets / 1e6:.1f} Mo), {perdus} manquant(s)")
    if perdus:
        print(f"::warning::archive : {perdus} fichier(s) archivé(s) non rapatrié(s) — lecture partielle")
    return 0


if __name__ == '__main__':
    sys.exit(main())
