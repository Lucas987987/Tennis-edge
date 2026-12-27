# -*- coding: utf-8 -*-
"""1130 (27/12/2026, Lucas : « Oui ») : trois pistes suivies sur les nouveaux matchs seulement ; l'onglet Tennis reste."""
import os
import sys

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
import etude_tennis_face_cloture as TF  # noqa: E402
import preuve_apres_coup as PA  # noqa: E402


def lignes(n, gagnes, jour='2027-01-05', cotes=(1.25, 4.0)):
    return [TF.ligne('figes', jour, 'CH', 0.75, i < gagnes, cotes) for i in range(n)]


def test_les_anciens_matchs_ne_comptent_pas():
    x = PA.nouveaux(lignes(300, 300, '2026-12-26') + lignes(10, 8, '2026-12-27'))
    assert x['matchs'] == 10 and x['pistes']['Cote 1,20-1,30']['n'] == 10


def test_verdicts():
    v = lambda n, g: PA.nouveaux(lignes(n, g))['pistes']['Cote 1,20-1,30']['verdict']
    assert v(199, 199) == 'trop tôt' and v(200, 190) == 'tient' and v(200, 160) == 'ne tient pas'


def test_trois_pistes_et_messages():
    d = PA.calculer({'figes': lignes(40, 33), 'rejeu': lignes(500, 500)})
    assert list(d['nouveaux']['pistes']) == ['Cote 1,20-1,30', 'Cote 1,90-2,00', 'Radar à 3'] and d['nouveaux']['matchs'] == 40
    m = PA.message_nouveaux(d)
    assert '40 / 200' in m and '0 / 200' in m and 'Rien ne va sur le site' in m
    assert '0 / 200' in PA.message_nouveaux(PA.calculer({}))


def test_envoye_en_premier():
    assert 'for f in nouveaux resume cotes; do' in open(os.path.join(R, '.github', 'workflows', 'preuve_apres_coup.yml'), encoding='utf-8').read()


def test_onglet_tennis_toujours_la():
    h = open(os.path.join(R, 'algo', 'ticket.html'), encoding='utf-8').read()
    assert "['foot','tennis','basket'].map(" in h and 'Date.UTC(2027,0,1)' in h
    assert 'Le tennis reprend le 1er janvier.' in h and 'Tennis is back on 1 January.' in h
