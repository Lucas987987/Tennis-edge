# -*- coding: utf-8 -*-
"""1111 (22/12/2026, Lucas : « retire les autres relevés ») — nos relevés quittent le dépôt public pour le coffre R2 privé
(scripts/releves_prives.py : familles, lecteurs, rédacteurs, verrou ; scripts/coffre_releves_1111.py : recopie vérifiée
depuis l'historique git). Suite du paquet 1109, même méthode, mêmes garde-fous.
Coffre simulé en mémoire (tests/r2_fakes.FakeS3, aucun réseau), petits dépôts git dans tmp_path : aucun fichier du dépôt
n'est écrit. Garde-fous : aucun workflow ne fait « git add » d'un de ces chemins ; aucun ne revient dans le dépôt (absent
ou identique à l'état d'avant le paquet) ; plus de valeur pin_cotes ni de nom du fournisseur dans les fichiers publics ;
journal public sans les mots interdits."""
import gzip
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'tests'))
import coffre_releves_1111 as CM  # noqa: E402
import r2_io  # noqa: E402
import releves_prives as RP  # noqa: E402
from r2_fakes import FakeS3, install, uninstall  # noqa: E402

WF = R / '.github' / 'workflows'


def _git(d, *a):
    return subprocess.run(['git', '-C', str(d), '-c', 'user.name=t', '-c', 'user.email=t@t', *a],
                          capture_output=True, check=True).stdout


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _l(*uids):
    return b''.join(b'{"uid": "%s"}\n' % u.encode() for u in uids)


def _gz(*uids):
    return gzip.compress(_l(*uids), mtime=0)


@pytest.fixture
def coffre():
    fake = FakeS3()
    install(fake, 'off')
    yield fake
    uninstall()


def _r2(fake):
    return r2_io.R2(fake, r2_io.DEFAULT_BUCKET)


# ── migration depuis l'historique git ────────────────────────────────────────────────────────────────────────────────
def _depot(tmp_path, supprimer=True):
    """Dépôt git : relevés commités, prolongés par un 2e commit, puis retirés (comme à l'application du paquet)."""
    d = tmp_path / 'depot'
    (d / 'parts').mkdir(parents=True)
    (d / 'odds_alerts_log').mkdir()
    (d / 'simulateur' / 'journal_pronostics').mkdir(parents=True)
    _git(d, 'init', '-q')
    f = {
        'parts/hist_book_2026-W49.jsonl.gz': _gz('a', 'b'),
        'parts/hist_set1_2026-W50.jsonl': _l('s1'),
        'parts/hist_derives_2026-W50.jsonl': _l('d1'),
        'parts/pm_ticks_2026-12-09.jsonl.gz': _gz('p1', 'p2'),
        'parts/RELEASES_R2_STATE.json': b'{}',                                     # hors familles : jamais touché
        'hist_book_2026-W38_2.jsonl.gz': _gz('r1'),
        'odds_alerts_log/odds_alerts_log_2026-11.jsonl': _l('m1', 'm2'),
        'odds_alerts_log/odds_alerts_log_2026-12.jsonl': _l('m3'),
        'odds_alerts_log.jsonl': _l('m1', 'm2'),
        'backtest_tennis.csv': b'uid;resultat\nx;1\n',
        'money_flow.jsonl': _l('f1'),
        'book_lag_report.json': b'{"v": 1}',
    }
    f['odds_alerts_log/MIGRATION.json'] = json.dumps({
        'legacy_size': len(_l('m1', 'm2')), 'legacy_sha256': _sha(_l('m1', 'm2')), 'legacy_lignes': 2,
        'partitions': [{'fichier': 'odds_alerts_log_2026-11.jsonl', 'octets': len(_l('m1', 'm2')), 'lignes': 2,
                        'sha256': _sha(_l('m1', 'm2'))}]}).encode()
    pin = (json.dumps({'uid': 'u1', 'pronostique_le': 'p', 'pin_cotes': [1.5, 2.6], 'surface': 'Hard'}) + '\n'
           + json.dumps({'uid': 'u2', 'pin_cotes': None, 'surface': 'Clay'}) + '\n')
    f['simulateur/pronostics_log.jsonl'] = pin.encode()
    f['simulateur/journal_pronostics/2026-10-22.jsonl.gz'] = gzip.compress(
        b'{"uid":"u1","pin_cotes":[2.22,1.689],"matchs_joues":[1,2]}\n', mtime=0)
    for p, b in f.items():
        (d / p).write_bytes(b)
    _git(d, 'add', '-A')
    _git(d, 'commit', '-qm', 'base')
    with open(d / 'odds_alerts_log' / 'odds_alerts_log_2026-12.jsonl', 'ab') as h:
        h.write(_l('m4'))
    (d / 'backtest_tennis.csv').write_bytes(b'uid;resultat\nx;1\ny;0\n')
    _git(d, 'add', '-A')
    _git(d, 'commit', '-qm', 'collecte')
    final = {p: (d / p).read_bytes() for p in f}
    if supprimer:
        for p in f:
            if RP.famille_de(p):
                _git(d, 'rm', '-q', '--', p)
        import pronostics_prives as PRP
        for p in ('simulateur/pronostics_log.jsonl',):
            (d / p).write_text(''.join(PRP.sans_pin_cotes(x) + '\n' for x in pin.split('\n')[:-1]), encoding='utf-8')
        PRP._ecrire_gz(str(d / 'simulateur/journal_pronostics/2026-10-22.jsonl.gz'),
                       '{"uid":"u1","matchs_joues":[1,2]}\n')
        _git(d, 'add', '-A')
        _git(d, 'commit', '-qm', 'Paquet appliqué')
    return d, final


