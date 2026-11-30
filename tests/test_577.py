"""577 (Lucas : « un lien qui redirige vers le prochain match du joueur, s'il y a un match prévu ») : bouton bien
visible vers la page du prochain match sur la fiche joueur (tennis ; ping-pong et badminton : leurs propres tests)."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as P  # noqa: E402


class S_:
    a_venir = [{'uid': '2026-12-01_alejo_sanchez_quilez_oleksandr_ovcharenko', 'home': 'Alejo Sanchez Quilez',
                'away': 'Oleksandr Ovcharenko', 'tournoi': 'ATP Challenger Hersonissos 5', 'debut': '2026-12-01T09:00'}]


def test_bouton_vers_le_prochain_match():
    for L, mot in (('fr', 'Voir le match →'), ('en', 'See the match →')):
        h = P._prochain_fj('Alejo Sanchez Quilez', S_(), L)
        assert 'class="fj-voir"' in h and mot in h
        assert '/match/2026-12-01_alejo_sanchez_quilez_oleksandr_ovcharenko"' in h
        assert '%' not in h                                                    # jamais de % d'un match à venir
    assert 'fj-voir' not in P._prochain_fj('Personne', S_(), 'fr')
    assert '.fj-voir{' in P.CSS
