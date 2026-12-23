"""1057 (17/12/2026, Lucas : « passe les en privé ») — les relevés de nuit des marchés dérivés (parts/hist_derives_*)
quittent le dépôt public pour le coffre R2 privé (scripts/derives_prives.py). Coffre simulé en mémoire (aucun réseau),
petits dépôts git dans tmp_path : aucun fichier du dépôt n'est écrit."""
import contextlib
import datetime as dt
import gzip
import hashlib
import io
import os
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import derives_prives as DP  # noqa: E402
import r2_io  # noqa: E402

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=UTC)          # jeudi, semaine 2026-W51
WF = R / '.github' / 'workflows'


class FauxR2:
    """get_with_etag / get / put (If-None-Match, If-Match) / list, comme r2_io.R2. abime : la relecture rend vide.
    avant_put : appelé une fois juste avant la prochaine écriture (un autre run qui écrit entre-temps)."""

    def __init__(self, abime=False):
        self.o, self.ecritures, self.abime, self.avant_put = {}, [], abime, None

    def get_with_etag(self, k):
        if k not in self.o:
            return None
        d = self.o[k]
        return (b'' if self.abime else d), hashlib.md5(d).hexdigest()

    def get(self, k):
        g = self.get_with_etag(k)
        return None if g is None else g[0]

    def put(self, k, data, create_only=False, if_match=None, content_type=None, metadata=None):
        if self.avant_put:
            f, self.avant_put = self.avant_put, None
            f(self)
        cur = self.o.get(k)
        if create_only and cur is not None:
            raise r2_io.PreconditionFailed(k)
        if if_match and (cur is None or hashlib.md5(cur).hexdigest() != if_match):
            raise r2_io.PreconditionFailed(k)
        self.o[k] = bytes(data)
        self.ecritures.append(k)
        return hashlib.md5(data).hexdigest()

    def list(self, prefix):
        return [(k, len(v)) for k, v in sorted(self.o.items()) if k.startswith(prefix)]


def _git(d, *a):
    return subprocess.run(['git', '-C', str(d), '-c', 'user.name=t', '-c', 'user.email=t@t', *a],
                          capture_output=True, text=True, check=True).stdout


def _depot(tmp_path, fichiers):
    d = tmp_path / 'depot'
    (d / 'parts').mkdir(parents=True)
    _git(d, 'init', '-q')
    (d / '.gitignore').write_text('# racine\n', encoding='utf-8')
    for nom, octets in fichiers.items():
        (d / nom).write_bytes(octets)
    _git(d, 'add', '-A')
    _git(d, 'commit', '-q', '-m', 'init')
    return d


def _suivis(d):
    return sorted(p for p in _git(d, 'ls-files').split() if 'hist_derives_' in p)


def _l(*uids):
    return b''.join(b'{"uid": "%s", "book": "pinnacle"}\n' % u.encode() for u in uids)


def _lignes(nom, octets):
    return sorted(DP.lignes(nom, octets))


FICHIERS = {
    'parts/hist_derives_2026-W48.jsonl.gz': gzip.compress(_l('a', 'b'), mtime=0),
    'parts/hist_derives_2026-W49.jsonl': _l('c'),
    'parts/hist_derives_2026-W47.jsonl': b'',
    'parts/hist_derives_2026-W51.jsonl': _l('d', 'e'),
    'parts/hist_book_2026-W51.jsonl': b'{"courbe": 1}\n',
}


# ── noms, semaines ───────────────────────────────────────────────────────────

