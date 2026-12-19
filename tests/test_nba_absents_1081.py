"""1081 (18/12/2026, Lucas : « on ne peut pas se fier à GitHub. Il faut passer par le worker. ») — les entrées du % NBA
recalé par le worker (basket/nba/previsions_nba.py → prive/nba/absents_entrees.json), le miroir Python du calcul
(recaler_1081) contre construire (mêmes annoncés : même % ; un absent de plus : même % que si le rapport l'avait
annoncé), l'égalité worker / Python (workers/algo/worker.js, recalerNBA, lancé par node), la règle du % figé par le
worker (figer_worker, suivre), l'affichage d'algo/basket.html dans les bouchons node. Sans réseau ; rien n'est écrit
dans le dépôt."""
import copy
import json
import pathlib
import re
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'tests'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import test_basket_nba_previsions_801 as T8  # noqa: E402 — le petit monde fabriqué (240 matchs, 3 à venir)
import previsions_nba as N  # noqa: E402

B = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
WJ = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
_C = {}


def monde():
    if not _C:
        c = T8.monde()
        e = {}
        doc = N.construire(c['M'], c['A'], c['R'], c['maintenant'], entrees=e)
        _C.update(c=c, e=e, doc={m['id']: m for m in doc['matchs'] if m['statut'] == 'a_venir'})
    return _C


def test_entrees_preparees_pour_chaque_match_a_venir():
    w = monde()
    assert set(w['e']) == set(w['doc'])
    for k, e in w['e'].items():
        m = w['doc'][k]
        assert e['p'] == m['p_dom'] and e['debut'] == m['debut'] and e['dom'] == m['dom']['code']
        assert e['avec_absences'] == m['avec_absences']
        assert len(e['beta']) == 3 and isinstance(e['mu0'], float) and e['pente'] > 0
        assert all(x['c'] in ('dom', 'ext') for x in e['joueurs'].values())
        assert any(x.get('rot') and x.get('mn') for x in e['joueurs'].values())
        json.dumps(e)                                            # sérialisable
    # BOS : « Joueur BOSa » Out et « Joueur BOSc » Doubtful → absents ; « Joueur NYb » Questionable → incertain
    e = w['e'][next(k for k in w['e'] if w['doc'][k]['dom']['code'] == 'BOS')]
    noms = {pid: x.get('nom') for pid, x in e['joueurs'].items()}
    assert sorted(noms.get(p) for p in e['absents']) == ['Joueur BOSa', 'Joueur BOSc']
    assert [noms.get(p) for p in e['incertains']] == ['Joueur NYb']
    assert not any(e['joueurs'][p].get('rot') for p in e['absents'])        # retirés de la rotation, comme le site


def test_meme_calcul_que_construire_pour_les_memes_annonces():
    w = monde()
    for k, e in w['e'].items():
        p, p0 = N.recaler_1081(e, e['absents'], e['incertains'], raccourci=False)
        if e['avec_absences']:
            assert abs(p - w['doc'][k]['p_dom']) <= 0.1, (k, p, w['doc'][k]['p_dom'])
        assert N.recaler_1081(e, e['absents'], e['incertains'])[0] == (e['p'] if e['avec_absences'] else p)
        assert 0 < p0 < 100


def test_un_absent_de_plus_comme_si_le_rapport_l_annoncait():
    """Le joueur de la rotation qui joue le plus, chez l'équipe à domicile du premier match, annoncé « Out » : le %
    que construire calcule avec ce rapport = le % recalé par le miroir du worker (écart ≤ 0,5 point ; 0 attendu : son
    absence est rejouée par GitHub)."""
    w = monde()
    c = w['c']
    k = next(k for k in w['e'] if w['doc'][k]['avec_absences'])
    e, m = w['e'][k], w['doc'][k]
    pid, x = max(((p, x) for p, x in e['joueurs'].items() if x['c'] == 'dom' and x.get('rot') and x.get('mn')), key=lambda t: t[1]['mn'])
    Rp = copy.deepcopy(c['R'])
    jour = c['jour']
    Rp[jour]['lignes'].append([jour, m['dom']['code'], x['nom'], N.E.cle_nom(x['nom']), 'Out', 'Injury/Illness - essai'])
    doc2 = {d['id']: d for d in N.construire(c['M'], c['A'], Rp, c['maintenant'])['matchs']}
    p_py = doc2[k]['p_dom']
    p_w, p0 = N.recaler_1081(e, list(e['absents']) + [pid], e['incertains'])
    assert abs(p_w - p_py) <= 0.5, (p_w, p_py)
    assert p_w != m['p_dom'] or p_py == m['p_dom']               # le % bouge comme celui de construire
    if x.get('eq') is not None:
        assert abs(p_w - p_py) <= 0.1


