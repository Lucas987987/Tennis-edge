"""1032 (Lucas, 15/12/2026) — la mascotte en ballon de foot, le logo des en-têtes sur trois faces (tennis → basket → foot),
une adresse jetable ajoutée à la liste, et « Appliquer un paquet » qui sait retirer des fichiers (SUPPRIMER.txt)."""
import os
import xml.etree.ElementTree as ET

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def lire(*c):
    with open(os.path.join(R, *c), encoding='utf-8') as f:
        return f.read()


def test_tete_foot():
    t, f = lire('algo', 'mascotte', 'logo.svg'), lire('algo', 'mascotte', 'logo-foot.svg')
    ET.fromstring(f)
    assert '#A6CC14' not in f and '#C9CBD6' in f and f.count('#1B1640" stroke="#0E0A24"') >= 5      # pentagones
    assert t.split('<path d="M90 142 Q200 104 310 142', 1)[1] == f.split('<path d="M90 142 Q200 104 310 142', 1)[1]   # même visage


def test_logo_trois_faces():
    d = lire('algo', 'mascotte', 'logo-duo.svg')
    ET.fromstring(d)
    assert '<script' not in d and len(d) < 30000 and '#C9CBD6' in d and '#C8561A' in d and '#A6CC14' in d


def test_adresse_jetable():
    assert 'gogoanim.com`' in lire('workers', 'algo', 'comptes.js')


def test_paquet_peut_retirer_des_fichiers():
    y = lire('.github', 'workflows', 'appliquer_paquet.yml')
    assert 'if [ -f SUPPRIMER.txt ]; then' in y and 'case "$p" in /*|*..*|.git|.git/*)' in y and 'rm -f SUPPRIMER.txt' in y
    assert 'git ls-files --error-unmatch -- "$p"' in y
