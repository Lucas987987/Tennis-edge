# 1257 (01/01/2027, Lucas : « les championnats sont complètement indépendants ») : le suivi par championnat, règle écrite avant
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / 'foot'))
sys.path.insert(0, str(RACINE / 'scripts'))
import etude_compositions_foot as EC  # noqa: E402


def test_regle_figee():
    assert EC.SUIVI_DEPUIS == '2027-01-02' and EC.SUIVI_SAISONS == ['2627'] and EC.SUIVI_MIN == 150 and EC.TOL_PLUS25 == 0.0002


def test_juger_suivi():
    d = {'F1': {'n_ev_force': 180, 'brier_1n2': {'diff': -0.004, 'ic95': [-0.007, -0.001]}, 'brier_plus25': {'diff': 0.0, 'ic95': [-0.001, 0.001]}},
         'E0': {'n_ev_force': 180, 'brier_1n2': {'diff': -0.002, 'ic95': [-0.005, 0.001]}, 'brier_plus25': {'diff': 0.0, 'ic95': [-0.001, 0.001]}},
         'SP1': {'n_ev_force': 90, 'brier_1n2': {'diff': -0.01, 'ic95': [-0.02, -0.005]}, 'brier_plus25': {'diff': 0.0, 'ic95': [-0.001, 0.001]}},
         'I1': {'n_ev_force': 200, 'brier_1n2': {'diff': -0.004, 'ic95': [-0.007, -0.001]}, 'brier_plus25': {'diff': 0.001, 'ic95': [0.0005, 0.002]}}}
    J = EC.juger_suivi(d)
    assert J['F1']['verdict'] == 'retenu' and J['E0']['verdict'] == 'non_retenu'
    assert J['SP1']['verdict'] == 'pas_encore' and J['I1']['verdict'] == 'non_retenu'   # plus 2,5 dégradé


def test_lignes_detail_nombres_seulement():
    r = {'detail': {'F1': {'beta': 0.12, 'n_ev': 700, 'n_ev_force': 650, 'brier_1n2': {'diff': -0.001, 'ic95': [-0.003, 0.001]}},
                    'D1': {'note': "pas de force dans l'apprentissage"}}}
    L = EC.lignes_detail(r)
    assert L[0].startswith('  F1 : β +0,120 · 700 matchs (650 avec force) · écart -0,0010') and 'D1' in L[1]


def test_workflow():
    w = (RACINE / '.github' / 'workflows' / 'foot_rattrapage_compos.yml').read_text(encoding='utf-8')
    assert "- suivi" in w and "--suivi --coffre --sortie /tmp/suivi_1257" in w and 'schedule:' not in w
