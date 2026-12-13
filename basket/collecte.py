#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/collecte.py — paquet 739 (07/12/2026, Lucas : « lancer quelque chose sur le basket » ; décidé : EuroLeague +
EuroCup, sur gamesetalgo.com, étude privée d'abord, décision de lancement au point du 28/02/2027).

ÉTAPE 1 : les données, rien d'autre. Aucun modèle, aucun %, rien de public, aucune cote.

Sources publiques de l'EuroLeague (sans clé) :
  - résultats d'une saison : https://api-live.euroleague.net/v1/results?seasonCode=E2024 (XML, un <game> par match) ;
  - feuille de match       : https://live.euroleague.net/api/Boxscore?gamecode=N&seasoncode=E2024 (JSON).
Codes de saison : E = EuroLeague, U = EuroCup, suivis de l'année de DÉBUT de saison (E2026 = 2026-27).

Deux modes :
  --sonde   quelques saisons témoins (2000 → en cours, deux compétitions) : ce qui répond, combien de matchs, la forme
            des réponses (clés, premières valeurs). Écrit un échantillon dans --echantillon (artefact du workflow) pour
            écrire ensuite le lecteur sur de vraies réponses. N'écrit rien dans le dépôt.
  (défaut)  collecte reprenable : basket/brut/<saison>.json.gz = {saison, maj, complet, resultats: [...],
            feuilles: {gamecode: réponse brute}}. Une saison terminée (complet) n'est plus jamais redemandée ; la saison
            en cours ne demande que les feuilles manquantes. S'arrête proprement au bout de --minutes et reprend au
            passage suivant. Politesse : une requête toutes les PAUSE secondes, 2 nouvelles tentatives au plus.

Usage : python basket/collecte.py [--sonde] [--echantillon DOSSIER] [--minutes 300] [--de 2007] [--a 2026]
"""
import argparse
import datetime as dt
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

ICI = os.path.dirname(os.path.abspath(__file__))
BRUT = os.path.join(ICI, 'brut')
COMPETITIONS = ('E', 'U')                      # EuroLeague, EuroCup
URL_RESULTATS = 'https://api-live.euroleague.net/v1/results?seasonCode={s}'
URL_FEUILLE = 'https://live.euroleague.net/api/Boxscore?gamecode={g}&seasoncode={s}'
UA = {'User-Agent': 'Mozilla/5.0 (GameSetAlgo collecte basket ; lecture seule)', 'Accept': '*/*'}
PAUSE = 0.35
ESSAIS = 3
MANQUES_MAX = 12                               # boucle de secours : arrêt après 12 numéros de match vides d'affilée
TEMOINS = (2000, 2004, 2007, 2010, 2016, 2022)


def saison_en_cours(aujourd_hui=None):
    d = aujourd_hui or dt.date.today()
    return d.year if d.month >= 8 else d.year - 1


def http(url, essais=ESSAIS, pause=PAUSE):
    """(statut, texte). Statut int (200, 404…) ou nom d'erreur. Jamais d'exception."""
    dernier = None
    for i in range(essais):
        time.sleep(pause * (1 + 2 * i))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.status, r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return e.code, ''
            dernier = e.code
        except Exception as e:  # noqa: BLE001
            dernier = type(e).__name__
    return dernier, ''


def lire_resultats(xml_txt):
    """Le XML des résultats → liste de dicts (balise → texte), tels quels. [] si illisible."""
    try:
        racine = ET.fromstring(xml_txt)
    except ET.ParseError:
        return []
    return [{c.tag: (c.text or '').strip() for c in g} for g in racine.iter('game')]


def numero(g):
    """Le numéro de match (gamecode) d'une ligne de résultats : 'E2024_17' → 17, '17' → 17."""
    v = str(g.get('gamecode') or g.get('gameCode') or g.get('code') or '')
    m = re.search(r'(\d+)\s*$', v)
    return int(m.group(1)) if m else None


def joue(g):
    v = str(g.get('played') or '').lower()
    if v in ('true', '1'):
        return True
    if v in ('false', '0'):
        return False
    return bool(str(g.get('homescore') or '').strip() not in ('', '0') or str(g.get('awayscore') or '').strip() not in ('', '0'))


def feuille_valide(txt):
    """Une feuille de match exploitable : du JSON non vide (dict). Sinon None."""
    if not txt or not txt.strip():
        return None
    try:
        j = json.loads(txt)
    except ValueError:
        return None
    return j if isinstance(j, dict) and j else None


def forme(x, prof=0, n=6):
    """La forme d'une réponse JSON, pour le journal : clés et premières valeurs, sans tout imprimer."""
    if prof > 3:
        return '…'
    if isinstance(x, dict):
        return {k: forme(v, prof + 1, n) for k, v in list(x.items())[:25]}
    if isinstance(x, list):
        return [f'liste de {len(x)}'] + ([forme(x[0], prof + 1, n)] if x else [])
    s = repr(x)
    return s if len(s) <= 40 else s[:37] + '…'


def chemin(saison):
    return os.path.join(BRUT, f'{saison}.json.gz')


