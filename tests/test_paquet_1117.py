"""1117 : Releases supprimées seulement si tout est au coffre ; cotes de secours TennisApi ; pannes réparées."""
import datetime as dt
import gzip
import hashlib
import json
import os
import subprocess
import sys

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
import cotes_secours as CS  # noqa: E402
import r2_io  # noqa: E402
import releases_supprimer_1117 as RS  # noqa: E402


class R2:
    def __init__(self, o=None, casse=()):
        self.o, self.casse = dict(o or {}), casse

    def get(self, k):
        return self.o.get(k)

    def get_with_etag(self, k):
        d = self.o.get(k)
        return (d, hashlib.md5(d).hexdigest()) if d is not None else (None, None)

    def put(self, k, data, create_only=False, if_match=None, **_):
        if create_only and k in self.o:
            raise r2_io.PreconditionFailed(k)
        if if_match and hashlib.md5(self.o[k]).hexdigest() != if_match:
            raise r2_io.PreconditionFailed(k)
        self.o[k] = b'abime' if any(c in k for c in self.casse) else bytes(data)


def gz(*l):
    return gzip.compress(('\n'.join(l) + '\n').encode())


class GH:
    def __init__(self, rel):
        self.rel, self.sup = rel, []

    def __call__(self, *a):
        if a[1] == 'list':
            return 0, json.dumps([{'tagName': t} for t in self.rel]), ''
        t = a[2]
        if a[1] == 'view':
            return 0, json.dumps({'assets': [{'name': n, 'size': len(d)} for n, d in self.rel[t].items()]}), ''
        if a[1] == 'download':
            n, d = a[a.index('--pattern') + 1], a[a.index('--dir') + 1]
            with open(os.path.join(d, n), 'wb') as f:
                f.write(self.rel[t][n])
            return 0, '', ''
        self.sup.append(t)
        del self.rel[t]
        return 0, '', ''


def test_supprime_ce_qui_est_au_coffre_et_rien_d_autre():
    a, b = gz('1', '2'), gz('3')
    g = GH({'ticks-2026-08': {'pm.jsonl.gz': a, 'kx.jsonl.gz': b}, 'curves-2026-W33': {'hist_book_x.jsonl.gz': b}, 'v1.0': {'x': b}})
    r2 = R2({'parts/ticks/pm.jsonl.gz': gz('1', '2', '9'), 'parts/ticks/kx.jsonl.gz': b, 'parts/hist/hist_book_x.jsonl.gz': b})
    assert RS.passage(r2, 'controler', g, lambda *_: 0) == 0 and g.sup == []
    assert RS.passage(r2, 'supprimer', g, lambda *_: 0) == 0
    assert sorted(g.sup) == ['curves-2026-W33', 'ticks-2026-08'] and list(g.rel) == ['v1.0']


def test_tick_absent_recopie_puis_supprime_mais_courbe_gardee():
    b = gz('3')
    g = GH({'ticks-2026-08': {'pm.jsonl.gz': b}, 'curves-2026-06': {'hist_book_2026-06.jsonl.gz': b}})
    r2 = R2()
    assert RS.passage(r2, 'supprimer', g, lambda *_: 0) == 1
    assert g.sup == ['ticks-2026-08'] and r2.o['prive/releases_1117/ticks-2026-08/pm.jsonl.gz'] == b
    assert r2.o['prive/releases_1117/curves-2026-06/hist_book_2026-06.jsonl.gz'] == b


def test_copie_abimee_ou_lignes_manquantes_rien_n_est_supprime():
    g = GH({'ticks-2026-08': {'pm.jsonl.gz': gz('1', '2')}})
    r2 = R2({'parts/ticks/pm.jsonl.gz': gz('1')}, casse=('releases_1117/ticks-2026-08/',))
    assert RS.passage(r2, 'supprimer', g, lambda *_: 0) == 1 and g.sup == []


T0 = dt.datetime(2027, 1, 16, 9, 0, tzinfo=dt.timezone.utc)


class Api:
    restant, codes = 9000, {}

    def __init__(self, matchs, stop=99):
        self.m, self.n, self.vus, self.stop = matchs, 0, [], stop

    def get(self, ch):
        if self.n >= self.stop:
            raise CS.FM.QuotaAtteint('budget')
        self.n += 1
        if ch.endswith('/categories'):
            return 200, {'categories': [{'category': {'id': 3, 'name': 'ATP'}}]}
        if '/category/' in ch:
            return 200, {'events': [{'id': i, 'startTimestamp': int((T0 + dt.timedelta(hours=h)).timestamp()), 'status': {'type': 'notstarted'},
                                     'homeTeam': {'name': f'A{i}'}, 'awayTeam': {'name': f'B{i}'}, 'tournament': {'name': 'Melbourne'}}
                                    for i, h in self.m]}
        self.vus.append(ch)
        return 200, {'markets': [{'marketId': 1, 'marketName': 'Full time', 'choices': [
            {'name': '1', 'fractionalValue': '4/5', 'initialFractionalValue': '1/1'}, {'name': '2', 'fractionalValue': '1/1', 'initialFractionalValue': '4/5'}]},
            {'marketId': 9, 'marketName': 'Total games', 'choiceGroup': '22.5', 'choices': [{'name': 'Over', 'fractionalValue': '10/11'}]}]}


