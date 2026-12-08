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

Paquet 796 (08/12/2026, Lucas : « répare le lecteur ») — l'étude 795 a montré que le lecteur ne lisait plus rien depuis
mai 2023 : le texte extrait du PDF sort depuis « un mot par ligne » au lieu d'une ligne par joueur.
  - deux lecteurs, choisis d'après la forme du texte : l'ancien (par lignes, inchangé sauf le pied de page « Page 1 of
    3 » qui se collait à une raison) et un lecteur MOT À MOT (logique du lecteur de l'étude 795, reprise ici : ce
    fichier ne dépend pas de l'étude) ; contrôle : sur les 399 rapports de l'ancienne forme remis un mot par ligne,
    le lecteur mot à mot redonne 35 582 des 35 589 lignes de l'ancien (les 7 autres : un trait d'union recollé) ;
  - le texte brut est gardé pour CHAQUE rapport enregistré, instantanés du jour compris (ils ne l'avaient pas) ; un
    instantané ancien sans texte est redemandé une fois par son nom ;
  - relire() : relit, sans réseau, tous les rapports dont le texte est conservé. Faite d'elle-même au début d'une
    collecte tant qu'un fichier date d'un lecteur plus ancien (champ « lecteur »), ou à la demande : « --relire ».
Une ligne = [date du match MM/JJ/AAAA, heure (New York), rencontre, équipe, joueur « Prénom Nom », statut (Out,
Doubtful, Questionable, Probable, Available), raison (Injury/Illness - …, G League - …, Rest, Personal Reasons…)].

Usage : python basket/nba/blessures_nba.py [--minutes 12] [--depuis 2021-10-19] [--echantillon DOSSIER] [--relire]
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
import unicodedata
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
# nom du rapport → code ESPN (celui des feuilles de match, basket/nba/brut)
CODES_EQUIPES = {'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN', 'Charlotte Hornets': 'CHA',
                 'Chicago Bulls': 'CHI', 'Cleveland Cavaliers': 'CLE', 'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN',
                 'Detroit Pistons': 'DET', 'Golden State Warriors': 'GS', 'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND',
                 'LA Clippers': 'LAC', 'Los Angeles Clippers': 'LAC', 'Los Angeles Lakers': 'LAL', 'Memphis Grizzlies': 'MEM',
                 'Miami Heat': 'MIA', 'Milwaukee Bucks': 'MIL', 'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NO',
                 'New York Knicks': 'NY', 'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL', 'Philadelphia 76ers': 'PHI',
                 'Phoenix Suns': 'PHX', 'Portland Trail Blazers': 'POR', 'Sacramento Kings': 'SAC', 'San Antonio Spurs': 'SA',
                 'Toronto Raptors': 'TOR', 'Utah Jazz': 'UTAH', 'Washington Wizards': 'WSH'}
EQUIPES = tuple(CODES_EQUIPES)
EQUIPES_LONGUES = tuple(sorted(EQUIPES, key=len, reverse=True))
MOTS_EQUIPES = {tuple(k.split()) for k in EQUIPES}
ENTETE = ['Game', 'Date', 'Game', 'Time', 'Matchup', 'Team', 'Player', 'Name', 'Current', 'Status', 'Reason']
SUFFIXES = ('jr.,', 'sr.,', 'ii,', 'iii,', 'iv,', 'v,')
RE_DATE = re.compile(r'^\d{2}/\d{2}/\d{4}$')
RE_HEURE = re.compile(r'^\d{2}:\d{2}$')
RE_RENCONTRE = re.compile(r'^[A-Z]{2,4}@[A-Z]{2,4}$')
LECTEUR = 796              # version du lecteur : un fichier lu par une version plus ancienne est relu (relire)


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


def cle_joueur(nom):
    """Nom de joueur → clé de rapprochement (sans accents, ponctuation, ni Jr./III)."""
    x = unicodedata.normalize('NFKD', str(nom)).encode('ascii', 'ignore').decode().lower()
    x = re.sub(r'[^a-z ]', '', x.replace('-', ' '))
    return ' '.join(m for m in x.split() if m not in ('jr', 'sr', 'ii', 'iii', 'iv', 'v'))


def forme_texte(texte):
    """'lignes' (une ligne par joueur, jusqu'en avril 2023) ou 'mots' (un mot par ligne, depuis mai 2023)."""
    L = [x for x in (texte or '').splitlines() if x.strip()]
    return 'mots' if L and len((texte or '').split()) / len(L) < 2.0 else 'lignes'


def analyser_lignes(texte):
    """Ancienne forme (une ligne par joueur) — le lecteur du paquet 778 (seul le pied de page est corrigé). Les colonnes répétées (date, heure,
    rencontre, équipe) sont reportées d'une ligne à l'autre ; une ligne sans statut prolonge la raison de la précédente."""
    lignes, non = [], []
    date = heure = rencontre = equipe = None
    pied = False
    for brut in (texte or '').splitlines():
        x = ' '.join(brut.split())
        if pied and x.isdigit():                    # 796 : « Page 1 of » puis « 3 » à la ligne : le pied de page, pas une raison
            pied = False
            continue
        pied = False
        m = re.match(r'^(.*?)\s*\bPage \d+ of( \d+)?$', x)
        if m:                                       # (le 778 collait « Page 1 of 3 » à la raison de la dernière ligne de la page)
            pied, x = not m.group(2), m.group(1)
        if not x or x.startswith('Injury Report:') or x.startswith('Game Date'):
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
        for e in EQUIPES_LONGUES:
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


def mots_du_texte(texte):
    """Les mots du texte, dans l'ordre. Un mot coupé par l'extraction du PDF est recollé : après un trait d'union
    (« Two- » puis « Way », « Finney- » puis « Smith, ») et autour d'une lettre accentuée isolée (« L », « ó », « pez, »)."""
    out, coller = [], False
    for t in (texte or '').split():
        accent = len(t) == 1 and t.isalpha() and ord(t) > 127
        if out and t not in STATUTS and (coller or accent or (len(out[-1]) > 1 and out[-1].endswith('-'))):
            out[-1] += t
        else:
            out.append(t)
        coller = accent
    return out


def analyser_mots(texte, connus=()):
    """Nouvelle forme (un mot par ligne) : lecture MOT À MOT (logique du lecteur de l'étude 795, qui lit aussi
    l'ancienne forme). Un joueur = « Nom, Prénom Statut » ; la raison va jusqu'au nom suivant. `connus` : clés de noms
    (cle_joueur) des feuilles ESPN, pour couper juste entre la fin d'une raison et un nom de famille en plusieurs mots."""
    tok = mots_du_texte(texte)
    n = len(tok)
    date = heure = rencontre = equipe = None
    blocs, non = [], []                                         # blocs : [date, heure, rencontre, équipe, [mots]]
    i = 0
    while i < n:
        t = tok[i]
        if t == 'Injury' and tok[i + 1:i + 2] == ['Report:']:
            i += 2                                              # puis date et heure du rapport (« 12/04/25 05:30 PM »)
            if i < n and re.match(r'^\d{2}/\d{2}/\d{2}$', tok[i]):
                i += 1
            if i < n and RE_HEURE.match(tok[i]):
                i += 1
            if i < n and tok[i].upper() in ('AM', 'PM'):
                i += 1
            continue
        if t == 'Page' and tok[i + 1:i + 2] and tok[i + 1].isdigit() and tok[i + 2:i + 3] == ['of']:
            i += 4 if tok[i + 3:i + 4] and tok[i + 3].isdigit() else 3
            continue
        if t == 'Game' and tok[i:i + len(ENTETE)] == ENTETE:
            i += len(ENTETE)
            continue
        if RE_DATE.match(t):
            date, equipe = t, None
            i += 1
            continue
        if RE_HEURE.match(t) and tok[i + 1:i + 2] == ['(ET)']:
            heure, equipe = t, None
            i += 2
            continue
        if RE_RENCONTRE.match(t):
            rencontre, equipe = t, None
            i += 1
            continue
        nom = next((' '.join(tok[i:i + L]) for L in (3, 2) if tuple(tok[i:i + L]) in MOTS_EQUIPES), None)
        if nom:
            equipe = nom
            blocs.append([date, heure, rencontre, equipe, []])
            i += len(nom.split())
            continue
        if tok[i:i + 3] == ['NOT', 'YET', 'SUBMITTED']:
            non.append([date, heure, rencontre, equipe])
            i += 3
            continue
        if blocs and equipe:
            blocs[-1][4].append(t)
        i += 1
    lignes = []
    for d8, h, r, eq, mots in blocs:
        pos = []                                                # (début du nom, virgule, statut)
        for j, t in enumerate(mots):
            if t not in STATUTS:
                continue
            # la virgule du « Nom, Prénom » : 1 mot de prénom, sinon 2, sinon 3 ; jamais juste avant le statut
            v = next((c for c in (j - 2, j - 3, j - 4) if c >= 0 and mots[c].endswith(',') and len(mots[c]) > 1), None)
            limite = pos[-1][2] + 1 if pos else 0
            if v is None or v < limite:
                continue
            d = v
            if mots[v].lower() in SUFFIXES and v > limite:
                d = v - 1
            prenom = ' '.join(mots[v + 1:j])
            if not pos:
                d = 0 if v <= 3 else d                          # première ligne du bloc : tout ce qui précède est le nom
            else:
                for k in (1, 2):                                # nom de famille en plusieurs mots (« Del Toro, »)
                    if d - k < limite:
                        break
                    if cle_joueur(prenom + ' ' + ' '.join(mots[d - k:v + 1])) in connus \
                            and cle_joueur(prenom + ' ' + ' '.join(mots[d:v + 1])) not in connus:
                        d -= k
                        break
            pos.append((d, v, j))
        for k, (d, v, j) in enumerate(pos):
            fin = pos[k + 1][0] if k + 1 < len(pos) else len(mots)
            famille = ' '.join(mots[d:v + 1]).rstrip(',')
            lignes.append([d8, h, r, eq, f"{' '.join(mots[v + 1:j])} {famille}".strip(), mots[j], ' '.join(mots[j + 1:fin])])
    return {'lignes': lignes, 'non_transmis': non}


def analyser(texte, connus=()):
    """Texte du rapport (l'une ou l'autre forme) → {'lignes': [[date, heure, rencontre, équipe, joueur, statut,
    raison]], 'non_transmis': [[date, heure, rencontre, équipe]]}. Si le lecteur de la forme reconnue ne lit aucune
    ligne, l'autre est essayé."""
    ordre = (analyser_mots, analyser_lignes) if forme_texte(texte) == 'mots' else (analyser_lignes, analyser_mots)
    a = ordre[0](texte, connus) if ordre[0] is analyser_mots else ordre[0](texte)
    if not a['lignes']:
        b = ordre[1](texte, connus) if ordre[1] is analyser_mots else ordre[1](texte)
        if b['lignes']:
            return b
    return a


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
        return {'saison': saison, 'jours': {}, 'introuvables': [], 'lecteur': LECTEUR}


def ecrire(doc):
    os.makedirs(DOSSIER, exist_ok=True)
    tmp = chemin(doc['saison']) + '.tmp'
    with gzip.GzipFile(tmp, 'wb', compresslevel=9, mtime=0) as f:
        f.write(json.dumps(doc, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8'))
    os.replace(tmp, chemin(doc['saison']))


def lire_brut(depuis=DEPUIS):
    """Une seule lecture des feuilles déjà collectées (basket/nba/brut) → (jours de match à New York depuis `depuis`,
    clés de noms des joueurs des saisons 2021-22 et suivantes : feuille, absents et blessés)."""
    jours, connus = set(), set()
    for f in glob.glob(os.path.join(BRUT, 'NBA*.json.gz')):
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                d = json.load(h)
        except (OSError, ValueError):
            continue
        recent = str(d.get('saison') or os.path.basename(f)[3:7]) >= str(DEPUIS.year)
        for m in (d.get('matchs') or {}).values():
            if recent:
                for k in ('joueurs', 'absents', 'blesses'):
                    for L in (m.get(k) or {}).values():
                        connus.update(cle_joueur(x[1]) for x in L if len(x) > 1)
            try:
                t = dt.datetime.fromisoformat(str(m.get('date')).replace('Z', '+00:00'))
            except ValueError:
                continue
            j = new_york(t).date()
            if j >= depuis:
                jours.add(j)
    connus.discard('')
    return sorted(jours), connus


def jours_de_match(depuis):
    """Les jours (heure de New York) où des matchs ont été joués, d'après les feuilles déjà collectées."""
    return lire_brut(depuis)[0]


def bilan(doc):
    """Compte d'un fichier de saison : jours avec rapport, sans texte brut, sans aucune ligne lue, lignes lues."""
    q = {'jours': 0, 'rapports': 0, 'sans_texte': 0, 'sans_ligne': 0, 'lignes': 0}
    for v in (doc.get('jours') or {}).values():
        q['jours'] += 1
        for r in [v.get('historique')] + list((v.get('instantanes') or {}).values()):
            if not isinstance(r, dict):
                continue
            q['rapports'] += 1
            q['sans_texte'] += not r.get('texte')
            q['sans_ligne'] += not r.get('lignes')
            q['lignes'] += len(r.get('lignes') or [])
    return q


def relire_doc(doc, connus=()):
    """Relit, avec le lecteur actuel, tous les rapports du fichier dont le texte brut est conservé (historique et
    instantanés). Un rapport sans texte garde ce qu'il avait. → True si quelque chose a changé."""
    change = False
    for v in (doc.get('jours') or {}).values():
        for r in [v.get('historique')] + list((v.get('instantanes') or {}).values()):
            if not isinstance(r, dict) or not r.get('texte'):
                continue
            a = analyser(r['texte'], connus)
            if r.get('lignes') != a['lignes'] or r.get('non_transmis') != a['non_transmis']:
                r['lignes'], r['non_transmis'] = a['lignes'], a['non_transmis']
                change = True
    if doc.get('lecteur') != LECTEUR:
        doc['lecteur'] = LECTEUR
        change = True
    return change


def relire(journal=print, connus=None, force=False, docs=None):
    """REPRISE (paquet 796) : relit tous les fichiers de basket/nba/blessures lus par une version plus ancienne du
    lecteur (ou tous avec force=True) à partir du texte brut conservé, sans réseau, et les réécrit. Appelée au début
    de chaque collecte (ne fait plus rien une fois les fichiers à jour) et par « --relire ». → {saison: (avant, après)}."""
    out = {}
    for f in sorted(glob.glob(os.path.join(DOSSIER, 'NBA????_blessures.json.gz'))):
        s = int(os.path.basename(f)[3:7])
        doc = docs[s] if docs is not None and s in docs else lire(s)
        if docs is not None:
            docs[s] = doc
        if doc.get('lecteur') == LECTEUR and not force:
            continue
        if connus is None:
            connus = lire_brut()[1]
        avant = bilan(doc)
        if relire_doc(doc, connus):
            ecrire(doc)
        apres = bilan(doc)
        out[s] = (avant, apres)
        journal(f'Relecture {s}-{(s + 1) % 100:02d} : {avant["lignes"]} → {apres["lignes"]} lignes '
                f'({apres["rapports"]} rapports, {apres["sans_texte"]} sans texte brut, {apres["sans_ligne"]} sans aucune ligne).')
    return out


# ------------------------------------------------------------------------------------------------- collecte
def lire_pdf(n, get, journal):
    """Télécharge et extrait un rapport → (statut, texte ou None)."""
    st, pdf = get(BASE_PDF + n, binaire=True)
    if st != 200 or not pdf:
        return st, None
    try:
        return st, texte_pdf(pdf)
    except Exception as e:  # noqa: BLE001 — un PDF illisible ne bloque rien
        journal(f'Rapport {n} illisible : {type(e).__name__}')
        return st, None


def rattraper_instantanes(doc, connus, get, journal, plafond=12):
    """796 : les instantanés enregistrés SANS texte brut (avant ce paquet) sont redemandés par leur nom, une seule fois.
    → nombre d'instantanés rattrapés."""
    n_ok = n = 0
    for v in (doc.get('jours') or {}).values():
        for nom, r in (v.get('instantanes') or {}).items():
            if not isinstance(r, dict) or r.get('texte') or r.get('texte_introuvable') or n >= plafond:
                continue
            n += 1
            st, txt = lire_pdf(nom, get, journal)
            if txt:
                a = analyser(txt, connus)
                r.update(lignes=a['lignes'], non_transmis=a['non_transmis'], texte=txt)
                n_ok += 1
            elif st in (403, 404):
                r['texte_introuvable'] = 1
    if n:
        journal(f'Instantanés sans texte brut : {n} redemandés, {n_ok} rattrapés.')
    return n_ok, n


def collecter(minutes=12, maintenant=None, get=http, journal=print, depuis=DEPUIS, echantillon=''):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    ny = new_york(maintenant)
    fin = time.time() + 60 * minutes
    docs, modif = {}, set()
    doc_de = lambda d: docs.get(saison_de(d)) or docs.setdefault(saison_de(d), lire(saison_de(d)))
    jours_match, connus = lire_brut(depuis)
    # (0) 796 : les fichiers lus par un ancien lecteur sont relus à partir du texte brut conservé (sans réseau)
    relire(journal, connus, docs=docs)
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
        _, txt = lire_pdf(n, get, journal)
        if txt is not None:
            a = analyser(txt, connus)
            doc = doc_de(ny.date())
            jour = doc['jours'].setdefault(ny.date().isoformat(), {})
            # le texte brut est TOUJOURS gardé : le lecteur peut être corrigé et tout relu (relire)
            jour.setdefault('instantanes', {})[n] = {'lignes': a['lignes'], 'non_transmis': a['non_transmis'], 'texte': txt}
            jour['dernier'] = n
            modif.add(saison_de(ny.date()))
            journal(f'Aujourd\'hui ({ny.date()}) : {n}, {len(a["lignes"])} joueurs annoncés '
                    f'({sum(1 for x in a["lignes"] if x[5] == "Out")} Out), {len(a["non_transmis"])} équipes pas encore transmises.')
            if not a['lignes'] and len(txt.split()) > 80:
                journal(f'ATTENTION lecteur : {n} a {len(txt.split())} mots et aucune ligne lue — forme du texte à revoir.')
            if echantillon:
                os.makedirs(echantillon, exist_ok=True)
                with open(os.path.join(echantillon, 'rapport_blessures_extrait.txt'), 'w', encoding='utf-8') as f:
                    f.write('\n'.join(txt.splitlines()[:300]))
    else:
        journal(f'Aujourd\'hui ({ny.date()}) : aucun rapport trouvé (page {st}).')
    if rattraper_instantanes(doc_de(ny.date()), connus, get, journal)[1]:
        modif.add(saison_de(ny.date()))
    # (2) l'historique, du plus ancien au plus récent
    faits = trouves = 0
    for j in jours_match:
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
        a = analyser(txt, connus)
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
            + ', '.join(f'{s}-{(s + 1) % 100:02d} : {sum(1 for x in docs[s]["jours"].values() if x.get("historique"))} jours, '
                        f'{bilan(docs[s])["lignes"]} lignes' for s in sorted(docs)))
    return trouves


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--minutes', type=float, default=12)
    a.add_argument('--depuis', default=DEPUIS.isoformat())
    a.add_argument('--echantillon', default='')
    a.add_argument('--relire', action='store_true', help='sans réseau : relit tout le texte brut conservé, puis s\'arrête')
    o = a.parse_args(argv)
    if o.relire:
        relire(force=True)
        return 0
    collecter(o.minutes, depuis=dt.date.fromisoformat(o.depuis), echantillon=o.echantillon)
    return 0


if __name__ == '__main__':
    sys.exit(main())
