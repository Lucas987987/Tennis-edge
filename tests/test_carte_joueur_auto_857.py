"""857 : la carte joueur du jour, automatique (le joueur le plus attendu du match du jour) → Telegram et Reel Instagram.

Règle : le plus attendu aux points du match choisi le matin, qui a déjà joué cette saison ; un incertain seulement s'il
n'y a personne d'autre ; une fois par jour sur Instagram (état à part : instagram_joueur)."""
import datetime as dt
import os
import re
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'basket'))
sys.path.insert(0, os.path.join(RACINE, 'scripts'))
import video_basket as V  # noqa: E402
import publier_instagram as PI  # noqa: E402

WF = open(os.path.join(RACINE, '.github', 'workflows', 'basket_video.yml'), encoding='utf-8').read()


def j(pid, pts, incertain=False):
    return {'id': pid, 'nom': 'X, Y', 's': {'points': [pts, 0, 0, 0]}, **({'incertain': True} if incertain else {})}


def test_joueur_du_match():
    docs = [{'joueurs': {'E:A': {'jeux': [[1]]}, 'E:B': {'jeux': [[1]]}, 'E:C': {'jeux': [[1]]}}}]
    m = {'joueurs': {'dom': [j('E:A', 14.0), j('E:Z', 30.0)], 'ext': [j('E:B', 22.0, incertain=True), j('E:C', 18.5)]}}
    assert V.joueur_du_match(docs, m) == 'E:C'                     # E:Z n'a pas joué cette saison, E:B incertain
    m2 = {'joueurs': {'dom': [j('E:B', 22.0, incertain=True)], 'ext': []}}
    assert V.joueur_du_match(docs, m2) == 'E:B'                    # personne d'autre : l'incertain
    assert V.joueur_du_match(docs, {'joueurs': {}}) is None


def test_instagram_joueur():
    l = PI.legende_joueur('Sasha Vezenkov (Olympiacos)', 'EuroLeague', 'E:P003469')
    assert l.startswith('🃏 Sasha Vezenkov (Olympiacos) · EuroLeague') and not PI.MOTS_INTERDITS.search(l)

    class Coffre(dict):
        def get(self, k):
            return dict.get(self, k)

        def put(self, k, v, content_type=None):
            self[k] = v
    cf, envois = Coffre(), []
    f = os.path.join(RACINE, 'tests', os.path.basename(__file__))
    PI.main(['', f, 'joueur', 'E:P003469', 'Sasha Vezenkov (Olympiacos)', 'EuroLeague'], {'IG_TOKEN': 'a', 'IG_USER_ID': 'b'}, cf,
            dt.datetime(2026, 12, 11, 9, tzinfo=dt.timezone.utc), lambda u, l: envois.append(u) or 'R')
    assert 'prive/video/instagram_joueur.json' in cf and 'site/algo/reels/joueur.mp4' in cf and '/reels/joueur.mp4' in envois[0]
    w = open(os.path.join(RACINE, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    rx = re.search(r'export const REELS = /(.+)/;', w).group(1).replace('\\/', '/')
    assert re.match(rx, '/reels/joueur.mp4')


def test_workflow():
    i, k = WF.index('- name: Carte joueur du jour'), WF.index('- name: Envoyer sur le Telegram privé')
    assert i < k                                                     # la carte part aussi sur Telegram
    assert '--joueur auto --lang fr' in WF and 'publier_instagram.py "$FICHIER" joueur "$JID"' in WF
    assert "if: steps.carte.outputs.joueur_fichier != ''" in WF
