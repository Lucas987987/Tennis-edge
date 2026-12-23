"""1058 (17/12/2026, Lucas : « passe entièrement en privé les courbes de prix des books ») — les courbes
(parts/hist_book_*, hist_set1_*, hist_set2_*) quittent ENTIÈREMENT le dépôt public pour le coffre R2 privé
(scripts/courbes_privees.py, mécanisme commun scripts/partitions_privees.py ; lecteurs : r2_io.materialize_hist).
Coffre simulé en mémoire (tests/r2_fakes.FakeS3, aucun réseau), petits dépôts git dans tmp_path : aucun fichier du dépôt
n'est écrit."""
import contextlib
import datetime as dt
import gzip
import hashlib
import io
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
import courbes_privees as CP  # noqa: E402
import derives_prives as DP  # noqa: E402
import hist_r2  # noqa: E402
import partitions_privees as PP  # noqa: E402
import r2_io  # noqa: E402
from r2_fakes import FakeS3, install, uninstall  # noqa: E402

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=UTC)          # jeudi, semaine 2026-W51
WF = R / '.github' / 'workflows'
MAN = 'parts/hist/_manifest.json'


def _git(d, *a):
    return subprocess.run(['git', '-C', str(d), '-c', 'user.name=t', '-c', 'user.email=t@t', *a],
                          capture_output=True, text=True, check=True).stdout


def _l(*uids):
    return b''.join(b'{"uid": "%s", "book": "bookX", "home": "JoueurY"}\n' % u.encode() for u in uids)


def _gz(*uids):
    return gzip.compress(_l(*uids), mtime=0)


def _lignes(nom, octets):
    return sorted(PP.lignes(nom, octets))


BLOC_HIST_R2 = (hist_r2.BEGIN + '\n/parts/hist_book_2026-W40.jsonl.gz\n' + hist_r2.END + '\n')
FICHIERS = {
    'parts/hist_book_2026-W47.jsonl': _l('a'),
    'parts/hist_book_2026-W48.jsonl.gz': _gz('b', 'c'),
    'parts/hist_book_2026-W48_2.jsonl.gz': _gz('d'),
    'parts/hist_set1_2026-W49.jsonl.gz': _gz('e'),
    'parts/hist_set2_2026-W50.jsonl': _l('f'),
    'parts/hist_book_2026-W51.jsonl': _l('g', 'h'),
    'parts/hist_derives_2026-W51.jsonl': _l('derive'),
}


@pytest.fixture
def coffre():
    fake = FakeS3()
    install(fake, 'off')
    yield fake
    uninstall()


def _r2(fake):
    return r2_io.R2(fake, r2_io.DEFAULT_BUCKET)


def _depot(tmp_path, fichiers=FICHIERS, gitignore='# racine\n' + BLOC_HIST_R2):
    d = tmp_path / 'depot'
    (d / 'parts').mkdir(parents=True)
    _git(d, 'init', '-q')
    (d / '.gitignore').write_text(gitignore, encoding='utf-8')
    for nom, octets in fichiers.items():
        (d / nom).write_bytes(octets)
    _git(d, 'add', '-A')
    _git(d, 'commit', '-q', '-m', 'init')
    return d


def _suivis(d):
    return sorted(p for p in _git(d, 'ls-files').split() if re.search(r'hist_(book|set1|set2)_', p))


def _man(fake):
    return json.loads(fake.raw(MAN))['files']


# ── noms ─────────────────────────────────────────────────────────────────────

def test_noms_cles_et_interrupteur():
    assert CP.semaine('parts/hist_book_2026-W51_3.jsonl.gz') == '2026-W51'
    assert CP.semaine('hist_set2_2026-W50.jsonl') == '2026-W50'
    assert CP.semaine('hist_book_2026-08.jsonl.gz') is None and CP.F.est('hist_book_2026-08.jsonl.gz')
    assert not CP.F.est('hist_derives_2026-W51.jsonl') and not DP.F.est('hist_book_2026-W51.jsonl')
    assert CP.cle('parts/hist_set1_2026-W51.jsonl') == 'parts/hist/hist_set1_2026-W51.jsonl'   # = clé de hist_r2
    assert CP.cle('x') .startswith(r2_io.FAMILIES['hist']['prefix'])
    assert CP.mode({}) == 'prive' and CP.mode({'COURBES_PRIVEES': 'depot'}) == 'depot'
    assert CP.mode({'DERIVES_PRIVES': 'depot'}) == 'prive'                       # interrupteurs indépendants
    assert CP.BEGIN.startswith(r2_io.COURBES_BLOC) and CP.EXCLUSIONS == list(r2_io.COURBES_EXCLUSIONS)


