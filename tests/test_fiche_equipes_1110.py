"""1110 (21/12/2026, Lucas : « fais le maximum pour avoir toutes les informations possibles et inimaginables. Que tout soit
clair et limpide. ») : l'onglet « Équipes » de la fiche d'un match basket (basket/fiche_equipes.py → algo/basket.html).
Données SYNTHÉTIQUES : rangs, forme, domicile / extérieur, repos, face à ce niveau, avec / sans (moyennes masquées sous
10 matchs), face-à-face, fréquences, version libre (matchs ouverts seulement), paliers affichés seulement s'ils sont
« valide », aucun mot interdit. Sans réseau ; rien n'est écrit dans le dépôt (tmp_path) ; horloge node FIXÉE."""
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import fiche_equipes as FE  # noqa: E402

B = (R / 'algo/basket.html').read_text(encoding='utf-8')
NODE = shutil.which('node')
INTERDITS = r'\b(cotes?|paris?|parier|miser|march[ée]|value|odds|bet|bookmakers?|pinnacle)\b'


def propre(t):
    """Le texte sans « cote juste » / « fair odds » (permis) ni balises, pour chercher les mots interdits."""
    return re.sub(r'<[^>]+>', ' ', t.replace('cote juste', '').replace('fair odds', ''))


# ------------------------------------------------------------------------------------------------ matchs synthétiques
def tot(t2r=20, t2t=40, t3r=10, t3t=30, lfr=15, lft=20, ro=10, rd=25, pas=20, int_=7, bp=13, ctr=3):
    return {'t2r': t2r, 't2t': t2t, 't3r': t3r, 't3t': t3t, 'lfr': lfr, 'lft': lft, 'ro': ro, 'rd': rd, 'pas': pas,
            'int': int_, 'bp': bp, 'ctr': ctr}


def match(date, dom, ext, pd, pe, comp='E', saison=2026, T=None, J=None, reg=True):
    g = {'comp': comp, 'saison': saison, 'date': date, 'dom': dom, 'ext': ext, 'pd': pd, 'pe': pe, 'reg': reg, 'T': None, 'J': J or {}}
    if T:
        g.update({'T': T, 'po': 75.0, 'mn': 40.0})
    return g


def jour(i, mois=11):
    return f'2026-{mois:02d}-{i:02d}'


