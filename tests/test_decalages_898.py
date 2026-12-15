"""898 (12/12/2026, Lucas : « les décalages du jour », maquette validée) — règle : scripts/decalages.py.
Un décalage : au moins 30 matchs et un écart d'au moins 2 fois l'incertitude ; figé avant le match, jamais réécrit ;
jugé après ; bilan par sens et par situation ; version libre sans joueur ni situation pour les autres ; jamais d'ITF."""
import datetime as dt
import json
import pathlib
import sys
import types

R_ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R_ / 'scripts'))
import decalages as D  # noqa: E402

UTC = dt.timezone.utc
T0 = dt.datetime(2027, 1, 16, 6, 0, tzinfo=UTC)


def _bc():
    return {'jannik sinner': {'tranches': [['1,25–1,50', 114, 98, 86.0, 74.0], ['1,01–1,25', 200, 180, 90.0, 89.0]],
                              'surfaces': {'Hard': {'favori': [150, 120, 80.0, 78.0], 'outsider': None}},
                              'derives': {'trois': {'c': [90, 30, 33.3, 34.0]}, 'v20': {'c': [20, 15, 75.0, 50.0]}}},
            'holger rune': {'tranches': [['1,50–1,80', 61, 27, 44.3, 61.0]], 'derives': {'trois': {'c': [92, 48, 52.2, 37.0]}}},
            'joueur itf': {'tranches': [['1,25–1,50', 300, 290, 96.7, 70.0]]}}


def _matchs():
    return [{'uid': 'm1', 'home': 'Jannik Sinner', 'away': 'Holger Rune', 'circuit': 'ATP', 'debut_utc': '2027-01-16T09:00:00+00:00',
             'surface': 'Hard', 'tournoi': 'Australian Open', 'meilleur_des': 3},
            {'uid': 'm2', 'home': 'Joueur Itf', 'away': 'X Y', 'circuit': 'ITF', 'debut_utc': '2027-01-16T09:00:00+00:00', 'surface': 'Hard'},
            {'uid': 'm3', 'home': 'Jannik Sinner', 'away': 'Holger Rune', 'circuit': 'ATP', 'debut_utc': '2027-01-18T09:00:00+00:00'}]


MOMENT = {'jannik sinner|holger rune': ('1,25–1,50', '2,20–3,00', 0.7, 0.3), 'holger rune|jannik sinner': ('2,20–3,00', '1,25–1,50', 0.3, 0.7),
          'joueur itf|x y': ('1,25–1,50', '3,00–5,00', 0.75, 0.25)}


def test_z_et_seuils():
    assert round(D.z_score(114, 98, 74.0), 1) == 2.9
    L = D.du_jour(_bc(), _matchs(), MOMENT, T0)
    ids = [e['id'] for e in L]
    assert 'm1|jannik sinner|tr|1,25–1,50' in ids                  # +12 pts sur 114 : retenu
    assert not any('|v20|' in i for i in ids)                        # 20 matchs : sous MIN_N
    assert not any('|trois|' in i and 'sinner' in i for i in ids)    # écart trop petit
    assert not any(e['uid'] in ('m2', 'm3') for e in L)              # ITF jamais ; hors fenêtre de 24 h
    rune = [e for e in L if e['cle'] == 'holger rune']
    assert {e['type'] for e in rune} == {'trois'}                   # sa tranche du moment (2,20–3,00) n'a pas de bilan
    assert all(abs(e['z']) >= 2 for e in L) and [abs(e['z']) for e in L] == sorted((abs(e['z']) for e in L), reverse=True)
    s = next(e for e in L if e['type'] == 'tr')
    assert s['sens'] == '+' and s['p0'] == 0.7 and s['role'] == 'favori' and s['pts'] == 12.0
    assert len([e for e in L if e['cle'] == 'jannik sinner']) <= D.PAR_JOUEUR


def test_figer_juger_bilan_libre(tmp_path):
    L = D.du_jour(_bc(), _matchs(), MOMENT, T0)
    J = {}
    assert D.figer(J, L, T0) == len(L)
    avant = json.dumps(J, sort_keys=True)
    L2 = [dict(e, reel=99.0) for e in L]
    assert D.figer(J, L2, T0 + dt.timedelta(hours=1)) == 0 and json.dumps(J, sort_keys=True) == avant   # jamais réécrit
    assert D.figer({}, L, dt.datetime(2027, 1, 16, 9, 30, tzinfo=UTC)) == 0                            # commencé : pas figé
    R = types.SimpleNamespace(hist={'jannik sinner': [('2027-01-16', 'A', 'AO', 'R1', 'Hard', 'Rune', 'holger rune', True, '6-4 3-6 6-2')],
                                    'holger rune': [('2027-01-16', 'A', 'AO', 'R1', 'Hard', 'Sinner', 'jannik sinner', False, '4-6 6-3 2-6')]})
    ev = {'trois': (1, 0.38, 2.5)}
    lignes = [(dt.date(2027, 1, 16), 'jannik sinner', 'holger rune', 'ATP', ev)]
    n = D.juger(J, R, lignes, T0 + dt.timedelta(hours=10))
    assert n == len(L)
    E = J['entrees']
    tr = next(e for e in E.values() if e['type'] == 'tr')
    assert tr['res'] == {'r': 1, 'p': 0.7}
    tro = next(e for e in E.values() if e['type'] == 'trois')
    assert tro['res'] == {'r': 1, 'p': 0.38}
    B = D.bilan(J)
    assert B['n'] == len(L) and B['plus']['n'] >= 1 and B['plus']['peu'] is True
    lib = D.libre(L)
    assert lib['offert']['circuit'] in ('ATP', 'WTA') and all(set(a) == {'debut', 'tournoi', 'circuit', 'sens', 'pts'} for a in lib['autres'])


