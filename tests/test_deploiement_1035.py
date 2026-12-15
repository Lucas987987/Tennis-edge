"""1035 — le déploiement du worker du site utilise wrangler 4 (wrangler 3.90, installé d'office par l'action, n'arrivait
plus à poser les secrets : « 3 secrets failed to upload ») et se relance quand son propre fichier change."""
import os
import re

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def test_wrangler_4_et_relance():
    y = open(os.path.join(R, '.github', 'workflows', 'deploy_algo.yml'), encoding='utf-8').read()
    assert re.search(r"wranglerVersion: '4\.\d+\.\d+'", y)
    i = y.index('uses: cloudflare/wrangler-action@v3')
    assert y.index("wranglerVersion:", i) < y.index('secrets: |', i)
    assert "      - '.github/workflows/deploy_algo.yml'" in y
    assert 'wrangler@3' not in y
    toml = open(os.path.join(R, 'workers', 'algo', 'wrangler.toml'), encoding='utf-8').read()
    assert 'node_compat' not in toml and '[site]' not in toml          # retirés de wrangler 4
