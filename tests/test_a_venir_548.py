"""548 : les pages des matchs à venir (tennis de table, badminton) mènent à la carte du match sur la page du jour."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_lien_vers_la_carte_du_match():
    for p in ('algo/badminton.html', 'algo/tennis-de-table.html'):
        s = lire(p)
        assert "$('contenu').innerHTML=h;allerMatch();}" in s
        assert 'var VISE=(String(location.hash).match(/^#match=(\\d{1,14})$/)' in s
        assert '.m.vise{' in s


def test_pronostics_passent_les_matchs_a_venir():
    for p, m in (('tennis_de_table/pronostics_tt.py', 'pages_tt'), ('badminton/pronostics_badminton.py', 'pages_badminton')):
        assert f'a_venir=matchs_a_venir(complet, maintenant, {m}.CHAMPS_VENIR)' in lire(p)
