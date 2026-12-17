"""1055 (17/12/2026, Lucas : « je voudrais également que les cotes s'affichent ici et que je puisse avoir une image si je
veux partager la proposition de paris mais sans le % de réussite ») — section privée « Confiance du jour » : la cote réelle
de chaque pari (Victoire : celle de la référence utilisée par la sélection, avec l'heure de son relevé ; Nombre de jeux et
Aces : « cote non relevée », aucun relevé des prix ne contenant ces lignes), le produit du combiné quand toutes les jambes
sont connues, et les textes de l'image à partager (sans %, ni réussite, ni cote juste, ni nom de book). La règle de
sélection et les sélections figées ne changent pas."""
import copy
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))
import selection_du_jour as SD  # noqa: E402

T = dt.datetime(2026, 12, 17, 9, 0, tzinfo=dt.timezone.utc)
GENERE = '2026-12-17T07:30:00+00:00'


def _x(rub, uid, home, away, pari, debut='2026-12-17T14:00:00+00:00', **kw):
    x = {'rubrique': rub, 'uid': uid, 'debut': debut, 'circuit': 'ATP', 'tournoi': 'T', 'home': home, 'away': away,
         'pari': pari, 'p_algo': 0.6, 'reussite': 0.64, 'n_reussite': 412, 'cote_juste': 1.56}
    x.update(kw)
    return x


V1 = _x('victoire', 'v1', 'Valerio Aboian', 'Bob Brun', 'Valerio Aboian gagne', cote_pinnacle=1.72, p_pinnacle=0.57)
V2 = _x('victoire', 'v2', 'Cid Coste', 'Dan Durand', 'Dan Durand gagne', cote_pinnacle=1.9, p_pinnacle=0.51,
        circuit='CH', debut='2026-12-17T16:30:00+00:00')
J1 = _x('jeux', 'j1', 'Eva Ernst', 'Fay Fox', 'plus de 18,5 jeux', circuit='WTA')
A1 = _x('aces', 'a1', 'Gus Grand', 'Hal Hart', 'moins de 4,5 aces dans le match', aces_prevus=3.1)


def _S(combine_jambes=None):
    jambes = combine_jambes if combine_jambes is not None else [dict(V1, score=0.74), dict(V2, score=0.72)]
    return {'jour': '2026-12-17', 'genere_le': GENERE, 'victoire': [V1, V2], 'jeux': [J1], 'aces': [A1],
            'combine': {'jambes': jambes, 'reussite': 0.53, 'cote_juste': 1.88}}


def _closing():
    return {
        '1': {'commence_time': '2026-12-17T14:00:00Z', 'home': 'Valerio Aboian', 'away': 'Bob Brun',
              'history': [{'t': '2026-12-16T20:40:00', 'home': 1.80, 'away': 2.05},
                          {'t': '2026-12-17T07:10:00', 'home': 1.72, 'away': 2.15},     # 8 h 10 à Paris : celle de la sélection
                          {'t': '2026-12-17T08:50:00', 'home': 1.72, 'away': 2.15},     # après la sélection : ignorée
                          {'t': '2026-12-17T09:30:00', 'home': 1.65, 'away': 2.30}]},
        # le joueur choisi est l'« away » de la sélection et l'ordre est inversé dans le relevé
        '2': {'commence_time': '2026-12-17T16:30:00Z', 'home': 'Dan Durand', 'away': 'Cid Coste',
              'history': [{'t': '2026-12-16T20:40:00', 'home': 1.90, 'away': 1.95}]},
    }


def test_cotes_ajoutees_quand_presentes():
    V = SD.vue_site(_S(), {}, True, [_S()], {}, _closing(), T)
    vic = V['blocs'][0]
    l1, l2 = vic['lignes']
    assert l1['chips'][:3] == ['sur 412 cas', 'cote juste 1,56', 'cote 1,72 · relevée à 8 h 10']
    assert l1['cote_reelle'] == {'valeur': 1.72, 'reference': 'pinnacle', 'releve_utc': '2026-12-17T07:10+00:00'}
    assert l2['chips'][2] == 'cote 1,90 · relevée le 16/12 à 21 h 40'               # relevé de la veille
    for l in (l1, l2):                                                               # le nom de la référence n'est pas affiché
        assert not any('pinnacle' in c.lower() for c in l['chips'])
    assert '57 % sans marge' in l1['chips']


def test_cote_sans_heure_si_le_releve_manque():
    V = SD.vue_site(_S(), {}, True, [_S()], {}, {}, T)
    l1 = V['blocs'][0]['lignes'][0]
    assert l1['chips'][2] == 'cote 1,72' and l1['cote_reelle']['releve_utc'] is None


def test_jeux_et_aces_cote_non_relevee():
    V = SD.vue_site(_S(), {}, True, [_S()], {}, _closing(), T)
    _, jeux, aces, _ = V['blocs']
    for l in (jeux['lignes'][0], aces['lignes'][0]):
        assert l['chips'][2] == 'cote non relevée' and l['cote_reelle'] is None
    assert SD.cote_reelle(J1, {}, '2026-12-17') is None and SD.cote_reelle(A1, {}, '2026-12-17') is None


