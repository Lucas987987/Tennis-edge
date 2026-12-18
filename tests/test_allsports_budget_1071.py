"""1071 (18/12/2026, Lucas : « Adapte le ping pong et le badminton ») — budget du jour d'AllSportsApi en formule gratuite
(100 requêtes par jour) : formule (variable, limite détectée, date), parts par consommateur et par priorité, réserve,
recalage sur les en-têtes, remise à zéro, alerte privée une fois par jour avant 20 h, coffre partagé sans écrasement,
et les passages économes du tennis de table et du badminton. Aucun réseau : faux clients, faux coffre, tmp_path."""
import datetime as dt
import importlib.util
import io
import json
import os
import re
import sys

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
sys.path.insert(0, os.path.join(R, 'tennis_de_table'))
sys.path.insert(0, os.path.join(R, 'badminton'))
import allsports as AS  # noqa: E402
import allsports_budget as AB  # noqa: E402

UTC = dt.timezone.utc


def h(jour, heure, minute=0, mois=12):
    return dt.datetime(2026, mois, jour, heure, minute, tzinfo=UTC)


@pytest.fixture(autouse=True)
def propre(monkeypatch):
    """Jamais de coffre réel, jamais de variable de dépôt héritée ; la détection repart de zéro."""
    for v in ('ALLSPORTS_FORMULE', 'ALLSPORTS_BUDGET_R2', 'ALLSPORTS_CONSOMMATEUR', 'TELEGRAM_TOKEN', 'TELEGRAM_CHAT_ID'):
        monkeypatch.delenv(v, raising=False)
    AS.DETECTION.update(basic=False, charge=True)
    yield
    AS.DETECTION.update(basic=False, charge=False)


class Coffre:
    """Faux coffre R2 : get_with_etag / put(if_match, create_only) ; « course » simule un autre workflow."""

    def __init__(self):
        self.objets, self.n_put, self.course = {}, 0, None

    def get_with_etag(self, cle):
        if cle not in self.objets:
            return None
        return self.objets[cle]

    def put(self, cle, data, content_type=None, if_match=None, create_only=False):
        if self.course:
            f, self.course = self.course, None
            f(self)
        actuel = self.objets.get(cle)
        if (create_only and actuel) or (if_match and (not actuel or actuel[1] != if_match)):
            raise type('PreconditionFailed', (Exception,), {})(cle)
        self.n_put += 1
        etag = f'e{self.n_put}'
        self.objets[cle] = (bytes(data), etag)
        return etag

    def etat(self):
        return json.loads(self.objets[AB.CLE][0])


def budget(cons, coffre=None, quand=None, formule='basic', envoyer=None, vus=None):
    q = {'m': quand or h(27, 9)}
    b = AB.Budget(cons, store=coffre, maintenant=lambda: q['m'], formule=formule,
                  envoyer=envoyer or (lambda t: True), journal=(vus.append if vus is not None else (lambda x: None)))
    b.q = q
    return b


def depenser(b, n, entetes=None):
    ok = 0
    for _ in range(n):
        permis, _ = b.autoriser()
        if not permis:
            break
        b.noter(entetes or {})
        ok += 1
    return ok


# ------------------------------------------------------------------ formule
def test_formule_variable_puis_detection_puis_date(monkeypatch):
    assert AS.FIN_PRO_DEFAUT == '2026-12-27'
    monkeypatch.delenv('ALLSPORTS_FIN_PRO', raising=False)
    monkeypatch.setattr(AS, 'FIN_PRO', AS.FIN_PRO_DEFAUT)
    assert AS.formule(h(26, 23, 59)) == 'pro' and AS.formule(h(27, 0, 0)) == 'basic'      # Pro inchangé jusqu'au 26 inclus
    monkeypatch.setenv('ALLSPORTS_FORMULE', 'pro')
    assert AS.formule(h(30, 9)) == 'pro'
    AS.DETECTION['basic'] = True
    assert AS.formule(h(20, 9)) == 'pro'                                                    # la variable l'emporte toujours
    monkeypatch.setenv('ALLSPORTS_FORMULE', '')                                             # variable absente (vars vide)
    assert AS.formule(h(20, 9)) == 'basic'                                                  # limite ≤ 100 détectée
    AS.DETECTION['basic'] = False
    monkeypatch.setenv('ALLSPORTS_FORMULE', 'basic')
    assert AS.formule_gratuite(h(20, 9))


