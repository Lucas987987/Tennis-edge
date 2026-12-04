# -*- coding: utf-8 -*-
"""Paquet 690 — deux IA (Haiku, Sonnet) jouent le défi de l'Arena : avant le match, sans cotes, une seule fois par match."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'scripts'))
import ia_arena as IA  # noqa: E402

T0 = dt.datetime(2026, 12, 5, 8, 0, tzinfo=dt.timezone.utc)


def _defi():
    m = lambda i, h: {'uid': f'2026-12-05_m{i}', 'home': f'H{i}', 'away': f'A{i}', 'tournoi': 'T', 'circuit': 'CH',
                      'debut_utc': (T0 + dt.timedelta(hours=h)).isoformat()}
    return {'jour': '2026-12-05', 'matchs': [m(0, 3), m(1, 0.1), m(2, 5), {**m(3, 6), 'sport': 'tt'}]}


def test_jouer_avant_le_match_une_seule_fois():
    appels = []

    def faux(cle, modele, m):
        appels.append((modele, m['uid']))
        return {'c': 'home', 'confiance': 70, 'raisons': ['Forme récente solide']}, {'input_tokens': 15000, 'output_tokens': 300, 'server_tool_use': {'web_search_requests': 1}}
    fiches, raisons = {}, {}
    b = IA.jouer(_defi(), fiches, raisons, 'k', T0, appel=faux)
    assert len(appels) == 4                                           # 2 matchs jouables × 2 modèles (m1 trop proche, tt exclu)
    assert b['ia_haiku']['choisis'] == 2 and b['ia_haiku']['trop_tard'] == 1
    assert fiches['ia_sonnet']['ia'] is True and fiches['ia_sonnet']['pseudo'] == '🤖 Sonnet'
    assert fiches['ia_haiku']['choix']['2026-12-05_m0'] == {'c': 'home', 'le': T0.isoformat(timespec='seconds'), 'jour': '2026-12-05', 'p': False}
    assert raisons['2026-12-05_m0']['ia_sonnet']['raisons'] == ['Forme récente solide']
    assert 0.011 < b['ia_haiku']['cout'] / 2 < 0.013 and 0.04 < b['ia_sonnet']['cout'] / 2 < 0.05
    appels.clear()
    IA.jouer(_defi(), fiches, raisons, 'k', T0, appel=faux)
    assert appels == []                                               # jamais deux fois le même match


def test_lecture_de_la_reponse():
    r = {'content': [{'type': 'text', 'text': 'Après recherche :\n{"choix": "away", "confiance": 120, "raisons": ["a", "b", "c"]}'}]}
    assert IA.lire_reponse(r) == {'c': 'away', 'confiance': 95, 'raisons': ['a', 'b']}
    assert IA.lire_reponse({'content': [{'type': 'text', 'text': '{"choix": "nul"}'}]}) is None


def test_garde_fous():
    s = (R / 'scripts' / 'ia_arena.py').read_text(encoding='utf-8')
    for d in ('oddsportal.com', 'pinnacle.com', 'betclic.fr', 'winamax.fr', 'gamesetalgo.com', 'tennisabstract.com'):
        assert d in IA.BLOQUES, d
    assert "N'utilise JAMAIS de cotes" in IA.SYSTEME
    assert IA.MAX_RECHERCHES == 2 and IA.MAX_ESSAIS == 2 and IA.MAX_MATCHS == 5 and IA.MARGE_MIN == 20
    assert 'print(cle' not in s and "os.environ.get('ANTHROPIC_API_KEY'" in s
    w = (R / '.github' / 'workflows' / 'ia_arena.yml').read_text(encoding='utf-8')
    assert 'secrets.ANTHROPIC_API_KEY' in w and '/scripts/ia_arena.py' in w
    A = (R / 'workers' / 'algo' / 'arena.js').read_text(encoding='utf-8')
    assert 'classes.find((x) => x.bat && !x.ia)' in A and 'H_.filter((x) => x.bons > x.algo)' in A and '...(commence && IA[m.uid] ? { ia: IA[m.uid] } : {})' in A
    P = (R / 'algo' / 'arena.html').read_text(encoding='utf-8')
    assert 'function iaTxt(m)' in P and 'iaTxt(m)+lienMatch(m)' in P


def test_sans_cle_rien_ne_se_passe(monkeypatch, capsys):
    monkeypatch.delenv('ANTHROPIC_API_KEY', raising=False)
    assert IA.main() == 0 and 'ANTHROPIC_API_KEY absent' in capsys.readouterr().out


def test_echec_jamais_repaye_plus_de_deux_fois():
    n = []

    def rate(cle, modele, m):
        n.append(m['uid'])
        return None, {'input_tokens': 9000, 'output_tokens': 200, 'server_tool_use': {'web_search_requests': 2}}
    fiches, raisons = {}, {}
    for _ in range(4):                                                # 4 passages dans la journée
        b = IA.jouer(_defi(), fiches, raisons, 'k', T0, appel=rate)
    assert len(n) == 2 * 2 * 2                                        # 2 matchs × 2 modèles × 2 essais, pas plus
    assert b['ia_haiku']['abandonnes'] == 2


def test_relance_sans_recherche_quand_le_json_manque():
    import io
    corps_vus = []

    class Rep(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def ouvrir(req, timeout=0):
        c = json.loads(req.data.decode())
        corps_vus.append(c)
        if len(corps_vus) == 1:                                       # 1re réponse : du texte, pas de JSON
            return Rep(json.dumps({'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': 'H0 revient de blessure.'}],
                                   'usage': {'input_tokens': 9000, 'output_tokens': 100, 'server_tool_use': {'web_search_requests': 2}}}).encode())
        return Rep(json.dumps({'content': [{'type': 'text', 'text': '{"choix": "away", "confiance": 60, "raisons": ["H0 revient de blessure"]}'}],
                               'usage': {'input_tokens': 300, 'output_tokens': 40}}).encode())
    rep, usage = IA.appeler('k', 'claude-haiku-5-5', _defi()['matchs'][0], ouvrir=ouvrir)
    assert rep == {'c': 'away', 'confiance': 60, 'raisons': ['H0 revient de blessure']}
    assert 'tools' in corps_vus[0] and 'tools' not in corps_vus[1]       # la relance ne cherche plus (presque gratuite)
    assert usage['input_tokens'] == 9300 and usage['server_tool_use']['web_search_requests'] == 2


def test_reglages_reflexion():
    assert IA.REGLAGES['claude-haiku-5-5']['thinking'] == {'type': 'disabled'}       # Haiku 5.5 : réflexion coupée
    assert 'thinking' not in IA.REGLAGES['claude-sonnet-5-5'] and IA.REGLAGES['claude-sonnet-5-5']['max_tokens'] >= 3000
    vus = []

    class Rep:
        def __init__(self, b): self.b = b
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return self.b

    def ouvrir(req, timeout=0):
        vus.append(json.loads(req.data.decode()))
        return Rep(json.dumps({'content': [{'type': 'text', 'text': '{"choix": "home", "confiance": 55, "raisons": []}'}], 'usage': {}}).encode())
    IA.appeler('k', 'claude-haiku-5-5', _defi()['matchs'][0], ouvrir=ouvrir)
    IA.appeler('k', 'claude-sonnet-5-5', _defi()['matchs'][0], ouvrir=ouvrir)
    assert vus[0]['thinking'] == {'type': 'disabled'} and vus[0]['max_tokens'] == 1200
    assert 'thinking' not in vus[1] and vus[1]['max_tokens'] == 4000


def test_raisons_jamais_coupees_au_milieu():
    t = ("Riera a battu Oz 5-7, 6-3, 6-2 à Buenos Aires il y a dix jours sur terre battue, et elle est mieux classée. "
         "À Quito, elle a gagné ses deux matchs en deux sets (6-1, 6-1 et 6-2, 6-3) sans perdre son service plus de deux fois, "
         "alors qu'Oz sort d'un match en trois sets contre Hercog (4-6, 6-3, 7-6) qui a duré près de trois heures sous la chaleur.")
    c = IA.couper(t)
    assert len(c) <= IA.RAISON_MAX and not c.endswith('blessur') and (c.endswith('.') or c.endswith('…'))
    assert IA.couper('Courte et complète.') == 'Courte et complète.'
    r = {'content': [{'type': 'text', 'text': json.dumps({'choix': 'home', 'confiance': 60, 'raisons': [t, 'Une source parle d’une blessure.']})}]}
    assert IA.lire_reponse(r)['raisons'][1] == 'Une source parle d’une blessure.'
    assert '30 mots au plus' in IA.SYSTEME
