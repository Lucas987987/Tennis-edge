"""843 (10/12/2026, Lucas : « un bouton pour faire des images des posts X sur le basket et sur les critères de la page
joueurs ») : 📸 sur chaque carte (admin), image 1080 px sans service extérieur, nettoyée pour X."""
import os

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
H = open(os.path.join(R, 'algo', 'basket.html'), encoding='utf-8').read()


def corps(nom):
    i = H.index(f'function {nom}(')
    return H[i:H.index('\n}\n', i)]


def test_admin_seulement_et_vues():
    b = corps('capBoutons')
    assert b.startswith('function capBoutons() {\n  if (!ADMIN || !CAP_VUES.has(E.vue)) return;')
    assert "const CAP_VUES = new Set(['match', 'joueur', 'club', 'classement'])" in H   # 1018 : + classements (nuage attaque-défense)
    assert '  capBoutons();   // 843' in corps('rend')
    assert "const b = e.target.closest('[data-cap],[data-capa]'); if (!b || !ADMIN) return;" in H


def test_rien_d_exterieur():
    c = corps('capImage') + corps('capPolices')
    assert 'foreignObject' in c and 'http' not in c.replace('http://www.w3.org/2000/svg', '').replace('http://www.w3.org/1999/xhtml', '')
    assert 'fetch(`polices/${n}.woff2`)' in c


def test_nettoyage_pour_x():
    n = corps('capNettoyer')
    assert ".px-cap,.px-b,.cjl,.cj" in n and 'PX_INTERDIT.test' in n and 'CJ.toLowerCase()' in n
    assert 'if (!capNettoyer(cl)) return null;' in corps('capImage')


def test_image_et_partage():
    c = corps('capImage')
    assert 'const W = 1080' in c and "'GAME SET ALGO · BASKET'" in c and "'gamesetalgo.com/basket'" in c
    assert "navigator.share({files: [f], text: texte})" in H and 'data-capa="partager"' in H
