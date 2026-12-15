"""1025 (refonte validée par Lucas, maquette du 15/12/2026) — l'accueil : exemple d'alerte (vraie donnée), haut de page
court sur téléphone, un sport à la fois dans « Offerts aujourd'hui », grandes cartes avec barre, tuile Arena, et la barre du
bas commune : Accueil · Tennis · Plus · Foot · Basket."""
import pathlib

R = pathlib.Path(__file__).resolve().parents[1]
H = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')


def test_barre_commune():
    i = H.index('id="nav-bas"')
    nav = H[i:H.index('</nav>', i)]
    ordre = [nav.index(f'data-nav="{k}"') for k in ('accueil', 'matchs', 'plus', 'foot', 'basket')]
    assert ordre == sorted(ordre) and nav.count('data-nav="') == 5
    assert "if (k === 'arena' || k === 'foot' || k === 'basket') return;" in H
    assert "if (k === 'accueil') { if (RUB_MQ.matches) montrerRub('accueil', true); scrollTo(0, 0); }" in H
    for k in ('nav_accueil', 'nav_foot', 'nav_basket', 'tuile_arena', 'oj_onglet'):
        assert f"'{k}'" in V


def test_exemple_d_alerte_en_vrai():
    assert 'id="notif-demo"' in H and 'function rendNotifDemo()' in H
    assert "D.match_du_jour && D.match_du_jour.uid" in H[H.index('function rendNotifDemo()'):H.index('function rendPreuve()')]


def test_un_sport_a_la_fois_et_barre():
    assert 'data-oj-sel=' in H and "localStorage.setItem('gsa_oj_sport', OJ_SEL)" in H
    assert '.oj-g .oj-s{display:none}.oj-g .oj-s.sel{display:block}' in H
    assert 'class="oj-bar"' in H


def test_textes_fr_en():
    for k in ('nb_accueil', 'nb_tennis', 'nb_foot', 'nb_basket', 'tu_arena', 'cm_tout'):
        assert H.count(k + ':') >= 2 and f'"{k}":' in H, k