def test_detection_par_l_entete_gardee_au_coffre(monkeypatch):
    monkeypatch.setenv('ALLSPORTS_FIN_PRO', '9999-12-31')
    cf = Coffre()
    b = budget('tt_pronostics', cf, quand=h(20, 9), formule=None)
    assert b.formule() == 'pro'
    b.noter({'X-RateLimit-Requests-Limit': '5000000', 'x-ratelimit-requests-remaining': '4999000'})
    assert b.formule() == 'pro' and cf.n_put == 0                                           # Pro : rien n'est écrit
    vus = []
    b.journal = vus.append
    b.noter({'x-ratelimit-requests-limit': '100', 'x-ratelimit-requests-remaining': '80'})
    assert b.formule() == 'basic' and AS.formule_gratuite(h(20, 9)) and cf.etat()['basic_detecte']
    assert any('formule gratuite détectée' in v for v in vus)
    AS.DETECTION.update(basic=False)
    b2 = budget('foot_absents', cf, quand=h(20, 10), formule=None)                         # un autre workflow : relu au coffre
    assert b2.formule() == 'basic'


def test_detection_gardee_lue_par_formule_dans_un_workflow(monkeypatch):
    monkeypatch.setenv('ALLSPORTS_FIN_PRO', '9999-12-31')
    cf = Coffre()
    cf.objets[AB.CLE] = (json.dumps({'periode': '2026-12-20', 'basic_detecte': '2026-12-20T08:00:00Z'}).encode(), 'e0')
    monkeypatch.setattr(AB, 'store_depuis_env', lambda environ=None: cf)
    AS.DETECTION.update(basic=False, charge=False)
    assert AS.formule(h(20, 9)) == 'pro'                                                     # hors workflow : jamais lu
    AS.DETECTION.update(basic=False, charge=False)
    monkeypatch.setenv('ALLSPORTS_BUDGET_R2', '1')
    assert AS.formule(h(20, 9)) == 'basic'


# ------------------------------------------------------------------ parts, réserve, priorités
def test_repartition_ecrite_avant_le_code():
    parts = {c: p for c, (_, p) in AB.PARTS.items()}
    assert sum(parts.values()) + AB.RESERVE_PCT == 100 and AB.RESERVE_PCT == 10 and AB.LIMITE_BASIC == 100
    assert parts['historique'] == 0 and parts['direct'] == 0
    prio = {c: p for c, (p, _) in AB.PARTS.items()}
    assert prio['tt_pronostics'] == prio['bad_pronostics'] == prio['tt_collecte'] == prio['bad_collecte'] == 1
    assert prio['direct'] == 2 and prio['foot_absents'] == 3 and prio['historique'] == 4
    src = open(os.path.join(R, 'scripts', 'allsports_budget.py'), encoding='utf-8').read()
    assert src.index('RÉPARTITION (écrite AVANT le code') < src.index('PARTS = {')


def test_part_du_consommateur_puis_refus():
    b = budget('tt_pronostics')
    assert depenser(b, 50) == AB.part_de('tt_pronostics') == 31
    ok, raison = b.autoriser()
    assert not ok and 'part du jour' in raison
    assert budget('historique').autoriser()[0] is False                                    # collectes d'historique, sondes
    assert budget('direct').autoriser()[0] is False


