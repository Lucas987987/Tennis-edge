"""545 : support@gamesetalgo.com — contact des mentions légales et des CGV (par défaut), réponse des e-mails, aide."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_partout():
    i = lire('algo/index.html')
    assert "mel = e.email || 'support@gamesetalgo.com'" in i and 'ou à support@gamesetalgo.com' in i
    c = lire('workers/algo/comptes.js')
    assert "export const SUPPORT = 'support@gamesetalgo.com';" in c and 'replyTo: { email: rep_' in c
    assert 'MAIL_REPONSE = "support@gamesetalgo.com"' in lire('workers/algo/wrangler.toml')
    assert "mailto:support@gamesetalgo.com" in lire('workers/algo/notifs.js')
    assert 'contact@' not in c + i
