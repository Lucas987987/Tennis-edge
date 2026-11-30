"""Paquet 582 — fusions validées par Lucas (contrôle des doublons du paquet 580) et identifiants UTR."""
import gzip
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))

import elo as E  # noqa: E402
import identites as ID  # noqa: E402


def test_les_six_paires_validees():
    lid, det = ID.liens_valides()
    attendu = {('B. Perez Mora', 'Benjamin Perez Mora'), ('A. Martinez Sanz', 'Alex Martinez Sanz'),
               ('Matias Olivero Vidal', 'Matias Olivero'), ('Joao Cunha Cunha', 'João Cunha'),
               ('William Mroz Mroz', 'William Mroz'), ('Jialin Hu', 'Jia Hu')}
    assert attendu <= set(ID.VALIDES) and len(lid) == len(ID.VALIDES)        # 583 : d'autres paires validées depuis
    assert lid[E.cle('Joao Cunha Cunha')] == E.cle('João Cunha')
    assert all(d['source'] == 'valide_par_lucas' for d in det)


def _ecrire(p, lignes):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        f.write(''.join(json.dumps(l) + '\n' for l in lignes))


def test_identifiant_lu_aussi_dans_les_resultats_utr(tmp_path):
    _ecrire(str(tmp_path / 'resultats_itf' / '2026-11-01.jsonl.gz'),
            [{'home': {'id': 405114, 'nom': 'A. Martinez Sanz'}, 'away': {'id': 1, 'nom': 'X Y'}}] * 3)
    _ecrire(str(tmp_path / 'resultats_utr' / '2026-11-02.jsonl.gz'),
            [{'home': {'id': 405114, 'nom': 'Alex Martinez Sanz'}, 'away': {'id': 2, 'nom': 'Z W'}}])
    lid, _ = ID.liens_identifiant(str(tmp_path))
    assert lid == {E.cle('Alex Martinez Sanz'): E.cle('A. Martinez Sanz')}


def test_paire_validee_l_emporte_sans_boucle(tmp_path, monkeypatch):
    """L'identifiant relierait « Benjamin » vers « B. » ; la paire validée garde « Benjamin » : aucun lien à rebours."""
    monkeypatch.setattr(ID, 'fiches_sackmann', lambda F, d: F.voir('Benjamin Perez Mora', 'ESP'))
    monkeypatch.setattr(ID, 'fiches_feuilles', lambda F, r: None)
    monkeypatch.setattr(ID, 'liens_identifiant', lambda r: ({E.cle('Benjamin Perez Mora'): E.cle('B. Perez Mora')},
                                                           [{'alias': 'Benjamin Perez Mora', 'garde': 'B. Perez Mora'}]))
    alias, det = ID.appliquer({}, 'x', str(tmp_path))
    assert alias[E.cle('B. Perez Mora')] == E.cle('Benjamin Perez Mora')
    assert E.cle('Benjamin Perez Mora') not in alias
    assert alias[E.cle('William Mroz Mroz')] == E.cle('William Mroz')


def test_controle_ne_lit_plus_le_detail_a_rebours():
    import controle_doublons_noms as C
    etat = {'alias': {E.cle('Aunchisa Chanta'): E.cle('Anchisa Chanta')},
            'identites': [{'alias': 'Anchisa Chanta', 'garde': 'Aunchisa Chanta'}]}
    cle_c = C.resolveur(etat)
    assert cle_c('Aunchisa Chanta') == cle_c('Anchisa Chanta') == E.cle('Anchisa Chanta')