# ── migration ────────────────────────────────────────────────────────────────

def test_premier_passage_migre_tout_puis_plus_rien_dans_git(tmp_path, coffre):
    d = _depot(tmp_path)
    (d / 'parts/hist_book_2026-W40.jsonl.gz').write_bytes(_gz('fige'))          # figée hist_r2, rapatriée
    (d / 'parts/hist_book_2026-W51.jsonl').write_bytes(_l('g', 'h', 'i'))        # les lignes de ce passage
    r2 = _r2(coffre)
    code, st = CP.envoyer(r2, str(d), NOW, 'prive')
    assert code == 0 and st['echecs'] == 0 and st['sortis'] == 6 and st['gardes'] == 0
    man = _man(coffre)
    for nom, octets in FICHIERS.items():
        if 'derives' in nom:
            continue
        n = os.path.basename(nom)
        attendu = _l('g', 'h', 'i') if n == 'hist_book_2026-W51.jsonl' else octets
        assert _lignes(n, coffre.raw('parts/hist/' + n)) == _lignes(n, attendu), n
        assert man[n]['sha256'] == hashlib.sha256(coffre.raw('parts/hist/' + n)).hexdigest(), n
        assert man[n]['size'] == len(coffre.raw('parts/hist/' + n)) and man[n]['lines'] >= 1
    assert coffre.raw('parts/hist/hist_book_2026-W40.jsonl.gz') is None           # la figée n'est pas touchée
    assert _suivis(d) == []                                                       # plus aucune copie dans git
    assert 'parts/hist_derives_2026-W51.jsonl' in _git(d, 'ls-files')             # les relevés dérivés : leur module
    gi = (d / '.gitignore').read_text(encoding='utf-8')
    assert CP.BEGIN in gi and all(e in gi for e in CP.EXCLUSIONS) and hist_r2.BEGIN in gi
    assert hist_r2.read_block(str(d / '.gitignore')) == ['hist_book_2026-W40.jsonl.gz']   # bloc hist_r2 intact
    _git(d, 'commit', '-q', '-m', 'migration')
    _git(d, 'add', '-A')                                                          # un « git add -A » ne les remet pas
    assert _suivis(d) == [] and (d / 'parts/hist_book_2026-W51.jsonl').exists()
    coffre.calls.clear()
    code, st = CP.envoyer(r2, str(d), NOW, 'prive')                               # passage suivant, rien de neuf
    assert code == 0 and st['sortis'] == 0 and st['envoyes'] == 2
    assert coffre.count('PUT') == 0                                               # déjà au coffre : rien renvoyé
    assert [k for v, k in coffre.calls if v == 'GET' and k != MAN] == []          # ni retéléchargé
    assert (d / '.gitignore').read_text(encoding='utf-8').count(CP.BEGIN) == 1


def test_sans_r2_avant_migration_comme_avant(tmp_path):
    d = _depot(tmp_path)
    (d / 'parts/hist_book_2026-W51_2.jsonl').write_bytes(_l('nouveau'))
    (d / 'parts/hist_book_2026-W40.jsonl.gz').write_bytes(_gz('fige'))
    CP.F.exclure(str(d))                                                         # posé par « tirer » sur le runner
    code, st = CP.envoyer(None, str(d), NOW, 'prive')
    assert code == 0 and st['git'] and st['sortis'] == 0
    assert 'parts/hist_book_2026-W51_2.jsonl' in _suivis(d)                       # ajouté à git, comme avant
    assert 'parts/hist_book_2026-W40.jsonl.gz' not in _suivis(d)                  # jamais une figée de hist_r2
    assert CP.BEGIN not in (d / '.gitignore').read_text(encoding='utf-8')


