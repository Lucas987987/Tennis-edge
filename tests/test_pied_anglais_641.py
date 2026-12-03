"""641 : sur les pages tennis de table et badminton en anglais, les liens du pied (matchs, joueurs, compétitions) sont
traduits et mènent aux pages anglaises (/en/…), qui existent depuis le paquet 547."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_liens_du_pied_traduits():
    for f, sp, en in (('tennis-de-table.html', 'tennis-de-table', 'Competitions'), ('badminton.html', 'badminton', 'Tournaments')):
        s = open(os.path.join(R, 'algo', f), encoding='utf-8').read()
        assert '<p id="liens-index"><a href="/' + sp + '/matchs">Matchs terminés</a>' in s       # sans JavaScript : français
        assert "lang==='en'?'/en':''" in s and "'Finished matches'" in s and f"'{en}'" in s
        assert "'/" + sp + "/'+n+" in s