def test_semaines_et_partitions_closes():
    assert DP.semaine('parts/hist_derives_2026-W51_2.jsonl.gz') == '2026-W51'
    assert DP.semaine('hist_book_2026-W51.jsonl') is None and DP.base('hist_derives_2026-W50.jsonl.gz').endswith('.jsonl')
    assert DP.semaines_recentes(2, NOW) == {'2026-W51', '2026-W50'} == DP.fenetre(NOW)
    assert DP.cle('parts/hist_derives_2026-W51.jsonl') == 'prive/derives/hist_derives_2026-W51.jsonl'
    assert DP.fige('hist_derives_2026-W50.jsonl', NOW) and not DP.fige('hist_derives_2026-W51.jsonl', NOW)
    lundi = dt.datetime(2026, 12, 21, 3, 0, tzinfo=UTC)                        # 6 h de marge après le changement
    assert not DP.fige('hist_derives_2026-W51.jsonl', lundi)
    assert DP.fige('hist_derives_2026-W51.jsonl', lundi + dt.timedelta(hours=4))
    assert DP.mode({}) == 'prive' and DP.mode({'DERIVES_PRIVES': 'depot'}) == 'depot'
    assert DP.mode({'DERIVES_PRIVES': 'nimporte'}) == 'prive'
    assert DP.preferes(['hist_derives_2026-W50.jsonl', 'hist_derives_2026-W50.jsonl.gz', 'hist_derives_2026-W51.jsonl']) \
        == {'hist_derives_2026-W50.jsonl': 'hist_derives_2026-W50.jsonl.gz',
            'hist_derives_2026-W51.jsonl': 'hist_derives_2026-W51.jsonl'}


# ── ajout seul ───────────────────────────────────────────────────────────────

def test_fusion_ne_raccourcit_jamais():
    n = 'hist_derives_2026-W51.jsonl'
    assert DP.fusion(n, _l('a', 'b', 'c'), _l('a')) == _l('a', 'b', 'c')          # local plus court : le coffre reste
    assert DP.fusion(n, _l('a'), _l('a', 'z')) == _l('a', 'z')
    g = 'hist_derives_2026-W48.jsonl.gz'
    m = DP.fusion(g, gzip.compress(_l('a', 'b')), gzip.compress(_l('a', 'x')))
    assert _lignes(g, m) == _lignes(n, _l('a', 'b', 'x'))
    assert DP.fusion(n, None, _l('a')) == _l('a') and DP.fusion(n, _l('a'), None) == _l('a')


def test_deux_runs_concurrents_gardent_les_lignes_des_deux():
    r2 = FauxR2()
    n = 'hist_derives_2026-W51.jsonl'
    r2.o[DP.cle(n)] = _l('a')
    r2.avant_put = lambda c: c.o.__setitem__(DP.cle(n), _l('a', 'autre_run'))     # écrit entre notre lecture et notre envoi
    ok, distant = DP.envoyer_un(r2, n, _l('a', 'nous'))
    assert ok and _lignes(n, r2.o[DP.cle(n)]) == _lignes(n, _l('a', 'autre_run', 'nous')) and distant == r2.o[DP.cle(n)]


def test_coffre_qui_relit_autre_chose_n_est_pas_verifie():
    assert DP.envoyer_un(FauxR2(abime=True), 'hist_derives_2026-W51.jsonl', _l('a'))[0] is False


# ── migration ────────────────────────────────────────────────────────────────

def test_premier_passage_migre_puis_sort_de_git(tmp_path):
    d = _depot(tmp_path, FICHIERS)
    (d / 'parts/hist_derives_2026-W51.jsonl').write_bytes(_l('d', 'e', 'f'))        # les lignes de ce passage
    r2 = FauxR2()
    code, st = DP.envoyer(r2, str(d), NOW, 'prive')
    assert code == 0 and st['sortis'] == 4 and st['gardes'] == 0 and st['echecs'] == 0
    for nom, octets in FICHIERS.items():
        if 'hist_derives_' not in nom:
            continue
        k = DP.cle(nom)
        assert k in r2.o, nom
        attendu = _l('d', 'e', 'f') if nom.endswith('W51.jsonl') else octets
        assert _lignes(nom, r2.o[k]) == _lignes(nom, attendu), nom
    assert _suivis(d) == []                                                      # plus aucune copie dans git
    assert 'parts/hist_book_2026-W51.jsonl' in _git(d, 'ls-files')               # les courbes ne bougent pas
    gi = (d / '.gitignore').read_text(encoding='utf-8')
    assert DP.BEGIN in gi and DP.EXCLUSION in gi and DP.END in gi
    assert ' .gitignore' in _git(d, 'status', '--porcelain') or 'M  .gitignore' in _git(d, 'status', '--porcelain')
    _git(d, 'commit', '-q', '-m', 'migration')
    _git(d, 'add', '-A')                                                          # un « git add -A » ne les remet pas
    assert _suivis(d) == [] and (d / 'parts/hist_derives_2026-W51.jsonl').exists()
    code, st = DP.envoyer(r2, str(d), NOW, 'prive')                               # passage suivant : idempotent
    assert code == 0 and st['sortis'] == 0 and (d / '.gitignore').read_text(encoding='utf-8').count(DP.BEGIN) == 1


