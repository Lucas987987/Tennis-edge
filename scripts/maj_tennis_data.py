#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
maj_tennis_data.py — paquet 875 (11/12/2026). Tient à jour historique/tennis_data.csv.gz (tennis-data.co.uk : ATP et
WTA, circuit principal, cote de clôture Pinnacle), qui s'arrêtait en janvier 2026. Lu par scripts/bilan_cotes.py (le
bilan de chaque joueur face à ses cotes, accès Plus).

Chaque lundi (workflow « Historique tennis-data »), les saisons de l'année (et de l'année d'avant en janvier) sont
téléchargées et converties en CSV (atp_AAAA.csv, wta_AAAA.csv) ; ce script AJOUTE seulement les matchs nouveaux
(même date, même circuit, même vainqueur et même perdant : déjà là), terminés (Comment « Completed ») et avec les
deux cotes. Rien n'est jamais retiré ni modifié. Aucune cote dans le journal des Actions : des nombres de matchs.

Usage : python scripts/maj_tennis_data.py DOSSIER_DES_CSV [racine]
"""
import csv
import datetime as dt
import glob
import gzip
import io
import os
import sys

CHAMPS = ('date', 'circuit', 'vainqueur', 'perdant', 'psw', 'psl', 'tournoi', 'surface', 'avgw', 'avgl')   # 878 : + cotes moyennes des books


def _date(s):
    s = str(s or '').strip()
    for f in ('%Y-%m-%d', '%d/%m/%Y', '%Y-%m-%d %H:%M:%S'):
        try:
            return dt.datetime.strptime(s[:19] if 'H' in f else s[:10], f).date()
        except ValueError:
            continue
    return None


def _cote(x):
    try:
        v = float(str(x).replace(',', '.'))
    except (TypeError, ValueError):
        return None
    return v if 1.0 < v < 100 else None


def lire_saisons(dossier):
    """Les lignes des CSV atp_AAAA.csv / wta_AAAA.csv au format de l'historique."""
    out = []
    for p in sorted(glob.glob(os.path.join(dossier, '*.csv'))):
        b = os.path.basename(p).lower()
        circ = 'WTA' if b.startswith('wta') else 'ATP' if b.startswith('atp') else None
        if not circ:
            continue
        with open(p, newline='', encoding='utf-8', errors='replace') as f:
            for r in csv.DictReader(f):
                if (r.get('Comment') or 'Completed').strip() != 'Completed':
                    continue
                d, w, l_ = _date(r.get('Date')), (r.get('Winner') or '').strip(), (r.get('Loser') or '').strip()
                pw, pl = _cote(r.get('PSW')), _cote(r.get('PSL'))
                if not d or not w or not l_ or not pw or not pl:
                    continue
                aw, al = _cote(r.get('AvgW')), _cote(r.get('AvgL'))
                out.append({'date': d.isoformat(), 'circuit': circ, 'vainqueur': w, 'perdant': l_, 'psw': f'{pw:.3f}',
                            'psl': f'{pl:.3f}', 'tournoi': (r.get('Tournament') or '').strip(), 'surface': (r.get('Surface') or '').strip(),
                            'avgw': f'{aw:.3f}' if aw else '', 'avgl': f'{al:.3f}' if al else ''})
    return out


def fusionner(chemin, nouvelles):
    """Ajoute à l'historique les lignes absentes ; 878 : complète aussi les cotes moyennes (avgw, avgl) d'une ligne
    déjà là qui ne les a pas (jamais rien d'autre n'est modifié). Rend (avant, ajoutées)."""
    anciennes = []
    try:
        with gzip.open(chemin, 'rt', encoding='utf-8-sig', newline='') as f:
            anciennes = list(csv.DictReader(f))
    except OSError:
        pass
    index = {(r['date'], r['circuit'], r['vainqueur'], r['perdant']): r for r in anciennes}
    ajout, completees = [], 0
    for r in nouvelles:
        k = (r['date'], r['circuit'], r['vainqueur'], r['perdant'])
        if k not in index:
            index[k] = r
            ajout.append(r)
        elif r.get('avgw') and not index[k].get('avgw'):
            index[k]['avgw'], index[k]['avgl'] = r['avgw'], r['avgl']
            completees += 1
    fusionner.completees = completees
    if ajout or completees:
        tout = sorted(anciennes + ajout, key=lambda r: (r['date'], r['circuit']))
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=CHAMPS, extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        w.writerows(tout)
        with gzip.open(chemin, 'wt', encoding='utf-8', newline='') as f:
            f.write(buf.getvalue())
    return len(anciennes), len(ajout)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    racine = argv[2] if len(argv) > 2 else '.'
    n0, n = fusionner(os.path.join(racine, 'historique', 'tennis_data.csv.gz'), lire_saisons(argv[1]))
    print(f'Historique tennis-data : {n0} matchs, {n} ajoutés, {getattr(fusionner, "completees", 0)} complétés (cotes moyennes).')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
