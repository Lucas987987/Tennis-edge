"""597 : pronostics scellés — empreinte publique tout de suite, texte au coffre, révélé seulement quand tous ses matchs
ont commencé depuis 6 h (et qu'aucun n'est annoncé plus tard) ; l'empreinte révélée se recalcule à l'identique."""
import datetime as dt
import gzip
import hashlib
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import sceau as S  # noqa: E402

UTC = dt.timezone.utc


class FauxR2:
    def __init__(self):
        self.m = {}

    def get_with_etag(self, k):
        return (self.m[k], str(hash(self.m[k]))) if k in self.m else None

    def get(self, k):
        return self.m.get(k)

    def put(self, k, data, create_only=False, if_match=None, content_type=None):
        assert not (create_only and k in self.m)
        assert not if_match or if_match == str(hash(self.m[k]))
        self.m[k] = bytes(data)


def site(racine, matchs):
    os.makedirs(os.path.join(racine, 'algo'), exist_ok=True)
    with open(os.path.join(racine, 'algo', 'donnees.json'), 'w', encoding='utf-8') as f:
        json.dump({'matchs': matchs}, f)


def m(uid, debut, p, circuit='CH'):
    return {'uid': uid, 'debut': debut, 'p_home': p, 'circuit': circuit, 'home': 'A', 'away': 'B'}


def test_sceller_puis_reveler(tmp_path):
    r, r2 = str(tmp_path), FauxR2()
    site(r, [m('2026-12-01_a_b', '2026-12-01T10:00', 0.7312), m('2026-12-01_c_d', '2026-12-01T12:00', 0.41),
             m('2026-11-30_e_f', '2026-11-30T08:00', 0.6), m('2026-12-01_g_h', '2026-12-01T13:00', None),
             m('2026-12-01_i_j', '2026-12-01T13:00', 0.5, circuit='ITF')])
    t0 = dt.datetime(2026, 11, 30, 21, 51, tzinfo=UTC)
    S.sceller(r, r2, t0)
    idx = json.load(open(os.path.join(r, S.INDEX), encoding='utf-8'))
    s = idx['sceaux'][0]
    assert s['n'] == 2 and s['jour'] == '2026-11-30' and not s['revele'] and len(s['empreinte']) == 64
    publique = open(os.path.join(r, S.INDEX), encoding='utf-8').read()
    assert '0.7312' not in publique and '2026-12-01_a_b' not in publique        # rien de dévoilé dans le dépôt
    prive = json.loads(r2.m['prive/sceaux/2026-11-30.json'])
    c = prive['sceaux'][0]['contenu']
    assert '2026-12-01_a_b;0.7312\n' in c and '2026-11-30_e_f' not in c and 'i_j' not in c
    assert hashlib.sha256(c.encode()).hexdigest() == s['empreinte']
    S.sceller(r, r2, t0 + dt.timedelta(hours=1))                                # rien de neuf : pas de 2e sceau
    assert len(json.load(open(os.path.join(r, S.INDEX)))['sceaux']) == 1
    # trop tôt (le dernier match a commencé il y a moins de 6 h) : rien n'est révélé
    S.reveler(r, r2, dt.datetime(2026, 12, 1, 17, 0, tzinfo=UTC))
    assert not os.path.exists(os.path.join(r, S.DOSSIER, '2026-11-30.json.gz'))
    # match retardé au lendemain (annoncé plus tard sur le site) : toujours rien
    site(r, [m('2026-12-01_c_d', '2026-12-02T12:00', 0.41)])
    S.reveler(r, r2, dt.datetime(2026, 12, 1, 19, 0, tzinfo=UTC))
    assert not os.path.exists(os.path.join(r, S.DOSSIER, '2026-11-30.json.gz'))
    site(r, [])
    S.reveler(r, r2, dt.datetime(2026, 12, 1, 19, 0, tzinfo=UTC))
    j = json.loads(gzip.decompress(open(os.path.join(r, S.DOSSIER, '2026-11-30.json.gz'), 'rb').read()))
    x = j['sceaux'][0]
    assert hashlib.sha256(x['contenu'].encode()).hexdigest() == s['empreinte'] and 'debuts' not in x
    assert json.load(open(os.path.join(r, S.INDEX)))['sceaux'][0]['revele'] is True


def test_workflows_et_worker():
    w = open(os.path.join(R, '.github', 'workflows', 'pronostics_quotidien.yml'), encoding='utf-8').read()
    i, j = w.index('python scripts/sceau.py sceller'), w.index('name: Publier')
    assert w.index("name: Site public de l'algo") < i < j and '/scripts/sceau.py' in w
    assert 'git add -- algo/sceaux.json' in w and 'git add -- algo/sceaux;' in w
    assert w.index('python scripts/sceau.py sceller') < w.index('python scripts/pronostics_prives.py public .')
    p = open(os.path.join(R, '.github', 'workflows', 'pages.yml'), encoding='utf-8').read()
    assert 'cp algo/sceaux.json _site/algo/' in p and '_site/algo/sceaux/' in p
    k = open(os.path.join(R, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    assert "'/sceaux.json': 'sceaux.json'" in k and 'SCEAUX.test(chemin)' in k and "gz: 'application/gzip' };" in k


def test_page():
    h = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    assert 'id="bilan-sceaux"' in h and 'function verifierSceau(i)' in h and "crypto.subtle.digest('SHA-256'" in h
    assert h.count('sc_titre:') == 2 and h.count('sc_pied:') == 2
