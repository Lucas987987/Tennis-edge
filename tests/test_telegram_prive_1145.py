# -*- coding: utf-8 -*-
"""1145 (28/12/2026, Lucas : « trop de messages arrivent sur le Telegram public (le vestiaire de l'algo) ; au pire il faut les
envoyer sur le privé et je fais le tri ») : tout ce qui part des workflows va au canal PRIVÉ du site (TELEGRAM_SITE_CHAT_ID),
TELEGRAM_CHAT_ID n'est plus qu'un repli ; le worker reçoit le même canal au déploiement ; les vidéos du vestiaire aussi."""
import glob
import importlib.util
import os
import re

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_aucun_workflow_n_ecrit_directement_au_canal_public():
    for f in glob.glob(os.path.join(RACINE, '.github', 'workflows', '*.yml')):
        with open(f, encoding='utf-8') as h:
            y = h.read()
        assert not re.search(r'\$\{\{\s*secrets\.TELEGRAM_CHAT_ID\s*\}\}', y), os.path.basename(f)
        for m in re.finditer(r'secrets\.TELEGRAM_CHAT_ID', y):
            assert y[max(0, m.start() - 40):m.start()].rstrip().endswith('secrets.TELEGRAM_SITE_CHAT_ID ||'), os.path.basename(f)


def test_le_worker_recoit_le_canal_prive():
    with open(os.path.join(RACINE, '.github', 'workflows', 'deploy_algo.yml'), encoding='utf-8') as h:
        assert 'TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_SITE_CHAT_ID || secrets.TELEGRAM_CHAT_ID }}' in h.read()


def test_les_videos_du_vestiaire_partent_au_prive(monkeypatch):
    import sys
    sys.path[:0] = [os.path.join(RACINE, 'scripts'), os.path.join(RACINE, 'basket')]
    spec = importlib.util.spec_from_file_location('vestiaire_1145', os.path.join(RACINE, 'scripts', 'vestiaire.py'))
    V = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(V)
    vus = []
    monkeypatch.setattr(V, '_telegram', lambda m, champs, f=None: vus.append(champs['chat_id']) or True)
    monkeypatch.setenv('TELEGRAM_CHAT_ID', '-100123')
    assert V.envoyer_video('x.mp4', 'Hier, il l\'avait dit') and vus == ['-100123']
    monkeypatch.delenv('TELEGRAM_CHAT_ID')
    assert not V.envoyer_video('x.mp4', 'Hier') and vus == ['-100123']           # sans canal privé : rien, jamais le public
    with open(os.path.join(RACINE, '.github', 'workflows', 'vestiaire.yml'), encoding='utf-8') as h:
        assert 'TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_SITE_CHAT_ID || secrets.TELEGRAM_CHAT_ID }}' in h.read()