def _inv(final):
    return {p: len(b) for p, b in final.items() if RP.famille_de(p)}


def test_migration_depuis_l_historique_git_sans_perte(tmp_path, coffre):
    d, final = _depot(tmp_path)
    assert not (d / 'backtest_tennis.csv').exists() and not (d / 'parts' / 'hist_book_2026-W49.jsonl.gz').exists()
    r2 = _r2(coffre)
    coffre.put_raw('chaud/journaux/odds_alerts_log/odds_alerts_log_2026-12.jsonl', _l('m3', 'm4', 'm5'))  # photo git en retard
    for fam in ('courbes', 'derives', 'pm_ticks', 'reliques', 'alertes', 'backtest', 'money_flow', 'book_lag'):
        code, st = CM.migrer_famille(r2, fam, str(d), inventaire=_inv(final))
        assert code == 0 and st['marqueur'] and not st['echecs'], (fam, st)
    # octet pour octet, sha256 compris (les familles en ajout seul peuvent être prolongées par les copies chaudes)
    for p in ('parts/hist_book_2026-W49.jsonl.gz', 'parts/hist_set1_2026-W50.jsonl', 'parts/pm_ticks_2026-12-09.jsonl.gz',
              'hist_book_2026-W38_2.jsonl.gz', 'backtest_tennis.csv', 'money_flow.jsonl', 'book_lag_report.json',
              'odds_alerts_log/odds_alerts_log_2026-11.jsonl', 'odds_alerts_log/MIGRATION.json',
              'parts/hist_derives_2026-W50.jsonl'):
        assert coffre.raw(CM.cle_de(p)) == final[p], p
    assert CM.cle_de('parts/hist_book_2026-W49.jsonl.gz') == 'parts/hist/hist_book_2026-W49.jsonl.gz'
    assert CM.cle_de('parts/hist_derives_2026-W50.jsonl') == 'prive/derives/hist_derives_2026-W50.jsonl'
    assert CM.cle_de('parts/pm_ticks_2026-12-09.jsonl.gz') == 'parts/ticks/pm_ticks_2026-12-09.jsonl.gz'
    assert CM.cle_de('book_lag_report.json') == 'prive/book_lag_report.json'                  # groupe du paquet 352
    assert coffre.raw('parts/RELEASES_R2_STATE.json') is None
    # la dernière version git (2e commit) et la ligne qui n'était qu'au coffre chaud
    assert coffre.raw('prive/odds_alerts_log/odds_alerts_log_2026-12.jsonl') == _l('m3', 'm4', 'm5')
    m = json.loads(coffre.raw(RP.cle_marqueur('alertes')))
    assert m['paquet'] == 1111 and m['lignes_chaudes_ajoutees'] == 1
    assert m['controle_migration_json'] == {'present': True, 'listees': 1, 'conformes': 1, 'ancien_fichier': True}
    assert all(e['sha256_git'] for e in m['fichiers'].values())
    # manifestes des lecteurs (materialize_hist, sync_from_r2)
    hist = json.loads(coffre.raw('parts/hist/_manifest.json'))['files']
    assert hist['hist_book_2026-W49.jsonl.gz']['sha256'] == _sha(final['parts/hist_book_2026-W49.jsonl.gz'])
    pm = json.loads(coffre.raw('parts/ticks/_manifest_pm.json'))['files']
    assert pm['pm_ticks_2026-12-09.jsonl.gz']['lines'] == 2


def test_migration_idempotente_et_coffre_plus_long(tmp_path, coffre):
    d, final = _depot(tmp_path)
    r2 = _r2(coffre)
    coffre.put_raw('parts/ticks/pm_ticks_2026-12-09.jsonl.gz', _gz('p1', 'p2') + _gz('p3'))   # copie R2 du collecteur
    assert CM.migrer_famille(r2, 'pm_ticks', str(d), inventaire=_inv(final))[1]['prolonges'] == 1
    puts = coffre.count('PUT')
    code, st = CM.migrer_famille(r2, 'pm_ticks', str(d), inventaire=_inv(final))
    assert code == 0 and st['deja'] and coffre.count('PUT') == puts
    code, st = CM.migrer_famille(r2, 'pm_ticks', str(d), verifier=True, inventaire=_inv(final))
    assert code == 0 and st['prolonges'] == 1 and not st['echecs']


