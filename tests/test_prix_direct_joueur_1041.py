"""1041 (Lucas : « oui » à la courbe sur la page du joueur ; « pourquoi on supprime la carte au début du match ? elle peut
rester sans être modifiée ? ») — la carte de la fiche du match reste après le début, figée ; la page du joueur montre la
courbe de son prochain match (ou du dernier, figée), pour l'accès Plus seulement."""
import datetime as dt
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import prix_direct as PD  # noqa: E402

N = dt.datetime(2026, 12, 16, 9, 0, tzinfo=dt.timezone.utc)


def ligne(debut, uid):
    h = [['2026-12-14T10:00:00Z', 1.6], ['2026-12-14T12:00:00Z', 1.7], ['2026-12-16T08:30:00Z', 1.8]]
    return json.dumps({'uid': uid, 'book': 'pinnacle', 'home': 'Arthur Fils', 'away': 'Ugo Humbert', 'tournament': 'ATP X',
                       'commence_time': debut, 'home_curve': h, 'away_curve': h})


def test_commence_garde_et_fige():
    C = PD.courbes([ligne('2026-12-14T13:00:00Z', 'a'), ligne('2026-12-12T13:00:00Z', 'b'), ligne('2026-12-16T15:00:00Z', 'c')], N)
    assert set(C) == {'a', 'c'}                                              # 'b' : commencé il y a plus de 3 jours
    assert [p[1] for p in C['a']['h']] == [1.6, 1.7]                         # rien après le début
    doc = PD.construire({'a': C['a']}, N)
    assert doc['matchs']['arthur fils|ugo humbert']['fige'] is True
    assert PD.construire({'c': C['c']}, N)['matchs']['arthur fils|ugo humbert']['fige'] is False


def test_fiche_du_match_garde_la_carte():
    I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert "if (dx && Array.isArray(dx.j) && dx.j.length === 2) {" in I and 'Date.parse(dx.d) > Date.now()' not in I
    assert "clearTimeout(PDX.tm); if (Date.parse(dx.d) <= Date.now()) return;" in I and "'figée au début du match'" in I


def test_page_du_joueur():
    sys.path.insert(0, str(R / 'simulateur'))
    import pages_seo as P
    js = P.BC_JS
    assert js.endswith(P.PDX_JS) and "fetch('/bc/direct.json',{credentials:'same-origin',cache:'no-store'})" in P.PDX_JS
    assert "c.indexOf(k+'|')!==0" in P.PDX_JS and 'insertBefore(s,z.nextSibling)' in P.PDX_JS
    for mot in (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)\bvalue\b', r'(?i)pinnacle', r'(?i)march[ée]', r'(?i)\bparis?\b', r'(?i)\bbet'):
        assert not re.search(mot, js), mot
