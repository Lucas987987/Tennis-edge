"""855 : la vidéo du tableau simulé (simulateur/video_tableau.py, video_tableau.html, video_tableau.yml).

Règle : rien n'est recalculé (tout vient du fichier complet du tableau) ; les seuls chiffres montrés sont ceux de la
version publique (top 3 des chances de titre) ; pas de vidéo tant que le circuit n'est pas calculé ; la démo est
marquée DÉMO ; aucun mot interdit ; la place de chaque joueur dans le tableau est gardée (tableau_tournoi.py)."""
import os
import re
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'simulateur'))
import video_tableau as VT  # noqa: E402

SCENE = open(os.path.join(RACINE, 'simulateur', 'video_tableau.html'), encoding='utf-8').read()
WF = open(os.path.join(RACINE, '.github', 'workflows', 'video_tableau.yml'), encoding='utf-8').read()


def test_chemin_probable_et_chiffres_publics():
    doc = VT.doc_demo('ATP')
    S = VT.scenario(doc, 'ATP', 'fr', demo=True)
    Q, D, F, V = S['tours']
    assert [len(x) for x in S['tours']] == [8, 4, 2, 1]
    assert S['favori']['n'] == V[0]['n'] == 'Joueur 1' and S['top'][0]['n'] == 'Joueur 1'
    assert {x['n'] for x in D} <= {x['n'] for x in Q} and {x['n'] for x in F} <= {x['n'] for x in D}
    J = doc['circuits']['ATP']['joueurs']
    huit = 128 // 8
    for k, q in enumerate(Q):                                     # le plus probable de chaque huitième
        S8 = [j for j in J if j['i'] // huit == k]
        assert q['n'] == max(S8, key=lambda j: j['p'][3])['n']
    # aucun % de tour n'est dans le scénario : seulement les chances de titre du top 3 et du favori (publiques)
    assert all(set(x) <= {'n', 't'} for t in S['tours'] for x in t)
    assert [set(x) for x in S['top']] == [{'n', 't', 'titre'}] * 3
    assert S['demo'] and 'DÉMO' in S['txt']['demo'] and 'S.demo' in SCENE
    assert 24 <= S['duree'] <= 30
    for t in VT.textes(S) + VT.textes(VT.scenario(doc, 'ATP', 'en')):
        assert not VT.VB.MOTS_INTERDITS.search(t), t


def test_pas_de_video_sans_tableau_calcule():
    doc = VT.doc_demo('WTA')
    doc['circuits']['WTA']['statut'] = 'incomplet'
    assert VT.scenario(doc, 'WTA') is None
    assert VT.scenario({'circuits': {}}, 'ATP') is None


def test_place_dans_le_tableau_et_scene():
    src = open(os.path.join(RACINE, 'simulateur', 'tableau_tournoi.py'), encoding='utf-8').read()
    assert "'e': _elimine(i, gag), 'i': i}" in src
    assert 'window.charger' in SCENE and 'window.image' in SCENE and 'Math.random' not in SCENE
    assert not re.search(r'https?://', re.sub(r'<!--.*?-->', '', SCENE, flags=re.S))
    assert 'const TEMPS = [0.9, 1.45, 2.0, 2.55, 3.6, 4.4, 5.6];' in SCENE and VT.temps_tableau() == [0.9, 1.45, 2.0, 2.55, 3.6, 4.4, 5.6]


def test_bande_son():
    S = VT.scenario(VT.doc_demo('ATP'), 'ATP', 'fr', demo=True)
    a = VT.bande_son(S)
    assert a.shape[1] == 2 and float(abs(a).max()) <= 0.951


def test_workflow():
    nom = re.search(r'^name:\s*(.+)$', WF, re.M).group(1)
    assert ': ' not in nom and 'workflow_dispatch' in WF and 'schedule' not in WF and 'upload-artifact' not in WF
    for f in ('/simulateur/video_tableau.py', '/simulateur/video_tableau.html', '/simulateur/tableau_tournoi.py', '/basket/video_basket.py', '/algo/polices/'):
        assert f in WF
    assert 'api.telegram.org' in WF and '--demo' in WF and '--coffre' in WF
