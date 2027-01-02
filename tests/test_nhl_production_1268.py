# -*- coding: utf-8 -*-
"""Paquet 1268 (02/01/2027, Lucas : « fais tout, parfaitement ») — buts attendus par tir, gardien probable, étude 1268
(règle écrite avant), chaîne de production (figer / juger), sonde d'avant-match. Données SYNTHÉTIQUES, tmp_path
seulement, aucun réseau."""
import datetime as dt
import gzip
import importlib.util
import json
import math
import random
import re
import sys
from pathlib import Path

import numpy as np
import pytest

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'hockey'))
sys.path.insert(0, str(R / 'scripts'))


def _charger(nom, chemin):
    spec = importlib.util.spec_from_file_location(nom, R / chemin)
    m = importlib.util.module_from_spec(spec)
    sys.modules[nom] = m
    spec.loader.exec_module(m)
    return m


XG = _charger('xg_nhl', 'hockey/xg_nhl.py')
MN = _charger('modele_nhl', 'hockey/modele_nhl.py')
E = _charger('etude_modele_nhl', 'hockey/etude_modele_nhl.py')
EX = _charger('etude_xg_nhl', 'hockey/etude_xg_nhl.py')
PN = _charger('previsions_nhl', 'hockey/previsions_nhl.py')
CN = _charger('collecte_nhl', 'hockey/collecte_nhl.py')


# ------------------------------------------------------------------ buts attendus
def _tir(per, sec, camp, code, x, y, typ='wrist', sit='1551'):
    return [per, sec, camp, code, x, y, typ, sit, 1, 2, None, None]


def test_tentatives_geometrie_contres_tirs_au_but_rebond():
    fil = {'tirs': [_tir(1, 10, 'dom', 'S', 79, 0), _tir(1, 12, 'dom', 'G', 80, 9),           # rebond (2 s)
                    _tir(1, 30, 'dom', 'B', 60, 5),                                             # contré : jamais compté
                    _tir(1, 40, 'ext', 'M', -70, -20, 'slap', '1451'),                          # l'ext attaque x < 0, en infériorité
                    _tir(1, 50, 'dom', 'S', 75, 3, 'snap', '0661'),                             # cage vide adverse (ext sans gardien)
                    _tir(4, 20, 'dom', 'S', 70, 0),                                             # prolongation
                    _tir(5, 0, 'dom', 'G', 80, 0)]}                                             # tirs au but : jamais comptés
    T = XG.tentatives(fil, 2)
    assert len(T) == 5
    v0, b0, c0, _, _ = T[0]
    assert c0 == 'dom' and b0 == 0 and abs(v0[1] - 10.0) < 1e-9 and abs(v0[3]) < 1e-9
    i = XG.NOMS.index
    assert T[1][1] == 1 and T[1][0][i('rebond')] == 1.0 and T[0][0][i('rebond')] == 0.0
    ext = T[2][0]
    assert abs(ext[1] - math.hypot(19, 20)) < 1e-9 and ext[i('type_slap')] == 1.0 and ext[i('inferiorite')] == 1.0
    assert T[3][3] is True and T[3][0][i('cage_vide')] == 1.0
    assert T[4][0][i('prolongation')] == 1.0 and T[4][4] == 4
    assert len(XG.tentatives(fil, 3)) == 6                                                      # phase finale : période 5 jouée
    x = XG.xg_match([0.0] * len(XG.NOMS), fil, 2)
    assert x['tentatives'] == 5 and abs(x['dom'] - 2.0) < 1e-9 and abs(x['dom60'] - 1.5) < 1e-9 and abs(x['ext60'] - 0.5) < 1e-9
    assert XG.xg_match([0.0] * len(XG.NOMS), {}, 2) is None


def test_ajuster_retrouve_la_pente():
    rnd = random.Random(1)
    X, y = [], []
    for _ in range(20000):
        d = rnd.uniform(5, 60)
        X.append([1.0, d])
        y.append(int(rnd.random() < 1 / (1 + math.exp(-(-0.5 - 0.06 * d)))))
    co = XG.ajuster(X, y)
    assert abs(co[1] + 0.06) < 0.01 and abs(co[0] + 0.5) < 0.2


