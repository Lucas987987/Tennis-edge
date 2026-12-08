"""805 (Lucas : « le direct NBA comme l'Europe ») : le worker rend les matchs NBA en cours (résumés ESPN) dans la forme
du direct européen ; la page compte 4 × 12 minutes en NBA, 6 fautes, et garde « en direct » tant que la feuille le dit."""
import json
import pathlib
import re
import subprocess

R = pathlib.Path(__file__).resolve().parents[1]
B = (R / 'algo/basket.html').read_text(encoding='utf-8')
W = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
C = (R / 'basket/nba/collecte_nba.py').read_text(encoding='utf-8')


def node(code):
    return json.loads(subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout)


def test_worker_direct_nba():
    assert 'export function lireResumeNBA(j)' in W and 'async function directNBA(env, maintenant, out)' in W
    assert "depuisR2(env, 'site/algo/nba_libre.json')" in W
    assert 'directNBA(env, maintenant, out)' in W[W.index('export async function basketDirect'):]
    assert "if (url.pathname === '/basket/direct.json') return basketDirect(env);" in W        # la même route
    # la même source que la collecte, relue au plus toutes les 30 s, 12 matchs au plus
    base = re.search(r"^BASE = '([^']+)'", C, re.M).group(1)
    assert f"export const ESPN_NBA = '{base}';" in W and '/summary?event=' in W and '/summary?event=' in C
    bloc = W[W.index('async function directNBA'):W.index('export async function basketDirect')]
    assert 'cacheTtl: 30' in bloc and 'slice(0, NBA_DIRECT_MAX)' in bloc and 'export const NBA_DIRECT_MAX = 12;' in W
    assert '14 * 3600e3' in bloc and "m.statut !== 'termine'" in bloc
    assert (R / 'workers/algo/test_nba_direct_805.mjs').exists()


def test_etiquettes_comme_la_collecte():
    # les étiquettes courtes lues par la collecte (sauf +/-, sans usage en direct) sont toutes connues du worker
    import ast
    etq = ast.literal_eval(re.search(r'^ETIQUETTES = (\{.*?\})\n', C, re.S | re.M).group(1))
    cles = ast.literal_eval(re.search(r'^CLES = (\{.*?\})\n', C, re.S | re.M).group(1))
    bloc = W[W.index('const ETIQUETTES_NBA = {'):W.index('const ORDRE_ESPN_NBA')]
    for e in list(etq) + list(cles):
        if e in ('+/-', 'PLUSMINUS'):
            continue
        assert re.search(r"[ {']" + re.escape(e) + r"'?: \[", bloc), e
    ordre = ast.literal_eval(re.search(r'^ORDRE_ESPN = (\[.*?\])', C, re.M).group(1))
    assert str(ordre).replace('"', "'") in W


def test_temps_direct_nba_js():
    code = B[B.index('function tempsDirect(d)'):B.index('function scoreFin(m, d)')]
    v = node(code + """console.log(JSON.stringify([
      tempsDirect({nba: true, q: 1, t: '12:00'}), tempsDirect({nba: true, q: 3, t: '07:05'}), tempsDirect({nba: true, q: 2, t: '00:00'}),
      tempsDirect({nba: true, q: 4, t: '00:30'}), tempsDirect({nba: true, q: 5, t: '02:30'}), tempsDirect({nba: true, q: 2}),
      tempsDirect({nba: true, q: 5, t: null, live: false, a: 121, b: 118}), tempsDirect({q: 3, t: '05:57'}), tempsDirect({q: 5, t: '02:30'})]))""")
    assert v[0] == [0, 1]                                              # 48 minutes à jouer
    assert v[1][0] == 2 and abs(v[1][1] - (12 + 7 + 5 / 60) / 48) < 1e-9
    assert v[2] == [2, 0.5]                                            # mi-temps
    assert v[3][0] == 3 and abs(v[3][1] - 0.5 / 48) < 1e-9
    assert v[4][0] == 4 and abs(v[4][1] - 2.5 / 48) < 1e-9             # prolongation : 5 minutes, rapportées à 48
    assert v[5] == [1, 0.75]                                           # sans chrono : la période entière
    assert v[6] == [4, 0]                                              # match fini
    assert abs(v[7][1] - (10 + 5.95) / 40) < 0.001 and abs(v[8][1] - 2.5 / 40) < 1e-9   # l'Europe inchangée


def test_score_fin_nba_js():
    code = B[B.index('function tempsDirect(d)'):B.index('function ligneHistorique(m, d)')]
    v = node("const D = {reperes: {}}; const REP = c => (D.reperes || {})[c] || {};\n" + code +
             "console.log(JSON.stringify(scoreFin({comp: 'N', score_dom: 114, score_ext: 110}, {nba: true, q: 2, t: '00:00', a: 60, b: 50})))")
    assert v == [117, 105]                                             # score courant + attendu × moitié du match