def test_abandon_et_introuvable():
    J = {'entrees': {'a': {'debut': '2027-01-10T09:00Z', 'joueur': 'Jannik Sinner', 'adv': 'Holger Rune', 'type': 'tr', 'p0': 0.7, 'sens': '+', 'fige': '2027-01-10T08:00Z'},
                     'b': {'debut': '2027-01-01T09:00Z', 'joueur': 'Inconnu Z', 'adv': 'Holger Rune', 'type': 'tr', 'p0': 0.7, 'sens': '+', 'fige': '2027-01-01T08:00Z'}}}
    R = types.SimpleNamespace(hist={'jannik sinner': [('2027-01-10', 'A', 'X', 'R1', 'Hard', 'Rune', 'holger rune', True, '6-4 2-1 ret.')],
                                    'holger rune': []})
    D.juger(J, R, [], T0)
    assert J['entrees']['a']['res'] == {'void': 'abandon'} and J['entrees']['b']['res'] == {'void': 'introuvable'}


def test_construire(tmp_path, monkeypatch):
    monkeypatch.setattr(D, 'du_moment', lambda r, m: MOMENT)
    prec = tmp_path / 'prec.json'
    prec.write_text(json.dumps({'entrees': {'vieux|x|tr|1': {'debut': '2026-12-01T09:00Z', 'fige': '2026-12-01T08:00Z', 'sens': '+', 'type': 'tr',
                                                             'res': {'r': 1, 'p': 0.6}}}}), encoding='utf-8')
    L = D.construire(_bc(), _matchs(), str(tmp_path), str(tmp_path / 'out'), journal_prec=str(prec), maintenant=T0, journal=lambda *_: None)
    J = json.loads((tmp_path / 'out' / 'journal.json').read_text(encoding='utf-8'))
    assert 'vieux|x|tr|1' in J['entrees'] and len(J['entrees']) == 1 + len(L)
    lib = json.loads((tmp_path / 'out' / 'libre.json').read_text(encoding='utf-8'))
    assert 'liste' not in lib and lib['bilan']['n'] == 1
    jour = json.loads((tmp_path / 'out' / 'jour.json').read_text(encoding='utf-8'))
    assert len(jour['liste']) == len(L)
    for f in ('jour.json', 'libre.json'):
        t = (tmp_path / 'out' / f).read_text(encoding='utf-8')
        assert '"prix"' not in t and 'pinnacle' not in t.lower()


def test_branchements():
    p = (R_ / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert "DCM.construire(BC, (donnees or {}).get('matchs') or []" in p and "'decalages_prec', 'journal.json'" in p
    w = (R_ / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert 'telecharger --prefixe prive/site/decalages/ --vers decalages_prec' in w and '_site/decalages' in w and 'scripts/decalages.py' in w
    k = (R_ / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "export const DECALAGES = '/dc/jour.json'" in k and "if (chemin === DECALAGES) return DECALAGES_PUBLIC ? decalagesJour(req, env)" in k and "export const DECALAGES_PUBLIC = false;" in k   # 982
    i = (R_ / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert 'id="decalages"' in i and 'data-nav="dc"' not in i and 'chargerDecalages()' in i   # 982 : retirés du site ; 1025 : « Demande » quitte la barre (reste dans la fiche)
    assert "const DC_PUBLIC_T = false;" in i and 'data-dc-aller="menu"' not in i and 'data-dc-aller="haut"' not in i
    for mot in ('marché', 'Pinnacle', 'value', 'à jouer'):
        assert mot not in i[i.index('// 12/12/2026 (paquet 898'):i.index('function majBoutonCompte(){')]


def test_brouillon_x_du_decalage_offert():
    import post_x_tennis as P
    off = {'debut': '2027-01-16T09:00Z', 'tournoi': 'Australian Open', 'circuit': 'ATP', 'joueur': 'Jannik Sinner', 'adv': 'Holger Rune',
           'type': 'tr', 'q': '1,25–1,50', 'n': 114, 'v': 98, 'reel': 86.0, 'ann': 74.0, 'pts': 12.0, 'sens': '+'}

    class CF:
        def __init__(self, o): self.o = {P.CLE_DECALAGE: json.dumps({'offert': o}).encode()} if o else {}
        def get(self, k): return self.o.get(k)
    assert P.post_decalage(CF(off), T0) is None                      # 982 : coupé (décalages retirés du site)
    P.DECALAGE_X = True
    t = P.post_decalage(CF(off), T0)
    assert t.startswith('📊 Décalage du jour : Jannik Sinner, coté entre 1,25 et 1,50, gagne 86 % de ses matchs.')
    assert "n'en annonce que 74 %. 114 matchs." in t and "Aujourd'hui, 10 h 00 : face à Rune (Australian Open)." in t
    post, rep = P.scinder_x(t, P.QUESTIONS_X['decalage'])
    assert 'http' not in post and post.endswith('Ça t’étonne ?') and P.longueur_x(post) <= 280
    assert rep.endswith('https://gamesetalgo.com/?source=x#decalages')
    for mot in ('pari', 'value', 'joue', 'mise'):
        assert mot not in post.lower().replace('jouer', '')
    m = dict(off, type='trois', sens='-', reel=33.0, ann=45.0)
    assert 'Jannik Sinner va au 3e set dans 33 % de ses matchs. La cote en annonce 45 %.' in P.post_decalage(CF(m), T0)
    assert P.post_decalage(CF(dict(off, circuit='ITF')), T0) is None                                   # jamais d'ITF
    assert P.post_decalage(CF(off), T0 + dt.timedelta(hours=4)) is None                                # déjà commencé
    assert P.post_decalage(CF(None), T0) is None and P.post_decalage(None, T0) is None
    P.DECALAGE_X = False
