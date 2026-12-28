#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/installer_lecteur.py — paquet 1142 (1146 : le moteur Tesseract seul, sans tesseract.js). Envoie le lecteur de
tickets embarqué (le moteur et la langue française, versions figées dans .github/workflows/lecteur_tickets.yml) au coffre, sous site/algo/lecteur/, d'où le
worker le sert (/lecteur/…). La page /bankroll s'en sert pour lire la photo d'un ticket SUR LE TÉLÉPHONE : la photo n'est
jamais envoyée. N'affiche que des noms de fichiers et des tailles.

Usage : python3 scripts/installer_lecteur.py DOSSIER
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

NOM = re.compile(r'^[a-z0-9][a-z0-9.-]{2,60}\.(?:js|gz)$')
TYPES = {'js': 'text/javascript; charset=utf-8', 'gz': 'application/gzip'}
ATTENDUS = ('tesseract-core-simd-lstm.wasm.js', 'tesseract-core-lstm.wasm.js', 'fra.traineddata.gz')   # 1146 : plus de tesseract.js


def fichiers(dossier):
    L = sorted(f for f in os.listdir(dossier) if NOM.match(f) and os.path.isfile(os.path.join(dossier, f)))
    manque = [f for f in ATTENDUS if f not in L]
    if manque:
        raise SystemExit(f'::error::lecteur incomplet : {manque}')
    return L


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    dossier = argv[0]
    L = fichiers(dossier)
    import r2_io
    r2 = r2_io.client()
    if r2 is None:
        print('::error::R2 indisponible')
        return 1
    for f in L:
        with open(os.path.join(dossier, f), 'rb') as h:
            data = h.read()
        r2.put('site/algo/lecteur/' + f, data, content_type=TYPES[f.rsplit('.', 1)[1]])
        print(f'{f} : {len(data)} octets')
    return 0


if __name__ == '__main__':
    sys.exit(main())
