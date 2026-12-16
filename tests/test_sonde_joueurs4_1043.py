"""1043 — sonde 4 des lignes joueurs NBA : books, marchés, nom d'un playerId ; journal public sans nom ni prix."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import cotes_basket as CB  # noqa: E402
from test_sonde_joueurs2_1038 import coffre, N  # noqa: E402,F401


def _rep():
    def e(book, pid, mid, prix):
        return {'outcomeId': 1, 'playerId': pid, 'price': prix, 'active': True, 'bookmaker': book, 'marketId': mid,
                'priceFractional': '77/100'}
    return {'fixtureId': 'f2', 'participants': {'participant1Name': 'Boston Celtics'},
            'odds': {'18bet': {'f2:18bet:111628:0': e('18bet', 4242, 111628, 1.77)},
                     'pinnacle': {'f2:pinnacle:111628:0': e('pinnacle', 4242, 111628, 1.91),
                                  'f2:pinnacle:111628:1': e('pinnacle', 5151, 111628, 2.05),
                                  'f2:pinnacle:111:0': {'marketId': 111, 'price': 1.5}}}}


def test_nom_du_joueur():
    assert CB.nom_du_joueur({'players': [{'playerId': 4242, 'playerName': 'Jayson Tatum'}]}, '4242') == 'Jayson Tatum'
    assert CB.nom_du_joueur([{'id': '9', 'name': 'X'}], 4242) is None
    assert CB.nom_du_joueur(None, 1) is None


def test_sonde4_books_marches_et_noms():
    appels, journal, tg = [], [], []

    def api(c, p):
        appels.append((c, p))
        if c == '/fixtures/odds':
            return _rep(), 200
        if c == '/participants':
            return {'participants': [{'participantId': 4242, 'participantName': 'Jayson Tatum'}]}, 200
        return None, 404
    cf = coffre()
    r = CB.sonde_joueurs4(cf, api, N, envoyer=tg.append, journal=journal.append)
    assert [c for c, _ in appels] == ['/fixtures/odds', '/players', '/participants']   # arrêt au premier qui répond
    assert r['par_book'] == {'pinnacle': 2, '18bet': 1} and r['reference'] == 2 and r['joueurs'] == 2
    assert r['nom_exemple'] == 'Jayson Tatum'
    assert r['marches'][0]['nom'].startswith('Over Under Player Points')
    j = journal[0]
    for interdit in ('pinnacle', '18bet', 'Tatum', '1.91', '77/100', 'Celtics', 'Points'):
        assert interdit not in j, interdit
    assert 'référence présente : oui' in j and 'trouvé : oui' in j
    assert '1.91' not in tg[0] and 'pinnacle' not in tg[0].lower()
    assert json.loads(cf.get(CB.PREFIXE + 'sonde_joueurs4.json'))['reference'] == 2


def test_sonde4_sans_match_aucune_requete():
    r = CB.sonde_joueurs4(CB_vide(), lambda c, p: (_ for _ in ()).throw(AssertionError('requête')), N,
                          envoyer=lambda t: None, journal=lambda t: None)
    assert r is None


def CB_vide():
    from test_sonde_joueurs2_1038 import Coffre
    return Coffre({})


def test_workflow():
    y = (R / '.github' / 'workflows' / 'basket_cotes.yml').read_text(encoding='utf-8')
    assert '          - sonde_joueurs4\n' in y
    assert "'sonde_joueurs4': sonde_joueurs4" in (R / 'scripts' / 'cotes_basket.py').read_text(encoding='utf-8')
