# -*- coding: utf-8 -*-
"""1109 (21/12/2026, Lucas : « enlève du dépôt les cotes Pinnacle publiques ») — clv_history/ quitte le dépôt public
pour le coffre R2 privé (scripts/clv_prive.py : lecteurs et rédacteurs ; scripts/coffre_clv_1109.py : recopie vérifiée
depuis l'historique git) ; le champ pin_cotes quitte Tennis_Edge_Lab/live/pronostics_resultats.json.
Coffre simulé en mémoire (tests/r2_fakes.FakeS3, aucun réseau), petits dépôts git dans tmp_path : aucun fichier du dépôt
n'est écrit. Garde-fous : aucun workflow ne fait « git add » d'un chemin de cotes, clv_history/ ne revient pas."""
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
sys.path.insert(0, str(R / 'simulateur'))
import clv_prive as CP  # noqa: E402
import clv_store  # noqa: E402
import coffre_clv_1109 as CM  # noqa: E402
import r2_io  # noqa: E402
from r2_fakes import FakeS3, install, uninstall  # noqa: E402

WF = R / '.github' / 'workflows'
MARQ = CP.PREFIXE + CP.MARQUEUR


def _git(d, *a):
    return subprocess.run(['git', '-C', str(d), '-c', 'user.name=t', '-c', 'user.email=t@t', *a],
                          capture_output=True, check=True).stdout


def _l(*uids):
    return b''.join(b'{"uid": "%s", "commence_time": "2026-11-0%dT10:00:00Z", "home_curve": [[1, 2.0]]}\n'
                    % (u.encode(), 1 + i % 8) for i, u in enumerate(uids))


def _sha(b):
    return hashlib.sha256(b).hexdigest()


@pytest.fixture
def coffre():
    fake = FakeS3()
    install(fake, 'off')
    yield fake
    uninstall()


def _r2(fake):
    return r2_io.R2(fake, r2_io.DEFAULT_BUCKET)


def _migration_json(parts):
    """MIGRATION.json comme clv_store.migrate l'écrit (partitions d'origine, ancien fichier = leur concaténation)."""
    concat = b''.join(parts.values())
    return json.dumps({'migre_le': '2026-10-15T19:50:20+00:00', 'legacy_size': len(concat),
                       'legacy_sha256': _sha(concat), 'legacy_lignes': concat.count(b'\n'),
                       'partitions': [{'fichier': n, 'octets': len(b), 'lignes': b.count(b'\n'), 'sha256': _sha(b)}
                                      for n, b in parts.items()]}, indent=1).encode()


def _depot(tmp_path, supprimer=True):
    """Dépôt git : clv_history/ commité, prolongé par un 2e commit, puis retiré (comme à l'application du paquet)."""
    d = tmp_path / 'depot'
    (d / 'clv_history').mkdir(parents=True)
    (d / 'simulateur').mkdir()
    _git(d, 'init', '-q')
    origine = {'clv_history_2026-10.jsonl': _l('a', 'b'), 'clv_history_2026-11.jsonl': _l('c')}
    for n, b in origine.items():
        (d / 'clv_history' / n).write_bytes(b)
    (d / 'clv_history' / 'MIGRATION.json').write_bytes(_migration_json(origine))
    (d / 'simulateur' / 'pronostics_log.jsonl').write_text(
        json.dumps({'uid': 'm1', 'pin_cotes': [1.5, 2.6]}) + '\n' + json.dumps({'uid': 'm2', 'pin_cotes': None}) + '\n'
        + json.dumps({'uid': 'm1', 'pin_cotes': [9.0, 1.01]}) + '\n', encoding='utf-8')
    _git(d, 'add', '-A')
    _git(d, 'commit', '-qm', 'base')
    with open(d / 'clv_history' / 'clv_history_2026-11.jsonl', 'ab') as f:
        f.write(_l('d'))
    (d / 'clv_history' / 'clv_history_2026-11_2.jsonl').write_bytes(_l('e'))
    _git(d, 'add', '-A')
    _git(d, 'commit', '-qm', 'fetch_clv')
    final = {n: (d / 'clv_history' / n).read_bytes() for n in os.listdir(d / 'clv_history')}
    if supprimer:
        _git(d, 'rm', '-rq', 'clv_history')
        (d / 'autre.txt').write_text('x')
        _git(d, 'add', '-A')
        _git(d, 'commit', '-qm', 'Paquet appliqué')
    return d, final