def _node_recaler(cas):
    js = WJ_EXPORT + f"""
const cas = {json.dumps(cas)};
console.log(JSON.stringify(cas.map(([e, a, q, r]) => recalerNBA(e, a, q, r))));"""
    return json.loads(subprocess.run(['node', '--input-type=module', '-e', js], capture_output=True, text=True, check=True,
                                     cwd=str(R / 'workers' / 'algo')).stdout)


WJ_EXPORT = "import { recalerNBA } from './worker.js';"


def test_egalite_worker_python_du_pct_recale():
    w = monde()
    cas = []
    for e in w['e'].values():
        rot = sorted((x.get('mn', 0), p) for p, x in e['joueurs'].items() if x.get('rot'))[::-1]
        dom = [p for _, p in rot if e['joueurs'][p]['c'] == 'dom']
        ext = [p for _, p in rot if e['joueurs'][p]['c'] == 'ext']
        for a, q in (([], []), (dom[:1], []), (ext[1:2], dom[:1]), (dom[:2] + ext[:1], []), (dom[8:9], ext[:2]), (e['absents'], e['incertains'])):
            cas.append([e, a, q, False])
            cas.append([e, a, q, True])
    js = _node_recaler(cas)
    for (e, a, q, r), x in zip(cas, js):
        p, p0 = N.recaler_1081(e, a, q, raccourci=r)
        assert abs(x['p'] - p) <= 0.05 and abs(x['p0'] - p0) <= 0.05, (a, q, r, x, p, p0)


def test_figer_worker_regle():
    S = {'N2026_1': {'comp': 'N', 'debut': '2026-12-19T01:00:00Z', 'p_dom': 57.0, 'fige_le': '2026-12-19T00:35:00Z', 'avec_absences': True},
         'N2026_2': {'comp': 'N', 'debut': '2026-12-10T01:00:00Z', 'p_dom': 60.0, 'fige_le': '2026-12-10T00:35:00Z', 'pd': 100, 'pe': 90},
         'N2026_3': {'comp': 'N', 'debut': '2026-12-19T03:00:00Z', 'p_dom': 45.0, 'fige_le': '2026-12-19T00:35:00Z'}}
    figes = {'N2026_1': {'debut': '2026-12-19T01:00:00Z', 'fige': {'p': 49.0, 'le': '2026-12-19T00:55:00.000Z'}},
             'N2026_2': {'debut': '2026-12-10T01:00:00Z', 'fige': {'p': 30.0, 'le': '2026-12-10T00:55:00Z'}},   # déjà noté
             'N2026_3': {'debut': '2026-12-19T03:00:00Z', 'fige': {'p': 40.0, 'le': '2026-12-19T03:01:00Z'}},   # après le début
             'N2026_4': {'debut': '2026-12-19T01:00:00Z', 'fige': {'p': 'x', 'le': '2026-12-19T00:55:00Z'}}}
    assert N.figer_worker(S, figes, '2026-12-19T01:30:00Z', '2026-12-09') == 1
    assert S['N2026_1']['p_dom'] == 49.0 and S['N2026_1']['fige_par'] == 'worker' and S['N2026_1']['p_github'] == 57.0
    assert S['N2026_2']['p_dom'] == 60.0 and 'fige_par' not in S['N2026_2']          # les bilans passés ne bougent pas
    assert S['N2026_3']['p_dom'] == 45.0 and 'N2026_4' not in S
    assert N.figer_worker(S, figes, '2026-12-19T01:30:00Z', '2026-12-09') == 0       # une seule fois
    S['N2026_1'].update(pd=110, pe=100)
    assert N.figer_worker(S, figes, '2026-12-20T01:30:00Z', '2026-12-09') == 0 and S['N2026_1']['p_dom'] == 49.0


