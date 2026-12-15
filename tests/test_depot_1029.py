"""1029 (Lucas, 15/12/2026 : « le dépôt est trop gros ») — 1) pages.yml relit au coffre les relevés « dérivés » archivés
(le paquet 1014 les laissait en attente) ; 2) « Appliquer un paquet » retire les anciens zips de livraison ; 3) le
fichier des résultats n'est réécrit que s'il change, avec un match par ligne."""
import json
import os
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'simulateur'))


def test_pages_rapatrie_les_derives():
    y = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert "archive_io.py rapatrier 'parts/hist_derives_*'" in y and 'archives_coffre.json' in y and 'scripts/archive_io.py' in y
    assert y.index("archive_io.py rapatrier 'parts/hist_derives_*'") < y.index('- name: Construire _site')


def test_archivage_n_attend_plus_les_lecteurs():
    sys.path.insert(0, str(R / 'scripts'))
    import archiver_vieux_mois as A
    src = (R / 'scripts' / 'archiver_vieux_mois.py').read_text(encoding='utf-8')
    assert "archive_io.py rapatrier" in src
    for w in ('pages.yml', 'pronostic.yml'):
        y = (R / '.github' / 'workflows' / w).read_text(encoding='utf-8')
        assert "archive_io.py rapatrier 'parts/hist_derives_*'" in y and 'archives_coffre.json' in y, w
    assert A is not None


def test_anciens_zips_retires():
    y = (R / '.github' / 'workflows' / 'appliquer_paquet.yml').read_text(encoding='utf-8')
    assert 'for v in lab_livraison*.zip; do' in y and '[ "$n" -lt "$plus_haut" ]' in y and 'git rm -q "$v"' in y


def test_resultats_ecrits_seulement_s_ils_changent(tmp_path):
    import pronostics_du_jour as P
    ch = str(tmp_path / 'res.json')
    R1 = [{'uid': 'a', 'p': 0.6}, {'uid': 'b', 'p': 0.4}]
    assert P.ecrire_resultats(ch, '2026-12-15T10:00:00Z', R1, [], {}) is True
    txt = open(ch, encoding='utf-8').read()
    d = json.loads(txt)
    assert d['matchs'] == R1 and d['n'] == 2 and d['genere_le'] == '2026-12-15T10:00:00Z' and 'biais' in d
    assert txt.count('\n') >= 3                                      # un match par ligne
    # même contenu : rien n'est réécrit, l'heure reste celle du dernier vrai changement
    assert P.ecrire_resultats(ch, '2026-12-15T12:00:00Z', R1, [], d) is False
    assert json.loads(open(ch, encoding='utf-8').read())['genere_le'] == '2026-12-15T10:00:00Z'
    # un match de plus : réécrit
    R2 = R1 + [{'uid': 'c', 'p': 0.7}]
    assert P.ecrire_resultats(ch, '2026-12-15T13:00:00Z', R2, [], d) is True
    assert json.loads(open(ch, encoding='utf-8').read())['n'] == 3
    assert not os.path.exists(ch + '.tmp')
