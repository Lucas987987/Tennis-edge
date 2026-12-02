"""Paquet 271 : un match commencé depuis plus de 3 h et absent du direct va dans « Matchs terminés » (replié)."""
import re
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / 'algo' / 'index.html').read_text(encoding='utf-8')


class Terminees(unittest.TestCase):
    def test_trois_heures_sans_direct(self):
        self.assertIn("|| (!LIVE.par_uid[m.uid] && Date.now() - utc(m.debut).getTime() > 3 * 3600e3);", HTML)

    def test_onglets_634(self):
        # 634 : le groupe replié « Matchs terminés » au-dessus des matchs à venir est remplacé par trois onglets
        self.assertIn('data-statut="venir"', HTML)
        self.assertIn('data-statut="live"', HTML)
        self.assertIn('data-statut="fini"', HTML)
        self.assertNotIn('<li class="finished-group">', HTML)
        self.assertNotIn('data-circuit="LIVE"', HTML)
        self.assertIn("const enDirect = m => !!LIVE.par_uid[m.uid] && !estTermine(m);", HTML)
        self.assertIn("termines = tous.filter(estTermine).sort((a,b) => utc(b.debut) - utc(a.debut))", HTML)
        self.assertIn("st_venir:n=>`À venir (${n})`", HTML)
        self.assertIn("jour_auj:'Aujourd’hui', jour_dem:'Demain'", HTML)

    def test_match_du_jour_en_carte_sur_telephone_634(self):
        self.assertIn("if (estJour && !mdjDeplie && !demande && ECRAN_ETROIT() && m.p_home != null){", HTML)
        self.assertIn('data-mdjc="sim"', HTML)
        self.assertIn("mdjDeplie = false; if (id) ouvrirMatch(id);", HTML)


    def test_journal_replie_par_defaut(self):
        self.assertIn('<details class="jc-pli"${ouvert?\' open\':\'\'}>', HTML)
        self.assertIn("const ouvert = !!el.querySelector('details.jc-pli[open]');", HTML)

    def test_cartes_et_saison_en_tiroirs_635(self):
        self.assertIn("faits.cartes = enveloppe(el, 'cartes', t('cj_titre'),", HTML)
        self.assertIn("enveloppe(el, 'saison', t('ps_titre', utc(m.debut).getFullYear()))", HTML)
        self.assertIn("let cur = faits.cartes || f.querySelector('.duelx');", HTML)


if __name__ == '__main__':
    unittest.main()
