# -*- coding: utf-8 -*-
"""Paquet 1108 (21/12/2026, Lucas : « préparer l'Open d'Australie 2027 ») — le tableau simulé sur un tableau synthétique
de 128 (chances par tour cohérentes, mise à jour après des résultats, accord avec une vraie simulation Monte-Carlo), les
brouillons X du tournoi (scripts/post_x_open.py : ≤ 280 caractères, aucun mot interdit, aucun % d'un match à venir,
liens ?source=x&p=…, un envoi par sorte, horloge fixée), le bloc « Les favoris de l'algo » de la page du tournoi et le
workflow. Sans réseau, sans yaml/PIL ; rien n'est écrit dans le dépôt (tmp_path)."""
import datetime as dt
import json
import math
import os
import random
import re
import sys

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('scripts', 'simulateur'):
    sys.path.insert(0, os.path.join(R, d))
import pages_seo as P  # noqa: E402
import post_x_open as X  # noqa: E402
import tableau_tournoi as TT  # noqa: E402

PARIS = X.PARIS
INTERDITS = re.compile(r'\bcotes?\b|odds|\bvalue\b|pinnacle|march[ée]|(?-i:\bparis?\b)|\bbet|bookmaker|\bitf\b|closing|clôture', re.I)


def lire(*c):
    with open(os.path.join(R, *c), encoding='utf-8') as f:
        return f.read()


# ------------------------------------------------------------------------------------------- le tableau synthétique
def _forces(n=128, graine=7):
    rnd = random.Random(graine)
    return [rnd.gauss(0, 1.2) for _ in range(n)]


def _p(s):
    return lambda i, j: 1 / (1 + math.exp(-(s[i] - s[j])))


def test_tableau_128_chances_coherentes():
    s = _forces()
    P_ = TT.calculer(128, _p(s))
    R_ = 7
    titre = sum(P_[i][R_] for i in range(128))
    assert abs(titre - 1) < 1e-9                                   # somme des % de titre = 100 %
    for r in range(R_ + 1):                                        # à chaque tour, 128 / 2^r joueurs en moyenne
        assert abs(sum(P_[i][r] for i in range(128)) - 128 / 2 ** r) < 1e-9
    for i in range(128):                                           # monotone : jamais plus de chances au tour suivant
        assert all(P_[i][r + 1] <= P_[i][r] + 1e-12 for r in range(R_))
    meilleur = max(range(128), key=lambda i: s[i])
    assert P_[meilleur][R_] == max(P_[i][R_] for i in range(128))


def test_tableau_mis_a_jour_apres_les_resultats():
    s = _forces()
    p = _p(s)
    avant = TT.calculer(128, p)
    # 1er tour joué : le moins fort de chaque match gagne (64 surprises), puis un 2e tour
    g = {(0, m): (2 * m if s[2 * m] < s[2 * m + 1] else 2 * m + 1) for m in range(64)}
    apres = TT.calculer(128, p, g)
    for (r, m), i in g.items():
        assert apres[i][1] == 1.0 and apres[i ^ 1][1] == 0.0
        assert all(apres[i ^ 1][k] == 0.0 for k in range(1, 8))
    assert abs(sum(apres[i][7] for i in range(128)) - 1) < 1e-9
    assert any(abs(apres[i][7] - avant[i][7]) > 1e-3 for i in range(128))
    g2 = dict(g)
    g2[(1, 0)] = g[(0, 0)]
    apres2 = TT.calculer(128, p, g2)
    assert apres2[g[(0, 0)]][2] == 1.0 and apres2[g[(0, 1)]][2] == 0.0
    assert abs(sum(apres2[i][7] for i in range(128)) - 1) < 1e-9


def test_calcul_exact_egal_a_une_simulation_monte_carlo():
    """Le calcul exact du dépôt (règle 2 de tableau_tournoi) = la limite d'une simulation Monte-Carlo du tableau."""
    s = _forces(graine=3)
    p = _p(s)
    exact = TT.calculer(128, p)
    rnd = random.Random(11)
    N = 6000
    titres = [0] * 128
    for _ in range(N):
        tour = list(range(128))
        while len(tour) > 1:
            tour = [a if rnd.random() < p(a, b) else b for a, b in zip(tour[::2], tour[1::2])]
        titres[tour[0]] += 1
    assert max(abs(titres[i] / N - exact[i][7]) for i in range(128)) < 0.025