def test_fichier_entier_deja_au_coffre_garde_et_copie_a_part(tmp_path, coffre):
    d, final = _depot(tmp_path)
    coffre.put_raw('prive/book_lag_report.json', b'{"v": 2}')                         # son rédacteur l'y envoie (352)
    code, st = CM.migrer_famille(_r2(coffre), 'book_lag', str(d), inventaire=_inv(final))
    assert code == 0 and st['gardes_coffre'] == 1
    assert coffre.raw('prive/book_lag_report.json') == b'{"v": 2}'
    assert coffre.raw(CM.DEPOT + 'book_lag_report.json') == final['book_lag_report.json']


def test_migration_inventaire_introuvable_ou_sans_coffre(tmp_path, coffre, monkeypatch):
    d, final = _depot(tmp_path)
    inv = dict(_inv(final), **{'drift_report.json': 10})
    code, st = CM.migrer_famille(_r2(coffre), 'drift', str(d), inventaire=inv)
    assert code == 1 and coffre.raw(RP.cle_marqueur('drift')) is None
    inv = dict(_inv(final), **{'money_flow.jsonl': 1, 'parts/hist_set2_2026-W01.jsonl': 5})
    code, st = CM.migrer_famille(_r2(coffre), 'courbes', str(d), inventaire=inv)
    assert code == 1 and st['manquants'] == 1 and coffre.raw(RP.cle_marqueur('courbes')) is None
    uninstall()
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    assert CM.main(['migrer', '--racine', str(d)]) == 1
    assert CM.main(['migrer', '--famille', 'inconnue']) == 2


def test_pin_cotes_copie_de_surete_et_preuve(tmp_path, coffre):
    d, _ = _depot(tmp_path)
    r2 = _r2(coffre)
    code, st = CM.migrer_pin_cotes(r2, str(d))
    assert code == 0 and st['marqueur'] and st['valeurs'] == 2 and st['differentes'] == 0
    doc = json.loads(coffre.raw(CM.CLE_PIN))
    assert doc['fichiers']['simulateur/pronostics_log.jsonl'] == [[0, 'u1', 'p', [1.5, 2.6]]]
    m = json.loads(coffre.raw(RP.cle_marqueur('pin_cotes')))
    e = m['fichiers']['simulateur/journal_pronostics/2026-10-22.jsonl.gz']
    assert e['copie_verifiee'] and e['preuve']['identiques_hors_cle'] == 1 and e['preuve']['tete_avec_valeur'] == 0
    assert gzip.decompress(coffre.raw(e['cle'])) == b'{"uid":"u1","pin_cotes":[2.22,1.689],"matchs_joues":[1,2]}\n'
    puts = coffre.count('PUT')
    assert CM.migrer_pin_cotes(r2, str(d))[1]['deja'] and coffre.count('PUT') == puts


# ── retrait du seul champ pin_cotes ──────────────────────────────────────────────────────────────────────────────────
def test_retrait_de_pin_cotes_garde_tout_le_reste():
    a = '{"uid": "x", "marche": null, "pin_cotes": [1.5, 2.6], "surface": "Hard"}'
    assert RP.retirer_pin_cotes_ligne(a) == ('{"uid": "x", "marche": null, "surface": "Hard"}', True)
    b = '{"tournoi":"T","meilleur_des":3,"pin_cotes":[2.22,1.689],"matchs_joues":[28,62]}'
    assert RP.retirer_pin_cotes_ligne(b)[0] == '{"tournoi":"T","meilleur_des":3,"matchs_joues":[28,62]}'
    c = '{"pin_cotes": {"pinnacle": [1.1, 8.0]}, "uid": "y"}'
    assert RP.retirer_pin_cotes_ligne(c)[0] == '{"uid": "y"}'
    n = '{"uid": "z", "pin_cotes": null, "s": 1}'
    assert RP.retirer_pin_cotes_ligne(n) == (n, False)
    t, k = RP.retirer_pin_cotes_texte(a + '\n' + n + '\n')
    assert k == 1 and t.endswith('\n') and t.count('\n') == 2


def test_copie_publique_des_pronostics_sans_pin_cotes(tmp_path):
    import pronostics_prives as PRP
    t = (json.dumps({'uid': 'a', 'debut': '2026-10-01T10:00', 'pin_cotes': [1.5, 2.6], 'x': 1}) + '\n'
         + json.dumps({'uid': 'b', 'debut': '2026-10-01T11:00', 'pin_cotes': None}) + '\n')
    pub = PRP.public_log(t, '2026-12-22T00:00')
    assert '1.5' not in pub and pub.count('\n') == 2 and '"pin_cotes": null' in pub
    p = tmp_path / 'j.jsonl.gz'
    PRP._ecrire_gz(str(p), pub)
    a = p.read_bytes()
    PRP._ecrire_gz(str(p), pub)
    assert p.read_bytes() == a and gzip.decompress(a).decode() == pub        # octets reproductibles : pas de commit inutile


