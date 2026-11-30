"""575 (Lucas, 30/11/2026) : défi de l'algo — un match du soir relié à un autre match terminé par un prénom commun
(index et notifications, comme arena.js), et la bulle de la mascotte : bilan global du mois (taux de réussite du joueur contre celui de l'algo sur tous
les matchs jugés), avec les deux bilans."""
import json
import os
import re
import subprocess

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
ARENA = open(os.path.join(R, 'algo', 'arena.html'), encoding='utf-8').read()


def _node(code):
    with open('/tmp/_575.js', 'w', encoding='utf-8') as f:
        f.write(code)
    r = subprocess.run(['node', '/tmp/_575.js'], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_index_relie_par_le_nom_de_famille():
    sc = max(re.findall(r'<script>(.*?)</script>', PAGE, re.S), key=len)
    i = sc.index('function motsNom')
    j = sc.index('\n', sc.index('return false;\n}', i) + 14)
    code = sc[i:j] + """
console.log(JSON.stringify([memeJoueur('Juan Pablo Ficovich','Juan Manuel Cerundolo'), memeJoueur('Nicolas Jarry','Nicolas Mejia'),
  memeJoueur('Nicolas Jarry','Jarry N.'), memeJoueur('Wu Yibing','Wu Y.'), memeJoueur('Sergio Luis Hernandez Ramirez','Hernandez Ramirez S. L.')]));"""
    assert _node(code) == [False, False, True, True, True]


def test_notifications_meme_regle():
    s = open(os.path.join(R, 'workers', 'algo', 'notifs.js'), encoding='utf-8').read()
    assert "(w !== premier || A.length === 1 || B.size === 1)" in s


def test_bulle_avec_le_score():
    assert "Égalité ce mois : '+a+' pour moi, '+t+' pour toi." in ARENA
    assert "b(s.bons+'/'+s.n,A.bons+'/'+A.n)" in ARENA
    assert "A=(E&&E.classement&&E.classement.algo)" in ARENA                    # bilan global de l'algo, tous les matchs
    assert 'Je calcule ma revanche' not in ARENA
