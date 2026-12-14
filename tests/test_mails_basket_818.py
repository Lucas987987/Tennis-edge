"""818 : tous les e-mails aux clients parlent aussi du basket (EuroLeague, EuroCup, NBA en rodage) — sans cote."""
import pathlib
import re
import shutil
import subprocess

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
C = (R / 'workers' / 'algo' / 'comptes.js').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')


def test_textes():
    assert 'export const PLUS_BASKET' in C and '&nbsp;tennis · basket · foot</span>' in C          # en-tête de tous les e-mails
    for f in ('mailFinOffert', 'mailBienvenue'):
        corps = C.split(f'export function {f}(')[1].split('\nexport ')[0]
        assert 'PLUS_BASKET.fr' in corps and 'PLUS_BASKET.en' in corps, f
    assert 'de basket (EuroLeague, EuroCup, NBA) et de foot (Coupes d’Europe et 7 championnats)' in C.split('export function mailEssai(')[1].split('\nexport ')[0]
    assert "5 matchs de tennis, de basket ou de foot" in C and 'seul le match du jour reste ouvert' not in C
    a = V.split('export function mailAccesOuvert(')[1].split('\nexport ')[0]
    assert '🏀 Le basket : EuroLeague, EuroCup et NBA (en rodage)' in a and a.count('au basket (EuroLeague, EuroCup, NBA) et au foot') == 2
    for t in (C, V):
        bas = t.lower()
        assert 'cote juste' not in bas and 'pari gagnant' not in bas


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_rendu():
    js = ("import { mailBienvenue, mailFinOffert, mailEssai } from './comptes.js';"
          "import { mailAccesOuvert } from './ventes.js';"
          "const u = { acces: { formule: 'offert', jusqu_au: '2026-12-12T08:40:00Z' }, parrain_code: 'ABCDEFGH' };"
          "const m = [mailBienvenue(u, 'https://gamesetalgo.com'), mailFinOffert(u, 'https://gamesetalgo.com', true),"
          " mailEssai(u, 3, 'https://gamesetalgo.com'), mailBienvenue(u, 'https://gamesetalgo.com', 'en'),"
          " mailAccesOuvert({ jusquau: '2026-12-12T08:40:00Z', url: 'https://gamesetalgo.com' })];"
          "console.log(JSON.stringify(m.map((x) => x.html + x.texte)));")
    out = subprocess.run(['node', '--input-type=module', '-e', js], cwd=R / 'workers' / 'algo', capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    import json
    H = json.loads(out.stdout)
    assert all(re.search(r'basket', h, re.I) for h in H)
    assert 'EuroLeague, EuroCup et NBA (en rodage)' in H[0] and 'EuroLeague, EuroCup and NBA (early stage)' in H[3]
