#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
joueurs_tous.py — 863 (11/12/2026, Lucas : « Fais 1-2-3-4 », après l'annonce du passage de TennisExplorer sur Flashscore).

Tous les résultats connus, par joueur et par jour, pour les pages Google (scripts/pages_seo.py) :
  — feuilles TennisApi finies : ATP, WTA, Challenger, WTA 125 et les quelques ITF qui s'y trouvent (archive
    historique/feuilles, remontée vers 2019, et feuilles récentes) ;
  — résultats ITF hommes et femmes (resultats_itf/, resultats_itf_femmes/, depuis juin 2024) ;
  — l'archive Sackmann depuis 2016 (ATP, qualifs et Challengers ; WTA, qualifs, WTA 125 et ITF femmes), quand le workflow
    l'a récupérée : pour la profondeur de l'historique (les feuilles Challenger ne commencent qu'en 2026). Ses dates sont
    le lundi du tournoi. Un match de l'archive déjà connu par une autre source (mêmes joueurs, même niveau, même tournoi,
    à quelques jours près) n'est pas compté deux fois.
Un même match (même identifiant TennisApi) n'est compté qu'une fois. 869 : un match de l'archive est aussi écarté quand
le vainqueur a, dans une autre source, le même tournoi et le même score à quelques jours près (adversaire écrit autrement). Forfaits (walkover) exclus ; abandons notés « ab. ».

Servent à :
  1. une page pour chaque joueur ACTIF (au moins MIN_ACTIF matchs sur les 365 derniers jours), même si l'algo n'a
     jamais analysé un de ses matchs ;
  2. la page « Résultats tennis » : les JOURS_RESULTATS derniers jours connus, ITF compris ;
  3. l'historique complet (tous ses matchs connus) sur chaque page joueur.
Résultats seulement : jamais de pronostic ITF, jamais de cote. Rien n'entre dans le % de l'algo.