def test_coffre_non_verifie_avant_migration_rien_ne_sort(tmp_path, coffre):
    class Abime(FakeS3):
        def get_object(self, Bucket, Key):
            r = super().get_object(Bucket, Key)
            if Key != MAN:
                r['Body'] = io.BytesIO(b'')
            return r
    d = _depot(tmp_path)
    code, st = CP.envoyer(_r2(Abime()), str(d), NOW, 'prive')
    assert code == 0 and st['echecs'] and st['sortis'] == 0 and len(_suivis(d)) == 6
    assert CP.BEGIN not in (d / '.gitignore').read_text(encoding='utf-8')


def test_sans_r2_apres_migration_rien_dans_git_et_erreur(tmp_path, coffre):
    d = _depot(tmp_path)
    assert CP.envoyer(_r2(coffre), str(d), NOW, 'prive')[0] == 0
    _git(d, 'commit', '-q', '-m', 'migration')
    (d / 'parts/hist_book_2026-W51.jsonl').write_bytes(_l('g', 'h', 'j'))
    code, st = CP.envoyer(None, str(d), NOW, 'prive')
    assert code == 1 and st['echecs'] >= 1 and not st['git'] and _suivis(d) == []


def test_partition_compressee_dans_le_run_et_doublon_couvert(tmp_path, coffre):
    d = _depot(tmp_path, {'parts/hist_book_2026-W50.jsonl': _l('x', 'y')})
    r2 = _r2(coffre)
    coffre.put_raw('parts/hist/hist_book_2026-W50.jsonl', _l('x'))              # envoyé en clair un soir précédent
    p = d / 'parts/hist_book_2026-W50.jsonl'
    p.write_bytes(_l('x', 'y', 'z'))
    (d / 'parts/hist_book_2026-W50.jsonl.gz').write_bytes(gzip.compress(p.read_bytes(), mtime=0))
    p.unlink()                                                                    # compress_hist_partitions
    code, st = CP.envoyer(r2, str(d), NOW, 'prive')
    assert code == 0 and st['sortis'] == 1 and _suivis(d) == []
    gz = coffre.raw('parts/hist/hist_book_2026-W50.jsonl.gz')
    assert _lignes('g.gz', gz) == _lignes('p', _l('x', 'y', 'z'))
    c = _man(coffre)['hist_book_2026-W50.jsonl.gz']['couvre']
    assert c['nom'] == 'hist_book_2026-W50.jsonl' and c['size'] == len(coffre.raw('parts/hist/hist_book_2026-W50.jsonl'))
    coffre.calls.clear()
    assert CP.envoyer(r2, str(d), NOW, 'prive')[0] == 0                           # déjà replié : rien retéléchargé
    assert [k for v, k in coffre.calls if v == 'GET' and k != MAN] == []


def test_deux_runs_concurrents_gardent_les_lignes_des_deux(coffre):
    class Course(FakeS3):
        avant = None

        def put_object(self, Bucket, Key, Body, **kw):
            if self.avant:
                f, self.avant = self.avant, None
                f(self)
            return super().put_object(Bucket, Key, Body, **kw)
    fake = Course()
    n = 'hist_book_2026-W51.jsonl'
    fake.put_raw('parts/hist/' + n, _l('a'))
    fake.avant = lambda c: c.put_raw('parts/hist/' + n, _l('a', 'autre_run'))
    ok, distant = CP.envoyer_un(_r2(fake), n, _l('a', 'nous'))
    assert ok and _lignes(n, fake.raw('parts/hist/' + n)) == _lignes(n, _l('a', 'autre_run', 'nous'))


# ── rédacteur : tirer ────────────────────────────────────────────────────────

