"""765 : le post du matin du basket (matchs offerts du jour + bilan de la veille) — brouillons X et Telegram au
Telegram privé, une fois par jour, jamais de prix ni de conseil."""
import datetime as dt
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import post_offerts as P  # noqa: E402

UTC = dt.timezone.utc
JOUR, HIER = '2026-12-09', '2026-12-08'
MATIN = dt.datetime(2026, 12, 9, 7, 5, tzinfo=UTC)               # 8 h 05 à Paris
INTERDITS = ('cote', 'cotes', 'pari', 'parier', 'marché', 'pinnacle', 'value', 'mise')


def J(nom, pts):
    return {'id': 'E:' + nom, 'nom': nom, 's': {'points': [pts, pts - 5, pts + 6, 1], 'minutes': [25, 18, 31, 1]}}


def M(i, comp, debut, dom, ext, p=60.0, statut='a_venir', **kw):
    return {'id': i, 'comp': comp, 'debut': debut, 'p_dom': p, 'score_dom': 86.0, 'score_ext': 81.0, 'statut': statut,
            'dom': {'code': dom[:3], 'nom': dom}, 'ext': {'code': ext[:3], 'nom': ext},
            'joueurs': {'dom': [J('TAVARES, WALTER', 11.2), J('CAMPAZZO, FACUNDO', 13.0)], 'ext': [J('VEZENKOV, SASHA', 18.4)]}, **kw}


def doc(offerts=True, veille=True):
    L = [M('E1', 'E', '2026-12-09T19:30Z', 'REAL MADRID', 'OLYMPIACOS PIRAEUS', 64.2, offert=offerts),
         M('E2', 'E', '2026-12-09T19:45Z', 'PARIS BASKETBALL', 'FENERBAHCE BEKO ISTANBUL', 41.0, offert=offerts),
         M('E3', 'E', '2026-12-09T19:00Z', 'AS MONACO', 'VIRTUS BOLOGNA', 71.0),                      # pas offert
         M('E4', 'E', '2026-12-10T19:00Z', 'FC BARCELONA', 'ZALGIRIS KAUNAS', 66.0, offert=True)]     # offert, mais demain
    if veille:
        # hier : 3 matchs jugés sur le % PUBLIÉ (2 trouvés) ; p_dom recalculé (99) ne compte pas ; un match sans % publié
        L += [M('V1', 'E', '2026-12-08T19:00Z', 'A', 'B', 99.0, 'termine', pd=80, pe=70, p_publie=62.0, offert=True),
              M('V2', 'U', '2026-12-08T18:00Z', 'C', 'D', 99.0, 'termine', pd=70, pe=75, p_publie=45.0),
              M('V3', 'U', '2026-12-08T19:30Z', 'E', 'F', 99.0, 'termine', pd=90, pe=70, p_publie=40.0),
              M('V4', 'U', '2026-12-08T19:30Z', 'G', 'H', 99.0, 'termine', pd=90, pe=70),
              M('V0', 'E', '2026-12-07T19:00Z', 'I', 'K', 60.0, 'termine', pd=90, pe=70, p_publie=60.0)]
    return {'genere_le': '2026-12-09T06:40:00+00:00', 'matchs': L,
            'bilan_direct': {'depuis': '2026-12-08', 'E': {'n': 6, 'ok': 4, 'annonce': 65.0}, 'U': {'n': 4, 'ok': 3, 'annonce': 60.0}}}


class CF:
    def __init__(self, d=None):
        self.m = {}
        if d is not None:
            self.m[P.CLE_DOC] = json.dumps(d).encode()

    def get(self, k):
        return self.m.get(k)

    def put(self, k, v, **kw):
        self.m[k] = v


def sans_interdits(t):
    for mot in INTERDITS:
        assert not re.search(r'(?<![\wÀ-ÿ])' + mot + r'(?![\wÀ-ÿ])', t, re.I), (mot, t)
    assert not P.mots_interdits(t)


