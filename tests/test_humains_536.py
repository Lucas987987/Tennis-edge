"""536 : statistiques — seuls les visiteurs avec un signe humain comptent (anonyme, sans cookie)."""
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_accueil_n_envoie_rien_avant_un_signe_humain():
    i = lire('algo/index.html')
    assert 'if (!STAT.h) return;' in i and "l: L, h: 1 }" in i
    assert "if (navigator.webdriver) return;" in i and 'e.isTrusted' in i and "stat('accueil')" in i


def test_pages_google_et_sports_comptees_par_la_page():
    for p in ('scripts/pages_seo.py', 'tennis_de_table/pages_tt.py', 'badminton/pages_badminton.py'):
        t = lire(p)
        assert t.count('HUMAIN_JS') == 2, p                       # défini, puis mis dans chaque page
    for p in ('algo/tennis-de-table.html', 'algo/badminton.html'):
        assert "'accueil_tt'" in lire(p) and "navigator.webdriver" in lire(p)
    sys.path.insert(0, os.path.join(R, 'tennis_de_table'))
    import pages_tt
    js = pages_tt.HUMAIN_JS
    assert 'h:1' in js and 'isTrusted' in js and '/stats/evt' in js and "credentials:'omit'" in js
    assert not re.search(r'cookie|localStorage|sessionStorage', js)


def test_serveur_ouvertures_a_part():
    w = lire('workers/algo/worker.js')
    assert "compterOuverture(req, env, 'page_' + t_)" in w
    assert "compterEvenements(req, env, { e: { ['page_' + t_]: 1 } })" not in w
    v = lire('workers/algo/ventes.js')
    assert "'accueil', 'accueil_tt', 'accueil_bad'" in v
    assert 'if (!x.h) {' in v