def test_produit_du_combine():
    V = SD.vue_site(_S(), {}, True, [_S()], {}, _closing(), T)
    comb = V['blocs'][3]
    assert comb['cote_reelle'] == round(1.72 * 1.9, 2) and comb['total']['prix'] == 'cote 3,27'
    assert comb['total']['valeur'] == 'cote juste 1,88'
    assert [l['chips'][0] for l in comb['lignes']] == ['cote 1,72 · relevée à 8 h 10', 'cote 1,90 · relevée le 16/12 à 21 h 40']
    S = _S([dict(V1, score=0.74), dict(J1, score=0.71)])                             # une jambe sans cote : pas de produit
    comb = SD.vue_site(S, {}, True, [S], {}, _closing(), T)['blocs'][3]
    assert comb['cote_reelle'] is None and comb['total']['prix'] == 'cote non relevée'
    assert SD.cote_combinee([]) is None and SD.cote_combinee([{'valeur': 1.5}, None]) is None
    assert SD.cote_combinee([{'valeur': 1.5}, {'valeur': 1.4}]) == 2.1


def test_fichier_fige_inchange_et_regle_intacte():
    class FauxR2:
        def __init__(self):
            self.m = {}

        def put(self, k, data, **kw):
            self.m[k] = data
    fige = _S()
    avant = copy.deepcopy(fige)
    r2 = FauxR2()
    assert SD.publier_vue(r2, dict(_S(), victoire=[]), {}, [fige], {}, _closing(), T)
    assert fige == avant                                                             # la sélection figée n'est pas touchée
    assert list(r2.m) == [SD.CLE_VUE]                                                # rien d'écrit sous prive/selection/
    V = json.loads(r2.m[SD.CLE_VUE])
    assert V['figee'] and V['blocs'][0]['lignes'][0]['cote_reelle']['valeur'] == 1.72
    # la règle de sélection ne produit pas de champ nouveau (les fichiers figés à venir gardent leur forme)
    R = SD.Reussite()
    for i in range(100):
        R.ajouter('victoire', 'CH', 0.57, i < 60)
    m = {'uid': 'u', 'home': 'Ana A', 'away': 'Bob B', 'p_home': 0.58, 'circuit': 'CH', 'tournoi': 'T',
         'debut_utc': '2026-12-01T14:00:00+00:00'}
    clo = {'1': {'commence_time': '2026-12-01T14:00:00Z', 'home': 'Ana A', 'away': 'Bob B',
                 'history': [{'home': 1.62, 'away': 2.45}]}}
    C = SD.candidats_victoire([m], R, SD.index_pinnacle(clo))
    assert set(C[0]) == {'rubrique', 'uid', 'debut', 'circuit', 'tournoi', 'home', 'away', 'pari', 'p_algo', 'reussite',
                         'n_reussite', 'cote_juste', 'p_pinnacle', 'cote_pinnacle', 'score'}


def test_textes_de_l_image_sans_pourcentage():
    V = SD.vue_site(_S(), {}, True, [_S()], {}, _closing(), T)
    I = V['image']
    assert I['titre'] == "La sélection de l'algo · jeudi 17 décembre" and I['site'] == 'gamesetalgo.com'
    assert I['mention'] == ('18+ · Jouer comporte des risques : endettement, isolement, dépendance. Pour être aidé, '
                            'appelez le 09 74 75 13 13 (appel non surtaxé).')
    assert [r['titre'] for r in I['rubriques']] == ['VICTOIRE', 'NOMBRE DE JEUX', 'ACES']
    v1 = I['rubriques'][0]['lignes'][0]
    assert v1 == {'heure': '15:00', 'circuit': 'ATP', 'match': 'Valerio Aboian – Bob Brun', 'choix': 'Valerio Aboian gagne',
                  'prix': 'cote 1,72'}
    assert I['rubriques'][0]['lignes'][1]['circuit'] == 'Challenger'
    assert I['rubriques'][1]['lignes'][0]['prix'] == ''                              # pas relevée : rien
    assert I['combine']['prix'] == 'cote 3,27' and len(I['combine']['lignes']) == 2
    tout = json.dumps(I, ensure_ascii=False).lower()
    for mot in ('%', 'réussite', 'cote juste', 'pinnacle', 'sur 412 cas', 'value', 'pariez', 'misez', '1,56', '1,88'):
        assert mot not in tout, mot
    # 1056 : le bouton du combiné devient celui de sa catégorie (« 📤 Image », comme Victoire, Nombre de jeux et Aces)
    assert I['bouton'] == '📤 Image à partager' and I['bouton_combine'] == '📤 Image' == I['bouton_categorie']


def test_image_absente_si_vide_ou_texte_interdit():
    vide = {'jour': '2026-12-17', 'victoire': [], 'jeux': [], 'aces': [], 'combine': None}
    assert SD.vue_site(vide, {}, False, [], {}, {}, T)['image'] is None
    assert not SD.image_sure({'titre': 'x', 'rubriques': [{'lignes': [{'choix': 'A gagne (64 %)'}]}]})
    assert not SD.image_sure({'titre': 'réussite 70', 'rubriques': []})
    assert not SD.image_sure({'titre': 'x', 'rubriques': [{'lignes': [{'match': 'sur 300 cas'}]}]})
    assert SD.image_sure({'titre': 'x', 'rubriques': [{'lignes': [{'match': 'Casper Ruud – Mirra Andreeva'}]}]})
    bizarre = dict(_S(), jeux=[dict(J1, pari='plus de 18,5 jeux (70 %)')])
    assert SD.vue_site(bizarre, {}, True, [bizarre], {}, {}, T)['image'] is None    # un texte interdit : pas d'image du tout