def test_plus_aucune_valeur_pin_cotes_dans_les_journaux_publics():
    p = R / 'simulateur' / 'pronostics_log.jsonl'
    if p.exists():
        assert not re.search(r'"pin_cotes"\s*:\s*[\[{0-9]', p.read_text(encoding='utf-8'))
    for j in (22, 23, 24, 25, 26):
        q = R / 'simulateur' / 'journal_pronostics' / f'2026-10-{j}.jsonl.gz'
        if q.exists():
            assert not re.search(rb'"pin_cotes"\s*:\s*[\[{0-9]', gzip.decompress(q.read_bytes())), q.name


# ── lecteurs et rédacteurs (scripts/releves_prives.py) ───────────────────────────────────────────────────────────────
def _marquer(fake, *fams):
    for f in fams:
        fake.put_raw(RP.cle_marqueur(f), json.dumps({'paquet': 1111}).encode())


def test_verrou_et_tirer_ecrivain_sans_marqueur(tmp_path, coffre, monkeypatch):
    monkeypatch.chdir(tmp_path)
    coffre.put_raw('prive/money_flow.jsonl', _l('a'))
    assert RP.main(['verrou', 'money_flow']) == 1
    assert RP.main(['tirer', 'money_flow', '--ecrivain']) == 1
    assert RP.main(['tirer', 'money_flow']) == 0                                    # lecteur : jamais bloquant
    assert (tmp_path / 'money_flow.jsonl').read_bytes() == _l('a')
    with open(tmp_path / 'money_flow.jsonl', 'ab') as f:
        f.write(_l('b'))
    assert RP.main(['envoyer', 'money_flow']) == 1 and coffre.raw('prive/money_flow.jsonl') == _l('a')
    _marquer(coffre, 'money_flow')
    assert RP.main(['verrou', 'money_flow']) == 0
    assert RP.main(['verrou', 'money_flow,backtest']) == 1
    assert RP.main(['verrou', 'inconnue']) == 2


def test_journal_jsonl_fusion_et_relecture(tmp_path, coffre):
    _marquer(coffre, 'money_flow')
    coffre.put_raw('prive/money_flow.jsonl', _l('a'))
    r2 = _r2(coffre)
    assert RP.tirer(r2, 'money_flow', str(tmp_path), ecrivain=True)['coffre'] == 1
    coffre.put_raw('prive/money_flow.jsonl', _l('a', 'autre'))                      # un autre passage entre-temps
    with open(tmp_path / 'money_flow.jsonl', 'ab') as f:
        f.write(b'{"uid": "moi"}\n')
    code, st = RP.envoyer(r2, 'money_flow', str(tmp_path))
    assert code == 0 and st['envoyes'] == 1
    v = coffre.raw('prive/money_flow.jsonl')
    assert v.startswith(_l('a', 'autre')) and v.endswith(b'{"uid": "moi"}\n')
    assert RP.envoyer(r2, 'money_flow', str(tmp_path)) == (0, {'envoyes': 0, 'inchanges': 1, 'ignores': 0, 'echecs': 0})


def test_fichier_reecrit_if_match_fusion_a_trois_voies_et_jamais_sans_tirage(tmp_path, coffre):
    _marquer(coffre, 'backtest')
    base = b'uid;r\na;1\nb;\nm;5\nn;6\nc;\n'
    coffre.put_raw('prive/backtest_tennis.csv', base)
    r2 = _r2(coffre)
    RP.tirer(r2, 'backtest', str(tmp_path), ecrivain=True)
    (tmp_path / 'backtest_tennis.csv').write_bytes(base.replace(b'b;\n', b'b;0\n'))      # ce run : résultat de b
    coffre.put_raw('prive/backtest_tennis.csv', base.replace(b'c;\n', b'c;1\n'))         # un autre rédacteur : c
    code, st = RP.envoyer(r2, 'backtest', str(tmp_path))
    fus = b'uid;r\na;1\nb;0\nm;5\nn;6\nc;1\n'
    assert code == 0 and coffre.raw('prive/backtest_tennis.csv') == fus
    assert (tmp_path / 'backtest_tennis.csv').read_bytes() == fus
    # conflit réel : la version du coffre est gardée, sortie 1
    RP.tirer(r2, 'backtest', str(tmp_path), ecrivain=True)
    (tmp_path / 'backtest_tennis.csv').write_bytes(fus.replace(b'a;1', b'a;0'))
    coffre.put_raw('prive/backtest_tennis.csv', fus.replace(b'a;1', b'a;9'))
    assert RP.envoyer(r2, 'backtest', str(tmp_path))[0] == 1
    assert coffre.raw('prive/backtest_tennis.csv') == fus.replace(b'a;1', b'a;9')
    # un fichier créé sans tirage (coffre injoignable au début) n'écrase jamais le coffre
    autre = tmp_path / 'autre'
    autre.mkdir()
    (autre / 'tool_export.csv').write_bytes(b'partiel')
    coffre.put_raw('prive/tool_export.csv', b'complet')
    code, st = RP.envoyer(r2, 'backtest', str(autre))
    assert st['ignores'] == 1 and coffre.raw('prive/tool_export.csv') == b'complet'