def test_suivre_prend_le_pct_fige_par_le_worker():
    doc = {'matchs': [{'id': 'N2026_1', 'comp': 'N', 'statut': 'termine', 'debut': '2026-12-19T01:00:00Z', 'p_dom': 57.0, 'pd': 100, 'pe': 110,
                       'dom': {'code': 'MIN', 'nom': 'Minnesota'}, 'ext': {'code': 'LAL', 'nom': 'LA Lakers'}, 'score_dom': 112, 'score_ext': 108}],
           'joueurs': {}}
    S = {'N2026_1': {'comp': 'N', 'debut': '2026-12-19T01:00:00Z', 'p_dom': 57.0, 'fige_le': '2026-12-19T00:35:00Z', 'avec_absences': True}}
    figes = {'N2026_1': {'debut': '2026-12-19T01:00:00Z', 'fige': {'p': 49.0, 'le': '2026-12-19T00:55:00Z'}}}
    S2 = N.suivre(doc, S, '2026-12-19T04:00:00Z', '2026-12-09', figes=figes)
    assert S2['N2026_1']['p_dom'] == 49.0 and doc['matchs'][0]['p_publie'] == 49.0
    assert doc['bilan_direct']['N']['ok'] == 1                    # 49 % : l'extérieur était donné gagnant, il gagne


