"""1014 (15/12/2026, Lucas : le dépôt repasse l'alerte de taille) : les vieux fichiers de données partent au coffre privé,
vérifiés par relecture AVANT d'être retirés ; un index au dépôt dit où ils sont ; les lecteurs des relevés archivés les
relisent du coffre (cache temporaire hors du dépôt) ; la mesure de taille distingue contenu et historique.
Coffre simulé (aucun réseau), tout dans tmp_path : aucun fichier du dépôt n'est écrit."""
import datetime as dt
import gzip
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'simulateur'))
import archive_io as AIO  # noqa: E402
import archiver_vieux_mois as AV  # noqa: E402
import taille_depot as TD  # noqa: E402

JOUR = dt.date(2026, 12, 15)


class FauxCoffre:
    """Mêmes get / put que r2_io.R2, en mémoire. abime : la relecture rend autre chose que ce qui a été écrit."""

    def __init__(self, abime=False):
        self.objets, self.ecritures, self.abime = {}, [], abime

    def get(self, k):
        o = self.objets.get(k)
        return (o[:-1] + b'?') if (o is not None and self.abime) else o

    def put(self, k, octets, **_):
        self.ecritures.append(k)
        self.objets[k] = bytes(octets)


def _ecrire(racine, chemin, octets):
    p = racine / chemin
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(octets)
    return chemin


def _faux_git_rm(racine, chemin):
    (pathlib.Path(racine) / chemin).unlink()
    return True


PRET = "sparse: scripts/archive_io.py archives_coffre.json\nrun: python scripts/archive_io.py rapatrier 'parts/hist_derives_*'\n"


def _depot(tmp_path, pret=('pages.yml', 'pronostic.yml')):
    """Un petit dépôt : vieux relevés, relevés récents, vieux paquet, courbes égarées à la racine, dossiers à garder.
    pret : les workflows lecteurs des relevés qui ont déjà l'étape de rapatriement."""
    for wf in ('pages.yml', 'pronostic.yml'):
        _ecrire(tmp_path, f'.github/workflows/{wf}', (PRET if wf in pret else 'run: python scripts/pages_seo.py\n').encode())
    f = [_ecrire(tmp_path, 'parts/hist_derives_2026-W30.jsonl.gz', gzip.compress(b'{"uid": "vieux"}\n')),
         _ecrire(tmp_path, 'parts/hist_derives_2026-W49.jsonl', b'{"uid": "recent"}\n'),
         _ecrire(tmp_path, 'parts/hist_book_2026-W30.jsonl.gz', b'B' * 50),
         _ecrire(tmp_path, 'hist_book_2026-W38_2.jsonl.gz', b'C' * 40),
         _ecrire(tmp_path, 'lab_livraison323.zip', b'Z' * 30),
         _ecrire(tmp_path, 'clv_history/clv_history_2026-06.jsonl', b'L' * 20),
         _ecrire(tmp_path, 'clv_history/clv_history_2026-12.jsonl', b'L' * 10),
         _ecrire(tmp_path, 'scripts/outil.py', b'print(1)\n')]
    return f


# ───────────────────────────── la règle ─────────────────────────────
def test_periodes_et_limite():
    assert AV.fin_periode('2026-W38') == dt.date(2026, 9, 20)
    assert AV.fin_periode('2026-09') == dt.date(2026, 9, 30)
    assert AV.fin_periode('2026-12') == dt.date(2026, 12, 31)
    assert AV.fin_periode('feuille_2026-10-03.jsonl.gz') == dt.date(2026, 10, 3)
    assert AV.fin_periode('2026-W60') is None and AV.fin_periode('etat.json') is None
    assert AV.limite(JOUR, 2) == dt.date(2026, 10, 15)
    assert AV.limite(dt.date(2026, 4, 30), 2) == dt.date(2026, 2, 28)       # le 30 février n'existe pas
    assert AV.limite(dt.date(2026, 1, 15), 2) == dt.date(2025, 11, 15)


