"""1050 (16/12/2026, Lucas : « pour le match offert, il faut qu'il y ait la courbe ») — le second match offert a, comme
le match du jour, sa courbe publique (/bc/mdj.json) : mini courbes de la tuile « Offerts aujourd'hui », fiche sans Plus."""
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'tests'))
import prix_direct as PD  # noqa: E402
from test_mdj_1049 import N, deux_matchs  # noqa: E402

I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')


def site(tmp, mdj, offert):
    (tmp / 'algo').mkdir(exist_ok=True)
    M = [{'uid': 'a', 'home': 'Juan Cruz Martin Manzano', 'away': 'Andrea Colombo'},
         {'uid': 'b', 'home': 'Rafael Nadal', 'away': 'Novak Djokovic'}]
    (tmp / 'algo' / 'donnees.json').write_text(json.dumps({'match_du_jour': {'uid': mdj}, 'match_offert': {'uid': offert}, 'matchs': M}), encoding='utf-8')


def test_les_deux_matchs_offerts(tmp_path):
    site(tmp_path, 'a', 'b')
    L = PD.matchs_offerts(str(tmp_path))
    assert L == [('juan cruz martin manzano', 'andrea colombo'), ('rafael nadal', 'novak djokovic')]
    pub = PD.public_mdj(PD.construire(deux_matchs(), N), L)
    assert set(pub['matchs']) <= {'juan cruz martin manzano|andrea colombo', 'rafael nadal|novak djokovic'}
    assert 'juan cruz martin manzano|andrea colombo' in pub['matchs']
    assert '"tr"' not in json.dumps(pub)


def test_meme_match_ou_absent(tmp_path):
    site(tmp_path, 'a', 'a')
    assert PD.matchs_offerts(str(tmp_path)) == [('juan cruz martin manzano', 'andrea colombo')]
    site(tmp_path, 'a', 'zz')
    assert len(PD.matchs_offerts(str(tmp_path))) == 1
    assert PD.matchs_offerts(str(tmp_path / 'rien')) == []
    assert PD.public_mdj({'matchs': {}}, ('x', 'y'))['matchs'] == {}     # une paire seule reste acceptée


def test_page():
    for x in ('function estCourbeOfferte(uid)', '[D.match_du_jour, D.match_offert]', 'function majSpkOj()',
              "if (h) majSpkOj();", 'spk = estCourbeOfferte(m.uid);', 'if (estCourbeOfferte(m.uid)) {',
              'Courbe offerte sur ce match offert · avec Plus', 'Free chart on this free match'):
        assert x in I, x
    src = (R / 'scripts' / 'prix_direct.py').read_text(encoding='utf-8')
    assert 'pub = public_mdj(doc, matchs_offerts(racine))' in src
