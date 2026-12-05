"""Paquet 715 — marges des books semaine par semaine (privé)."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import marges_books as MB  # noqa: E402


def _r(uid, book, h, a, t='ATP Paris', jour='2026-11-03'):
    return {'uid': uid, 'book': book, 'commence_time': jour + 'T18:00:00Z', 'tournament': t,
            'home_curve': [[jour + 'T08:00:00', h[0]], [jour + 'T17:00:00', h[1]], [jour + 'T19:00:00', 9.9]],
            'away_curve': [[jour + 'T08:00:00', a[0]], [jour + 'T17:00:00', a[1]], [jour + 'T19:00:00', 1.01]]}


def test_marge_ouverture_cloture_avant_le_debut():
    o, c = MB.marges(_r('u', 'winamax.fr', (1.8, 1.9), (1.9, 1.8)))
    assert abs(o - (1 / 1.8 + 1 / 1.9 - 1)) < 1e-9 and abs(c - (1 / 1.9 + 1 / 1.8 - 1)) < 1e-9


def test_semaines_et_message(tmp_path):
    (tmp_path / 'parts').mkdir()
    L = [_r(f'u{i}', 'winamax.fr', (1.8, 1.8), (1.9, 1.9)) for i in range(25)]
    L += [_r(f'u{i}', 'pinnacle', (1.95, 1.95), (1.95, 1.95)) for i in range(25)]
    L += [_r('u0', 'winamax.fr', (5, 5), (5, 5))]                              # doublon : ignoré
    (tmp_path / 'parts' / 'hist_book_2026-W45.jsonl').write_text('\n'.join(json.dumps(x) for x in L))
    doc = MB.calculer(str(tmp_path))
    w = [x for x in doc['lignes'] if x['book'] == 'winamax.fr'][0]
    assert w['semaine'] == '2026-S45' and w['n'] == 25 and w['circuit'] == 'ATP' and 7 < w['cloture_moy'] < 9
    t = MB.message(doc)
    assert 'winamax.fr · ATP' in t and 'pinnacle · ATP' in t and 'privé' in t


def test_workflow_prive():
    w = open(os.path.join(R, '.github', 'workflows', 'marges_books.yml'), encoding='utf-8').read()
    assert 'contents: read' in w and '--telegram' in w and 'git push' not in w and 'restore_curves.py' in w
    s = open(os.path.join(R, 'simulateur', 'marges_books.py'), encoding='utf-8').read()
    assert 'journal_public' in s
