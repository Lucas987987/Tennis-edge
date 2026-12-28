# -*- coding: utf-8 -*-
"""1142 : suivi bankroll — page publique, lecteur embarqué (installation), règles de texte."""
import importlib.util
import os
import re

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _lire(*p):
    with open(os.path.join(RACINE, *p), encoding='utf-8') as f:
        return f.read()


def _installer():
    spec = importlib.util.spec_from_file_location('installer_lecteur', os.path.join(RACINE, 'scripts', 'installer_lecteur.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_page_sans_mot_interdit_et_avec_prevention():
    h = _lire('algo', 'bankroll.html')
    bas = h.lower()
    for mot in ('marché', 'pinnacle', 'value bet', 'valuebet', 'conseil de pari'):
        assert mot not in bas, mot
    assert '09 74 75 13 13' in h                                   # Joueurs Info Service
    assert 'jamais envoyée' in h                                   # la photo reste sur le téléphone
    assert "new Worker('/bankroll/api/lecteur_worker.js')" in h and 'tesseract.min.js' not in h   # 1146 : notre lecteur
    assert '<script src="/bankroll/api/lecture.js"></script>' in h


def test_page_publiee_par_pages_yml():
    assert 'cp algo/bankroll.html _site/algo/' in _lire('.github', 'workflows', 'pages.yml')


def test_workflow_du_lecteur():
    y = _lire('.github', 'workflows', 'lecteur_tickets.yml')
    nom = re.search(r'^name: (.+)$', y, re.M).group(1)
    assert ': ' not in nom
    for v in ('tesseract.js-core@5.1.1', '@tesseract.js-data/fra@1.0.0'):
        assert v in y                                              # versions figées
    assert 'rapidapi' not in y.lower()


def test_installer_verifie_les_fichiers(tmp_path):
    m = _installer()
    for f in ('tesseract-core-lstm.wasm.js', 'fra.traineddata.gz', 'tesseract-core-simd-lstm.wasm.js', 'LISEZ.md', '..x.js'):
        (tmp_path / f).write_bytes(b'x')
    assert m.fichiers(str(tmp_path)) == ['fra.traineddata.gz', 'tesseract-core-lstm.wasm.js', 'tesseract-core-simd-lstm.wasm.js']
    (tmp_path / 'tesseract-core-lstm.wasm.js').unlink()
    with pytest.raises(SystemExit):
        m.fichiers(str(tmp_path))