# ── migration depuis l'historique git ────────────────────────────────────────────────────────────────────────────────
def test_migration_depuis_l_historique_git_sans_perte(tmp_path, coffre):
    d, final = _depot(tmp_path)
    assert not (d / 'clv_history').exists()
    r2 = _r2(coffre)
    code, st = CM.migrer(r2, str(d))
    assert code == 0 and st['marqueur'] and st['echecs'] == 0
    assert st['fichiers'] == 4 and st['identiques'] == 4
    for n, b in final.items():                                      # octet pour octet, sha256 compris
        assert coffre.raw(CP.cle(n)) == b, n
    m = json.loads(coffre.raw(MARQ))
    assert m['paquet'] == 1109 and set(m['fichiers']) == set(final)
    assert all(e['sha256_git'] == e['sha256_coffre'] and e['lignes_git'] == e['lignes_coffre']
               for e in m['fichiers'].values())
    c = m['controle_migration_json']
    assert c == {'present': True, 'listees': 2, 'conformes': 2, 'ancien_fichier': True}
    # pin_cotes : copie de sûreté (premier pronostic figé de chaque match)
    assert CM.sauver_pin_cotes(r2, str(d)) == (0, 1)
    assert json.loads(coffre.raw(CM.CLE_PIN))['cotes'] == {'m1': [1.5, 2.6]}


def test_migration_idempotente(tmp_path, coffre):
    d, _ = _depot(tmp_path)
    r2 = _r2(coffre)
    assert CM.migrer(r2, str(d))[0] == 0
    puts = coffre.count('PUT')
    code, st = CM.migrer(r2, str(d))
    assert code == 0 and st['deja'] and coffre.count('PUT') == puts
    code, st = CM.migrer(r2, str(d), verifier=True)                 # relecture complète : rien à réécrire
    assert code == 0 and st['identiques'] == 4 and not st['echecs']


def test_migration_avant_le_retrait_et_apres_une_collecte(tmp_path, coffre):
    d, final = _depot(tmp_path, supprimer=False)                   # dossier encore dans HEAD : lu tel quel
    r2 = _r2(coffre)
    assert CM.migrer(r2, str(d))[0] == 0
    # fetch_clv après la migration : tire, ajoute une ligne, envoie ; la migration relancée la garde
    run = tmp_path / 'runner'
    run.mkdir()
    st = CP.tirer(r2, str(run))
    assert st['marqueur'] and st['coffre'] == 4 and st['echecs'] == 0
    with open(run / 'clv_history' / 'clv_history_2026-11_2.jsonl', 'ab') as f:
        f.write(_l('z'))
    assert CP.envoyer(r2, str(run))[0] == 0
    assert coffre.raw(CP.cle('clv_history_2026-11_2.jsonl')) == final['clv_history_2026-11_2.jsonl'] + _l('z')
    code, st = CM.migrer(r2, str(d), verifier=True)
    assert code == 0 and st['prolonges'] == 1 and st['identiques'] == 3
    assert coffre.raw(CP.cle('clv_history_2026-11_2.jsonl')).endswith(_l('z'))


def test_migration_sans_historique_ou_sans_coffre(tmp_path, coffre, monkeypatch):
    d = tmp_path / 'vide'
    d.mkdir()
    _git(d, 'init', '-q')
    (d / 'a.txt').write_text('a')
    _git(d, 'add', '-A')
    _git(d, 'commit', '-qm', 'a')
    with pytest.raises(RuntimeError):
        CM.migrer(_r2(coffre), str(d))
    assert coffre.raw(MARQ) is None
    uninstall()
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    assert CM.main(['migrer', '--racine', str(d)]) == 1


def test_controle_migration_json_signale_un_ecart_sans_bloquer(tmp_path, coffre):
    d, _ = _depot(tmp_path, supprimer=False)
    p = d / 'clv_history' / 'clv_history_2026-10.jsonl'
    p.write_bytes(p.read_bytes().replace(b'"a"', b'"A"'))         # réparation passée (ligne réécrite)
    _git(d, 'commit', '-qam', 'reparation')
    code, st = CM.migrer(_r2(coffre), str(d))
    assert code == 0 and st['controle']['conformes'] == 1 and st['controle']['ancien_fichier'] is False
    assert coffre.raw(CP.cle('clv_history_2026-10.jsonl')) == p.read_bytes()