def test_redacteur_fusionne_le_coffre_et_bloque_sans_coffre_apres_migration(tmp_path, coffre, monkeypatch):
    d = _depot(tmp_path)
    r2 = _r2(coffre)
    assert CP.envoyer(r2, str(d), NOW, 'prive')[0] == 0
    _git(d, 'commit', '-q', '-m', 'migration')
    for p in (d / 'parts').glob('hist_*'):
        if 'derives' not in p.name:
            p.unlink()                                                            # checkout neuf
    coffre.put_raw('parts/hist/hist_book_2026-W51.jsonl', _l('g', 'h', 'autre'))
    st = CP.tirer(r2, str(d), PP.semaines_recentes(2, NOW), ecrivain=True)
    assert st['echecs'] == 0 and st['coffre'] == 2
    assert _lignes('x', (d / 'parts/hist_book_2026-W51.jsonl').read_bytes()) == _lignes('x', _l('g', 'h', 'autre'))
    assert not (d / 'parts/hist_book_2026-W47.jsonl').exists()                    # hors fenêtre : les lecteurs
    vu = r2_io.hist_vu_lire(str(d))
    assert vu['hist_book_2026-W51.jsonl'] == len(_l('g', 'h', 'autre'))
    monkeypatch.chdir(d)
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.delenv('COURBES_PRIVEES', raising=False)
    r2_io.reset_cache()
    sortie = io.StringIO()
    with contextlib.redirect_stdout(sortie):
        assert CP.main(['tirer', '--ecrivain', '--semaines', '2']) == 1             # collecte sautée, visible
        assert CP.main(['tirer', '--semaines', '2']) == 0                           # un lecteur n'est jamais bloqué
    assert '::error::' in sortie.getvalue() and 'hist_book' not in sortie.getvalue()


def test_redacteur_avant_migration_jamais_bloque(tmp_path, monkeypatch):
    d = _depot(tmp_path)
    monkeypatch.chdir(d)
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    r2_io.reset_cache()
    with contextlib.redirect_stdout(io.StringIO()):
        assert CP.main(['tirer', '--ecrivain', '--semaines', '2']) == 0
    assert (d / 'parts/hist_book_2026-W51.jsonl').read_bytes() == _l('g', 'h')
    r2_io.reset_cache()


# ── lecteurs : r2_io.materialize_hist ────────────────────────────────────────

def _lecteur(tmp_path, coffre, monkeypatch):
    """Coffre migré, puis un checkout neuf de lecteur (rien sur le disque)."""
    d = _depot(tmp_path)
    assert CP.envoyer(_r2(coffre), str(d), NOW, 'prive')[0] == 0
    _git(d, 'commit', '-q', '-m', 'migration')
    for p in (d / 'parts').glob('hist_*'):
        if 'derives' not in p.name:
            p.unlink()
    lecteur = tmp_path / 'lecteur'
    _git(tmp_path, 'clone', '-q', str(d), str(lecteur))
    monkeypatch.chdir(lecteur)
    monkeypatch.setenv('R2_HIST_MATERIALIZE', '1')
    r2_io.hist_oublier()
    return d, lecteur


def test_lecteur_rapatrie_tout_puis_seulement_ce_qui_a_change(tmp_path, coffre, monkeypatch):
    d, lec = _lecteur(tmp_path, coffre, monkeypatch)
    import oddspapi_v5 as ov
    assert sorted(l.strip() for l in ov.iter_hist_lines('book')) == sorted(
        l.decode() for l in _l('a', 'b', 'c', 'd', 'g', 'h').splitlines())
    rep = r2_io.materialize_hist('book')
    assert set(rep.values()) == {'present'} and len(rep) == 4                    # déjà là : rien retéléchargé
    rep = r2_io.materialize_hist()
    assert sorted(v for v in rep.values() if v != 'present') == ['telecharge', 'telecharge'] and len(rep) == 6
    assert all(e in (lec / '.git/info/exclude').read_text(encoding='utf-8') for e in CP.EXCLUSIONS)
    _git(lec, 'add', '-A')
    assert _suivis(lec) == []                                                     # jamais republiées par ce runner
    # la partition courante grandit au coffre (passage suivant du rédacteur)
    coffre.put_raw('parts/hist/hist_book_2026-W51.jsonl', _l('g', 'h', 'nuit2'))
    r2_io.hist_oublier()
    coffre.calls.clear()
    rep = r2_io.materialize_hist('book')
    assert rep['hist_book_2026-W51.jsonl'] == 'rafraichi'
    assert [k for v, k in coffre.calls if v == 'GET' and k != MAN] == ['parts/hist/hist_book_2026-W51.jsonl']
    assert (lec / 'parts/hist_book_2026-W51.jsonl').read_bytes() == _l('g', 'h', 'nuit2')
    r2_io.hist_oublier()
    coffre.calls.clear()
    r2_io.materialize_hist('book')                                                # à jour : aucun téléchargement
    assert [k for v, k in coffre.calls if v == 'GET' and k != MAN] == []