# ------------------------------------------------------------------ gardien probable
def test_gardien_probable_regle():
    SG = MN.SuiviGardiens()
    assert SG.probable('BOS', '2026-10-10') is None
    for j, g in enumerate(['A', 'A', 'B', 'A', 'B', 'A']):
        SG.noter('BOS', f'2026-10-{10 + 2 * j:02d}', g)
    assert SG.probable('BOS', '2026-10-24') == 'A'                  # le plus titularisé
    assert SG.probable('BOS', '2026-10-21') == 'B'                  # A était titulaire la veille : l'autre (≥ 2 matchs)
    SG2 = MN.SuiviGardiens()
    for j, g in enumerate(['A', 'A', 'A', 'C']):
        SG2.noter('NYR', f'2026-11-{1 + 2 * j:02d}', g)
    SG2.noter('NYR', '2026-11-09', 'A')
    assert SG2.probable('NYR', '2026-11-10') == 'A'                 # l'autre n'a qu'un match : on garde A
    SG3 = MN.SuiviGardiens()
    for j, g in enumerate(['A', 'B', 'A', 'B']):
        SG3.noter('TOR', f'2026-12-{1 + 2 * j:02d}', g)
    assert SG3.probable('TOR', '2026-12-20') == 'B'                 # égalité : le plus récent
    SG3.noter('TOR', '2026-12-20', None)                            # pas de titulaire connu : rien noté
    assert len(SG3.titulaires['TOR']) == 4


def test_modele_melange_buts_attendus():
    m = {'dom': 'A', 'ext': 'B', 'bd': 5, 'be': 1, 'fin': 'REG', 'saison': 2020}
    a, b = MN.Modele(k=0.05), MN.Modele(k=0.05, w_xg=1.0)
    for mo in (a, b):
        mo.nouvelle_saison(2020)
        mo.apprendre(m, (3.0, 3.0), {'dom60': 3.0, 'ext60': 3.0})
    la, lb = a.lambdas({'dom': 'A', 'ext': 'B'}), b.lambdas({'dom': 'A', 'ext': 'B'})
    assert la[0] > la[1] and abs(lb[0] - lb[1]) < abs(la[0] - la[1])   # avec w = 1, seuls les buts attendus comptent


