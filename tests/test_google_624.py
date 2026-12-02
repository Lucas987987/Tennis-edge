"""Paquet 624 : connexion avec Google (sans logo, texte seul) et relance de la confirmation d'adresse."""
from pathlib import Path
R = Path(__file__).resolve().parents[1]
I = (R / 'algo/index.html').read_text(encoding='utf-8')
C = (R / 'workers/algo/comptes.js').read_text(encoding='utf-8')
W = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
D = (R / '.github/workflows/deploy_algo.yml').read_text(encoding='utf-8')
V = (R / 'workers/algo/ventes.js').read_text(encoding='utf-8')


def test_bouton_et_textes():
    assert "class=\"btn btn-google\"" in I and "text-decoration:none" in I
    assert "function boutonGoogle()" in I and "'/compte/google?lang='" in I
    assert 'GOOGLE = !!o.google' in I
    for cle in ('gg_btn:', 'gg_ou:', 'gg_ok:'):
        assert I.count(cle) == 2, cle            # FR et EN
    assert 'Connexion avec Google' in I and 'Sign in with Google' in I   # confidentialité


def test_worker_et_deploiement():
    assert "url.pathname === '/compte/google/retour'" in W and 'relancesVerif(env).catch(() => null)' in W
    assert "scope: 'openid email'" in C or "'openid email'" in C
    assert 'GOOGLE_CLIENT_SECRET' in D and 'Google posé.' in D
    assert "'google'" in V
    assert 'data-rv=' in C and '/compte/admin/api/relance_verif' in C


def test_aucun_secret_en_clair():
    for t in (I, C, D):
        assert 'GOCSPX-' not in t and '.apps.googleusercontent.com' not in t
