"""659 : la liste des matchs en quatre onglets — Aujourd'hui (par défaut), À venir (les jours suivants, avec les
séparateurs de jour), En direct, Terminés ; le nombre de matchs sous chaque nom."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
I = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def test_onglets_et_defaut():
    i = I.index('data-statut="auj" aria-selected="true"')
    assert i < I.index('data-statut="venir" aria-selected="false"') < I.index('data-statut="live" aria-selected') < I.index('data-statut="fini" aria-selected')
    assert "let statutListe = 'auj', statutChoisi = false" in I
    assert "if (!statutChoisi && statutListe === 'auj' && !duJour.length && apres.length) statutListe = 'venir';" in I
    assert "statutListe=b.dataset.statut; statutChoisi=true;" in I
    assert 'grid-template-columns:repeat(4,minmax(0,1fr))' in I


def test_repartition_et_textes():
    assert "statutListe === 'auj' ? rang(duJour)" in I and "[...new Set(apres.map(jourDe))]" in I
    assert "nb = { auj: duJour.length, venir: apres.length, live: direct.length, fini: termines.length }" in I
    assert "st_auj:n=>`Aujourd’hui (${n})`" in I and "st_auj:n=>`Today (${n})`" in I
    assert "vide_auj:'Plus de match à venir aujourd’hui" in I and "statutListe === 'auj' ? 'vide_auj'" in I