# ------------------------------------------------------------------ étude 1268 (synthétique)
def synth(racine, jours=60, par_jour=6, n_eq=16, graine=5):
    rnd, gen = random.Random(graine), np.random.default_rng(graine)
    eq = [f'T{i:02d}' for i in range(n_eq)]
    vol = {t: math.exp(rnd.gauss(0, .12)) for t in eq}
    qual = {t: rnd.gauss(0, .15) for t in eq}
    gard = {t: [(f'{t}a', .25), (f'{t}b', -.25)] for t in eq}
    for a in range(2015, 2026):
        M, FI = {}, {}
        for j in range(jours):
            jour = dt.date(a, 10, 5) + dt.timedelta(days=j)
            rnd.shuffle(eq)
            for x in range(par_jour):
                h, e = eq[2 * x], eq[2 * x + 1]
                gh = gard[h][0] if rnd.random() < .65 else gard[h][1]
                ge = gard[e][0] if rnd.random() < .65 else gard[e][1]
                tirs, buts = [], {'dom': 0, 'ext': 0}
                for camp, t, g_adv in (('dom', h, ge), ('ext', e, gh)):
                    for _ in range(gen.poisson(48 * vol[t] * (1.05 if camp == 'dom' else 1))):
                        per, sec = rnd.randint(1, 3), rnd.randint(0, 1199)
                        dist = max(5, rnd.expovariate(1 / (32 * math.exp(-qual[t]))))
                        ang = rnd.uniform(-70, 70)
                        dx, yy = dist * math.cos(math.radians(ang)), dist * math.sin(math.radians(ang))
                        sgn = 1 if (per % 2 == 1) == (camp == 'dom') else -1
                        p = 1 / (1 + math.exp(-(-0.9 - 0.07 * dist - g_adv[1])))
                        r = rnd.random()
                        code = 'G' if r < p else ('S' if r < p + .55 else ('M' if r < p + .8 else 'B'))
                        buts[camp] += code == 'G'
                        tirs.append([per, sec, camp, code, round(sgn * (89 - dx), 1), round(yy, 1), rnd.choice(['wrist', 'slap', 'snap']), '1551', 1, 2, None, None])
                tirs.sort(key=lambda t: (t[0], t[1]))
                bh, be, fin = buts['dom'], buts['ext'], 'REG'
                if bh == be:
                    fin = rnd.choice(('OT', 'SO'))
                    bh, be = (bh + 1, be) if rnd.random() < .5 else (bh, be + 1)
                gid = f'{a}{len(M):05d}'
                M[gid] = {'date': jour.isoformat(), 'debut': jour.isoformat() + 'T23:00:00Z', 'type': 2, 'dom': h, 'ext': e, 'bd': bh, 'be': be, 'fin': fin,
                          'gardiens': {'dom': [[gh[0], 'G ' + gh[0], True, 30, 27, 3600]], 'ext': [[ge[0], 'G ' + ge[0], True, 30, 27, 3600]]}}
                FI[gid] = {'tirs': tirs, 'penalites': []}
        (racine / 'hockey' / 'brut' / 'fil').mkdir(parents=True, exist_ok=True)
        with gzip.open(racine / 'hockey' / 'brut' / f'NHL{a}.json.gz', 'wt') as f:
            json.dump({'matchs': M}, f)
        with gzip.open(racine / 'hockey' / 'brut' / 'fil' / f'NHL{a}.json.gz', 'wt') as f:
            json.dump(FI, f)
    return eq


@pytest.fixture(scope='module')
def etude_synth(tmp_path_factory):
    racine = tmp_path_factory.mktemp('nhl1268')
    eq = synth(racine)
    ancien = E.MIN_SAISON
    E.MIN_SAISON = 300
    try:
        M, F = E.charger(str(racine)), EX.charger_fils(str(racine))
        res = EX.etude(M, F, journal=lambda *_: None)
    finally:
        E.MIN_SAISON = ancien
    return racine, eq, M, F, res


def test_etude_synthetique(etude_synth):
    _, _, M, F, res = etude_synth
    assert res['statut'].startswith('PUBLIABLE'), res['statut']
    tir = res['modele_de_tir']
    assert tir['log_loss_xg'] < tir['log_loss_taux_constant']
    assert -0.09 < tir['coefficients']['distance'] + 0.0 < -0.05 or tir['coefficients']['ln_distance'] < 0
    assert set(res['jugement_production']) == set(MN.MARCHES) and res['publiables']
    assert all(v is None or 0 <= v <= 100 for v in res['gardien_probable_juste'].values())
    assert 'règle' in res['regle'].lower() or res['regle'].startswith('RÈGLE')
    assert len(res['coefficients_tir']) == len(XG.NOMS)


def test_etude_donnees_incompletes(etude_synth):
    _, _, M, F, _ = etude_synth
    F2 = {k: v for k, v in F.items() if not k.startswith('2017')}       # une saison sans fil
    ancien = E.MIN_SAISON
    E.MIN_SAISON = 300
    try:
        res = EX.etude(M, F2, journal=lambda *_: None)
    finally:
        E.MIN_SAISON = ancien
    assert res['statut'].startswith('données incomplètes') and '2017-2018' in res['statut'] and 'jugement_production' not in res


def test_verdict_fige(tmp_path, monkeypatch):
    sortie = tmp_path / 'etude_xg_nhl.json'
    sortie.write_text(json.dumps({'jugement_production': {'1n2': {}}, 'genere_le': '2027-01-02', 'statut': 'x'}), encoding='utf-8')
    monkeypatch.setattr(EX, 'SORTIE', str(sortie))
    monkeypatch.setattr(EX, 'etude', lambda *a, **k: pytest.fail('le verdict figé ne doit jamais être recalculé'))
    assert EX.main(['x', str(tmp_path)]) == 0
    assert json.loads(sortie.read_text(encoding='utf-8'))['statut'] == 'x'