866 (11/12/2026, Lucas : « Créer 1-2 ») — l'IDENTITÉ du joueur : pays (feuilles, sinon archive), âge (date de naissance
resserrée d'après l'âge au dixième d'année de chaque match de l'archive), main, taille (archive), classement actuel et
meilleur, note UTR (historique/stats_annee/classements.jsonl.gz) ; les TITRES ET FINALES ; la SALLE comptée à part
(surface « indoor » des feuilles et des résultats ITF ; l'archive ne la donne pas).
"""
import collections
import datetime as dt
import glob
import gzip
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

MIN_ACTIF = 5
JOURS_RESULTATS = 3
NIVEAU = {'ATP': 'A', 'WTA': 'A', 'Challenger': 'C', 'WTA 125': 'C', 'ITF Men': 'I', 'ITF Women': 'I'}
FEMMES = {'WTA', 'WTA 125', 'ITF Women'}
TOURS = {'round of 128': 'R128', 'round of 64': 'R64', 'round of 32': 'R32', 'round of 16': 'R16',
         'quarterfinals': 'QF', 'semifinals': 'SF', 'final': 'F'}
ORDRE_TOUR = {'Q': 0, 'RR': 1, 'R128': 2, 'R64': 3, 'R32': 4, 'R16': 5, 'QF': 6, 'SF': 7, 'F': 8, '': 9}
SURF = {'Hard': 'd', 'Clay': 't', 'Grass': 'g', 'Carpet': 'c'}
PAYS2 = {'AGO': 'AO', 'ALB': 'AL', 'AND': 'AD', 'ARE': 'AE', 'ARG': 'AR', 'ARM': 'AM', 'ATG': 'AG', 'AUS': 'AU', 'AUT': 'AT', 'AZE': 'AZ', 'BDI': 'BI', 'BEL': 'BE', 'BGR': 'BG', 'BHR': 'BH', 'BHS': 'BS', 'BIH': 'BA', 'BLR': 'BY', 'BMU': 'BM', 'BOL': 'BO', 'BRA': 'BR', 'BRB': 'BB', 'BUL': 'BG', 'BWA': 'BW', 'CAN': 'CA', 'CHE': 'CH', 'CHI': 'CL', 'CHL': 'CL', 'CHN': 'CN', 'CIV': 'CI', 'COD': 'CD', 'COL': 'CO', 'CRI': 'CR', 'CRO': 'HR', 'CUB': 'CU', 'CYP': 'CY', 'CZE': 'CZ', 'DEN': 'DK', 'DEU': 'DE', 'DNK': 'DK', 'DOM': 'DO', 'DZA': 'DZ', 'ECU': 'EC', 'EGY': 'EG', 'ESP': 'ES', 'EST': 'EE', 'FIN': 'FI', 'FRA': 'FR', 'GBR': 'GB', 'GEO': 'GE', 'GER': 'DE', 'GHA': 'GH', 'GRC': 'GR', 'GRE': 'GR', 'GTM': 'GT', 'HKG': 'HK', 'HRV': 'HR', 'HUN': 'HU', 'IDN': 'ID', 'INA': 'ID', 'IND': 'IN', 'IRL': 'IE', 'IRN': 'IR', 'ISL': 'IS', 'ISR': 'IL', 'ITA': 'IT', 'JAM': 'JM', 'JOR': 'JO', 'JPN': 'JP', 'KAZ': 'KZ', 'KEN': 'KE', 'KGZ': 'KG', 'KOR': 'KR', 'LAO': 'LA', 'LAT': 'LV', 'LBN': 'LB', 'LIE': 'LI', 'LKA': 'LK', 'LTU': 'LT', 'LUX': 'LU', 'LVA': 'LV', 'MAR': 'MA', 'MCO': 'MC', 'MDA': 'MD', 'MEX': 'MX', 'MKD': 'MK', 'MLT': 'MT', 'MNE': 'ME', 'MNP': 'MP', 'MON': 'MC', 'MOZ': 'MZ', 'MYS': 'MY', 'NCL': 'NC', 'NED': 'NL', 'NGA': 'NG', 'NLD': 'NL', 'NOR': 'NO', 'NPL': 'NP', 'NZL': 'NZ', 'PAK': 'PK', 'PAN': 'PA', 'PAR': 'PY', 'PER': 'PE', 'PHL': 'PH', 'PNG': 'PG', 'POL': 'PL', 'POR': 'PT', 'PRI': 'PR', 'PRT': 'PT', 'PRY': 'PY', 'QAT': 'QA', 'ROU': 'RO', 'RSA': 'ZA', 'RUS': 'RU', 'SAU': 'SA', 'SGP': 'SG', 'SLO': 'SI', 'SLV': 'SV', 'SMR': 'SM', 'SRB': 'RS', 'SUI': 'CH', 'SUR': 'SR', 'SVK': 'SK', 'SVN': 'SI', 'SWE': 'SE', 'THA': 'TH', 'TPE': 'TW', 'TTO': 'TT', 'TUN': 'TN', 'TUR': 'TR', 'TWN': 'TW', 'UKR': 'UA', 'URU': 'UY', 'URY': 'UY', 'USA': 'US', 'UZB': 'UZ', 'VEN': 'VE', 'VNM': 'VN', 'XKX': 'XK', 'ZAF': 'ZA', 'ZWE': 'ZW'}


def drapeau(code):
    """« NED » / « NLD » → 🇳🇱 ; inconnu → ''."""
    a2 = PAYS2.get(str(code or '').upper())
    if not a2:
        return ''
    return ''.join(chr(0x1F1E6 + ord(c) - 65) for c in a2)


def tour_code(t):
    """« Round of 32 » → R32, « Qualification Round 1 » / « Qualifications » → Q, « Quarterfinals » → QF…"""
    s = str(t or '').strip().lower()
    if s.startswith('qualif'):
        return 'Q'
    if 'robin' in s or s.startswith('group'):
        return 'RR'
    return TOURS.get(s, '')


def nom_tournoi(n):
    """« Copenhagen, Denmark » → « Copenhagen » ; « ITF M25 Barueri Men » → « M25 Barueri »."""
    n = str(n or '').split(',')[0].strip()
    if n.upper().startswith('ITF '):
        n = n[4:]
    for fin in (' Men', ' Women'):
        if n.endswith(fin):
            n = n[:-len(fin)]
    return n.strip()


def surface_code(s):
    """d dur, i dur en salle (866), t terre battue, g gazon, c moquette."""
    import profils_saison as PSA
    c = SURF.get(PSA.surface_site(s), '')
    return 'i' if c == 'd' and 'indoor' in str(s or '').lower() else c


class Resultats:
    """hist : {clé du nom: [(jour, niveau A|C|I, tournoi, tour, surface, adversaire, clé adversaire, gagné 0|1, score vu par
    lui)], du plus récent au plus ancien} ; noms : {clé: nom le plus récent} ; femmes : {clé} ; jours : {jour: [résultats]} ;
    debut : premier jour d'une couverture continue."""

    def __init__(self):
        self.hist = collections.defaultdict(list)
        self.noms, self.femmes, self.jours, self.debut = {}, set(), collections.defaultdict(list), None
        self._vus, self._date_nom, self._mois = set(), {}, collections.Counter()
        self.pays, self._date_pays, self.bio, self.cl = {}, {}, {}, {}      # 866 : identité

    def ajouter(self, r):
        import profils_saison as PSA
        cat = r.get('categorie')
        niv = NIVEAU.get(cat)
        if not niv or r.get('vainqueur') not in (1, 2) or not r.get('jour') or r.get('id') in self._vus:
            return
        st = (r.get('statut') or {})
        if (st.get('type') or 'finished') != 'finished' or 'walkover' in str(st.get('texte') or '').lower():
            return
        h, a = (r.get('home') or {}).get('nom'), (r.get('away') or {}).get('nom')
        kh, ka = PSA.cle(h), PSA.cle(a)
        sh, sa = (r.get('score_home') or {}).get('sets') or [], (r.get('score_away') or {}).get('sets') or []
        sets = [(x, y) for x, y in zip(sh, sa) if x is not None and y is not None]
        if not kh or not ka or kh == ka or not sets:
            return
        self._vus.add(r.get('id'))
        jour = str(r['jour'])[:10]
        self._mois[jour[:7]] += 1
        ab = '' if str(st.get('texte') or 'Ended').lower() in ('ended', 'finished', '') else ' ab.'
        tn, tr, su = nom_tournoi(r.get('tournoi')), tour_code(r.get('tour')), surface_code(r.get('surface'))
        g = r['vainqueur']
        for moi, km, adv, ka_, gagne, x in ((h, kh, a, ka, g == 1, sets), (a, ka, h, kh, g == 2, [(y, x_) for x_, y in sets])):
            sc = ' '.join(f'{p}-{q}' for p, q in x) + ab
            self.hist[km].append((jour, niv, tn, tr, su, adv, ka_, int(gagne), sc))
            if jour >= self._date_nom.get(km, ''):
                self._date_nom[km], self.noms[km] = jour, moi
            py = ((r.get('home') if km == kh else r.get('away')) or {}).get('pays')
            if py and jour >= self._date_pays.get(km, ''):
                self._date_pays[km], self.pays[km] = jour, str(py).upper()
            if cat in FEMMES:
                self.femmes.add(km)
        gs = ' '.join(f'{p}-{q}' if g == 1 else f'{q}-{p}' for p, q in sets) + ab
        self.jours[jour].append({'cat': cat, 'niv': niv, 'tn': tn, 'tour': tr, 'surf': su, 'gn': h if g == 1 else a,
                                 'pn': a if g == 1 else h, 'gk': kh if g == 1 else ka, 'pk': ka if g == 1 else kh,
                                 'sc': gs, 'id': r.get('id') or 0})

    def _cle_doublon(self, ka, kb, niv):
        return (min(ka, kb), max(ka, kb), niv)

    def indexer(self):
        """Index des matchs déjà connus, pour écarter les doublons de l'archive (après les autres sources)."""
        import infos_avant_match as I
        self._idx = collections.defaultdict(list)
        self._idx_score = collections.defaultdict(list)   # 869 : même joueur, même tournoi, même score (nom de l'adversaire écrit autrement)
        for k, v in self.hist.items():
            for x in v:
                tk = I.cle_tournoi(x[2])
                if k < x[6]:
                    self._idx[self._cle_doublon(k, x[6], x[1])].append((dt.date.fromisoformat(x[0]), tk))
                if x[7]:
                    self._idx_score[(k, x[1], tk, x[8].replace(' ab.', ''))].append(dt.date.fromisoformat(x[0]))

    def ajouter_archive(self, jour, niv, tn, tour, surface, gn, pn, score):
        """Un match de l'archive Sackmann (date = lundi du tournoi ; score vu du vainqueur, « RET » = abandon)."""
        import infos_avant_match as I
        import profils_saison as PSA
        import re
        kg, kp = PSA.cle(gn), PSA.cle(pn)
        if not kg or not kp or kg == kp:
            return
        sc = str(score or '').strip()
        if not sc or 'W/O' in sc.upper() or sc.upper() in ('WO', 'W/O'):
            return
        sets = []
        for tok in sc.split():
            m = re.match(r'^(\d+)-(\d+)', tok)
            if m:
                sets.append((int(m.group(1)), int(m.group(2))))
        if not sets:
            return
        ab = ' ab.' if re.search(r'RET|DEF|ABD', sc, re.I) else ''
        d = dt.date.fromisoformat(jour)
        tk = I.cle_tournoi(tn)
        for d2, tk2 in self._idx.get(self._cle_doublon(kg, kp, niv), ()):
            if -4 <= (d2 - d).days <= 16 and (tk2 == tk or not tk or not tk2):
                return
        sv = ' '.join(f'{p}-{q}' for p, q in sets)              # 869 : « Daniel Merida » / « Daniel Merida Aguilar »
        if tk and any(-4 <= (d2 - d).days <= 16 for d2 in self._idx_score.get((kg, niv, tk, sv), ())):
            return
        self._mois[jour[:7]] += 1
        for moi, km, adv, ka_, gagne, x in ((gn, kg, pn, kp, 1, sets), (pn, kp, gn, kg, 0, [(b, a) for a, b in sets])):
            self.hist[km].append((jour, niv, tn, tour, surface, adv, ka_, gagne, ' '.join(f'{p}-{q}' for p, q in x) + ab))
            if jour > self._date_nom.get(km, ''):
                self._date_nom[km], self.noms[km] = jour, moi

    def bio_archive(self, nom, jour, pays, main, taille, age):
        """866 : identité lue dans l'archive (pays, main, taille ; naissance resserrée par l'âge au dixième d'année)."""
        import profils_saison as PSA
        k = PSA.cle(nom)
        if not k:
            return
        b = self.bio.setdefault(k, {})
        if pays and jour >= b.get('_j', ''):
            b['pays'], b['_j'] = str(pays).upper(), jour
        if main in ('R', 'L'):
            b['main'] = main
        try:
            t = int(float(taille))
            if 150 <= t <= 215:
                b['taille'] = t
        except (TypeError, ValueError):
            pass
        try:
            a = float(age)
        except (TypeError, ValueError):
            return
        dec = len(str(age).split('.')[1]) if '.' in str(age) else 0
        demi = 0.5 / (10 ** dec)
        d = dt.date.fromisoformat(jour).toordinal()
        lo, hi = d - (a + demi) * 365.2425, d - (a - demi) * 365.2425
        n = b.get('nai')
        if n and lo <= n[1] and n[0] <= hi:
            b['nai'] = [max(lo, n[0]), min(hi, n[1])]
        elif not n:
            b['nai'] = [lo, hi]

    def identite(self, k, aujourdhui):
        """866 : {pays, drapeau, age, main, taille, rang, meilleur, meilleur_le, utr} (ce qui est connu seulement)."""
        b, c = self.bio.get(k) or {}, self.cl.get(k) or {}
        out = {}
        pays = self.pays.get(k) or b.get('pays')
        if pays:
            out['pays'], out['drapeau'] = pays, drapeau(pays)
        if b.get('nai'):
            ne = dt.date.fromordinal(int(round((b['nai'][0] + b['nai'][1]) / 2)))
            age = aujourdhui.year - ne.year - ((aujourdhui.month, aujourdhui.day) < (ne.month, ne.day))
            if 13 <= age <= 50:
                out['age'] = age
        for x in ('main', 'taille'):
            if b.get(x):
                out[x] = b[x]
        out.update({x: c[x] for x in ('rang', 'meilleur', 'meilleur_le', 'utr') if c.get(x)})
        return out

    def finir(self):
        for v in self.hist.values():
            v.sort(key=lambda x: (x[0], ORDRE_TOUR.get(x[3], 9)), reverse=True)
        # premier mois d'au moins 30 matchs (quelques jours isolés plus anciens ne font pas dire « depuis… »)
        mois = [m for m, n in self._mois.items() if n >= 30]
        self.debut = (min(mois) + '-01') if mois else None
        return self

    def actifs(self, aujourdhui, mini=MIN_ACTIF):
        """Clés des joueurs avec au moins `mini` matchs sur les 365 derniers jours (jusqu'à aujourd'hui)."""
        d0 = (aujourdhui - dt.timedelta(days=365)).isoformat()
        a = aujourdhui.isoformat()
        return {k for k, v in self.hist.items() if sum(1 for x in v if d0 <= x[0] <= a) >= mini}

    def derniers_jours(self, n=JOURS_RESULTATS, aujourdhui=None):
        """Les n derniers jours qui ont des résultats (jamais après aujourd'hui), du plus récent au plus ancien."""
        a = (aujourdhui or dt.date.today()).isoformat()
        return [j for j in sorted(self.jours, reverse=True) if j <= a][:n]


def lire(racine, sackmann=None, depuis=2016):
    """Lit toutes les sources (jamais bloquant : un fichier illisible est sauté) ; sackmann : dossier de l'archive."""
    R = Resultats()
    fichiers = sorted(glob.glob(os.path.join(racine, 'feuilles', '*.jsonl.gz')), reverse=True) + \
        sorted(glob.glob(os.path.join(racine, 'historique', 'feuilles', '*.jsonl.gz')), reverse=True) + \
        sorted(glob.glob(os.path.join(racine, 'resultats_itf', '20??-??.jsonl.gz')), reverse=True) + \
        sorted(glob.glob(os.path.join(racine, 'resultats_itf_femmes', '20??-??.jsonl.gz')), reverse=True)
    for f in fichiers:
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as fh:
                lignes = [json.loads(x) for x in fh if x.strip()]
        except (OSError, ValueError, EOFError):
            continue
        for r in lignes:
            R.ajouter(r)
    try:                                                    # 866 : classements et notes UTR
        lire_classements(R, racine)
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f'::warning::classements non lus pour les pages joueurs : {type(x).__name__}: {x}')
    if sackmann and os.path.isdir(sackmann):
        try:
            lire_archive(R, sackmann, depuis)
        except Exception as x:  # noqa: BLE001 — jamais bloquant
            print(f'::warning::archive Sackmann non lue pour les pages joueurs : {type(x).__name__}: {x}')
    return R.finir()