def test_alertes_tirer_recent_puis_envoyer(tmp_path, coffre):
    import datetime as dt
    _marquer(coffre, 'alertes')
    for m in ('2026-10', '2026-11', '2026-12'):
        coffre.put_raw(f'prive/odds_alerts_log/odds_alerts_log_{m}.jsonl', _l(m))
    coffre.put_raw('prive/odds_alerts_log/MIGRATION.json', b'{}')
    coffre.put_raw('prive/odds_alerts_log/odds_alerts_log.jsonl', _l('ancien'))        # ancien fichier : jamais rapatrié
    r2 = _r2(coffre)
    (tmp_path / '.git' / 'info').mkdir(parents=True)
    st = RP.tirer(r2, 'alertes', str(tmp_path), ecrivain=True, mois=2, aujourd_hui=dt.date(2026, 12, 22))
    assert st['coffre'] == 3 and st['marqueur']
    assert sorted(os.listdir(tmp_path / 'odds_alerts_log')) == ['MIGRATION.json', 'odds_alerts_log_2026-11.jsonl',
                                                                 'odds_alerts_log_2026-12.jsonl']
    assert not (tmp_path / 'odds_alerts_log.jsonl').exists()
    assert '/odds_alerts_log/' in (tmp_path / '.git' / 'info' / 'exclude').read_text()
    sys.path.insert(0, str(R / 'scripts'))
    import alerts_store
    assert alerts_store.append_path(str(tmp_path), dt.datetime(2026, 12, 22)).endswith('odds_alerts_log_2026-12.jsonl')
    with open(tmp_path / 'odds_alerts_log' / 'odds_alerts_log_2026-12.jsonl', 'ab') as f:
        f.write(_l('neuve'))
    assert RP.envoyer(r2, 'alertes', str(tmp_path))[0] == 0
    assert coffre.raw('prive/odds_alerts_log/odds_alerts_log_2026-12.jsonl') == _l('2026-12') + _l('neuve')


def test_pm_ticks_le_gz_d_abord_et_manifeste(tmp_path, coffre):
    _marquer(coffre, 'pm_ticks')
    coffre.put_raw('parts/ticks/pm_ticks_2026-12-20.jsonl', _l('plat'))
    coffre.put_raw('parts/ticks/pm_ticks_2026-12-20.jsonl.gz', _gz('plat'))
    coffre.put_raw('parts/ticks/pm_ticks_2026-12-21.jsonl', _l('jour'))
    r2 = _r2(coffre)
    RP.tirer(r2, 'pm_ticks', str(tmp_path), ecrivain=True)
    assert sorted(os.listdir(tmp_path / 'parts')) == ['pm_ticks_2026-12-20.jsonl.gz', 'pm_ticks_2026-12-21.jsonl']
    (tmp_path / 'parts' / 'pm_ticks_2026-12-22.jsonl').write_bytes(_l('t1'))
    with open(tmp_path / 'parts' / 'pm_ticks_2026-12-21.jsonl', 'ab') as f:
        f.write(_l('t0'))
    code, st = RP.envoyer(r2, 'pm_ticks', str(tmp_path))
    assert code == 0 and st['envoyes'] == 2 and coffre.raw('parts/ticks/pm_ticks_2026-12-22.jsonl') == _l('t1')
    assert coffre.raw('parts/ticks/pm_ticks_2026-12-21.jsonl') == _l('jour') + _l('t0')


def test_odds_movement_n_ecrit_pas_sans_coffre(tmp_path, monkeypatch):
    import odds_movement as OM
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'odds_alerts_log').mkdir()
    mv = {'uid': 'u', 'home': 'A', 'away': 'B', 'tournament': 'T', 'commence_time': 'x', 'mins_before': 30,
          'n_points': 3, 'o_home_first': 2.0, 'o_home_last': 1.9, 'o_away_first': 1.8, 'o_away_last': 1.9,
          'mv_home': -5.0, 'mv_away': 5.0, 'amp': 5.0}
    monkeypatch.setenv('ALERTES_JOURNAL', 'off')
    assert OM.log_entry(mv) is False and not os.listdir(tmp_path / 'odds_alerts_log')
    monkeypatch.setenv('ALERTES_JOURNAL', 'on')
    assert OM.log_entry(mv) is True and len(os.listdir(tmp_path / 'odds_alerts_log')) == 1


