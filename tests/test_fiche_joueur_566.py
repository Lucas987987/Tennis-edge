"""566 (Lucas : « fais la même pour toutes les fiches et tous les sports ») : la fiche joueur du tennis — bandeau
(classement, saison, surface, bilan analysé, bouton Suivre), prochain match et forme en pastilles, barres annoncé /
réel et cartes par surface, profil de la saison en mini-barres (le reste se déplie), matchs en lignes, face-à-face."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as PS  # noqa: E402
import profils_saison as PSA  # noqa: E402


def _m(i, adv, g='home', surface='Hard'):
    return {'uid': f'2026-11-{22 - i:02d}_aa_{i}', 'debut': f'2026-11-{22 - i:02d}T14:00', 'home': 'Aaa Bbb', 'away': adv,
            'tournoi': 'ATP Test', 'circuit': 'ATP', 'surface': surface, 'premier': {'combinaison': {'p_home': 0.66}},
            'reel': {'gagnant': g, 'score': '6-2 7-6', 'sets': '2-0'}}


def test_fiche_tennis(tmp_path, monkeypatch):
    monkeypatch.setattr(PS, 'PROFILS', {PSA.cle('Aaa Bbb'): {
        'an': 2026, 'tout': {'m': 20, 'v': 15, 'ps': 70, 'p1': 73, 'ac': 4.7, 'df': 2.1, 'bs': 68, 'bc': 45, 'tb': [3, 1]},
        'Hard': {'m': 14, 'v': 12, 'ps': 71, 'p1': 74, 'ac': 5.0, 'df': 2.0, 'bs': 66, 'bc': 44},
        'Clay': {'m': 6, 'v': 3, 'ps': 67, 'p1': 68, 'ac': 2.9, 'df': 2.7, 'bs': 70, 'bc': 51}, 'cl': {'rang': 3, 'meilleur': 1}}})
    ms = [_m(i, f'Xx{i % 3}', 'home' if i != 2 else 'away', 'Clay' if i == 5 else 'Hard') for i in range(8)]
    PS.construire({'matchs': ms}, str(tmp_path), maintenant='2026-11-29T12:00', bilans={}, donnees={})
    h = (tmp_path / 'joueur' / 'aaa-bbb.html').read_text(encoding='utf-8')
    for m in ('class="fj-id"', '🎾 ATP · classement 3 · meilleur 1', '<b>15-5</b><span>saison 2026</span>', '<b>Dur</b><span>12-2 sur dur</span>',
              '<b>7-1</b><span>matchs analysés</span>', 'class="fj-suivre"', 'data-fav-joueur="Aaa Bbb"', 'Prochain match',
              "Aucun match programmé pour l'instant.", 'class="fj-forme"', 'class="fj-duo fj-a"', 'class="fj-verdict',
              'class="fj-surf"', 'class="fj-dur"', '<details class="fj-plus">', '<ul class="fj-l">', 'class="fj-pc"'):
        assert m in h, m
    assert '<div class="Hard top">Dur 71 %' in h and '<div class="Clay top">Terre battue 70 %' in h   # la meilleure surface en gras
    assert '<div class="Hard top">Dur 2,0' in h                                                         # doubles fautes : la plus basse
    assert 'Ses face-à-face' in h and '/face-a-face/' in h
    en = (tmp_path / 'en' / 'joueur' / 'aaa-bbb.html').read_text(encoding='utf-8')
    for m in ('ATP · ranking 3 · best 1', '2026 season', 'Next match', 'Recent form', 'What the algo announced', 'Head-to-heads'):
        assert m in en, m
    bloc = h[h.index('id="performance"'):h.index('<h2>Ses matchs')]
    for mot in ('marché', 'Pinnacle', 'cote', 'pari', 'value'):
        assert mot not in bloc, mot