def test_lecteur_ne_perd_jamais_une_ligne_locale(tmp_path, coffre, monkeypatch):
    d, lec = _lecteur(tmp_path, coffre, monkeypatch)
    r2_io.materialize_hist()
    p = lec / 'parts/hist_book_2026-W51.jsonl'
    p.write_bytes(p.read_bytes() + _l('ecrit_ici'))                               # un rédacteur prolonge sa copie
    coffre.put_raw('parts/hist/hist_book_2026-W51.jsonl', _l('g', 'h', 'autre_run'))
    r2_io.hist_oublier()
    r2_io.materialize_hist('book')
    assert _lignes('x', p.read_bytes()) == _lignes('x', _l('g', 'h', 'ecrit_ici', 'autre_run'))
    r2_io.hist_oublier()
    coffre.calls.clear()
    r2_io.materialize_hist('book')                                                # version du coffre déjà fusionnée
    assert [k for v, k in coffre.calls if v == 'GET' and k != MAN] == []


def test_lecteur_ne_rapatrie_que_le_gz_d_un_doublon_couvert(tmp_path, coffre, monkeypatch):
    d, lec = _lecteur(tmp_path, coffre, monkeypatch)
    r2 = _r2(coffre)
    coffre.put_raw('parts/hist/hist_set2_2026-W50.jsonl.gz', _gz('f', 'g2'))     # compressée après un ajout
    CP.F.debut(r2)
    assert CP.replier(r2, {'hist_set2_2026-W50.jsonl'}) == 0 and CP.F.fin(r2) == 0
    (lec / 'parts/hist_set2_2026-W50.jsonl').write_bytes(_l('f'))                 # copie du coffre d'un run précédent
    r2_io.hist_oublier()
    rep = r2_io.materialize_hist('set2')
    assert rep['hist_set2_2026-W50.jsonl'] == 'couvert'
    assert not (lec / 'parts/hist_set2_2026-W50.jsonl').exists()                  # lue une seule fois, via le .gz
    import oddspapi_v5 as ov
    assert sorted(l.strip() for l in ov.iter_hist_lines('set2')) == sorted(l.decode() for l in _l('f', 'g2').splitlines())


def test_lecteur_sans_coffre_le_dit(tmp_path, coffre, monkeypatch):
    d, lec = _lecteur(tmp_path, coffre, monkeypatch)
    uninstall()
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    r2_io.reset_cache()
    import oddspapi_v5 as ov
    ov._GARDE_RECENTES.clear()
    sortie = io.StringIO()
    with contextlib.redirect_stdout(sortie):
        assert r2_io.materialize_hist() == {}
        assert list(ov.iter_hist_lines('book')) == []
    t = sortie.getvalue()
    assert '::warning::' in t and 'AUCUNE partition' in t and 'hist_book_2026' not in t
    (lec / 'parts/hist_book_2026-W40.jsonl.gz').write_bytes(_gz('vieux'))         # historique périmé : signalé aussi
    ov._GARDE_RECENTES.clear()
    sortie = io.StringIO()
    with contextlib.redirect_stdout(sortie):
        assert len(list(ov.iter_hist_lines('book'))) == 1
    assert 'PÉRIMÉ' in sortie.getvalue()
    install(FakeS3(), 'off')


def test_cache_de_hist_r2_ne_rend_jamais_une_courante_perimee(tmp_path, coffre, monkeypatch):
    d, lec = _lecteur(tmp_path, coffre, monkeypatch)
    cache = tmp_path / 'cache'
    with contextlib.redirect_stdout(io.StringIO()):
        hist_r2.pull(cache_dir=str(cache))
    assert (cache / 'hist_book_2026-W51.jsonl').exists()
    coffre.put_raw('parts/hist/hist_book_2026-W51.jsonl', _l('g', 'h', 'neuf'))   # le manifeste suivra au passage
    for p in (lec / 'parts').glob('hist_*'):
        p.unlink()
    r2_io.reset_cache()
    install(coffre, 'off')
    with contextlib.redirect_stdout(io.StringIO()):
        hist_r2.pull(cache_dir=str(cache))
    assert (lec / 'parts/hist_book_2026-W51.jsonl').read_bytes() == _l('g', 'h', 'neuf')