# ── garde-fous du dépôt public ───────────────────────────────────────────────────────────────────────────────────────
INTERDITS_GIT = ('hist_book', 'hist_set1', 'hist_set2', 'hist_derives', 'pm_ticks', 'odds_alerts_log', 'backtest_tennis',
                 'tool_export', 'money_flow.jsonl', 'soft_openings', 'book_index', 'calibration_books',
                 'book_lag_report', 'calibration_buckets_report', 'opening_value_report', 'drift_report',
                 'value_clv_report', 'pipeline_status.json', 'rapport_backtest', 'rapport_match_simule',
                 'rapport_favori_moins_documente')


def fautes_git_add(texte):
    """Lignes « git add » (hors commentaires) qui nomment un de ces chemins, directement ou par la liste d'une boucle
    « for … in … ; do » des quatre lignes précédentes (lignes continuées par « \\ » comprises). Les pathspecs
    d'exclusion (« :! », « :(exclude) ») ne comptent pas."""
    lignes = texte.split('\n')
    out = []
    for i, l in enumerate(lignes):
        if l.lstrip().startswith('#') or 'git add' not in l:
            continue
        ctx = [l]
        for k in range(max(0, i - 4), i):
            if re.match(r'\s*for\s+\w+\s+in\s', lignes[k]):
                ctx += lignes[k:i]
        for x in ctx:
            code = re.sub(r":(?:!|\(exclude\))\S+", '', x.split(' #')[0])
            out += [f'{i + 1}:{t}' for t in INTERDITS_GIT if t in code]
    return out


def test_detecteur_git_add():
    assert fautes_git_add("          git add -A -- 'parts/pm_ticks_*'")
    assert fautes_git_add('  for f in set_results.json \\\n     pipeline_status.json x; do\n    git add -- "$f"\n  done')
    assert not fautes_git_add("  git add -A -- ':!parts/pm_ticks_*' ':!parts/kx_ticks_*'")
    assert not fautes_git_add('  # git add -- backtest_tennis.csv\n  git add -A -- algo/')


def test_aucun_workflow_ne_commite_nos_releves():
    fautes = []
    for f in sorted(WF.glob('*.yml')):
        fautes += [f'{f.name}:{x}' for x in fautes_git_add(f.read_text(encoding='utf-8'))]
    assert not fautes, fautes


def test_gitignore_couvre_tous_les_chemins():
    gi = (R / '.gitignore').read_text(encoding='utf-8')
    bloc = gi.split('# >>> releves_1111\n', 1)[1].split('# <<< releves_1111', 1)[0].splitlines()
    assert bloc == list(RP.EXCLUSIONS)
    import fnmatch
    for p in RP.AVANT_1111:
        assert any(fnmatch.fnmatch('/' + p, e) or (e.endswith('/') and ('/' + p).startswith(e)) for e in bloc), p
    # les blocs posés par les modules des paquets 1057-1058 : ils se savent migrés (plus jamais de « git add »)
    import courbes_privees
    import derives_prives
    assert courbes_privees.lire_bloc(str(R)) and derives_prives.lire_bloc(str(R)) and r2_io.courbes_privees(str(R))


def test_nos_releves_ne_reviennent_pas_dans_le_depot():
    """Absent, ou identique à l'état d'avant le paquet (en attente de suppression par SUPPRIMER_1111.txt)."""
    fautes = []
    for p, taille in RP.AVANT_1111.items():
        q = R / p
        if q.exists() and q.stat().st_size != taille:
            fautes.append(p)
    dossiers = {'parts': re.compile(r'^(hist_(book|set1|set2|derives)|pm_ticks)_'), '.': re.compile(r'^hist_book_')}
    for d, rx in dossiers.items():
        # 1115 : « Appliquer un paquet » n'extrait pas parts/ (sparse-checkout) : ses noms viennent alors de l'index git
        if (R / d).is_dir():
            noms = [q.name for q in (R / d).iterdir() if q.is_file()]
        else:
            suivis = subprocess.run(['git', '-C', str(R), 'ls-files', '--', f'{d}/'], capture_output=True, text=True).stdout
            noms = [x.rsplit('/', 1)[-1] for x in suivis.splitlines()]
        for n in noms:
            rel = n if d == '.' else f'{d}/{n}'
            if rx.match(n) and rel not in RP.AVANT_1111:
                fautes.append(rel)
    if (R / 'odds_alerts_log').exists():
        fautes += [f'odds_alerts_log/{n}' for n in os.listdir(R / 'odds_alerts_log')
                   if f'odds_alerts_log/{n}' not in RP.AVANT_1111]
    assert not fautes, f"relevés réapparus dans le dépôt public (coffre privé seulement) : {fautes}"


def test_restent_publics_registres_de_gel_et_donnees_tierces():
    assert (R / 'Tennis_Edge_Lab' / 'registry').is_dir() and any((R / 'Tennis_Edge_Lab' / 'registry').iterdir())
    assert (R / 'historique' / 'tennis_data.csv.gz').exists()
    for e in RP.EXCLUSIONS:
        assert 'registry' not in e and 'historique' not in e and 'cache' not in e


