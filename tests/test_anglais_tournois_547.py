"""547 : pages en anglais et pages compétition / tournoi du tennis de table et du badminton — le worker les sert,
les compte (anonyme) et les pages du jour y mènent."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_worker_et_evenements():
    w = lire('workers/algo/worker.js')
    assert '(?:en\\/)?(?:tennis-de-table|badminton)\\/(?:match\\/\\d{1,14}|joueur\\/[a-z0-9-]{1,100}|tournoi\\/[a-z0-9-]{1,100})' in w
    assert "['matchs', 'joueurs', 'tournois', 'methode']" in w   # 551 : + méthode
    v = lire('workers/algo/ventes.js')
    assert "'page_tournoi_tt', 'page_tournoi_bad'," in v and 'page_tournoi_bad:' in v


def test_pages_du_jour_menent_aux_competitions():
    assert 'href="/badminton/tournois"' in lire('algo/badminton.html')
    assert 'href="/tennis-de-table/tournois"' in lire('algo/tennis-de-table.html')


def test_jamais_de_match_a_venir():
    for p in ('tennis_de_table/pages_tt.py', 'badminton/pages_badminton.py'):
        s = lire(p)
        assert "return [x for x in L if 'p_h' in x and x.get('g') in (1, 2)]" in s   # seulement les matchs jugés