def test_sans_r2_avant_migration_rien_ne_sort_de_git(tmp_path):
    d = _depot(tmp_path, FICHIERS)
    (d / 'parts/hist_derives_2026-W51_2.jsonl').write_bytes(_l('nouveau'))
    code, st = DP.envoyer(None, str(d), NOW, 'prive')
    assert code == 0 and st['git'] and st['sortis'] == 0
    assert 'parts/hist_derives_2026-W51_2.jsonl' in _suivis(d)                    # gardé dans git, comme avant
    assert len(_suivis(d)) == 5 and DP.BEGIN not in (d / '.gitignore').read_text(encoding='utf-8')


def test_coffre_non_verifie_avant_migration_rien_ne_sort(tmp_path):
    d = _depot(tmp_path, FICHIERS)
    code, st = DP.envoyer(FauxR2(abime=True), str(d), NOW, 'prive')
    assert code == 0 and st['echecs'] and st['sortis'] == 0 and len(_suivis(d)) == 4
    assert DP.BEGIN not in (d / '.gitignore').read_text(encoding='utf-8')


def test_sans_r2_apres_migration_rien_dans_git_et_erreur_visible(tmp_path):
    d = _depot(tmp_path, FICHIERS)
    r2 = FauxR2()
    assert DP.envoyer(r2, str(d), NOW, 'prive')[0] == 0
    _git(d, 'commit', '-q', '-m', 'migration')
    (d / 'parts/hist_derives_2026-W51.jsonl').write_bytes(_l('d', 'e', 'g'))
    code, st = DP.envoyer(None, str(d), NOW, 'prive')
    assert code == 1 and st['echecs'] >= 1 and not st['git'] and _suivis(d) == []


def test_partition_compressee_dans_le_run_sort_par_sa_version_git(tmp_path):
    d = _depot(tmp_path, {'parts/hist_derives_2026-W50.jsonl': _l('x', 'y')})
    p = d / 'parts/hist_derives_2026-W50.jsonl'
    assert DP.compresser(str(d), NOW, min_mb=0) == 1                             # close, compressée, vérifiée
    assert not p.exists() and gzip.decompress((d / 'parts/hist_derives_2026-W50.jsonl.gz').read_bytes()) == _l('x', 'y')
    r2 = FauxR2()
    code, st = DP.envoyer(r2, str(d), NOW, 'prive')
    assert code == 0 and st['sortis'] == 1 and _suivis(d) == []
    assert _lignes('g.gz', r2.o[DP.cle('hist_derives_2026-W50.jsonl.gz')]) == _lignes('p', _l('x', 'y'))


def test_compression_jamais_la_semaine_en_cours_ni_pendant_la_marge(tmp_path):
    d = tmp_path / 'd'
    (d / 'parts').mkdir(parents=True)
    (d / 'parts/hist_derives_2026-W51.jsonl').write_bytes(_l('a'))
    assert DP.compresser(str(d), NOW, min_mb=0) == 0
    assert DP.compresser(str(d), dt.datetime(2026, 12, 21, 2, 0, tzinfo=UTC), min_mb=0) == 0
    assert DP.compresser(str(d), dt.datetime(2026, 12, 21, 7, 0, tzinfo=UTC), min_mb=0) == 1


def test_repli_du_jsonl_dans_le_gz(tmp_path):
    r2 = FauxR2()
    b = 'hist_derives_2026-W50.jsonl'
    r2.o[DP.cle(b)] = _l('a', 'b', 'tardive')
    r2.o[DP.cle(b + '.gz')] = gzip.compress(_l('a', 'b'), mtime=0)
    assert DP.replier(r2, {b}) == 0
    assert _lignes('x.gz', r2.o[DP.cle(b + '.gz')]) == _lignes('x', _l('a', 'b', 'tardive'))


