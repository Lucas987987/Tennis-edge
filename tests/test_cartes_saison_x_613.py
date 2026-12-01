"""613 : cartes X de fin de saison (bilan, classement Elo, forme Challenger) — chiffres arrêtés au 30/11, joueurs
actifs seulement, absent signalé, posts ≤ 280 caractères, jamais de cote ni le mot « marché », workflow planifié
les 10 et 20 décembre avec ce qu'il faut dans le sparse checkout."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import cartes_saison_x as C  # noqa: E402

INTERDITS = ('cote', 'marché', 'pinnacle', 'value', 'mise', 'parier')


def propre(t):
    b = t.lower()
    return not any(w in b for w in INTERDITS) and C.longueur_x(t) <= 280


def match(i, jour, p=0.8, gagne=True, circuit='CH'):
    return {'uid': f'{jour}_a{i}_b{i}', 'debut': f'{jour}T12:00', 'home': f'Alpha {i}', 'away': f'Beta {i}',
            'circuit': circuit, 'reel': {'gagnant': 'home' if gagne else 'away', 'interrompu': None},
            'premier': {'stats': {'p_home': p, 'vainqueur_juste': (p > 0.5) == gagne}}}


def test_bilan_arrete_au_30_novembre():
    m = [match(i, '2026-11-10', 0.6 + (i % 4) / 10, i % 3 != 0, 'ATP' if i % 5 == 0 else 'CH') for i in range(300)]
    m += [match(9000 + i, '2026-12-01', 0.9, False) for i in range(40)]           # décembre : hors bilan
    c = C.chiffres_bilan({'matchs': m}, R)
    assert c['n'] == 300 and c['fin'] == '2026-11-30'
    assert [x[0] for x in c['circuits']] == ['Challenger', 'ATP']
    t = C.post_bilan(c)
    assert 'Du 21 octobre au 30 novembre' in t and 'sur 300 matchs' in t and propre(t)


def fm(j, g, p, circuit):
    return {'date': j, 'nom_g': g, 'nom_p': p, 'circuit': circuit}


def donnees():
    M = []
    for k in range(12):
        M.append(fm('2026-11-0%d' % (1 + k % 9), 'Ana Alpha', f'Zoe Z{k}', 'WTA'))
        M.append(fm('2026-10-1%d' % (k % 9), 'Carl Top', f'Xav X{k}', 'ATP'))
        M.append(fm('2026-11-1%d' % (k % 9), 'Hugo Dupont', f'Yan Y{k}', 'CH'))
    for k in range(10):
        M.append(fm('2026-07-0%d' % (1 + k % 9), 'Jan Absent', f'Xav X{k}', 'ATP'))   # absent depuis juillet
        M.append(fm('2026-11-2%d' % (k % 9), 'Max Mix', f'Yan Y{k}', 'CH' if k < 6 else 'ATP'))  # 6 CH < 10
    for k in range(16):                                                  # forme : 12/16 sur la fin de saison
        M.append(fm('2026-11-1%d' % (k % 9), 'Leo Forme', f'Yan W{k}', 'CH') if k < 12 else
                 fm('2026-11-1%d' % (k % 9), f'Yan W{k}', 'Leo Forme', 'CH'))
    M.append(fm('2026-12-02', 'Ana Alpha', 'Zoe Z1', 'WTA'))             # après la saison : ignoré
    cle = lambda n: n.lower()  # noqa: E731
    J = {'ana alpha': {'elo': 2300}, 'carl top': {'elo': 2200}, 'jan absent': {'elo': 2350},
         'hugo dupont': {'elo': 1800}, 'max mix': {'elo': 1900}, 'leo forme': {'elo': 1700}}
    return J, C.activite(M, cle)


def test_classement_actifs_et_absent():
    J, st = donnees()
    assert st['ana alpha']['der'] <= '2026-11-30'
    cl = C.classement(J, st)
    assert cl['ATP'] == [('Carl Top', 2200)]
    assert cl['WTA'] == [('Ana Alpha', 2300)]
    assert [n for n, _ in cl['CH']] == ['Hugo Dupont', 'Leo Forme']        # Max Mix : trop peu de matchs CH
    assert cl['absents'] == {'ATP': ('Jan Absent', 2350, '2026-07-09')}
    t = C.post_elo(cl)
    assert "n'a plus joué depuis juillet" in t and propre(t)


def test_forme_et_post():
    J, st = donnees()
    F = C.forme(J, st, {'Leo Forme': 'FRA'})
    assert F == [('Leo Forme', 12, 16, 'FRA')]                           # Hugo Dupont : 12 matchs < 15
    t = C.post_forme(F)
    assert 'Côté français : Leo Forme (12/16).' in t and 'en 2027' in t and propre(t)


def test_noms_courts():
    assert C.nom_court('Carlos Alcaraz') == 'C. Alcaraz'
    assert C.nom_court('Alex De Minaur') == 'A. De Minaur'
    assert C.nom_court('Yunchaokete Bu') == 'Bu Yunchaokete'
    assert C.nom_affiche('Clement Chidekh') == 'Clément Chidekh'
    assert C.milliers(1983) == '1 983'


def test_workflow():
    with open(os.path.join(R, '.github', 'workflows', 'cartes_saison_x.yml'), encoding='utf-8') as f:
        w = f.read()
    assert "'17 8 10 12 *'" in w and "'17 8 20 12 *'" in w and 'date -u +%Y' in w
    for p in ('/scripts/cartes_saison_x.py', '/scripts/images_partage.py', '/simulateur/vitrine.py', '/simulateur/elo.py',
              '/simulateur/feuilles.py', '/simulateur/donnees.py', '/simulateur/elo_etat.json', '/feuilles/',
              '/algo/polices/', '/Tennis_Edge_Lab/live/pronostics_resultats.json'):
        assert p in w, p
        assert os.path.exists(os.path.join(R, p.strip('/'))), p
    assert 'sendPhoto' in w and 'secrets.TELEGRAM_TOKEN' in w
    assert 'cat saison_x' not in w and 'echo "$(cat' not in w                 # le post ne va pas au journal