def test_seules_les_familles_partent():
    assert AV.a_archiver('parts/hist_derives_2026-W30.jsonl.gz', JOUR, 2) == ('derives', '2026-W30')
    assert AV.a_archiver('parts/hist_derives_2026-W49.jsonl', JOUR, 2) is None            # trop récent
    assert AV.a_archiver('hist_book_2026-W38_2.jsonl.gz', JOUR, 2) == ('courbes_racine', '2026-W38')
    assert AV.a_archiver('hist_set1_2026-08.jsonl.gz', JOUR, 2) == ('courbes_racine', '2026-08')
    assert AV.a_archiver('lab_livraison323.zip', JOUR, 2) == ('zips_racine', None)
    # jamais : un lecteur les relit en entier sans repli, ou un autre outil s'en charge
    for c in ('parts/hist_book_2026-W30.jsonl.gz', 'clv_history/clv_history_2026-06.jsonl', 'dossier/vieux.zip',
              'historique/feuilles/2018-08-10.jsonl.gz', 'registres_marches/kalshi_2026-06-01.jsonl',
              'simulateur/journal_pronostics/2026-06-01.jsonl.gz', 'parts/pm_ticks_2026-06-01.jsonl.gz',
              'scripts/outil.py', 'resultats_itf/2024-06.jsonl.gz', 'odds_alerts_log/odds_alerts_log_2026-06.jsonl'):
        assert AV.a_archiver(c, JOUR, 2) is None, c


def test_plancher_de_jours_des_releves():
    """Le rattrapage relit 60 jours de relevés : même avec 1 mois demandé, une semaine finie depuis moins de 70 jours reste."""
    assert AV.a_archiver('parts/hist_derives_2026-W44.jsonl', JOUR, 1) is None       # finie le 01/11 : 44 jours
    assert AV.a_archiver('parts/hist_derives_2026-W40.jsonl', JOUR, 1) == ('derives', '2026-W40')   # 04/10 : 72 jours
    assert AV.a_archiver('parts/hist_derives_2026-W41.jsonl', JOUR, 2) is None       # finie le 11/10 : 65 jours
    assert AV.a_archiver('parts/hist_derives_2026-W39.jsonl', JOUR, 2) == ('derives', '2026-W39')
    assert AV.a_archiver('hist_book_2026-W41.jsonl.gz', JOUR, 2) == ('courbes_racine', '2026-W41')   # sans lecteur : pas de plancher
    assert AV.a_archiver('hist_book_2026-W42.jsonl.gz', JOUR, 2) is None             # finie le 18/10, après la limite


def test_une_famille_avec_lecteurs_a_son_repli():
    """Garde-fou de la règle : les lecteurs des relevés passent par archive_io ; la famille ne part que si TOUS les
    workflows qui lancent ces lecteurs ont le module, l'index et l'étape qui remplit le cache, avant le lecteur."""
    for chemin in ('scripts/bilan_derives.py', 'simulateur/etude_marches_derives.py'):
        t = (R / chemin).read_text(encoding='utf-8')
        assert "archive_io.chemins('parts/hist_derives_*', racine)" in t, chemin
    derives = next(f for f in AV.FAMILLES if f['nom'] == 'derives')
    assert derives['workflows_lecteurs'] == ('pages.yml', 'pronostic.yml')
    cables = []
    for wf in derives['workflows_lecteurs']:
        y = (R / '.github' / 'workflows' / wf).read_text(encoding='utf-8')
        if "archive_io.py rapatrier 'parts/hist_derives_*'" not in y:
            cables.append(False)
            continue
        assert 'scripts/archive_io.py' in y and 'archives_coffre.json' in y and 'scripts/r2_io.py' in y, wf
        etape = y.index("archive_io.py rapatrier 'parts/hist_derives_*'")
        lecteur = y.index('name: Construire _site' if wf == 'pages.yml' else 'simulateur/etude_marches_derives.py . --telegram')
        assert etape < lecteur, wf
        cables.append(True)
    assert cables[1], 'pronostic.yml doit remplir le cache avant son étude'
    assert AV.prete(derives, str(R)) == all(cables)
    assert all(AV.prete(f, str(R)) for f in AV.FAMILLES if not f.get('workflows_lecteurs'))


