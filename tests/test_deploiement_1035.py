"""1035 — le déploiement du worker du site utilise wrangler 4 (wrangler 3.90, installé d'office par l'action, n'arrivait
plus à poser les secrets : « 3 secrets failed to upload ») et se relance quand son propre fichier change."""
import os
import re

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def test_wrangler_4_et_relance():
    y = open(os.path.join(R, '.github', 'workflows', 'deploy_algo.yml'), encoding='utf-8').read()
    assert re.search(r"wranglerVersion: '4\.\d+\.\d+'", y)
    i = y.index('uses: cloudflare/wrangler-action@v3')
    assert y.index("wranglerVersion:", i) < y.index('command: deploy', i)
    # 1040 : les secrets ne sont plus posés par l'action (avant le déploiement) mais par l'étape suivante, après
    j = y.index('- name: Secrets du worker (après le déploiement)')
    assert i < j and 'secrets: |' not in y[i:j]
    assert 'npx --yes wrangler@4.173.1 secret bulk "$F" > /dev/null 2>&1' in y and 'rm -f "$F"' in y
    for k in ('CLE_PRIVEE: ${{ secrets.CLE_PRIVEE }}', 'GH_TOKEN: ${{ secrets.VIDEO_TOKEN || secrets.PAQUET_TOKEN }}', 'RAPIDAPI_KEY: ${{ secrets.RAPIDAPI_KEY }}'):
        assert k in y[j:j + 1500], k
    assert "      - '.github/workflows/deploy_algo.yml'" in y
    assert 'wrangler@3' not in y
    toml = open(os.path.join(R, 'workers', 'algo', 'wrangler.toml'), encoding='utf-8').read()
    assert 'node_compat' not in toml and '[site]' not in toml          # retirés de wrangler 4
