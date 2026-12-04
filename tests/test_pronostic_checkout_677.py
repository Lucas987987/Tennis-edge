"""677 : le workflow hebdomadaire doit récupérer scripts/performance_joueurs.py (importé par simulateur/note_par_match.py)
— son absence a fait échouer l'étape « note par match » le 03/12/2026."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_performance_joueurs_recupere():
    w = open(os.path.join(R, '.github', 'workflows', 'pronostic.yml'), encoding='utf-8').read()
    s = open(os.path.join(R, 'simulateur', 'note_par_match.py'), encoding='utf-8').read()
    assert 'import performance_joueurs' in s
    assert '/scripts/performance_joueurs.py' in w.split('sparse-checkout: |')[1].split('\n\n')[0]
    assert os.path.exists(os.path.join(R, 'scripts', 'performance_joueurs.py'))