def test_version_libre_top3_seulement():
    s = _forces()
    P_ = TT.calculer(128, _p(s))
    joueurs = sorted(({'n': f'J{i}', 't': None, 'p': [round(100 * P_[i][r], 1) for r in range(1, 8)], 'e': False, 'i': i}
                      for i in range(128)), key=lambda x: -x['p'][-1])
    lib = TT.libre({'circuits': {'ATP': {'statut': 'pret', 'joueurs': joueurs, 'places': [], 'avance': []}}})
    assert len(lib['circuits']['ATP']['joueurs']) == 3 and set(lib['circuits']['ATP']['joueurs'][0]) == {'n', 't', 'titre'}
    assert lib['complet'] is False


# ------------------------------------------------------------------------------------------- les brouillons X
NOMS_H = [f"Homme{chr(65 + i // 26)}{chr(65 + i % 26)} Nom{i:03d}" for i in range(128)]
NOMS_F = [f"Femme{chr(65 + i // 26)}{chr(65 + i % 26)} Nom{i:03d}" for i in range(128)]


class Coffre:
    def __init__(self, d=None):
        self.d = dict(d or {})

    def get(self, k):
        v = self.d.get(k)
        return v if v is None or isinstance(v, bytes) else json.dumps(v).encode()

    def put(self, k, v, **_):
        self.d[k] = v


def _libre(avance_h=None, genere='2027-01-18T15:10:00Z', statut='pret', tour='Round of 64'):
    def bloc(noms, avance):
        return {'statut': statut, 'tour': tour, 'taille': 128, 'places': [[n, None, 'FRA'] for n in noms],
                'avance': avance or [0] * 128, 'total': 128,
                'joueurs': [{'n': noms[0], 't': '1', 'titre': 31.4}, {'n': noms[64], 't': '2', 'titre': 18.0},
                            {'n': noms[32], 't': '3', 'titre': 7.25}]}
    return {'genere_le': genere, 'circuits': {'ATP': bloc(NOMS_H, avance_h), 'WTA': bloc(NOMS_F, None)}}


def _resultat(uid, h, a, debut, p, g, circuit='ATP', interrompu=None):
    return {'uid': uid, 'home': h, 'away': a, 'debut': debut, 'tournoi': 'Australian Open', 'circuit': circuit,
            'reel': {'gagnant': g, 'interrompu': interrompu}, 'premier': {'stats': {'p_home': p, 'vainqueur_juste': True}},
            'p_affiche': p}


def _donnees():
    # journée du 18/01 (Melbourne) : 40 matchs du 1er tour, dont une grosse surprise
    res = []
    for k in range(40):
        i = 2 * k + 2
        g = 'away' if k == 5 else 'home'
        res.append(_resultat(f'u{k}', NOMS_H[i], NOMS_H[i + 1], f'2027-01-18T{k % 12:02d}:00', 0.82 if k == 5 else 0.66, g))
    res.append(_resultat('ab', NOMS_H[100], NOMS_H[101], '2027-01-18T05:00', 0.7, 'home', interrompu='abandon'))
    res.append(_resultat('itf', 'X Y', 'Z W', '2027-01-18T05:00', 0.7, 'home', circuit='ITF'))
    # programme du 19/01 (Melbourne) : six matchs à venir, avec le % de l'algo (jamais écrit dans un brouillon)
    venir = [{'uid': f'v{k}', 'home': NOMS_F[2 * k], 'away': NOMS_F[2 * k + 1], 'tournoi': 'Australian Open', 'circuit': 'WTA',
              'debut_utc': f'2027-01-19T{k:02d}:00:00+00:00', 'p_home': p}
             for k, p in enumerate((0.51, 0.93, 0.62, 0.48, 0.12, 0.75))]
    av = [0] * 128                                     # le tableau simulé à jour : chaque vainqueur du jour a 1 tour gagné
    for k in range(40):
        av[2 * k + 3 if k == 5 else 2 * k + 2] = 1
    av[100] = 1                                        # l'abandon : le perdant est éliminé aussi
    return {'site': {'matchs': venir}, 'resultats': res, 'libre': _libre(avance_h=av), 'favoris': {}, 'journal': {}}


def _a(jour, h, m=0):
    return dt.datetime.fromisoformat(f'{jour}T{h:02d}:{m:02d}').replace(tzinfo=PARIS).astimezone(dt.timezone.utc)


def _verifier(t):
    assert X.PXT.longueur_x(t) <= 280, (X.PXT.longueur_x(t), t)
    assert not INTERDITS.search(X.PXT.URL.sub(' ', t)), t
    assert not X.mots_interdits(t), t
    liens = X.PXT.URL.findall(t)
    assert liens and all(re.match(r'^https://gamesetalgo\.com/[a-z0-9/-]*\?source=x&p=ao-[a-z0-9-]{1,17}(#[a-z]+)?$', u) for u in liens), liens