# ------------------------------------------------------------------ production
def _verdict(racine, res):
    (racine / 'hockey').mkdir(parents=True, exist_ok=True)
    (racine / 'hockey' / 'etude_xg_nhl.json').write_text(json.dumps(res), encoding='utf-8')


def test_production_attente_et_non_publiable(tmp_path):
    J = []
    assert PN.passage(str(tmp_path), dt.datetime(2027, 1, 5, tzinfo=dt.timezone.utc), journal=J.append)['statut'] == 'attente'
    _verdict(tmp_path, {'jugement_production': {'1n2': {}}, 'publiables': []})
    assert PN.passage(str(tmp_path), dt.datetime(2027, 1, 5, tzinfo=dt.timezone.utc), journal=J.append)['statut'] == 'non publiable'
    assert not (tmp_path / 'hockey' / 'local').exists()


class Coffre:
    def __init__(self):
        self.d = {}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v, content_type=None):
        self.d[k] = v


def test_production_figer_juger_et_prive(etude_synth, tmp_path, monkeypatch):
    racine, eq, M, F, res = etude_synth
    # une copie de l'historique dans tmp_path, plus 4 matchs à venir
    import shutil
    shutil.copytree(racine / 'hockey' / 'brut', tmp_path / 'hockey' / 'brut')
    _verdict(tmp_path, res)
    venir = [{'id': 9000 + i, 'saison': '20252026', 'date': '2026-01-10', 'debut': f'2026-01-10T{20 + i}:00:00Z', 'type': 2,
              'dom': eq[2 * i], 'ext': eq[2 * i + 1], 'neutre': False} for i in range(4)]
    (tmp_path / 'hockey' / 'brut' / 'a_venir.json').write_text(json.dumps({'matchs': venir}), encoding='utf-8')
    cf = Coffre()
    J = []
    t0 = dt.datetime(2026, 1, 10, 11, 23, tzinfo=dt.timezone.utc)
    r = PN.passage(str(tmp_path), t0, r2=cf, journal=J.append)
    assert r['statut'] == 'actif' and r['calcules'] == 4
    assert set(cf.d) == {PN.CLE_SUIVI, PN.CLE_APERCU}                   # PUBLIER_NHL faux : rien de public
    S = json.loads(cf.d[PN.CLE_SUIVI])['matchs']
    e = S['9000']
    assert set(e['p']) == set(res['publiables']) and e['gardiens']['statut'] == 'probable' and e['gardiens']['dom']
    ap = json.loads(cf.d[PN.CLE_APERCU])
    assert len(ap['matchs']) == 4 and not any(m.get('verrou') for m in ap['matchs'])
    # passage suivant, après le coup d'envoi du 1er match (20 h) : il est figé, les autres sont recalculés
    S['9000']['p'] = {'marque': 1}
    cf.d[PN.CLE_SUIVI] = json.dumps({'matchs': S}).encode()
    t1 = dt.datetime(2026, 1, 10, 21, 23, tzinfo=dt.timezone.utc)
    PN.passage(str(tmp_path), t1, r2=cf, journal=J.append)
    S = json.loads(cf.d[PN.CLE_SUIVI])['matchs']
    assert S['9000']['p'] == {'marque': 1} and S['9002']['maj'] == '2026-01-10T21:23:00Z'
    # journal public : des nombres seulement, aucun nom d'équipe ou de gardien
    assert not any(re.search(r'T\d\d|G T', j) for j in J)
    # refus d'écrire une clé publique tant que PUBLIER_NHL est faux
    with pytest.raises(ValueError):
        PN.ecrire(cf, PN.CLE_PLUS, {}, str(tmp_path))


