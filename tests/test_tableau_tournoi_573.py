"""573 — l'Open d'Australie simulé en entier (simulateur/tableau_tournoi.py) : lecture du tableau, calcul exact,
accès Plus / public (top 3), worker et page du Grand Chelem."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'simulateur'))
import tableau_tournoi as TT  # noqa: E402


def nom(i):
    return f"Joueur {chr(65 + i // 26)}{chr(65 + i % 26)}" if i != 5 else 'Félix Évrard'


def equipe(i, gras=False):
    b = "'''" if gras else ''
    lien = f"[[{nom(i)} (tennis)|{nom(i)}]]" if i % 7 == 0 else f"[[{nom(i)}]]"
    return "{{flagicon|FRA}} " + b + lien + b


def wikitext(gagnants_r1_section1=(), inconnu=None):
    """Page factice au format des tableaux Wikipédia : phase finale (8 équipes) puis 8 sections de 16."""
    L = ["==Draw==", "===Finals===", "{{8TeamBracket-Tennis5", "| RD1=Quarterfinals", "| RD2=Semifinals", "| RD3=Final"]
    for n in range(1, 9):
        L += [f"| RD1-seed{n}=", f"| RD1-team{n}="]
    L.append("}}")
    for s in range(8):
        L += [f"===Section {s + 1}===", "{{16TeamBracket-Compact-Tennis5", "| RD1=First round"]
        for t in range(16):
            i = 16 * s + t
            tete = str(s * 4 + 1) if t == 0 else ('Q' if t == 3 else '')
            v = "{{flagicon|AUS}} ''Qualifier''" if i == inconnu else equipe(i, s == 0 and t in gagnants_r1_section1)
            L += [f"| RD1-seed{t + 1:02d}={tete}<!-- tête -->", f"| RD1-team{t + 1:02d}={v}",
                  f"| RD1-score{t + 1:02d}-1=6"]
        if s == 0:
            for k, t in enumerate(gagnants_r1_section1):
                L.append(f"| RD2-team{t // 2 + 1:02d}={equipe(t)}")
        L.append("}}")
    return '\n'.join(L)


class Lecture(unittest.TestCase):
    def test_128_joueurs_dans_l_ordre(self):
        tab = TT.lire_wikitext(wikitext())
        self.assertEqual(len(tab['joueurs']), 128)
        self.assertEqual(tab['joueurs'][0], (nom(0), '1'))
        self.assertEqual(tab['joueurs'][3][1], 'Q')
        self.assertEqual(tab['joueurs'][5][0], 'Félix Évrard')
        self.assertEqual(tab['joueurs'][7][0], nom(7))           # lien avec texte affiché
        self.assertEqual(tab['joueurs'][127][0], nom(127))
        self.assertEqual(tab['gagnants'], {})

    def test_vainqueurs_lus_et_verifies(self):
        tab = TT.lire_wikitext(wikitext(gagnants_r1_section1=(1, 2)))
        self.assertEqual(TT.gagnants_par_place(tab), {(0, 0): 1, (0, 1): 2})
        tab['gagnants'][(0, 2)] = nom(0)                          # pas l'un des deux joueurs : ignoré
        tab['gagnants'][(1, 0)] = nom(3)                          # n'a pas gagné le tour d'avant : ignoré
        self.assertEqual(TT.gagnants_par_place(tab), {(0, 0): 1, (0, 1): 2})

    def test_tableau_incomplet_ou_absent(self):
        tab = TT.lire_wikitext(wikitext(inconnu=40))
        self.assertIsNone(tab['joueurs'][40][0])
        self.assertIsNone(TT.lire_wikitext("pas de tableau"))
        bloc, n = TT.un_circuit(RACINE, 'ATP', {'tournoi': 'X'}, wikitext(inconnu=40), {}, dt.datetime(2027, 1, 16), 10,
                                p_elo=lambda a, b: .5, algo=lambda *a: {})
        self.assertEqual((bloc['statut'], bloc['connus'], n), ('incomplet', 127, 0))
        self.assertEqual(TT.un_circuit(RACINE, 'ATP', {}, None, {}, dt.datetime(2027, 1, 16), 10)[0]['statut'], 'attente')


class Calcul(unittest.TestCase):
    def test_pile_ou_face(self):
        P = TT.calculer(128, lambda i, j: .5)
        for r in range(8):
            self.assertAlmostEqual(sum(x[r] for x in P), 128 / 2 ** r)
        self.assertAlmostEqual(P[17][7], 1 / 128)

    def test_exact_sur_4_joueurs(self):
        f = [3.0, 1.0, 2.0, 0.5]
        p = lambda i, j: f[i] / (f[i] + f[j])                     # noqa: E731
        P = TT.calculer(4, p)
        a = p(0, 1) * (p(2, 3) * p(0, 2) + p(3, 2) * p(0, 3))
        self.assertAlmostEqual(P[0][2], a)
        self.assertAlmostEqual(sum(x[2] for x in P), 1)

    def test_vainqueur_connu(self):
        P = TT.calculer(8, lambda i, j: .9 if i < j else .1, {(0, 0): 1})
        self.assertEqual((P[0][1], P[1][1]), (0.0, 1.0))
        self.assertEqual(P[0][3], 0.0)

    def test_forces_bradley_terry(self):
        import math
        s0 = {0: 1.0, 1: 0.0, 2: -1.0}
        paires = {(i, j): 1 / (1 + math.exp(-(s0[i] - s0[j]))) for i in s0 for j in s0 if i < j}
        s = TT.forces(paires)
        self.assertAlmostEqual(s[0] - s[2], 2.0, places=3)

    def test_pre_selection(self):
        besoin = TT.pre_selection(128, lambda i, j: .99 if i < j else .01, {})
        self.assertEqual(sum(1 for (r, w) in besoin.values() if r == 0), 64)
        self.assertIn((0, 64), besoin)                            # la finale la plus probable
        self.assertNotIn((1, 127), besoin)                        # deux joueurs presque sûrs d'être éliminés


class Circuit(unittest.TestCase):
    def setUp(self):
        self.force = {nom(i): 1.06 ** (128 - i) for i in range(128)}

    def p_elo(self, a, b):
        return self.force[a] / (self.force[a] + self.force[b])

    def algo(self, racine, demandes, tournoi, maintenant):
        self.demandes = demandes
        return {(a, b): self.force[a] / (self.force[a] + self.force[b]) for a, b, r, t in demandes}

    def test_calcul_complet_puis_cache(self):
        cache, maint = {}, dt.datetime(2027, 1, 16, 10)
        bloc, n = TT.un_circuit(RACINE, 'ATP', {'tournoi': 'Australian Open Men Singles'}, wikitext(), cache, maint,
                                10_000, p_elo=self.p_elo, algo=self.algo)
        self.assertEqual(bloc['statut'], 'pret')
        self.assertEqual(n, len(cache))
        self.assertEqual(bloc['joueurs'][0]['n'], nom(0))
        self.assertEqual(len(bloc['joueurs'][0]['p']), 7)
        self.assertAlmostEqual(sum(j['p'][6] for j in bloc['joueurs']), 100, delta=0.5)
        self.assertTrue(all(r in range(7) for _, _, r, _ in self.demandes))
        self.assertEqual(self.demandes[0][3], ['1', None])        # têtes de série transmises à la chaîne
        r1 = [d for d in self.demandes if d[2] == 0]
        self.assertEqual(len(r1), 64)
        # passage suivant : tout est frais, rien à recalculer
        bloc2, n2 = TT.un_circuit(RACINE, 'ATP', {'tournoi': 'X'}, wikitext(), cache, maint + dt.timedelta(hours=1),
                                  10_000, p_elo=self.p_elo, algo=self.algo)
        self.assertEqual(n2, 0)
        self.assertEqual(bloc2['joueurs'][0]['p'], bloc['joueurs'][0]['p'])

    def test_budget_limite_et_repli(self):
        cache = {}
        bloc, n = TT.un_circuit(RACINE, 'ATP', {'tournoi': 'X'}, wikitext(), cache, dt.datetime(2027, 1, 16), 70,
                                p_elo=lambda a, b: .5, algo=self.algo)
        self.assertEqual(n, 70)
        self.assertEqual(bloc['statut'], 'partiel')
        self.assertGreater(bloc['calcul']['manquantes'], 0)
        self.assertEqual(sum(1 for d in self.demandes if d[2] == 0), 64)   # le 1er tour d'abord

    def test_libre_top3_titre_seulement(self):
        bloc, _ = TT.un_circuit(RACINE, 'WTA', {'tournoi': 'X'}, wikitext(), {}, dt.datetime(2027, 1, 16), 10_000,
                                p_elo=lambda a, b: .5, algo=self.algo)
        doc = {'tournoi': 'ao-2027', 'circuits': {'WTA': bloc}, 'complet': True}
        L = TT.libre(doc)
        self.assertFalse(L['complet'])
        self.assertEqual(len(L['circuits']['WTA']['joueurs']), 3)
        self.assertEqual(set(L['circuits']['WTA']['joueurs'][0]), {'n', 't', 'titre'})
        self.assertNotIn('calcul', L['circuits']['WTA'])
        self.assertNotIn('empreinte', L['circuits']['WTA'])


class Passage(unittest.TestCase):
    def test_hors_periode_rien(self):
        os.environ.pop('TABLEAU_FORCER', None)
        t = TT.TOURNOIS[0]
        self.assertFalse(TT.actif(t, dt.datetime(2026, 11, 29)))
        self.assertTrue(TT.actif(t, dt.datetime(2027, 1, 15)))
        self.assertEqual(TT.TOURNOIS[0]['circuits']['ATP']['tournoi'], 'Australian Open Men Singles')

    def test_publication_au_coffre_local(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ['TABLEAU_COFFRE_LOCAL'] = d
            os.environ['TABLEAU_FORCER'] = '1'
            force = {nom(i): 1.06 ** (128 - i) for i in range(128)}
            vieux = (TT.lire_tableau, TT.pourcentages_algo, TT.elo_rapide, TT.PAIRES_MAX, TT.JOURNAL)
            TT.PAIRES_MAX = 100_000
            TT.JOURNAL = os.path.join(d, 'tableau_journal.json')   # 996 : jamais le vrai algo/tableau_journal.json du dépôt
            try:
                TT.lire_tableau = lambda titre: wikitext()
                TT.pourcentages_algo = lambda r, dem, t, m, tours=None: {(a, b): force[a] / (force[a] + force[b]) for a, b, _, _ in dem}
                TT.elo_rapide = lambda r, c, *a_: (lambda a, b: force[a] / (force[a] + force[b]))
                self.assertEqual(TT.main(['x', RACINE]), 0)
            finally:
                TT.lire_tableau, TT.pourcentages_algo, TT.elo_rapide, TT.PAIRES_MAX, TT.JOURNAL = vieux
                os.environ.pop('TABLEAU_COFFRE_LOCAL')
                os.environ.pop('TABLEAU_FORCER')
            complet = json.load(open(os.path.join(d, 'site/algo/tableau_ao.json'), encoding='utf-8'))
            public = json.load(open(os.path.join(d, 'site/algo/tableau_ao_libre.json'), encoding='utf-8'))
            self.assertEqual(complet['circuits']['ATP']['statut'], 'pret')
            self.assertEqual(len(complet['circuits']['WTA']['joueurs']), 128)
            self.assertEqual(len(public['circuits']['ATP']['joueurs']), 3)
            self.assertTrue(os.path.exists(os.path.join(d, 'prive/tableau/ao-2027_rencontres.json')))
            self.assertFalse(os.path.exists(os.path.join(RACINE, 'algo', 'tableau_ao.json')))


class Garde(unittest.TestCase):
    def test_source(self):
        s = open(os.path.join(RACINE, 'simulateur', 'tableau_tournoi.py'), encoding='utf-8').read()
        for mot in ('marché', 'pinnacle', 'cote', 'historique' + '/feuilles', 'workers.dev'):
            self.assertNotIn(mot, s.lower())
        self.assertIn("m.get('combinaison')", s)                   # le % affiché sur les pages de match
        self.assertIn('RIEN NE CHANGE DANS L\'ALGO', s)


if __name__ == '__main__':
    unittest.main()


class Page(unittest.TestCase):
    def test_section_de_la_page_du_grand_chelem(self):
        sys.path.insert(0, os.path.join(RACINE, 'scripts'))
        import pages_seo as P

        class S_:
            matchs, a_venir, slugs_j = [], [], {}

            def lien_j(self, n, L):
                return n
        g = P.GRANDS_CHELEMS[0]
        self.assertEqual(g['tableau'], '/tableau_ao.json')
        for L, mot in (('fr', 'Le tournoi simulé en entier'), ('en', 'The whole tournament simulated')):
            h = P.page_grand_chelem(g, S_(), L, '2026-11-29')
            self.assertIn(mot, h)
            self.assertIn('id="gc-sim" data-src="/tableau_ao.json"', h)
            self.assertIn("r.headers.get('X-Acces')==='plus'", h)
            self.assertIn("credentials:'same-origin'", h)
        self.assertIn('vers le 15 janvier', P.page_grand_chelem(g, S_(), 'fr', '2026-11-29'))
        # le top 3 public ne montre que les chances de titre ; le tableau tour par tour seulement avec Plus
        self.assertIn("b.joueurs.slice(0,3)", P.GC_SIM_JS)
        self.assertIn("if(plus){", P.GC_SIM_JS)

    def test_etape_du_workflow(self):
        y = open(os.path.join(RACINE, '.github', 'workflows', 'pronostics_quotidien.yml'), encoding='utf-8').read()
        self.assertIn('python simulateur/tableau_tournoi.py .', y)
        i = y.index('python simulateur/tableau_tournoi.py .')
        self.assertLess(y.index('python simulateur/pronostics_du_jour.py .'), i)
        self.assertNotIn('tableau_ao', y[y.index('- name: Publier'):])     # jamais commité
