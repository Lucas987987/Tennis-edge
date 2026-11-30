"""580 (Lucas : « fais le 1 ») : contrôle des joueurs rangés sous deux noms. Contrôle seulement : rien n'est fusionné."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import controle_doublons_noms as C  # noqa: E402


def test_prenoms_compatibles():
    for a, b in (('zach', 'zachary'), ('matt', 'matthew'), ('b', 'benjamin'), ('daria', 'darya'), ('aleksandr', 'alexander')):
        assert C.prenom_compatible(a, b) and C.prenom_compatible(b, a), (a, b)
    for a, b in (('za', 'zachary'), ('ana', 'ioana'), ('peter', 'pablo'), ('', 'x')):
        assert not C.prenom_compatible(a, b), (a, b)


def test_meme_identifiant_deux_classements():
    J = {'viialazach': {'nom': 'Zach Viiala', 'matchs': 30}}
    cle = lambda n: ''.join(sorted(n.lower().split()))                                   # noqa: E731
    out = C.preuve_a({7: {'Zach Viiala': 3, 'Zachary Viiala': 1}, 8: {'Solo Nom': 2}}, cle, J)
    assert len(out) == 1 and out[0]['noms'][0] == {'nom': 'Zach Viiala', 'cle': 'viialazach', 'matchs': 30}


def test_nom_du_site_un_seul_candidat():
    J = {'viialazach': {'nom': 'Zach Viiala', 'matchs': 30}, 'viialazoe': {'nom': 'Zoe Viiala', 'matchs': 12}}
    cle = lambda n: ''.join(sorted(n.lower().split()))                                   # noqa: E731
    out = C.preuve_b({'Zachary Viiala': 3}, cle, J)
    assert [(x['nom_site'], x['candidat']) for x in out] == [('Zachary Viiala', 'Zach Viiala')]
    J['viialazachari'] = {'nom': 'Zachari Viiala', 'matchs': 40}                               # deux candidats : rien
    assert C.preuve_b({'Zachary Viiala': 3}, cle, J) == []


def test_dans_le_classement_et_rien_n_est_fusionne():
    J = {'a': {'nom': 'Darya Khomutsianskaya', 'matchs': 43}, 'b': {'nom': 'Daria Khomutsianskaya', 'matchs': 176},
         'c': {'nom': 'Ana Bogdan', 'matchs': 400}, 'd': {'nom': 'Ioana Bogdan', 'matchs': 5}}
    out = C.preuve_c(J)
    assert out == [{'garde': 'Daria Khomutsianskaya', 'matchs_garde': 176, 'autre': 'Darya Khomutsianskaya', 'matchs_autre': 43}]
    s = open(os.path.join(R, 'scripts', 'controle_doublons_noms.py'), encoding='utf-8').read()
    assert 'elo_etat.json' in s and "open(os.path.join(racine, 'simulateur', 'elo_etat.json'), 'w'" not in s
    assert 'historique' + '/feuilles' not in s