def test_famille_en_attente_tant_qu_un_workflow_lecteur_n_est_pas_pret(tmp_path):
    f = _depot(tmp_path, pret=('pronostic.yml',))
    p = AV.plan(str(tmp_path), 2, JOUR, f)
    assert [x['chemin'] for x in p['partent']] == ['hist_book_2026-W38_2.jsonl.gz', 'lab_livraison323.zip']
    attente = [v for v in p['laisses'] if v['prefixe'] == 'parts/hist_derives_']
    assert len(attente) == 1 and 'en attente' in attente[0]['raison'] and attente[0]['octets'] > 0
    lot = AV.envoyer(p, FauxCoffre(), str(tmp_path), JOUR, lambda *_: None)
    assert 'parts/hist_derives_2026-W30.jsonl.gz' not in lot
    (tmp_path / '.github/workflows/pages.yml').unlink()                     # workflow introuvable : pas prêt non plus
    assert not AV.prete(next(x for x in AV.FAMILLES if x['nom'] == 'derives'), str(tmp_path))


def test_plan(tmp_path):
    f = _depot(tmp_path)
    p = AV.plan(str(tmp_path), 2, JOUR, f)
    assert [x['chemin'] for x in p['partent']] == ['hist_book_2026-W38_2.jsonl.gz', 'lab_livraison323.zip',
                                                  'parts/hist_derives_2026-W30.jsonl.gz']
    assert p['limite'] == '2026-10-15'
    L = {v['prefixe']: v for v in p['laisses']}
    assert L['clv_history/']['octets'] == 30 and L['clv_history/']['octets_vieux'] == 20
    assert L['parts/hist_book_']['octets'] == 50
    # un fichier listé par git mais absent du dossier (extrait partiel) est ignoré
    assert AV.plan(str(tmp_path), 2, JOUR, ['lab_absent.zip'])['partent'] == []
    # git muet : rien ne part
    assert AV.plan(str(tmp_path), 2, JOUR, [])['partent'] == []


# ───────────────────────────── envoi vérifié, puis retrait ─────────────────────────────
def test_envoi_verifie_puis_retrait(tmp_path):
    f = _depot(tmp_path)
    p = AV.plan(str(tmp_path), 2, JOUR, f)
    coffre, journal = FauxCoffre(), []
    lot = AV.envoyer(p, coffre, str(tmp_path), JOUR, journal.append)
    assert sorted(lot) == sorted(x['chemin'] for x in p['partent'])
    e = lot['parts/hist_derives_2026-W30.jsonl.gz']
    octets = (tmp_path / 'parts/hist_derives_2026-W30.jsonl.gz').read_bytes()
    assert e['cle'] == 'prive/archive/parts/hist_derives_2026-W30.jsonl.gz' and coffre.objets[e['cle']] == octets
    assert e['octets'] == len(octets) and e['sha256'] == AIO.sha256(octets) and e['archive_le'] == '2026-12-15'
    assert e['periode'] == '2026-W30' and e['famille'] == 'derives'
    # l'envoi ne retire rien et n'écrit pas d'index
    assert all((tmp_path / c).exists() for c in lot) and not (tmp_path / AIO.INDEX).exists()
    # le journal : des chemins et des tailles, jamais le contenu
    assert all('Mo' in ligne for ligne in journal) and 'vieux' not in ' '.join(journal).replace('vieux mois', '')
    # un fichier a changé entre l'envoi et le retrait : il reste
    (tmp_path / 'lab_livraison323.zip').write_bytes(b'autre contenu')
    gagne = AV.retirer(lot, str(tmp_path), _faux_git_rm, journal.append)
    assert (tmp_path / 'lab_livraison323.zip').exists()
    assert not (tmp_path / 'parts/hist_derives_2026-W30.jsonl.gz').exists()
    assert not (tmp_path / 'hist_book_2026-W38_2.jsonl.gz').exists()
    assert (tmp_path / 'parts/hist_derives_2026-W49.jsonl').exists() and (tmp_path / 'clv_history/clv_history_2026-06.jsonl').exists()
    assert gagne == len(octets) + 40
    idx = json.loads((tmp_path / AIO.INDEX).read_text(encoding='utf-8'))
    assert sorted(idx['fichiers']) == ['hist_book_2026-W38_2.jsonl.gz', 'parts/hist_derives_2026-W30.jsonl.gz']
    assert idx['prefixe'] == 'prive/archive/' and idx['fichiers']['parts/hist_derives_2026-W30.jsonl.gz'] == e
    # relancé (nouvelle tentative de push) : rien de plus, l'index ne bouge pas
    avant = (tmp_path / AIO.INDEX).read_text(encoding='utf-8')
    assert AV.retirer(lot, str(tmp_path), _faux_git_rm, journal.append) == 0
    assert (tmp_path / AIO.INDEX).read_text(encoding='utf-8') == avant