# ── lecteurs et rédacteurs (scripts/clv_prive.py) ────────────────────────────────────────────────────────────────────
def _coffre_migre(fake, fichiers):
    for n, b in fichiers.items():
        fake.put_raw(CP.cle(n), b)
    fake.put_raw(MARQ, b'{"paquet": 1109}')


def test_tirer_rapatrie_et_ne_perd_jamais_une_ligne_locale(tmp_path, coffre):
    _coffre_migre(coffre, {'clv_history_2026-11.jsonl': _l('a', 'b'), 'MIGRATION.json': b'{}'})
    (tmp_path / '.git' / 'info').mkdir(parents=True)
    (tmp_path / 'clv_history').mkdir()
    (tmp_path / 'clv_history' / 'clv_history_2026-11.jsonl').write_bytes(_l('a', 'x'))
    st = CP.tirer(_r2(coffre), str(tmp_path))
    assert st == {'coffre': 2, 'telecharges': 2, 'gardes': 0, 'echecs': 0, 'marqueur': True}
    assert (tmp_path / 'clv_history' / 'clv_history_2026-11.jsonl').read_bytes() == _l('a', 'b') + b'{"uid": "x", ' \
        b'"commence_time": "2026-11-02T10:00:00Z", "home_curve": [[1, 2.0]]}\n'
    assert '/clv_history/' in (tmp_path / '.git' / 'info' / 'exclude').read_text()
    gets = coffre.count('GET')
    assert CP.tirer(_r2(coffre), str(tmp_path))['gardes'] == 1       # copie locale prolongée : retirée et refusionnée
    assert coffre.count('GET') > gets
    # les lecteurs lisent comme avant (clv_store)
    assert [r['uid'] for r in clv_store.iter_records(str(tmp_path / 'clv_history.jsonl'))] == ['a', 'b', 'x']


def test_ecrivain_refuse_sans_marqueur_ni_coffre(tmp_path, coffre, monkeypatch):
    coffre.put_raw(CP.cle('clv_history_2026-11.jsonl'), _l('a'))     # copie partielle, migration non vérifiée
    monkeypatch.chdir(tmp_path)
    assert CP.main(['tirer', '--ecrivain']) == 1
    assert CP.main(['tirer']) == 0                                    # lecteur : lecture partielle, jamais bloquant
    with open(clv_store.append_path('.'), 'a', encoding='utf-8') as f:
        f.write('{"uid": "neuf"}\n')
    code, st = CP.envoyer(_r2(coffre), '.')
    assert code == 1 and st['echecs'] == 1 and coffre.raw(CP.cle('clv_history_2026-11.jsonl')) == _l('a')
    assert CP.envoyer(None, '.')[0] == 1
    vide = tmp_path / 'vide'
    vide.mkdir()
    assert CP.envoyer(None, str(vide)) == (0, {'envoyes': 0, 'inchanges': 0, 'echecs': 0})


def test_envoyer_fusionne_avec_un_autre_passage(tmp_path, coffre):
    _coffre_migre(coffre, {'clv_history_2026-12.jsonl': _l('a')})
    r2 = _r2(coffre)
    CP.tirer(r2, str(tmp_path))
    coffre.put_raw(CP.cle('clv_history_2026-12.jsonl'), _l('a', 'autre'))   # un autre passage a écrit entre-temps
    with open(tmp_path / 'clv_history' / 'clv_history_2026-12.jsonl', 'ab') as f:
        f.write(_l('moi'))
    assert CP.envoyer(r2, str(tmp_path)) == (0, {'envoyes': 1, 'inchanges': 0, 'echecs': 0})
    v = coffre.raw(CP.cle('clv_history_2026-12.jsonl'))
    assert v.startswith(_l('a', 'autre')) and b'"moi"' in v and v.count(b'\n') == 3


def test_reparateur_remplace_seulement_si_le_coffre_n_a_pas_bouge(tmp_path, coffre):
    _coffre_migre(coffre, {'clv_history_2026-10.jsonl': _l('a', 'b')})
    r2 = _r2(coffre)
    CP.tirer(r2, str(tmp_path))
    p = tmp_path / 'clv_history' / 'clv_history_2026-10.jsonl'
    p.write_bytes(_l('a'))                                            # ligne retirée par une réparation
    assert CP.envoyer(r2, str(tmp_path), remplacer=True)[0] == 0
    assert coffre.raw(CP.cle('clv_history_2026-10.jsonl')) == _l('a')
    CP.tirer(r2, str(tmp_path))
    p.write_bytes(_l('A'))
    coffre.put_raw(CP.cle('clv_history_2026-10.jsonl'), _l('a', 'c'))  # écrit par un autre run depuis le tirage
    assert CP.envoyer(r2, str(tmp_path), remplacer=True)[0] == 1
    assert coffre.raw(CP.cle('clv_history_2026-10.jsonl')) == _l('a', 'c')


