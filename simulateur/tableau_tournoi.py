#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tableau_tournoi.py — 29/11/2026 (paquet 573, demande de Lucas) : l'Open d'Australie simulé en entier.

« Quand le tableau sort (vers le 15 janvier), on calcule pour chaque joueur ses chances d'atteindre chaque tour et de
gagner le titre. Les abonnés Plus ont tout, et le grand public voit le top 3. »

RÈGLE (écrite avant tout calcul) : RIEN NE CHANGE DANS L'ALGO. C'est une présentation des % que l'algo donne déjà.
  1. Chaque match possible du tableau est pronostiqué par la MÊME chaîne que les pages de match
     (pronostics_du_jour.construire, version « combinaison » = le % affiché), avec le tour réel de la rencontre
     (« Round of 64 »…, le contrôle Grand Chelem en dépend), le format (5 sets chez les hommes) et les têtes de série.
     Le nombre de tirages de la simulation point par point (SIMULATIONS) ne change pas ce % : il ne sert qu'aux scores
     probables, inutiles ici ; il est réduit pour tenir dans le temps du passage (vérifié : même % à 200 et 20 000).
     Pour la même raison, les scores exacts et la distribution des scores ne sont pas recalculés (5 sets : ~40 s par
     rencontre). Vérifié le 29/11/2026 sur 10 rencontres (6 WTA, 4 ATP en 5 sets) : même %, écart maximal 0,0001.
  2. Le tableau est calculé EXACTEMENT (pas de tirage au sort) : chance d'atteindre le tour suivant = chance d'atteindre
     ce tour × Σ (chance de chaque adversaire possible d'y être × % de battre cet adversaire). Équivaut à une infinité
     de tableaux simulés.
  3. Match déjà joué : le vainqueur passe à 100 %, le perdant à 0 (résultats lus dans le tableau publié).
  4. Rencontres très improbables (moins de 1 chance sur 10 000 selon l'Elo seul) : pas calculées par la chaîne ; leur %
     vient de la force moyenne de chaque joueur apprise sur les rencontres calculées (Bradley-Terry). Leur poids dans le
     résultat est négligeable ; leur nombre est publié dans le fichier (« repli »).
  5. La liste des 128 joueurs vient de la page Wikipédia du tableau (le tableau officiel y est recopié dans l'heure).
     Tant que les 128 noms ne sont pas connus (qualifiés), rien n'est calculé : le fichier dit « tableau incomplet ».
Sorties (jamais dans le dépôt public) : site/algo/tableau_ao.json (complet, abonnés Plus) et site/algo/tableau_ao_libre.json
(top 3, chances de titre) au coffre R2 ; les % des rencontres calculées restent au coffre (prive/tableau/…).
Le journal du run n'affiche que des comptes, jamais un nom ni un %.
Usage : python simulateur/tableau_tournoi.py <racine>   (TABLEAU_FORCER=1 : hors période ; TABLEAU_COFFRE_LOCAL=<dossier>)
"""
import datetime as dt
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))

TOURNOIS = [{
    'cle': 'ao-2027', 'nom': {'fr': "Open d'Australie 2027", 'en': 'Australian Open 2027'},
    'du': '2027-01-09', 'au': '2027-02-01', 'tableau_le': '2027-01-17T00:00:00',
    'circuits': {
        'ATP': {'page': "2027 Australian Open – Men's singles", 'tournoi': 'Australian Open Men Singles'},
        'WTA': {'page': "2027 Australian Open – Women's singles", 'tournoi': 'Australian Open Women Singles'},
    },
    'fichier': 'tableau_ao',
}]
TOURS = ['Round of 128', 'Round of 64', 'Round of 32', 'Round of 16', 'Quarterfinals', 'Semifinals', 'Final']
# chances publiées : atteindre le 2e tour, le 3e, les 8es, les quarts, les demies, la finale, gagner le titre
ATTEINT = ['t2', 't3', 'h8', 'qf', 'df', 'f', 'titre']
SEUIL_RENCONTRE = 1e-4          # règle 4
PAIRES_MAX = int(os.environ.get('TABLEAU_PAIRES_MAX', '600'))     # rencontres calculées par passage, au plus
FRAIS_H = float(os.environ.get('TABLEAU_FRAIS_H', '24'))          # % d'une rencontre recalculé après ce délai
INTERVALLE_H = float(os.environ.get('TABLEAU_INTERVALLE_H', '3'))  # publication refaite au plus souvent toutes les 3 h
VIDE = {'', 'qualifier', 'qualifiers', 'lucky loser', 'bye', 'tbd', 'tba', 'q', 'll', 'winner', 'to be determined'}


# ---------------------------------------------------------------- lecture du tableau (Wikipédia, texte source)

def _sans_accents(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(s)) if not unicodedata.combining(c))


def nom_equipe(v):
    """« {{flagicon|ESP}} '''[[Carlos Alcaraz]]''' » → (« Carlos Alcaraz », gras) ; joueur pas encore connu → (None, False)."""
    v = re.sub(r'<!--.*?-->', '', str(v or ''), flags=re.S)
    gras = "'''" in v
    liens = re.findall(r'\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', v)
    if liens:
        cible, montre = liens[-1]
        nom = montre or re.sub(r'\s*\(.*?\)\s*$', '', cible)
    else:
        nom = re.sub(r'\{\{[^{}]*\}\}', '', v)
    nom = re.sub(r"'{2,}", '', nom)
    nom = re.sub(r'<[^>]+>', '', nom).replace('&nbsp;', ' ').strip()
    nom = re.sub(r'\s+', ' ', nom)
    if _sans_accents(nom).lower().strip(' .') in VIDE or not re.search(r'[A-Za-zÀ-ÿ]', nom):
        return None, False
    return nom, gras


def _parametres(texte, d):
    """Paramètres de premier niveau du modèle qui commence à d ({{…}}) : [(nom, valeur)] et fin du modèle."""
    prof, i, morceaux, cur = 0, d, [], []
    while i < len(texte):
        deux = texte[i:i + 2]
        if deux in ('{{', '[['):
            prof += 1
            cur.append(deux)
            i += 2
            continue
        if deux in ('}}', ']]'):
            prof -= 1
            if prof == 0:
                morceaux.append(''.join(cur))
                i += 2
                break
            cur.append(deux)
            i += 2
            continue
        if texte[i] == '|' and prof == 1:
            morceaux.append(''.join(cur))
            cur = []
        else:
            cur.append(texte[i])
        i += 1
    out = []
    for m in morceaux[1:]:
        if '=' in m:
            k, v = m.split('=', 1)
            out.append((k.strip(), v.strip()))
    return out, i


def _modeles(texte):
    """Modèles de tableau dans l'ordre de la page : [(nb équipes, {(tour, n): (nom, gras, tête)})]."""
    out = []
    for m in re.finditer(r'\{\{\s*(\d+)TeamBracket', texte):
        params, _ = _parametres(texte, m.start())
        champs = {}
        for k, v in params:
            x = re.fullmatch(r'RD(\d)-(team|seed)0*(\d+)', k)
            if x:
                champs.setdefault((int(x.group(1)), int(x.group(3))), {})[x.group(2)] = v
        equipes = {}
        for cle, c in champs.items():
            nom, gras = nom_equipe(c.get('team'))
            tete = re.sub(r"[^A-Za-z0-9]", '', re.sub(r'<!--.*?-->', '', c.get('seed') or '', flags=re.S)) or None
            equipes[cle] = (nom, gras, tete)
        out.append((int(m.group(1)), equipes))
    return out


def lire_wikitext(texte):
    """Tableau à 128 : {'joueurs': [(nom|None, tête|None)] × 128 dans l'ordre du tableau,
    'gagnants': {(tour 0-6, n° du match): nom}} ; None si la page n'a pas 8 sections de 16 et une phase finale."""
    mods = _modeles(texte)
    sections = [e for t, e in mods if t == 16]
    finales = [e for t, e in mods if t == 8]
    if len(sections) != 8 or not finales:
        return None
    fin = finales[0]
    joueurs, gagnants = [], {}
    for s, e in enumerate(sections):
        for n in range(1, 17):
            nom, _, tete = e.get((1, n), (None, False, None))
            joueurs.append((nom, tete))
        for q in (2, 3, 4):                         # RD2 = vainqueurs du 1er tour, RD3 du 2e, RD4 du 3e
            r = q - 2
            par_section = 16 >> (r + 1)
            for n in range(1, par_section + 1):
                nom = e.get((q, n), (None,))[0]
                if nom:
                    gagnants[(r, s * par_section + n - 1)] = nom
    for q in (1, 2, 3):                             # quarts = vainqueurs des 8es, demies, finale
        for n in range(1, (8 >> (q - 1)) + 1):
            nom = fin.get((q, n), (None,))[0]
            if nom:
                gagnants[(q + 2, n - 1)] = nom
    for n in (1, 2):                                # champion : en gras dans la finale
        nom, gras, _ = fin.get((3, n), (None, False, None))
        if nom and gras:
            gagnants[(6, 0)] = nom
    return {'joueurs': joueurs, 'gagnants': gagnants}


def _cmp(n):
    return re.sub(r'[^a-z]', '', _sans_accents(n).lower())


def gagnants_par_place(tab):
    """{(tour, match): place du vainqueur 0-127} ; un nom qui n'est pas l'un des deux joueurs possibles est ignoré."""
    places = {}
    noms = [_cmp(n) if n else None for n, _ in tab['joueurs']]
    for (r, m), nom in tab['gagnants'].items():
        lo, hi = m << (r + 1), (m + 1) << (r + 1)
        cands = [i for i in range(lo, hi) if noms[i] and noms[i] == _cmp(nom)]
        if len(cands) == 1:
            places[(r, m)] = cands[0]
    # cohérence : un vainqueur doit avoir gagné les tours d'avant
    ok = {}
    for (r, m), i in sorted(places.items()):
        if r == 0 or ok.get((r - 1, i >> r)) == i:
            ok[(r, m)] = i
    return ok


def lire_tableau(titre, timeout=30):
    url = 'https://en.wikipedia.org/w/index.php?' + urllib.parse.urlencode({'title': titre.replace(' ', '_'), 'action': 'raw'})
    req = urllib.request.Request(url, headers={'User-Agent': 'GameSetAlgo/1.0 (+https://gamesetalgo.com)'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode('utf-8', 'replace')
    except Exception as e:  # noqa: BLE001 — page absente (pas encore créée) : on attend
        print(f"  page du tableau non lue ({type(e).__name__})")
        return None


# ---------------------------------------------------------------- calcul exact du tableau

def rencontres(n, r):
    """Paires (i, j) de places qui peuvent se rencontrer au tour r (0 = 1er tour)."""
    taille = 2 << r
    for lo in range(0, n, taille):
        mi = lo + taille // 2
        for i in range(lo, mi):
            for j in range(mi, lo + taille):
                yield i, j


def calculer(n, p, gagnants=None):
    """Chances [place][tour atteint 0..R] (0 = au départ, R = titre) ; p(i, j) = % que la place i batte la place j."""
    gagnants = gagnants or {}
    R = n.bit_length() - 1
    P = [[1.0] + [0.0] * R for _ in range(n)]
    for r in range(R):
        taille = 2 << r
        for lo in range(0, n, taille):
            mi, hi = lo + taille // 2, lo + taille
            g = gagnants.get((r, lo // taille))
            for i in range(lo, hi):
                if g is not None:
                    P[i][r + 1] = 1.0 if i == g else 0.0
                    continue
                if P[i][r] <= 0:
                    continue
                adv = range(mi, hi) if i < mi else range(lo, mi)
                P[i][r + 1] = P[i][r] * sum(P[j][r] * p(i, j) for j in adv if P[j][r] > 0)
    return P


def forces(paires, iterations=400):
    """Bradley-Terry sur les logits des rencontres calculées : force s_i telle que logit p(i, j) ≈ s_i − s_j."""
    s, voisins = {}, {}
    for (i, j), q in paires.items():
        z = math.log(min(max(q, 1e-4), 1 - 1e-4) / (1 - min(max(q, 1e-4), 1 - 1e-4)))
        voisins.setdefault(i, []).append((j, z))
        voisins.setdefault(j, []).append((i, -z))
        s.setdefault(i, 0.0)
        s.setdefault(j, 0.0)
    for _ in range(iterations):
        for i, L in voisins.items():
            s[i] = sum(s[j] + z for j, z in L) / len(L)
        m = sum(s.values()) / max(len(s), 1)
        for i in s:
            s[i] -= m
    return s


def pre_selection(n, p_elo, gagnants, seuil=SEUIL_RENCONTRE):
    """{(i, j): (tour, poids)} des rencontres à calculer par la chaîne : poids (chance que les deux soient là) ≥ seuil,
    selon l'Elo seul. Les rencontres du 1er tour et celles dont les deux joueurs sont déjà qualifiés : toujours."""
    P = calculer(n, p_elo, gagnants)
    out = {}
    R = n.bit_length() - 1
    for r in range(R):
        for i, j in rencontres(n, r):
            w = P[i][r] * P[j][r]
            if r == 0 or w >= seuil or w >= 0.999:
                out[(i, j)] = (r, w)
    return out


# ---------------------------------------------------------------- la chaîne de l'algo sur des rencontres choisies

def pourcentages_algo(racine, demandes, tournoi, maintenant):
    """demandes : [(nom A, nom B, tour, [tête A, tête B])] → {(nom A, nom B): % que A batte B (version affichée)}.
    Même chaîne que les pages de match ; seuls la liste des matchs, leur tour et leurs têtes de série sont fournis."""
    os.environ.setdefault('SIMULATIONS', '60')          # règle 1 : sans effet sur le % (scores probables seulement)
    sys.path.insert(0, ICI)
    sys.path.insert(0, os.path.join(racine, 'scripts'))
    import pronostics_du_jour as PJ
    base = maintenant.replace(minute=0, second=0, microsecond=0) + dt.timedelta(days=1)
    liste, infos = [], {}
    for k, (a, b, r, tetes) in enumerate(demandes):
        debut = base + dt.timedelta(minutes=k)          # un instant par match : sert de clé au tour et aux têtes
        infos[debut] = (TOURS[r], tetes)
        liste.append({'debut': debut, 'debut_utc': debut.isoformat() + '+00:00',
                      'horodatage': {'nature': 'tableau_hypothetique', 'source': 'tableau_tournoi', 'fuseau': 'UTC',
                                     'interpole': False, 'fin_utc': None},
                      'home': a, 'away': b, 'tournoi': tournoi})
    sauve = {k: getattr(PJ, k) for k in ('matchs_a_venir', 'doublons_a_venir', 'tour_du_match', 'entree_du_match',
                                         'pronostic', 'distribution_exacte_du_match')}
    d_exacte = PJ.distribution_exacte_du_match

    def pronostic_leger(p_home, c, sg, pa0, pb0):
        # règle 1 : seul le % sert ici ; la distribution des scores (ancrée sur ce %) n'est pas recalculée
        q = round(min(max(p_home, 0.01), 0.99), 4)
        return {'p_home': q, 'sets': {}, 'scores_probables': [], 'remontee': {'home': 0.0, 'away': 0.0},
                'set1_home': q, 'jeux_moyen': 0.0, 'tiebreak': 0.0}

    def distribution_legere(P, h, a, c, s, sg, p_home, fct=None, pure=False, sigma=None, brut=False):
        if brut:                                        # contrôle de la forme (fantôme) : inchangé
            return d_exacte(P, h, a, c, s, sg, p_home, fct, pure=pure, sigma=sigma, brut=brut)
        return {'scores': [], 'distribution': []}
    import charting_atp_wta as CAW, styles_ajustes as SA, styles_global as SG, statistiques_styles as SS, profils_orientes as PO
    journaux = [(m, m.journaliser) for m in (CAW, SA, SG, SS, PO)]
    try:
        PJ.matchs_a_venir = lambda racine_, maint_, avec_couverture=False: (list(liste), {}) if avec_couverture else list(liste)
        PJ.doublons_a_venir = lambda venir, *a_, **k_: (venir, [])
        PJ.tour_du_match = lambda h, a, debut: (infos.get(debut) or (None, None))[0]
        PJ.entree_du_match = lambda h, a, debut: (infos.get(debut) or (None, None))[1]
        PJ.pronostic = pronostic_leger
        PJ.distribution_exacte_du_match = distribution_legere
        for m, _ in journaux:                           # rien n'est écrit dans les journaux de suivi
            m.journaliser = lambda *a_, **k_: {}
        doc = PJ.construire(racine, maintenant)
    finally:
        for k, f in sauve.items():
            setattr(PJ, k, f)
        for m, f in journaux:
            m.journaliser = f
    out = {}
    for m in doc.get('matchs') or []:
        v = m.get('combinaison') or m.get('simulation') or m.get('stats') or {}
        if v.get('p_home') is not None:
            out[(m['home'], m['away'])] = float(v['p_home'])
    return out


# ---------------------------------------------------------------- coffre

class CoffreLocal:
    def __init__(self, dossier):
        self.dossier = dossier

    def get(self, cle):
        try:
            with open(os.path.join(self.dossier, cle), 'rb') as f:
                return f.read()
        except OSError:
            return None

    def put(self, cle, data, content_type=None):
        p = os.path.join(self.dossier, cle)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(data)


def coffre(racine):
    if os.environ.get('TABLEAU_COFFRE_LOCAL'):
        return CoffreLocal(os.environ['TABLEAU_COFFRE_LOCAL'])
    sys.path.insert(0, os.path.join(racine, 'scripts'))
    import r2_io
    return r2_io.client(quiet=True)


def _lire_json(cf, cle):
    try:
        b = cf.get(cle)
        return json.loads(b.decode('utf-8')) if b else None
    except (ValueError, AttributeError):
        return None


def _json(d):
    return json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


# ---------------------------------------------------------------- un circuit

def cle_paire(a, b):
    return a + ' | ' + b if a <= b else b + ' | ' + a


def p_lu(cache, a, b):
    """% que a batte b lu dans le cache (stocké pour le nom le plus petit des deux)."""
    x = cache.get(cle_paire(a, b))
    if not x:
        return None
    return x['p'] if a <= b else 1 - x['p']


def elo_rapide(racine, circuit):
    """p Elo seul (règle 4, pré-sélection) ; 5 sets chez les hommes : favori un peu plus net."""
    sys.path.insert(0, ICI)
    import elo as E
    etat = E.migrer_etat(json.load(open(os.path.join(racine, 'simulateur', 'elo_etat.json'), encoding='utf-8')))
    elo = E.Elo.importer(etat['joueurs'], etat.get('options'))
    alias = dict(etat.get('alias') or {})
    k = 1.25 if circuit == 'ATP' else 1.0

    def p(a, b):
        q = elo.proba(alias.get(E.cle(a), E.cle(a)), alias.get(E.cle(b), E.cle(b)), 'Hard')
        q = min(max(q, 1e-6), 1 - 1e-6)
        return 1 / (1 + math.exp(-k * math.log(q / (1 - q))))
    return p


def un_circuit(racine, circuit, conf, texte, cache, maintenant, budget, p_elo=None, algo=None):
    """Renvoie (bloc publié complet, nombre de rencontres calculées ce passage). cache : modifié sur place."""
    tab = lire_wikitext(texte) if texte else None
    if not tab:
        return {'statut': 'attente'}, 0
    noms = [n for n, _ in tab['joueurs']]
    if len(noms) != 128 or any(not n for n in noms):
        return {'statut': 'incomplet', 'connus': sum(1 for n in noms if n)}, 0
    tetes = [t for _, t in tab['joueurs']]
    gag = gagnants_par_place(tab)
    p_elo = p_elo or elo_rapide(racine, circuit)
    besoin = pre_selection(128, lambda i, j: p_elo(noms[i], noms[j]), gag)
    limite = (maintenant - dt.timedelta(hours=FRAIS_H)).isoformat()
    a_faire = [(w, i, j, r) for (i, j), (r, w) in besoin.items()
               if not cache.get(cle_paire(noms[i], noms[j])) or cache[cle_paire(noms[i], noms[j])].get('le', '') < limite]
    # d'abord les rencontres jamais calculées, puis les plus probables
    a_faire.sort(key=lambda x: (cache.get(cle_paire(noms[x[1]], noms[x[2]])) is not None, -x[0]))
    a_faire = a_faire[:budget]
    calc = 0
    if a_faire:
        demandes = [(noms[i], noms[j], r, [tetes[i], tetes[j]]) for _, i, j, r in a_faire]
        res = (algo or pourcentages_algo)(racine, demandes, conf['tournoi'], maintenant)
        for (a, b), q in res.items():
            pa = q if a <= b else 1 - q
            cache[cle_paire(a, b)] = {'p': round(pa, 5), 'le': maintenant.isoformat(timespec='seconds')}
            calc += 1
    connues = {}
    for (i, j) in besoin:
        q = p_lu(cache, noms[i], noms[j])
        if q is not None:
            connues[(i, j)] = q
    s = forces(connues)
    repli = {'n': 0}

    def p(i, j):
        if (i, j) in connues:
            return connues[(i, j)]
        if (j, i) in connues:
            return 1 - connues[(j, i)]
        repli['n'] += 1
        if i in s and j in s:
            return 1 / (1 + math.exp(-(s[i] - s[j])))
        return p_elo(noms[i], noms[j])
    P = calculer(128, p, gag)
    manquantes = sum(1 for k in besoin if k not in connues)
    tour = next((r for r in range(7) if any((r, m) not in gag for m in range(64 >> r))), 7)
    joueurs = []
    for i in range(128):
        joueurs.append({'n': noms[i], 't': tetes[i], 'p': [round(100 * P[i][r], 1) for r in range(1, 8)],
                        'e': _elimine(i, gag)})
    joueurs.sort(key=lambda x: (-x['p'][6], -x['p'][5], -x['p'][4], -x['p'][3], x['n']))
    return {'statut': 'pret' if manquantes == 0 else 'partiel', 'tour': TOURS[tour] if tour < 7 else 'termine',
            'joueurs': joueurs, 'empreinte': sorted('%d-%d-%d' % (r, m, i) for (r, m), i in gag.items()),
            'calcul': {'rencontres': len(besoin), 'algo': len(connues), 'manquantes': manquantes,
                       'repli': repli['n'], 'ce_passage': calc}}, calc


def _elimine(i, gag):
    for (r, m), g in gag.items():
        if (i >> (r + 1)) == m and g != i:
            return True
    return False


def libre(complet):
    """Version publique : top 3 de chaque circuit, chances de titre seulement."""
    out = {k: v for k, v in complet.items() if k != 'circuits'}
    out['circuits'] = {}
    for c, b in (complet.get('circuits') or {}).items():
        bb = {k: v for k, v in b.items() if k in ('statut', 'tour', 'connus')}
        if b.get('joueurs'):
            bb['joueurs'] = [{'n': j['n'], 't': j['t'], 'titre': j['p'][6]} for j in b['joueurs'][:3]]
            bb['total'] = len(b['joueurs'])
        out['circuits'][c] = bb
    out['complet'] = False
    return out


def actif(t, maintenant):
    return os.environ.get('TABLEAU_FORCER') == '1' or t['du'] <= maintenant.date().isoformat() <= t['au']


def main(argv):
    racine = os.path.abspath(argv[1] if len(argv) > 1 else '.')
    maintenant = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    for t in TOURNOIS:
        if not actif(t, maintenant):
            print(f"Tableau {t['cle']} : hors période ({t['du']} → {t['au']}), rien à faire.")
            continue
        cf = coffre(racine)
        if cf is None:
            print('::warning::coffre R2 indisponible : tableau non calculé')
            return 0
        cle_cache = f"prive/tableau/{t['cle']}_rencontres.json"
        cle_site, cle_libre = f"site/algo/{t['fichier']}.json", f"site/algo/{t['fichier']}_libre.json"
        cache = _lire_json(cf, cle_cache) or {}
        avant = _lire_json(cf, cle_site) or {}
        textes = {c: lire_tableau(conf['page']) for c, conf in t['circuits'].items()}
        budget = PAIRES_MAX
        doc = {'tournoi': t['cle'], 'nom': t['nom'], 'genere_le': maintenant.isoformat(timespec='seconds') + 'Z',
               'tours': ATTEINT, 'source_tableau': 'Wikipédia (tableau officiel recopié)', 'circuits': {}, 'complet': True}
        t0 = time.time()
        for c, conf in t['circuits'].items():
            bloc, n = un_circuit(racine, c, conf, textes[c], cache.setdefault(c, {}), maintenant, budget)
            budget -= n
            doc['circuits'][c] = bloc
            k = bloc.get('calcul') or {}
            print(f"  {c} : {bloc['statut']} · rencontres {k.get('rencontres', 0)} · calculées par l'algo {k.get('algo', 0)}"
                  f" (dont {k.get('ce_passage', 0)} ce passage) · repli {k.get('repli', 0)}")
        meme = all((doc['circuits'][c].get('empreinte'), doc['circuits'][c].get('statut'))
                   == ((avant.get('circuits') or {}).get(c, {}).get('empreinte'), (avant.get('circuits') or {}).get(c, {}).get('statut'))
                   for c in doc['circuits'])
        age_h = 1e9
        try:
            age_h = (maintenant - dt.datetime.fromisoformat(avant['genere_le'].rstrip('Z'))).total_seconds() / 3600
        except (KeyError, ValueError, AttributeError):
            pass
        calc = sum((b.get('calcul') or {}).get('ce_passage', 0) for b in doc['circuits'].values())
        if calc:
            cf.put(cle_cache, _json(cache), content_type='application/json')
        if meme and not calc and age_h < INTERVALLE_H:
            print(f"Tableau {t['cle']} : rien de nouveau depuis {age_h:.1f} h, publication inchangée.")
            continue
        cf.put(cle_site, _json(doc), content_type='application/json')
        cf.put(cle_libre, _json(libre(doc)), content_type='application/json')
        print(f"Tableau {t['cle']} publié ({time.time() - t0:.0f} s).")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
