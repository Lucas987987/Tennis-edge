"""801 : prévisions NBA préparées (basket/nba/previsions_nba.py) — tests rapides, hors réseau, sur des données
fabriquées : forme du document identique à celle de l'Europe pour les clés que lit la page, rien sous site/ tant que
PUBLIER_NBA est faux, règle des matchs offerts de l'Europe, aucun mot interdit."""
import datetime as dt
import json
import pathlib
import re
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'tests'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import test_basket_nba_fantome_801 as T  # noqa: E402 — la fabrique de données
import etude_nba as E  # noqa: E402
import fantome_nba as F  # noqa: E402
import modele_nba as V  # noqa: E402
import previsions_nba as N  # noqa: E402

PE = N.PE
NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
          'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation']
_CACHE = {}


def monde(tmp_path_factory=None):
    """Un petit monde fabriqué, construit une fois : 240 matchs joués, 3 à venir (BOS joue deux fois), un rapport du jour."""
    if _CACHE:
        return _CACHE
    import tempfile
    brut = T.brut_fabrique(240)
    M = T.charger(tempfile.mkdtemp(prefix='nba801_'), brut)
    dernier = T.fin_des_matchs(brut)
    jour = (dernier + dt.timedelta(days=1)).date().isoformat()
    lendemain = (dernier + dt.timedelta(days=2)).date().isoformat()
    maintenant = dt.datetime.fromisoformat(f'{jour}T22:50:00+00:00')
    A = [{'id': '9000', 'date': f'{jour}T23:30Z', 'dom': 'BOS', 'ext': 'NY', 'saison': 2026, 'type': 'reguliere', 'etoiles': False},
         {'id': '9001', 'date': f'{jour}T23:59Z', 'dom': 'DEN', 'ext': 'LAL', 'saison': 2026, 'type': 'reguliere', 'etoiles': False},
         {'id': '9002', 'date': f'{lendemain}T23:30Z', 'dom': 'MIA', 'ext': 'BOS', 'saison': 2026, 'type': 'reguliere', 'etoiles': False}]
    Rp = {jour: T.rapport(jour, [('BOS', 'Joueur BOSa', 'Out'), ('BOS', 'Joueur BOSc', 'Doubtful'), ('NY', 'Joueur NYb', 'Questionable'),
                                 ('NY', 'Joueur NYd', 'Probable'), ('NY', 'Inconnu Total', 'Out')])}
    doc = sans_correction_914(N.construire, M, A, Rp, maintenant)
    _CACHE.update(brut=brut, M=M, A=A, R=Rp, maintenant=maintenant, jour=jour, doc=doc)
    return _CACHE


def sans_correction_914(fn, *a, **k):
    """914 : le % de base (sans la correction par les joueurs), pour vérifier le calcul de 801 tel quel."""
    orig = N.force_joueurs_b
    N.force_joueurs_b = lambda chemin=None: None
    try:
        return fn(*a, **k)
    finally:
        N.force_joueurs_b = orig


