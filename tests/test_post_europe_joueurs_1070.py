"""1070 (18/12/2026, Lucas : « la même chose que pour la NBA » au basket européen) : le post des joueurs du soir
(EuroLeague, EuroCup — matchs OFFERTS seulement) et son bilan du lendemain, brouillons X au Telegram privé, une fois par
jour et par brouillon (état au coffre), lancés par le worker ; le bilan NBA suit le même format quand le post de la
veille est connu. Jamais de prix ni de conseil ; les journaux ne montrent ni texte ni nom. Pas de réseau."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import post_europe_joueurs as PE  # noqa: E402
import bilan_joueurs_x as BX  # noqa: E402
import post_nba_joueurs as PJ  # noqa: E402

UTC = dt.timezone.utc
NOMS = ('Nunn', 'Lessort', 'Sloukas', 'Hezonja', 'Tavares', 'Campazzo', 'Hall', 'De Colo', 'Vezenkov', 'Moore', 'Bryant', 'Green')


# ------------------------------------------------------------------------------------------------- faux basket.json
def r18(mn, pts, reb, pas, inter=1, ctr=0):
    r = [0] * 18
    r[0], r[1], r[10], r[11], r[12], r[14] = mn, pts, reb, pas, inter, ctr
    return r


def J(pid, nom, pts, reb, pas, incertain=False, r=None, comp='E', td=None):
    j = {'id': f'{comp}:{pid}', 'nom': nom, 's': {
        'minutes': [28.0, 20.0, 34.0, 1], 'points': [pts, round(pts * 0.45, 1), round(pts * 1.6, 1), 1],
        'rebonds': [reb, round(reb * 0.4, 1), round(reb * 1.7, 1), 0], 'passes': [pas, round(pas * 0.3, 1), round(pas * 1.8, 1), 0]},
        'presence': [5, 5], 'h2h': []}
    if incertain:
        j['incertain'] = 1
    if r is not None:
        j['r'] = r
    if td is not None:
        j['td'] = td
    return j


def M(mid, comp, debut, dom, ext, joueurs, offert=True, statut='a_venir'):
    return {'id': mid, 'comp': comp, 'date': debut[:10], 'heure': '20:00', 'tour': 'RS', 'debut': debut, 'statut': statut,
            'offert': offert, 'p_dom': 58.0, 'score_dom': 84.0, 'score_ext': 80.0,
            'dom': {'code': dom[:3].upper(), 'nom': dom.upper(), 'usuel': dom},
            'ext': {'code': ext[:3].upper(), 'nom': ext.upper(), 'usuel': ext}, 'joueurs': joueurs}


def doc_jeudi(genere='2026-12-18T07:40:00+00:00'):
    """Jeudi 18/12/2026 : deux matchs EuroLeague offerts ce soir, un non offert, un EuroCup demain."""
    return {'genere_le': genere, 'saison': 2025, 'bilan_direct': {'depuis': '2026-12-08'}, 'matchs': [
        M('E2025_150', 'E', '2026-12-18T19:00Z', 'Panathinaikos', 'Real Madrid',
          {'dom': [J('P1', 'NUNN, KENDRICK', 17.8, 2.9, 4.6), J('P2', 'LESSORT, MATHIAS', 13.9, 6.1, 1.2), J('P3', 'SLOUKAS, KOSTAS', 9.4, 2.1, 6.3)],
           'ext': [J('R1', 'HEZONJA, MARIO', 15.2, 5.0, 2.1), J('R2', 'TAVARES, WALTER', 10.8, 7.9, 1.0),
                   J('R3', 'CAMPAZZO, FACUNDO', 22.0, 2.5, 9.9, incertain=True)]}),
        M('E2025_151', 'E', '2026-12-18T19:45Z', 'Fenerbahçe', 'ASVEL',
          {'dom': [J('F1', 'HALL, DEVON', 11.2, 2.8, 4.1)], 'ext': [J('A1', 'DE COLO, NANDO', 16.4, 2.2, 3.5)]}),
        M('E2025_152', 'E', '2026-12-18T19:30Z', 'Olympiacos', 'Monaco', {'dom': [J('O1', 'VEZENKOV, SASHA', 24.0, 6.0, 1.5)], 'ext': []}, offert=False),
        M('U2025_80', 'U', '2026-12-19T18:00Z', 'Bourg', 'Hapoel Jerusalem', {'dom': [J('B1', 'MOORE, ETAN', 25.0, 3.0, 3.0, comp='U')], 'ext': []})]}


def doc_vendredi(genere='2026-12-19T07:40:00+00:00', fini=True):
    """Vendredi 19/12/2026 au matin : les matchs de jeudi sont terminés (feuilles « r ») ; un EuroCup offert ce soir."""
    st = 'termine' if fini else 'a_venir'
    rr = (lambda *a: r18(*a)) if fini else (lambda *a: None)
    return {'genere_le': genere, 'matchs': [
        M('E2025_150', 'E', '2026-12-18T19:00Z', 'Panathinaikos', 'Real Madrid',
          {'dom': [J('P1', 'NUNN, KENDRICK', 17.0, 3.0, 4.5, r=rr(31, 27, 3, 6)), J('P2', 'LESSORT, MATHIAS', 14.0, 6.0, 1.2, r=rr(26, 15, 9, 1)),
                   J('P3', 'SLOUKAS, KOSTAS', 9.0, 2.0, 6.0, r=rr(24, 6, 2, 4))],
           'ext': [J('R1', 'HEZONJA, MARIO', 15.0, 5.0, 2.0, r=rr(0, 0, 0, 0))]}, statut=st),
        M('E2025_151', 'E', '2026-12-18T19:45Z', 'Fenerbahçe', 'ASVEL',
          {'dom': [J('F1', 'HALL, DEVON', 11.0, 2.8, 4.0, r=rr(29, 8, 3, 5))],
           'ext': [J('A1', 'DE COLO, NANDO', 16.0, 2.2, 3.5, r=rr(30, 4, 1, 2))]}, statut=st),
        M('U2025_80', 'U', '2026-12-19T18:00Z', 'Bourg', 'Hapoel Jerusalem',
          {'dom': [J('B1', 'MOORE, ETAN', 25.0, 3.0, 3.0, comp='U')],
           'ext': [J('H1', 'BRYANT, ELIJAH', 14.0, 2.0, 3.0, comp='U'), J('H2', 'GREEN, JAVONTE', 12.0, 7.0, 2.0, comp='U')]})]}


class Coffre:
    def __init__(self, d=None):
        self.d = dict(d or {})

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v, **kw):
        self.d[k] = v


def paris(j, h, mn=7):
    """Heure de Paris en décembre (UTC + 1)."""
    return dt.datetime(2026, 12, j, h - 1, mn, tzinfo=UTC)


# ------------------------------------------------------------------------------------------------- le post du soir
def test_post_du_soir():
    t, poste = PE.soir(doc_jeudi(), paris(18, 12))
    post, rep = PE.PO.scinder_x(t, PE.QUESTION, PE.LIMITE_LONGUE)
    assert post.startswith("🏀 EuroLeague ce soir · les joueurs vus par l'algo")
    assert '⭐ Nunn (Panathinaikos) : 17,8 pts · 2,9 reb · 4,6 pas' in post
    assert '⭐ De Colo (ASVEL) : 16,4 pts · 2,2 reb · 3,5 pas' in post and '⭐ Hezonja (Real Madrid) : 15,2 pts' in post
    assert '🅰️ Meilleur passeur attendu : Sloukas (Panathinaikos), 6,3 passes' in post
    for absent in ('Campazzo', 'Vezenkov', 'Moore', 'Triple-double'):          # incertain, non offert, demain, pas publié
        assert absent not in t
    assert post.endswith(PE.QUESTION) and 'http' not in post and 'https://gamesetalgo.com/basket?source=x' in rep
    assert PE.PO.longueur_x(post) <= PE.LIMITE_LONGUE and not PE.PO.mots_interdits(t)
    assert poste['comp'] == 'EuroLeague' and [x['nom'] for x in poste['joueurs']] == ['Nunn', 'De Colo', 'Hezonja']
    assert poste['joueurs'][0] == {'id': 'E:P1', 'match': 'E2025_150', 'nom': 'Nunn', 'eq': 'Panathinaikos', 'stat': 'points', 'v': [17.8, 8.0, 28.5]}
    assert poste['extras'][0]['stat'] == 'passes' and 'td' not in poste
    d = doc_jeudi()                                     # après le début des matchs : plus rien à annoncer
    assert PE.soir(d, paris(18, 21)) == (None, None)


def test_titres_triple_double_et_combinaison():
    d = doc_jeudi()
    d['matchs'][1]['comp'] = 'U'
    assert PE.soir(d, paris(18, 12))[0].startswith("🏀 EuroLeague & EuroCup ce soir")
    d['matchs'][0]['comp'] = 'U'
    assert PE.soir(d, paris(18, 12))[0].startswith("🏀 EuroCup ce soir")
    d = doc_jeudi()
    d['matchs'][0]['joueurs']['dom'][0]['td'] = 7.6        # un triple-double publié au-dessus de 5 % : il remplace le passeur
    d['matchs'][0]['joueurs']['dom'][0]['c'] = {'pts_reb_pas': [25.3, 16.0, 36.0, 1]}
    t, poste = PE.soir(d, paris(18, 12))
    assert '🎯 Triple-double le plus probable : Nunn (Panathinaikos) 8 %' in t and 'passeur' not in t
    assert '⭐ Nunn (Panathinaikos) : 17,8 pts · 25,3 pts+reb+pas' in t
    assert poste['td'] == {'id': 'E:P1', 'match': 'E2025_150', 'nom': 'Nunn', 'p': 7.6} and poste['joueurs'][0]['stat'] == 'pts_reb_pas'
    d['matchs'][0]['joueurs']['dom'][0]['td'] = 3.0        # sous 5 % : pas de triple-double
    assert 'Triple-double' not in PE.soir(d, paris(18, 12))[0]
    d = doc_jeudi()
    d['matchs'] = d['matchs'][1:2]                         # moins de 3 joueurs sûrs : pas de post
    assert PE.soir(d, paris(18, 12)) == (None, None)


# ------------------------------------------------------------------------------------------------- le bilan
def test_bilan_du_lendemain():
    _, poste = PE.soir(doc_jeudi(), paris(18, 12))
    t, complet, q = PE.bilan(poste, doc_vendredi(), paris(19, 9))
    assert complet and q is None                           # un match offert ce soir : « Ce soir, on remet ça »
    post, rep = PE.PO.scinder_x(t, q, PE.LIMITE_BILAN)
    assert post.startswith("🏀 EuroLeague hier soir · bilan des joueurs vus par l'algo")
    assert 'Hier, on demandait qui dépasserait sa projection. Réponse : Nunn seulement.' in post
    assert "✅ Nunn : 27 pts (projection 17,8), dans la fourchette de l'algo" in post
    assert "❌ De Colo : 4 (projection 16,4). Sous la fourchette (7,4–26,2) : l'algo l'avait surestimé." in post
    assert "⏸️ Hezonja n'a pas joué (projection « s'il joue »)" in post
    assert "✅ Meilleur passeur attendu, Sloukas : 4 passes (projection 6,3), un peu en dessous, mais dans la fourchette de l'algo" in post
    assert post.endswith(BX.ENCORE) and 'http' not in post and 'https://gamesetalgo.com/basket?source=x' in rep
    assert not PE.PO.mots_interdits(t)
    t2, complet2, _ = PE.bilan(poste, doc_vendredi(fini=False), paris(19, 9))
    assert t2 is None and not complet2                     # matchs pas encore terminés dans le fichier


def test_verdicts_et_triple_double():
    assert BX.verdict(45, 42.6, 31.6, 54.6)[0] == '✅'
    e, p = BX.verdict(48, 31.8, 22.0, 42.0)
    assert e == '⚠️' and 'sous-estimé' in p and 'clairement' not in p
    e, p = BX.verdict(60, 31.8, 22.0, 42.0)
    assert e == '⚠️' and p == "Il explose la fourchette (22–42), et l'algo l'avait clairement sous-estimé."
    assert BX.verdict(2, 30.0, 20.0, 40.0)[1].startswith('Bien sous la fourchette') and BX.verdict(6, 16.4, 7.4, 26.2)[0] == '❌'
    td = {'nom': 'Jokic', 'p': 24.0}
    R = lambda p, r, a, i=1, c=0: dict(zip(BX.NOMS18, [float(x) for x in r18(35, p, r, a, i, c)]))   # noqa: E731
    assert BX.ligne_td(td, R(29, 11, 9)) == '🎯 Triple-double de Jokic, donné à 24 % : manqué pour une seule passe 😬'
    assert BX.ligne_td(td, R(29, 8, 12)) == '🎯 Triple-double de Jokic, donné à 24 % : manqué pour 2 rebonds 😬'
    assert BX.ligne_td(td, R(29, 11, 10)) == '🎯 Triple-double de Jokic, donné à 24 % : réussi ✅ (29 pts, 11 reb, 10 passes)'
    assert BX.ligne_td(td, R(19, 4, 5)) == '🎯 Triple-double de Jokic, donné à 24 % : manqué (19 pts, 4 reb, 5 passes)'
    assert BX.ligne_td(td, 'absent').endswith(": il n'a pas joué")
    assert BX.court('DE COLO, NANDO') == 'De Colo' and BX.court('Shai Gilgeous-Alexander') == 'Gilgeous-Alexander'


# ------------------------------------------------------------------------------------------------- le passage
def test_passage_deux_jours():
    cf, envois, journal = Coffre({PE.CLE_DOC: json.dumps(doc_jeudi()).encode()}), [], []
    ok = lambda t: envois.append(t) or True               # noqa: E731
    jl = journal.append
    assert PE.passage(cf, paris(18, 8), ok, jl) == 'tot'
    assert PE.passage(cf, paris(18, 10), ok, jl) == 'deja' and not envois     # pas de post hier : pas de bilan
    E = json.loads(cf.d[PE.CLE_ETAT])
    assert E['jour'] == '2026-12-18' and E['bilan'] and not E.get('soir')
    assert PE.passage(cf, paris(18, 12), ok, jl) == 'envoye' and len(envois) == 1
    assert envois[0].startswith('📝 Brouillon X (EuroLeague, les joueurs du soir)') and '↪️' in envois[0]
    assert envois[0].split('↪️')[0].rstrip().endswith(PE.QUESTION)
    assert json.loads(cf.d[PE.CLE_ETAT])['poste']['jour'] == '2026-12-18'
    assert PE.passage(cf, paris(18, 13), ok, jl) == 'deja' and len(envois) == 1
    # vendredi : le fichier du matin n'a pas encore les feuilles → on attend ; puis le bilan part, puis le post du soir
    cf.d[PE.CLE_DOC] = json.dumps(doc_vendredi(fini=False)).encode()
    assert PE.passage(cf, paris(19, 9), ok, jl) == 'attente' and len(envois) == 1
    assert json.loads(cf.d[PE.CLE_ETAT])['veille']['jour'] == '2026-12-18'
    cf.d[PE.CLE_DOC] = json.dumps(doc_vendredi()).encode()
    assert PE.passage(cf, paris(19, 10), ok, jl) == 'envoye' and len(envois) == 2
    assert envois[1].startswith("📝 Brouillon X (EuroLeague, bilan des joueurs d'hier soir)") and 'Réponse : Nunn seulement.' in envois[1]
    assert PE.passage(cf, paris(19, 11), ok, jl) == 'deja'
    assert PE.passage(cf, paris(19, 12), ok, jl) == 'envoye' and len(envois) == 3
    assert "🏀 EuroCup ce soir · les joueurs vus par l'algo" in envois[2] and 'Moore (Bourg)' in envois[2]
    assert PE.passage(cf, paris(19, 22), ok, jl) == 'deja'
    for ligne in journal:                                 # le journal (public) : ni texte, ni nom
        assert not any(n in ligne for n in NOMS) and 'gamesetalgo' not in ligne


def test_passage_attente_echec_interdit_et_rien():
    jl = lambda *_: None                                  # noqa: E731
    vieux = Coffre({PE.CLE_DOC: json.dumps(doc_jeudi('2026-12-17T21:00:00+00:00')).encode()})
    assert PE.passage(vieux, paris(18, 12), lambda t: True, jl) == 'attente'
    assert not json.loads(vieux.d[PE.CLE_ETAT]).get('soir')
    cf = Coffre({PE.CLE_DOC: json.dumps(doc_jeudi()).encode()})
    assert PE.passage(cf, paris(18, 12), lambda t: False, jl) == 'echec'
    assert not json.loads(cf.d[PE.CLE_ETAT]).get('soir')          # pas noté : le passage suivant réessaie
    d = doc_jeudi()
    d['matchs'][0]['joueurs']['dom'][0]['nom'] = 'COTE, JEAN'      # garde-fou : un mot interdit retient le brouillon
    assert PE.passage(Coffre({PE.CLE_DOC: json.dumps(d).encode()}), paris(18, 12), lambda t: True, jl) == 'interdit'
    d = doc_jeudi()
    d['matchs'] = []
    cf = Coffre({PE.CLE_DOC: json.dumps(d).encode()})
    assert PE.passage(cf, paris(18, 12), lambda t: True, jl) == 'rien'
    E = json.loads(cf.d[PE.CLE_ETAT])
    assert E['soir'] and E['bilan'] and 'poste' not in E
    # un post il y a deux jours ne fait pas de bilan
    cf = Coffre({PE.CLE_DOC: json.dumps(doc_vendredi()).encode(),
                 PE.CLE_ETAT: json.dumps({'jour': '2026-12-17', 'soir': True, 'poste': {'jour': '2026-12-17', 'comp': 'EuroLeague', 'joueurs': []}}).encode()})
    assert PE.passage(cf, paris(19, 10), lambda t: True, jl) == 'deja'


def test_essai_sans_reseau(tmp_path, capsys):
    f = tmp_path / 'basket.json'
    d = doc_jeudi()
    maintenant = dt.datetime.now(UTC)
    for i, m in enumerate(d['matchs']):                   # des matchs ce soir, quelle que soit l'heure de l'essai
        m['debut'] = (maintenant + dt.timedelta(minutes=5 + i)).strftime('%Y-%m-%dT%H:%MZ')
    f.write_text(json.dumps(d), encoding='utf-8')
    assert PE.main(['post_europe_joueurs.py', '--essai', str(f)]) == 0
    sortie = capsys.readouterr().out
    assert 'les joueurs vus par' in sortie or 'pas de post ce soir' in sortie


# ------------------------------------------------------------------------------------------------- NBA : le nouveau bilan
def _nba(gen, fini):
    def j(nom, pts, pra, td=None, r=None):
        x = {'id': 'N:' + nom, 'nom': nom, 's': {'points': [pts, pts - 9, pts + 10, 1]}, 'c': {'pts_reb_pas': [pra, pra - 10, pra + 10, 1]}}
        if td is not None:
            x['td'] = td
        if r and fini:
            x['r'] = r
        return x
    return {'genere_le': gen, 'matchs': [
        {'id': 'N1', 'offert': True, 'statut': 'termine' if fini else 'a_venir', 'debut': '2026-12-18T00:30Z',
         'dom': {'nom': 'Dallas Mavericks'}, 'ext': {'nom': 'Denver Nuggets'},
         'joueurs': {'dom': [j('Cooper Flagg', 24.1, 42.6, r=r18(36, 27, 10, 8))],
                     'ext': [j('Nikola Jokic', 27.9, 41.6, 24.0, r18(35, 29, 11, 9)), j('Jamal Murray', 20.3, 31.8, r=r18(38, 36, 5, 7))]}},
        {'id': 'N9', 'offert': True, 'statut': 'a_venir', 'debut': '2026-12-19T01:00Z', 'dom': {'nom': 'Boston Celtics'}, 'ext': {'nom': 'Miami Heat'},
         'joueurs': {'dom': [j('Jayson Tatum', 27.0, 44.0)], 'ext': [j('Bam Adebayo', 18.0, 33.0), j('Tyler Herro', 21.0, 30.0)]}}]}


def test_nba_bilan_au_format_de_lucas():
    cf = Coffre({PJ.CLE_DOC: json.dumps(_nba('2026-12-17T15:00:00+00:00', False)).encode(),
                 PJ.CLE_ETAT: json.dumps({'jour': '2026-12-17', 'hier': True, 'arena': True}).encode()})
    envois = []
    ok = lambda t: envois.append(t) or True               # noqa: E731
    assert PJ.passage(cf, dt.datetime(2026, 12, 17, 16, 30, tzinfo=UTC), ok, lambda *_: None) == 'envoye'
    P = json.loads(cf.d[PJ.CLE_ETAT])['poste']
    assert [x['nom'] for x in P['joueurs']] == ['Jokic', 'Flagg', 'Murray'] and P['td']['p'] == 24.0
    cf.d[PJ.CLE_DOC] = json.dumps(_nba('2026-12-18T15:00:00+00:00', True)).encode()
    envois.clear()
    assert PJ.passage(cf, dt.datetime(2026, 12, 18, 16, 30, tzinfo=UTC), ok, lambda *_: None) == 'envoye'
    b = next(e for e in envois if 'bilan des joueurs' in e)
    post = b.split('↪️')[0]
    assert "🏀 NBA cette nuit · bilan des joueurs vus par l'algo" in post and 'Réponse : les trois.' in post
    assert '✅ Jokic : 49 pts+reb+pas (projection 41,6), avec 29 pts, 11 reb et 9 passes' in post
    assert "✅ Flagg : 45 (projection 42,6), dans la fourchette de l'algo" in post
    assert "⚠️ Murray : 48 (projection 31,8). Au-dessus de la fourchette (21,8–41,8) : l'algo l'avait sous-estimé." in post
    assert '🎯 Triple-double de Jokic, donné à 24 % : manqué pour une seule passe 😬' in post
    assert post.rstrip().endswith(BX.ENCORE) and 'http' not in post and PJ.QUESTION_HIER not in post
    assert not PJ.PO.mots_interdits(b)
    # sans post la veille : l'ancien brouillon 920 (projections_hier), inchangé
    assert PJ.texte_hier({'projections_hier': []}, dt.datetime(2026, 12, 18, 16, 30, tzinfo=UTC), None) is None


# ------------------------------------------------------------------------------------------------- branchements
def test_workflow_worker_et_deploiement():
    w = (R / '.github' / 'workflows' / 'basket_post_europe.yml').read_text(encoding='utf-8')
    nom = w.split('\n', 1)[0]
    assert nom.startswith('name: ') and ': ' not in nom[len('name: '):]
    for f in ('/basket/post_offerts.py', '/basket/post_europe_joueurs.py', '/basket/bilan_joueurs_x.py', '/scripts/r2_io.py',
              '/simulateur/telegram_envoi.py'):
        assert f in w
    assert 'run: python basket/post_europe_joueurs.py' in w and 'workflow_dispatch:' in w
    assert 'echo' not in w and 'cat ' not in w                                   # rien du texte au journal
    n = (R / '.github' / 'workflows' / 'nba_post_joueurs.yml').read_text(encoding='utf-8')
    assert '/basket/bilan_joueurs_x.py' in n
    k = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "/actions/workflows/basket_post_europe.yml/dispatches" in k and f"POST_EUROPE_ETAT = '{PE.CLE_ETAT}'" in k
    assert 'basketPostEurope(env).catch(() => null)' in k
    d = (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_post_europe_1070.mjs' in d
    assert PE.CLE_ETAT == 'prive/basket/post_joueurs_europe.json' and PE.LIEN == 'https://gamesetalgo.com/basket?source=x'
