# -*- coding: utf-8 -*-
"""862 (10/12/2026, Lucas : TennisExplorer passe sur Flashscore) — « ses résultats dans ce tournoi » sur la fiche d'un
match, et la page /alternative-tennisexplorer (deux langues, factuelle, sans pronostic ITF ni vocabulaire interdit)."""
import datetime as dt
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'simulateur'))
sys.path.insert(0, str(R / 'scripts'))
import infos_avant_match as I  # noqa: E402
import pages_seo as PS  # noqa: E402

D = dt.date


def test_cle_tournoi_commune_aux_sources():
    for a, b in (('ATP Challenger Nonthaburi 3', 'Nonthaburi 3, Thailand'), ('Nonthaburi CH', 'Nonthaburi 2, Thailand, Qualifying'),
                 ('Indian Wells Masters', 'Indian Wells, USA'), ('ATP Indian Wells', 'Indian Wells Masters'),
                 ("'s-Hertogenbosch, Netherlands", 's Hertogenbosch'), ('Canada Masters', 'Montreal, Canada'),
                 ('Monte Carlo Masters', 'Monte-Carlo, Monaco'), ('Quito, Ecuador Men Singles', 'ATP Challenger Quito'),
                 ('ATP World Tour Finals Men Singles', 'Tour Finals')):
        assert I.cle_tournoi(a) == I.cle_tournoi(b) != '', (a, b)
    assert I.cle_tournoi('Rome Masters') == I.cle_tournoi('Rome CH')            # même ville…
    assert I.niveau_du_titre('ATP Rome') == 'tour' and I.niveau_du_titre('ATP Challenger Rome') == 'ch'   # … autre niveau
    assert I.niveau_du_titre('WTA 125 Angers') == 'ch' and I._nettoyer_tournoi('ATP Challenger Nonthaburi 3') == 'Nonthaburi'


def _e(d, cat, q, tn, adv, g, sc, tour):
    return (d, cat, q, tn, adv, g, sc, tour)


def test_editions_niveau_et_titre():
    L = [_e(D(2024, 1, 1), 'CH 75', True, 'Nonthaburi CH', 'A', 1, '6-1 6-1', 0),
         _e(D(2024, 1, 1), 'CH 75', False, 'Nonthaburi CH', 'B', 1, '6-2 6-2', 6),
         _e(D(2024, 1, 1), 'CH 75', False, 'Nonthaburi CH', 'C', 0, '2-6 2-6', 7),
         _e(D(2024, 1, 8), 'CH 75', False, 'Nonthaburi 2 CH', 'D', 1, '6-3 6-3', 6),      # semaine 2 : un tour en arrière
         _e(D(2024, 1, 8), 'CH 75', False, 'Nonthaburi 2 CH', 'E', 1, '6-3 6-3', 10),
         _e(D(2025, 3, 3), 'ATP 250', False, 'Nonthaburi', 'F', 0, '1-6 1-6', 6),        # autre niveau : hors du bloc
         _e(D(2025, 6, 2), 'M25', False, 'Nonthaburi', 'G', 1, '6-0 6-0', None),         # ITF : hors du bloc
         _e(D(2026, 12, 8), 'CH 75', False, 'Nonthaburi 3', 'H', 1, '7-6 6-4', 6)]
    x = I.dans_ce_tournoi(L, 'ATP Challenger Nonthaburi 3', D(2026, 12, 10))
    assert (x['nom'], x['v'], x['d'], x['editions']) == ('Nonthaburi', 5, 1, 3)
    ed = x['ed']
    assert [e['date'] for e in ed] == ['2026-12-08', '2024-01-08', '2024-01-01']
    assert ed[0]['en_cours'] and not ed[1]['en_cours']
    assert ed[1]['titre'] and (ed[1]['v'], ed[1]['d']) == (2, 0)
    assert not ed[2]['titre'] and ed[2]['q'] and (ed[2]['tour'], ed[2]['g'], ed[2]['adv']) == (7, 0, 'C')
    assert I.dans_ce_tournoi(L, 'ATP Challenger Metz', D(2026, 12, 10)) is None
    assert I.dans_ce_tournoi(L[:3], 'ATP Challenger Nonthaburi', D(2023, 12, 1)) is None   # rien avant la date du jour
    vieux = [e[:7] for e in L[:3]]                                     # anciennes entrées sans tour : une édition par écart
    assert I.dans_ce_tournoi(vieux, 'ATP Challenger Nonthaburi', D(2026, 1, 1))['editions'] == 1


def test_branche_dans_les_infos_et_la_fiche():
    s = (R / 'simulateur' / 'infos_avant_match.py').read_text(encoding='utf-8')
    assert "out[m['uid']][cote]['ici'] = ici" in s and "m.get('source') == 'itf' else m.get('tour')" in s
    h = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert h.count('am_ici:n=>') == 2 and h.count('am_ici_tour:[') == 2 and h.count('am_ici_vide:') == 2
    assert '${h2h}${ici}${itf}' in h and "'am_ici', iciNom" in h


def test_page_alternative():
    class S:
        matchs = []
    for L in ('fr', 'en'):
        h = PS.page_alternative(S, L)
        assert 'alternative-tennisexplorer' in h and '"FAQPage"' in h and 'Flashscore' in h and '16' in h
        txt = re.sub(r'(?is)<script.*?</script>|<style.*?</style>|<footer>.*?</footer>', '', h).lower()
        for mot in ('cote', 'marché', 'pinnacle', 'odds', 'value', 'pari', 'bet', 'conseil'):
            assert mot not in txt, (L, mot)
        assert ('jamais de pronostic itf' if L == 'fr' else 'never an itf prediction') in txt
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "'actus', 'alternative-tennisexplorer', 'resultats-tennis', 'comparer', 'classement-algo', 'records', 'tranches-favoris']" in w
    assert "page_alternative(S, L)" in (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
