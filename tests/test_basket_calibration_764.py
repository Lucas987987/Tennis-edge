"""764 : calibration des « au moins N » pour les 8 statistiques que l'étude 758 n'avait pas pu calibrer (basket privé)."""
import json
import pathlib
import random
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_calibration_stats as EC  # noqa: E402

SRC = (R / 'basket/etude_calibration_stats.py').read_text(encoding='utf-8')
ETUDE = json.loads((R / 'basket/etude_calibration_stats.json').read_text(encoding='utf-8'))
HUIT = ['minutes', 't3_reussis', 'lf_reussis', 'lf_tentes', 'rebonds_off', 'contres', 'pertes', 'interceptions']
TA = [[0.2, 0.18, 0.02], [1.0, 0.6, 0.25, 0.08, 0.01], [3.0, 0.95, 0.8, 0.55, 0.3, 0.12, 0.03]]      # loi empirique
TB = [[0.2, 0.25, 1.0], [1.0, 0.95, 1.2], [3.0, 2.8, 1.6]]                                          # binomiale négative

# La fonction JS de référence (celle à poser dans algo/basket.html) : elle doit rendre les mêmes nombres que Python.
JS = r"""
function pAuMoinsStat(loi, T, att, n) {
  n = Math.ceil(n);
  if (n <= 0) return 1;
  const lire = c => {
    const v = t => (c < t.length ? t[c] : 0);
    if (att <= T[0][0]) return v(T[0]);
    for (let i = 1; i < T.length; i++) {
      const a = T[i - 1], b = T[i];
      if (att <= b[0]) return v(a) + (v(b) - v(a)) * (att - a[0]) / (b[0] - a[0]);
    }
    return v(T[T.length - 1]);
  };
  if (loi === 'empirique') return Math.min(1, Math.max(0, lire(n)));
  const mu = lire(1), phi = lire(2);
  if (mu <= 0) return 0;
  const poisson = phi <= 1.001, r = poisson ? 0 : mu / (phi - 1), q = 1 - 1 / phi;
  let p = poisson ? Math.exp(-mu) : Math.pow(phi, -r), cumul = 0;
  for (let k = 0; k < n; k++) { cumul += p; p *= poisson ? mu / (k + 1) : (k + r) / (k + 1) * q; }
  return Math.min(1, Math.max(0, 1 - cumul));
}
"""


def test_regle_ecrite_avant():
    tete = SRC.split('import datetime')[0]                       # tout est dit avant la première ligne de code
    for x in ('RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)', 'validation 2015-16 → 2019-20 UNIQUEMENT',
              'UNE SEULE FOIS sur 2021-22 → 2025-26', '≤ 3 points', "au moins 200 questions", '(A) LOI EMPIRIQUE ENTIÈRE',
              '(B) BINOMIALE NÉGATIVE', "(A) s'il est calibré, sinon (B) s'il l'est, sinon AUCUN", 'aucune cote'):
        assert x in tete, x
    assert EC.STATS == HUIT and EC.ORDRE == ['A', 'B'] and EC.TRANCHES == 20
    assert EC.largeur('minutes') == 6 and EC.largeur('contres') == 3
    assert (EC.VALIDATION, EC.JUGER) == ((2015, 2019), (2021, 2025)) or EC.VALIDATION[0] < EC.JUGER[0]


@pytest.mark.parametrize('loi,T', [('empirique', TA), ('binomiale_negative', TB)])
def test_probabilites(loi, T):
    for att in (0.0, 0.1, 0.2, 0.6, 1.0, 2.2, 3.0, 9.0):
        p = [EC.p_au_moins(loi, T, att, n) for n in range(-2, 15)]
        assert all(0 <= x <= 1 for x in p)
        assert all(a >= b - 1e-12 for a, b in zip(p, p[1:])), (att, p)       # décroît avec N
        assert p[0] == p[2] == 1.0 and p[-1] < 0.01                          # N ≤ 0 : certain ; N énorme : presque jamais
    assert EC.p_au_moins(loi, T, 0.6, 1.5) == EC.p_au_moins(loi, T, 0.6, 2)  # nombre entier : « au moins 1,5 » = « au moins 2 »


def test_lecture_de_la_table():
    assert EC.p_au_moins('empirique', TA, 1.0, 2) == 0.25                    # pile sur une tranche
    assert abs(EC.p_au_moins('empirique', TA, 0.6, 1) - 0.39) < 1e-12        # à mi-chemin de deux tranches
    assert EC.p_au_moins('empirique', TA, 0.0, 1) == 0.18 and EC.p_au_moins('empirique', TA, 50, 1) == 0.95   # extrêmes à plat
    assert EC.p_au_moins('empirique', TA, 0.2, 3) == 0.0                     # ligne plus courte : jamais vu
    assert abs(EC.p_au_moins('binomiale_negative', TB, 0.2, 1) - (1 - 2.718281828459045 ** -0.25)) < 1e-12   # φ = 1 : Poisson
    mu, phi = 2.8, 1.6                                                       # binomiale négative : P(0) = φ^(−μ/(φ−1))
    assert abs(EC.p_au_moins('binomiale_negative', TB, 3.0, 1) - (1 - phi ** (-mu / (phi - 1)))) < 1e-12


