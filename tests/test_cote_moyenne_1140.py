# -*- coding: utf-8 -*-
"""1140 (27/12/2026, Lucas : « Donne-les-moi ou envoie-les sur le Telegram privé ») : la cote moyenne à 70 % ou plus."""
import os
import sys

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
import cote_moyenne_algo as C  # noqa: E402


def serie(n, ok, cote, p=.75):
    return [{'p': p, 'c': cote, 'g': i < ok} for i in range(n)]


def test_mesure_et_seuil():
    x = C.mesure(serie(200, 150, 1.30) + serie(50, 50, 9.0, p=.69) + serie(200, 170, 1.20, p=.70))
    assert x['n'] == 400 and x['ok'] == 320 and round(x['cote'], 3) == 1.25 and round(x['rendu'], 2) == 99.75
    assert C.mesure([]) == {'n': 0}


def test_messages():
    M = {'tennis': C.mesure(serie(300, 240, 1.25)), 'foot': None, 'basket': C.mesure(serie(20, 15, 1.4))}
    t = C.message(M)
    assert 'cote moyenne <b>1,25</b>, réussite 80 % (240 sur 300)' in t and '100,0 € rendus' in t and 'lecture impossible' in t and 'trop peu de matchs' in t
    r = C.reponse(M)
    assert 'cote moyenne 1,25, 80 % de réussite (240 sur 300)' in r and 'Foot' not in r and 'pas encore assez' in r and '€' not in r and '<' not in r
    assert C.reponse({'tennis': None, 'foot': None, 'basket': None}) == ''


def test_tennis_favori_et_cote(monkeypatch):
    l = [C.TF.ligne('figes', '2026-12-01', 'ATP', .2, 0, (4.0, 1.25)), C.TF.ligne('figes', '2026-12-01', 'ATP', .8, 0, (1.3, 3.6))]
    monkeypatch.setattr(C.TF, 'charger_echantillons', lambda r: ({'figes': l}, {}))
    x = C.lire_tennis('.')
    assert [(round(a['p'], 2), round(a['c'], 1), a['g']) for a in x] == [(.8, 1.2, True), (.8, 1.3, False)] or [round(a['c'], 2) for a in x] == [1.25, 1.3]


def test_un_sport_illisible_n_arrete_rien(monkeypatch, tmp_path, capsys):
    def casse(*_):
        raise ValueError('x')
    monkeypatch.setattr(C, 'lire_tennis', lambda r: serie(300, 240, 1.25))
    monkeypatch.setattr(C, 'lire_foot', casse)
    monkeypatch.setattr(C, 'lire_basket', lambda: [])
    assert C.main(['--sortie', str(tmp_path)]) == 0
    s = capsys.readouterr().out
    assert '1,25' not in s and '1.25' not in s and '300 matchs' in s          # journal public : jamais une cote
    assert '1,25' in (tmp_path / 'reponse.txt').read_text(encoding='utf-8')


def test_workflow_prive():
    w = open(os.path.join(R, '.github', 'workflows', 'cote_moyenne_algo.yml'), encoding='utf-8').read()
    assert 'scripts/discret.py --pouls 5 -- python scripts/cote_moyenne_algo.py' in w and 'git push' not in w and 'TELEGRAM_PUBLIC' not in w and '/foot/' in w
    assert 'scripts/cote_moyenne_algo.py' in open(os.path.join(R, 'scripts', 'discret_scripts.txt'), encoding='utf-8').read().split()
