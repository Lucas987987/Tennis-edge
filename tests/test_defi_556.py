"""556 : Arena « Défie l'algo » — les 5 matchs du jour par une règle neutre (somme des Elo ; ni ITF ni match offert ;
pas encore commencés), gardés toute la journée et complétés sans jamais en retirer ; aucun % avant le jugement ; le
choix de l'algo et le vainqueur seulement une fois le match jugé ; abandons notés « annulé »."""
import datetime as dt
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import vitrine as V  # noqa: E402

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 11, 29, 8, 0, tzinfo=UTC)          # 9 h à Paris


def m(uid, h, a, heure, circuit='ATP', p=0.6):
    return {'uid': uid, 'home': h, 'away': a, 'tournoi': 'T', 'circuit': circuit, 'debut': f'2026-11-29T{heure}',
            'cles': [h, a], 'simulation': {'p_home': p}}


ETAT = {'joueurs': {f'J{i}': {'elo': 1500 + 10 * i} for i in range(30)}}


def test_choix_neutre_et_garde():
    M = [m('a', 'J20', 'J21', '12:00'), m('b', 'J1', 'J2', '13:00'), m('c', 'J28', 'J29', '07:00'),   # c : commencé
         m('d', 'J25', 'J26', '14:00'), m('e', 'J10', 'J11', '15:00', 'CH'), m('f', 'J22', 'J23', '16:00', 'ITF'),
         m('g', 'J27', 'J24', '17:00')]
    d = V.choisir_defi(M, ETAT, T0, {'uid': 'g'}, None, {})
    assert [x['uid'] for x in d['matchs']] == ['d', 'a', 'e', 'b']          # ni commencé, ni ITF, ni le match offert
    assert all('p_home' not in x and 'simulation' not in x for x in d['matchs'])
    assert d['jour'] == '2026-11-29' and set(d['passes']) == {'a', 'b', 'd', 'e'}
    # plus tard : un nouveau match très fort complète (5e place), aucun n'est retiré
    M2 = M + [m('h', 'J29', 'J28', '18:00'), m('i', 'J27', 'J29', '19:00')]
    d2 = V.choisir_defi(M2, ETAT, T0 + dt.timedelta(hours=2), {'uid': 'g'}, d, {})
    assert [x['uid'] for x in d2['matchs']] == ['d', 'a', 'e', 'b', 'h']
    # le lendemain : un nouveau défi, l'ancien reste dans les passes
    d3 = V.choisir_defi([], ETAT, T0 + dt.timedelta(days=1), None, d2, {})
    assert d3['matchs'] == [] and 'a' in d3['passes'] and d3['jour'] == '2026-11-30'


def test_jugement_apres_le_match():
    M = [m('a', 'J20', 'J21', '12:00'), m('b', 'J1', 'J2', '13:00')]
    d = V.choisir_defi(M, ETAT, T0, None, None, {})
    res = {'matchs': [
        {'uid': 'a', 'reel': {'gagnant': 'away', 'score': '4-6 4-6'}, 'dernier': {'simulation': {'p_home': 0.62, 'vainqueur_juste': False}}},
        {'uid': 'b', 'reel': {'interrompu': True}, 'dernier': {'simulation': {'p_home': 0.4, 'vainqueur_juste': True}}}]}
    d2 = V.choisir_defi(M, ETAT, T0 + dt.timedelta(hours=6), None, d, res)
    a = d2['passes']['a']
    assert (a['gagnant'], a['algo'], a['p_home'], a['score']) == ('away', 'home', 0.62, '4-6 4-6')
    assert d2['passes']['b'].get('annule') is True and 'algo' not in d2['passes']['b']
    # rien de vieux de plus de DEFI_JOURS jours
    d3 = V.choisir_defi([], ETAT, T0 + dt.timedelta(days=V.DEFI_JOURS + 2), None, d2, {})
    assert d3['passes'] == {}


def test_libre_garde_le_defi_sans_pourcentage():
    import importlib
    sys.path.insert(0, os.path.join(R, 'scripts'))
    SL = importlib.import_module('site_leger')
    d = V.choisir_defi([m('a', 'J20', 'J21', '12:00')], ETAT, T0, None, None, {})
    site = {'matchs': [], 'defi': d, 'match_du_jour': None}
    assert SL.libre(site, T0)['defi'] == d
