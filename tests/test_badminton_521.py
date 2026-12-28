"""521 : badminton — favoris et notifications, post du jour, pages de référencement."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lire(*p):
    with open(os.path.join(R, *p), encoding='utf-8') as f:
        return f.read()


def test_page_favoris_post_et_liens():
    h = lire('algo', 'badminton.html')
    assert "const kj=n=>'bad:'+n,km=id=>'bad:'+id;" in h
    assert "fetch('/compte/api/favoris'" in h and 'data-fav="joueur"' in h and 'id="b-fav"' in h
    assert 'id="post-admin"' in h and 'MOI.admin||(MOI.compte&&MOI.compte.admin)' in h
    assert 'href="/badminton/matchs"' in h and 'href="/badminton/joueurs"' in h
    assert '.value' not in h


def test_workflow_telegram_et_pages():
    y = lire('.github', 'workflows', 'pronostics_badminton.yml')
    for s in ('TELEGRAM_TOKEN', 'TELEGRAM_CHAT_ID'):
        assert '${{ secrets.%s }}' % s in y.replace('secrets.TELEGRAM_SITE_CHAT_ID || ', '')
    p = lire('badminton', 'pronostics_badminton.py')
    assert 'pages_badminton.publier(cf, archives, maintenant, CLE_ARCHIVE, journal' in p   # 529 : + signaler
    assert "etat.get('post_envoye') == jour" in p   # 530 : envoyer_post


def test_worker_notifs_et_routes():
    w = lire('workers', 'algo', 'worker.js')
    assert 'notifsBad(env)' in w and "'/sitemap-bad.xml'" in w
    # 1069 : robots.txt écrit ses plans depuis SITEMAPS (une ligne « Sitemap: » par plan, même contenu qu'avant)
    assert "'sitemap-bad.xml'" in w[w.index('export const SITEMAPS'):w.index('export function robotsTxt')] and 'SITEMAPS.map(s => `Sitemap: ${SITE_OFFICIEL}/${s}\\n`)' in w
    n = lire('workers', 'algo', 'notifs.js')
    assert "prefixe: 'bad:'" in n and "'notifs/etat_bad.json'" in n