def test_brouillons_de_la_journee():
    D = _donnees()
    B = X.brouillons(D, _a('2027-01-18', 16))
    cles = [b[0] for b in B]
    assert cles == ['serres:2027-01-19', 'ecarts:2027-01-19', 'bilan:2027-01-18', 'titre:2027-01-18'], cles
    T = {b[0].split(':')[0]: b[2] for b in B}
    for t in T.values():
        _verifier(t)
    # serrés : 51 %, 48 %, 62 % — jamais un % d'un match à venir
    assert f'{NOMS_F[0]} – {NOMS_F[1]}' in T['serres'] and f'{NOMS_F[6]} – {NOMS_F[7]}' in T['serres'] and f'{NOMS_F[4]}' in T['serres']
    assert '%' not in T['serres'].replace("Le % de l'algo", '') and '%' not in T['ecarts'].replace("Les % de l'algo", '')
    # écarts : 93 %, 12 % (le favori, à l'extérieur, nommé en premier), 75 %
    assert 'Nom002 face à ' in T['ecarts'] and 'Nom003' in T['ecarts'] and 'Nom009 face à ' in T['ecarts']
    # bilan : 39 trouvés sur 40 (abandon et ITF écartés), % affiché (≥ 30 matchs), la surprise à 82 %
    assert "le vainqueur de 39 matchs sur 40 (98 %)" in T['bilan'] and '82 %' in T['bilan'] and '❌' in T['bilan']
    assert '/actu/open-australie-2027-jour-2?source=x&p=ao-0118-bilan' in T['bilan']
    assert '31 %' in T['titre'] and '7,2 %' in T['titre'] and '#tableau' in T['titre']
    # la carte : le match le plus serré (sans %), la surprise (match terminé)
    carte = {b[0].split(':')[0]: b[3] for b in B}
    assert carte['serres'][0]['uid'] == 'v0' and carte['serres'][2] is False
    assert carte['bilan'][0]['uid'] == 'u5' and carte['bilan'][2] is True


def test_bilan_attend_la_fin_de_la_journee_et_le_tableau_a_jour():
    D = _donnees()
    assert not [b for b in X.brouillons(D, _a('2027-01-18', 14)) if b[0].startswith('bilan')]          # avant 15 h
    D['site']['matchs'].append({'uid': 'enc', 'home': 'A B', 'away': 'C D', 'tournoi': 'Australian Open', 'circuit': 'ATP',
                                'debut_utc': '2027-01-18T09:00:00+00:00', 'p_home': 0.6})
    assert not [b for b in X.brouillons(D, _a('2027-01-18', 16)) if b[0].startswith('bilan')]          # un match sans résultat
    assert [b for b in X.brouillons(D, _a('2027-01-19', 8)) if b[0] == 'bilan:2027-01-18']             # le lendemain matin
    # un perdant du jour encore « en lice » dans le tableau simulé : pas de chances de titre (tableau pas à jour)
    D = _donnees()
    a_jour = D['libre']
    assert [b for b in X.brouillons(D, _a('2027-01-18', 16)) if b[0].startswith('titre')]
    assert X.en_lice(a_jour['circuits']['ATP']) == 128 - 41
    D['libre'] = _libre(avance_h=a_jour['circuits']['ATP']['avance'], genere='2027-01-17T20:00:00Z')   # publié la veille
    assert not [b for b in X.brouillons(D, _a('2027-01-18', 16)) if b[0].startswith('titre')]
    D['libre'] = _libre()                              # les perdants du jour encore « en lice » : pas à jour
    assert not [b for b in X.brouillons(D, _a('2027-01-18', 16)) if b[0].startswith('titre')]


