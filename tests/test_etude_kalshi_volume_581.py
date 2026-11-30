"""Paquet 581 — étude A (argent échangé sur Kalshi) : dernier relevé avant le début, tiers appris puis appliqués, règle."""
import gzip
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))

import etude_kalshi_volume as K  # noqa: E402


def test_dernier_releve_avant_le_debut(tmp_path):
    (tmp_path / 'parts').mkdir()
    lignes = [{'ts': '2026-11-01T09:00:00.000', 'local_uid': 'u', 'local_side': 'home', 'mid': 0.6, 'spread': 0.02, 'volume': 100},
              {'ts': '2026-11-01T11:59:00.000', 'local_uid': 'u', 'local_side': 'home', 'mid': 0.62, 'spread': 0.02, 'volume': 300},
              {'ts': '2026-11-01T12:30:00.000', 'local_uid': 'u', 'local_side': 'home', 'mid': 0.9, 'spread': 0.02, 'volume': 900},
              {'ts': '2026-11-01T11:00:00.000', 'local_uid': 'u', 'local_side': 'away', 'mid': 0.40, 'spread': 0.30, 'volume': 50}]
    with gzip.open(tmp_path / 'parts' / 'kx_ticks_2026-11-01.jsonl.gz', 'wt') as f:
        f.write(''.join(json.dumps(l) + '\n' for l in lignes))
    (tmp_path / 'parts' / 'kx_ticks_2026-11-01.jsonl').write_text(''.join(json.dumps(l) + '\n' for l in lignes))
    fich = K.partitions(str(tmp_path))
    assert len(fich) == 1 and fich[0].endswith('.jsonl')                 # jamais lus deux fois
    c = K.avant_debut(fich, {'u': K._iso('2026-11-01T12:00:00Z')})
    assert c['u']['home'][1] == 0.62 and c['u']['home'][3] == 300       # pas le relevé d'après le début
    p, v = K.prix_et_volume(c['u'])
    assert p == 0.62 and v == 300                                       # away écarté : fourchette de 30 points


def test_regle_tiers_appris_puis_appliques_et_1000_matchs():
    import random
    rnd = random.Random(1)
    L = []
    for i in range(3000):
        jour = '2026-11-0%d' % (1 + i % 9) if i < 1500 else '2026-11-2%d' % (1 + i % 8)
        vol = rnd.randint(1, 10000)
        y = int(rnd.random() < 0.6)
        pa = 0.6 if vol < 3333 else 0.5                                   # algo proche sur les petits volumes
        L.append({'jour': jour, 'circuit': 'CH', 'p_algo': pa, 'p_kalshi': 0.6, 'volume': vol, 'y': y})
    d = K.etudier(L, '2026-11-30')['CH']
    assert d['matchs'] == {'apprentissage': 1500, 'jugement': 1500} and d['conclusion_possible']
    assert abs(d['apprentissage']['faible']['ecart_log_loss']) < 0.01
    assert d['verdict'] == 'algo_relativement_meilleur_sur_les_matchs_peu_echanges'
    d = K.etudier(L[:1500] + L[1500:2400], '2026-11-30')['CH']
    assert not d['conclusion_possible'] and d['verdict'] == 'pas_de_conclusion'


def test_journal_et_depot_sans_prix():
    src = open(os.path.join(ICI, '..', 'scripts', 'etude_kalshi_volume.py'), encoding='utf-8').read()
    assert "'par_circuit': {c: {**d['matchs'], 'conclusion_possible'" in src   # comptes seulement dans le dépôt
    assert 'print(json.dumps(comptes' in src and 'print(json.dumps(detail' not in src
    wf = open(os.path.join(ICI, '..', '.github', 'workflows', 'etude_kalshi_volume.yml'), encoding='utf-8').read()
    assert 'vers_coffre.py --nom etude_kalshi_volume /tmp/etude_kalshi_volume.json' in wf
    assert 'upload-artifact' not in wf


def test_rapatriement_sans_secrets_ne_casse_rien(tmp_path, monkeypatch):
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    import r2_io
    r2_io.reset_cache()
    assert K.rapatrier(str(tmp_path)) == 0