def test_relecture_differente_rien_ne_part(tmp_path):
    f = _depot(tmp_path)
    p = AV.plan(str(tmp_path), 2, JOUR, f)
    journal = []
    lot = AV.envoyer(p, FauxCoffre(abime=True), str(tmp_path), JOUR, journal.append)
    assert lot == {} and sum('relecture du coffre différente' in x for x in journal) == 3
    assert AV.retirer(lot, str(tmp_path), _faux_git_rm) == 0
    assert all((tmp_path / x['chemin']).exists() for x in p['partent']) and not (tmp_path / AIO.INDEX).exists()


def test_le_coffre_n_est_jamais_ecrase(tmp_path):
    f = _depot(tmp_path)
    p = AV.plan(str(tmp_path), 2, JOUR, f)
    coffre = FauxCoffre()
    coffre.objets['prive/archive/lab_livraison323.zip'] = b'un autre paquet du meme nom'
    coffre.objets['prive/archive/hist_book_2026-W38_2.jsonl.gz'] = b'C' * 40          # déjà là, identique
    journal = []
    lot = AV.envoyer(p, coffre, str(tmp_path), JOUR, journal.append)
    assert 'lab_livraison323.zip' not in lot and 'hist_book_2026-W38_2.jsonl.gz' in lot
    assert coffre.objets['prive/archive/lab_livraison323.zip'] == b'un autre paquet du meme nom'
    assert coffre.ecritures == ['prive/archive/parts/hist_derives_2026-W30.jsonl.gz']
    assert any('autre contenu' in x and 'lab_livraison323.zip' in x for x in journal)


def test_coffre_en_panne_rien_ne_part(tmp_path):
    class Panne(FauxCoffre):
        def put(self, k, octets, **_):
            raise ConnectionError('https://adresse-secrete.example')

    f = _depot(tmp_path)
    journal = []
    lot = AV.envoyer(AV.plan(str(tmp_path), 2, JOUR, f), Panne(), str(tmp_path), JOUR, journal.append)
    assert lot == {} and 'adresse-secrete' not in ' '.join(journal) and 'ConnectionError' in journal[0]


def test_essai_ne_touche_a_rien(tmp_path, monkeypatch, capsys):
    f = _depot(tmp_path)
    monkeypatch.setattr(AV, 'suivis', lambda racine='.': f)
    monkeypatch.delenv('GITHUB_STEP_SUMMARY', raising=False)
    avant = sorted((str(p.relative_to(tmp_path)), p.stat().st_size) for p in tmp_path.rglob('*') if p.is_file())
    assert AV.main(['--racine', str(tmp_path), '--mois', '2']) == 0
    s = capsys.readouterr().out
    assert 'ESSAI' in s and 'lab_livraison323.zip' in s and 'clv_history/' in s and 'Partiraient au coffre : 3 fichier(s)' in s
    assert sorted((str(p.relative_to(tmp_path)), p.stat().st_size) for p in tmp_path.rglob('*') if p.is_file()) == avant
    assert AV.main(['--racine', str(tmp_path), '--mois', 'deux']) == 2
    assert AV.main(['--racine', str(tmp_path), '--mois', '0']) == 2          # la période en cours ne part jamais