ROUNDS = {'Q1': 'Q', 'Q2': 'Q', 'Q3': 'Q', 'Q4': 'Q', 'RR': 'RR', 'R128': 'R128', 'R64': 'R64', 'R32': 'R32', 'R16': 'R16',
          'QF': 'QF', 'SF': 'SF', 'F': 'F', 'ER': 'R128'}


def niveau_archive(fichier, lv):
    """Niveau d'un match de l'archive ; None : équipes (Coupe Davis, BJK Cup)."""
    lv = str(lv or '')
    if lv == 'D':
        return None
    if os.path.basename(fichier).startswith('atp'):
        return 'C' if lv == 'C' else 'A'
    if lv[:1].isdigit():
        return 'I'
    return 'C' if lv == 'C' else 'A'


def lire_archive(R, dossier, depuis=2016):
    import csv
    R.indexer()
    motifs = ('atp/atp_matches_20??.csv', 'atp/atp_matches_qual_chall_20??.csv', 'wta/wta_matches_20??.csv',
              'wta/wta_matches_qual_itf_20??.csv', 'atp_matches_20??.csv', 'atp_matches_qual_chall_20??.csv',
              'wta_matches_20??.csv', 'wta_matches_qual_itf_20??.csv')
    vus = set()
    for mo in motifs:
        for f in sorted(glob.glob(os.path.join(dossier, mo))):
            if f in vus or int(os.path.basename(f)[-8:-4]) < depuis:
                continue
            vus.add(f)
            fem = os.path.basename(f).startswith('wta')
            with open(f, encoding='utf-8', errors='replace', newline='') as fh:
                for r in csv.DictReader(fh):
                    niv = niveau_archive(f, r.get('tourney_level'))
                    d = str(r.get('tourney_date') or '')
                    if not niv or len(d) != 8:
                        continue
                    tn = str(r.get('tourney_name') or '').strip()
                    tn = tn[:-3] if tn.endswith(' CH') else tn
                    R.ajouter_archive(f'{d[:4]}-{d[4:6]}-{d[6:]}', niv, tn, ROUNDS.get(str(r.get('round') or '').upper(), ''),
                                      SURF.get(r.get('surface'), ''), r.get('winner_name'), r.get('loser_name'), r.get('score'))
                    j_ = f'{d[:4]}-{d[4:6]}-{d[6:]}'
                    for c in ('winner', 'loser'):                   # 866 : identité
                        R.bio_archive(r.get(f'{c}_name'), j_, r.get(f'{c}_ioc'), r.get(f'{c}_hand'), r.get(f'{c}_ht'), r.get(f'{c}_age'))
                    if fem:
                        import profils_saison as PSA
                        R.femmes.add(PSA.cle(r.get('winner_name')))
                        R.femmes.add(PSA.cle(r.get('loser_name')))