# ── lecteurs ─────────────────────────────────────────────────────────────────

def test_lecteur_ne_rapatrie_que_ses_semaines(tmp_path):
    d = _depot(tmp_path, {'parts/hist_book_2026-W51.jsonl': b'x\n'})
    r2 = FauxR2()
    r2.o[DP.cle('hist_derives_2026-W50.jsonl')] = _l('a')
    r2.o[DP.cle('hist_derives_2026-W50.jsonl.gz')] = gzip.compress(_l('a'), mtime=0)
    r2.o[DP.cle('hist_derives_2026-W51.jsonl')] = _l('b')
    r2.o[DP.cle('hist_derives_2026-W40.jsonl.gz')] = gzip.compress(_l('vieux'), mtime=0)
    r2.o['prive/archive/parts/hist_derives_2026-W30.jsonl.gz'] = b'autre prefixe'
    st = DP.tirer(r2, str(d), DP.semaines_recentes(2, NOW))
    assert st['coffre'] == 2 and st['echecs'] == 0
    assert sorted(p.name for p in (d / 'parts').glob('hist_derives_*')) == ['hist_derives_2026-W50.jsonl.gz',
                                                                             'hist_derives_2026-W51.jsonl']
    assert DP.EXCLUSION in (d / '.git' / 'info' / 'exclude').read_text(encoding='utf-8')
    _git(d, 'add', '-A')
    assert _suivis(d) == []                                                       # jamais republiés par ce runner
    assert DP.tirer(r2, str(d))['coffre'] == 3                                    # tout : + la vieille semaine


def test_lecteur_ne_touche_pas_une_copie_git_et_reprend_un_extrait_partiel(tmp_path):
    d = _depot(tmp_path, {'parts/hist_derives_2026-W51.jsonl': _l('git'),
                          'parts/hist_derives_2026-W50.jsonl': _l('git50')})
    r2 = FauxR2()
    r2.o[DP.cle('hist_derives_2026-W51.jsonl')] = _l('git', 'coffre')
    (d / 'parts/hist_derives_2026-W50.jsonl').unlink()                            # hors de l'extrait partiel
    st = DP.tirer(r2, str(d), DP.semaines_recentes(2, NOW))
    assert st == {'coffre': 0, 'git_garde': 1, 'git_repris': 1, 'echecs': 0}
    assert (d / 'parts/hist_derives_2026-W51.jsonl').read_bytes() == _l('git')    # copie du checkout intacte
    assert (d / 'parts/hist_derives_2026-W50.jsonl').read_bytes() == _l('git50')
    st = DP.tirer(r2, str(d), None, ecrivain=True)                                # le rédacteur fusionne
    assert (d / 'parts/hist_derives_2026-W51.jsonl').read_bytes() == _l('git', 'coffre')


def test_sans_r2_le_lecteur_lit_ses_copies_locales(tmp_path):
    d = _depot(tmp_path, {'parts/hist_derives_2026-W51.jsonl': _l('a')})
    st = DP.tirer(None, str(d), DP.semaines_recentes(2, NOW))
    assert st == {'coffre': 0, 'git_garde': 1, 'git_repris': 0, 'echecs': 0}
    assert (d / 'parts/hist_derives_2026-W51.jsonl').read_bytes() == _l('a')


# ── retour arrière ───────────────────────────────────────────────────────────

def test_retour_arriere_remet_tout_dans_git(tmp_path):
    d = _depot(tmp_path, FICHIERS)
    r2 = FauxR2()
    assert DP.envoyer(r2, str(d), NOW, 'prive')[0] == 0
    _git(d, 'commit', '-q', '-m', 'migration')
    for p in (d / 'parts').glob('hist_derives_*'):                                # un checkout neuf : rien sur le disque
        p.unlink()
    code, st = DP.envoyer(r2, str(d), NOW, 'depot')
    assert code == 0 and st['git']
    assert len(_suivis(d)) == 4 and DP.BEGIN not in (d / '.gitignore').read_text(encoding='utf-8')
    assert (d / 'parts/hist_derives_2026-W51.jsonl').read_bytes() == _l('d', 'e')
    assert DP.annuler(None, str(d)) == 1                                          # sans coffre : impossible, rien changé


