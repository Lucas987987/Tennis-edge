"""552 : Search Console « Données structurées Événements » — chaque SportsEvent des pages tennis porte name, startDate,
endDate, location, description, image, performer, eventStatus et eventAttendanceMode. Pas d'offers : aucun billet."""
import json
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as PS  # noqa: E402
from test_pages_seo import _m  # noqa: E402

CHAMPS = ('name', 'startDate', 'endDate', 'location', 'description', 'image', 'eventStatus', 'eventAttendanceMode')


def evenements(html):
    for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        x = json.loads(b)
        if x.get('@type') == 'SportsEvent':
            yield x


def test_evenements_complets(tmp_path):
    doc = {'matchs': [_m('2026-11-20_aa_bb', '2026-11-20T10:00', 'Aaa Bbb', 'Ccc Ddd', 0.7),
                      _m('2026-11-21_aa_cc', '2026-11-21T10:00', 'Aaa Bbb', 'Ccc Ddd', 0.4, g='away', score='4-6 5-7')]}
    PS.construire(doc, str(tmp_path), maintenant='2026-11-24T12:00')
    vus = 0
    for f in tmp_path.rglob('*.html'):
        for x in evenements(f.read_text(encoding='utf-8')):
            vus += 1
            for c in CHAMPS:
                assert x.get(c), (f.name, c)
            assert 'offers' not in x
            assert x['image'][0].startswith('https://gamesetalgo.com/')
            if '/match/' in str(x.get('url')):
                assert [p['name'] for p in x['performer']] == ['Aaa Bbb', 'Ccc Ddd']
    assert vus >= 6                                            # matchs et tournois, en français et en anglais


def test_completer_garde_ce_qui_existe():
    x = PS.completer_evenement({'@type': 'SportsEvent', 'name': 'X', 'startDate': '2026-11-20T10:00', 'endDate': '2026-11-21',
                                'eventStatus': 'https://schema.org/EventScheduled'}, 'd', '/partage/match/x.png')
    assert x['endDate'] == '2026-11-21' and x['image'] == ['https://gamesetalgo.com/partage/match/x.png'] and x['description'] == 'd'
    assert PS.completer_evenement({'@type': 'WebPage'}, 'd', None) == {'@type': 'WebPage'}
