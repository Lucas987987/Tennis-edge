"""Paquet 588 — un match du défi déclaré forfait (Molchanov – Juszczak, 29/11) est annulé au lieu de rester en attente."""
import datetime as dt
import gzip
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import vitrine as V  # noqa: E402


def _feuille(tmp, jour, h, a, texte, v):
    os.makedirs(os.path.join(tmp, 'feuilles'), exist_ok=True)
    with gzip.open(os.path.join(tmp, 'feuilles', f'{jour}.jsonl.gz'), 'at', encoding='utf-8') as f:
        f.write(json.dumps({'id': hash(h) % 10**6, 'jour': jour, 'home': {'nom': h}, 'away': {'nom': a}, 'vainqueur': v,
                            'statut': {'texte': texte}}) + '\n')


def test_forfait_annule_et_match_joue_laisse(tmp_path):
    t = str(tmp_path)
    _feuille(t, '2026-11-29', 'Denys Molchanov', 'Pawel Juszczak', 'Walkover', 1)
    _feuille(t, '2026-11-29', 'Patrik Homola', 'Stepan Baum', 'Ended', 2)
    passes = {'a': {'jour': '2026-11-29', 'home': 'Denys Molchanov', 'away': 'Pawel Juszczak', 'debut': '2026-11-29T09:30'},
              'b': {'jour': '2026-11-29', 'home': 'Patrik Homola', 'away': 'Stepan Baum', 'debut': '2026-11-29T12:00'},
              'c': {'jour': '2026-11-29', 'home': 'X Y', 'away': 'Z W', 'debut': '2026-11-29T12:00', 'gagnant': 'home'}}
    assert V.forfaits_du_defi(passes, t, dt.datetime(2026, 11, 30, tzinfo=dt.timezone.utc)) == 1
    assert passes['a']['annule'] and passes['a']['raison'] == 'forfait'
    assert 'annule' not in passes['b'] and 'annule' not in passes['c']


def test_branche_dans_le_choix_du_defi():
    src = open(os.path.join(ICI, '..', 'simulateur', 'vitrine.py'), encoding='utf-8').read()
    assert "choisir_defi(matchs, etat, maintenant, mdj, ancien_doc.get('defi'), resultats, racine, offert2)" in src   # 642 : + second offert