def test_avant_le_tirage_et_veille():
    F = {'jour': '2026-12-22', 'circuits': {'ATP': [[NOMS_H[i], 2100 - i] for i in range(8)], 'WTA': [[NOMS_F[i], 2000 - i] for i in range(8)]}}
    D = {'site': {}, 'resultats': [], 'libre': {}, 'favoris': F, 'journal': {}}
    assert X.brouillons(D, _a('2026-12-22', 8)) == []                                              # avant 9 h
    B = X.brouillons(D, _a('2026-12-22', 10))
    assert [b[0] for b in B] == ['favoris:2026-12-22']
    t = B[0][2]
    _verifier(t)
    assert 'dans 26 jours' in t and '%' not in X.PXT.URL.sub('', t).replace('Pas de % de titre', '') and 'Nom000' in t
    assert X.brouillons(D, _a('2026-12-23', 10)) == []                                             # pas un mardi prévu
    assert X.brouillons(D, _a('2026-12-22', 10), envoyes={'favoris:2026-12-22': 'x'}) == []          # une seule fois
    # le tirage lu (places, aucun %), puis le tableau complet, puis la veille
    lib = {'circuits': {'ATP': {'statut': 'incomplet', 'inscrits': NOMS_H[:110]}, 'WTA': {'statut': 'attente'}}}
    D.update(libre=lib)
    B = X.brouillons(D, _a('2027-01-14', 10))
    assert [b[0] for b in B] == ['tirage_arena'] and '/arena?source=x&p=ao-tirage-arena' in B[0][2] and '%' not in B[0][2]
    _verifier(B[0][2])
    D.update(libre=_libre(genere='2027-01-16T08:00:00Z'))
    B = X.brouillons(D, _a('2027-01-16', 10), envoyes={'tirage_arena': 'x'})
    assert [b[0] for b in B] == ['tirage', 'veille']
    for b in B:
        _verifier(b[2])
    assert '31 %' in B[0][2] and "Favori de l'algo ATP" in B[1][2]
    assert X.passage(R, Coffre(), _a('2026-12-21', 10), envoyer=lambda t: True, journal=lambda s: None) == 'hors'


def test_finales_et_champion():
    lib = _libre(tour='termine')
    J = {'ao-2027': {'2027-01-16': {'ATP': {'statut': 'pret', 'top': [[NOMS_H[64], '2', 25.0], [NOMS_H[0], '1', 22.0], [NOMS_H[1], None, 9.0]]}}}}
    lib['circuits']['ATP']['joueurs'][0]['titre'] = 100.0
    D = {'site': {'matchs': [{'uid': 'f', 'home': NOMS_H[0], 'away': NOMS_H[64], 'tournoi': 'Australian Open', 'circuit': 'ATP',
                              'debut_utc': '2027-01-31T08:30:00+00:00', 'p_home': 0.55}]},
         'resultats': [], 'libre': lib, 'favoris': {}, 'journal': J}
    B = {b[0]: b[2] for b in X.brouillons(D, _a('2027-01-30', 13))}
    assert 'serres:2027-01-31' in B and 'La finale à Melbourne' in B['serres:2027-01-31'] and '%' not in B['serres:2027-01-31'].replace('Son %', '')
    assert 'ecarts:2027-01-31' not in B
    assert 'champion:ATP' in B and 'n° 2 des chances de titre (22 %)' in B['champion:ATP']
    for t in B.values():
        _verifier(t)


def test_passage_envoie_une_fois_et_garde_l_etat(tmp_path):
    D = _donnees()
    cf = Coffre({X.CLE_LIBRE: D['libre'], 'site/algo/site.json': D['site'], X.CLE_RESULTATS: {'matchs': D['resultats']}})
    envois, journal = [], []
    r = X.passage(str(tmp_path), cf, _a('2027-01-18', 16), envoyer=lambda t: envois.append(t) or True,
                  envoyer_img=lambda c, t: False, journal=journal.append, dossier=str(tmp_path / 'cartes'))
    assert r == 'envoye' and len(envois) == 4
    assert all(t.startswith("📝 Brouillon X — Open d'Australie") for t in envois)
    assert all('↪️ En réponse sous ton post (le lien) :' in t for t in envois)     # 897 : le lien en réponse
    etat = json.loads(cf.d[X.CLE_ETAT])
    assert set(etat['envoyes']) == {'serres:2027-01-19', 'ecarts:2027-01-19', 'bilan:2027-01-18', 'titre:2027-01-18'}
    # le journal (public) : des nombres seulement, jamais un nom
    assert journal and all(not re.search(r'Homme|Femme|Nom\d', s) for s in journal)
    envois.clear()
    assert X.passage(str(tmp_path), cf, _a('2027-01-18', 17), envoyer=lambda t: envois.append(t) or True,
                     envoyer_img=lambda c, t: False, journal=journal.append) == 'rien' and not envois
    assert not os.path.exists(os.path.join(R, '_cartes_open'))


def test_garde_fou_mots_interdits():
    assert X.mots_interdits("La cote de Sinner") == ['cote']
    assert X.mots_interdits("Un pari sûr") == ['pari']
    assert 'itf' in X.mots_interdits('Un tournoi ITF')
    assert X.mots_interdits("Le % de l'algo est gratuit avec un compte : https://gamesetalgo.com/x?source=x&p=ao-1") == []
    with pytest.raises(ValueError):
        X.lien('/', 'Pas Bon')


