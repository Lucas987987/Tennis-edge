#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
releases_supprimer_1117.py — 1117 (23/12/2026, Lucas : « Fais un paquet pour supprimer les releases »).

Supprime les Releases PUBLIQUES ticks-* et curves-* (relevés de prix), sans rien perdre. RÈGLE, pour chaque Release :
  1. chaque fichier est téléchargé et décompressé en entier ;
  2. il est SÛR si le coffre R2 a exactement le même, ou toutes ses lignes (r2_io.lignes_absentes), là où les scripts le
     lisent (parts/ticks/ ou parts/hist/) ;
  3. sinon il est recopié tel quel sous prive/releases_1117/<tag>/<fichier> (création seule), puis RELU (sha256). Pour
     les ticks cela suffit ; une COURBE seulement recopiée garde sa Release : Steam Pipeline (restore_curves) ne la
     retrouverait plus et recalculerait les hypothèses gelées sur un historique tronqué, sans erreur ;
  4. la Release et son tag ne sont supprimés que si TOUS ses fichiers sont sûrs et si la liste n'a pas changé entre-temps.
Un seul doute : la Release reste, le run est rouge. Les autres Releases ne sont jamais touchées. Preuve au coffre :
prive/releases_1117/_preuve.json. Relançable sans risque. Journal public : des nombres seulement.

Usage : python scripts/releases_supprimer_1117.py controler|supprimer
"""
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2_io  # noqa: E402

TAG = re.compile(r'^(ticks|curves)-20\d\d-[A-Za-z0-9-]+$')
PREFIXE = 'prive/releases_1117/'
EMPLACEMENTS = {'ticks': 'parts/ticks/', 'curves': 'parts/hist/'}      # là où les études et Steam Pipeline les lisent


def gh(*args):
    r = subprocess.run(['gh', *args], capture_output=True, text=True)
    return r.returncode, r.stdout or '', r.stderr or ''


def sha(b):
    return hashlib.sha256(b).hexdigest()


def tags(gh=gh):
    c, o, e = gh('release', 'list', '--limit', '1000', '--json', 'tagName')
    if c:
        raise RuntimeError('liste des Releases illisible')
    return sorted(x['tagName'] for x in json.loads(o or '[]') if TAG.match(x['tagName']))


def fichiers(tag, gh=gh):
    c, o, e = gh('release', 'view', tag, '--json', 'assets')
    if c:
        raise RuntimeError('Release illisible')
    return {a['name']: a.get('size') for a in json.loads(o).get('assets') or []}


def au_coffre(r2, tag, nom, data):
    """'identique' | 'contenu' | None : ce que le coffre a déjà de ce fichier."""
    d = r2.get(EMPLACEMENTS[tag.split('-')[0]] + nom)
    if d is None:
        return None
    if sha(d) == sha(data):
        return 'identique'
    try:
        return 'contenu' if nom.endswith('.gz') and not r2_io.lignes_absentes(d, data) else None
    except Exception:  # noqa: BLE001 — copie illisible : pas une preuve
        return None


def mettre_en_surete(r2, tag, nom, data):
    cle = f'{PREFIXE}{tag}/{nom}'
    if r2.get(cle) is None:
        try:
            r2.put(cle, data, create_only=True)
        except r2_io.PreconditionFailed:
            pass
    d = r2.get(cle)
    return 'recopie' if d is not None and sha(d) == sha(data) else None


def verifier(r2, tag, gh=gh):
    """{fichier: {statut, sha256, octets}} ; statut None = pas sûr."""
    out = {}
    for nom, taille in sorted(fichiers(tag, gh).items()):
        with tempfile.TemporaryDirectory() as d:
            c, _, _ = gh('release', 'download', tag, '--pattern', nom, '--dir', d, '--clobber')
            p = os.path.join(d, nom)
            if c or not os.path.isfile(p):
                out[nom] = {'statut': None, 'raison': 'telechargement'}
                continue
            with open(p, 'rb') as f:
                data = f.read()
        if taille is not None and len(data) != taille:
            out[nom] = {'statut': None, 'raison': 'taille'}
            continue
        # un fichier illisible n'est pas jeté non plus : il est recopié tel quel
        s = au_coffre(r2, tag, nom, data) or mettre_en_surete(r2, tag, nom, data)
        out[nom] = {'statut': s, 'sha256': sha(data), 'octets': len(data)}
    return out


def passage(r2, etape, gh=gh, journal=print):
    preuve, refus = {}, 0
    L = tags(gh)
    journal(f'Releases ticks-* et curves-* trouvées : {len(L)}')
    for tag in L:
        v = verifier(r2, tag, gh)
        n = {s: sum(x['statut'] == s for x in v.values()) for s in ('identique', 'contenu', 'recopie', None)}
        sur = bool(v) and n[None] == 0 and not (tag.startswith('curves-') and n['recopie'])
        journal(f"  {tag} : {len(v)} fichier(s) · {n['identique']} identiques au coffre · {n['contenu']} contenus dans le "
                f"coffre · {n['recopie']} recopiés · {n[None]} non sûrs")
        preuve[tag] = {'fichiers': v, 'sur': sur, 'supprimee': False}
        if not sur:
            refus += 1
            continue
        if etape != 'supprimer':
            continue
        # preuve écrite AVANT la suppression
        r2.put(f'{PREFIXE}_preuve_{tag}.json', json.dumps(preuve[tag], indent=1).encode(), content_type='application/json')
        if set(fichiers(tag, gh)) != set(v):
            journal(f'  {tag} : la liste a changé pendant le contrôle, gardée')
            refus += 1
            continue
        c, _, _ = gh('release', 'delete', tag, '--cleanup-tag', '--yes')
        preuve[tag]['supprimee'] = c == 0
        journal(f"  {tag} : {'supprimée' if c == 0 else 'suppression refusée par GitHub'}")
        refus += c != 0
    r2.put(PREFIXE + '_preuve.json', json.dumps({'le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'etape': etape, 'releases': preuve}, indent=1).encode(), content_type='application/json')
    journal(f"Bilan : {sum(p['supprimee'] for p in preuve.values())} supprimée(s), {refus} gardée(s) par prudence")
    return 1 if refus else 0


def main(argv):
    etape = argv[1] if len(argv) > 1 else 'controler'
    if etape not in ('controler', 'supprimer'):
        print('usage : releases_supprimer_1117.py controler|supprimer')
        return 2
    r2 = r2_io.client()
    if r2 is None:
        print('::error::coffre R2 indisponible : aucune Release touchée')
        return 1
    return passage(r2, etape)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
