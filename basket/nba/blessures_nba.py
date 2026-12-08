#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/blessures_nba.py — paquet 778 (08/12/2026, Lucas : « oui » à la lecture du rapport officiel des blessures).

La NBA publie, plusieurs fois par jour, un rapport officiel (PDF public) : pour chaque match du jour, chaque joueur
annoncé Out / Doubtful / Questionable / Probable / Available, avec la raison (blessure, repos, G League…). La sonde du
08/12 (paquet 761) l'a vérifié depuis GitHub : la page officielle liste les rapports de la saison, le PDF se lit.

Deux usages, deux modes, à chaque passage du workflow « Basket - collecte NBA » :
  (1) le jour même : le dernier rapport publié → basket/nba/blessures/<saison>.json.gz, jour par jour, un instantané
      par passage (heure de New York), pour savoir AVANT le match qui sera absent ;
  (2) l'historique : pour chaque jour de match déjà collecté (feuilles ESPN, basket/nba/brut) depuis la saison 2021-22,
      un rapport de fin d'après-midi (heure de New York, avant les premiers matchs du soir), pour que l'étude NBA puisse
      mesurer ce que valent les absents annoncés. Reprenable, plafonné en temps.
On garde le texte brut du PDF (compressé) en plus des lignes lues : le lecteur pourra être corrigé et relancé.
Aucun modèle, aucun %, aucune cote.

Usage : python basket/nba/blessures_nba.py [--minutes 12] [--depuis 2021-10-19] [--echantillon DOSSIER]
"""
import argparse
import datetime as dt
import glob
import gzip
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
DOSSIER = os.path.join(ICI, 'blessures')
BRUT = os.path.join(ICI, 'brut')
BASE_PDF = 'https://ak-static.cms.nba.com/referee/injury/'
PAGE = 'https://official.nba.com/nba-injury-report-{a}-{b:02d}-season/'
UA = {'User-Agent': 'Mozilla/5.0 (GameSetAlgo collecte basket ; lecture seule)'}
PAUSE = 0.4
DEPUIS = dt.date(2021, 10, 19)
STATUTS = ('Out', 'Doubtful', 'Questionable', 'Probable', 'Available')
# heures essayées pour un jour passé (heure de New York), de la plus utile à la moins utile : fin d'après-midi
HEURES_HISTO = ('05PM', '05_30PM', '04PM', '06PM', '04_30PM', '05_15PM', '05_45PM', '03PM', '06_30PM', '01PM')
EQUIPES = ('Atlanta Hawks', 'Boston Celtics', 'Brooklyn Nets', 'Charlotte Hornets', 'Chicago Bulls', 'Cleveland Cavaliers',
           'Dallas Mavericks', 'Denver Nuggets', 'Detroit Pistons', 'Golden State Warriors', 'Houston Rockets',
           'Indiana Pacers', 'LA Clippers', 'Los Angeles Clippers', 'Los Angeles Lakers', 'Memphis Grizzlies', 'Miami Heat',
           'Milwaukee Bucks', 'Minnesota Timberwolves', 'New Orleans Pelicans', 'New York Knicks', 'Oklahoma City Thunder',
           'Orlando Magic', 'Philadelphia 76ers', 'Phoenix Suns', 'Portland Trail Blazers', 'Sacramento Kings',
           'San Antonio Spurs', 'Toronto Raptors', 'Utah Jazz', 'Washington Wizards')


def http(url, binaire=False, essais=3):
    for i in range(essais):
        time.sleep(PAUSE * (1 + 3 * i))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                x = r.read()
                return r.status, x if binaire else x.decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return e.code, b'' if binaire else ''
        except Exception:  # noqa: BLE001
            pass
    return 'erreur', b'' if binaire else ''


def new_york(t_utc):
    from zoneinfo import ZoneInfo
    return t_utc.astimezone(ZoneInfo('America/New_York'))


def saison_de(d):
    """Année de DÉBUT de la saison NBA d'un jour (octobre → septembre ; 2020 : fin de saison en octobre)."""
    return d.year if d.month >= 10 and not (d.year == 2020 and d.month == 10 and d.day <= 12) else d.year - 1


# ------------------------------------------------------------------------------------------------- lecture du PDF
def texte_pdf(octets):
    from pypdf import PdfReader          # installé par le workflow (pas importé ailleurs : tests sur du texte)
    return '\n'.join((p.extract_text() or '') for p in PdfReader(io.BytesIO(octets)).pages)


def nom_joueur(x):
    """« Jones Jr., Derrick » → « Derrick Jones Jr. »."""
    nom, _, prenom = x.partition(',')
    return f'{prenom.strip()} {nom.strip()}'.strip()