# ── retour arrière ───────────────────────────────────────────────────────────

def test_retour_arriere_remet_dans_git_sans_l_historique_fige(tmp_path, coffre):
    d = _depot(tmp_path)
    r2 = _r2(coffre)
    coffre.put_raw('parts/hist/hist_book_2026-W40.jsonl.gz', _gz('fige'))          # sortie par hist_r2 en octobre
    assert CP.envoyer(r2, str(d), NOW, 'prive')[0] == 0
    _git(d, 'commit', '-q', '-m', 'migration')
    for p in (d / 'parts').glob('hist_*'):
        if 'derives' not in p.name:
            p.unlink()
    (d / 'parts/hist_book_2026-W40.jsonl.gz').write_bytes(_gz('fige'))          # rapatriée par un lecteur
    code, st = CP.envoyer(r2, str(d), NOW, 'depot')
    assert code == 0 and st['git']
    assert len(_suivis(d)) == 6 and 'parts/hist_book_2026-W40.jsonl.gz' not in _suivis(d)
    assert CP.BEGIN not in (d / '.gitignore').read_text(encoding='utf-8')
    assert hist_r2.read_block(str(d / '.gitignore')) == ['hist_book_2026-W40.jsonl.gz']
    assert (d / 'parts/hist_book_2026-W51.jsonl').read_bytes() == _l('g', 'h')
    assert CP.annuler(None, str(d)) == 1                                          # sans coffre : impossible, rien changé


# ── 1057 inchangé par la généralisation ──────────────────────────────────────

def test_derives_prives_est_une_configuration_du_mecanisme_commun():
    assert isinstance(DP.F, PP.Famille) and isinstance(CP.F, PP.Famille) and DP.F is not CP.F
    assert DP.cle('hist_derives_2026-W51.jsonl') == 'prive/derives/hist_derives_2026-W51.jsonl'
    assert DP.F.compresse and not CP.F.compresse                                 # courbes : compress_hist_partitions
    assert DP.EXCLUSION in DP.F.exclusions and DP.F.var_mode == 'DERIVES_PRIVES'


# ── journaux publics ─────────────────────────────────────────────────────────

def test_journal_des_nombres_seulement(tmp_path, monkeypatch):
    d = _depot(tmp_path)
    monkeypatch.chdir(d)
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    r2_io.reset_cache()
    sortie = io.StringIO()
    with contextlib.redirect_stdout(sortie):
        for a in (['tirer', '--semaines', '2'], ['etat'], ['envoyer']):
            CP.main(a)
    r2_io.reset_cache()
    (d / 'parts/hist_book_2026-W49.jsonl').write_bytes(_l('z') * 1)
    r = subprocess.run([sys.executable, str(R / 'scripts' / 'compress_hist_partitions.py')], cwd=d,
                       capture_output=True, text=True, env={**os.environ, 'MIN_MB': '0', 'EXTRA_GLOBS': '',
                                                             'MARKETS': 'book,set1,set2'})
    t = sortie.getvalue() + r.stdout + r.stderr
    assert r.returncode == 0 and 'compressée(s)' in r.stdout
    assert t and 'hist_book' not in t and 'hist_set' not in t and 'bookx' not in t.lower() and 'joueury' not in t.lower()
    for f in ('courbes_privees.py', 'partitions_privees.py', 'derives_prives.py', 'compress_hist_partitions.py'):
        src = (R / 'scripts' / f).read_text(encoding='utf-8')
        for l_ in re.findall(r'print\((f?["\'][^\n]*)', src):
            assert not re.search(r'\{(nom|n|b|k|p|chemin|name|path)\b', l_), (f, l_)
    src = (R / 'scripts' / 'r2_io.py').read_text(encoding='utf-8')
    corps = src[src.index('def materialize_hist('):src.index('def materialize(path')]
    assert not re.search(r'(log|print|warn_once)\([^\n]*\{(name|path|n)\b', corps)