def test_post_x():
    x = P.post_x(doc(), JOUR, HIER)
    assert x.startswith('🏀 Les 2 matchs offerts du jour')
    assert '20 h 30 · Real Madrid 64 % – 36 % Olympiacos Piraeus' in x                 # heure de Paris, les deux %
    assert '20 h 45 · Paris Basketball 41 % – 59 % Fenerbahce Beko Istanbul' in x
    assert '86-81 attendu · Vezenkov 18,4 pts' in x                  # le plus attendu aux points
    assert 'Hier : 2 vainqueurs trouvés sur 3.' in x                                   # sur les % publiés seulement
    assert x.endswith('https://gamesetalgo.com/basket')
    assert 'Monaco' not in x and 'Barcelona' not in x                                  # ni le non offert, ni celui de demain
    assert P.longueur_x(x) <= 280
    sans_interdits(x)


def test_longueur_x_liens_et_emojis():
    assert P.longueur_x('a https://gamesetalgo.com/basket') == 2 + 23                  # un lien vaut 23
    assert P.longueur_x('🏀a') == 3                                                    # un émoji vaut 2
    d = doc()
    for m in d['matchs'][:2]:                                                          # noms très longs : le post se raccourcit
        m['dom']['nom'], m['ext']['nom'] = 'CRVENA ZVEZDA MERIDIANBET BELGRADE', 'MACCABI RAPYD TEL AVIV'
    x = P.post_x(d, JOUR, HIER)
    assert x and P.longueur_x(x) <= 280 and x.count('Crvena Zvezda Meridianbet Belgrade') == 2
    assert ' pts' not in x and x.endswith(P.PAGE)


def test_post_telegram():
    t = P.post_telegram(doc(), JOUR, HIER)
    assert 'EuroLeague · 20 h 30\nReal Madrid – Olympiacos Piraeus\n' in t
    assert "L'algo : Real Madrid à 64 % · score attendu 86-81" in t
    # 1076 (18/12/2026) : le score du gabarit (86-81) contredit le % (41 % domicile) : le score affiché suit le %
    # (écart de 1 pour le favori, total 167 gardé) — jamais un score attendu qui désigne l'autre vainqueur
    assert "L'algo : Fenerbahce Beko Istanbul à 59 % · score attendu 83-84" in t       # favori à l'extérieur
    assert "Le plus attendu aux points : Sasha Vezenkov (Olympiacos Piraeus), 18,4 points s'il joue" in t
    assert 'Hier : 2 vainqueurs trouvés sur 3 matchs (sur les % publiés avant chaque match).' in t
    assert 'Depuis le lancement (08/12) : 7 sur 10.' in t
    assert t.endswith('https://gamesetalgo.com/basket')
    sans_interdits(t)


def test_mots_interdits():
    for mot in INTERDITS + ('Cotes', 'PARI', 'Marché'):
        assert P.mots_interdits(f'Une {mot} ici.'), mot
    assert not P.mots_interdits('Paris Basketball joue à 20 h 45 (heure de Paris), côté parquet.')
    for d in (doc(), doc(offerts=False), doc(veille=False)):
        for f in (P.post_x, P.post_telegram):
            sans_interdits(f(d, JOUR, HIER))
    # garde-fou : un texte qui en contiendrait ne part pas
    d = doc()
    d['matchs'][0]['dom']['nom'] = 'LA BONNE COTE'
    cf, envois = CF(d), []
    assert P.passage(cf, MATIN, envoyer=lambda t: envois.append(t) or True, journal=lambda *_: None) == 'interdit'
    assert not envois and P.CLE_ETAT not in cf.m


def test_une_seule_fois_par_jour():
    cf, envois, lignes = CF(doc()), [], []
    env = lambda t: envois.append(t) or True                                           # noqa: E731
    assert P.passage(cf, dt.datetime(2026, 12, 9, 6, 30, tzinfo=UTC), envoyer=env, journal=lignes.append) == 'tot'
    assert P.passage(cf, MATIN, envoyer=env, journal=lignes.append) == 'envoye'
    assert len(envois) == 2 and 'Brouillon pour X (basket)' in envois[0] and 'canal Telegram (basket)' in envois[1]
    assert json.loads(cf.m[P.CLE_ETAT])['jour'] == JOUR
    assert P.passage(cf, MATIN + dt.timedelta(hours=1), envoyer=env, journal=lignes.append) == 'deja'
    assert len(envois) == 2
    # le journal (public) ne montre jamais le texte
    assert not any('Real Madrid' in str(x) or '%' in str(x) for x in lignes)
    # le lendemain : fichier pas encore refait → on attend ; refait → ça repart
    demain = MATIN + dt.timedelta(days=1)
    assert P.passage(cf, demain, envoyer=env, journal=lignes.append) == 'attente' and len(envois) == 2
    d = doc()
    d['genere_le'] = '2026-12-10T06:40:00+00:00'
    cf.m[P.CLE_DOC] = json.dumps(d).encode()
    assert P.passage(cf, demain, envoyer=env, journal=lignes.append) == 'envoye' and len(envois) == 4
    assert 'Fc Barcelona' in envois[2] and 'Real Madrid' not in envois[2]


