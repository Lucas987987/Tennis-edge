"""801 : fantôme NBA (basket/nba/fantome_nba.py) et garde des absences du modèle — tests rapides, hors réseau, sur des
données fabriquées (écrites comme la collecte les écrit, relues par etude_nba.charger)."""
import datetime as dt
import gzip
import json
import pathlib
import re
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import etude_nba as E  # noqa: E402
import fantome_nba as F  # noqa: E402
import modele_nba as V  # noqa: E402

EQUIPES = ('BOS', 'NY', 'DEN', 'LAL', 'MIA', 'TOR')
FORCE = {'BOS': 6, 'NY': 2, 'DEN': 4, 'LAL': 0, 'MIA': -3, 'TOR': -6}
DEBUT = dt.date(2026, 10, 20)
INTERDITS = re.compile(r'\b(cotes?|marchés?|paris?|bookmakers?)\b')
UN_POURCENT = re.compile(r'\d+[.,]\d+ ?%|\bp_(dom|vivant|elo|algo)\b')


def ligne(pid, nom, mn, pts, k, pm=0):
    # [id, nom, titulaire, min, pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast, stl, blk, to, pf, pm]
    return [pid, nom, 1, mn, pts, pts // 2, 14 + k % 5, k % 3, 2 + k % 4, k % 4, 4, k % 3, 3 + k % 5, 3 + k % 5 + k % 3,
            2 + k % 6, k % 3, k % 2, 1 + k % 4, 1 + k % 5, pm]