def test_apprentissage_sur_donnees_fictives():
    rnd = random.Random(764)
    att = [rnd.random() * 3 for _ in range(20000)] + [0.0] * 3000            # beaucoup de 0 : tranches fusionnées
    reel = [sum(rnd.random() < a / 12 for _ in range(12)) for a in att]
    A, B = EC.table_empirique(att, reel), EC.table_binomiale(att, reel)
    for T in (A, B):
        assert 2 <= len(T) <= 20 and all(a[0] < b[0] for a, b in zip(T, T[1:]))      # valeur attendue strictement croissante
    assert all(0 <= x <= 1 for t in A for x in t[1:]) and all(all(a >= b for a, b in zip(t[1:], t[2:])) for t in A)
    assert all(t[2] >= 1 for t in B) and abs(B[-1][1] - B[-1][0]) < 0.15
    lignes = list(zip(att, reel))
    assert EC.EQ.fiabilite(EC.questions(lignes, 'empirique', A, 'contres'))['calibree']        # la loi apprise se retrouve
    q = EC.questions([(2.4, 3)], 'empirique', A, 'contres')
    assert len(q) == 5 and [y for _, y in q] == [1, 1, 1, 0, 0]              # N de 1 à 5 (N ≥ 1), réel 3


def test_sortie_coherente():
    assert list(ETUDE['stats']) == HUIT and ETUDE['paquet'] == 764
    assert sorted(ETUDE['calibrees'] + ETUDE['non_calibrees']) == sorted(HUIT)
    for s, x in ETUDE['stats'].items():
        C = x['candidats']
        assert set(C) == {'A', 'B'} and C['A']['loi'] == 'empirique' and C['B']['loi'] == 'binomiale_negative'
        for c in C.values():                                                 # le verdict se recalcule depuis les tranches
            for f in [c['fiabilite'], *c['par_circuit'].values()]:
                ok = all(abs(t['annonce'] - t['reel']) <= 3 for t in f['tranches'] if t['n'] >= 200)
                assert f['calibree'] == ok and sum(t['n'] for t in f['tranches']) == f['questions']
            assert set(c['par_circuit']) == {'euroleague', 'eurocup'}
            assert c['circuits_en_echec'] == [k for k, f in c['par_circuit'].items() if not f['calibree']]
            assert sum(f['questions'] for f in c['par_circuit'].values()) == c['fiabilite']['questions']
        attendu = next((k for k in ('A', 'B') if C[k]['fiabilite']['calibree']), None)   # le premier calibré, dans l'ordre
        assert x['retenu'] == attendu and x['calibree'] == bool(attendu) and (s in ETUDE['calibrees']) == bool(attendu)
        if not attendu:
            assert x['table'] is None and x['loi'] is None and x['fiabilite'] is None    # rien de retenu : rien à lire
            continue
        T = x['table']
        assert T == C[attendu]['table'] and x['loi'] == C[attendu]['loi'] and x['fiabilite']['calibree']
        assert all(a[0] < b[0] for a, b in zip(T, T[1:])) and len(json.dumps(T)) < 10000   # petite table
        for att in (0, 0.3, 1.2, 4, 12, 25, 40):
            p = [EC.p_au_moins(x['loi'], T, att, n) for n in range(0, 60)]
            assert all(0 <= v <= 1 for v in p) and all(a >= b - 1e-12 for a, b in zip(p, p[1:])), (s, att)


def test_rien_de_public_ni_cote():
    bas = (SRC + json.dumps(ETUDE, ensure_ascii=False)).lower()
    for mot in ('cotes', 'pinnacle', 'bookmaker', 'parier', 'api_key', 'secret'):
        assert mot not in bas, mot
    assert 'aucune cote' in bas
    assert "'questions2': questions_calibrees_764()" in (R / 'basket/previsions.py').read_text(encoding='utf-8')   # branché (764)


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_js_egal_python(tmp_path):
    cas = [(loi, T, att, n) for loi, T in (('empirique', TA), ('binomiale_negative', TB))
           for att in (0, 0.2, 0.6, 1, 2.2, 3, 9) for n in (-1, 0, 1, 1.5, 2, 4, 7, 30)]
    reel = next((x for x in ETUDE['stats'].values() if x['table']), None)
    if reel:
        cas += [(reel['loi'], reel['table'], att, n) for att in (0.5, 7.3, 18.2, 31) for n in (1, 5, 12, 20, 33)]
    f = tmp_path / 'p.js'
    f.write_text(JS + f'\nconst C = {json.dumps(cas)};\nconsole.log(JSON.stringify(C.map(c => pAuMoinsStat(...c))));', encoding='utf-8')
    r = subprocess.run(['node', str(f)], capture_output=True, text=True, check=True)
    js_v = json.loads(r.stdout)
    py_v = [EC.p_au_moins(*c) for c in cas]
    assert len(js_v) == len(py_v) and all(abs(a - b) < 1e-9 for a, b in zip(js_v, py_v))