# ───────────────────────────── le repli des lecteurs ─────────────────────────────
def _archive(tmp_path, chemin, octets, coffre):
    """Inscrit un fichier à l'index du faux dépôt et le range au faux coffre (il n'est plus au dépôt)."""
    idx = AIO.charger_index(str(tmp_path))
    idx['fichiers'][chemin] = {'cle': AIO.cle(chemin), 'octets': len(octets), 'sha256': AIO.sha256(octets)}
    AIO.ecrire_index(idx, str(tmp_path))
    coffre.objets[AIO.cle(chemin)] = octets


def test_chemins_local_puis_coffre(tmp_path, capsys):
    depot, cache = tmp_path / 'depot', tmp_path / 'cache'
    _ecrire(depot, 'parts/hist_derives_2026-W49.jsonl', b'recent\n')
    motif = 'parts/hist_derives_*'
    # sans index : exactement sorted(glob)
    assert AIO.chemins(motif, str(depot), None, str(cache)) == [str(depot / 'parts' / 'hist_derives_2026-W49.jsonl')]
    coffre = FauxCoffre()
    _archive(depot, 'parts/hist_derives_2026-W30.jsonl.gz', b'vieux', coffre)
    _archive(depot, 'parts/hist_derives_2026-W31.jsonl', b'moins vieux', coffre)
    _archive(depot, 'autre/fichier_2026-01.jsonl', b'hors motif', coffre)
    P = AIO.chemins(motif, str(depot), coffre, str(cache))
    assert [pathlib.Path(p).name for p in P] == ['hist_derives_2026-W30.jsonl.gz', 'hist_derives_2026-W31.jsonl',
                                                 'hist_derives_2026-W49.jsonl']
    assert pathlib.Path(P[0]).read_bytes() == b'vieux' and str(cache) in P[0] and str(depot) in P[2]
    # rien n'a été écrit dans le dépôt : le cache est ailleurs
    assert sorted(p.name for p in (depot / 'parts').iterdir()) == ['hist_derives_2026-W49.jsonl']
    # le cache suffit ensuite, sans coffre (étape de construction sans secret)
    assert AIO.chemins(motif, str(depot), None, str(cache)) == P
    # un fichier du cache abîmé n'est jamais lu tel quel : sans coffre il manque (avertissement), avec coffre il est refait
    pathlib.Path(P[0]).write_bytes(b'abime')
    capsys.readouterr()
    assert len(AIO.chemins(motif, str(depot), None, str(cache))) == 2
    assert '::warning::archive : 1 fichier(s) archivé(s) sur 2' in capsys.readouterr().out
    assert AIO.chemins(motif, str(depot), coffre, str(cache)) == P and pathlib.Path(P[0]).read_bytes() == b'vieux'
    # coffre qui rend autre chose que l'index : refusé
    assert len(AIO.chemins(motif, str(depot), FauxCoffre(), str(tmp_path / 'cache2'))) == 1
    # un fichier revenu au dépôt l'emporte sur l'archive
    _ecrire(depot, 'parts/hist_derives_2026-W30.jsonl.gz', b'revenu')
    assert AIO.chemins(motif, str(depot), coffre, str(cache))[0] == str(depot / 'parts' / 'hist_derives_2026-W30.jsonl.gz')