def test_lecteurs_sans_dossier_repli_vide(tmp_path):
    assert not clv_store.exists(str(tmp_path / 'clv_history.jsonl'))
    assert list(clv_store.iter_records(str(tmp_path / 'clv_history.jsonl'))) == []
    with pytest.raises(FileNotFoundError):
        clv_store.open_text(str(tmp_path / 'clv_history.jsonl'))


# ── pin_cotes ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_pin_cotes_hors_du_fichier_public_et_plus_jamais_ecrit():
    assert b'pin_cotes' not in (R / 'Tennis_Edge_Lab' / 'live' / 'pronostics_resultats.json').read_bytes()
    src = (R / 'simulateur' / 'pronostics_du_jour.py').read_text(encoding='utf-8')
    assert not re.search(r"""['"]pin_cotes['"]\s*:""", src)


def test_pin_cotes_restent_lisibles_pour_l_etude(tmp_path, coffre):
    import etude_desaccords_marche as ET
    (tmp_path / 'simulateur').mkdir()
    (tmp_path / 'simulateur' / 'pronostics_log.jsonl').write_text(
        json.dumps({'uid': 'a', 'pin_cotes': [2.0, 1.9]}) + '\n' + json.dumps({'uid': 'a', 'pin_cotes': [3.0, 1.4]})
        + '\n', encoding='utf-8')
    coffre.put_raw(CM.CLE_PIN, json.dumps({'cotes': {'b': [1.5, 2.6]}}).encode())
    assert CM.tirer_pin_cotes(_r2(coffre), str(tmp_path)) == 1
    connus = ET.pin_cotes_connus(str(tmp_path))
    assert connus == {'b': [1.5, 2.6], 'a': [2.0, 1.9]}
    doc = {'matchs': [{'uid': 'a'}, {'uid': 'b', 'pin_cotes': None}, {'uid': 'c'}]}
    assert ET.completer_pin_cotes(doc, connus) == 2 and 'pin_cotes' not in doc['matchs'][2]


# ── garde-fous du dépôt public ───────────────────────────────────────────────────────────────────────────────────────
INTERDITS_GIT = ('clv_history', 'closing_lines')


def fautes_git_add(texte):
    """Lignes « git add » (hors commentaires) qui nomment un chemin de cotes, directement ou par la liste d'une boucle
    « for … in … ; do » des trois lignes précédentes."""
    lignes = texte.split('\n')
    out = []
    for i, l in enumerate(lignes):
        if l.lstrip().startswith('#') or 'git add' not in l:
            continue
        ctx = [l] + [x for x in lignes[max(0, i - 3):i] if re.match(r'\s*for\s+\w+\s+in\s', x)]
        for x in ctx:
            code = x.split(' #')[0]
            out += [f'{i + 1}:{t}' for t in INTERDITS_GIT if t in code]
    return out


def test_detecteur_git_add():
    assert fautes_git_add('          git add -- clv_history/a.jsonl')
    assert fautes_git_add('  for f in closing_lines.json x; do\n    [ -f "$f" ] && git add -- "$f"\n  done')
    assert not fautes_git_add('  # git add -- clv_history\n  git add -A -- algo/')


def test_aucun_workflow_ne_commite_de_cotes():
    fautes = []
    for f in sorted(WF.glob('*.yml')):
        fautes += [f'{f.name}:{x}' for x in fautes_git_add(f.read_text(encoding='utf-8'))]
    assert not fautes, fautes