def lire_saison(saison):
    try:
        with gzip.open(chemin(saison), 'rt', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {'saison': saison, 'resultats': [], 'feuilles': {}, 'complet': False}


def ecrire_saison(doc):
    os.makedirs(BRUT, exist_ok=True)
    tmp = chemin(doc['saison']) + '.tmp'
    with gzip.open(tmp, 'wt', encoding='utf-8', compresslevel=9) as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, chemin(doc['saison']))


def collecter_saison(saison, en_cours, fin, get=http, journal=print):
    """Complète basket/brut/<saison>.json.gz. Renvoie (nouvelles feuilles, état)."""
    doc = lire_saison(saison)
    if doc.get('complet'):
        return 0, 'déjà complète'
    avant = (json.dumps(doc.get('resultats'), sort_keys=True), doc.get('complet'))   # 762 : rien de neuf → rien de réécrit
    st, txt = get(URL_RESULTATS.format(s=saison))
    R = lire_resultats(txt) if st == 200 else []
    if R:
        doc['resultats'] = R
        codes = sorted({numero(g) for g in R if joue(g) and numero(g) is not None})
        boucle = False
    else:
        codes, boucle = None, True                                  # pas de liste : on avance numéro par numéro
    F, nouvelles, manques, g = doc.setdefault('feuilles', {}), 0, 0, 0
    while True:
        if time.time() > fin:
            doc['maj'] = dt.datetime.utcnow().isoformat(timespec='seconds')
            ecrire_saison(doc)
            return nouvelles, 'temps écoulé (reprise au prochain passage)'
        if boucle:
            g += 1
            if manques >= MANQUES_MAX:
                break
        else:
            if not codes:
                break
            g = codes.pop(0)
        if str(g) in F:
            manques = 0
            continue
        st, txt = get(URL_FEUILLE.format(g=g, s=saison))
        j = feuille_valide(txt) if st == 200 else None
        if j is None:
            manques += 1
            continue
        manques = 0
        F[str(g)] = j
        nouvelles += 1
        if nouvelles % 50 == 0:
            ecrire_saison(doc)                                       # point de reprise
            journal(f'    {saison} : {len(F)} feuilles…')
    attendues = len({numero(x) for x in doc['resultats'] if joue(x)}) if doc['resultats'] else None
    doc['complet'] = (not en_cours) and (attendues is None or len(F) >= attendues) and len(F) > 0
    neuf = nouvelles > 0 or (json.dumps(doc.get('resultats'), sort_keys=True), doc['complet']) != avant
    if neuf:
        doc['maj'] = dt.datetime.utcnow().isoformat(timespec='seconds')
    if (F or doc['resultats']) and neuf:                            # 762 : plusieurs passages par jour, un commit seulement si neuf
        ecrire_saison(doc)
    return nouvelles, (f'{len(F)} feuilles' + (f' / {attendues} matchs joués' if attendues is not None else ' (boucle)')
                       + (' · complète' if doc['complet'] else ''))


def sonde(dossier, get=http, journal=print):
    """Ce qui répond, saison par saison, et la forme des réponses. Échantillon dans dossier (si donné)."""
    courant = saison_en_cours()
    rapport = []
    for c in COMPETITIONS:
        for an in sorted(set(TEMOINS) | {courant - 1, courant}):
            s = f'{c}{an}'
            st, txt = get(URL_RESULTATS.format(s=s))
            R = lire_resultats(txt) if st == 200 else []
            joues = [g for g in R if joue(g)]
            premier = next((numero(g) for g in joues if numero(g) is not None), 1)
            st2, txt2 = get(URL_FEUILLE.format(g=premier, s=s))
            j = feuille_valide(txt2) if st2 == 200 else None
            ligne = {'saison': s, 'resultats_statut': st, 'matchs': len(R), 'joues': len(joues),
                     'feuille_statut': st2, 'feuille_octets': len(txt2), 'feuille_ok': j is not None}
            rapport.append(ligne)
            journal(json.dumps(ligne, ensure_ascii=False))
            if dossier and (R or j):
                os.makedirs(dossier, exist_ok=True)
                with open(os.path.join(dossier, f'{s}_resultats.xml'), 'w', encoding='utf-8') as f:
                    f.write(txt[:400000])
                if j is not None:
                    with open(os.path.join(dossier, f'{s}_feuille_{premier}.json'), 'w', encoding='utf-8') as f:
                        json.dump(j, f, ensure_ascii=False, indent=1)
    exemple_r = next((s for s in rapport if s['joues']), None)
    exemple_f = next((s for s in reversed(rapport) if s['feuille_ok']), None)
    if exemple_r:
        st, txt = get(URL_RESULTATS.format(s=exemple_r['saison']))
        journal('Forme d’une ligne de résultats (' + exemple_r['saison'] + ') : '
                + json.dumps(next((g for g in lire_resultats(txt) if joue(g)), {}), ensure_ascii=False)[:1500])
    if exemple_f:
        st, txt = get(URL_FEUILLE.format(g=1, s=exemple_f['saison']))
        j = feuille_valide(txt)
        if j is not None:
            journal('Forme d’une feuille de match (' + exemple_f['saison'] + ') : '
                    + json.dumps(forme(j), ensure_ascii=False)[:6000])
    return rapport


