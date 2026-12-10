# -*- coding: utf-8 -*-
"""Paquet 827 — bouton « Post X » sur les matchs de basket (administrateur seulement), sans réseau."""
import os
import re
import unittest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = open(os.path.join(RACINE, 'algo', 'basket.html'), encoding='utf-8').read()
BLOC = PAGE[PAGE.index('/* ------------------------------------------------------------------ 827'):PAGE.index('function rend() {')]


class TestBasketPostX827(unittest.TestCase):
    def test_reserve_administrateur(self):
        self.assertIn("fetch('/compte/api/moi'", BLOC)
        self.assertIn('if (o && o.admin) { ADMIN = true;', BLOC)
        self.assertIn("if (!ADMIN || m.p_dom == null) return '';", BLOC)
        self.assertIn("if (!ADMIN) return '';", BLOC)
        self.assertIn("if (!b || !ADMIN) return;", BLOC)

    def test_boutons_branches(self):
        self.assertIn('${tete}${pxBoutonsMatch(m)}', PAGE)
        self.assertIn('${carteTuto()}${pxBoutonsListe()}', PAGE)
        for mode in ('avant', 'resultat', 'jour', 'hier'):
            self.assertIn(f'data-px="{mode}"', BLOC)
        self.assertIn('https://x.com/intent/post?text=${encodeURIComponent(t)}', BLOC)
        self.assertIn('navigator.share({files: [f], text: texte})', BLOC)

    def test_aucun_mot_interdit_dans_les_textes(self):
        bloc = BLOC[:BLOC.index('const PX_INTERDIT')] + BLOC[BLOC.index("'i');", BLOC.index('const PX_INTERDIT')):]
        textes = ' '.join(re.findall(r"'[^'\n]*'|\"[^\"\n]*\"|`[^`]*`", bloc))
        for mot in ('cote', 'cotes', 'pari', 'parier', 'marché', 'marche', 'pinnacle', 'value', 'conseil', 'mise', 'bookmaker'):
            self.assertIsNone(re.search(r'(?<![\wÀ-ÿ.])' + mot + r'(?![\wÀ-ÿ])', textes, re.I), mot)
        self.assertNotIn('cj(', bloc)
        self.assertNotIn('${CJ}', bloc)

    def test_garde_fou(self):
        d = BLOC.index('const PX_INTERDIT')
        liste = BLOC[BLOC.index("['co'", d) + 1:BLOC.index('].join', d)]
        mots = [re.sub(r"'\s*\+\s*'", '', x).strip().strip("'") for x in re.split(r",\s*", liste)]
        r = re.compile(r'(?<![\wÀ-ÿ])(' + '|'.join(mots) + r')(?![\wÀ-ÿ])', re.I)
        for ok in ('la cote juste', 'un pari', 'le marché', 'les bookmakers'):
            self.assertTrue(r.search(ok), ok)
        self.assertFalse(r.search('Paris Basketball 21h00 (heure de Paris) · 75 % – 25 %'))
        self.assertIn('mot = t && (t.match(PX_INTERDIT)', BLOC)
        self.assertIn("${mot ? '' : `<a class=\"btn-px\" id=\"px-ouvrir\"", BLOC)

    def test_longueur_x_et_heure_de_paris(self):
        self.assertIn("pxLong(t) <= 280", BLOC)
        self.assertIn("timeZone: 'Europe/Paris'", BLOC)
        self.assertIn("'x'.repeat(23)", BLOC)
        self.assertIn("'comp=N&'", BLOC)

    def test_direct_ne_ferme_pas_la_zone(self):
        self.assertIn("querySelector('input:focus,select:focus,.tuto-cadre') && !pxOuverte()) rend();", PAGE)


if __name__ == '__main__':
    unittest.main()


class TestBasketPostX830(unittest.TestCase):
    """830 (Lucas : « trop fade ») : accroches, le plus net, le plus serré, le joueur à suivre, le duel, le verdict d'abord."""
    def test_accroches(self):
        for x in ("function pxQuand(m)", "'cette nuit'", "'ce soir'", "duel ultra serré", "grand favori", "⭐ Le duel : ",
                  "💪 Le plus net : ", "⚖️ Le plus serré : ", "⭐ À suivre : ", "matchs passés à l'algo", "`✅ VU JUSTE · ", "`❌ RATÉ · "):
            self.assertIn(x, BLOC, x)

    def test_toujours_sous_280(self):
        self.assertIn('if (M.length === 1) return pxAvant(M[0], court);', BLOC)
        self.assertGreaterEqual(BLOC.count('pxPremier(['), 4)
        self.assertGreaterEqual(BLOC.count('pxLong(t) <= 280'), 1)

    def test_noms_eurocup(self):
        # 849 : la table des noms usuels est commune au site et aux posts (NOMS_USUELS, en tête de la page)
        self.assertIn("const pxNom = e => nq(e && e.nom);", BLOC)
        self.assertIn("[/JL BOURG/, 'Bourg-en-Bresse']", PAGE)
        self.assertIn(".replace(/-(En|De|La|Le|Sur|Sous|Lès|Les)-/g, x => x.toLowerCase())", PAGE)
