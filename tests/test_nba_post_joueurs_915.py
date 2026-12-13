"""915 : le brouillon X du soir, NBA — les joueurs des matchs OFFERTS de la nuit vus par l'algo (Telegram privé, une
fois par jour, jamais de prix ni de conseil, lien en réponse)."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'basket'))
import post_nba_joueurs as PJ  # noqa: E402

MAINTENANT = dt.datetime(2026, 12, 13, 17, 0, tzinfo=dt.timezone.utc)      # 18 h à Paris


def joueur(nom, pts, pra=None, td=None, incertain=False):
    j = {'id': 'N:' + nom, 'nom': nom, 's': {'points': [pts, pts - 8, pts + 9, 1]}}
    if pra is not None:
        j['c'] = {'pts_reb_pas': [pra, pra - 10, pra + 12, 1]}
    if td is not None:
        j['td'] = td
    if incertain:
        j['incertain'] = 1
    return j


def doc():
    return {'genere_le': '2026-12-13T15:40:00+00:00', 'matchs': [
        {'id': 'N1', 'offert': True, 'statut': 'a_venir', 'debut': '2026-12-14T00:30Z', 'dom': {'nom': 'Boston Celtics'},
         'ext': {'nom': 'Denver Nuggets'}, 'joueurs': {'dom': [joueur('Jayson Tatum', 26.4, 40.1, 3.1)],
                                                        'ext': [joueur('Nikola Jokic', 28.2, 50.3, 31.0), joueur('Jamal Murray', 30.0, incertain=True)]}},
        {'id': 'N2', 'offert': False, 'statut': 'a_venir', 'debut': '2026-12-14T01:00Z', 'dom': {'nom': 'Dallas Mavericks'},
         'ext': {'nom': 'Phoenix Suns'}, 'joueurs': {'dom': [joueur('Luka Doncic', 33.0)], 'ext': []}},
        {'id': 'N3', 'offert': True, 'statut': 'a_venir', 'debut': '2026-12-14T03:00Z', 'dom': {'nom': 'Los Angeles Lakers'},
         'ext': {'nom': 'Golden State Warriors'}, 'joueurs': {'dom': [joueur('LeBron James', 22.5, 38.0, 6.0)], 'ext': [joueur('Stephen Curry', 24.0)]}},
        {'id': 'N4', 'offert': True, 'statut': 'a_venir', 'debut': '2026-12-16T03:00Z', 'dom': {'nom': 'Miami Heat'},
         'ext': {'nom': 'New York Knicks'}, 'joueurs': {'dom': [joueur('Bam Adebayo', 40.0)], 'ext': []}}]}


def test_texte():
    t = PJ.texte(doc(), MAINTENANT)
    post, rep = PJ.PO.scinder_x(t, PJ.QUESTION)
    assert 'Jokic (Nuggets) : 28,2 pts · 50,3 pts+reb+pas' in post and 'Tatum (Celtics) : 26,4 pts' in post
    assert 'Curry (Warriors) : 24 pts' in post
    assert 'Murray' not in t and 'Doncic' not in t and 'Adebayo' not in t      # incertain, non offert, trop loin
    assert 'Triple-double le plus probable : Jokic 31 %' in post
    assert post.endswith(PJ.QUESTION) and 'http' not in post and 'gamesetalgo.com/basket?source=x' in rep
    assert PJ.PO.longueur_x(post) <= 280 and not PJ.PO.mots_interdits(t)


def test_trop_peu_de_joueurs():
    d = doc()
    d['matchs'] = d['matchs'][:2]
    d['matchs'][0]['joueurs']['ext'] = []
    assert PJ.texte(d, MAINTENANT) is None


class Coffre:
    def __init__(self, d):
        self.d = d

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v):
        self.d[k] = v


def test_passage_une_fois_par_jour():
    cf = Coffre({PJ.CLE_DOC: json.dumps(doc()).encode()})
    envois = []
    ok = lambda t: envois.append(t) or True
    assert PJ.passage(cf, MAINTENANT - dt.timedelta(hours=3), ok, lambda *_: None) == 'tot'
    assert PJ.passage(cf, MAINTENANT, ok, lambda *_: None) == 'envoye' and len(envois) == 1
    assert envois[0].startswith('📝 Brouillon X (NBA') and '↪️' in envois[0]
    assert PJ.passage(cf, MAINTENANT + dt.timedelta(hours=1), ok, lambda *_: None) == 'deja' and len(envois) == 1
    vieux = Coffre({PJ.CLE_DOC: json.dumps(dict(doc(), genere_le='2026-12-12T15:40:00+00:00')).encode()})
    assert PJ.passage(vieux, MAINTENANT, ok, lambda *_: None) == 'attente'


def test_workflow():
    w = (R / '.github' / 'workflows' / 'nba_post_joueurs.yml').read_text(encoding='utf-8')
    nom = w.split('\n', 1)[0]
    assert nom.startswith('name: ') and ': ' not in nom[len('name: '):]
    assert '/basket/nba/post_nba_joueurs.py' in w and '/basket/post_offerts.py' in w and 'python basket/nba/post_nba_joueurs.py' in w
