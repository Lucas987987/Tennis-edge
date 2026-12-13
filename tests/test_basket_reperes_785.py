"""785 : fiche joueur « 🎯 Ses repères » (10 derniers matchs, au moins N sur 10, régularité, tendance) et profil affiché."""
import pathlib
import re

R = pathlib.Path(__file__).resolve().parents[1]
B = (R / 'algo/basket.html').read_text(encoding='utf-8')
P = (R / 'basket/previsions.py').read_text(encoding='utf-8')


def test_carte_reperes():
    # 935 : les 10 derniers matchs et les seuils sont passés dans « 📈 Match par match » ; ici, régularité et tendance
    assert 'function reperes(P, k, s)' in B and '${noteCarte(P, compJ, ctx)}${reperes(P, k, s)}${clair}' in B
    assert "tous.slice(0, 10)" in B and "🎯 Régularité et tendance" in B
    assert "cv < 0.25" in B and "cv < 0.4" in B and "cv < 0.6" in B
    assert "tous.slice(0, 5)" in B and "tous.slice(5, 20)" in B
    assert ".rps{display:grid;grid-template-columns:repeat(10,1fr)" in B and '.rp.atteint{' in B


def test_reperes_descriptifs():
    # écrit sur la page : ils décrivent, ils ne prédisent pas ; pas de vocabulaire de pari
    assert "ils décrivent, ils ne prédisent pas à eux seuls" in B and "they describe, they don't predict on their own" in B
    corps = B[B.index('function reperes('):B.index('function vueJoueur(')]
    for mot in ('cote', 'pari', 'marché', 'value', 'odds', 'bet'):
        assert not re.search(r'\b' + mot + r'\b', corps, re.I), mot


def test_profils_affiches():
    assert "const PROFILS_EN = {" in B and "libProfil(P.profil)" in B and "libProfil(j.profil)" in B
    for nom in ('joueur de devoir', 'pivot contreur', 'shooteur à 3 points', 'meneur passeur', 'leader offensif'):
        assert f"'{nom}'" in B
    assert 'def profils_joueurs(M, saison)' in P and "joueurs[f'{comp}:{pid}']['profil'] = PRO[(comp, pid)]" in P


def test_seuils_reperes():
    # même règle que la page : pas de 5 au-dessus de 12, de 2 au-dessus de 5, sinon 1
    def seuils(base):
        pas = 5 if base >= 12 else 2 if base >= 5 else 1
        t1 = max(pas, (base // pas) * pas)
        return [x for x in (t1 - pas, t1, t1 + pas) if x > 0]
    assert seuils(16.8) == [10, 15, 20]
    assert seuils(6.3) == [4, 6, 8]
    assert seuils(0.4) == [1, 2]
    assert "pas = base >= 12 ? 5 : base >= 5 ? 2 : 1" in B


def test_minutes_et_rendement_803():
    # 803 (Lucas : « a-t-il moins marqué parce qu'il a moins joué, ou parce qu'il était moins bon ? »)
    assert "const im = iStat('minutes'), mins = (P ? P.jeux : []).map(g => g[3 + im]), parMin = k !== 'minutes';" in B
    assert "pour 10 minutes jouées" in B and "per 10 minutes played" in B
    assert "surtout de son temps de jeu" in B and "surtout de son rendement par minute" in B
    assert "mostly from his playing time" in B and "mostly from his output per minute" in B
    assert "${tps}" in B and ".rp small{" in B