def test_les_parts_du_site_sont_protegees_et_la_reserve_jamais_depensee():
    cf = Coffre()
    # quelqu'un d'autre a déjà pris 40 requêtes (RapidAPI le dit) : le foot ne mange pas la part du site
    f = budget('foot_absents', cf)
    f.noter({'x-ratelimit-requests-limit': '100', 'x-ratelimit-requests-remaining': '59'})
    assert f.etat['externe'] == 40
    assert f.autoriser()[0] is False                                                         # 59 − 10 − 60 restant des parts du site
    tt = budget('tt_pronostics', cf)
    assert depenser(tt, 100) == 31
    bad = budget('bad_pronostics', cf)
    # restant estimé = 100 − 40 externe − 1 foot − 31 − n ; le site s'arrête quand il ne couvre plus la réserve
    assert depenser(bad, 100) == 100 - 40 - 1 - 31 - 10
    for cons in ('tt_collecte', 'bad_collecte', 'foot_absents'):
        assert depenser(budget(cons, cf), 10) == 0
    fin = budget('tt_pronostics', cf)
    assert fin.restant_estime() == fin.reserve() == 10                                       # la réserve n'est jamais entamée


def test_recalage_sur_le_restant_reel():
    b = budget('tt_pronostics')
    depenser(b, 5)
    b.noter({'x-ratelimit-requests-limit': '100', 'x-ratelimit-requests-remaining': '90'})   # 6 à nous, 4 ailleurs
    assert b.etat['externe'] == 4 and b.utilises() == 10 and b.restant_estime() == 90
    b.noter({'x-ratelimit-requests-limit': '100', 'x-ratelimit-requests-remaining': '93'})   # RapidAPI compte moins : on suit
    assert b.etat['externe'] == 0


def test_remise_a_zero_par_l_entete_puis_par_le_jour_utc():
    b = budget('tt_pronostics', quand=h(27, 9))
    depenser(b, 31)
    assert not b.autoriser()[0]
    b.noter({'x-ratelimit-requests-reset': str(3 * 3600)})                                  # remise à 12 h UTC
    b.q['m'] = h(27, 11, 59)
    assert not b.autoriser()[0]
    b.q['m'] = h(27, 12, 1)
    assert b.autoriser()[0] and b.etat['par'] == {}
    assert abs(b.etat['reset_le'] - h(28, 12).timestamp()) < 120                             # prochaine remise prévue
    sans = budget('tt_pronostics', quand=h(27, 23, 50))
    depenser(sans, 31)
    sans.q['m'] = h(28, 0, 5)                                                                # sans en-tête : jour UTC
    assert sans.autoriser()[0]


# ------------------------------------------------------------------ alerte
def test_alerte_une_fois_avant_20h_sans_nom():
    msgs = []
    cf = Coffre()
    b = budget('tt_pronostics', cf, quand=h(27, 14), envoyer=lambda t: msgs.append(t) or True)
    depenser(b, 40)
    b.autoriser()
    b2 = budget('tt_pronostics', cf, quand=h(27, 15), envoyer=lambda t: msgs.append(t) or True)
    b2.autoriser()
    assert len(msgs) == 1 and 'budget du jour épuisé' in msgs[0] and 'tt_pronostics 31/31' in msgs[0]
    assert 'Joueur' not in msgs[0] and cf.etat()['alerte'] == '2026-12-27'
    tard = []
    c = budget('bad_pronostics', quand=h(27, 20, 30), envoyer=lambda t: tard.append(t) or True)   # 21 h 30 à Paris
    depenser(c, 30)
    c.autoriser()
    assert tard == []
    rien = []
    budget('historique', envoyer=lambda t: rien.append(t)).autoriser()                     # arrêté par principe : pas d'alerte
    assert rien == []


def test_telegram_sans_secrets_ne_part_pas(monkeypatch):
    def interdit(*a, **k):
        raise AssertionError('réseau')
    monkeypatch.setattr(AB.urllib.request, 'urlopen', interdit)
    assert AB.envoyer_telegram('x') is False


# ------------------------------------------------------------------ coffre partagé
def test_deux_workflows_en_meme_temps_ne_s_ecrasent_pas():
    cf = Coffre()
    a = budget('tt_pronostics', cf)
    b = budget('bad_pronostics', cf)
    depenser(a, 3)
    depenser(b, 2)                                                                           # b avait un etag périmé
    assert cf.etat()['par'] == {'tt_pronostics': 3, 'bad_pronostics': 2}
    a.noter({})
    assert cf.etat()['par'] == {'tt_pronostics': 4, 'bad_pronostics': 2}


