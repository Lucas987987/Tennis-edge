"""1022 : le post du matin NBA (les matchs offerts de la nuit + le bilan de la nuit dernière) — brouillons X et Telegram
au Telegram privé, une fois par jour, en rodage dit, jamais de prix ni de conseil."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import post_offerts as P  # noqa: E402

UTC = dt.timezone.utc
MATIN = dt.datetime(2026, 12, 16, 7, 5, tzinfo=UTC)               # 8 h 05 à Paris


def J(nom, pts):
    return {'id': 'N:' + nom, 'nom': nom, 's': {'points': [pts, pts - 5, pts + 6, 1]}}


def M(i, debut, dom, ext, p=60.0, statut='a_venir', **kw):
    return {'id': i, 'comp': 'N', 'debut': debut, 'p_dom': p, 'score_dom': 118.0, 'score_ext': 112.0, 'statut': statut,
            'dom': {'code': dom[:3], 'nom': dom}, 'ext': {'code': ext[:3], 'nom': ext},
            'joueurs': {'dom': [J('JAMES, LEBRON', 24.1), J('DONCIC, LUKA', 31.2)], 'ext': [J('TATUM, JAYSON', 27.0)]}, **kw}


def doc(genere='2026-12-16T05:10:00+00:00'):
    return {'genere_le': genere, 'en_rodage': True,
            'bilan_direct': {'depuis': '2026-12-08', 'N': {'n': 40, 'ok': 23}},
            'matchs': [M('n1', '2026-12-17T00:30Z', 'Los Angeles Lakers', 'Boston Celtics', 54.0, offert=True),
                       M('n2', '2026-12-17T03:00Z', 'Golden State Warriors', 'Denver Nuggets', 41.0, offert=True),
                       M('n3', '2026-12-17T01:00Z', 'Miami Heat', 'New York Knicks', 50.0),                        # pas offert
                       M('n4', '2026-12-18T01:00Z', 'Utah Jazz', 'Phoenix Suns', 50.0, offert=True),               # dans plus de 24 h
                       M('v1', '2026-12-16T00:30Z', 'A', 'B', 99.0, 'termine', pd=110, pe=100, p_publie=62.0),
                       M('v2', '2026-12-16T02:00Z', 'C', 'D', 99.0, 'termine', pd=100, pe=104, p_publie=58.0),
                       M('v3', '2026-12-16T03:00Z', 'E', 'F', 99.0, 'termine', pd=100, pe=104),                    # sans % publié
                       M('v0', '2026-12-14T02:00Z', 'G', 'H', 60.0, 'termine', pd=100, pe=90, p_publie=60.0)]}    # trop ancien


class CF:
    def __init__(self, d=None):
        self.m = {}
        if d is not None:
            self.m[P.CLE_DOC_NBA] = json.dumps(d).encode()

    def get(self, k):
        return self.m.get(k)

    def put(self, k, v, **kw):
        self.m[k] = v


def test_post_x_nba():
    x = P.post_x_nba(doc(), MATIN)
    assert x.startswith('🏀 NBA · les 2 matchs offerts de la nuit')
    assert '1 h 30 · Lakers 54 % – 46 % Celtics' in x                       # heure de Paris, noms courts
    assert '4 h 00 · Warriors 41 % – 59 % Nuggets' in x
    assert 'Heat' not in x and 'Jazz' not in x                              # ni le non offert, ni celui à plus de 24 h
    assert 'La nuit dernière : 1 vainqueur trouvé sur 2.' in x             # % publiés seulement, 24 h avant le post
    assert x.endswith('https://gamesetalgo.com/nba')
    assert P.longueur_x(x) <= 280 and not P.mots_interdits(x)


def test_post_telegram_nba_dit_le_rodage():
    t = P.post_telegram_nba(doc(), MATIN)
    assert 'Los Angeles Lakers – Boston Celtics' in t
    assert "L'algo : Los Angeles Lakers à 54 %" in t
    assert 'Cette nuit · 1 h 30 (heure de Paris)' in t
    assert "🧪 L'algo NBA est en rodage : depuis le lancement, 23 vainqueurs trouvés sur 40." in t
    assert 'Luka Doncic' in t and not P.mots_interdits(t)


def test_passage_une_fois_par_jour():
    cf, envoyes = CF(doc()), []
    ok = lambda t: envoyes.append(t) or True  # noqa: E731
    assert P.passage_nba(cf, MATIN, envoyer=ok, journal=lambda *_: None) == 'envoye'
    assert len(envoyes) == 2 and 'En réponse sous ton post' in envoyes[0]   # le lien part en réponse sur X
    assert 'qui gagne cette nuit' in envoyes[0]
    assert P.passage_nba(cf, MATIN + dt.timedelta(hours=1), envoyer=ok, journal=lambda *_: None) == 'deja'
    assert json.loads(cf.m[P.CLE_ETAT_NBA])['jour'] == '2026-12-16'
    assert P.CLE_DOC not in cf.m                                           # le post Europe n'est pas touché


def test_attente_tot_et_rien():
    j = lambda *_: None  # noqa: E731
    assert P.passage_nba(CF(doc()), dt.datetime(2026, 12, 16, 6, 0, tzinfo=UTC), envoyer=lambda t: True, journal=j) == 'tot'
    assert P.passage_nba(CF(doc('2026-12-15T05:00:00+00:00')), MATIN, envoyer=lambda t: True, journal=j) == 'attente'
    vide = doc()
    vide['matchs'] = []
    assert P.passage_nba(CF(vide), MATIN, envoyer=lambda t: True, journal=j) == 'rien'


def test_workflow_lance_le_post_nba():
    w = (R / '.github' / 'workflows' / 'basket_post_matin.yml').read_text(encoding='utf-8')
    assert 'python basket/post_offerts.py --nba' in w
    assert 'if: always()' in w