# ------------------------------------------------------------------------------------------------- 935 : postes
# 13/12/2026 (paquet 935, Lucas : « la défense de l'adversaire par poste, pour l'Europe aussi ») : le poste de chaque
# joueur (Guard, Forward, Center) lu dans les effectifs de la saison en cours, EuroLeague et EuroCup (une requête par
# compétition, une fois par jour au plus) : https://api-live.euroleague.net/v1/teams?seasonCode=E2026 (XML) ; à défaut,
# https://api-live.euroleague.net/v2/competitions/E/seasons/E2026/people (JSON). Lecture tolérante (attributs ou
# éléments « code » et « position »). basket/brut/postes_europe.json = {jour, maj, sources, joueurs: {code normalisé:
# poste}} ; code normalisé : sans « P » ni zéros de tête (« P007200 » → « 7200 »), comme previsions.code_poste.
URL_EQUIPES = 'https://api-live.euroleague.net/v1/teams?seasonCode={s}'
URL_PERSONNES = 'https://api-live.euroleague.net/v2/competitions/{c}/seasons/{s}/people'


def code_poste(x):
    t = str(x or '').strip().upper()
    t = t[1:] if t.startswith('P') else t
    return t.lstrip('0') or t


def postes_xml(txt):
    out = {}
    try:
        racine = ET.fromstring(txt)
    except ET.ParseError:
        return out
    for el in racine.iter():
        A = {k.lower(): v for k, v in el.attrib.items()}
        F = {c.tag.lower(): (c.text or '').strip() for c in el}
        code, pos = A.get('code') or F.get('code'), A.get('position') or F.get('position')
        if code and pos:
            out[code_poste(code)] = pos.strip()
    return out


def postes_json(x, out=None):
    out = {} if out is None else out
    if isinstance(x, dict):
        per = x.get('person') if isinstance(x.get('person'), dict) else x
        code = per.get('code') or x.get('code')
        pos = x.get('positionName') or x.get('position') or per.get('positionName') or per.get('position')
        if code and isinstance(pos, str) and pos.strip():
            out[code_poste(code)] = pos.strip()
        for v in x.values():
            postes_json(v, out)
    elif isinstance(x, list):
        for v in x:
            postes_json(v, out)
    return out


def chemin_postes():
    return os.path.join(BRUT, 'postes_europe.json')


def collecter_postes(get=http, journal=print, aujourd_hui=None):
    jour = (aujourd_hui or dt.date.today()).isoformat()
    try:
        with open(chemin_postes(), encoding='utf-8') as f:
            doc = json.load(f)
    except (OSError, ValueError):
        doc = {'joueurs': {}}
    if doc.get('jour') == jour:
        journal('Postes Europe : déjà faits aujourd\'hui')
        return 0
    an, sources, n = saison_en_cours(aujourd_hui), {}, 0
    for c in COMPETITIONS:
        s = f'{c}{an}'
        st, txt = get(URL_EQUIPES.format(s=s))
        P = postes_xml(txt) if st == 200 else {}
        src = 'v1/teams'
        if not P:
            st, txt = get(URL_PERSONNES.format(c=c, s=s))
            try:
                P = postes_json(json.loads(txt)) if st == 200 and txt else {}
            except ValueError:
                P = {}
            src = 'v2/people'
        sources[c] = {'source': src if P else None, 'joueurs': len(P)}
        doc['joueurs'].update(P)
        n += len(P)
    doc['sources'] = sources
    if n:
        doc.update(jour=jour, maj=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'))
        os.makedirs(BRUT, exist_ok=True)
        with open(chemin_postes(), 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    journal(f'Postes Europe : {sources} · {len(doc["joueurs"])} joueurs connus')
    return n


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('--postes', action='store_true')   # 935
    a.add_argument('--sonde', action='store_true')
    a.add_argument('--echantillon', default='')
    a.add_argument('--minutes', type=float, default=300)
    a.add_argument('--de', type=int, default=2007)
    a.add_argument('--a', type=int, default=None)
    o = a.parse_args(argv)
    if o.postes:
        collecter_postes()
        return 0
    if o.sonde:
        r = sonde(o.echantillon)
        print(f'Sonde : {sum(1 for x in r if x["joues"])} saisons avec des résultats, '
              f'{sum(1 for x in r if x["feuille_ok"])} avec une feuille de match lisible, sur {len(r)} essayées.')
        return 0 if any(x['feuille_ok'] for x in r) else 2
    courant = saison_en_cours()
    fin = time.time() + 60 * o.minutes
    total = 0
    for an in range(o.de, (o.a or courant) + 1):
        for c in COMPETITIONS:
            s = f'{c}{an}'
            n, etat = collecter_saison(s, an == courant, fin)
            total += n
            print(f'{s} : +{n} · {etat}', flush=True)
            if time.time() > fin:
                print(f'Arrêt au bout de {o.minutes:g} min : {total} nouvelles feuilles. Relancer pour continuer.')
                return 0
    print(f'Collecte terminée : {total} nouvelles feuilles.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