def brut_fabrique(n=240, graine=7, absent=None):
    """{id: match brut} : n matchs, trois par jour à 23 h 30 UTC (18 h 30 à New York), 8 joueurs par équipe.
    `absent(k, code)` → noms retirés de la feuille."""
    rng = np.random.default_rng(graine)
    out = {}
    for k in range(n):
        dom, ext = EQUIPES[k % 6], EQUIPES[(k * 5 + 1 + k // 6) % 6]
        if dom == ext:
            ext = EQUIPES[(EQUIPES.index(dom) + 1) % 6]
        jour = DEBUT + dt.timedelta(days=k // 3)
        ecart = int(round(FORCE[dom] - FORCE[ext] + 2.5 + rng.normal(0, 11))) or 1
        pd_, pe_ = 110 + ecart // 2 + ecart % 2, 110 - ecart // 2
        m = {'date': f'{jour.isoformat()}T23:30Z', 'type': 'reguliere', 'dom': dom, 'ext': ext, 'pd': pd_, 'pe': pe_, 'joueurs': {}}
        for code, sc, signe in ((dom, pd_, 1), (ext, pe_, -1)):
            noms = [f'Joueur {code}{c}' for c in 'abcdefgh']
            hors = set(absent(k, code)) if absent else set()
            presents = [x for x in noms if x not in hors] or noms[:1]
            mn = 240 // len(presents)
            m['joueurs'][code] = [ligne(f'{code}{noms.index(x)}', x, mn + (240 - mn * len(presents) if i == 0 else 0),
                                        sc // len(presents) + (sc % len(presents) if i == 0 else 0), k + i, signe * ecart)
                                  for i, x in enumerate(presents)]
        out[str(1000 + k)] = m
    return out


def ecrire_brut(dossier, brut, saison=2026):
    dossier = pathlib.Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    with gzip.open(dossier / f'NBA{saison}.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'saison': saison, 'matchs': brut}, f)
    return str(dossier)


def charger(tmp, brut):
    return E.charger(ecrire_brut(tmp, brut))[0]


def fin_des_matchs(brut):
    return max(F.date_utc(m['date']) for m in brut.values())


def a_venir(maintenant, *affiches, heures=3.0):
    """Matchs à venir fabriqués, à `heures` heures de maintenant."""
    t = maintenant + dt.timedelta(hours=heures)
    return [{'id': f'9{i:03d}', 'date': t.strftime('%Y-%m-%dT%H:%MZ'), 'dom': d, 'ext': e, 'saison': 2026, 'type': 'reguliere',
             'etoiles': False} for i, (d, e) in enumerate(affiches)]


def rapport(jour, lignes, heure=17 * 60 + 30, non=()):
    return {'heure': heure, 'nom': f'Injury-Report_{jour}_05_30PM.pdf', 'non_transmis': [list(x) for x in non],
            'lignes': [[jour, code, nom, E.cle_nom(nom), statut, 'Injury/Illness - essai'] for code, nom, statut in lignes]}


class FauxR2:
    def __init__(self):
        self.objets = {}

    def get(self, cle):
        return self.objets.get(cle)

    def put(self, cle, data, content_type=None, **k):
        self.objets[cle] = bytes(data)


# ------------------------------------------------------------------------------------------------- gel
def test_figer_une_seule_fois(tmp_path):
    brut = brut_fabrique(240)
    M = charger(tmp_path / 'a', brut)
    t0 = fin_des_matchs(brut) + dt.timedelta(hours=12)
    A = a_venir(t0, ('BOS', 'NY'), ('DEN', 'LAL'))
    doc, p = F.mettre_a_jour({}, M, A, {}, t0)
    assert p['nouveaux'] == 2 and p['figes'] == 2 and set(doc['suivi']) == {'9000', '9001'}
    x = dict(doc['suivi']['9000'])
    assert x['fige_le'] == F.iso(t0) and x['p_vivant_absences'] is None and x['p_algo'] == x['p_vivant']
    assert all(isinstance(x[k], float) for k in ('p_vivant', 'p_elo', 'ecart', 'total')) and 0 < x['p_vivant'] < 100
    # passage suivant : trois matchs de plus sont finis (les notes ont bougé) ; le % figé ne bouge pas
    brut2 = brut_fabrique(243)
    for k in ('1240', '1241', '1242'):
        brut2[k]['date'] = F.iso(t0 + dt.timedelta(minutes=30))
    M2 = charger(tmp_path / 'b', brut2)
    assert len(M2) == 243
    t1 = t0 + dt.timedelta(hours=1)
    doc2, p2 = F.mettre_a_jour(json.loads(json.dumps(doc)), M2, A, {}, t1)
    assert p2['nouveaux'] == 0 and doc2['suivi']['9000'] == x and doc2['suivi']['9001'] == doc['suivi']['9001']
    neuf = V.prevoir(F.rejouer_tout(M2, {})['vivant'][1], F.preparer_a_venir(A, t1)[0])
    assert (neuf['p_dom'], neuf['ecart']) != (x['p_vivant'], x['ecart'])           # recalculé, il aurait changé


def test_ne_fige_ni_commence_ni_lointain_ni_etoiles(tmp_path):
    brut = brut_fabrique(120)
    M = charger(tmp_path, brut)
    t0 = fin_des_matchs(brut) + dt.timedelta(hours=12)
    A = (a_venir(t0, ('BOS', 'NY'), heures=-0.5) + [dict(a_venir(t0, ('DEN', 'LAL'), heures=F.FENETRE_GEL_H + 2)[0], id='9100')]
         + [dict(a_venir(t0, ('MIA', 'TOR'))[0], id='9200', etoiles=True)]
         + [dict(a_venir(t0, ('MIA', 'EST'))[0], id='9300')] + [{'id': '9400', 'date': 'pas une date', 'dom': 'MIA', 'ext': 'TOR', 'saison': 2026}]
         + [dict(a_venir(t0, ('MIA', 'TOR'))[0], id='9500')])
    doc, p = F.mettre_a_jour({}, M, A, {}, t0)
    assert set(doc['suivi']) == {'9500'} and p['nouveaux'] == 1
    # le match lointain est figé plus tard, quand il entre dans la fenêtre ; un match commencé n'est plus jamais touché
    t1 = t0 + dt.timedelta(hours=3)
    doc, p = F.mettre_a_jour(doc, M, A, {}, t1)
    assert set(doc['suivi']) == {'9500', '9100'} and doc['suivi']['9100']['fige_le'] == F.iso(t1)
    avant = json.dumps(doc['suivi'], sort_keys=True)
    doc, p = F.mettre_a_jour(doc, M, A, {}, t0 + dt.timedelta(hours=40))
    assert json.dumps(doc['suivi'], sort_keys=True) == avant and p['a_venir'] == 0


def test_score_final_ajoute_et_bilan(tmp_path):
    brut = brut_fabrique(180)
    M = charger(tmp_path / 'a', brut)
    t0 = fin_des_matchs(brut) + dt.timedelta(hours=12)
    A = a_venir(t0, ('BOS', 'NY'))
    doc, _ = F.mettre_a_jour({}, M, A, {}, t0)
    assert 'pd' not in doc['suivi']['9000'] and doc['bilan']['vivant']['n'] == 0
    fige = dict(doc['suivi']['9000'])
    joue = dict(brut)
    joue['9000'] = dict(brut['1000'], date=A[0]['date'], dom='BOS', ext='NY', pd=118, pe=109)
    joue['9000']['joueurs'] = {'BOS': brut['1000']['joueurs'][brut['1000']['dom']], 'NY': brut['1000']['joueurs'][brut['1000']['ext']]}
    M2 = charger(tmp_path / 'b', joue)
    doc, p = F.mettre_a_jour(doc, M2, A, {}, t0 + dt.timedelta(hours=9))
    x = doc['suivi']['9000']
    assert p['scores'] == 1 and (x['pd'], x['pe']) == (118, 109)
    assert {k: v for k, v in x.items() if k not in ('pd', 'pe')} == fige            # le % figé n'a pas bougé
    assert A[0]['date'][:10] >= V.FANTOME_NBA_DEPUIS and doc['bilan']['vivant']['n'] == 1
    assert doc['bilan']['vivant_absences']['n'] == 0 and doc['bilan']['algo_unique']['n'] == 1
    assert doc['bilan']['vivant']['verdict'].startswith('en cours')
    doc, p = F.mettre_a_jour(doc, M2, A, {}, t0 + dt.timedelta(hours=12))
    assert p['scores'] == 0 and doc['etat_vivant']['matchs_vus'] == len(M2) and 'terrain_pts' in doc['etat_vivant']
    assert 'forces_pts_pour_100' in doc['etat_vivant'] and 'pente' in doc['etat_vivant']


def test_absences_figees_seulement_avec_le_rapport_du_jour(tmp_path):
    brut = brut_fabrique(240)
    M = charger(tmp_path, brut)
    dernier = fin_des_matchs(brut)
    jour = (dernier + dt.timedelta(days=1)).date().isoformat()
    midi = dt.datetime.fromisoformat(f'{jour}T17:00:00+00:00')                     # 12 h à New York
    A = [dict(a_venir(midi, ('BOS', 'NY'))[0], date=f'{jour}T23:30Z'), dict(a_venir(midi, ('DEN', 'LAL'))[0], id='9001', date=f'{jour}T23:30Z')]
    R1 = {jour: rapport(jour, [('BOS', 'Joueur BOSa', 'Out'), ('NY', 'Joueur NYb', 'Questionable')], non=[(jour, 'DEN')])}
    # midi : le rapport de 17 h 30 n'est pas encore paru → rien pour les absences
    doc, p = F.mettre_a_jour({}, M, A, R1, midi)
    assert p['nouveaux'] == 2 and p['absences'] == 0 and doc['suivi']['9000']['p_vivant_absences'] is None
    # un rapport du début d'après-midi ne compte pas (le modèle a appris sur ceux de fin d'après-midi)
    tot = dict(R1[jour], heure=14 * 60)
    doc, p = F.mettre_a_jour(doc, M, A, {jour: tot}, midi + dt.timedelta(hours=3))
    assert p['absences'] == 0
    # 22 h 50 UTC (17 h 50 à New York) : rapport paru, avant le match → figé ; DEN n'a pas transmis → null
    t = dt.datetime.fromisoformat(f'{jour}T22:50:00+00:00')
    doc, p = F.mettre_a_jour(doc, M, A, R1, t)
    x = dict(doc['suivi']['9000'])
    assert p['absences'] == 1 and isinstance(x['p_vivant_absences'], float) and x['fige_absences_le'] == F.iso(t)
    assert x['p_algo'] == x['p_vivant_absences'] and x['fige_le'] == F.iso(midi) and x['rapport'].endswith('.pdf')
    assert doc['suivi']['9001']['p_vivant_absences'] is None and doc['suivi']['9001']['p_algo'] == doc['suivi']['9001']['p_vivant']
    # un rapport plus tardif et différent ne change plus rien
    R2 = {jour: rapport(jour, [('BOS', f'Joueur BOS{c}', 'Out') for c in 'abcd'], heure=18 * 60)}
    doc, p = F.mettre_a_jour(doc, M, A, R2, t + dt.timedelta(minutes=20))
    assert doc['suivi']['9000'] == x


def test_rapports_instantanes_et_historiques(tmp_path):
    brut = brut_fabrique(30)
    M = charger(tmp_path / 'brut', brut)
    texte = lambda h, statut: (f'Injury Report: 12/08/26 {h} PM 12/08/2026 07:30 (ET) NY@BOS Boston Celtics BOSa, Joueur {statut} '
                               'Injury/Illness - essai New York Knicks NYa, Joueur Out Injury/Illness - essai')
    doc = {'saison': 2026, 'introuvables': [], 'jours': {
        '2026-12-07': {'historique': {'rapport': 'Injury-Report_2026-12-07_05PM.pdf', 'texte': texte('05:00', 'Out').replace('12/08/2026', '12/07/2026')}},
        '2026-12-08': {'dernier': 'x', 'instantanes': {
            'Injury-Report_2026-12-08_01_30PM.pdf': {'texte': texte('01:30', 'Probable'), 'lignes': []},
            'Injury-Report_2026-12-08_05_30PM.pdf': {'texte': texte('05:30', 'Out'), 'lignes': []},
            'Injury-Report_2026-12-08_06_30PM.pdf': {'texte': texte('06:30', 'Doubtful'), 'lignes': []},
            'Injury-Report_2026-12-08_07_00PM.pdf': {'lignes': [], 'non_transmis': []}}}}}
    d = tmp_path / 'bl'
    d.mkdir()
    with gzip.open(d / 'NBA2026_blessures.json.gz', 'wt', encoding='utf-8') as f:
        json.dump(doc, f)
    Rp = F.charger_rapports(str(d), M, '2026-12-08')
    assert Rp['2026-12-07']['heure'] == 17 * 60 and Rp['2026-12-07']['nom'].endswith('05PM.pdf')
    assert Rp['2026-12-08']['heure'] == 18 * 60 + 30 and Rp['2026-12-08']['lignes'][0][4] == 'Doubtful'      # le plus récent
    assert F.charger_rapports(str(d), M, '2026-12-09')['2026-12-08']['heure'] == 17 * 60 + 30                # jour passé : le premier
    doc['jours']['2026-12-08']['instantanes'] = {k: v for k, v in doc['jours']['2026-12-08']['instantanes'].items() if '01_30PM' in k}
    with gzip.open(d / 'NBA2026_blessures.json.gz', 'wt', encoding='utf-8') as f:
        json.dump(doc, f)
    assert '2026-12-08' not in F.charger_rapports(str(d), M, '2026-12-08')                                    # trop tôt pour le %
    assert F.charger_rapports(str(d), M, '2026-12-08', heure_min=0)['2026-12-08']['heure'] == 13 * 60 + 30    # mais affichable
    assert F.heure_du_nom('Injury-Report_2026-12-08_12PM.pdf') == 12 * 60 and F.heure_du_nom('n\'importe') is None


# ------------------------------------------------------------------------------------------------- garde des absences
def test_garde_des_absences_au_demarrage(tmp_path):
    src = (R / 'basket' / 'nba' / 'modele_nba.py').read_text(encoding='utf-8')
    assert V.ABSENCES_MIN_RAPPORTS == 200 and 'SANS regarder 2021-2026' in src.split('ABSENCES_MIN_RAPPORTS = 200')[0][-900:]
    hors = lambda k, code: ['Joueur BOSa'] if (code == 'BOS' and k % 4 == 0) else []
    brut = brut_fabrique(330, absent=hors)
    M = charger(tmp_path, brut)
    Rp = {}
    for k, m in enumerate(M):
        Rp.setdefault(m['jour'], rapport(m['jour'], [('DEN', 'Inconnu Total', 'Out')]))     # un rapport sans ligne ne sert pas
        if hors(k, 'BOS') and 'BOS' in (m['dom'], m['ext']):
            Rp[m['jour']]['lignes'] += rapport(m['jour'], [('BOS', 'Joueur BOSa', 'Out')])['lignes']
    futur = {'id': 'f', 'saison': 2026, 'jour': (dt.date.fromisoformat(M[-1]['jour']) + dt.timedelta(days=2)).isoformat(),
             'heure_ny': 19 * 60, 'type': 'reguliere', 'dom': 'BOS', 'ext': 'NY'}
    avec = rapport(futur['jour'], [('BOS', 'Joueur BOSa', 'Out'), ('BOS', 'Joueur BOSb', 'Out')])
    sans = rapport(futur['jour'], [('NY', 'Inconnu Total', 'Out')])
    # moins de 200 matchs avec rapport : les coefficients existent, mais ils sont tenus à 0 dans la prévision
    P, et = V.rejouer(M[:150], Rp, V.REGLAGES_AVEC_ABSENCES)
    assert et['n_rapport'] == 150 and not V.absences_actives(et) and V.etat_vivant(et)['absences_actives'] is False
    assert any(abs(et['e1'].beta[k]) > 1e-6 for k in et['abs_pos'])
    a, s = V.prevoir(et, futur, avec), V.prevoir(et, futur, sans)
    assert a['rapport_utilise'] and a['absents_comptes']['BOS'] and a['ecart'] == s['ecart'] and a['p_dom'] == s['p_dom']
    assert a['absences_actives'] is False
    # au-delà : ils comptent
    P, et = V.rejouer(M, Rp, V.REGLAGES_AVEC_ABSENCES)
    assert et['n_rapport'] == 330 and V.absences_actives(et) and V.etat_vivant(et)['matchs_avec_rapport'] == 330
    a, s = V.prevoir(et, futur, avec), V.prevoir(et, futur, sans)
    assert a['ecart'] != s['ecart'] and a['absences_actives'] is True
    # la garde ne touche pas le modèle sans absences, et se règle (essais) sans toucher aux réglages figés
    assert not V.rejouer(M[:60], None, V.REGLAGES)[1]['abs_pos']
    _, et0 = V.rejouer(M[:150], Rp, dict(V.REGLAGES_AVEC_ABSENCES, absences_min_rapports=0))
    assert V.absences_actives(et0) and V.prevoir(et0, futur, avec)['ecart'] != V.prevoir(et0, futur, sans)['ecart']
    assert 'absences_min_rapports' not in V.REGLAGES_AVEC_ABSENCES


def test_elo_temoin_comme_l_etude(tmp_path):
    M = charger(tmp_path, brut_fabrique(200))
    p, etat = V.elo_temoin(M)
    q, _ = E.elo(M, 20, 60, 0.6)
    assert np.allclose(p, q) and V.ELO_TEMOIN_795 == {'K': 20, 'H': 60, 'r': 0.6}
    # le % d'un match à venir = celui que l'Elo de l'étude donnerait au match suivant
    suivant = dict(M[-1], dom='DEN', ext='MIA')
    assert abs(V.prevoir_elo(etat, suivant) - 100 * E.elo(M + [suivant], 20, 60, 0.6)[0][-1]) < 0.051
    assert V.prevoir_elo(etat, dict(suivant, saison=2027)) != V.prevoir_elo(etat, suivant)


# ------------------------------------------------------------------------------------------------- fichiers et coffre
def lancer(monkeypatch, capsys, tmp_path, brut, maintenant, r2=None, a_venir_txt=None):
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    if r2 is not None:
        monkeypatch.setattr(F, 'coffre', lambda: r2)
    d = pathlib.Path(ecrire_brut(tmp_path / 'brut', brut))
    if a_venir_txt is not None:
        (d / 'a_venir.json').write_text(a_venir_txt, encoding='utf-8')
    (tmp_path / 'bl').mkdir(exist_ok=True)
    sortie = tmp_path / 'sortie' / 'fantome.json'
    assert F.main([str(sortie), '--brut', str(d), '--blessures', str(tmp_path / 'bl')], maintenant) == 0
    return sortie, capsys.readouterr().out


def test_sans_r2_fichier_local_et_a_venir_absent_ou_vide(monkeypatch, capsys, tmp_path):
    brut = brut_fabrique(90)
    t0 = fin_des_matchs(brut) + dt.timedelta(hours=12)
    sortie, journal = lancer(monkeypatch, capsys, tmp_path, brut, t0)                  # a_venir.json absent
    doc = json.loads(sortie.read_text(encoding='utf-8'))
    assert doc['suivi'] == {} and doc['paquet'] == 801 and doc['depuis'] == V.FANTOME_NBA_DEPUIS and 'fichier local' in journal
    for vide in ('', '{}', '[]', '{"matchs": null}', '{"matchs": "x"}', 'pas du json'):
        sortie, _ = lancer(monkeypatch, capsys, tmp_path, brut, t0, a_venir_txt=vide)
        assert json.loads(sortie.read_text(encoding='utf-8'))['suivi'] == {}
    A = {'du': 'x', 'au': 'y', 'matchs': a_venir(t0, ('BOS', 'NY'), ('MIA', 'TOR'))}
    sortie, journal = lancer(monkeypatch, capsys, tmp_path, brut, t0, a_venir_txt=json.dumps(A))
    doc = json.loads(sortie.read_text(encoding='utf-8'))
    assert set(doc['suivi']) == {'9000', '9001'}
    # second passage : le fichier local est relu, rien n'est refigé
    sortie, journal = lancer(monkeypatch, capsys, tmp_path, brut, t0 + dt.timedelta(hours=1), a_venir_txt=json.dumps(A))
    assert json.loads(sortie.read_text(encoding='utf-8'))['suivi'] == doc['suivi']
    # le résumé ne donne aucun % de match, ni mot interdit
    assert journal.count('Fantôme NBA') == 3 and not UN_POURCENT.search(journal) and not INTERDITS.search(journal.lower())


def test_coffre_prive_seulement(monkeypatch, capsys, tmp_path):
    brut = brut_fabrique(90)
    t0 = fin_des_matchs(brut) + dt.timedelta(hours=12)
    r2 = FauxR2()
    A = {'matchs': a_venir(t0, ('BOS', 'NY'))}
    sortie, journal = lancer(monkeypatch, capsys, tmp_path, brut, t0, r2=r2, a_venir_txt=json.dumps(A))
    assert list(r2.objets) == ['prive/nba/fantome.json'] == [F.CLE_FANTOME] and not sortie.exists()
    assert set(json.loads(r2.objets[F.CLE_FANTOME])['suivi']) == {'9000'}
    fige = json.loads(r2.objets[F.CLE_FANTOME])['suivi']
    lancer(monkeypatch, capsys, tmp_path, brut, t0 + dt.timedelta(hours=1), r2=r2, a_venir_txt=json.dumps(A))
    assert json.loads(r2.objets[F.CLE_FANTOME])['suivi'] == fige                   # relu au coffre, pas refigé
    try:
        F.ecrire_json(r2, 'site/algo/nba.json', str(tmp_path / 'x.json'), {})
        assert False, 'une clé publique doit être refusée par défaut'
    except ValueError:
        pass
    assert all(k.startswith('prive/') for k in r2.objets)
    # un coffre illisible ne fait pas tout perdre : document vide plutôt qu'une erreur
    r2.objets[F.CLE_FANTOME] = b'pas du json'
    assert F.lire_json(r2, F.CLE_FANTOME, 'x') == {}


def test_textes_sans_mots_interdits_et_rien_dans_le_depot():
    src = (R / 'basket' / 'nba' / 'fantome_nba.py').read_text(encoding='utf-8')
    assert not INTERDITS.search(src.lower()) and "CLE_FANTOME = 'prive/nba/fantome.json'" in src
    assert "'site/" not in src and '"site/' not in src                              # aucune clé publique dans le code
    # a_venir.json est public (calendrier, versé au dépôt par la collecte 796) ; seuls les gels privés sont interdits
    for f in ('fantome.json', 'brut/fantome.json', 'brut/apercu.json', 'brut/etat_fantome.json'):
        assert not (R / 'basket' / 'nba' / f).exists(), f
    import subprocess
    try:
        suivis = subprocess.run(['git', 'ls-files', 'basket/nba'], cwd=R, capture_output=True, text=True).stdout.split()
    except Exception:
        suivis = []
    assert not [f for f in suivis if 'fantome' in f and f.endswith('.json')]


def test_workflow_801():
    y = (R / '.github' / 'workflows' / 'basket_nba_collecte.yml').read_text(encoding='utf-8')
    assert "cron: '37 */3 * * *'" in y and "cron: '50 22 * * *'" in y and "cron: '35 23 * * *'" in y
    sc = y.split('sparse-checkout: |')[1].split('sparse-checkout-cone-mode')[0]
    assert '/basket/\n' in sc and '/scripts/r2_io.py' in sc
    etape = y.split('- name: Fantôme NBA et prévisions préparées')[1].split('- name:')[0]
    for k in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        assert f'{k}: ${{{{ secrets.{k} }}}}' in etape
    assert etape.index('fantome_nba.py') < etape.index('previsions_nba.py') and 'GITHUB_STEP_SUMMARY' in etape
    assert 'continue-on-error: true' in etape and 'pip install --quiet numpy' in y
    assert y.index('collecte_nba.py') < y.index('- name: Publier les feuilles') < y.index('- name: Fantôme NBA')
    assert y.index('Rapport officiel des blessures') < y.index('- name: Fantôme NBA')
    # le résumé ne reprend que les lignes de résumé des scripts (sans % de match)
    assert "grep -E '^Fantôme NBA'" in etape and "grep -E '^Prévisions NBA'" in etape
