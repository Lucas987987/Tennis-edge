"""1036 (Lucas, 16/12/2026) — l'e-mail du matin : sur demande seulement (case décochée par défaut), dans la fenêtre
« Qui veux-tu suivre ? » et dans « Mon compte » ; worker (matin.js), désinscription en un clic, admin (test puis
activation), page Confidentialité à jour. Les tests du comportement sont dans workers/algo/test_matin_1036.mjs."""
import os

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def lire(*c):
    with open(os.path.join(R, *c), encoding='utf-8') as f:
        return f.read()


def test_page():
    i = lire('algo', 'index.html')
    assert 'function blocMatin(onb)' in i and "apiCompte('mail_matin', { actif: voulu })" in i
    assert "${conf ? blocMatin(true) : ''}" in i and '${blocMatin()}' in i
    assert 'data-matin${COMPTE.mail_matin ? \' checked\' : \'\'}' in i            # jamais coché d'office
    assert "l'envoi de l'e-mail du matin (arrêt en un clic" in i
    assert 'capture' not in i


def test_worker():
    w = lire('workers', 'algo', 'worker.js')
    assert "import { adminMatin, envoiMatin, stopMatin } from './matin.js';" in w
    assert 'envoiMatin(env).catch(() => null)' in w and "url.pathname === '/compte/stop-matin'" in w and '(await adminMatin(req, env, url))' in w
    c = lire('workers', 'algo', 'comptes.js')
    assert "if (p === 'mail_matin') {" in c and 'mail_matin: !!u.mail_matin' in c and "fetch('/compte/admin/api/matin'" in c
    v = lire('workers', 'algo', 'ventes.js')
    assert "'matin_on', 'matin_off'" in v and "matin_on: 'e-mail du matin demandé'" in v
    m = lire('workers', 'algo', 'matin.js')
    assert "'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click'" in m and 'u.mail_matin' in m
    for mot in ('pinnacle', 'value', 'marché', 'parier'):
        assert mot not in m.lower(), mot
    assert 'workers/algo/test_matin_1036.mjs' in lire('.github', 'workflows', 'deploy_algo.yml')
