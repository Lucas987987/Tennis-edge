#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
adn_joueur.py — « Son ADN de jeu » sur la page de chaque joueur (paquet 1194, 30/12/2026, Lucas : « fais-le, mais ne le
nomme pas points forts / points faibles »).

Un encadré en clair, en trois parties :
  • Ses armes : ce qu'il fait nettement mieux que les autres ;
  • Là où ça coince : ce qu'il fait nettement moins bien ;
  • En ce moment : ses 10 derniers matchs et sa saison.
Chaque ligne dit le chiffre (« 54 % de 1ers sets gagnés ») et une NOTE SUR 100 : sa place parmi les joueurs du même
circuit qui ont assez de matchs (hommes : ATP et Challenger ensemble ; femmes : WTA), 100 = le meilleur, 50 = le milieu.
Une ligne n'apparaît qu'à partir de 75 (arme) ou jusqu'à 25 (ça coince) ; la surface apparaît quand l'écart avec ses
autres surfaces dépasse 10 points (au moins 15 matchs de chaque côté), sans note.

INFORMATION DESCRIPTIVE : rien n'entre dans le % de l'algo, aucun pronostic, aucune cote, aucun classement interne de
l'algo. Sources déjà publiques sur la page :
  • les résultats connus (joueurs_tous.Resultats.hist), 36 derniers mois, grand circuit et Challenger (pas l'ITF),
    matchs abandonnés exclus des chiffres de sets : surfaces, 1ers sets gagnés, matchs renversés, sets décisifs,
    tie-breaks ;
  • le profil de la saison (profils_saison, au moins 8 matchs) : 1res balles, points derrière la 1re et la 2e balle,
    aces et doubles fautes par match, balles de break sauvées et converties.
Seuils minimaux par ligne : MIN ci-dessous (en dessous, la ligne n'est pas calculée pour ce joueur).
"""
import collections
import datetime as dt
import html

MOIS = 36
NIVEAUX = ('A', 'C')
HAUT, BAS = 75, 25
ECART_SURFACE, MIN_SURFACE = 0.10, 15
MAX_ARMES, MAX_COINCE = 4, 3
MIN = {'s1': 20, 'rev': 10, 'dec': 10, 'tb': 10, 'saison': 8}
SURF = {'d': 'd', 'i': 'd', 't': 't', 'g': 'g'}          # dur et dur en salle ensemble (« courts durs »)
SAISON = ('pr', 'p1', 'p2', 'ac', 'df', 'bs', 'bc')
INVERSE = {'df'}                                           # moins, c'est mieux

T = {'fr': {
    'titre': 'Son ADN de jeu', 'armes': 'Ses armes', 'coince': 'Là où ça coince', 'moment': 'En ce moment',
    'note': "Note sur 100 : sa place parmi {qui} du circuit qui ont assez de matchs (100 = le meilleur, 50 = le milieu). "
            "Résultats des 36 derniers mois (grand circuit et Challenger) et statistiques de la saison. Descriptif : rien ne change dans le % de l'algo.",
    'qui_h': 'les joueurs', 'qui_f': 'les joueuses',
    'surf': {'d': 'courts durs', 't': 'terre battue', 'g': 'gazon'},
    'surf+': "À l'aise sur {s}", 'surf-': "Moins à l'aise sur {s}",
    'surf_d': '{p} % de victoires sur {s} ({n} matchs), {q} % ailleurs',
    'l': {'s1': ('Démarre fort', 'Démarrages difficiles', '{v} % de 1ers sets gagnés'),
          'rev': ('Sait renverser un match', 'Revient rarement après un 1er set perdu', '{v} % de matchs gagnés après un 1er set perdu'),
          'dec': ('Solide dans les sets décisifs', 'Fragile dans les sets décisifs', '{v} % de sets décisifs gagnés'),
          'tb': ('Redoutable en tie-break', 'En difficulté en tie-break', '{v} % de tie-breaks gagnés'),
          'pr': ('Beaucoup de 1res balles', 'Peu de 1res balles', '{v} % de 1res balles dans le terrain'),
          'p1': ('Grosse 1re balle', '1re balle peu payante', '{v} % des points gagnés derrière la 1re balle'),
          'p2': ('Solide derrière la 2e balle', '2e balle attaquable', '{v} % des points gagnés derrière la 2e balle'),
          'ac': ("Beaucoup d'aces", "Peu d'aces", '{v} aces par match'),
          'df': ('Peu de doubles fautes', 'Beaucoup de doubles fautes', '{v} doubles fautes par match'),
          'bs': ('Sauve ses balles de break', 'Sauve peu de balles de break', '{v} % de balles de break sauvées'),
          'bc': ('Convertit ses balles de break', 'Convertit peu de balles de break', '{v} % de balles de break converties')},
    'forme': '{v} victoires sur les 10 derniers matchs', 'forme_d': '{s} · dernier match le {d}',
    'saison': 'Saison {a} : {v}–{d}', 'saison_d': '{p} % de victoires',
    'rien': 'Rien ne ressort nettement : un profil dans la moyenne du circuit.'},
    'en': {
    'titre': 'Game DNA', 'armes': 'Weapons', 'coince': 'Where it gets tough', 'moment': 'Right now',
    'note': "Rating out of 100: where the player ranks among {qui} on the tour with enough matches (100 = best, 50 = middle). "
            "Results from the last 36 months (main tour and Challenger) and season statistics. Descriptive: nothing changes the algo's %.",
    'qui_h': 'men', 'qui_f': 'women',
    'surf': {'d': 'hard courts', 't': 'clay', 'g': 'grass'},
    'surf+': 'At home on {s}', 'surf-': 'Less at ease on {s}',
    'surf_d': '{p}% of wins on {s} ({n} matches), {q}% elsewhere',
    'l': {'s1': ('Fast starter', 'Slow starter', '{v}% of first sets won'),
          'rev': ('Comeback ability', 'Rarely comes back from a set down', '{v}% of matches won after losing the 1st set'),
          'dec': ('Solid in deciding sets', 'Fragile in deciding sets', '{v}% of deciding sets won'),
          'tb': ('Strong in tie-breaks', 'Struggles in tie-breaks', '{v}% of tie-breaks won'),
          'pr': ('Lots of first serves in', 'Few first serves in', '{v}% of first serves in'),
          'p1': ('Big first serve', 'First serve pays little', '{v}% of points won behind the 1st serve'),
          'p2': ('Solid second serve', 'Attackable second serve', '{v}% of points won behind the 2nd serve'),
          'ac': ('Lots of aces', 'Few aces', '{v} aces per match'),
          'df': ('Few double faults', 'Many double faults', '{v} double faults per match'),
          'bs': ('Saves break points', 'Saves few break points', '{v}% of break points saved'),
          'bc': ('Converts break points', 'Converts few break points', '{v}% of break points converted')},
    'forme': '{v} wins in the last 10 matches', 'forme_d': '{s} · last match on {d}',
    'saison': '{a} season: {v}–{d}', 'saison_d': '{p}% of wins',
    'rien': 'Nothing stands out clearly: a profile in the middle of the tour.'}}


def _sets(sc):
    """[(lui, adversaire), …] ; None si abandon ou illisible."""
    if not sc or 'ab' in sc:
        return None
    out = []
    for t in sc.split():
        a, _, b = t.partition('-')
        if a.isdigit() and b.isdigit():
            out.append((int(a), int(b)))
    return out or None


def chiffres_resultats(H, aujourdhui):
    """Chiffres des résultats d'un joueur (36 mois, grand circuit et Challenger) : {cle: (succès, total)}, surfaces."""
    d0 = (aujourdhui - dt.timedelta(days=round(MOIS * 30.44))).isoformat()
    c = collections.defaultdict(lambda: [0, 0])
    surf = collections.defaultdict(lambda: [0, 0])
    for x in H:
        if x[0] < d0 or x[1] not in NIVEAUX:
            continue
        g = int(x[7])
        s = SURF.get(x[4])
        if s:
            surf[s][0] += g
            surf[s][1] += 1
        S = _sets(x[8])
        if not S:
            continue
        p1 = S[0][0] > S[0][1]
        c['s1'][0] += p1
        c['s1'][1] += 1
        if not p1:
            c['rev'][0] += g
            c['rev'][1] += 1
        gs = sum(a > b for a, b in S)
        if len(S) == 5 or (len(S) == 3 and gs in (1, 2)):     # 3e set au meilleur des 3, 5e au meilleur des 5
            c['dec'][0] += g
            c['dec'][1] += 1
        for a, b in S:
            if (a, b) in ((7, 6), (6, 7)):
                c['tb'][0] += a > b
                c['tb'][1] += 1
    return {k: tuple(v) for k, v in c.items()}, {k: tuple(v) for k, v in surf.items()}


class Reference:
    """Les notes sur 100 : rang de chaque valeur parmi les joueurs du même groupe (hommes / femmes)."""

    def __init__(self, R, profils, aujourdhui=None):
        self.R, self.P = R, profils or {}
        self.jour = aujourdhui or dt.date.today()
        self.res, self.surf = {}, {}
        vals = {'h': collections.defaultdict(list), 'f': collections.defaultdict(list)}
        for k, H in ((R.hist if R else {}) or {}).items():
            c, s = chiffres_resultats(H, self.jour)
            self.res[k], self.surf[k] = c, s
            gr = 'f' if k in R.femmes else 'h'
            for cle, (a, n) in c.items():
                if n >= MIN[cle]:
                    vals[gr][cle].append(a / n)
        for k, p in self.P.items():
            t = (p or {}).get('tout') or {}
            if (t.get('m') or 0) < MIN['saison']:
                continue
            gr = 'f' if (R and k in R.femmes) else 'h'
            for cle in SAISON:
                if t.get(cle) is not None:
                    vals[gr][cle].append(float(t[cle]))
        self.vals = {g: {c: sorted(v) for c, v in d.items()} for g, d in vals.items()}

    def note(self, groupe, cle, v):
        """0..100 : part des joueurs du groupe sous v (les égalités comptent pour moitié) ; moins = mieux pour INVERSE."""
        import bisect
        L = self.vals.get(groupe, {}).get(cle) or []
        if len(L) < 30:
            return None
        bas, haut = bisect.bisect_left(L, v), bisect.bisect_right(L, v)
        q = (bas + (haut - bas) / 2) / len(L)
        return round(100 * (1 - q if cle in INVERSE else q))

    def lignes(self, k):
        """{'armes': [...], 'coince': [...], 'moment': [...], 'femme': bool} ; chaque ligne (cle, note|None, valeur, détail)."""
        if not k or not self.R:
            return None
        fem = k in self.R.femmes
        gr = 'f' if fem else 'h'
        hautes, basses = [], []
        for cle, (a, n) in (self.res.get(k) or {}).items():
            if n >= MIN[cle]:
                v = a / n
                x = self.note(gr, cle, v)
                if x is not None:
                    (hautes if x >= HAUT else basses if x <= BAS else []).append((cle, x, round(100 * v), n))
        t = ((self.P.get(k) or {}).get('tout') or {})
        if (t.get('m') or 0) >= MIN['saison']:
            for cle in SAISON:
                if t.get(cle) is None:
                    continue
                v = float(t[cle])
                x = self.note(gr, cle, v)
                if x is not None:
                    (hautes if x >= HAUT else basses if x <= BAS else []).append((cle, x, v, t['m']))
        hautes.sort(key=lambda r: -r[1])
        basses.sort(key=lambda r: r[1])
        # la surface : la plus forte et la plus faible, comparées au reste
        S = self.surf.get(k) or {}
        tot = [sum(v[0] for v in S.values()), sum(v[1] for v in S.values())]
        sp, sm = None, None
        for s, (g, n) in S.items():
            r = (tot[0] - g, tot[1] - n)
            if n < MIN_SURFACE or r[1] < MIN_SURFACE:
                continue
            ecart = g / n - r[0] / r[1]
            item = ('surf', s, round(100 * g / n), n, round(100 * r[0] / r[1]), ecart)
            if ecart >= ECART_SURFACE and (sp is None or ecart > sp[5]):
                sp = item
            if ecart <= -ECART_SURFACE and (sm is None or ecart < sm[5]):
                sm = item
        armes = ([sp] if sp else []) + hautes[:MAX_ARMES - (1 if sp else 0)]
        coince = ([sm] if sm else []) + basses[:MAX_COINCE - (1 if sm else 0)]
        H = [x for x in (self.R.hist.get(k) or []) if x[1] in NIVEAUX + ('I',)]
        moment = []
        if len(H) >= 5:
            d10 = H[:10]
            moment.append(('forme', sum(int(x[7]) for x in d10), ' '.join('V' if x[7] else 'D' for x in d10), d10[0][0]))
        an = str(self.jour.year)
        sa = [x for x in H if x[0][:4] == an]
        if len(sa) < 5:
            an = str(self.jour.year - 1)
            sa = [x for x in H if x[0][:4] == an]
        if sa:
            v = sum(int(x[7]) for x in sa)
            moment.append(('saison', an, v, len(sa) - v))
        if not (armes or coince or moment):
            return None
        return {'armes': armes, 'coince': coince, 'moment': moment, 'femme': fem}


def _nb(v, L, d=0):
    t = f'{v:.{d}f}'
    return t.replace('.', ',') if L == 'fr' else t


def _texte(r, L):
    """(titre, détail, note|None) d'une ligne."""
    X = T[L]
    if r[0] == 'surf':
        s = X['surf'][r[1]]
        cote = '+' if r[5] > 0 else '-'
        return X['surf' + cote].format(s=s), X['surf_d'].format(p=r[2], s=s, n=r[3], q=r[4]), None
    cle, note, v = r[0], r[1], r[2]
    plus, moins, d = X['l'][cle]
    titre = plus if note >= HAUT else moins
    val = _nb(v, L, 1) if cle in ('ac', 'df') else (str(round(v)))
    return titre, d.format(v=val), note


def donnees(l, L):
    """Ce que lit la page Comparer : {'armes': [[titre, détail, note]], 'coince': [...]}."""
    if not l:
        return {}
    return {'armes': [list(_texte(r, L)) for r in l['armes']], 'coince': [list(_texte(r, L)) for r in l['coince']]}


def bloc(l, L):
    """L'encadré HTML (vide sans rien à dire)."""
    if not l:
        return ''
    import json
    X = T[L]
    e = lambda s: html.escape(str(s), quote=True)  # noqa: E731

    def li(r, signe):
        titre, det, note = _texte(r, L)
        n = (f'<b class="adn-n adn-{"p" if signe == "+" else "m"}">{note}<small>/100</small></b>' if note is not None else '')
        return (f'<li class="adn-li"><span class="adn-s adn-{"p" if signe == "+" else "m"}">{"+" if signe == "+" else "−"}</span>'
                f'<span class="adn-t"><b>{e(titre)}</b><br><small>{e(det)}</small></span>{n}</li>')

    h = ''
    if l['armes']:
        h += f'<p class="fj-t">{e(X["armes"])}</p><ul class="adn-l">{"".join(li(r, "+") for r in l["armes"])}</ul>'
    if l['coince']:
        h += f'<p class="fj-t">{e(X["coince"])}</p><ul class="adn-l">{"".join(li(r, "-") for r in l["coince"])}</ul>'
    if not (l['armes'] or l['coince']):
        h += f'<p>{e(X["rien"])}</p>'
    m = []
    for r in l['moment']:
        if r[0] == 'forme':
            sq = r[2] if L == 'fr' else r[2].replace('V', 'W').replace('D', 'L')
            dj = f'{r[3][8:10]}/{r[3][5:7]}/{r[3][:4]}' if L == 'fr' else r[3]
            m.append(f'<li class="adn-li"><span class="adn-t"><b>{e(X["forme"].format(v=r[1]))}</b><br><small>{e(X["forme_d"].format(s=sq, d=dj))}</small></span></li>')
        else:
            p = round(100 * r[2] / max(r[2] + r[3], 1))
            m.append(f'<li class="adn-li"><span class="adn-t"><b>{e(X["saison"].format(a=r[1], v=r[2], d=r[3]))}</b><br><small>{e(X["saison_d"].format(p=p))}</small></span></li>')
    if m:
        h += f'<p class="fj-t">{e(X["moment"])}</p><ul class="adn-l">{"".join(m)}</ul>'
    qui = X['qui_f'] if l['femme'] else X['qui_h']
    js = json.dumps(donnees(l, L), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    return (f'<style>{CSS}</style><section class="panel adn"><h2>🧬 {e(X["titre"])}</h2>{h}<p class="sub" style="margin-top:8px"><small>'
            f'{e(X["note"].format(qui=qui))}</small></p><script type="application/json" id="fj-adn">{js}</script></section>')


CSS = ('.adn-l{list-style:none;margin:0 0 10px;padding:0}.adn-li{display:flex;gap:10px;align-items:center;padding:8px 0;'
       'border-bottom:1px solid var(--line)}.adn-li:last-child{border-bottom:0}.adn-s{flex:0 0 26px;height:26px;border-radius:50%;'
       'display:flex;align-items:center;justify-content:center;font-weight:800}.adn-s.adn-p{background:rgba(46,204,113,.18);color:#2ecc71}'
       '.adn-s.adn-m{background:rgba(255,79,110,.18);color:#ff4f6e}.adn-t{flex:1}.adn-n{font-size:1.25rem;white-space:nowrap}'
       '.adn-n small{font-size:.7rem;opacity:.7}.adn-n.adn-p{color:#2ecc71}.adn-n.adn-m{color:#ff4f6e}')