# ── journaux publics, workflows ──────────────────────────────────────────────

def test_journal_des_nombres_seulement(tmp_path, monkeypatch):
    d = _depot(tmp_path, FICHIERS)
    monkeypatch.chdir(d)
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    r2_io.reset_cache()
    sortie = io.StringIO()
    with contextlib.redirect_stdout(sortie):
        for a in (['tirer', '--semaines', '2'], ['etat'], ['envoyer']):
            DP.main(a)
    r2_io.reset_cache()
    t = sortie.getvalue()
    assert t and 'hist_derives' not in t and 'pinnacle' not in t.lower() and 'parts/' not in t
    src = (R / 'scripts' / 'derives_prives.py').read_text(encoding='utf-8')
    for l_ in re.findall(r'print\((f?["\'][^\n]*)', src):
        assert not re.search(r'\{(nom|n|b|k|p|chemin)\b', l_), l_


def _wf(n):
    return (WF / n).read_text(encoding='utf-8')


def test_redacteurs():
    y = _wf('fetch_book_curves.yml')
    t, f_, c, e, co = (y.index('derives_prives.py tirer --ecrivain --semaines 2'),
                       y.index('python scripts/discret.py -- python scripts/fetch_book_curves.py'),
                       y.index('python scripts/compress_hist_partitions.py'), y.index('derives_prives.py envoyer'),
                       y.index('- name: Commit'))
    assert t < f_ < c < e < co
    assert "MARKETS: 'book,set1,set2'" in y                                       # plus compressés (ni nommés) ici
    # 1111 (22/12/2026, Lucas : « retire les autres relevés ») : plus aucun « git add » de parts/ dans ce workflow, et
    # l'envoi attend la recopie vérifiée de l'historique (verrou de migration)
    assert "git add -A -- 'parts/hist_*'" not in y
    etape = y[y.rindex('- name:', 0, e):e]
    assert 'always()' in etape and "steps.releves_verrou.outputs.ok == '1'" in etape and '|| true' not in y[e:y.index('\n', e)]
    y = _wf('rattrapage_derives.yml')
    assert 'git add -- parts/hist_derives_*' not in y and 'derives_prives.py tirer --ecrivain' in y
    assert y.index('derives_prives.py tirer') < y.index('python scripts/discret.py -- python scripts/rattrapage_derives.py') \
        < y.index('derives_prives.py envoyer')
    assert y[y.index('- name: Commit'):].split('\n')[1].strip() == 'if: always()'
    for w in WF.glob('*.yml'):                                                    # plus aucun « git add » des relevés
        for l_ in w.read_text(encoding='utf-8').splitlines():
            if 'git add' in l_ and 'hist_derives' in l_:
                assert ':(exclude)parts/hist_derives_*' in l_, (w.name, l_)
    src = (R / 'scripts' / 'fetch_book_curves.py').read_text(encoding='utf-8')
    assert "startswith('hist_derives_')" in src                                   # ni noms ni tailles dans le méta public


def test_lecteurs():
    for w, avant, arg in (('pages.yml', '- name: Construire _site', 'tirer ||'),
                          ('pronostic.yml', 'python simulateur/etude_marches_derives.py', 'tirer ||'),
                          ('carte_valeur.yml', 'python simulateur/carte_valeur.py', 'tirer ||'),
                          ('pronostics_quotidien.yml', 'python simulateur/selection_du_jour.py . --telegram',
                           'tirer --semaines 2 ||')):
        y = _wf(w)
        i = y.index('derives_prives.py ' + arg)
        assert i < y.index(avant), w
        etape = y[y.rindex('- name:', 0, i):i]
        assert "DERIVES_PRIVES: ${{ vars.DERIVES_PRIVES || 'prive' }}" in etape, w
        if 'sparse-checkout:' in y:
            assert re.search(r'\n\s+/?scripts/derives_prives\.py\n', y), w
        for nom in re.findall(r'- name: (.*)', y):
            assert ': ' not in nom, (w, nom)
    assert 'git sparse-checkout add "/parts/hist_derives_' not in _wf('pronostics_quotidien.yml')
