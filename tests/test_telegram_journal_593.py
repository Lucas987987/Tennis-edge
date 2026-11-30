"""Paquet 593 — les journaux d'Actions sont publics : la réponse de Telegram (nom du bot, prénom, identifiant) n'y est
jamais recopiée ; seul « envoyé » ou le code HTTP s'affiche."""
import glob
import os
import re

ICI = os.path.dirname(os.path.abspath(__file__))


def test_aucun_workflow_n_affiche_la_reponse_de_telegram():
    for p in glob.glob(os.path.join(ICI, '..', '.github', 'workflows', '*.yml')):
        s = open(p, encoding='utf-8').read()
        if 'api.telegram.org' not in s:
            continue
        assert not re.search(r'print\([^)\n]*urlopen\([^\n]*\.read\(\)', s), os.path.basename(p)
        for bloc in re.findall(r'curl[^\n]*(?:\\\n[^\n]*)*api\.telegram\.org[^\n]*', s):
            assert '-o /dev/null' in bloc, (os.path.basename(p), bloc[:80])