def test_gitignore_et_plus_de_commit_dans_les_redacteurs():
    gi = (R / '.gitignore').read_text(encoding='utf-8').splitlines()
    assert '/clv_history/' in gi and '/clv_history.jsonl' in gi and '/simulateur/pin_cotes_prives.json' in gi
    for w in ('fetch_clv', 'clean_clv_metrics', 'repair_curve_sides', 'clv_migration', 'closing_migration'):
        t = (WF / f'{w}.yml').read_text(encoding='utf-8')
        assert 'git commit' not in t and 'git push' not in t and 'contents: read' in t, w
    f = (WF / 'fetch_clv.yml').read_text(encoding='utf-8')
    assert f.index('clv_prive.py tirer --ecrivain') < f.index('scripts/fetch_clv.py') < f.index('clv_prive.py envoyer') \
        < f.index('etat_chaud.py push closing_lines.json')
    assert f.count("if: steps.clv_coffre.outputs.ok == '1'") == 2
    for w in ('clean_clv_metrics', 'repair_curve_sides'):
        assert 'clv_prive.py envoyer --remplacer' in (WF / f'{w}.yml').read_text(encoding='utf-8')


LECTEURS = ('book_lag', 'drift_predictability', 'etude_tennis_face_cloture', 'etudes_move', 'lab_quotidien', 'money_flow',
            'move_vs_outcome', 'opening_value', 'pronostic', 'pronostics_quotidien', 'fetch_results_settlement',
            'steam_pipeline', 'value_journal', 'lab_v651_source_audit', 'lab_v653_source_mapping', 'lab_v655_ingestion')


def test_les_lecteurs_rapatrient_du_coffre_avant_de_lire():
    for w in LECTEURS:
        t = (WF / f'{w}.yml').read_text(encoding='utf-8')
        assert 'python3 scripts/clv_prive.py tirer || true' in t, w
        i = t.index('clv_prive.py tirer')
        assert t.index('R2_ACCESS_KEY_ID', t.rindex('- name:', 0, i)) < i, w
        if 'sparse-checkout: |' in t:
            bloc = t.split('sparse-checkout: |', 1)[1].split('sparse-checkout-cone-mode', 1)[0]
            noms = {x.strip().strip('/') for x in bloc.split('\n')}
            for x in ('scripts/clv_prive.py', 'scripts/r2_io.py'):
                assert noms & {x, 'scripts', '*'}, (w, x)


def test_workflow_de_migration():
    t = (WF / 'coffre_clv_migration_1109.yml').read_text(encoding='utf-8')
    nom = re.search(r'^name:(.*)$', t, re.M).group(1).strip()
    assert nom == 'Coffre - migration clv_history (paquet 1109)' and ': ' not in nom
    assert "paths: ['scripts/coffre_clv_1109.py']" in t and 'workflow_dispatch:' in t
    assert 'fetch-depth: 0' in t and 'filter: blob:none' in t and 'contents: read' in t
    assert 'scripts/discret.py -- python3 scripts/coffre_clv_1109.py migrer' in t
    assert 'git add' not in t and 'git push' not in t
    for x in ('/scripts/coffre_clv_1109.py', '/scripts/clv_prive.py', '/scripts/r2_io.py', '/scripts/discret.py'):
        assert x in t
    prives = (R / 'scripts' / 'discret_scripts.txt').read_text(encoding='utf-8').splitlines()
    assert 'scripts/coffre_clv_1109.py' in prives


# État du dossier AVANT le paquet 1109 (en attente de suppression par SUPPRIMER.txt) : noms et tailles. Après
# l'application du paquet, le dossier n'existe plus. Tout autre contenu = clv_history/ revenu dans le dépôt public.
AVANT_1109 = {
    'MIGRATION.json': 1065,
    'clv_history_2026-06.jsonl': 7548358,
    'clv_history_2026-07.jsonl': 5529639,
    'clv_history_2026-08.jsonl': 19974241,
    'clv_history_2026-09.jsonl': 33512458,
    'clv_history_2026-10.jsonl': 16791564,
    'clv_history_2026-10_2.jsonl': 8070867,
    'clv_history_2026-10_3.jsonl': 6606684,
    'clv_history_2026-11.jsonl': 8306940,
    'clv_history_2026-11_2.jsonl': 8184249,
    'clv_history_2026-11_3.jsonl': 6863200,
    'clv_history_2026-12.jsonl': 6197677,
}


def test_clv_history_ne_revient_pas_dans_le_depot():
    assert not (R / 'clv_history.jsonl').exists()
    d = R / 'clv_history'
    if not d.exists():
        return
    present = {p.name: p.stat().st_size for p in d.iterdir() if p.is_file()}
    assert present == AVANT_1109, "clv_history/ réapparaît dans le dépôt public : courbes au coffre seulement"
