"""844 (10/12/2026, Search Console : 38 « Événements » non valides — « startDate » et « location » manquants sur
« EuroLeague 2026-27 », « EuroCup 2026-27 », « NBA 2026-27 ») : le superEvent incomplet est retiré des pages match."""
import datetime as dt
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'basket'))
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
import pages_basket as PB  # noqa: E402
import pages_nba as PN  # noqa: E402


def evenements(x):
    """Tous les objets de type Event (le premier niveau et les imbriqués)."""
    out = []
    if isinstance(x, dict):
        if str(x.get('@type', '')).endswith('Event'):
            out.append(x)
        for v in x.values():
            out += evenements(v)
    elif isinstance(x, list):
        for v in x:
            out += evenements(v)
    return out


M = {'id': 'e2026-163', 'comp': 'E', 'saison': 2026, 'dom': 'MAD', 'ext': 'PRS', 'nom_dom': 'REAL MADRID',
     'nom_ext': 'PARIS BASKETBALL', 'date': dt.date(2026, 12, 10), 'heure': '20:45'}


def test_chaque_evenement_a_date_et_lieu():
    for ld in (PB.evenement(M, {}), PB.evenement(M, {}, 'en'), PN.evenement(dict(M, id='hornets-knicks-2026-12-11', comp='N'), {})):
        ev = evenements(ld)
        assert len(ev) == 1 and 'superEvent' not in ld
        for x in ev:
            assert x.get('startDate') and x.get('location', {}).get('name')
        assert ld['organizer']['@type'] == 'SportsOrganization' and ld['organizer']['name']
