# 1265 (01/01/2027, Lucas : « prépare tout en attendant ») — le modèle NHL et son étude (règle écrite avant que les
# données existent), sur des saisons SYNTHÉTIQUES : un effet gardien planté doit être trouvé, la veille (absente) non.
# tmp_path seulement ; aucun réseau.
import datetime as dt
import gzip
import importlib.util
import json
import math
import random
import sys
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'hockey'))


def _charger(nom, chemin):
    spec = importlib.util.spec_from_file_location(nom, R / chemin)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


MN = _charger('modele_nhl', 'hockey/modele_nhl.py')


def synth(racine, jours=110, par_jour=6, n_eq=16, graine=3):
    rnd, gen = random.Random(graine), np.random.default_rng(graine)
    eq = [f'T{i:02d}' for i in range(n_eq)]
    att = {t: rnd.gauss(0, .15) for t in eq}
    dfn = {t: rnd.gauss(0, .15) for t in eq}
    gard = {t: [(f'{t}a', .915), (f'{t}b', .885)] for t in eq}
    for a in range(2015, 2026):
        M = {}
        for j in range(jours):
            jour = dt.date(a, 10, 5) + dt.timedelta(days=j)
            rnd.shuffle(eq)
            for x in range(par_jour):
                h, e = eq[2 * x], eq[2 * x + 1]
                gh, ge = rnd.choice(gard[h]), rnd.choice(gard[e])
                lh = math.exp(math.log(3.0) + .12 + att[h] - dfn[e]) * (1 - ge[1]) / .1
                le = math.exp(math.log(3.0) + att[e] - dfn[h]) * (1 - gh[1]) / .1
                bh, be = (int(v) for v in gen.poisson([lh, le]))
                fin = 'REG'
                if bh == be:
                    fin = rnd.choice(('OT', 'SO'))
                    bh, be = (bh + 1, be) if rnd.random() < .5 else (bh, be + 1)
                M[f'{a}{len(M):05d}'] = {'date': jour.isoformat(), 'debut': jour.isoformat() + 'T23:00Z', 'type': 2, 'dom': h, 'ext': e,
                                          'bd': bh, 'be': be, 'fin': fin,
                                          'gardiens': {'dom': [[gh[0], 'x', True, 30, 30 - min(be, 30), 3600]], 'ext': [[ge[0], 'y', True, 30, 30 - min(bh, 30), 3600]]}}
        (racine / 'hockey' / 'brut').mkdir(parents=True, exist_ok=True)
        with gzip.open(racine / 'hockey' / 'brut' / f'NHL{a}.json.gz', 'wt') as f:
            json.dump({'matchs': M}, f)


def test_marches_coherents():
    p = MN.marches(3.2, 2.7, 0.05, (0.1, 0.3))
    assert abs(sum(p['1n2'].values()) - 1) < 1e-9 and p['1n2']['1'] < p['victoire'] < p['1n2']['1'] + p['1n2']['N']
    assert p['plus6.5'] < p['plus5.5'] and 0 < p['dom_moins1.5'] < p['1n2']['1']
    assert MN.buts_60({'bd': 4, 'be': 3, 'fin': 'SO'}) == (3, 3) and MN.issues({'bd': 4, 'be': 3, 'fin': 'OT'})['1n2'] == 'N'
    i = MN.issues({'bd': 4, 'be': 3, 'fin': 'SO'})
    assert i['plus6.5'] == 1 and i['dom_moins1.5'] == 0 and i['victoire'] == 1


def test_etude_synthetique(tmp_path):
    E = _charger('etude_modele_nhl', 'hockey/etude_modele_nhl.py')
    assert 'RÈGLE (écrite ici AVANT tout calcul' in E.__doc__ and E.JUGEMENT == (2022, 2023, 2024, 2025)
    synth(tmp_path)
    E.MIN_SAISON = 300
    r = E.etude(E.charger(str(tmp_path)), journal=lambda *_: None)
    assert r['etapes']['gardien']['garde'] is True and r['etapes']['veille']['garde'] is False
    assert r['jugement']['1n2']['publiable'] is True and set(r['publiables']) <= set(MN.MARCHES)


def test_incomplet_et_verdict_fige(tmp_path, monkeypatch):
    E = _charger('etude_modele_nhl_b', 'hockey/etude_modele_nhl.py')
    r = E.etude([], journal=lambda *_: None)
    assert r['statut'].startswith('données incomplètes') and 'jugement' not in r
    sortie = tmp_path / 'e.json'
    sortie.write_text(json.dumps({'jugement': {'1n2': {}}, 'genere_le': '2027-02-01', 'statut': 'X'}), encoding='utf-8')
    monkeypatch.setattr(E, 'SORTIE', str(sortie))
    monkeypatch.setattr(E, 'etude', lambda *a, **k: (_ for _ in ()).throw(AssertionError('recalculé')))
    assert E.main(['x', str(tmp_path)]) == 0 and json.loads(sortie.read_text())['statut'] == 'X'


def test_workflow_lance_l_etude():
    y = (R / '.github' / 'workflows' / 'hockey_collecte.yml').read_text(encoding='utf-8')
    assert 'python hockey/etude_modele_nhl.py .' in y and 'pip install --quiet numpy' in y and 'hockey/etude_modele_nhl.json' in y
