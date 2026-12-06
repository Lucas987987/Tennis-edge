"""733 : le journal du lundi dit si la liste fixe et les arbres propres de chaque circuit sont en place."""
import os
R = os.path.join(os.path.dirname(__file__), '..')


def test_ligne_journal():
    s = open(os.path.join(R, 'simulateur/facteurs.py'), encoding='utf-8').read()
    i = s.index('# 733')
    assert "liste fixe (724) · arbres propres" in s[i:i + 600]
    assert "arbres_propres_note" in s[i:i + 600]
