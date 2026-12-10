# -*- coding: utf-8 -*-
"""04/12/2026 (paquet 697, Lucas : « il faudrait que les personnes créent des comptes pour avoir les % des matchs ») —
sans compte : le % d'un match à venir n'est ni dans les données servies, ni dans le dépôt public, ni dans les pages Google ;
avec un compte gratuit confirmé : le % de chaque match (site_compte.json) ; le détail reste à l'accès Plus."""
import datetime as dt
import pathlib
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'scripts'))
import site_leger as SL  # noqa: E402

P = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
W = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')


def _site():
    return {'match_du_jour': {'uid': 'o'}, 'matchs': [
        {'uid': 'o', 'debut': '2026-12-05T12:00', 'home': 'O', 'away': 'P', 'p_home': .7, 'sets': {}},
        {'uid': 'f', 'debut': '2026-12-05T12:00', 'home': 'F', 'away': 'G', 'p_home': .62, 'sets': {}, 'fiabilite': {'note': 80}},
        {'uid': 'c', 'debut': '2026-12-04T10:00', 'home': 'C', 'away': 'D', 'p_home': .55, 'sets': {}}]}


def test_trois_versions():
    t = dt.datetime(2026, 12, 4, 20, 0, tzinfo=dt.timezone.utc)
    sans, avec = SL.libre(_site(), t), SL.libre(_site(), t, pct=True)
    s, a = {m['uid']: m for m in sans['matchs']}, {m['uid']: m for m in avec['matchs']}
    assert 'sets' in s['o'] and 'sets' in a['o']                              # les matchs offerts restent complets
    assert 'p_home' not in s['f'] and a['f']['p_home'] == .62                 # à venir : le % avec un compte seulement
    assert 'sets' not in a['f'] and 'fiabilite' not in a['f']                 # jamais le détail
    assert s['c']['p_home'] == .55 and a['c']['p_home'] == .55                # commencé : le % pour tous (paquet 390)
    assert (sans['acces'], avec['acces']) == ('libre', 'compte')


def test_worker_sert_le_pourcentage_aux_comptes_confirmes():
    assert "compte = !!(u && u.verifie)" in W and "compte ? (COMPTES[chemin] || 'site_compte.json')" in W   # 846 : + basket et NBA
    assert "'X-Acces': plus ? 'plus' : compte ? 'compte' : 'libre'" in W
    assert "(compte ? await depuisR2(env, 'site/algo/' + (LIBRES[chemin] || 'site_libre.json')) : null)" in W


def test_page_propose_le_compte():
    for k in ('verrou_titre_compte', 'verrou_compte', 'verrou_verif', 'verrou_b_compte', 'verrou_cta_gratuit', 'top_compte'):
        assert P.count(k + ':') == 2, k
    assert "if (sansPct && !(COMPTE && COMPTE.verifie))" in P and 'filter:blur(6px)' in P
    assert "plus_comp_tete:['', 'Compte gratuit', 'Plus']" in P and "plus_comp_tete:['', 'Free account', 'Plus']" in P
    assert '${noteCompte || notePlus}' in P


def test_worker_syntaxe():
    r = subprocess.run(['node', '--check', str(R / 'workers' / 'algo' / 'worker.js')], capture_output=True)
    assert r.returncode == 0, r.stderr
