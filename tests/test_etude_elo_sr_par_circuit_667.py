"""667 : Elo service / retour rejoué circuit par circuit (η et β appris et jugés sur chaque circuit seul)."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_elo_sr_par_circuit as EC  # noqa: E402


def test_juger_un_circuit():
    rows = []
    for sem in range(8):
        for i in range(40):
            j = f"2026-08-{3 + sem * 3:02d}" if sem < 9 else '2026-09-01'
            rows.append({'jour': j, 'y': int(i % 3 != 0), 'p': 0.6, 'psr': 0.7 if i % 3 else 0.5, 'connu': True,
                         'psr_commun': 0.65, 'connu_commun': True})
    v = EC.juger_circuit(sorted(rows, key=lambda r: r['jour']))
    assert v['juges'] > 0 and not v['retenu'] and any('1000' in x for x in v['raisons'])


def test_rapport():
    rap = json.load(open(os.path.join(R, 'simulateur', 'rapport_elo_sr_par_circuit.json'), encoding='utf-8'))
    assert rap['paquet'] == 667 and set(rap['resultats']) == {'ATP', 'WTA', 'CH'}
    assert 'CHAQUE CIRCUIT SEUL' in rap['regle'] and set(rap['eta_par_circuit']) == {'ATP', 'WTA', 'CH'}
    t = json.dumps(rap, ensure_ascii=False)
    for mot in ('marché', 'Pinnacle'):
        assert mot not in t
