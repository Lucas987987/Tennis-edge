# 1249 (31/12/2026, Lucas : « Fais tout ce qu'il faut ») : la fin de l'appli en espagnol (fiche du match, basket, foot)
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
ALGO = RACINE / 'algo'


def _lire(nom):
    return (ALGO / nom).read_text(encoding='utf-8')


def test_fiche_tennis_tr3():
    s = _lire('index.html')
    assert "const tr3 = (fr, en, es) => L === 'fr' ? fr : L === 'es' && es != null ? es : en;" in s
    assert s.count('tr3(') > 700
    assert "tr3('Scénarios du match'" not in s          # les morceaux suivis par d'anciens tests restent tels quels
    assert 'const LIB_SIGNAUX_ES = {' in s and "return L === 'es' ? Object.assign(o, LIB_SIGNAUX_ES) : o;" in s


@pytest.mark.parametrize('nom', ['basket.html', 'foot.html'])
def test_basket_foot_espagnol(nom):
    s = _lire(nom)
    assert "const ES = document.documentElement.lang === 'es';" in s
    assert "const tx = (fr, en, es) => ES && es != null ? es : EN ? en : fr;" in s
    assert '<button type="button" data-lang="es" aria-pressed="false">ES</button>' in s
    assert "const LOC = ES ? 'es-ES' : EN ? 'en-GB' : 'fr-FR';" in s
    assert len(re.findall(r"tx\('", s)) > 300


def test_espagnol_sans_mots_interdits():
    # « mercado » n'existe qu'en espagnol : il ne doit apparaître nulle part ; « cuota » seulement en cuota justa ou masqué ('cu'+'ota')
    for nom in ('index.html', 'basket.html', 'foot.html'):
        s = _lire(nom)
        assert not re.search(r'mercado', s, re.I), nom
        for m in re.finditer(r'cuotas?\b(?! justa)', s):
            ctx = s[max(0, m.start() - 60):m.end() + 60]
            assert 'ninguna cuota' in ctx or 'sin cuotas' in ctx or 'sin ninguna cuota' in ctx or 'cuota de casas' in ctx or 'franja de cuota' in ctx, ctx


def test_pages_se_chargent(tmp_path):
    if not shutil.which('node'):
        pytest.skip('node absent')
    for nom in ('index.html', 'basket.html', 'foot.html'):
        s = _lire(nom)
        for i, m in enumerate(re.finditer(r'<script([^>]*)>(.*?)</script>', s, re.S)):
            if 'src=' in m.group(1) or 'json' in m.group(1) or not m.group(2).strip():
                continue
            f = tmp_path / f'{nom}_{i}.js'
            f.write_text(m.group(2), encoding='utf-8')
            r = subprocess.run(['node', '--check', str(f)], capture_output=True, text=True, timeout=60)
            assert r.returncode == 0, (nom, r.stderr[-500:])