def test_echec_puis_reprise():
    cf, envois = CF(doc()), []
    assert P.passage(cf, MATIN, envoyer=lambda t: False, journal=lambda *_: None) == 'echec'
    assert P.CLE_ETAT not in cf.m                                                      # rien noté : le passage suivant réessaie
    un = lambda t: (envois.append(t) or True) if 'pour X' in t else False              # noqa: E731
    assert P.passage(cf, MATIN, envoyer=un, journal=lambda *_: None) == 'envoye' and len(envois) == 1
    assert P.passage(cf, MATIN, envoyer=lambda t: envois.append(t) or True, journal=lambda *_: None) == 'envoye'
    assert len(envois) == 2 and 'canal Telegram' in envois[1]                          # seul le manquant repart


def test_sans_match_offert():
    # choix : pas de match offert aujourd'hui mais des matchs hier → le bilan de la veille seul
    d = doc(offerts=False)
    x, t = P.post_x(d, JOUR, HIER), P.post_telegram(d, JOUR, HIER)
    assert x.startswith("🏀 Basket · le bilan d'hier") and 'Hier : 2 vainqueurs trouvés sur 3 matchs.' in x
    assert 'offert' not in x and 'offert' not in t and 'Real Madrid' not in t and P.longueur_x(x) <= 280
    assert x.endswith(P.PAGE) and t.endswith(P.PAGE)
    # ni match offert, ni match hier → pas de post, rien d'envoyé
    d = doc(offerts=False, veille=False)
    assert P.post_x(d, JOUR, HIER) is None and P.post_telegram(d, JOUR, HIER) is None
    cf, envois = CF(d), []
    assert P.passage(cf, MATIN, envoyer=lambda t: envois.append(t) or True, journal=lambda *_: None) == 'rien'
    assert not envois
    # matchs offerts sans match hier : pas de ligne « Hier »
    assert 'Hier' not in P.post_telegram(doc(veille=False), JOUR, HIER)


def test_essai_affiche_sans_envoyer():
    sorties = []
    assert P.essai(doc(), MATIN, sortie=sorties.append) == 0
    s = '\n'.join(sorties)
    assert '--- X (' in s and '--- Telegram ---' in s and 'Real Madrid' in s


def test_workflow():
    w = (R / '.github' / 'workflows' / 'basket_post_matin.yml').read_text(encoding='utf-8')
    assert re.search(r"^permissions:\n  contents: read$", w, re.M) and 'contents: write' not in w
    assert "cron: '5 7-10 * * *'" in w and 'workflow_dispatch:' in w
    assert 'python basket/post_offerts.py' in w and '--essai' not in w
    for s in ('TELEGRAM_TOKEN', 'TELEGRAM_CHAT_ID', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        assert f'{s}: ${{{{ secrets.{s} }}}}' in w.replace('secrets.TELEGRAM_SITE_CHAT_ID || ', '')                                    # jamais en clair
    assert 'TELEGRAM_PUBLIC_CHAT_ID' not in w and 'RAPIDAPI' not in w
    for f in ('/basket/post_offerts.py', '/scripts/r2_io.py', '/simulateur/telegram_envoi.py'):
        assert f in w                                                                  # tout ce que le script importe
    src = (R / 'basket' / 'post_offerts.py').read_text(encoding='utf-8')
    assert 'api.telegram.org' not in src and 'print(tok' not in src                    # l'envoi passe par telegram_envoi