def test_rapatrier_remplit_le_cache(tmp_path):
    depot, cache = tmp_path / 'depot', tmp_path / 'cache'
    depot.mkdir()
    coffre = FauxCoffre()
    _archive(depot, 'parts/hist_derives_2026-W30.jsonl.gz', b'vieux', coffre)
    _archive(depot, 'parts/hist_derives_2026-W31.jsonl', b'perdu', coffre)
    del coffre.objets[AIO.cle('parts/hist_derives_2026-W31.jsonl')]
    assert AIO.rapatrier(['parts/hist_derives_*'], str(depot), coffre, str(cache)) == (1, 1, 5)
    assert (cache / 'parts' / 'hist_derives_2026-W30.jsonl.gz').read_bytes() == b'vieux'
    assert AIO.rapatrier(['parts/hist_derives_*'], str(depot), None, str(cache)) == (1, 1, 5)


def test_index_illisible_se_lit_comme_vide(tmp_path):
    (tmp_path / AIO.INDEX).write_text('{pas du json', encoding='utf-8')
    assert AIO.charger_index(str(tmp_path)) == AIO.index_vide()
    assert AIO.chemins('parts/*', str(tmp_path), None, str(tmp_path / 'c')) == []


def test_les_lecteurs_relisent_une_semaine_archivee(tmp_path, monkeypatch):
    import bilan_derives as BD
    import etude_marches_derives as EMD
    depot, cache = tmp_path / 'depot', tmp_path / 'cache'
    monkeypatch.setenv('ARCHIVE_CACHE', str(cache))
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    ligne = lambda uid: (json.dumps({'uid': uid, 'book': BD.REF, 'marches': {'m': {}}}) + '\n').encode()  # noqa: E731
    _ecrire(depot, 'parts/hist_derives_2026-W49.jsonl', ligne('recent'))
    assert sorted(BD.lire(str(depot))) == ['recent'] and sorted(EMD.charger_derives(str(depot), BD.REF)) == ['recent']
    coffre = FauxCoffre()
    _archive(depot, 'parts/hist_derives_2026-W30.jsonl.gz', gzip.compress(ligne('vieux')), coffre)
    assert AIO.rapatrier(['parts/hist_derives_*'], str(depot), coffre)[0] == 1          # l'étape du workflow
    assert sorted(BD.lire(str(depot))) == ['recent', 'vieux']
    assert sorted(EMD.charger_derives(str(depot), BD.REF)) == ['recent', 'vieux']
    assert EMD.fichiers_derives(str(depot))[0].startswith(str(cache))


# ───────────────────────────── la mesure de taille ─────────────────────────────
def test_dossier_de_travail_hors_git(tmp_path):
    _ecrire(tmp_path, '.git/objects/pack/gros.pack', b'x' * 1000)
    _ecrire(tmp_path, 'parts/a.gz', b'x' * 300)
    _ecrire(tmp_path, 'parts/sous/b.gz', b'x' * 200)
    _ecrire(tmp_path, 'clv_history/c.jsonl', b'x' * 100)
    _ecrire(tmp_path, 'racine.json', b'x' * 7)
    _ecrire(tmp_path, 'simulateur/.git/garde', b'x' * 5)              # seul le .git de la racine est exclu
    total, D = TD.dossier_de_travail(str(tmp_path))
    assert total == 612 and D == {'parts': 500, 'clv_history': 100, '(racine)': 7, 'simulateur': 5}
    L = TD.lignes_top({f'd{i:02d}': i for i in range(30)})
    assert len(L) == 10 and L[0].split()[0] == 'd29' and 'Mo' in L[0]


def test_message_d_alerte_dit_ce_qui_pese():
    assert TD.message_alerte(799, 700) is None
    a = TD.message_alerte(1319, 886)
    assert '1319 Mo' in a and '886 Mo' in a and '433 Mo' in a and 'Archiver les vieux mois au coffre' in a
    b = TD.message_alerte(1319, 300)
    assert 'Archiver les vieux mois' not in b and "l'archivage ne réduit pas" in b


