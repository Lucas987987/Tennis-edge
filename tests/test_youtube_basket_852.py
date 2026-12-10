"""852 : la vidéo basket du matin en Short YouTube (basket/youtube_basket.py) et le choix du match du jour.

Règle : une fois par jour et par match ; sans secrets ou sans coffre, rien ; ni cote ni conseil ; la nuit NBA compte
pour le jour qui commence (matchs dans les 20 h)."""
import datetime as dt
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'basket'))
import youtube_basket as Y  # noqa: E402
import video_basket as V  # noqa: E402

WF = open(os.path.join(RACINE, '.github', 'workflows', 'basket_video.yml'), encoding='utf-8').read()
SECRETS = {'YT_CLIENT_ID': 'a', 'YT_CLIENT_SECRET': 'b', 'YT_REFRESH_TOKEN': 'c'}


class Coffre:
    def __init__(self):
        self.d = {}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v):
        self.d[k] = v


def test_metadonnees():
    m = Y.metadonnees('E2026_142', 'Anadolu Efes – Valence', 'EuroLeague')
    assert m['snippet']['title'] == "Anadolu Efes – Valence : l'algo rejoue le match 🏀 #Shorts"
    assert 'https://gamesetalgo.com/basket/match/e2026-142?source=youtube' in m['snippet']['description']
    assert Y.lien('N2026_401937107') == 'https://gamesetalgo.com/basket?comp=N&source=youtube'
    texte = (m['snippet']['title'] + m['snippet']['description']).lower()
    assert 'co' + 'te' not in texte.replace('cote juste', '') and 'mar' + 'ché' not in texte and 'pin' + 'nacle' not in texte
    assert len(Y.titre('A' * 120)) <= 100


def test_une_fois_par_jour(tmp_path):
    f = tmp_path / 'v.mp4'
    f.write_bytes(b'x' * 10)
    cf, envois = Coffre(), []
    poster = lambda c, m: envois.append(m) or 'ID1'  # noqa: E731
    t = dt.datetime(2026, 12, 11, 10, 0, tzinfo=dt.timezone.utc)
    assert Y.main(['', str(f), 'E2026_142', 'A – B', 'EuroLeague'], SECRETS, cf, t, poster) == 0
    assert len(envois) == 1 and json.loads(cf.d[Y.CLE_ETAT])['id'] == 'E2026_142'
    Y.main(['', str(f), 'E2026_143', 'C – D', 'EuroLeague'], SECRETS, cf, t, poster)       # même jour : rien
    assert len(envois) == 1
    Y.main(['', str(f), 'E2026_150', 'E – F', 'EuroLeague'], {}, cf, t + dt.timedelta(days=1), poster)   # sans secrets : rien
    assert len(envois) == 1


def test_la_nuit_nba_compte_pour_le_jour():
    m = {'id': 'N2026_1', 'comp': 'N', 'statut': 'a_venir', 'debut': '2026-12-12T00:30Z', 'p_dom': 55.0, 'score_dom': 110.0, 'score_ext': 108.0}
    loin = dict(m, id='E2026_9', comp='E', debut='2026-12-15T19:00Z')
    assert V.choisir([{'matchs': [loin, m]}], None, dt.datetime(2026, 12, 11, 9, 7, tzinfo=dt.timezone.utc))['id'] == 'N2026_1'


def test_workflow_youtube():
    assert 'youtube:' in WF and 'basket/youtube_basket.py "videos/basket_${ID}_fr.mp4"' in WF
    assert "if: inputs.youtube && inputs.joueur == ''" in WF and 'continue-on-error: true' in WF
    assert '/scripts/publier_youtube.py' in WF and '/basket/youtube_basket.py' in WF