def test_meta_public_sans_noms_ni_tailles():
    src = (R / 'scripts' / 'fetch_book_curves.py').read_text(encoding='utf-8')
    assert "startswith(('hist_book_', 'hist_set1_', 'hist_set2_'))" in src and "startswith('hist_derives_')" in src


# ── workflows ────────────────────────────────────────────────────────────────

def _wf(n):
    return (WF / n).read_text(encoding='utf-8')


def test_redacteur_workflow():
    y = _wf('fetch_book_curves.yml')
    i = {k: y.index(v) for k, v in (('dt', 'derives_prives.py tirer --ecrivain'),
                                     ('ct', 'courbes_privees.py tirer --ecrivain --semaines 2'),
                                     ('f', 'python scripts/discret.py -- python scripts/fetch_book_curves.py'),
                                     ('c', 'python scripts/compress_hist_partitions.py'),
                                     ('de', 'derives_prives.py envoyer'), ('ce', 'courbes_privees.py envoyer'),
                                     ('co', '- name: Commit'))}
    assert i['dt'] < i['ct'] < i['f'] < i['c'] < i['de'] < i['ce'] < i['co']
    ligne = y[i['ct']:y.index('\n', i['ct'])]
    assert '|| true' not in ligne                                                 # coffre injoignable : collecte sautée
    # 1111 (22/12/2026, Lucas : « retire les autres relevés ») : interrupteur fixé à « prive » (plus de retour au dépôt
    # public) et envoi seulement une fois la recopie de l'historique vérifiée (verrou de migration)
    etape = y[y.rindex('- name:', 0, i['ct']):i['ct']]
    assert "COURBES_PRIVEES: prive" in etape and 'if: always()' not in etape
    etape = y[y.rindex('- name:', 0, i['ce']):i['ce']]
    assert "if: ${{ (always()) && steps.releves_verrou.outputs.ok == '1' }}" in etape and "COURBES_PRIVEES: prive" in etape
    assert '|| true' not in y[i['ce']:y.index('\n', i['ce'])]
    assert 'concurrency:' in y
    for w in WF.glob('*.yml'):                                                    # plus aucun « git add » des courbes
        for l_ in w.read_text(encoding='utf-8').splitlines():
            s = l_.split('#')[0]
            if 'git add' in s and re.search(r"parts/hist_(\*|book|set1|set2)", s):
                for m in ('book', 'set1', 'set2'):
                    assert f':(exclude)parts/hist_{m}_*' in s, (w.name, l_)
    for w in ('fetch_book_curves.yml', 'pages.yml', 'pronostic.yml', 'pronostics_quotidien.yml'):
        for nom in re.findall(r'- name: (.*)', _wf(w)):
            assert ': ' not in nom.split('  #')[0], (w, nom)
    for w in WF.glob('*.yml'):
        t = w.read_text(encoding='utf-8')
        if re.search(r'\n\s+/?scripts/derives_prives\.py\n', t):                  # extraits partiels : le module commun
            assert re.search(r'\n\s+/?scripts/partitions_privees\.py\n', t), w.name
    for w in ('pages.yml', 'lab_quotidien.yml', 'lab_gel.yml'):
        assert 'rapidapi' not in _wf(w).lower()


def test_lecteurs_rapatrient_l_historique():
    """Tout workflow qui extrait les courbes (sparse /parts/hist_* ou /parts/hist_book_*) ou lance hist_r2 pull les
    rapatrie du coffre (R2_HIST_MATERIALIZE=1) — sauf courbes_r2 et hist_r2_migration, qui n'en lisent pas le contenu."""
    for w in WF.glob('*.yml'):
        t = w.read_text(encoding='utf-8')
        if w.name in ('courbes_r2.yml', 'hist_r2_migration.yml'):
            continue
        if re.search(r'\n\s+/parts/hist_(\*|book_\*|set1_\*|set2_\*)\n', t) or 'hist_r2.py pull' in t:
            assert "R2_HIST_MATERIALIZE: '1'" in t, w.name