def test_page_marque_la_nba_et_applique_le_direct():
    code = B[B.index('const pidDe = id =>'):B.index('function suivreDirect()')]
    v = node("""const titre = x => x; let D = {matchs: [
      {id: 'N2026_1', comp: 'N', statut: 'a_venir', p_dom: 60, joueurs: {dom: [{id: 'N:123'}], ext: [{id: 'N:9'}]}},
      {id: 'N2026_2', comp: 'N', statut: 'a_venir', joueurs: {}}, {id: 'E2026_3', comp: 'E', statut: 'a_venir', joueurs: {}}]};
    let DIRECT = {N2026_1: {a: 121, b: 118, q: 5, t: null, live: false, joueurs: {'123': [34, 30, ...Array(16).fill(1), 0]}},
      N2026_2: {a: 50, b: 40, q: 2, t: '03:10', live: true}, E2026_3: {a: 30, b: 20, q: 2, t: '03:10', live: true}};\n""" + code + """
    appliquerDirect();
    const m = D.matchs[0];
    console.log(JSON.stringify([pidDe('N:123'), m.statut, m.fin_direct, m.pd, m.pe, m.p_publie, m.joueurs.dom[0].r.length, m.joueurs.dom[0].r[1], m.joueurs.ext[0].r === undefined,
      DIRECT.N2026_1.nba, DIRECT.N2026_2.nba, DIRECT.E2026_3.nba === undefined, D.matchs[1].statut, REGLEMENTAIRE(DIRECT.N2026_2), REGLEMENTAIRE(DIRECT.E2026_3), FAUTES_MAX('N'), FAUTES_MAX('E'), FAUTES_MAX('U')]))""")
    assert v == ['123', 'termine', True, 121, 118, 60, 18, 30, True, True, True, True, 'a_venir', 48, 40, 6, 5, 5]


def test_etat_en_direct_tant_que_la_feuille_le_dit():
    code = B[B.index('function etat(m) {'):B.index('function heureLoc(m)')]
    v = node("let DIRECT = {a: {live: true}, b: {live: false}, e: {live: true}};\n" + code + """
    const il_y_a = h => new Date(Date.now() - h * 3600e3).toISOString();
    console.log(JSON.stringify([etat({id: 'a', comp: 'N', debut: il_y_a(2.6)}), etat({id: 'b', comp: 'N', debut: il_y_a(2.6)}), etat({id: 'z', comp: 'N', debut: il_y_a(2.6)}),
      etat({id: 'a', comp: 'N', debut: il_y_a(15)}), etat({id: 'e', comp: 'E', debut: il_y_a(2.6)}), etat({id: 'a', comp: 'N', debut: il_y_a(1)}), etat({id: 'a', comp: 'N', debut: il_y_a(-1)}),
      etat({id: 'a', comp: 'N', statut: 'termine', debut: il_y_a(1)})]))""")
    assert v == ['live', 'attente', 'attente', 'attente', 'attente', 'live', 'avenir', 'fini']


def test_page_textes():
    assert "if (d && m.comp === 'N') d.nba = true;" in B
    assert 'DIRECT = j.matchs; appliquerDirect();' in B                 # le marquage NBA passe avant chaque rendu
    live = B[B.index('if (jl) {'):B.index('} else if (Q) {')]
    assert 'dehors = jl[15] >= FAUTES_MAX(m.comp)' in live and '40 * r' not in live
    assert 'environ ${dec(REGLEMENTAIRE(dirM) * r, 0)} min à jouer' in live and 'about ${dec(REGLEMENTAIRE(dirM) * r, 0)} min left' in live
    assert "tx(`⛔ ${FAUTES_MAX(m.comp)} fautes`, '⛔ fouled out')" in B and 'tx(`⚠️ ${f} fautes`, `⚠️ ${f} fouls`)' in B
    assert 'fusionNBA(); rend(); suivreDirect(); }' in B               # la NBA arrivée après l'Europe : direct relu tout de suite
    assert "JD[pidDe(j.id)]" in B and "dirM.joueurs[pidDe(j.id)]" in B  # clé des joueurs : 'N:123' → '123'
    # pas d'historique NBA par quart-temps : la ligne 📜 ne sort que si la compétition a ses repères
    assert "H = ((REP(m.comp).direct || {}).historique || {})[qn];\n  if (!H ||" in B
    # aucun texte nouveau sans anglais ; ni cote ni pari dans le direct
    for mot in ('cote', 'pari', 'odds', 'bet'):
        assert f' {mot} ' not in live.lower()


def test_script_de_la_page_valide(tmp_path):
    js = '\n'.join(re.findall(r'<script>(.*?)</script>', B, re.S))
    f = tmp_path / 'basket.js'
    f.write_text(js, encoding='utf-8')
    subprocess.run(['node', '--check', str(f)], check=True)


def test_journal():
    J = json.loads((R / 'simulateur/journal_changements.json').read_text(encoding='utf-8'))['changements']
    x = [c for c in J if c.get('paquet') == 805]
    assert len(x) == 1 and x[0]['date'] == '2026-12-08' and x[0]['statut'] == 'production'
    assert {'algo/basket.html', 'workers/algo/worker.js', 'workers/algo/test_nba_direct_805.mjs', 'tests/test_basket_nba_direct_805.py'} <= set(x[0]['fichiers'])