def lire(r2):
    return [json.loads(x) for x in gzip.decompress(r2.o['prive/cotes_secours/2027-01-16.jsonl.gz']).decode().splitlines()]


class Horloge:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def dormir(self, s):
        self.t += dt.timedelta(seconds=s)


def test_boucle_5_min_une_seule_liste_et_ajout_seul():
    r2, msg, h = R2(), [], Horloge(T0)
    api = Api([(1, 0.9), (2, 10), (3, 40)])
    api.restant, api.reset_s = CS.RESERVE + 10 * 288, 86400                          # 10 requêtes par passage
    assert CS.boucle(api, r2, 25, h, h.dormir, msg.append) == 6
    assert '/event/1/' in api.vus[0]                                                 # le plus proche d'abord
    L = lire(r2)
    par = {k: sum(x['id'] == f'tennisapi_{k}' for x in L) for k in (1, 2, 3)}
    assert par == {1: 6, 2: 6, 3: 1}                                                 # quota en trop : le match à 10 h aussi ; pas celui à 40 h
    assert api.n == 6 + 13                                                           # 3 jours × 2 requêtes de liste, une seule fois
    assert L[0]['v'] == [1.8, 2.0] and L[0]['ouverture'] == [2.0, 1.8] and L[0]['source'] == 'tennisapi_1' and len(L[0]['marches']) == 2
    assert len(msg) == 1 and 'ATP : 3 sur 3' in msg[0]


def test_part_du_quota():
    assert CS.part(None, None) == 10
    assert CS.part(CS.RESERVE, 3600) == 0 and CS.part(CS.RESERVE - 1, 3600) == 0
    assert CS.part(CS.RESERVE + 1200, 3600 * 10) == 10                                # 120 passages restants
    assert CS.part(15000, 600) == CS.MAX_PASSAGE


def test_quota_serre_seuls_les_plus_proches():
    m = [{'id': f'tennisapi_{i}', 'commence_time': (T0 + dt.timedelta(hours=x)).strftime('%Y-%m-%dT%H:%M:%SZ')} for i, x in ((1, 9), (2, .5), (3, 3))]
    assert [x['id'] for x in CS.a_relever(m, {}, T0, 2)] == ['tennisapi_2', 'tennisapi_3']
    e = {x['id']: {'t': (T0 - dt.timedelta(minutes=10)).isoformat()} for x in m}
    assert [x['id'] for x in CS.a_relever(m, e, T0, 1)] == ['tennisapi_2']


def test_cotes_arret_de_quota_garde_ce_qui_est_lu():
    r2, h = R2(), Horloge(T0)
    api = Api([(1, 1), (2, 3)], stop=7)
    api.reset_s = 3600
    assert CS.boucle(api, r2, 25, h, h.dormir, lambda *_: 0) == 1 and len(lire(r2)) == 1


@pytest.mark.parametrize('x,v', [('4/5', 1.8), ('1.95', 1.95), ('0/1', None), (None, None), ('1/0', None)])
def test_decimale(x, v):
    assert CS.decimale(x) == v


def test_courbes_r2_sans_parts_n_est_plus_rouge(tmp_path):
    assert subprocess.run([sys.executable, os.path.abspath(os.path.join(R, 'scripts', 'courbes_r2.py'))], cwd=tmp_path, capture_output=True).returncode == 0
    (tmp_path / 'parts').mkdir()
    assert subprocess.run([sys.executable, os.path.abspath(os.path.join(R, 'scripts', 'courbes_r2.py'))], cwd=tmp_path, capture_output=True).returncode == 0


def test_video_question_chemin_absolu():
    s = open(os.path.join(R, 'scripts', 'video_question.py'), encoding='utf-8').read()
    assert s.index('sortie = os.path.abspath(sortie)') < s.index("'+faststart', sortie], check=True, cwd=dossier)")


def test_workflow_extrait_tous_les_modules_du_releve():
    y = open(os.path.join(R, '.github', 'workflows', 'cotes_secours.yml'), encoding='utf-8').read()
    for m in ('cotes_secours', 'matchs_tennisapi', 'feuilles_match', 'r2_io', 'discret'):
        assert f'            /scripts/{m}.py\n' in y
    assert 'cotes_secours.py 25' in y