def bilan_saisons(L):
    """{année: {'A': [V, D], 'C': [...], 'I': [...], 'titres': n}} d'une liste hist."""
    out = {}
    for x in L:
        b = out.setdefault(x[0][:4], {'A': [0, 0], 'C': [0, 0], 'I': [0, 0], 'titres': 0})
        b[x[1]][0 if x[7] else 1] += 1
        if x[7] and x[3] == 'F' and not EQUIPES.search(x[2] or ''):
            b['titres'] += 1
    return out


def bilan_surfaces(L):
    """{surface: [V, D]} (surfaces connues seulement)."""
    out = {}
    for x in L:
        if x[4]:
            out.setdefault(x[4], [0, 0])[0 if x[7] else 1] += 1
    return out


def lire_classements(R, racine):
    """866 : classement (ATP ou WTA) actuel et meilleur, note UTR, par joueur (historique/stats_annee/classements.jsonl.gz).
    Un nom porté par deux joueurs : le mieux classé."""
    import profils_saison as PSA
    f = os.path.join(racine, 'historique', 'stats_annee', 'classements.jsonl.gz')
    if not os.path.exists(f):
        return
    with gzip.open(f, 'rt', encoding='utf-8') as fh:
        for l in fh:
            try:
                r = json.loads(l)
            except ValueError:
                continue
            k = PSA.cle(r.get('nom'))
            if not k:
                continue
            c = {}
            for x in r.get('classements') or []:
                if x.get('rankingClass') == 'team' and x.get('ranking'):
                    c['rang'], c['meilleur'] = x['ranking'], x.get('bestRanking')
                    ts = x.get('bestRankingDateTimestamp')
                    if ts:
                        c['meilleur_le'] = dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).date().isoformat()
                elif x.get('rankingClass') == 'utr' and x.get('points'):
                    c['utr'] = round(float(x['points']), 2)
            if c and (k not in R.cl or c.get('rang', 10 ** 6) < R.cl[k].get('rang', 10 ** 6)):
                R.cl[k] = c


EQUIPES = re.compile(r'united cup|davis|billie jean|laver|hopman|atp cup', re.I)


def titres_finales(L):
    """866 : [(année, tournoi, niveau, gagné)] des finales jouées, de la plus récente à la plus ancienne."""
    return [(x[0][:4], x[2], x[1], x[7]) for x in L if x[3] == 'F' and not EQUIPES.search(x[2] or '')]