def test_formule_pro_ne_refuse_ni_n_ecrit_rien():
    cf = Coffre()
    b = budget('historique', cf, formule='pro')
    assert depenser(b, 500) == 500 and cf.n_put == 0
    assert 'formule pro' in b.fin() and cf.n_put == 0


def test_consommateur_par_defaut():
    assert AB.consommateur_par_defaut({}, '/x/pronostics_tt.py') == 'tt_pronostics'
    assert AB.consommateur_par_defaut({}, 'collecte_badminton.py') == 'bad_collecte'
    assert AB.consommateur_par_defaut({}, 'sonde_sports.py') == 'historique'
    assert AB.consommateur_par_defaut({'ALLSPORTS_CONSOMMATEUR': 'foot_absents'}, 'x.py') == 'foot_absents'
    assert AB.store_depuis_env({}) is None


# ------------------------------------------------------------------ le client
class Rep:
    def __init__(self, entetes):
        self.status, self.headers = 200, entetes

    def read(self):
        return b'{"events": []}'

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_client_refuse_avant_le_reseau_et_se_recale():
    appels = []

    def ouvrir(req, timeout=None):
        appels.append(req.full_url)
        return Rep({'x-ratelimit-requests-limit': '100', 'x-ratelimit-requests-remaining': str(99 - len(appels))})
    b = budget('bad_collecte')
    c = AS.Client('k', ouvrir=ouvrir, pause=0, budget=b, reserve=0)
    for _ in range(3):
        c.get('/api/badminton/x')
    with pytest.raises(AS.Arret) as e:
        c.get('/api/badminton/x')
    assert len(appels) == 3 and 'part du jour' in str(e.value) and b.etat['limite'] == 100
    assert 'k' not in b.bilan().split() and 'bad_collecte 3/3' in b.bilan()
    autre = AS.Client('k', ouvrir=ouvrir, pause=0, hote='autre.p.rapidapi.com')              # une autre API : aucun budget
    autre.get('/x')
    assert autre.budget is None


def test_client_sans_budget_donne_en_cree_un_par_defaut(monkeypatch):
    monkeypatch.setenv('ALLSPORTS_FORMULE', 'basic')
    monkeypatch.setenv('ALLSPORTS_CONSOMMATEUR', 'historique')
    vus = []
    c = AS.Client('k', ouvrir=lambda r, timeout=None: vus.append(1), pause=0)
    with pytest.raises(AS.Arret):
        c.get('/api/tennis/x')
    assert vus == [] and AS.historique_arrete('x', h(20, 9), vus.append) and 'variable' in vus[0]


def test_creneau_en_ligne_de_commande(monkeypatch, capsys):
    monkeypatch.setenv('ALLSPORTS_FORMULE', 'pro')
    assert AB.main(['x', 'creneau', '3', '41']) == 0
    assert capsys.readouterr().out.strip() == 'passe=1'
    monkeypatch.setenv('ALLSPORTS_FORMULE', 'basic')
    monkeypatch.setenv('GITHUB_EVENT_NAME', 'schedule')
    monkeypatch.setattr(AS, '_maintenant', lambda m=None: m or h(27, 7, 41))
    AB.main(['x', 'creneau', '3', '41'])
    assert capsys.readouterr().out.strip() == 'passe=0'


