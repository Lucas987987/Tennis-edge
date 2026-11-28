"""542 : « Un problème ? Écris-nous » depuis Mon compte, et la liste des messages dans /compte/admin."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_formulaire_dans_mon_compte():
    i = lire('algo/index.html')
    assert '${blocMessage()}' in i and "data-form=\"message\"" in i and "if (v === 'message') {" in i
    assert "COMPTE.demande ? ' open' : ''" in i                     # ouvert d'office quand un virement est attendu
    assert "ms_titre:'Un problème ? Écris-nous'" in i and "ms_titre:'A problem? Write to us'" in i


def test_serveur_et_admin():
    c = lire('workers/algo/comptes.js')
    assert "if (p === 'message') return messageClient(req, env, b);" in c
    assert 'MSG_MAX = 1000, MSG_PAR_JOUR = 3' in c
    assert '<b>Messages des clients</b>' in c and "'/compte/admin/api/messages'" in c
    assert "comptes/messages/${u.id}/" in c                          # effacés avec le compte
    assert 'Un problème ? Réponds simplement à cet e-mail' in lire('workers/algo/ventes.js')   # 545