def analyser(texte):
    """Texte du rapport → {'lignes': [[date, heure, rencontre, équipe, joueur, statut, raison]], 'non_transmis': [[date,
    heure, rencontre, équipe]]}. Les colonnes répétées (date, heure, rencontre, équipe) sont reportées d'une ligne à
    l'autre ; une ligne sans statut prolonge la raison de la précédente."""
    lignes, non = [], []
    date = heure = rencontre = equipe = None
    for brut in texte.splitlines():
        x = ' '.join(brut.split())
        if not x or x.startswith('Injury Report:') or re.match(r'^Page \d+ of \d+$', x) or x.startswith('Game Date'):
            continue
        m = re.match(r'^(\d{2}/\d{2}/\d{4})\s*(.*)$', x)
        if m:
            date, x = m.group(1), m.group(2)
        m = re.match(r'^(\d{2}:\d{2})\s*\(ET\)\s*(.*)$', x)
        if m:
            heure, x = m.group(1), m.group(2)
        m = re.match(r'^([A-Z]{2,4}@[A-Z]{2,4})\s*(.*)$', x)
        if m:
            rencontre, x = m.group(1), m.group(2)
        for e in sorted(EQUIPES, key=len, reverse=True):
            if x.startswith(e):
                equipe, x = e, x[len(e):].strip()
                break
        if x.startswith('NOT YET SUBMITTED'):
            non.append([date, heure, rencontre, equipe])
            continue
        m = re.match(r'^(.+?,\s*\S.*?)\s+(' + '|'.join(STATUTS) + r')\b\s*(.*)$', x)
        if m and equipe:
            lignes.append([date, heure, rencontre, equipe, nom_joueur(m.group(1)), m.group(2), m.group(3).strip()])
        elif x and lignes and not m:
            lignes[-1][6] = (lignes[-1][6] + ' ' + x).strip()          # suite de la raison
    return {'lignes': lignes, 'non_transmis': non}


def nom_rapport(t_ny):
    """Nom du fichier publié à l'heure t (New York) : « _05PM » à l'heure pile, « _05_30PM » sinon."""
    h12, ap = t_ny.hour % 12 or 12, ('AM' if t_ny.hour < 12 else 'PM')
    if t_ny.minute == 0:
        return f'Injury-Report_{t_ny:%Y-%m-%d}_{h12:02d}{ap}.pdf'
    return f'Injury-Report_{t_ny:%Y-%m-%d}_{h12:02d}_{t_ny.minute:02d}{ap}.pdf'


def cle_nom(nom):
    """Pour trier des noms de rapports par heure : (date, minutes depuis minuit)."""
    m = re.match(r'Injury-Report_(\d{4}-\d{2}-\d{2})_(\d{2})(?:_(\d{2}))?(AM|PM)\.pdf$', nom)
    if not m:
        return ('', -1)
    h = int(m.group(2)) % 12 + (12 if m.group(4) == 'PM' else 0)
    return (m.group(1), 60 * h + int(m.group(3) or 0))


def derniers_rapports(html):
    noms = set(re.findall(r'Injury-Report_[0-9A-Za-z_\-]+\.pdf', html or ''))
    return sorted(noms, key=cle_nom)


# ------------------------------------------------------------------------------------------------- stockage
def chemin(saison):
    return os.path.join(DOSSIER, f'NBA{saison}_blessures.json.gz')


