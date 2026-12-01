"""611 : test en direct de la forme du jour σ = 0,19 en Challenger — règle écrite avant, matchs depuis le 02/12,
dernier passage avant le début, décision à 680 matchs avec les quatre conditions."""
import gzip
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import suivi_sigma_challenger as SS  # noqa: E402


def _x(i, debut='2026-12-05'):
    return {'debut': debut, 'p': 0.6, 'a': 0.62, 'b': 0.6, 'sigma': 0.22, 'tb': 7, 'total': 21, 'sets': '2-1', 'i': i}


def test_en_cours_puis_retenu_ou_ecarte():
    gain = lambda x, s: ((0.650, 1.20) if s == 0.22 else (0.646 + (x['i'] % 3) * 0.0005, 1.201))  # noqa: E731
    R_ = SS.juger([_x(i) for i in range(100)], gain)
    assert R_['verdict'].startswith('en cours (100/680')
    R_ = SS.juger([_x(i) for i in range(700)], gain)
    assert R_['verdict'].startswith('RETENU') and R_['gain'] > 0.001
    pire = lambda x, s: ((0.650, 1.20) if s == 0.22 else (0.646, 1.21))  # noqa: E731   score en sets dégradé
    R_ = SS.juger([_x(i) for i in range(700)], pire)
    assert R_['verdict'] == 'ÉCARTÉ' and any('sets' in r for r in R_['raisons'])


def test_charger_seulement_apres_le_gel_et_avant_le_debut(tmp_path):
    j = tmp_path / 'simulateur' / 'journal_pronostics'
    j.mkdir(parents=True)
    lignes = [
        {'uid': 'u1', 'circuit': 'CH', 'meilleur_des': 3, 'debut': '2026-12-03T10:00', 'debut_utc': '2026-12-03T10:00:00+00:00',
         'passage': '2026-12-03T08:00:00Z', 'combinaison': {'p_home': 0.6}, 'direct': {'a': 0.62, 'b': 0.6, 'sigma': 0.22, 'tb_final': 7}},
        {'uid': 'u1', 'circuit': 'CH', 'meilleur_des': 3, 'debut': '2026-12-03T10:00', 'debut_utc': '2026-12-03T10:00:00+00:00',
         'passage': '2026-12-03T11:00:00Z', 'combinaison': {'p_home': 0.9}, 'direct': {'a': 0.7, 'b': 0.5, 'sigma': 0.22}},   # après le début : ignoré
        {'uid': 'u2', 'circuit': 'CH', 'meilleur_des': 3, 'debut': '2026-12-01T10:00', 'debut_utc': '2026-12-01T10:00:00+00:00',
         'passage': '2026-12-01T08:00:00Z', 'combinaison': {'p_home': 0.6}, 'direct': {'a': 0.62, 'b': 0.6}},                  # avant le gel
        {'uid': 'u3', 'circuit': 'ATP', 'meilleur_des': 3, 'debut': '2026-12-03T10:00', 'debut_utc': '2026-12-03T10:00:00+00:00',
         'passage': '2026-12-03T08:00:00Z', 'combinaison': {'p_home': 0.6}, 'direct': {'a': 0.62, 'b': 0.6}}]
    with gzip.open(j / '2026-12-03.jsonl.gz', 'wt', encoding='utf-8') as f:
        f.write('\n'.join(json.dumps(x) for x in lignes))
    live = tmp_path / 'Tennis_Edge_Lab' / 'live'
    live.mkdir(parents=True)
    res = {'matchs': [{'uid': u, 'reel': {'gagnant': 'home', 'score': '6-4 3-6 6-3'}} for u in ('u1', 'u2', 'u3')]}
    (live / 'pronostics_resultats.json').write_text(json.dumps(res), encoding='utf-8')
    X = SS.charger(str(tmp_path))
    assert len(X) == 1 and X[0]['p'] == 0.6 and X[0]['total'] == 28 and X[0]['sets'] == '2-1'
    l, s = SS.pertes(X[0], 0.19)                                            # calcul réel, une fois
    assert 0 < l < 2 and 0 < s < 5


def test_regle_et_workflow():
    src = open(os.path.join(R, 'simulateur', 'suivi_sigma_challenger.py'), encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 01/12/2026, AVANT TOUT MATCH JUGÉ' in src and "SIGMA_CANDIDAT = 0.19" in src
    assert "N_DECISION, MARGE, MIN_ERREURS_TYPES, TOL_SETS = 680, 0.001, 2.0, 0.002" in src
    w = open(os.path.join(R, '.github', 'workflows', 'chercheur.yml'), encoding='utf-8').read()
    assert 'python simulateur/suivi_sigma_challenger.py .' in w and 'simulateur/rapport_sigma_challenger.json' in w