def test_juger_et_version_libre():
    M = [{'saison': s, 'bd': 3, 'be': 2, 'fin': 'REG'} for s in (2022, 2023, 2024)]
    suivi = {'matchs': {'1': {'debut': '2026-01-10T20:00:00Z', 'date': '2026-01-10', 'dom': 'A', 'ext': 'B',
                              'p': {'1n2': {'1': .5, 'N': .2, '2': .3}, 'victoire': .6}}}}
    res = {'1': {'id': '1', 'saison': 2025, 'bd': 2, 'be': 1, 'fin': 'OT'}}
    maint = dt.datetime(2026, 1, 11, tzinfo=dt.timezone.utc)
    n, j = PN.mettre_a_jour(suivi, [], {}, res, M, maint)
    e = suivi['matchs']['1']
    assert (n, j) == (0, 1) and e['issues']['1n2'] == 'N' and e['issues']['victoire'] == 1 and e['score'] == [2, 1, 'OT']
    assert abs(e['pertes']['1n2'][0] + math.log(.2)) < 1e-4 and abs(e['pertes']['victoire'][0] + math.log(.6)) < 1e-4
    assert PN.mettre_a_jour(suivi, [], {}, res, M, maint) == (0, 0)      # jugé une seule fois
    B = PN.bilan(suivi)
    assert B['1n2']['matchs'] == 1
    # version libre : deux matchs offerts par jour, les autres sans aucun %
    S = {str(i): {'debut': f'2026-01-12T{18 + i}:00:00Z', 'date': '2026-01-12', 'dom': 'A', 'ext': 'B', 'p': {'victoire': .5}} for i in range(4)}
    plus, libre = PN.documents({'matchs': S}, maint, {'publiables': ['victoire']})
    assert len(plus['matchs']) == 4 and all('p' in m for m in plus['matchs'])
    offerts = [m for m in libre['matchs'] if m.get('offert')]
    verrous = [m for m in libre['matchs'] if m.get('verrou')]
    assert len(offerts) == 2 and len(verrous) == 2 and all('p' not in m and 'attendu' not in m and 'gardiens' not in m for m in verrous)


# ------------------------------------------------------------------ sonde d'avant-match, workflow, page
def test_sonde_chemins_sans_valeurs():
    j = {'homeTeam': {'abbrev': 'BOS', 'goalies': [{'name': 'Secret Nom', 'isStarter': True}]}, 'matchup': {'goalieComparison': {'x': 1}}}
    C = CN.chemins(j)
    assert 'homeTeam.goalies' in C and 'homeTeam.goalies[0].isStarter' in C and 'matchup.goalieComparison' in C
    assert not any('Secret' in c or 'BOS' in c for c in C)


def test_workflow_hockey():
    w = (R / '.github' / 'workflows' / 'hockey_collecte.yml').read_text(encoding='utf-8')
    assert "'23 21 * * *'" in w and '/scripts/r2_io.py' in w
    assert 'python hockey/etude_xg_nhl.py' in w and 'python hockey/previsions_nhl.py' in w
    assert 'hockey/etude_xg_nhl.json' in w
    assert 'PUBLIER_NHL = False' in (R / 'hockey' / 'previsions_nhl.py').read_text(encoding='utf-8')
    assert 'hockey/local/' in (R / '.gitignore').read_text(encoding='utf-8')


def test_page_hockey_masquee():
    h = (R / 'algo' / 'hockey.html').read_text(encoding='utf-8')
    assert '<meta name="robots" content="noindex, nofollow">' in h and "fetch('/hockey.json'" in h
    assert 'onclick="' not in h and not re.search(r'(?i)march[ée]|pinnacle|cote(?! juste)|\bvalue\b', h)
    pages = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert 'cp algo/hockey.html _site/algo/' in pages
    # aucun lien vers la page masquée depuis les autres pages, ni dans le plan du site
    for f in ('index.html', 'basket.html', 'foot.html'):
        assert 'href="/hockey' not in (R / 'algo' / f).read_text(encoding='utf-8')
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert 'export const HOCKEY_EN_LIGNE = false;' in w
    assert 'test_hockey_1268.mjs' in (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