def lire(saison):
    try:
        with gzip.open(chemin(saison), 'rt', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {'saison': saison, 'jours': {}, 'introuvables': []}


def ecrire(doc):
    os.makedirs(DOSSIER, exist_ok=True)
    tmp = chemin(doc['saison']) + '.tmp'
    with gzip.GzipFile(tmp, 'wb', compresslevel=9, mtime=0) as f:
        f.write(json.dumps(doc, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8'))
    os.replace(tmp, chemin(doc['saison']))


def jours_de_match(depuis):
    """Les jours (heure de New York) où des matchs ont été joués, d'après les feuilles déjà collectées."""
    out = set()
    for f in glob.glob(os.path.join(BRUT, 'NBA*.json.gz')):
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                d = json.load(h)
        except (OSError, ValueError):
            continue
        for m in (d.get('matchs') or {}).values():
            try:
                t = dt.datetime.fromisoformat(str(m.get('date')).replace('Z', '+00:00'))
            except ValueError:
                continue
            j = new_york(t).date()
            if j >= depuis:
                out.add(j)
    return sorted(out)


# ------------------------------------------------------------------------------------------------- collecte
def collecter(minutes=12, maintenant=None, get=http, journal=print, depuis=DEPUIS, echantillon=''):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    ny = new_york(maintenant)
    fin = time.time() + 60 * minutes
    docs, modif = {}, set()
    doc_de = lambda d: docs.get(saison_de(d)) or docs.setdefault(saison_de(d), lire(saison_de(d)))
    # (1) le jour même : le dernier rapport de la page officielle
    s0 = saison_de(ny.date())
    st, html = get(PAGE.format(a=s0, b=(s0 + 1) % 100))
    noms = [n for n in derniers_rapports(html) if cle_nom(n)[0] == ny.date().isoformat()]
    if not noms:                                                  # page muette : les noms possibles des 3 dernières heures
        t = ny.replace(second=0, microsecond=0, minute=ny.minute - ny.minute % 15)
        for k in range(13):
            n = nom_rapport(t - dt.timedelta(minutes=15 * k))
            if get(BASE_PDF + n, binaire=True)[0] == 200:
                noms = [n]
                break
    if noms:
        n = noms[-1]
        st, pdf = get(BASE_PDF + n, binaire=True)
        try:
            txt = texte_pdf(pdf) if st == 200 else None
        except Exception as e:  # noqa: BLE001 — un PDF illisible ne bloque rien
            txt = None
            journal(f'Rapport du jour {n} illisible : {type(e).__name__}')
        if txt is not None:
            a = analyser(txt)
            doc = doc_de(ny.date())
            jour = doc['jours'].setdefault(ny.date().isoformat(), {})
            jour.setdefault('instantanes', {})[n] = {'lignes': a['lignes'], 'non_transmis': a['non_transmis']}
            jour['dernier'] = n
            modif.add(saison_de(ny.date()))
            journal(f'Aujourd\'hui ({ny.date()}) : {n}, {len(a["lignes"])} joueurs annoncés '
                    f'({sum(1 for x in a["lignes"] if x[5] == "Out")} Out), {len(a["non_transmis"])} équipes pas encore transmises.')
            if echantillon:
                os.makedirs(echantillon, exist_ok=True)
                with open(os.path.join(echantillon, 'rapport_blessures_extrait.txt'), 'w', encoding='utf-8') as f:
                    f.write('\n'.join(txt.splitlines()[:60]))
    else:
        journal(f'Aujourd\'hui ({ny.date()}) : aucun rapport trouvé (page {st}).')
    # (2) l'historique, du plus ancien au plus récent
    faits = trouves = 0
    for j in jours_de_match(depuis):
        if time.time() > fin or j >= ny.date():
            break
        doc = doc_de(j)
        if j.isoformat() in doc['jours'] and doc['jours'][j.isoformat()].get('historique'):
            continue
        if j.isoformat() in doc['introuvables']:
            continue
        faits += 1
        ok = None
        for h in HEURES_HISTO:
            n = f'Injury-Report_{j.isoformat()}_{h}.pdf'
            st, pdf = get(BASE_PDF + n, binaire=True)
            if st == 200 and pdf:
                ok = (n, pdf)
                break
        if not ok:
            doc['introuvables'].append(j.isoformat())
            modif.add(saison_de(j))
            continue
        try:
            txt = texte_pdf(ok[1])
        except Exception:  # noqa: BLE001 — un PDF illisible : noté, on passe
            doc['introuvables'].append(j.isoformat())
            modif.add(saison_de(j))
            continue
        a = analyser(txt)
        doc['jours'].setdefault(j.isoformat(), {})['historique'] = {'rapport': ok[0], 'lignes': a['lignes'],
                                                                     'non_transmis': a['non_transmis'],
                                                                     'texte': txt}
        modif.add(saison_de(j))
        trouves += 1
        if trouves % 50 == 0:
            for s in modif:
                ecrire(docs[s])
    for s in modif:
        ecrire(docs[s])
    journal(f'Historique : {faits} jours essayés, {trouves} rapports lus ; '
            + ', '.join(f'{s}-{(s + 1) % 100:02d} : {sum(1 for x in docs[s]["jours"].values() if x.get("historique"))} jours'
                        for s in sorted(docs)))
    return trouves


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--minutes', type=float, default=12)
    a.add_argument('--depuis', default=DEPUIS.isoformat())
    a.add_argument('--echantillon', default='')
    o = a.parse_args(argv)
    collecter(o.minutes, depuis=dt.date.fromisoformat(o.depuis), echantillon=o.echantillon)
    return 0


if __name__ == '__main__':
    sys.exit(main())
