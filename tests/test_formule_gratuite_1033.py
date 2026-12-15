"""1033 (Lucas, 15/12/2026 : pas de formule Pro d'AllSportsApi après le ~26/12) — bascule automatique en formule
gratuite (100 requêtes par jour, partagées) : historique arrêté, deux ligues de tennis de table, pronostics une heure
sur 3, lancement à la main toujours permis."""
import datetime as dt
import os
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
import allsports as AS  # noqa: E402
import collecte_tennis_de_table as CT  # noqa: E402


def h(jour, heure, minute=0):
    return dt.datetime(2026, 12, jour, heure, minute, tzinfo=dt.timezone.utc)


def test_date_de_bascule(monkeypatch):
    monkeypatch.setenv('ALLSPORTS_FIN_PRO', '2026-12-26')
    assert not AS.formule_gratuite(h(25, 23, 59)) and AS.formule_gratuite(h(26, 0, 0))


def test_creneaux(monkeypatch):
    monkeypatch.setenv('ALLSPORTS_FIN_PRO', '2026-12-26')
    ok = lambda m: AS.creneau_gratuit(3, 41, m, evenement='schedule')  # noqa: E731
    assert all(ok(h(20, x, 41)) for x in range(24))                    # formule Pro : toutes les heures
    assert [x for x in range(24) if ok(h(27, x, 41))] == [0, 3, 6, 9, 12, 15, 18, 21]
    assert ok(h(27, 7, 5)) and not ok(h(27, 7, 50)) and not ok(h(27, 8, 10))   # run de 6 h 41 retardé : gardé
    assert AS.creneau_gratuit(3, 41, h(27, 8, 50), evenement='workflow_dispatch')
    assert sum(1 for x in range(24) for mn in (41, 50) if ok(h(27, x, mn))) == 16   # jamais deux par créneau


def test_historique_arrete(monkeypatch):
    monkeypatch.setenv('ALLSPORTS_FIN_PRO', '2026-12-26')
    vu = []
    assert AS.historique_arrete('x', h(27, 9), vu.append) and 'aucune requête' in vu[0]
    assert not AS.historique_arrete('x', h(20, 9), vu.append)


class Faux:
    def __init__(self):
        self.chemins = []

    def get(self, chemin):
        self.chemins.append(chemin)
        if chemin.endswith('/categories'):
            return 200, {'categories': [{'category': {'id': i, 'name': n}, 'totalEvents': 3}
                                        for i, n in ((1, 'Ukraine'), (2, 'International'), (3, 'Poland'), (4, 'Czech'))]}
        return 200, {'events': []}


def test_deux_ligues_en_gratuit(monkeypatch):
    d = dt.date(2026, 12, 27)
    monkeypatch.setenv('ALLSPORTS_FIN_PRO', '2000-01-01')
    c = Faux()
    CT.collecter_jour(c, d)
    assert len(c.chemins) == 3 and not any('/category/1/' in x or '/category/4/' in x for x in c.chemins)
    monkeypatch.setenv('ALLSPORTS_FIN_PRO', '9999-12-31')
    c = Faux()
    CT.collecter_jour(c, d)
    assert len(c.chemins) == 5


def test_branchements():
    lire = lambda *p: open(os.path.join(R, *p), encoding='utf-8').read()  # noqa: E731
    for f, n in (('collecte_feuilles_anciennes.py', 'collecte_feuilles_anciennes'), ('collecte_stats_annee.py', 'collecte_stats_annee'),
                 ('collecte_tours_tt.py', 'collecte_tours_tt')):
        assert f"if AS.historique_arrete('{n}'):" in lire('scripts', f)
    assert "AS.creneau_gratuit(int(os.environ.get('TT_TOUTES_LES_GRATUIT', '3')), 41)" in lire('tennis_de_table', 'pronostics_tt.py')
    assert "AS.creneau_gratuit(int(os.environ.get('BAD_TOUTES_LES_GRATUIT', '3')), 27)" in lire('badminton', 'pronostics_badminton.py')
    assert "cron: '41 * * * *'" in lire('.github', 'workflows', 'pronostics_tennis_de_table.yml')
    assert "cron: '27 * * * *'" in lire('.github', 'workflows', 'pronostics_badminton.yml')