# ------------------------------------------------------------------ passages économes
def _monde_tt():
    p = os.path.join(R, 'tennis_de_table', 'tests', 'test_elo_tt.py')
    spec = importlib.util.spec_from_file_location('_monde_tt_1071', p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.ecrire_monde


def test_tennis_de_table_economie(tmp_path, monkeypatch):
    import pronostics_tt as PT
    _monde_tt()(str(tmp_path / 'r'), jours=40, debut=dt.date(2025, 10, 1))
    monkeypatch.setattr(PT, 'ligne_api', lambda e, lg: {k: v for k, v in e.items() if k not in ('startTimestamp',)})
    cf = PT.CoffreLocal(str(tmp_path / 'coffre'))
    T0 = dt.datetime(2025, 12, 1, 9, tzinfo=UTC)

    def ev(i, lg, a, b, t, **k):
        r = {'id': i, 't': int(t.timestamp()), 'ligue': lg, 'tournoi': 'TT Elite Series', 'tournoi_id': 1,
             'h': [a, f'Joueur {a}'], 'a': [b, f'Joueur {b}'], 'g': 0, 'manches': [], 'statut': 'notstarted'}
        r.update(k)
        return r
    J = [ev(1, 'Poland', 3, 4, T0 + dt.timedelta(hours=1)), ev(3, 'International', 7, 8, T0 + dt.timedelta(hours=2),
                                                              tournoi='Feeder X, MS')]

    class Client:
        def __init__(self):
            self.chemins = []

        def get(self, chemin):
            self.chemins.append(chemin)
            if chemin.endswith('/categories'):
                return 200, {'categories': [{'category': {'id': 11, 'name': 'International'}},
                                            {'category': {'id': 22, 'name': 'Poland'}}]}
            lg = 'International' if '/category/11/' in chemin else 'Poland'
            return 200, {'events': [dict(r, startTimestamp=r['t']) for r in J if r['ligue'] == lg]}

    def passe(quand):
        c = Client()
        r = PT.passage(str(tmp_path / 'r'), c, cf, maintenant=quand, journal=lambda x: None, economie=True)
        assert r['publie']
        return c.chemins

    assert len(passe(T0)) == 3                                         # numéros des ligues + programme des 2 ligues, pas de veille
    J[0].update(statut='finished', g=1, manches=[[11, 5], [11, 7], [11, 8]])
    J[1].update(statut='finished', g=2, manches=[[5, 11], [7, 11], [8, 11]])
    assert len(passe(T0 + dt.timedelta(hours=4))) == 2                 # journée en cours : résultats des matchs publiés
    J2 = T0 + dt.timedelta(hours=21)                                   # lendemain, 7 h à Paris : le programme du jour
    assert len(passe(J2)) == 2
    assert passe(J2 + dt.timedelta(hours=3)) == []                     # aucun match du jour, rien en attente : 0 requête
    plein = json.loads(cf.get(PT.CLE_SITE))
    assert sorted((m['id'], m['statut']) for m in plein['matchs']) == [(1, 'termine'), (3, 'termine')]   # toujours visibles
    assert {lg: x['matchs'] for lg, x in plein['bilan'].items()} == {'Poland': 1, 'International': 1}    # bilan gardé


def test_tennis_de_table_ligues_en_attente():
    import pronostics_tt as PT
    d = dt.date(2026, 12, 27)
    m = h(27, 15)
    etat = {'lu_1071': {'International': {'jour': '2026-12-27', 'n': 0}, 'Poland': {'jour': '2026-12-27', 'n': 0}},
            'matchs': {'5': {'ligue': 'International', 'p_h': 0.6, 't': int(h(27, 14).timestamp()), 'statut': 'en_cours'}}}
    assert PT.ligues_a_demander(etat, d, m) == ['International']       # un match publié sans verdict : sa ligue seule
    etat['matchs']['5']['juge'] = True
    assert PT.ligues_a_demander(etat, d, m) == []
    assert PT.ligues_a_demander(etat, d + dt.timedelta(days=1), m) == ['International', 'Poland']


def test_badminton_jours_a_demander():
    import pronostics_badminton as PB
    d = dt.date(2026, 12, 27)
    vide = {'lu_1071': {'jour': '2026-12-27', 'n': 0}, 'matchs': {}}
    assert PB.jours_a_demander(vide, d, h(27, 9)) == []                # pas de tournoi aujourd'hui : rien
    assert PB.jours_a_demander(vide, d, h(27, 18, 27)) == [d + dt.timedelta(days=1)]   # 19 h 27 à Paris : le lendemain
    assert PB.jours_a_demander({}, d, h(27, 0, 27)) == [d]             # programme du jour pas encore lu
    tournoi = {'lu_1071': {'jour': '2026-12-27', 'n': 40}, 'matchs': {}}
    assert PB.jours_a_demander(tournoi, d, h(27, 12)) == [d]
    attente = {'lu_1071': {'jour': '2026-12-27', 'n': 0},
               'matchs': {'9': {'p_h': 0.7, 't': int(h(27, 8).timestamp()), 'statut': 'a_venir'}}}
    assert PB.jours_a_demander(attente, d, h(27, 12)) == [d]


# ------------------------------------------------------------------ branchements et workflows
def lire(*p):
    return open(os.path.join(R, *p), encoding='utf-8').read()


def test_branchements_des_scripts():
    assert "AB.depuis_env('tt_pronostics', store=cf)" in lire('tennis_de_table', 'pronostics_tt.py')
    assert "economie=AS.formule_gratuite())" in lire('tennis_de_table', 'pronostics_tt.py')
    assert "AB.depuis_env('bad_pronostics', store=cf)" in lire('badminton', 'pronostics_badminton.py')
    assert "consommateur='tt_collecte'" in lire('scripts', 'collecte_tennis_de_table.py')
    assert "consommateur='bad_collecte'" in lire('scripts', 'collecte_badminton.py')
    assert 'consommateur="foot_absents" if "--collecte" in argv else "historique"' in lire('foot', 'absents_foot.py')
    for s in ('sonde_historique_feuilles', 'sonde_badminton_avenir', 'sonde_sports', 'sonde_tennis_de_table',
              'sonde_infos_tennis'):
        assert f"if AS.historique_arrete('{s}'):" in lire('scripts', f'{s}.py'), s


WF = ('pronostics_tennis_de_table', 'pronostics_badminton', 'collecte_tennis_de_table', 'collecte_badminton',
      'collecte_tours_tt', 'collecte_feuilles_anciennes', 'collecte_stats_annee', 'foot_quotidien', 'sonde_badminton',
      'sonde_sports', 'sonde_historique_feuilles', 'sonde_infos_tennis', 'sonde_tennis_de_table')


def test_workflows():
    for nom in WF:
        y = lire('.github', 'workflows', f'{nom}.yml')
        assert 'ALLSPORTS_FORMULE: ${{ vars.ALLSPORTS_FORMULE }}' in y, nom
        if '/scripts/allsports.py' in y:
            assert '/scripts/allsports_budget.py' in y, nom
        if "ALLSPORTS_BUDGET_R2: '1'" in y:
            assert '${{ secrets.R2_ENDPOINT }}' in y and ('/scripts/r2_io.py' in y or '\n            scripts\n' in y), nom
        for ligne in y.splitlines():
            m = re.match(r'\s*(?:- )?name: (.*)$', ligne)
            if m:
                assert ': ' not in m.group(1), (nom, ligne)
    for nom, minute in (('pronostics_tennis_de_table', 41), ('pronostics_badminton', 27)):
        y = lire('.github', 'workflows', f'{nom}.yml')
        assert f'python scripts/allsports_budget.py creneau 3 {minute} >> "$GITHUB_OUTPUT"' in y
        assert y.count("if: steps.creneau.outputs.passe != '0'") == 2
        assert y.index('id: creneau') < y.index('- name: Tests (données factices)')
    for nom, cons in (('collecte_tennis_de_table', 'tt_collecte'), ('collecte_badminton', 'bad_collecte')):
        y = lire('.github', 'workflows', f'{nom}.yml')
        assert f"ALLSPORTS_CONSOMMATEUR: '{cons}'" in y and 'secrets.TELEGRAM_TOKEN' in y
    for f in ('pages.yml', 'lab_quotidien.yml', 'lab_gel.yml'):
        assert 'rapidapi' not in lire('.github', 'workflows', f).lower()


def test_rien_de_secret_ni_de_nom_dans_le_module():
    src = lire('scripts', 'allsports_budget.py')
    assert 'RAPIDAPI_KEY' not in src and 'print(cle' not in src
    out = io.StringIO()
    b = budget('tt_pronostics', vus=[])
    depenser(b, 2)
    out.write(b.bilan())
    assert re.fullmatch(r'[^\n]*tt_pronostics 2/31[^\n]*', out.getvalue())
