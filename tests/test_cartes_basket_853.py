"""853 : une image de partage par match basket (Europe et NBA), comme le tennis (537).

Règle : un match à venir n'a jamais de % sur sa carte ; un match joué des 3 derniers jours montre le % PUBLIÉ avant le
match et le vainqueur ; plus ancien : l'image générique ; une image n'est renvoyée au coffre que si elle a changé."""
import datetime as dt
import os
import re
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'basket'))
import cartes_basket as CB  # noqa: E402

AUJ = dt.date(2026, 12, 11)


def joue(mid, jour, pd, pe):
    return {'id': mid, 'comp': 'E', 'date': jour, 'heure': '20:45', 'nom_dom': 'Olympiacos', 'nom_ext': 'ASVEL', 'pd': pd, 'pe': pe}


def test_regles_des_cartes():
    J = [joue('e2026-150', dt.date(2026, 12, 10), 90, 80), joue('e2026-100', dt.date(2026, 11, 20), 70, 80), joue('e2026-151', dt.date(2026, 12, 9), 70, 80)]
    V = [dict(joue('e2026-160', dt.date(2026, 12, 12), None, None), offert=True)]
    S = CB.specs(J, V, {'e2026-150': 93.6, 'e2026-160': 60.0}, AUJ, 'basket')
    assert ('fr', 'e2026-100') not in S                                       # trop ancien : l'image générique
    a = S[('fr', 'e2026-150')]
    assert a['p'] == 0.936 and a['gagnant'] == 'home' and a['chemin'] == 'partage/basket/e2026-150.png'
    assert a['sous'] == 'EuroLeague · jeudi 10 décembre · 20h45' and a['etiquette'] == 'BASKET · EUROLEAGUE'
    assert S[('fr', 'e2026-151')]['p'] is None and S[('fr', 'e2026-151')]['gagnant'] is None    # joué sans % publié
    assert S[('fr', 'e2026-160')]['p'] is None                                 # à venir : jamais de %, même offert
    assert S[('en', 'e2026-150')]['chemin'] == 'en/partage/basket/e2026-150.png'
    assert S[('en', 'e2026-150')]['sous'] == 'EuroLeague · Thursday, December 10 · 20:45'


def test_les_pages_annoncent_leur_image():
    S = CB.specs([joue('e2026-150', dt.date(2026, 12, 10), 90, 80)], [], {}, AUJ, 'basket')
    pages = {'basket/match/e2026-150.html': f'<meta property="og:image" content="{CB.GENERIQUE}"> "image": ["{CB.GENERIQUE}"]',
             'en/basket/match/e2026-150.html': f'<meta property="og:image" content="{CB.GENERIQUE}">',
             'basket/equipes.html': f'<meta property="og:image" content="{CB.GENERIQUE}">'}
    CB.appliquer(pages, S, 'basket')
    assert pages['basket/match/e2026-150.html'].count('https://gamesetalgo.com/partage/basket/e2026-150.png') == 2
    assert 'https://gamesetalgo.com/en/partage/basket/e2026-150.png' in pages['en/basket/match/e2026-150.html']
    assert CB.GENERIQUE in pages['basket/equipes.html']


class Coffre:
    def __init__(self):
        self.d, self.puts = {}, 0

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v, content_type=None):
        self.d[k] = v
        self.puts += 1


def test_envoi_seulement_si_change():
    cf = Coffre()
    assert CB.publier(cf, {'partage/basket/a.png': b'1', 'partage/basket/b.png': b'2'}, 'prive/basket/cartes.json', journal=lambda *_: None) == 2
    assert CB.publier(cf, {'partage/basket/a.png': b'1', 'partage/basket/b.png': b'3'}, 'prive/basket/cartes.json', journal=lambda *_: None) == 1
    assert cf.d['site/algo/partage/basket/b.png'] == b'3'


def test_dessin_et_worker():
    if CB.disponible():
        S = CB.specs([joue('e2026-150', dt.date(2026, 12, 10), 90, 80)], [], {'e2026-150': 55.0}, AUJ, 'basket', langues=('fr',))
        img = CB.dessiner(S)
        assert img['partage/basket/e2026-150.png'][:8] == b'\x89PNG\r\n\x1a\n'
    w = open(os.path.join(RACINE, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    rx = re.search(r'export const PARTAGE_IMG = /(.+)/;', w).group(1).replace('\\/', '/')
    for c in ('/partage/basket/e2026-150.png', '/en/partage/nba/pelicans-warriors-2026-12-08.png', '/partage/match/x_y.png'):
        assert re.match(rx, c), c
    for f in ('basket_quotidien.yml', 'basket_nba_collecte.yml'):
        wf = open(os.path.join(RACINE, '.github', 'workflows', f), encoding='utf-8').read()
        assert 'pillow' in wf and '/scripts/images_partage.py' in wf and '/algo/polices/' in wf, f
