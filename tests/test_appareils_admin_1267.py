# 1267 (02/01/2027, Lucas : « comptes créés plusieurs fois avec le même appareil ? ») — la carte admin « 📱 Comptes du même
# appareil » : route protégée par la page admin, adresses masquées, jamais l'empreinte entière, test node enregistré.
from pathlib import Path

R = Path(__file__).resolve().parent.parent
C = (R / 'workers' / 'algo' / 'comptes.js').read_text(encoding='utf-8')


def test_route_carte_et_script():
    assert "if (p === '/compte/admin/api/appareils' && req.method === 'GET') return rep({ ok: true, ...(await comptesMemeAppareil(env)) });" in C
    assert '<div class="c" id="app1267"><b>📱 Comptes du même appareil</b>' in C and 'function appareils(){' in C
    assert 'renouv();appareils();' in C
    i = C.index('export async function comptesMemeAppareil(env')
    f = C[i:C.index('export function offrirEssai', i)]
    assert 'masquer(' in f and 'r.slice(0, 6)' in f and 'CF-Connecting-IP' not in f


def test_node_enregistre():
    d = (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_appareils_1267.mjs' in d
