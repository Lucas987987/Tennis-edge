"""879 (11/12/2026, Lucas : « ici, lorsque le joueur a une cote à 1,50, il gagne 75 % du temps ») : sous les cotes
justes de la fiche du match, le bilan réel de chaque joueur dans la tranche de la cote juste (accès Plus)."""
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
sys.path.insert(0, str(R / 'scripts'))
import bilan_cotes as BC  # noqa: E402


def test_branche_sous_les_cotes_justes():
    i = I.index("<span class=\"cj\">${esc(t('cote_juste'))} ${odds(m.cotes_justes[1])}</span></div>")
    assert '<div class="bc-cj" data-bcj="${esc(m.uid)}" hidden></div>' in I[i:i + 300]
    j = I.index('function rendAvantMatch(m){')
    assert 'setTimeout(remplirBCJ, 0);' in I[j:j + 200]                       # même sans avant-match
    assert 'function remplirBCJ()' in I and "r.status === 403 ? 403" in I


def test_memes_tranches_que_le_serveur():
    b = re.search(r'const BC_BORNES = \[([^\]]+)\], BC_NOMS = \[([^\]]+)\];', I)
    bornes = tuple(float(x) for x in b.group(1).split(','))
    noms = tuple(re.findall(r"'([^']+)'", b.group(2)))
    assert bornes == BC.TRANCHES and noms == BC.NOMS_TRANCHES


def test_mots_coupes():
    i = I.index('// 879 (Lucas'); j = I.index('function rendAvantMatch(m){')
    corps = I[i:j].split('\n', 3)[-1]
    for mot in (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)pinnacle', r'(?i)\bvalue\b'):
        assert not re.search(mot, corps), mot
    assert 'peu de matchs' in corps


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '879']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()


def test_tranche_du_moment(tmp_path):
    import datetime as dt
    (tmp_path / 'closing_lines').mkdir()
    e = lambda h, a, debut, pts: {'home': h, 'away': a, 'commence_time': debut, 'history': pts}   # noqa: E731
    hot = {'u1': e('Gonzalo Villanueva', 'Santiago Rodriguez Taverna', '2026-12-12T15:00:00Z',
                   [{'t': '2026-12-11T08:00:00Z', 'home': 1.70, 'away': 2.10}, {'t': '2026-12-11T12:00:00Z', 'home': 1.55, 'away': 2.45}]),
           'u2': e('Vieux Match', 'Autre Joueur', '2026-12-10T15:00:00Z', [{'t': '2026-12-10T08:00:00Z', 'home': 1.2, 'away': 4.0}]),
           'u3': e('Loin Devant', 'Autre Joueur', '2026-12-20T15:00:00Z', [{'t': '2026-12-11T08:00:00Z', 'home': 1.2, 'away': 4.0}])}
    (tmp_path / 'closing_lines.json').write_text(json.dumps(hot))
    T = BC.tranches_du_moment(str(tmp_path), dt.datetime(2026, 12, 11, 13, 0, tzinfo=dt.timezone.utc))
    assert T == {'gonzalo villanueva|santiago rodriguez taverna': ['1,50–1,80', '2,20–3,00'],
                 'santiago rodriguez taverna|gonzalo villanueva': ['2,20–3,00', '1,50–1,80']}
    assert not any(re.search(r'\d\.\d', v) for x in T.values() for v in x)            # jamais le prix lui-même


def test_actuel_branche():
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    regle = re.compile(re.search(r'export const BILAN_COTES = /(.+?)/;', w).group(1).replace('\\/', '/'))
    assert regle.match('/bc/actuel.json') and regle.match('/bc/a.json') and not regle.match('/bc/actuel2.json')
    assert "get('actuel')" in I and "ACT[cles[0] + '|' + cles[1]]" in I and 'du moment est dans la tranche' in I
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert "BCM.tranches_du_moment(RACINE_BC[0])" in src and "'actuel.json'" in src
