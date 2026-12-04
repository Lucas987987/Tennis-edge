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
    assert IA.MAX_RECHERCHES == 3 and IA.MAX_MATCHS == 5 and IA.MARGE_MIN == 20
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