def textes(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            yield from textes(v)
    elif isinstance(x, list):
        for v in x:
            yield from textes(v)


# ------------------------------------------------------------------------------------------------- forme
def test_memes_cles_que_l_europe():
    doc = json.loads(json.dumps(monde()['doc']))                       # passe par JSON : tout est sérialisable
    src = (R / 'basket' / 'previsions.py').read_text(encoding='utf-8')
    retour = src[src.index("    return {'genere_le'"):src.index('def main(argv)')]
    europe = set(re.findall(r"'(\w+)': ", retour)) - {'cle', 'libelle', 'retenue'}
    assert {'stats', 'matchs', 'equipes', 'classements', 'bilan', 'joueurs', 'questions', 'questions2', 'questions_comp',
            'series', 'fiabilite', 'reperes', 'saison', 'genere_le'} <= europe
    assert europe <= set(doc), europe - set(doc)
    assert doc['comp'] == 'N' and doc['en_rodage'] is True and doc['saison'] == 2026
    # les 18 statistiques de l'Europe, dans le même ordre, avec ses libellés
    assert NOMS18 == list(PE.EJ.NOMS) == [x['cle'] for x in doc['stats']]
    assert all(set(x) == {'cle', 'libelle', 'retenue'} and x['libelle'] == PE.LIBELLES[x['cle']] for x in doc['stats'])
    assert doc['stats_nba']['sans_donnee'] == ['fautes_provoquees', 'evaluation']
    assert doc['stats_nba']['absentes_de_s'] == ['t2_tentes', 'fautes_provoquees', 'evaluation']   # 1168 : ligne 2 points
    assert [x['cle'] for x in doc['stats_nba']['plus']] == ['tirs_reussis', 'tirs_tentes']
    # comp 'N' partout
    assert all(m['comp'] == 'N' and m['id'].startswith('N2026_') for m in doc['matchs'])
    assert all(k.startswith('N:') for k in doc['equipes']) and all(k.startswith('N:') and j['comp'] == 'N' for k, j in doc['joueurs'].items())
    assert set(doc['classements']) == {'N'} and set(doc['bilan']) == {'N'} and set(doc['questions_comp']) == {'N'}
    assert doc['questions'] == {} and doc['questions2'] == {} and doc['series'] == {}
    assert isinstance(doc['reperes']['N']['terrain_pts'], float) and 0 < doc['reperes']['N']['terrain_pts'] < 8


def test_match_a_venir():
    c = monde()
    doc = c['doc']
    av = {m['id']: m for m in doc['matchs'] if m['statut'] == 'a_venir'}
    assert set(av) == {'N2026_9000', 'N2026_9001', 'N2026_9002'}
    m = av['N2026_9000']
    for k in ('id', 'comp', 'date', 'heure', 'tour', 'statut', 'dom', 'ext', 'debut', 'p_dom', 'score_dom', 'score_ext', 'joueurs'):
        assert k in m, k
    assert m['en_rodage'] is True and m['dom'] == {'code': 'BOS', 'nom': 'Boston Celtics'} and m['ext']['nom'] == 'New York Knicks'
    assert m['debut'] == c['A'][0]['date'] and m['date'] == c['jour'] and re.fullmatch(r'\d\d:\d\d', m['heure']) and m['tour'] == 'RS'
    assert 0 < m['p_dom'] < 100 and 60 < m['score_ext'] < 160 and set(m['joueurs']) == {'dom', 'ext'}
    assert all(mm['en_rodage'] is True and 'pd' not in mm for mm in av.values())
    # absents : {dom: [[id, nom, statut, raison]], ext: […]} — Out et Doubtful ; incertains : Questionable ; Probable : rien
    # 1075 : la raison est traduite dans le fichier public (« Injury/Illness - essai » : non reconnue → « blessure »)
    assert m['absents']['dom'] == [['N:BOS0', 'Joueur BOSa', 'Out', 'blessure', 'injury'], ['N:BOS2', 'Joueur BOSc', 'Doubtful', 'blessure', 'injury']]
    assert m['absents']['ext'] == [[None, 'Inconnu Total', 'Out', 'blessure', 'injury']]
    assert m['incertains'] == {'dom': [], 'ext': [['N:NY1', 'Joueur NYb', 'Questionable', 'blessure', 'injury']]}
    assert m['avec_absences'] is True and m['rapport']['heure_ny'] == 17 * 60 + 30
    ids = [j['id'] for j in m['joueurs']['dom']]
    assert 'N:BOS0' not in ids and 'N:BOS2' not in ids and len(ids) == 6                  # les absents annoncés ne sont pas « probables »
    ny = {j['id']: j for j in m['joueurs']['ext']}
    assert ny['N:NY1'].get('incertain') == 1 and 'incertain' not in ny['N:NY3'] and len(ny) == 8
    # un seul % : vivant + absences si le rapport est là, sinon vivant
    rj = F.rejouer_tout(c['M'], c['R'])
    f = F.preparer_a_venir(c['A'], c['maintenant'])
    pa = V.prevoir(rj['absences'][1], f[0], c['R'][c['jour']])
    import etude_residu_nba as RES                         # 1251 : le % publié porte le décalage « réelles − attendues »
    d_ = RES.decalage_courant(c['M'], rj['vivant'][0]['p'], f[0]['saison'], f[0]['dom'], f[0]['ext'], RES.reglage_retenu())
    assert m['p_dom'] == RES.decaler(pa['p_dom'], d_) and pa['rapport_utilise'] and pa['absents_comptes']['BOS']
    # (ici aucun rapport passé : la garde 801 tient encore les coefficients des absences à 0, le % est celui du vivant)
    assert pa['absences_actives'] is False and pa['p_dom'] == V.prevoir(rj['vivant'][1], f[0])['p_dom']
    sans = av['N2026_9002']                                                                  # lendemain : pas de rapport
    d2 = RES.decalage_courant(c['M'], rj['vivant'][0]['p'], f[2]['saison'], f[2]['dom'], f[2]['ext'], RES.reglage_retenu())
    assert sans['avec_absences'] is False and sans['p_dom'] == RES.decaler(V.prevoir(rj['vivant'][1], f[2])['p_dom'], d2)
    assert sans['absents'] == {'dom': [], 'ext': []} and sans['rapport'] is None
    assert len(sans['joueurs']['ext']) == 8                                                  # BOS au complet : son 2e match ne voit pas le 1er
    # sans rapport du tout : le même document, avec le % du modèle vivant
    doc0 = sans_correction_914(N.construire, c['M'], c['A'], {}, c['maintenant'])
    m0 = next(x for x in doc0['matchs'] if x['id'] == 'N2026_9000')
    assert m0['avec_absences'] is False and m0['p_dom'] == RES.decaler(V.prevoir(rj['vivant'][1], f[0])['p_dom'], d_) and len(m0['joueurs']['dom']) == 8


def test_joueurs_et_statistiques():
    c = monde()
    doc = c['doc']
    m = next(x for x in doc['matchs'] if x['id'] == 'N2026_9001')
    regles = N.regles_nba()
    algo = {s for s, x in regles['stats'].items() if x['algo']}
    assert len(algo) == 16 and len(regles['stats']) == 16          # 913 : les 16 retenues par l'étude v2
    assert {s for s, x in N.regles_nba(chemin_v2=False)['stats'].items() if x['algo']} and \
        len({s for s, x in N.regles_nba(chemin_v2=False)['stats'].items() if x['algo']}) == 10
    for j in m['joueurs']['dom'] + m['joueurs']['ext']:
        assert j['id'].startswith('N:') and set(j) >= {'id', 'nom', 's', 'presence', 'h2h'}
        s = j['s']
        assert set(s) == set(E.NOMS_STATS) | {'t2_reussis'}               # les 16 de l'étude NBA (+ 2 points, 1168)…
        assert not {'t2_tentes', 'fautes_provoquees', 'evaluation'} & set(s)    # … jamais une stat sans valeur jugée
        t2 = s.pop('t2_reussis')                                          # 1168 : [centre, bas 80, haut 80, 1]
        assert len(t2) in (4, 6) and t2[3] == 1 and t2[1] <= t2[2]   # 1175 : 6 avec la fourchette 50 and isinstance(j.get('t', {}).get('t2_reussis'), list)
        for k, v in s.items():
            assert len(v) == 6 and v[3] == int(k in algo), (k, v)
            assert 0 <= v[1] <= v[4] <= v[5] <= v[2] and v[1] <= v[0] + 0.05 and v[0] - 0.05 <= v[2], (k, v)
        assert j['presence'][1] == N.ROTATION_N and 1 <= j['presence'][0] <= N.ROTATION_N
        assert all(len(h) == 2 + 18 and h[1] in ('D', 'E') and h[-1] is None and h[-2] is None for h in j['h2h']) and j['h2h']
    L = [j['s']['minutes'][0] for j in m['joueurs']['dom']]
    assert L == sorted(L, reverse=True)
    # 795 seul (chemin_v2=False) : valeur du candidat (10 stats) ou moyenne de la saison (6 stats)
    d795 = N.construire(c['M'], c['A'], c['R'], c['maintenant'], regles=N.regles_nba(chemin_v2=False))
    m = next(x for x in d795['matchs'] if x['id'] == 'N2026_9001')
    assert all('c' not in j and 'td' not in j for j in m['joueurs']['dom'])
    j = m['joueurs']['dom'][0]
    pid = j['id'][2:]
    lignes = [x for mm in c['M'] for code in (mm['dom'], mm['ext']) for x in mm['joueurs'][code] if x[0] == pid]
    assert abs(j['s']['lf_reussis'][0] - np.mean([x[9] for x in lignes])) < 0.051 and j['s']['lf_reussis'][3] == 0
    assert abs(j['s']['contres'][0] - np.mean([x[16] for x in lignes])) < 0.051
    # joueurs de la saison : jeux = [date, adversaire, 'D'|'E', 18 valeurs dans l'ordre de l'Europe]
    P = doc['joueurs'][j['id']]
    assert set(P) == {'nom', 'comp', 'equipe', 'equipe_nom', 'jeux'} and P['equipe'] == 'DEN' and P['equipe_nom'] == 'Denver Nuggets'
    assert 1 <= len(P['jeux']) <= N.JEUX_N and P['jeux'][0][0] >= P['jeux'][-1][0]
    g, x = P['jeux'][0], lignes[-1]
    assert len(g) == 21 and g[2] in ('D', 'E') and g[3:] == [x[3], x[4], x[5] - x[7], x[6] - x[8], x[7], x[8], x[9], x[10], x[11], x[12],
                                                           x[13], x[14], x[15], x[17], x[16], x[18], None, None]
    assert N.valeurs18(x) == g[3:] and len(N.valeurs18(x)) == len(NOMS18)


def test_fourchettes_toujours_ordonnees():
    regles = N.regles_nba()
    for s, x in regles['stats'].items():
        haut = x['fourchettes']['bornes'][-1] * 1.6 + 1
        for c in np.linspace(0, haut, 160):
            v = N.ligne_stat(x, float(c))
            assert len(v) == 6 and 0 <= v[1] <= v[4] <= v[5] <= v[2] and v[3] == int(x['algo']), (s, c, v)
    # un cas au bord (fourchette « 1 fois sur 2 » plus étroite qu'un dixième)
    x = {'algo': False, 'affiche_50': True, 'fourchettes': {'bornes': [1.0], 'quantiles': [[-0.18, -0.14, -0.14, 0.8], [-1, -0.5, 0.5, 1]]}}
    assert N.ligne_stat(x, 0.2) == [0.2, 0.1, 1.0, 0, 0.1, 0.1]


def test_match_joue_equipes_classements_bilan():
    c = monde()
    doc = c['doc']
    finis = [m for m in doc['matchs'] if m['statut'] == 'termine']
    assert finis and all(m['date'] >= (dt.date.fromisoformat(c['jour']) - dt.timedelta(days=N.JOURS_FINIS)).isoformat() for m in finis)
    m = finis[-1]
    assert {'pd', 'pe', 'p_dom', 'score_dom', 'score_ext'} <= set(m) and m['en_rodage'] is True and 'absents' not in m
    j = m['joueurs']['dom'][0]
    assert len(j['r']) == 18 and j['r'][-2:] == [None, None] and set(j['s']) - {'t2_reussis'} == set(E.NOMS_STATS) and 'presence' not in j
    # le % d'un match joué est celui d'AVANT le match (rejeu), pas un % refait après coup
    rj = F.rejouer_tout(c['M'], c['R'])
    i = next(k for k, mm in enumerate(c['M']) if f"N2026_{mm['id']}" == m['id'])
    assert m['p_dom'] == round(100 * float(rj['vivant'][0]['p'][i]), 1)
    e = doc['equipes']['N:BOS']
    assert set(e) == {'nom', 'v', 'd', 'pour', 'contre', 'n', 'vd', 've', 'der'} and e['nom'] == 'Boston Celtics'
    assert e['v'] + e['d'] == e['n'] == sum(e['vd']) + sum(e['ve']) and len(e['der']) == 5 and len(e['der'][0]) == 5
    G = doc['classements']['N']
    assert [g['groupe'] for g in G] == ['Est', 'Ouest'] and all(set(g) == {'phase', 'groupe', 'lignes'} for g in G)
    assert {l[0] for l in G[0]['lignes']} == {'BOS', 'NY', 'MIA', 'TOR'} and {l[0] for l in G[1]['lignes']} == {'DEN', 'LAL'}
    assert all(len(l) == 4 for g in G for l in g['lignes'])
    pct = [l[1] / (l[1] + l[2]) for l in G[0]['lignes']]
    assert pct == sorted(pct, reverse=True)
    assert all(V.LIEUX[c_][2] == ('E' if k == 0 else 'O') for k, g in enumerate(G) for c_ in (l[0] for l in g['lignes']))
    b = doc['bilan']['N']
    assert b['n'] == 240 and 0.4 * b['n'] < b['ok'] <= b['n']


def test_tables_au_moins_n_lues_par_la_page():
    Q = monde()['doc']['questions_comp']['N']
    with open(R / 'basket' / 'nba' / 'etude_nba.json', encoding='utf-8') as f:
        J = json.load(f)['joueurs']['stats']
    assert Q['contres']['loi'] == 'empirique_decalee'                             # 918 : table décalée jugée sur 2026-27
    assert Q.pop('t2_reussis')['loi'] == 'empirique'                               # 1168 : repli de la ligne 2 points
    Q = {k: v for k, v in Q.items() if k != 'contres'}
    assert 'tirs_tentes' not in Q and len(Q) == 14 and set(Q) <= set(E.NOMS_STATS)   # 913
    with open(R / 'basket' / 'nba' / 'etude_joueurs_v2_nba.json', encoding='utf-8') as f:
        W2 = json.load(f)['stats']

    def page(T_, att, n):                    # algo/basket.html, pAuMoinsStat, loi « empirique »
        n = int(np.ceil(n))
        if n <= 0:
            return 1.0
        v = lambda t: t[n] if n < len(t) else 0.0
        if att <= T_[0][0]:
            return v(T_[0])
        for a, b in zip(T_, T_[1:]):
            if att <= b[0]:
                return v(a) + (v(b) - v(a)) * (att - a[0]) / (b[0] - a[0])
        return v(T_[-1])

    for s, x in Q.items():
        assert set(x) == {'loi', 'table'} and x['loi'] == 'empirique'
        assert W2[s]['retenu'] and W2[s]['table_jugee']['calibree'] and monde()['doc']['questions_centre']['N'][s] == 1
        T0 = W2[s]['table']
        assert [r[0] for r in x['table']] == T0['centres'] and all(r[1:] == p for r, p in zip(x['table'], T0['au_moins']))
        for att in (0.0, T0['centres'][0], 0.37 * T0['centres'][-1], T0['centres'][-1] + 3):
            for n in (1, 2, 5, 60):
                assert abs(page(x['table'], att, n) - float(E.proba_au_moins(T0, np.array([att]), np.array([n]))[0])) < 1e-9, (s, att, n)
    F_ = monde()['doc']['fiabilite']
    assert F_['en_rodage'] is True and set(F_['equipes']) == {'N'} and F_['equipes']['N']['n'] >= 1000
    assert all(set(t) == {'de', 'a', 'n', 'annonce', 'reel'} for t in F_['equipes']['N']['tranches']) and F_['equipes']['N']['tranches'][0]['de'] == 50
    assert sum(t['n'] for t in F_['equipes']['N']['tranches']) == F_['equipes']['N']['n']
    assert 75 <= F_['joueurs']['couverture_min'] <= F_['joueurs']['couverture_max'] <= 85 and len(F_['joueurs']['calibrees']) == 14


# ------------------------------------------------------------------------------------------------- suivi, offerts, libre
def test_suivi_fige_avant_le_match_et_bilan_direct():
    c = monde()
    doc = json.loads(json.dumps(c['doc']))
    t = F.iso(c['maintenant'])
    S = N.suivre(doc, {}, t, None)
    assert set(S) == {'N2026_9000', 'N2026_9001', 'N2026_9002'} and doc['bilan_direct'] == {'depuis': None}
    x0 = {k: v for k, v in S['N2026_9000'].items() if k not in ('joueurs', 'joueurs_fige_le')}   # 920 : + projections figées
    assert x0 == {'comp': 'N', 'debut': c['A'][0]['date'], 'p_dom': S['N2026_9000']['p_dom'], 'fige_le': t, 'avec_absences': True}
    assert S['N2026_9000']['joueurs_fige_le'] == t and all('points' in P for P in S['N2026_9000']['joueurs'].values())
    # le match a commencé : son % ne bouge plus, même si le document en propose un autre ; joué : résultat noté
    apres = F.iso(c['maintenant'] + dt.timedelta(hours=2))
    doc2 = json.loads(json.dumps(doc))
    m = next(x for x in doc2['matchs'] if x['id'] == 'N2026_9000')
    fige = S['N2026_9000']['p_dom']
    m['p_dom'] = 99.0
    S2 = N.suivre(doc2, S, apres, None)
    assert S2['N2026_9000']['p_dom'] == fige and S2['N2026_9000']['fige_le'] == t
    m.update(statut='termine', pd=120, pe=101)
    S3 = N.suivre(doc2, S2, apres, None)
    assert (S3['N2026_9000']['pd'], S3['N2026_9000']['pe']) == (120, 101) and m['p_publie'] == fige
    assert doc2['bilan_direct'] == {'depuis': None, 'N': {'n': 1, 'ok': int(fige >= 50), 'annonce': max(fige, round(100 - fige, 1))}}
    # avec une date de lancement : rien n'est figé avant elle
    assert N.suivre(json.loads(json.dumps(doc)), {}, t, '2099-01-01') == {}
    d = json.loads(json.dumps(doc))
    N.suivre(d, {}, t, '2026-10-01')
    assert d['bilan_direct']['depuis'] == '2026-10-01'


def test_deux_offerts_regle_de_l_europe_et_version_libre():
    c = monde()
    doc = json.loads(json.dumps(c['doc']))
    t = F.iso(c['maintenant'])
    S = N.suivre(doc, {}, t, None)
    offerts = PE.offerts_stables(doc, S, t)
    assert offerts == PE.choisir_offerts(doc, t) and len(offerts) == PE.N_OFFERTS == 2
    assert set(offerts) == {'N2026_9000', 'N2026_9001'}                       # les deux du prochain jour de match
    # la règle fixe : la plus belle affiche d'abord (somme des % de victoires des deux équipes), jamais le % de l'algo
    niv = lambda m: sum(doc['equipes'][f"N:{m[k]['code']}"]['v'] / doc['equipes'][f"N:{m[k]['code']}"]['n'] for k in ('dom', 'ext'))
    par_id = {m['id']: m for m in doc['matchs']}
    assert niv(par_id[offerts[0]]) >= niv(par_id[offerts[1]])
    jour_offert = PE.jour_paris(par_id[offerts[0]]['debut'])
    plus_tard = PE.offerts_stables(doc, S, F.iso(c['maintenant'] + dt.timedelta(hours=3)))     # les deux matchs ont commencé
    assert S['_offerts'][jour_offert] == offerts and plus_tard[:2] == offerts                  # gardés toute la journée
    L = N.version_libre(doc, offerts, t)
    assert L['acces'] == 'libre' and 'acces' not in doc
    for m in L['matchs']:
        if m['statut'] != 'a_venir' or m['id'] in offerts:
            assert 'verrou' not in m and 'p_dom' in m
            continue
        assert m['verrou'] is True and m['joueurs'] == {'dom': [], 'ext': []} and m['en_rodage'] is True
        assert not {'p_dom', 'score_dom', 'score_ext', 'absents', 'incertains', 'rapport', 'avec_absences'} & set(m)
    assert sum(1 for m in L['matchs'] if m.get('verrou')) == 1
    assert L['joueurs'] == doc['joueurs'] and L['equipes'] == doc['equipes']


# ------------------------------------------------------------------------------------------------- publication
def lancer(monkeypatch, capsys, tmp_path, r2=None):
    c = monde()
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    if r2 is not None:
        monkeypatch.setattr(F, 'coffre', lambda: r2)
    d = pathlib.Path(T.ecrire_brut(tmp_path / 'brut', c['brut']))
    (d / 'a_venir.json').write_text(json.dumps({'matchs': c['A']}), encoding='utf-8')
    (tmp_path / 'bl').mkdir(exist_ok=True)
    sortie = tmp_path / 'sortie' / 'apercu.json'
    assert N.main([str(sortie), '--brut', str(d), '--blessures', str(tmp_path / 'bl')], c['maintenant']) == 0
    return sortie, capsys.readouterr().out


def test_publier_nba_faux_rien_sous_site(monkeypatch, capsys, tmp_path):
    # 807 : la NBA est lancée (PUBLIER_NBA vrai, 09/12/2026) ; ce test vérifie toujours le mode aperçu
    monkeypatch.setattr(N, 'PUBLIER_NBA', False)
    monkeypatch.setattr(N, 'LANCEMENT_NBA', '')
    assert N.cles() == ('prive/nba/apercu_nba.json', 'prive/nba/apercu_nba_libre.json', 'prive/nba/apercu_nba_suivi.json', False)
    assert N.cles(True, '') == N.cles() == N.cles(False, '2027-01-05')              # il faut les DEUX pour publier
    assert N.cles(True, '2027-01-05') == ('site/algo/nba.json', 'site/algo/nba_libre.json', 'site/algo/nba_suivi.json', True)
    r2 = T.FauxR2()
    sortie, journal = lancer(monkeypatch, capsys, tmp_path, r2)
    assert sorted(r2.objets) == ['prive/nba/apercu_nba.json', 'prive/nba/apercu_nba_compte.json', 'prive/nba/apercu_nba_libre.json',
                                 'prive/nba/apercu_nba_suivi.json', 'prive/nba/debuts.json']   # 846 : + la version « compte gratuit » ; 894 : + les heures de début
    assert not any(k.startswith('site/') for k in r2.objets) and not sortie.parent.exists()
    doc, libre = json.loads(r2.objets['prive/nba/apercu_nba.json']), json.loads(r2.objets['prive/nba/apercu_nba_libre.json'])
    assert doc['apercu'] is True and doc['bilan_direct'] == {'depuis': None} and libre['acces'] == 'libre'
    assert sum(1 for m in doc['matchs'] if m.get('offert')) == 2 and sum(1 for m in libre['matchs'] if m.get('verrou')) == 1
    assert 'rien de publié' in journal and journal.count('Prévisions NBA') == 2
    assert not T.UN_POURCENT.search(journal) and not T.INTERDITS.search(journal.lower())
    # une écriture privée refuse toute clé publique
    try:
        F.ecrire_json(r2, N.CLE_R2, 'x', {}, prive=True)
        assert False
    except ValueError:
        pass
    # second passage : le suivi privé est relu, les offerts du jour restent les mêmes
    offerts = json.loads(r2.objets['prive/nba/apercu_nba_suivi.json'])['_offerts']
    lancer(monkeypatch, capsys, tmp_path, r2)
    assert json.loads(r2.objets['prive/nba/apercu_nba_suivi.json'])['_offerts'] == offerts and len(r2.objets) == 5   # 846 : + compte ; 894 : + heures de début


def test_sans_r2_fichiers_locaux(monkeypatch, capsys, tmp_path):
    sortie, journal = lancer(monkeypatch, capsys, tmp_path)
    d = sortie.parent
    assert sorted(p.name for p in d.iterdir()) == ['apercu.json', 'apercu_compte.json', 'apercu_debuts.json', 'apercu_fiche.json', 'apercu_fiche_libre.json',
                                                   'apercu_jeux.json', 'apercu_libre.json', 'apercu_plus.json', 'apercu_suivi.json']   # 846 ; 894 ; 942 ; 1067 : fiche joueur
    doc = json.loads(sortie.read_text(encoding='utf-8'))
    assert len([m for m in doc['matchs'] if m['statut'] == 'a_venir']) == 3 and 'fichier local' in journal
    # a_venir.json absent : le document se fait quand même (matchs joués seulement)
    (tmp_path / 'brut' / 'a_venir.json').unlink()
    assert N.main([str(sortie), '--brut', str(tmp_path / 'brut'), '--blessures', str(tmp_path / 'bl')], monde()['maintenant']) == 0
    doc = json.loads(sortie.read_text(encoding='utf-8'))
    assert doc['matchs'] and all(m['statut'] == 'termine' for m in doc['matchs'])


def test_aucun_mot_interdit_dans_les_textes():
    doc = monde()['doc']
    for t in textes(doc):
        assert not T.INTERDITS.search(t.lower().replace('new york', '')), t
    src = (R / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')
    assert not T.INTERDITS.search(src.replace("def paris(", '').replace(' paris(m', '').replace('Europe/Paris', '').replace('de Paris', '').lower())
    assert 'PUBLIER_NBA = True' in src and "LANCEMENT_NBA = '2026-12-09'" in src and not (R / 'site' / 'algo' / 'nba.json').exists()