def test_mesure_complete(monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    _ecrire(tmp_path, 'parts/a.gz', b'x' * 2_000_000)
    monkeypatch.setenv('GITHUB_TOKEN', 'jeton')
    monkeypatch.setenv('GITHUB_REPOSITORY', 'a/b')
    arbre = {'tree': [{'type': 'blob', 'path': 'parts/a.gz', 'size': 500_000_000},
                      {'type': 'blob', 'path': 'racine.json', 'size': 1_000_000}]}
    monkeypatch.setattr(TD, 'api', lambda chemin, jeton: arbre if '/git/trees/' in chemin else {'size': 1319 * 1024})
    assert TD.main() == 0
    s = capsys.readouterr().out
    assert 'Dossier de travail de ce run (hors .git) : 2 Mo' in s and 'contenu actuel de la branche : 501 Mo' in s
    assert '::warning::Dépôt à 1319 Mo historique compris' in s and 'jeton' not in s
    monkeypatch.delenv('GITHUB_TOKEN')
    assert TD.main() == 0 and 'Dossier de travail' in capsys.readouterr().out      # sans jeton : la mesure locale reste


# ───────────────────────────── le workflow et le suivi ─────────────────────────────
def test_workflow_manuel():
    y = (R / '.github' / 'workflows' / 'archiver_vieux_mois.yml').read_text(encoding='utf-8')
    nom = re.search(r'^name: (.+)$', y, re.M).group(1)
    assert nom == 'Archiver les vieux mois au coffre' and ':' not in nom
    assert 'workflow_dispatch:' in y and 'schedule:' not in y and 'push:' not in y.split('jobs:')[0]
    entrees = y.split('jobs:')[0]
    assert re.search(r"mois:\n\s+description: .+\n\s+default: '2'", entrees)
    assert re.search(r"essai:\n\s+description: .+\n\s+type: boolean\n\s+default: true", entrees)
    essai, envoi, retrait = (y.index(t) for t in ('archiver_vieux_mois.py --mois "$MOIS"\n', '--reel --lot', '--retirer'))
    assert essai < envoi < retrait
    assert y.count('if: ${{ inputs.essai == false }}') == 2
    # les secrets ne sont donnés qu'à l'étape d'envoi ; jamais de valeur en clair
    assert y.count('secrets.R2_SECRET_ACCESS_KEY') == 1 and '${{ inputs.mois }}' not in y.split('jobs:')[1]
    for interdit in ('--force', 'push -f', 'filter-repo', 'filter-branch', '+HEAD', 'git add -A'):
        assert interdit not in y, interdit
    for voulu in ('git fetch -q origin main', 'git reset -q --hard origin/main', 'git push origin HEAD:main',
                  'for i in 1 2 3 4 5 6', 'git add -- archives_coffre.json', 'contents: write'):
        assert voulu in y, voulu


def test_scripts_sans_secret_ni_reecriture():
    for chemin in ('scripts/archive_io.py', 'scripts/archiver_vieux_mois.py'):
        t = (R / chemin).read_text(encoding='utf-8')
        assert 'os.environ.get(\'R2' not in t and 'filter-repo' not in t and "'push'" not in t, chemin
    t = (R / 'scripts' / 'archiver_vieux_mois.py').read_text(encoding='utf-8')
    assert "'rm', '-q', '--'" in t and '--cached' not in t


def test_journal_et_tableau():
    assert (R / 'algo' / 'tableau_journal.json').read_text(encoding='utf-8').strip() == '{}'
    brut = (R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8')
    d = json.loads(brut)
    assert json.dumps(d, indent=1, ensure_ascii=False) == brut.rstrip('\n')
    e = [x for x in d['changements'] if x.get('paquet') == '1014']
    assert len(e) == 1 and e[0]['date'] == '2026-12-15' and e[0]['statut'] == 'collecte'
    for mot in ('cote', 'marché', 'marche', 'pinnacle', 'value', 'clôture', 'closing', 'oddspapi'):
        assert mot not in e[0]['quoi'].lower(), mot
