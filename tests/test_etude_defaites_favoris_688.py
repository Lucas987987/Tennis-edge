# -*- coding: utf-8 -*-
"""Paquet 688 — pourquoi nos favoris ont perdu, circuit par circuit, sur tous les pronostics publiés (règle écrite avant)."""
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'simulateur'))
import etude_defaites_favoris as E  # noqa: E402


def _m(i, c, p, gagne_home, interrompu=False):
    return {'uid': f'u{i}', 'circuit': c, 'debut': '2026-11-20T10:00', 'home': f'H{i}', 'away': f'A{i}', 'p_affiche': p,
            'p_simulation': 0.4 if i % 3 == 0 else p, 'matchs_joues': [50, 50], 'fiabilite': {},
            'reel': {'gagnant': 'home' if gagne_home else 'away', 'score': '7-6 6-4' if gagne_home else '6-7 4-6',
                     **({'interrompu': 'abandon'} if interrompu else {})}}


def test_circuits_separes_regle_et_seuils():
    M = [_m(i, 'CH', 0.7, i % 10 < 6) for i in range(400)] + [_m(1000 + i, 'ATP', 0.6, True) for i in range(50)] + [_m(2000, 'CH', 0.7, True, True)]
    out = E.etudier({'matchs': M})
    assert set(out) == {'CH', 'ATP'} and out['CH']['favoris'] == 400 and out['CH']['interrompus'] == 1
    rep = out['CH']['reperes']['simulation_contre']               # 134 favoris : sous 300, rien n'est dit
    assert rep['n'] == 134 and rep['verdict'] == 'trop tôt'
    assert out['ATP']['reperes']['annonce_serre']['verdict'] == 'trop tôt'
    t, pistes = E.texte(out)
    assert 'Verdict' in t and isinstance(pistes, list)
    sig = out['CH']['signature']
    assert sig['tie_breaks']['defaites_pct'] == 100.0                # chaque défaite : tie-break perdu par le favori
    assert E.N_REPERE == 300 and E.ECART_REPERE == 3.0 and E.N_TRANCHE == 100


def test_piste_seulement_au_dela_des_seuils():
    M = [_m(i, 'WTA', 0.58, i % 10 < 3) for i in range(400)]        # annonce serrée : 58 % annoncé, 30 % gagné
    rep = E.etudier({'matchs': M})['WTA']['reperes']['annonce_serre']
    assert rep['n'] == 400 and rep['verdict'] == 'piste' and rep['ecart_pts'] < -20


def test_aucune_cote_ni_nom_dans_le_rapport():
    s = (R / 'simulateur' / 'etude_defaites_favoris.py').read_text(encoding='utf-8')
    assert 'pin_cotes' not in s and 'Pinnacle' not in s and 'marché' not in s
