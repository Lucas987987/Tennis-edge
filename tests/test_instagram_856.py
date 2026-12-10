"""856 : la vidéo du jour en Reel Instagram (scripts/publier_instagram.py), tennis et basket.

Règle : une fois par jour et par sport ; sans secrets ou sans coffre, rien ; la vidéo est posée au coffre et servie par
le worker (/reels/<sport>.mp4) ; conteneur → traitement → publication ; jamais le jeton dans le journal ; légende sans
mot interdit."""
import datetime as dt
import json
import os
import re
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'scripts'))
import publier_instagram as PI  # noqa: E402

SECRETS = {'IG_TOKEN': 'JETON-SECRET', 'IG_USER_ID': '178'}


class Coffre:
    def __init__(self):
        self.d = {}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v, content_type=None):
        self.d[k] = v


def test_parcours_de_l_api():
    appels = []
    etats = iter(['IN_PROGRESS', 'FINISHED'])

    def api(m, url, p):
        appels.append((m, url.split('/v21.0/')[0], url.split('/v21.0/')[1], dict(p)))
        if url.endswith('/178/media') and 'graph.facebook.com' in url:
            return 400, {'error': {'code': 190, 'type': 'OAuthException'}}   # jeton Instagram : l'autre hôte
        if url.endswith('/178/media'):
            return 200, {'id': 'C1'}
        if url.endswith('/C1'):
            return 200, {'status_code': next(etats)}
        if url.endswith('/media_publish'):
            return 200, {'id': 'R9'}
        return 404, {}
    assert PI.publier('https://gamesetalgo.com/reels/tennis.mp4', 'L', 'J', '178', api=api, dormir=lambda s: None) == 'R9'
    assert appels[1][1] == 'https://graph.instagram.com' and appels[1][3]['media_type'] == 'REELS'
    assert appels[-1][3] == {'creation_id': 'C1', 'access_token': 'J'}


def test_une_fois_par_jour_et_sans_jeton_dans_le_journal(tmp_path, capsys):
    f = tmp_path / 'v.mp4'
    f.write_bytes(b'x' * 10)
    cf, envois = Coffre(), []
    t = dt.datetime(2026, 12, 11, 9, 0, tzinfo=dt.timezone.utc)
    poster = lambda u, l: envois.append((u, l)) or 'R1'  # noqa: E731
    assert PI.main(['', str(f), 'basket', 'E2026_150', 'Olympiacos – ASVEL', 'EuroLeague'], SECRETS, cf, t, poster) == 0
    assert cf.d['site/algo/reels/basket.mp4'] == b'x' * 10 and envois[0][0].startswith('https://gamesetalgo.com/reels/basket.mp4?v=')
    assert json.loads(cf.d['prive/video/instagram_basket.json'])['reel'] == 'R1'
    PI.main(['', str(f), 'basket', 'E2026_151', 'A – B', 'EuroLeague'], SECRETS, cf, t, poster)          # même jour : rien
    assert len(envois) == 1
    PI.main(['', str(f), 'tennis', 'uid1', 'Sinner – Alcaraz', 'Australian Open'], SECRETS, cf, t, poster)   # l'autre sport : oui
    assert len(envois) == 2 and 'gamesetalgo.com (lien en bio)' in envois[1][1]
    PI.main(['', str(f), 'tennis', 'uid2', 'A – B', ''], {}, Coffre(), t, poster)                         # sans secrets : rien
    assert len(envois) == 2
    def casse(u, l):
        raise OSError('https://graph.facebook.com/x?access_token=JETON-SECRET')
    PI.main(['', str(f), 'tennis', 'uid3', 'A – B', ''], SECRETS, Coffre(), t, casse)
    assert 'JETON-SECRET' not in capsys.readouterr().out


def test_legendes():
    for l in (PI.legende_tennis('Sinner – Alcaraz', 'Australian Open', 'u'), PI.legende_basket('Paris Basketball – Real Madrid', 'EuroLeague', 'E')):
        assert not PI.MOTS_INTERDITS.search(l) and len(l) <= PI.LEGENDE_MAX
    assert PI.MOTS_INTERDITS.search('un pa' + 'ri sûr') and not PI.MOTS_INTERDITS.search('Paris Basketball')


def test_worker_et_workflows():
    w = open(os.path.join(RACINE, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    rx = re.search(r'export const REELS = /(.+)/;', w).group(1).replace('\\/', '/')
    assert re.match(rx, '/reels/tennis.mp4') and re.match(rx, '/reels/basket.mp4') and not re.match(rx, '/reels/../x.mp4')
    assert "TYPES.mp4 = 'video/mp4';" in w and "ext === 'mp4' ? 'no-store'" in w
    for f, arg in (('video_simulation.yml', 'videos/simulation_courte_fr.mp4 tennis'), ('basket_video.yml', '"videos/basket_${ID}_fr.mp4" basket')):
        y = open(os.path.join(RACINE, '.github', 'workflows', f), encoding='utf-8').read()
        assert '- name: Publier sur Instagram (Reel)' in y and f'python scripts/publier_instagram.py {arg}' in y
        assert 'IG_TOKEN: ${{ secrets.IG_TOKEN }}' in y and '/scripts/publier_instagram.py' in y and 'echo "$IG' not in y