def test_libelle_neutre_du_programme():
    t = (R / 'simulateur' / 'pronostics_du_jour.py').read_text(encoding='utf-8')
    assert "'source': 'programme.commence_time'" in t and 'oddspapi.commence_time' not in t
    assert b'oddspapi' not in (R / 'algo' / 'donnees.json').read_bytes().lower()


def test_journal_public_sans_mots_interdits():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))
    rx = re.compile(r'cote|marché|marche|pinnacle|value|clôture|closing|oddspapi|bookmaker', re.I)
    fautes = []
    for i, c in enumerate(J['changements']):
        for k, v in c.items():
            if isinstance(v, str) and rx.search(re.sub(r'cotes? justes?', '', v, flags=re.I)):
                fautes.append((i, c.get('paquet'), k))
    assert not fautes, fautes


def test_fixture_de_parite_du_lab_synthetique():
    """direct_parity.json est déjà produit par un générateur à graine (direct_profils.fixture, seed 7) : aucune vraie
    cote (le test du Lab vérifie l'égalité exacte avec le générateur)."""
    src = (R / 'Tennis_Edge_Lab' / 'direct_profils.py').read_text(encoding='utf-8')
    assert 'def fixture(seed=7, n=900):' in src and 'rng = random.Random(seed)' in src
    fx = json.loads((R / 'Tennis_Edge_Lab' / 'tests' / 'fixtures' / 'direct_parity.json').read_text(encoding='utf-8'))
    assert len(fx['rows']) == 900 and set(fx) == {'rows', 'profiles', 'expected', 'fair', 'horizons'}


# ── workflows ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _etape(t, nom):
    i = t.index(f'      - name: {nom}')
    j = t.find('\n      - ', i + 1)
    return t[i:j if j > 0 else len(t)]


def test_workflow_de_migration():
    t = (WF / 'coffre_releves_migration_1111.yml').read_text(encoding='utf-8')
    nom = re.search(r'^name:(.*)$', t, re.M).group(1).strip()
    assert nom == 'Coffre - migration des relevés (paquet 1111)' and ': ' not in nom
    assert "paths: ['scripts/coffre_releves_1111.py']" in t and 'workflow_dispatch:' in t
    assert 'fetch-depth: 0' in t and 'filter: blob:none' in t and 'contents: read' in t
    assert 'scripts/discret.py -- python3 scripts/coffre_releves_1111.py migrer' in t
    assert 'git add' not in t and 'git push' not in t
    for x in ('/scripts/coffre_releves_1111.py', '/scripts/releves_prives.py', '/scripts/r2_io.py', '/scripts/coffre.py',
              '/scripts/discret.py'):
        assert x in t
    prives = (R / 'scripts' / 'discret_scripts.txt').read_text(encoding='utf-8').splitlines()
    assert 'scripts/coffre_releves_1111.py' in prives


# (workflow, familles, étape rédactrice) : tirage rédacteur AVANT, écriture conditionnée, envoi APRÈS
REDACTEURS = [
    ('polymarket_collector', 'pm_ticks', 'Polymarket collector'),
    ('capture_closing', 'alertes', 'Capture des cotes (OddsPapi v5)'),
    ('merge_backtest', 'backtest', "Fusionner l'export outil dans le backtest"),
    ('update_results', 'backtest', 'Fetch tennis results and enrich backtest'),
    ('update_results_fast', 'backtest', 'Run fast results'),
    ('fetch_results_settlement', 'backtest', 'Résultats rapides via /settlement (OddsPapi v5)'),
    ('money_flow', 'money_flow', "Analyse du flux d'argent"),
    ('soft_open_detector', 'soft_openings', 'Détecter les ouvertures molles'),
    ('book_index', 'book_index', "Construire l'indice"),
    ('book_lag', 'book_lag', 'Decalage Unibet vs Pinnacle'),
    ('calibration_buckets', 'calibration', 'Run calibration buckets'),
    ('opening_value', 'opening_value', 'Ouvertures molles - gagne-t-on vraiment ?'),
    ('drift_predictability', 'drift', 'Analyse de la derive open->close'),
    ('value_journal', 'value_clv', 'Calcul des candidats value + jointure CLV'),
    ('simulateur', 'rapport_backtest', 'Test (réglage 2023, jugement 2024 → janvier 2026)'),
    ('pronostic', 'rapport_match_simule', "Test de la feuille, ablation des familles et priors (avant l'heure)"),
    ('steam_pipeline', 'pipeline_status', 'État du run (rendu visible depuis le repo)'),
]