def ligue():
    """6 équipes A..F, chacune 10 matchs avec feuille ; A gagne tout (+10), F perd tout ; A tire très bien à 3 pts."""
    G, k = [], 1
    codes = 'ABCDEF'
    force = {c: 6 - i for i, c in enumerate(codes)}
    for tour in range(2):
        for i, a in enumerate(codes):
            for b in codes[i + 1:]:
                dom, ext = (a, b) if tour == 0 else (b, a)
                pd = 80 + 2 * force[dom]
                pe = 80 + 2 * force[ext]
                if pd == pe:
                    pe -= 1
                T = {dom: tot(t3r=16 if dom == 'A' else 10), ext: tot(t3r=16 if ext == 'A' else 10)}
                G.append(match(jour(1 + k // 3), dom, ext, pd, pe, T=T))
                k += 1
    return G


def test_rangs_sens_et_ex_aequo():
    G = ligue()
    PE = FE.par_equipe(G, 'E', 2026)
    V = FE.mesures(PE, 'E')
    Rg = FE.rangs(V)
    assert Rg['A']['pts'][1] == 1 and Rg['F']['pts'][1] == 6
    assert Rg['A']['pts_c'][1] == 1                      # A encaisse le moins (rang 1 = le moins encaissé)
    assert Rg['F']['pts_c'][1] == 6
    assert Rg['A']['t3'] == [53.3, 1]                    # 16/30
    assert {Rg[c]['t3'][1] for c in 'BCDEF'} == {2}      # ex æquo : même rang
    assert Rg['A']['t3_c'] == [33.3, 1] and Rg['B']['t3_c'] == [37.3, 2]   # défense : rang 1 = la plus faible réussite adverse
    assert V['A']['off'] == round(100 * V['A']['pts'] / 75.0, 1) and V['A']['rythme'] == 75.0


def test_classement_tiers():
    G = ligue()
    PE = FE.par_equipe(G, 'E', 2026)
    ordre = FE.classement(PE)
    assert ordre == list('ABCDEF')
    T, bornes = FE.tiers_de(ordre, 'E')
    assert bornes == [[1, 2], [3, 4], [5, 6]] and T['A'] == 0 and T['C'] == 1 and T['F'] == 2
    T30, b30 = FE.tiers_de([f'X{i:02d}' for i in range(30)], 'N')
    assert b30 == [[1, 10], [11, 20], [21, 30]] and T30['X10'] == 1
    assert FE.niveaux(PE['C'], 'C', T) == [[4, 0], [2, 2], [4, 4]]   # son propre groupe : contre D seulement


def test_forme_lieu_serie_libre():
    G = ligue()
    doc = {'saison': 2026, 'equipes': {f'E:{c}': {'nom': c} for c in 'ABCDEF'},
           'matchs': [{'id': 'E2026_9', 'comp': 'E', 'date': '2026-12-20', 'statut': 'a_venir', 'dom': {'code': 'A'}, 'ext': {'code': 'B'}}]}
    assert FE.enrichir_libre(doc, G, ('E',)) == 6
    a, f = doc['equipes']['E:A']['fe'], doc['equipes']['E:F']['fe']
    assert a['n'] == 10 and a['nr'] == 6 and a['serie'] == 10 and f['serie'] == -10
    assert a['f']['5'][:2] == [5, 5] and a['f']['10'][:2] == [10, 10] and '20' not in a['f']   # 10 matchs : pas de « 20 derniers »
    assert a['lieu']['D'][:2] == [5, 5] and a['lieu']['E'][:2] == [5, 5]
    assert a['r']['pts'][1] == 1 and a['tiers'] == 0 and 'repos' not in a      # le repos : NBA seulement
    ff = doc['matchs'][0]['fe']['ff']
    assert ff['n'] == 2 and ff['v'] == 2 and ff['s'] == [2, 2] and ff['depuis'] == 2026 and len(ff['der']) == 2
    assert doc['fe_regles']['E']['bornes'] == [[1, 2], [3, 4], [5, 6]]


def test_face_a_face_dix_dernieres_toutes_saisons():
    G = [match(f'{2010 + i}-01-10', 'A' if i % 2 else 'B', 'B' if i % 2 else 'A', 90 + i, 80, saison=2009 + i, comp='E' if i % 3 else 'U')
         for i in range(14)]
    G.append(match('2026-12-30', 'A', 'B', 70, 90))                           # après le match du jour : ignoré
    ff = FE.face_a_face(G, 'A', 'B', '2026-12-20', ('E', 'U'), 2026)
    assert ff['n'] == 14 and ff['depuis'] == 2009 and len(ff['der']) == 10
    assert ff['der'][0][0] == '2023-01-10' and ff['der'][0][2] == 1 and ff['der'][0][3] == 103   # le plus récent d'abord, vu de A
    assert ff['der'][-1][0] == '2014-01-10'
    assert FE.face_a_face(G, 'A', 'B', '2026-12-20', ('N',)) is None


def test_repos_nba():
    G = [match('2026-11-01', 'A', 'B', 100, 90, comp='N'), match('2026-11-02', 'A', 'C', 100, 110, comp='N'),
         match('2026-11-05', 'B', 'A', 100, 120, comp='N'), match('2026-11-06', 'C', 'B', 100, 90, comp='N')]
    doc = {'saison': 2026, 'equipes': {'N:A': {}, 'N:B': {}, 'N:C': {}},
           'matchs': [{'id': 'N2026_1', 'comp': 'N', 'date': '2026-11-07', 'statut': 'a_venir', 'dom': {'code': 'A'}, 'ext': {'code': 'C'}}]}
    FE.enrichir_libre(doc, G, ('N',))
    assert doc['equipes']['N:A']['fe']['repos'] == {'0': [1, 0], '2': [1, 1]}     # deux soirs de suite : perdu ; 2 jours : gagné
    assert doc['matchs'][0]['fe']['repos'] == {'dom': 1, 'ext': 0}


def joueurs(presents):
    """[(id, nom, minutes, points, rebonds, passes)] pour les joueurs présents."""
    return [(p, p.upper(), 30.0, 10.0, 5.0, 3.0) for p in presents]


def test_avec_sans_regles():
    L = []
    for i in range(30):
        pres = ['E:p1', 'E:p2']
        if i not in (3, 4, 5):
            pres.append('E:p3')                                     # p3 : 3 matchs manqués → pas de moyenne
        if i >= 10:
            pres.append('E:p4')                                     # p4 : arrivé au 11e match → aucun match « sans »
        if i % 2 == 0:
            pres.append('E:p5')                                     # p5 : 15 manqués → moyennes
        if i < 5:
            pres.append('E:p6')                                     # p6 : parti (dernier match ailleurs)
        L.append(match(jour(1 + i % 28, 10 + i // 28), 'A', 'Z', 90 if i % 3 else 70, 80, J={'A': joueurs(pres), 'Z': joueurs(['E:z'])}))
    dern = {'E:p6': 'Y'}
    out = {x[0]: x for x in FE.avec_sans(L, 'A', annonces={'E:p3'}, dern=dern)}
    assert 'E:p6' not in out                                        # il n'est plus de l'équipe
    p3 = out['E:p3']
    assert p3[2][0] == 27 and len(p3[2]) == 4 and p3[3] == [3, 2]   # « sans » : 3 matchs → bilan seulement, aucune moyenne
    assert out['E:p4'][3] == [0, 0]                                 # avant son arrivée, il n'est pas « absent »
    p5 = out['E:p5']
    assert p5[2][0] == 15 and p5[3][0] == 15 and len(p5[3]) == 4 and p5[3][2] is not None
    assert p5[4] == 15 and p5[5] == 30.0 and p5[6] == 10.0


def test_frequences_et_seuils():
    L = [match(jour(i + 1), 'A', 'B', 100 + d, 100, comp='N') for i, d in enumerate((20, 12, 7, 3, -2, -8, -11, -30))]
    x = FE.frequences(L, 'A', [200, 210], [100, 110])
    assert x['n'] == 8 and x['ec'] == [1, 1, 1, 1, 1, 1, 1, 1]
    assert x['tot'] == [[200, 4], [210, 2]] and x['pts'] == [[100, 4], [110, 2]]
    assert FE.seuils_autour(222.4) == [210, 215, 220, 225, 230]


def test_plus_version_libre_et_attacher():
    G = ligue()
    for g in G:
        g['J'] = {g['dom']: joueurs([f"E:{g['dom']}1", f"E:{g['dom']}2"]), g['ext']: joueurs([f"E:{g['ext']}1"])}
    doc = {'saison': 2026, 'equipes': {f'E:{c}': {'nom': c} for c in 'ABCDEF'}, 'matchs': [
        {'id': 'E2026_1', 'comp': 'E', 'date': '2026-12-20', 'statut': 'a_venir', 'dom': {'code': 'A'}, 'ext': {'code': 'F'}, 'joueurs': {'dom': [], 'ext': []}},
        {'id': 'E2026_2', 'comp': 'E', 'date': '2026-12-20', 'statut': 'a_venir', 'dom': {'code': 'B'}, 'ext': {'code': 'C'}, 'joueurs': {'dom': [], 'ext': []}},
        {'id': 'E2026_3', 'comp': 'E', 'date': '2026-11-01', 'statut': 'termine', 'dom': {'code': 'B'}, 'ext': {'code': 'D'}}]}
    eqm = FE.plus(doc, G, ('E',), profils_par_comp={'E': {'F': ['lent'], 'B': ['lent'], 'C': ['lent']}})
    assert set(eqm) == {'E2026_1', 'E2026_2'}                       # matchs à venir seulement
    x = eqm['E2026_1']
    assert x['adv_tiers'] == {'dom': 2, 'ext': 0} and x['bornes'] == [[1, 2], [3, 4], [5, 6]]
    assert x['niv']['dom'] == [[2, 2], [4, 4], [4, 4]]
    assert x['pro']['dom'] == [['lent', 6, 6]]                      # A contre B, C et F (profil « lent », comme F)
    assert x['ec']['dom']['ec'][:4] == [0, 2, 4, 4] and 'zones' not in x   # sans positions de tirs : pas de zones
    libre = {'matchs': [{'id': 'E2026_1', 'statut': 'a_venir', 'offert': True}, {'id': 'E2026_2', 'statut': 'a_venir', 'verrou': True}]}
    F, FL = FE.attacher({'paquet': 1067, 'j': {'E:x': {}}}, {'paquet': 1067, 'j': {}, 'acces': 'libre'}, eqm, libre)
    assert set(F['eqm']) == {'E2026_1', 'E2026_2'} and set(FL['eqm']) == {'E2026_1'} and F['j'] == {'E:x': {}}
    F2, FL2 = FE.attacher(None, None, eqm, libre)                   # fiche joueur en échec : fiche minimale
    assert F2['j'] == {} and FL2['acces'] == 'libre' and set(FL2['eqm']) == {'E2026_1'}


def test_zones_attaque():
    import zones_tir as ZT
    tirs = [{'equipe': 'A', 'x': 0, 'y': 50, 'valeur': 2, 'reussi': True}] * 6 + [{'equipe': 'A', 'x': 0, 'y': 750, 'valeur': 3, 'reussi': False}] * 4
    Z = FE.zones_attaque('E', tirs, {'A': 2}, {'ok': True, 'verif': {}})
    assert Z['A']['cercle'] == [3.0, 100.0, 60.0] and Z['A']['trois'] == [2.0, 0.0, 40.0] and Z['_raquette']['A'] == 6.0
    assert FE.zones_attaque('E', tirs, {'A': 2}, {'ok': False}) == {} and 'E' not in ZT._CALAGE


def test_branchements_previsions():
    PE = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    PN = (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')
    for t in (PE, PN):
        assert 'FE.enrichir_libre(doc, G_1110' in t and 'FE.attacher(' in t and 'FE_.zones_attaque(' in t
    assert "FE.matchs_europe(M, PJ_1110.poss, PJ_1110.minutes_match)" in PE and 'FE.matchs_nba(M)' in PN
    # la partie gratuite est posée AVANT les versions libre et compte (elle y est donc), la partie Plus APRÈS
    assert PE.index('FE.enrichir_libre(doc, G_1110') < PE.index('libre = version_libre(doc, offerts, maintenant)') < PE.index('FE.attacher(')
    assert PN.index('FE.enrichir_libre(doc, G_1110') < PN.index('libre = version_libre(doc, offerts, quand)') < PN.index('FE.attacher(')
    assert "(E.vue === 'joueur' || (E.vue === 'match' && E.onglet === 'equipes'))" in B
    assert 'carteDirectEquipes(m, dir || dirF) + vueEquipes(m)' in B and '${feVerrou1110(m)}' in B


# ------------------------------------------------------------------------------------------------ page (node)
def donnees_page():
    """Un match NBA à venir (A – F) avec les données gratuites, la partie Plus et des paliers (un bloc valide, un non)."""
    G = []
    codes = 'ABCDEF'
    for tour in range(4):
        for i, a in enumerate(codes):
            for b in codes[i + 1:]:
                dom, ext = (a, b) if tour % 2 == 0 else (b, a)
                pd, pe = 100 + 3 * (6 - codes.index(dom)), 100 + 3 * (6 - codes.index(ext))
                Jd = joueurs([f'N:{dom}1', f'N:{dom}2'] + ([f'N:{dom}3'] if tour else []))
                G.append(match(f'2026-11-{1 + len(G) // 3:02d}', dom, ext, pd, pe, comp='N', T={dom: tot(), ext: tot(t3r=12)},
                               J={dom: Jd, ext: joueurs([f'N:{ext}1', f'N:{ext}2'])}))
    eq = {f'N:{c}': {'nom': f'Equipe {c}', 'v': 0, 'd': 0, 'pour': 100.0, 'contre': 100.0} for c in codes}
    m = {'id': 'N2026_77', 'comp': 'N', 'date': '2026-12-22', 'debut': '2026-12-22T01:00Z', 'statut': 'a_venir', 'offert': True,
         'dom': {'code': 'A', 'nom': 'Equipe A'}, 'ext': {'code': 'F', 'nom': 'Equipe F'}, 'joueurs': {'dom': [], 'ext': []},
         'absents': {'dom': [['N:A3', 'A3', 'Out', '', '']], 'ext': []}, 'incertains': {'dom': [], 'ext': []},
         'paliers': {'regle': 'Règle de test.', 'total': {'ligne_algo': 212.5, 'valide': True, 'seuils': [{'s': 202.5, 'p': 0.8}, {'s': 212.5, 'p': 0.5, 'cj': 2.0}, {'s': 222.5, 'p': 0.2}]},
                     'ecart': {'ligne_algo': 3.5, 'valide': False, 'seuils': [{'s': 3.5, 'p': 0.5}]},
                     'pts_dom': {'ligne_algo': 110.5, 'seuils': [{'s': 110.5, 'p': 0.5}]}}}
    fini = dict(m, id='N2026_78', statut='termine', pd=110, pe=100, paliers=None)
    verrou = {k: v for k, v in m.items() if k not in ('paliers', 'offert')}
    verrou.update({'id': 'N2026_79', 'verrou': True})
    doc = {'saison': 2026, 'equipes': eq, 'matchs': [m, fini, verrou], 'classements': {}}
    FE.enrichir_libre(doc, G, ('N',))
    eqm = FE.plus(doc, G, ('N',))
    return doc, eqm


STUBS = r"""
const _Date = Date, FIXE = _Date.parse('2026-12-21T12:00:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const LANGUE = process.argv[2] || 'fr', EN = LANGUE === 'en';
const tx = (a, b) => EN ? b : a; const esc = x => String(x == null ? '' : x).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const nq = x => x; const court = x => String(x).split(' ').pop(); const nomJ = x => x; const LOC = EN ? 'en-GB' : 'fr-FR';
const COMP = {E: 'EuroLeague', U: 'EuroCup', N: 'NBA'}; const CJ = tx('cote juste', 'fair odds');
const dec = (x, n = 1) => x == null || isNaN(x) ? '—' : Number(x).toLocaleString(LOC, {minimumFractionDigits: n, maximumFractionDigits: n});
const ordEn = n => n + 'th'; const jourCourt = s => s; const saisonTxt = s => s + '-' + String((+s + 1) % 100).padStart(2, '0');
const btnClub = (c, k, t) => `<button class="lien-club">${t}</button>`; const blocPlus = t => `<div class="verrou-c">${t}</div>`;
let D = null, E = {}; const FICHE = {}; const srcFiche = c => (c === 'N' ? 'N' : 'EU'); let demandes = 0; const chargerFiche = c => { demandes++; };
"""


def rendre_bloc(tmp_path, langue='fr'):
    doc, eqm = donnees_page()
    bloc = B[B.index('/* 1110 — début'):B.index('/* 1110 — fin */')]
    script = """
D = %s; const EQM = %s; const out = {};
const [m, fini, verrou] = D.matchs;
out.charge = vueEquipes(m);                         // fiche pas encore là : chargement demandé
FICHE.N = {j: {}, eqm: EQM}; out.plein = vueEquipes(m);
FICHE.N = {j: {}, eqm: {}}; D.acces = 'compte'; out.sans_plus = vueEquipes(m);
D.acces = undefined; out.plus_vide = vueEquipes(m);
FICHE.N = {j: {}, eqm: EQM}; out.fini = vueEquipes(fini); out.verrou = feVerrou1110(verrou);
const m2 = JSON.parse(JSON.stringify(m)); m2.paliers.total.valide = false; out.sans_paliers = vueEquipes(m2);
out.demandes = demandes;
console.log(JSON.stringify(out));
""" % (json.dumps(doc, ensure_ascii=False), json.dumps(eqm, ensure_ascii=False))
    f = tmp_path / 'bloc.js'
    f.write_text(STUBS + bloc + script, encoding='utf-8')
    r = subprocess.run([NODE, str(f), langue], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


@pytest.mark.skipif(NODE is None, reason='node absent')
def test_page_onglet_equipes(tmp_path):
    o = rendre_bloc(tmp_path, 'fr')
    P = o['plein']
    for titre in ('🧾 Bilan et classement', '📈 La forme', '🏠 Domicile et extérieur', '😴 Repos et deux soirs de suite',
                  '📊 Les rangs sur 6 équipes', '⚔️ Attaque contre défense', '🤝 Face-à-face : les 10 dernières', '⭐ Les joueurs clés',
                  '🎯 Face à ce niveau', '👥 Avec ou sans chaque joueur', '📏 Écarts et points', "🪜 Paliers de l'algo"):
        assert titre in P, titre
    assert P.count('class="fe-ret"') >= 12 and 'À retenir :' in P                 # une phrase de lecture par carte
    assert 'Cette saison, NBA (saison régulière)' in P and 'undefined' not in P and 'NaN' not in P
    assert 'Chargement du détail' in o['charge'] and o['demandes'] >= 1             # la fiche est demandée à l'ouverture
    # domicile / extérieur : le lieu de CE soir encadré
    assert 'Encadré : le lieu de chaque équipe ce soir' in P and 'class="ici"' in P
    # rangs : valeur, rang, barre ; attaque contre défense
    assert '<span class="fe-r h">1er</span>' in P and 'Quand Equipe A attaque' in P and 'face à' in P
    # avec / sans : l'absent annoncé en haut, aucune moyenne sous 10 matchs
    assert '🚑 absent ce soir' in P and 'moins de 10 matchs : pas de moyenne' in P
    assert "n'a manqué que" in P and 'Descriptif, pas une cause' in P
    # face à ce niveau : groupes du classement
    assert 'Top 2' in P and 'classement ACTUEL' in P
    # paliers : seulement le bloc valide ; ligne de l'algo surlignée ; cote juste = 1 / p
    assert 'Total de points du match' in P and 'Écart Equipe A' not in P and 'Points de Equipe A' not in P
    assert 'fe-pal ligne' in P and "ligne de l'algo" in P and '1,25' in P and '5,00' in P and 'cote juste' in P
    assert "Paliers de l'algo" not in o['sans_paliers'] and 'Total de points du match' not in o['sans_paliers']
    # sans la partie Plus : l'invitation (visiteur sans Plus) ou rien (accès Plus mais rien calculé)
    assert "Avec l'accès Plus : avec ou sans chaque joueur" in o['sans_plus'] and '👥 Avec ou sans' not in o['sans_plus']
    assert "Avec l'accès Plus" not in o['plus_vide'] and '📊 Les rangs' in o['plus_vide']
    # match terminé : pas de détail Plus ni de paliers ; match verrouillé : l'essentiel gratuit, jamais le détail
    assert '👥 Avec ou sans' not in o['fini'] and '🪜' not in o['fini'] and 'ce match' in o['fini']
    V = o['verrou']
    assert 'Les équipes · gratuit' in V and '📈 La forme' in V and '👥 Avec ou sans' not in V and '🪜' not in V
    for t in o.values():
        if isinstance(t, str):
            assert not re.search(INTERDITS, propre(t), re.I), re.search(INTERDITS, propre(t), re.I)


@pytest.mark.skipif(NODE is None, reason='node absent')
def test_page_onglet_equipes_anglais(tmp_path):
    o = rendre_bloc(tmp_path, 'en')
    P = o['plein']
    for titre in ('Record and standings', 'Form', 'Home and away', 'Ranks out of 6 teams', 'Offence vs defence', 'Head to head',
                  'Key players', 'Against this level', 'With or without each player', "The algo's steps", 'fair odds'):
        assert titre in P, titre
    assert 'Key point:' in P and 'under 10 games: no average' in P and 'À retenir' not in P
    for t in o.values():
        if isinstance(t, str):
            assert not re.search(INTERDITS, propre(t), re.I)


HARNAIS = r"""
import fs from 'node:fs';
const [, , page, donnees] = process.argv;
const _Date = Date, FIXE = _Date.parse('2026-12-21T12:00:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const html = fs.readFileSync(page, 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const X = JSON.parse(fs.readFileSync(donnees, 'utf8'));
const NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off', 'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation'];
const NBA = Object.assign({ stats: NOMS18.map(c => ({ cle: c, libelle: c })), joueurs: {}, reperes: {} }, X.doc);
const D0 = { matchs: [], stats: NOMS18.map(c => ({ cle: c, libelle: c })), equipes: {}, joueurs: {}, reperes: {} };
const el = () => ({ innerHTML: '', textContent: '', value: '', dataset: {}, style: {}, childNodes: [], children: [], classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
  addEventListener() {}, setAttribute() {}, getAttribute: () => null, removeAttribute() {}, appendChild() {}, remove() {}, querySelector: () => null, querySelectorAll: () => [],
  insertAdjacentHTML() {}, focus() {}, setSelectionRange() {}, scrollIntoView() {}, closest: () => null });
const rep = j => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(JSON.parse(JSON.stringify(j))) });
const demandes = [];
const doc = { documentElement: { lang: 'fr', className: '', getAttribute: () => 'dark', setAttribute() {} }, querySelector: () => el(), querySelectorAll: () => [], getElementById: () => el(),
  createElement: () => el(), body: el(), addEventListener() {} };
const fetchPage = u => { u = String(u); demandes.push(u);
  if (u === '/basket.json') return rep(D0);
  if (u === '/nba.json') return rep(NBA);
  if (u === '/nba_fiche.json') return rep({ j: {}, eqm: X.eqm });
  return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) }); };
const env = { document: doc, fetch: fetchPage, localStorage: { getItem: () => null, setItem() {} }, navigator: { language: 'fr' }, window: {}, location: { hash: '', search: '', pathname: '/basket' },
  setInterval() {}, setTimeout: () => 0, scrollTo() {}, scrollY: 0, atob: s => s, Notification: {}, history: { pushState() {}, replaceState() {}, state: null },
  addEventListener() {}, matchMedia: () => ({ matches: false }), URLSearchParams };
const f = new Function(...Object.keys(env), js + `;return { E, vueMatch };`);
const P = f(...Object.values(env));
const tic = () => new Promise(r => setTimeout(r, 30));
await tic(); await tic();
Object.assign(P.E, { vue: 'match', match: 'N2026_77', onglet: 'equipes' });
const avant = P.vueMatch(); await tic(); await tic();
const apres = P.vueMatch();
Object.assign(P.E, { vue: 'match', match: 'N2026_79', onglet: 'joueurs' });
const verrou = P.vueMatch();
console.log(JSON.stringify({ avant, apres, verrou, fiche: demandes.filter(d => d === '/nba_fiche.json').length }));
"""


@pytest.mark.skipif(NODE is None, reason='node absent')
def test_page_complete_sous_bouchons(tmp_path):
    """Le VRAI script d'algo/basket.html (bouchons node, horloge fixée) : l'onglet Équipes demande la fiche une fois et se
    remplit à son arrivée ; un match verrouillé montre l'essentiel gratuit."""
    doc, eqm = donnees_page()
    (tmp_path / 'h.mjs').write_text(HARNAIS, encoding='utf-8')
    (tmp_path / 'd.json').write_text(json.dumps({'doc': doc, 'eqm': eqm}, ensure_ascii=False), encoding='utf-8')
    r = subprocess.run([NODE, str(tmp_path / 'h.mjs'), str(R / 'algo/basket.html'), str(tmp_path / 'd.json')], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    o = json.loads(r.stdout.strip().splitlines()[-1])
    assert o['fiche'] == 1
    assert '📊 Les rangs sur 6 équipes' in o['apres'] and '👥 Avec ou sans chaque joueur' in o['apres'] and "🪜 Paliers de l'algo" in o['apres']
    assert 'Les équipes · gratuit' in o['verrou'] and '👥 Avec ou sans' not in o['verrou']
