# -*- coding: utf-8 -*-
"""04/12/2026 (paquet 695, Lucas : « donner le pronostic, vendre le détail ») — le % de l'algo est gratuit sur chaque
match, avant le match (site, pages Google) ; le détail (fiabilité, scénario, statistiques prévues, Demande à l'algo sur
tous les matchs, notifications, direct, tableau complet) reste à l'accès Plus."""
import pathlib

R = pathlib.Path(__file__).resolve().parent.parent
P = (R / 'algo' / 'index.html').read_text(encoding='utf-8')


def test_site():
    assert "verrou_favori:n => `Favori de l’algo : ${n}`" in P and "t(utc(m.debut).getTime() <= Date.now() ? 'verrou_commence' : 'verrou_gratuit')" in P
    assert "'verrou_b_compte' : 'verrou_detail'" in P   # 697 : sans compte, le badge parle du compte gratuit
    assert "['% de victoire de tous les matchs, avant le match (compte gratuit)', true, true]" in P and "['Win % for every match, before the match (free account)', true, true]" in P   # 905
    assert "['Tableau simulé complet des grands tournois', ['top 3'], true]" in P
    assert "D.matchs.some(m => m.verrou && m.p_home == null)" in P


def test_mails_et_pages():
    C = (R / 'workers' / 'algo' / 'comptes.js').read_text(encoding='utf-8')
    assert 'le % de victoire de tous les matchs' not in C and 'Le % de l’algo est gratuit sur chaque match' in C
    S = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert "x['p_home'] = m['p_home']" not in S and "V['desc_p'].format(" not in S   # 697 : le % réservé aux comptes
    for vieux in ("pour les abonnés Plus ; deux matchs sont offerts", "devient public dès qu", "becomes public as soon as it starts"):
        assert vieux not in S, vieux