# ------------------------------------------------------------------------------------------- la page du tournoi
class _S:
    matchs, a_venir, slugs_j = [], [], {}
    slug_k = {'hommeaanom000': 'hommeaa-nom000'}

    def __init__(self):
        self.classement = {'ATP': [{'k': f'h{i}', 'nom': NOMS_H[i], 'elo': 2000 - i, 'd': 2050 - 3 * i, 't': 1900, 'g': 1900, 'rang': i + 1}
                                   for i in range(12)],
                           'WTA': [{'k': f'f{i}', 'nom': NOMS_F[i], 'elo': 1950 - i, 'd': 1990 - 2 * i, 't': 1800, 'g': 1800, 'rang': i + 1}
                                   for i in range(12)]}
        self.classement['ATP'][0]['k'] = 'hommeaanom000'

    def lien_j(self, n, L):
        return P.Site.lien_j(self, n, L)


def _bloc(h):
    i = h.index('id="favoris"')
    return h[i:h.index('classement-algo', i)]


def test_page_favoris_avant_le_tirage(monkeypatch):
    monkeypatch.setattr(P, 'JOUEURS_JEU', [])
    monkeypatch.setattr(P, 'ACTUS_DONNEES', {})
    g = P.GRANDS_CHELEMS[0]
    h = P.page_grand_chelem(g, _S(), 'fr', '2026-12-21')
    b = _bloc(h)
    assert "Les favoris de l'algo sur dur" in b and NOMS_H[0] in b and NOMS_F[7] in b and NOMS_H[8] not in b
    assert '%' not in b.replace('Pas de % de titre', '') and not INTERDITS.search(b)
    assert 'href="/joueur/hommeaa-nom000"' in b and 'Elo 2050' in b
    assert 'href="/classement-algo"' in h
    en = P.page_grand_chelem(g, _S(), 'en', '2026-12-21')
    assert "The algo's favourites on hard courts" in en and 'href="/en/classement-algo"' in en
    for mot in ('marché', 'pinnacle', 'bookmaker'):
        assert mot not in h.lower() and mot not in en.lower()
    assert 'id="favoris"' not in P.page_grand_chelem(g, _S(), 'fr', '2027-02-01')               # après la finale
    F = P.favoris_json(g, _S(), '2026-12-21')
    assert F['circuits']['ATP'][0] == [NOMS_H[0], 2050] and len(F['circuits']['WTA']) == P.GC_FAV_N


def test_page_favoris_apres_le_tirage_parcours(monkeypatch):
    monkeypatch.setattr(P, 'JOUEURS_JEU', [])
    places = [[NOMS_H[i], None, 'FRA'] if i != 5 else [f'Autre Nom{i}', None, 'ESP'] for i in range(128)]
    av = [0] * 128
    av[1] = 1                                          # place 0 battue au 1er tour par la place 1
    J = {'_tableaux': {'ao-2027': {'ATP': {'places': places, 'avance': av, 'taille': 128}}}}
    monkeypatch.setattr(P, 'ACTUS_DONNEES', {'journal': J})
    g = P.GRANDS_CHELEMS[0]
    b = _bloc(P.page_grand_chelem(g, _S(), 'fr', '2027-01-16'))
    assert 'leur parcours' in b
    assert f'href="/grand-chelem/open-australie-2027/{P.slug(NOMS_H[2])}"' in b
    assert 'éliminé' in b and 'absent du tableau' in b                                         # place 0 ; joueur 5 absent
    assert '%' not in b and not INTERDITS.search(b)


# ------------------------------------------------------------------------------------------- le workflow
def test_workflow():
    y = lire('.github', 'workflows', 'post_x_open.yml')
    nom = y.split('\n', 1)[0]
    assert nom.startswith('name: ') and ': ' not in nom[len('name: '):]
    assert 'rapidapi' not in y.lower()
    assert 'python scripts/discret.py -- python scripts/post_x_open.py .' in y
    for f in ('/scripts/post_x_open.py', '/scripts/post_x_tennis.py', '/scripts/fils_x.py', '/scripts/open_pages.py',
              '/scripts/images_partage.py', '/scripts/r2_io.py', '/scripts/discret.py', '/basket/post_offerts.py',
              '/simulateur/telegram_envoi.py', '/algo/polices/'):
        assert f in y, f
    src = lire('scripts', 'post_x_open.py')
    assert 'sendPhoto' in src and 'print(' not in src.split('def passage', 1)[1].split('def main', 1)[0]
