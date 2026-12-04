"""Paquet 696 — ligues privées de l'Arena : la page (textes FR/EN, règlement, invitation, statistiques)."""
import re
from pathlib import Path

R = Path(__file__).resolve().parents[1]
A = (R / 'algo' / 'arena.html').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')


def test_panneaux_et_invitation():
    for id_ in ('id="ligues"', 'id="ligue-recu"'):
        assert id_ in A, id_
    assert 'rendLigues();' in A and 'rendLigueRecu();' in A and 'ligueRecue();' in A
    assert "ligue='+c+'&source=ligue" in A                       # le lien d'invitation porte sa provenance
    assert "api('ligue?code='+x.c)" in A


def test_textes_dans_les_deux_langues():
    for cle in ('lgT', 'lgTxt', 'lgCreer', 'lgRejoindre', 'lgInviter', 'lgQuitter', 'lgNote', 'lgMsg', 'lgRGo', 'lgRCompte'):
        assert A.count(cle + ':') == 2, cle
    for e in ('nom_ligue', 'ligues_max', 'ligue_pleine'):
        assert A.count(e + ":'") == 2, e


def test_reglement_et_vocabulaire():
    assert 'Ligues privées : tout joueur peut créer une ligue' in A and 'Private leagues: any player can create a league' in A
    assert 'Version du 04/12/2026.' in A
    bloc = A[A.index("lgT:'Mes"):A.index("lgRPleine:'Cette")]
    for mot in ('cote', 'pari', 'marché', 'value'):
        assert not re.search(r'\b' + mot + r'\b', bloc, re.I), mot


def test_evenements_declares():
    for ev in ('arena_ligue_creee', 'arena_ligue_rejointe', 'arena_ligue_quittee', 'arena_ligue_partage', 'arena_ligue_ouverte'):
        assert ev in A and V.count("'" + ev + "'") == 1 and (ev + ':') in V, ev
    assert "'#ligue': 'invitations de ligue (Arena)'" in V
