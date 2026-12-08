#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/sonde_compositions.py — paquet 750 (07/12/2026, Lucas : « fais les 3 sondes »).

But : savoir AVANT un match quels joueurs seront là (l'étude 749 montre que l'enjeu joue sur la présence des joueurs,
pas sur leurs minutes). Trois sources sondées ; rien n'est écrit dans le dépôt : un échantillon en artefact.

  (a) Le rapport de blessures publié avant chaque journée sur euroleaguebasketball.net (texte des clubs : absent,
      incertain, disponible). On cherche les pages de la saison en cours, on en garde le texte et on relie les noms
      aux joueurs de nos feuilles (basket/brut/E<saison>.json.gz).
  (b) L'API officielle (sans clé) : calendrier de la saison, effectifs des clubs, en-tête et feuille d'un match à
      venir et du dernier match joué — y a-t-il une composition ou un cinq de départ avant le coup d'envoi ?
  (c) BasketAPI (RapidAPI, plan gratuit : 50 requêtes par jour ; cette sonde en utilise au plus 14) : matchs
      EuroLeague / EuroCup des prochains jours, puis composition et absents d'un match à venir et d'un match joué.

Aucune cote. Usage : python basket/sonde_compositions.py --echantillon DOSSIER
"""
import argparse
import datetime as dt
import glob
import gzip
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import collecte as CO  # noqa: E402

UA = {'User-Agent': 'Mozilla/5.0 (GameSetAlgo sonde basket ; lecture seule)', 'Accept': 'text/html,application/json,*/*'}
HOTE_BASKET = 'basketapi1.p.rapidapi.com'
BUDGET_RAPID = 14
# 759 : le 08/12, « matchs du jour » a répondu 204 (vide) pour 5 jours de suite, même un dimanche plein → on passe aussi
# par les compétitions elles-mêmes (identifiants de tournoi BasketAPI ; le nom renvoyé est vérifié par europeen()).
TOURNOIS = {'EuroLeague': 138, 'EuroCup': 141}
STATUTS = ('ruled out', 'is out', 'are out', 'out for', 'out due', 'out with', 'will not play', 'questionable', 'doubtful',
           'game-time decision', 'available', 'returned', 'registered', 'not fit')


def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z ]+', ' ', s).split()


def get(url, headers=None, pause=0.6):
    time.sleep(pause)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers or UA), timeout=40) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception as e:  # noqa: BLE001
        return type(e).__name__, ''


def texte_de_page(h):
    """Le texte lisible d'une page : paragraphes et titres, sans balises (et le JSON Next.js s'il est là)."""
    h = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', h)
    blocs = re.findall(r'(?is)<(h[1-4]|p|li)[^>]*>(.*?)</\1>', h)
    out = []
    for _, b in blocs:
        t = html.unescape(re.sub(r'(?s)<[^>]+>', ' ', b))
        t = re.sub(r'\s+', ' ', t).strip()
        if t:
            out.append(t)
    return out


# ------------------------------------------------------------------------------------------------- (a)
def joueurs_saison(saison):
    """{équipe: {nom: id}} des joueurs vus dans nos feuilles de la saison (basket/brut/E<saison>.json.gz)."""
    out = {}
    f = os.path.join(ICI, 'brut', f'E{saison}.json.gz')
    if not os.path.exists(f):
        return out
    with gzip.open(f, 'rt', encoding='utf-8') as h:
        d = json.load(h)
    for fe in (d.get('feuilles') or {}).values():
        for eq in fe.get('Stats') or []:
            for p in eq.get('PlayersStats') or []:
                if p.get('Player'):
                    out.setdefault(eq.get('Team'), {})[p['Player']] = str(p.get('Player_ID') or '').strip()
    return out


def relier(phrase, joueurs):
    """Les joueurs de nos feuilles cités dans une phrase (« NOM, PRÉNOM » de la feuille ; « Prénom Nom » dans le texte)."""
    mots = set(norm(phrase))
    trouves = []
    for eq, J in joueurs.items():
        for nom, pid in J.items():
            parts = nom.split(',')
            nomf = norm(parts[0])
            pren = norm(parts[1]) if len(parts) > 1 else []
            if nomf and all(w in mots for w in nomf) and (not pren or pren[0] in mots):
                trouves.append({'equipe_feuilles': eq, 'joueur': nom, 'id': pid})
    return trouves


def statut_de(phrase):
    p = phrase.lower()
    if any(k in p for k in ('ruled out', 'is out', 'are out', 'out for', 'out due', 'out with', 'will not play', 'not fit',
                            'out indefinitely', 'sidelined')):
        return 'absent'
    if any(k in p for k in ('questionable', 'doubtful', 'game-time decision', 'gtd')):
        return 'incertain'
    if any(k in p for k in ('available', 'returned', 'is back', 'expected to return')):
        return 'disponible'
    return None


def sonde_blessures(saison, journal):
    s2 = f'el{str(saison)[2:]}{str(saison + 1)[2:]}'
    trouvees = []
    for liste in ('https://www.euroleaguebasketball.net/en/euroleague/news/', 'https://www.euroleaguebasketball.net/euroleague/news/'):
        code, h = get(liste)
        liens = sorted(set(re.findall(r'(/(?:en/)?euroleague/news/[a-z0-9-]*injur[a-z0-9-]*)', h or '')))
        journal.append(f'(a) liste des actualités {liste} → {code}, {len(liens)} liens « injury »')
        trouvees += liens
    # pages devinées autour de la journée en cours (10 matchs par journée en saison régulière)
    J = joueurs_saison(saison)
    try:
        with gzip.open(os.path.join(ICI, 'brut', f'E{saison}.json.gz'), 'rt', encoding='utf-8') as h:
            nj = len(json.load(h).get('resultats') or [])
        jour = max(1, nj // 10)
    except (OSError, ValueError):
        jour = 1
    for r in range(max(1, jour - 2), jour + 3):
        for slug in (f'injury-report-round-{r}-{s2}', f'injury-report-{s2}-round-{r}'):
            trouvees.append(f'/euroleague/news/{slug}')
    pages = []
    vus = set()
    for chemin in trouvees:
        if chemin in vus or len(pages) >= 3:
            continue
        vus.add(chemin)
        url = 'https://www.euroleaguebasketball.net' + chemin
        code, h = get(url)
        if code != 200 or not h:
            continue
        T = texte_de_page(h)
        lignes = []
        for t in T:
            st = statut_de(t)
            if st:
                lignes.append({'texte': t[:300], 'statut': st, 'joueurs': relier(t, J)})
        pages.append({'url': url, 'paragraphes': len(T), 'titre': T[0][:200] if T else None, 'lignes': lignes[:80]})
        journal.append(f'(a) {url} → {len(T)} paragraphes, {len(lignes)} phrases avec un statut, '
                       f'{sum(1 for l in lignes if l["joueurs"])} reliées à nos joueurs')
    if not pages:
        journal.append('(a) aucune page de rapport de blessures lisible')
    return {'saison': saison, 'pages': pages, 'liens_listes': trouvees[:40]}


# ------------------------------------------------------------------------------------------------- (b)
def sonde_api(saison, journal):
    out = {}
    s = f'E{saison}'
    code, x = get(f'https://api-live.euroleague.net/v1/schedules?seasonCode={s}')
    journal.append(f'(b) calendrier v1 → {code}, {len(x or "")} caractères')
    out['calendrier_debut'] = (x or '')[:1500]
    prochain = dernier = None
    for g in re.findall(r'(?s)<item>(.*?)</item>', x or ''):
        champs = dict(re.findall(r'<(\w+)>([^<]*)</\1>', g))
        num = CO.numero({'gamecode': champs.get('gamecode') or champs.get('game')})
        if champs.get('played', '').lower() == 'true':
            dernier = num or dernier
        elif prochain is None and num:
            prochain = num
    out['prochain'], out['dernier'] = prochain, dernier
    code, x = get(f'https://api-live.euroleague.net/v1/teams?seasonCode={s}')
    joueurs = re.findall(r'<player[ >]', x or '')
    journal.append(f'(b) équipes v1 → {code}, {len(joueurs)} balises joueur')
    out['equipes_debut'] = (x or '')[:2500]
    code, x = get(f'https://api-live.euroleague.net/v2/competitions/E/seasons/{s}/clubs')
    journal.append(f'(b) clubs v2 → {code}')
    club = None
    try:
        j = json.loads(x)
        L = j.get('data') if isinstance(j, dict) else j
        club = (L or [{}])[0].get('code') or (L or [{}])[0].get('club', {}).get('code')
        out['clubs_forme'] = CO.forme(j)
    except (ValueError, AttributeError, TypeError):
        pass
    if club:
        code, x = get(f'https://api-live.euroleague.net/v2/competitions/E/seasons/{s}/clubs/{club}/people')
        journal.append(f'(b) effectif v2 de {club} → {code}')
        try:
            out['effectif_forme'] = CO.forme(json.loads(x))
        except ValueError:
            out['effectif_debut'] = (x or '')[:1500]
    for nom, num in (('prochain', prochain), ('dernier', dernier)):
        if not num:
            continue
        for ep in ('Header', 'Boxscore', 'PlayByPlay'):
            code, x = get(f'https://live.euroleague.net/api/{ep}?gamecode={num}&seasoncode={s}')
            try:
                fo = CO.forme(json.loads(x)) if x else None
            except ValueError:
                fo = (x or '')[:300]
            out[f'{nom}_{ep}'] = {'code': code, 'forme': fo}
            journal.append(f'(b) {ep} du match {nom} ({num}) → {code}, {len(x or "")} caractères')
    return out


# ------------------------------------------------------------------------------------------------- (c)
class Rapid:
    def __init__(self, cle):
        self.cle, self.n = cle, 0

    def get(self, chemin):
        if self.n >= BUDGET_RAPID:
            return 'budget', None
        self.n += 1
        code, x = get(f'https://{HOTE_BASKET}{chemin}', {'X-RapidAPI-Key': self.cle, 'X-RapidAPI-Host': HOTE_BASKET,
                                                          'Accept': 'application/json'}, pause=1.2)
        try:
            return code, json.loads(x) if x else None
        except ValueError:
            return code, None


def europeen(ev):
    t = ev.get('tournament') or {}
    n = ' '.join(str(x) for x in (t.get('name'), (t.get('uniqueTournament') or {}).get('name'),
                                  (t.get('category') or {}).get('name'))).lower()
    return 'euroleague' in n or 'eurocup' in n or 'euro cup' in n


def sonde_rapid(journal):
    cle = os.environ.get('RAPIDAPI_KEY', '')
    if not cle:
        journal.append('(c) pas de clé RAPIDAPI_KEY : sonde BasketAPI sautée')
        return {}
    R = Rapid(cle)
    out = {'matchs': []}
    auj = dt.datetime.now(dt.timezone.utc).date()
    a_venir = joue = None
    vides = 0
    for k in (0, 1, 2, 3, -1):                       # 751 : jusqu'à 3 jours devant (journée du 10/12)
        if vides >= 2:                               # 759 : deux jours vides de suite → ce chemin ne répond pas, on n'insiste pas
            journal.append('(c) « matchs du jour » vide deux fois : on passe par les compétitions')
            break
        d = auj + dt.timedelta(days=k)
        code, j = R.get(f'/api/basketball/matches/{d.day}/{d.month}/{d.year}')
        evs = (j or {}).get('events') or []
        vides = vides + 1 if not evs else 0
        eu = [e for e in evs if europeen(e)]
        journal.append(f'(c) matchs du {d} → {code}, {len(evs)} matchs, {len(eu)} EuroLeague/EuroCup')
        if k == 0 and j is not None:
            out['forme_jour'] = CO.forme(j)
        for e in eu:
            st = (e.get('status') or {}).get('type')
            out['matchs'].append({'id': e.get('id'), 'tournoi': (e.get('tournament') or {}).get('name'), 'statut': st,
                                  'dom': (e.get('homeTeam') or {}).get('name'), 'ext': (e.get('awayTeam') or {}).get('name'),
                                  'debut': e.get('startTimestamp')})
            if st == 'notstarted' and a_venir is None:
                a_venir = e.get('id')
            if st == 'finished' and joue is None:
                joue = e.get('id')
        if a_venir and joue:
            break
    if not (a_venir and joue):                       # 759 : par les compétitions (saisons → prochains et derniers matchs)
        out['competitions'] = {}
        for nom_t, tid in TOURNOIS.items():
            if a_venir and joue:
                break
            code, j = R.get(f'/api/basketball/tournament/{tid}/seasons')
            saisons = (j or {}).get('seasons') or []
            c_ = out['competitions'][nom_t] = {'saisons_code': code, 'saisons': [{'id': x.get('id'), 'annee': x.get('year'), 'nom': x.get('name')}
                                                                                   for x in saisons[:3]]}
            journal.append(f'(c) saisons {nom_t} ({tid}) → {code}, {len(saisons)} saisons'
                           + (f" ; la plus récente : {saisons[0].get('name') or saisons[0].get('year')}" if saisons else ''))
            if not saisons:
                continue
            sid = saisons[0].get('id')
            for sens in ('next', 'last'):
                if (sens == 'next' and a_venir) or (sens == 'last' and joue):
                    continue
                code, j = R.get(f'/api/basketball/tournament/{tid}/season/{sid}/matches/{sens}/0')
                evs = (j or {}).get('events') or []
                eu = [e for e in evs if europeen(e)]
                c_[sens] = {'code': code, 'matchs': len(evs), 'europeens': len(eu)}
                journal.append(f'(c) {nom_t} matchs {"à venir" if sens == "next" else "joués"} → {code}, {len(evs)} matchs, '
                               f'{len(eu)} reconnus EuroLeague/EuroCup')
                L = eu if sens == 'next' else list(reversed(eu))
                for e in L[:6]:
                    st = (e.get('status') or {}).get('type')
                    out['matchs'].append({'id': e.get('id'), 'tournoi': (e.get('tournament') or {}).get('name'), 'statut': st,
                                          'dom': (e.get('homeTeam') or {}).get('name'), 'ext': (e.get('awayTeam') or {}).get('name'),
                                          'debut': e.get('startTimestamp')})
                    if st == 'notstarted' and a_venir is None:
                        a_venir = e.get('id')
                    if st == 'finished' and joue is None:
                        joue = e.get('id')
    for nom, mid in (('a_venir', a_venir), ('joue', joue)):
        if not mid:
            continue
        for ep in ('lineups', ''):
            chemin = f'/api/basketball/match/{mid}' + (f'/{ep}' if ep else '')
            code, j = R.get(chemin)
            cle_ = f'{nom}_{ep or "detail"}'
            out[cle_] = {'code': code, 'forme': CO.forme(j) if j is not None else None}
            if ep == 'lineups' and isinstance(j, dict):
                for cote in ('home', 'away'):
                    x = j.get(cote) or {}
                    out[cle_][cote] = {'joueurs': len(x.get('players') or []),
                                       'absents': [{'nom': (p.get('player') or {}).get('name'), 'raison': p.get('reason'),
                                                    'type': p.get('type')} for p in (x.get('missingPlayers') or [])],
                                       'titulaires': sum(1 for p in (x.get('players') or []) if not p.get('substitute'))}
                out[cle_]['confirmee'] = j.get('confirmed')
            journal.append(f'(c) {chemin} → {code}' + (f" · compositions : {out[cle_].get('home', {}).get('joueurs', 0)} + "
                                                          f"{out[cle_].get('away', {}).get('joueurs', 0)} joueurs, absents "
                                                          f"{len(out[cle_].get('home', {}).get('absents', [])) + len(out[cle_].get('away', {}).get('absents', []))}, "
                                                          f"confirmée {out[cle_].get('confirmee')}" if ep == 'lineups' and code == 200 else ''))
    out['requetes'] = R.n
    journal.append(f'(c) {R.n} requêtes BasketAPI utilisées sur {BUDGET_RAPID} au plus (plan : 50 par jour)')
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--echantillon', default='/tmp/sonde_compositions')
    a = ap.parse_args(argv[1:])
    os.makedirs(a.echantillon, exist_ok=True)
    saison = CO.saison_en_cours()
    journal = []
    res = {}
    for cle, f in (('a_blessures', lambda: sonde_blessures(saison, journal)), ('b_api_officielle', lambda: sonde_api(saison, journal)),
                   ('c_basketapi', lambda: sonde_rapid(journal))):
        try:
            res[cle] = f()
        except Exception as e:  # noqa: BLE001 — une sonde ne casse jamais les autres
            journal.append(f'{cle} : erreur {type(e).__name__} {e}')
    with open(os.path.join(a.echantillon, 'sonde_compositions.json'), 'w', encoding='utf-8') as f:
        json.dump({'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'journal': journal, **res},
                  f, ensure_ascii=False, indent=1, default=str)
    with open(os.path.join(a.echantillon, 'journal.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(journal) + '\n')
    print('\n'.join(journal))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
