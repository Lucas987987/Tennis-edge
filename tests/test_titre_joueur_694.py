# -*- coding: utf-8 -*-
"""Paquet 694 (Search Console : les recherches sont « [joueur] prediction ») — la page d'un joueur nomme son prochain
match dans son titre et sa description ; sans match à venir, le titre commence par « Pronostic » / finit par « prediction »."""
import pathlib
import sys
import types

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as P  # noqa: E402


def test_date_courte():
    assert P.date_courte('2026-12-05', 'fr') == '5 déc.' and P.date_courte('2026-07-03', 'fr') == '3 juil.'
    assert P.date_courte('2026-12-05', 'en') == 'Dec 5' and P.date_courte('2027-01-17', 'en') == 'Jan 17'


def test_prochain_et_titres():
    S = types.SimpleNamespace(a_venir=[{'uid': 'u', 'home': 'Hunter Heck', 'away': 'Leo Borg', 'debut': '2026-12-05T10:00', 'tournoi': 'Temuco'}])
    assert P.prochain_joueur('Leo Borg', S)['uid'] == 'u' and P.prochain_joueur('Personne', S) is None
    assert P.prochain_joueur('X', types.SimpleNamespace()) is None
    t = P.T['en']['titre_joueur_prochain'].format(n='Hunter Heck', a='Leo Borg', d='Dec 5')
    assert t == 'Hunter Heck prediction: next match vs Leo Borg on Dec 5 | form and stats' and len(t) < 75
    assert P.T['fr']['titre_joueur_prochain'].format(n='Hunter Heck', a='Leo Borg', d='5 déc.').startswith('Pronostic Hunter Heck : prochain match contre Leo Borg le 5 déc.')
    assert P.T['en']['titre_joueur'].format(n='X').startswith('X prediction') and P.T['fr']['titre_joueur'].format(n='X').startswith('Pronostic X')
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    i = src.index("    px = prochain_joueur(nom, S)")
    assert "titre = t['titre_joueur_prochain']" in src[i:i + 600] and "+ desc" in src[i:i + 600]
