# -*- coding: utf-8 -*-
"""Paquet 699 — la vidéo courte du match du jour en Short YouTube : une fois par jour, jamais sans secrets, jamais de cote."""
import datetime as dt
import json
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import publier_youtube as Y  # noqa: E402

ENV = {'YT_CLIENT_ID': 'i', 'YT_CLIENT_SECRET': 's', 'YT_REFRESH_TOKEN': 'r'}


class CF:
    def __init__(self):
        self.m = {}

    def get(self, k):
        return self.m.get(k)

    def put(self, k, v):
        self.m[k] = v


def test_titre_et_description():
    t = Y.titre('Carlos Maria Zarate – Matt Kuhar', 'ATP Challenger Temuco')
    assert t == "Carlos Maria Zarate – Matt Kuhar : l'algo a simulé le match 20 000 fois 🎾 #Shorts" and len(t) <= 100
    assert len(Y.titre('A' * 60 + ' – ' + 'B' * 60)) <= 100
    m = Y.metadonnees('2026-12-05_a_b', 'Aa Bb – Cc Dd', 'ATP Challenger X')
    d = m['snippet']['description']
    assert 'https://gamesetalgo.com/match/2026-12-05_a_b?source=youtube' in d and 'Aucun conseil de pari.' in d
    assert m['status'] == {'privacyStatus': 'public', 'selfDeclaredMadeForKids': False, 'embeddable': True}
    assert m['snippet']['categoryId'] == '17'
    assert not re.search(r'\b(cotes?|marché|value|mise)\b', m['snippet']['title'] + d, re.I)


def test_une_fois_par_jour_et_jamais_sans_secrets(tmp_path):
    v = tmp_path / 'v.mp4'
    v.write_bytes(b'x' * 10)
    cf, envois = CF(), []
    poster = lambda c, m: envois.append(m) or 'abc123'  # noqa: E731
    t = dt.datetime(2026, 12, 5, 7, 30, tzinfo=dt.timezone.utc)
    assert Y.main(['x', str(v), 'u1', 'A – B', 'T'], environ={}, cf=cf, maintenant=t, poster=poster) == 0 and not envois
    assert Y.main(['x', str(v), 'u1', 'A – B', 'T'], environ=ENV, cf=cf, maintenant=t, poster=poster) == 0 and len(envois) == 1
    assert json.loads(cf.m[Y.CLE_ETAT]) == {'jour': '2026-12-05', 'uid': 'u1', 'id': 'abc123'}
    Y.main(['x', str(v), 'u2', 'C – D', 'T'], environ=ENV, cf=cf, maintenant=t, poster=poster)   # même jour : rien
    Y.main(['x', str(v), 'u1', 'A – B', 'T'], environ=ENV, cf=cf, maintenant=t + dt.timedelta(days=1), poster=poster)   # même match : rien
    assert len(envois) == 1
    def panne(c, m):
        raise OSError('réseau')
    assert Y.main(['x', str(v), 'u3', 'E – F', 'T'], environ=ENV, cf=CF(), maintenant=t, poster=panne) == 0   # jamais bloquant


def test_workflow():
    w = (R / '.github' / 'workflows' / 'video_simulation.yml').read_text(encoding='utf-8')
    assert '/scripts/publier_youtube.py' in w and '- name: Publier sur YouTube (Short)' in w
    assert "matrix.lang == 'fr' && matrix.duree == 'courte'" in w and 'continue-on-error: true' in w
    assert 'YT_REFRESH_TOKEN: ${{ secrets.YT_REFRESH_TOKEN }}' in w
    assert 'run: python scripts/publier_youtube.py videos/simulation_courte_fr.mp4 "$UID_MDJ" "$TITRE" "$TOURNOI"' in w
    assert 'f.write(f"uid={uid if m else \'\'}\\n")' in w


def test_adresse_en_fin_de_video_700():
    w = (R / '.github' / 'workflows' / 'video_simulation.yml').read_text(encoding='utf-8')
    assert "${{ (github.event_name != 'workflow_dispatch' || inputs.adresse) && '--adresse' || '' }}" in w
    i = w.index('      adresse:')
    assert 'default: true' in w[i:i + 250]


def test_plus_de_cron_github_le_worker_lance_701():
    w = (R / '.github' / 'workflows' / 'video_simulation.yml').read_text(encoding='utf-8')
    assert "cron: '5 7 * * *'" not in w and 'repository_dispatch:' in w
    js = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert js.count('videoDuMatin(env).catch(() => null)') == 2
