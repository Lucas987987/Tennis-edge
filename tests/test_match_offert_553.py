"""553 : le match offert du jour (tennis de table, badminton) s'affiche en tête pour tout le monde, abonnés compris,
toute la journée et résultat compris, sans être répété dans les autres listes."""
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_match_offert_pour_tous():
    for p in ('algo/tennis-de-table.html', 'algo/badminton.html'):
        s = lire(p)
        assert 'const off=M.filter(m=>m.offert);' in s, p
        assert 'if(off.length)h+=`<h2>${L.offert}</h2>' in s, p
        assert not re.search(r"off\.length&&D\.acces", s), p
        assert "m.statut==='termine'&&!" in s, p                  # pas répété dans les matchs terminés