def test_main_ecrit_les_entrees_au_coffre_prive_sans_nom_ni_pct_au_journal():
    src = (R / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')
    assert N.CLE_ENTREES_1081.startswith('prive/') and N.CLE_ABSENTS_1081 == 'site/algo/nba_absents.json'
    assert "F.ecrire_json(r2, CLE_ENTREES_1081" in src and 'entrees=entrees' in src and 'figes=figes_' in src
    assert 'entrees = {} if (publie_ and r2_ok) else None' in src                # au coffre seulement (le worker y lit)
    i = src.index("print(f'1081 : entrées du worker préparées")
    assert '{len(entrees)}' in src[i:i + 120] and '%' not in src[i:i + 120].replace('%s', '')
    assert N.SCENARIOS_1081 == 8


# ------------------------------------------------------------------------------------------------ l'appli
STUBS = """
const EN = %s; const tx = (a, b) => EN ? b : a;
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const court = n => String(n || '').split(' ').slice(-1)[0];
const etat = m => m.statut === 'termine' ? 'fini' : Date.parse(m.debut) <= Date.now() ? 'live' : 'avenir';
let D = null, NBA = null; const scoresAffiches1076 = () => {};
"""


def _appli(code, en=False):
    debut = B.index('// 1081 (18/12/2026, Lucas : « Il faut passer par le worker. ») : l\'état réel')
    bloc = B[debut:B.index('// 891 (Lucas : « il faudrait que l\'on garde les informations de chaque quart temps »)')]
    deb2 = B.index('// 1081 (18/12/2026, Lucas : « Il faut passer par le worker. ») : la surcouche des absents NBA')
    bloc2 = B[deb2:B.index('function chargerAbsents1081()')]
    js = STUBS % ('true' if en else 'false') + bloc + bloc2 + code
    return subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout.strip()


def test_appli_affiche_l_etat_reel_et_la_ligne_qui_bouge():
    m = {'id': 'N2026_1', 'comp': 'N', 'statut': 'a_venir', 'debut': '2099-12-19T01:00:00Z', 'p_dom': 57, 'dom': {'code': 'MIN', 'nom': 'Minnesota Timberwolves'},
         'ext': {'code': 'LAL', 'nom': 'Los Angeles Lakers'}, 'absents': {'dom': [], 'ext': []}, 'incertains': {'dom': [['N:9', 'X Y', 'Questionable', '', '']], 'ext': []}}
    ab = {'doc': 'DOC1', 'matchs': {'N2026_1': {'p': 49, 'p0': 57, 'base': 57, 'lu': '2026-12-18T18:45:00Z', 'n_abs': 1,
                                                'absents': {'dom': [['N:100', 'Anthony Edwards', 'Out']], 'ext': []}, 'incertains': {'dom': [], 'ext': []},
                                                'bouge': {'noms': ['Anthony Edwards'], 'camp': 'dom', 'avant': 57, 'apres': 49}}}}
    code = f"""D = {{matchs: [{json.dumps(m)}]}}; NBA = {{genere_le: 'DOC1'}}; ABS1081 = {json.dumps(ab)};
const n = appliquerAbsents1081(); const x = D.matchs[0];
console.log(JSON.stringify([n, x.p_dom, rapportPct894(x), ligneBouge1081(x), ligneBouge1081(x, true), x.absents.dom, x.p_github1081]));"""
    n, p, r, l1, l2, abs_, base = json.loads(_appli(code))
    assert n == 1 and p == 49 and base == 57
    assert r == ' · absents pris en compte · rapport de 19 h 45'
    assert l1 == '<span class="abs1081">🚑 Edwards absent : 57 % → 49 %</span>'
    assert l2 == '<p class="abs1081">🚑 Edwards absent : 57 % → 49 %</p>'
    assert abs_ == [['N:100', 'Anthony Edwards', 'Out', '', '']]
    en = json.loads(_appli(code, en=True))
    assert en[2] == ' · absences included · 19:45 report (Paris time)' and 'Edwards out: 57% → 49%' in en[3]
    # aucun absent annoncé ; document différent → rien ; match verrouillé → jamais de %
    ab0 = {'doc': 'DOC1', 'matchs': {'N2026_1': {'p': 57, 'p0': 57, 'base': 57, 'lu': '2026-12-18T18:45:00Z', 'n_abs': 0}}}
    out = json.loads(_appli(f"""D = {{matchs: [{json.dumps(m)}]}}; NBA = {{genere_le: 'DOC1'}}; ABS1081 = {json.dumps(ab0)};
appliquerAbsents1081(); console.log(JSON.stringify([rapportPct894(D.matchs[0]), ligneBouge1081(D.matchs[0])]));"""))
    assert out == [' · aucun absent annoncé', '']
    out = json.loads(_appli(f"""D = {{matchs: [{json.dumps(m)}]}}; NBA = {{genere_le: 'AUTRE'}}; ABS1081 = {json.dumps(ab)};
console.log(JSON.stringify([appliquerAbsents1081(), D.matchs[0].p_dom, rapportPct894(D.matchs[0])]));"""))
    assert out == [0, 57, ' · absents pas encore lus aujourd’hui']
    v = dict(m, verrou=True)
    v.pop('p_dom')
    out = json.loads(_appli(f"""D = {{matchs: [{json.dumps(v)}]}}; NBA = {{genere_le: 'DOC1'}}; ABS1081 = {json.dumps(ab)};
appliquerAbsents1081(); console.log(JSON.stringify([D.matchs[0].p_dom === undefined, rapportPct894(D.matchs[0]), ligneBouge1081(D.matchs[0])]));"""))
    assert out == [True, '', '']
    # commencé : le % figé par le worker
    c = dict(m, debut='2000-01-01T00:00:00Z')
    abf = {'doc': 'DOC1', 'matchs': {'N2026_1': {'debut': c['debut'], 'fige': {'p': 51, 'le': '1999-12-31T23:55:00Z'}}}}
    out = json.loads(_appli(f"""D = {{matchs: [{json.dumps(c)}]}}; NBA = {{genere_le: 'DOC1'}}; ABS1081 = {json.dumps(abf)};
appliquerAbsents1081(); console.log(JSON.stringify(D.matchs[0].p_dom));"""))
    assert out == 51


def test_appli_branchement_scripts_et_mots():
    assert 'rapport des blessures pas encore paru' not in B
    assert "fetch('/nba_absents.json'" in B and 'appliquerAbsents1081();   // 1081' in B and '${ligneBouge1081(m)}' in B
    js = '\n'.join(re.findall(r'<script>(.*?)</script>', B, re.S))
    assert subprocess.run(['node', '--check', '-'], input=js, capture_output=True, text=True).returncode == 0
    I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert 'capture' not in I and I.count('href="methode.html"') == 2
    bloc = B[B.index('// 1081 (18/12/2026, Lucas : « Il faut passer par le worker. ») : l\'état réel'):B.index('// 891 (Lucas')]
    assert not re.search(r'\bcotes?\b|odds|pinnacle|march[ée]|\bvalue\b', bloc, re.I)


def test_deploiement_et_worker():
    Y = (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    ligne = next(x for x in Y.splitlines() if 'node --test workers/algo/test_worker.mjs' in x)
    assert 'workers/algo/test_nba_absents_1081.mjs' in ligne.split('#')[0]
    for x in re.findall(r'^\s*(?:-\s*)?name:\s*(.*)$', Y, re.M):
        assert ': ' not in x, x
    # le test du worker ne lit que workers/algo (le déploiement fait un checkout partiel)
    t = (R / 'workers' / 'algo' / 'test_nba_absents_1081.mjs').read_text(encoding='utf-8')
    assert '.github' not in t and 'basket.html' not in t and '../' not in t
    i = WJ.index('export async function nbaAbsents(')
    corps = WJ[i:WJ.index('\n}\n', i)]
    assert 'telegramSite(env' in corps and 'NBA_ABS.plus' in corps and '%' not in re.search(r"telegramSite\(env, `([^`]*)`", corps).group(1)
    assert "if (chemin === NBA_ABS_ROUTE) return absentsNBA1081(req, env);" in WJ and "export const NBA_ABS_ROUTE = '/nba_absents.json';" in WJ
    assert WJ.count('nbaSoir(env, (event && event.scheduledTime) || Date.now())') == 1          # le secours GitHub reste
