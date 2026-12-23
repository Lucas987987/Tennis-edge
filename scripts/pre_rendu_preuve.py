#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pre_rendu_preuve.py — les chiffres de la carte « preuve » écrits DANS la page publiée (12/12/2026, paquet 905).

Audit du 12/12/2026 : un robot (ou Google) qui lit la page sans lancer ses scripts voyait « — % » en haut de l'accueil
français. RÈGLE : au moment de publier (workflow pages.yml, après site_leger.py), on remplace dans _site/algo/index.html
les deux tirets de la carte par les chiffres du bilan publié (site.json → bilan_resume : vainqueurs trouvés et top 30 %,
depuis le début du bilan), en français — la page les réécrit ensuite dans la langue du visiteur, comme avant. Rien n'est
inventé : sans bilan_resume (moins de 30 matchs, fichier absent), la page reste telle quelle.
Usage : python scripts/pre_rendu_preuve.py _site/algo
"""
import datetime as dt
import json
import os
import sys

MOIS = ('janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.')
VIDE_PCT = '<b id="pv-pct">— %</b>'
VIDE_TOP = '<b id="pv-top">— %</b>'
VIDE_L = '<span id="pv-pct-l">vainqueurs trouvés sur … matchs</span>'
VIDE_N = '<span id="hp-n"></span>'   # 1119 : « Déjà N matchs de tennis vérifiés. » dans la présentation de l'accueil


def pc(x):
    return f'{float(x):.1f}'.replace('.', ',') + ' %'


def milliers(n):
    return f'{int(n):,}'.replace(',', ' ')


def date_courte(iso):
    try:
        d = dt.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ''
    return f'{d.day}{"er" if d.day == 1 else ""} {MOIS[d.month - 1]}'


def pre_rendre(html, resume):
    """→ la page avec les chiffres, ou inchangée si le résumé est incomplet."""
    g = (resume or {}).get('global') or {}
    h = ((resume or {}).get('top_confiance') or {}).get('haut') or {}
    if not (g.get('n') and g.get('pct') is not None and h.get('pct') is not None) or VIDE_PCT not in html:
        return html
    dep = date_courte(resume.get('depuis') or '')
    lab = f'vainqueurs trouvés sur {milliers(g["n"])} matchs' + (f', depuis le {dep}' if dep else '')
    return (html.replace(VIDE_PCT, f'<b id="pv-pct">{pc(g["pct"])}</b>', 1)
                .replace(VIDE_TOP, f'<b id="pv-top">{pc(h["pct"])}</b>', 1)
                .replace(VIDE_L, f'<span id="pv-pct-l">{lab}</span>', 1)
                .replace(VIDE_N, f'<span id="hp-n">Déjà {milliers(g["n"])} matchs de tennis vérifiés.</span>', 1))


def main(argv):
    dossier = argv[1] if len(argv) > 1 else '_site/algo'
    try:
        with open(os.path.join(dossier, 'site.json'), encoding='utf-8') as f:
            resume = json.load(f).get('bilan_resume')
        p = os.path.join(dossier, 'index.html')
        with open(p, encoding='utf-8') as f:
            html = f.read()
    except (OSError, ValueError) as x:
        print(f'::warning::preuve non pré-remplie : {type(x).__name__}')
        return 0
    neuf = pre_rendre(html, resume)
    if neuf != html:
        with open(p, 'w', encoding='utf-8') as f:
            f.write(neuf)
        print('preuve pré-remplie dans la page')
    else:
        print('preuve : rien à pré-remplir')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