def test_redacteurs_tirent_attendent_le_marqueur_et_envoient():
    for w, fam, etape in REDACTEURS:
        t = (WF / f'{w}.yml').read_text(encoding='utf-8')
        a = t.index(f'releves_prives.py tirer {fam} --ecrivain')
        b = t.index(f'      - name: {etape}')
        c = t.index(f'releves_prives.py envoyer {fam}')
        assert a < b < c, w
        sid = re.search(r'id: (releves_\w+)\n(?:.*\n){0,6}.*tirer ' + fam + ' --ecrivain', t).group(1)
        envoi = t[t.rindex('      - name:', 0, c):c]
        assert f"steps.{sid}.outputs.ok == '1'" in envoi, w
        assert t.index('R2_ACCESS_KEY_ID', t.rindex('- name:', 0, a)) < a, w
        if w not in ('update_results', 'update_results_fast', 'fetch_results_settlement', 'value_journal',
                     'steam_pipeline', 'capture_closing'):
            assert f"steps.{sid}.outputs.ok == '1'" in _etape(t, etape), w      # écriture sautée sans marqueur
    cap = (WF / 'capture_closing.yml').read_text(encoding='utf-8')
    assert "ALERTES_JOURNAL: ${{ steps.releves_coffre.outputs.ok == '1' && 'on' || 'off' }}" in _etape(
        cap, 'Capture des cotes (OddsPapi v5)')
    for w in ('merge_backtest', 'soft_open_detector', 'book_index', 'book_lag', 'calibration_buckets', 'opening_value',
              'drift_predictability'):
        t = (WF / f'{w}.yml').read_text(encoding='utf-8')
        assert 'git commit' not in t and 'git push' not in t and 'contents: read' in t, w
    assert 'tool_export.csv"' not in (WF / 'merge_backtest.yml').read_text(encoding='utf-8')


def test_courbes_et_derives_attendent_la_migration_et_plus_de_retour_au_depot():
    for w, fams, etapes in (
            ('fetch_book_curves', 'courbes,derives', ('Courbes books (match + set1 + set2) via historical v5',
                                                      'Relevés dérivés — envoyer au coffre (paquet 1057)',
                                                      'Courbes de prix — envoyer au coffre (paquet 1058)')),
            ('rattrapage_derives', 'derives', ('Rattrapage', 'Relevés dérivés — envoyer au coffre (paquet 1057)'))):
        t = (WF / f'{w}.yml').read_text(encoding='utf-8')
        assert f'releves_prives.py verrou {fams}' in t
        for e in etapes:
            assert "steps.releves_verrou.outputs.ok == '1'" in _etape(t, e), (w, e)
            assert t.index(f'verrou {fams}') < t.index(f'      - name: {e}')
        assert 'vars.COURBES_PRIVEES' not in t and 'vars.DERIVES_PRIVES' not in t, w


LECTEURS = {
    'courbes_alertes': 'alertes,backtest', 'etudes_move': 'alertes', 'lab_quotidien': 'alertes,book_index,pipeline_status',
    'lab_v651_source_audit': 'alertes', 'lab_v652_compatibility': 'alertes', 'lab_v653_source_mapping': 'alertes',
    'lab_v655_ingestion': 'alertes', 'suivi_outsiders': 'alertes', 'audit_qa': 'alertes,backtest',
    'confidence_v2': 'backtest', 'steam_pipeline': 'backtest,value_clv', 'health_check': 'backtest',
    'pistes_weekly': 'alertes,pm_ticks', 'polymarket_studies': 'pm_ticks', 'etude_kalshi_complete': 'pm_ticks',
    'rentabilite_marches': 'pm_ticks', 'pronostics_quotidien': 'rapport_match_simule',
    'pages': 'book_index,pipeline_status', 'capture_closing': 'backtest',
}


def test_les_lecteurs_rapatrient_du_coffre_avant_de_lire():
    for w, fams in LECTEURS.items():
        t = (WF / f'{w}.yml').read_text(encoding='utf-8')
        i = t.index(f'python3 scripts/releves_prives.py tirer {fams}')
        assert t[i:t.index('\n', i)].endswith('|| true'), w
        assert t.index('R2_ACCESS_KEY_ID', t.rindex('- name:', 0, i)) < i, w
        if 'sparse-checkout: |' in t:
            bloc = t.split('sparse-checkout: |\n', 1)[1].split('\n')
            ind = re.match(r'^(\s+)', bloc[0]).group(1)
            noms = set()
            for x in bloc:
                if not x.startswith(ind) or not x.strip():
                    break
                noms.add(x.strip().strip('/'))
            for x in ('scripts/releves_prives.py', 'scripts/r2_io.py', 'scripts/coffre.py'):
                assert noms & {x, 'scripts', '*'}, (w, x)
    p = (WF / 'pages.yml').read_text(encoding='utf-8')
    site = p.split('Construire _site', 1)[1].split('mkdir -p _site/algo', 1)[0]
    assert 'backtest_tennis.csv' not in '\n'.join(x for x in site.split('\n') if not x.lstrip().startswith('#'))


def test_pas_de_cle_api_dans_les_workflows_du_lab():
    for w in ('pages', 'lab_quotidien', 'lab_gel'):
        assert 'rapidapi' not in (WF / f'{w}.yml').read_text(encoding='utf-8').lower()
