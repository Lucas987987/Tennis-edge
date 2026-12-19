"""Paquet 1079 (Lucas, 18/12/2026 : « LE FILM DU MATCH en direct sur la fiche d'un match commencé/terminé » au basket ;
« sur la carte de la liste, pendant le direct et après le match, le meilleur marqueur de chaque équipe sous le score, et
🔥 pour une série en cours ≥ 8-0 ») — EuroLeague, EuroCup et NBA. Des FAITS, publics comme le score en direct : le %
d'avant-match, le score attendu (1076) et l'estimation « au moins N » ne changent pas.

Tout est isolé : formes des sources fabriquées ici (PlayByPlay EuroLeague, résumé ESPN « plays »), ou rebâties en lecture
seule depuis le jeu par jeu réduit du dépôt (basket/brut/pbp_*.json.gz) ; faux fetch, aucune lecture réseau, fichiers
temporaires dans tmp_path, aucun fichier du dépôt écrit."""
import gzip
import json
import os
import re
import shutil
import subprocess

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WORKER = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
PAGE = open(os.path.join(R, "algo", "basket.html"), encoding="utf-8").read()
BLOC = PAGE[PAGE.index("/* ------------------------------------------------------------------ 1079 :"):PAGE.index("/* 1079-fin */")]
SECTION = WORKER[WORKER.index("// ------------------------------------------------------------------ 1079 :"):WORKER.index("// ------------------------------------------------------------------ 953 :")]
NODE = shutil.which("node")
INTERDITS = (r"\bcotes?\b", r"\bodds\b", r"\bvalue\b", r"pinnacle", r"march[ée]", r"\bparis?\b", r"\bbet", r"bookmaker", r"closing", r"clôture", r"oddspapi", r"conseil")


# ------------------------------------------------------------------ 1. sources
def test_sources_worker_et_workflow():
    for bout in ("export async function basketMatch(", "export function filmBasket1079(", "export function actionsEurope1079(",
                 "export function actionsNBA1079(", "export function meilleursEurope1079(", "export function meilleursNBA1079(",
                 "export const BASKET_MATCH = '/basket/match.json';", "FILM_DIRECT_S = 30, FILM_FINI_S = 3600",
                 "https://live.euroleague.net/api/PlayByPlay?gamecode=", "summary?event=${id.split('_')[1]}",
                 "cache.match(cle)", "cache.put(cle, rep.clone())", "FILMS_BASKET.set(id, w)", "cacheEverything: true",
                 "export const ID_BASKET = /^(?:[EU]20\\d\\d_\\d{1,4}|N20\\d\\d_\\d{1,12})$/;"):
        assert bout in SECTION, bout
    assert "if (url.pathname === BASKET_MATCH) return basketMatch(env, url);" in WORKER
    assert "if (url.pathname === '/basket/direct.json') return basketDirect(env);" in WORKER          # le direct reste à sa place
    # la NBA : la même adresse et les mêmes en-têtes que le direct (le même cache du réseau)
    ua = "'User-Agent': 'Mozilla/5.0 (GameSetAlgo direct basket ; lecture seule)'"
    assert ua in SECTION and ua in WORKER[WORKER.index("async function directNBA"):WORKER.index("export async function basketDirect")]
    # le direct ajoute mm / se sans requête de plus (les mêmes réponses relues)
    direct = WORKER[WORKER.index("async function directNBA"):WORKER.index("// ------------------------------------------------------------------ 1079 :")]
    assert "meilleursNBA1079(j)" in direct and "meilleursEurope1079(jf, e.a, e.b)" in direct and "serieMemoire1079(m.id, maintenant)" in direct
    assert direct.count("fetch(") == 3                                                               # Header, Boxscore, résumé ESPN : comme avant
    for mot in ("RAPIDAPI", "CLE_PRIVEE", "autorise(", "Authorization", "accesPlus("):
        assert mot not in SECTION, mot                                                                # public, sans clé
    # le score attendu (1076) et l'estimation « au moins N » ne sont pas touchés
    assert "function scoreEntier1076(sd, se, p)" in PAGE and "scoreEntier1076" not in BLOC and "pDirect810" not in BLOC
    wf = open(os.path.join(R, ".github", "workflows", "deploy_algo.yml"), encoding="utf-8").read()
    assert "workers/algo/test_basket_film_1079.mjs" in wf
    for nom in os.listdir(os.path.join(R, ".github", "workflows")):
        if nom.endswith((".yml", ".yaml")):
            for ligne in open(os.path.join(R, ".github", "workflows", nom), encoding="utf-8"):
                m = re.match(r"\s*(?:-\s+)?name:\s*(.*?)(?:\s+#.*)?$", ligne)
                if m:
                    assert ": " not in m.group(1), (nom, ligne)


def test_sources_page():
    for bout in ("fetch('/basket/match.json?m=' + encodeURIComponent(m.id), { cache: 'no-cache' })", "const FB_PAS = 30e3;",
                 "document.hidden === true || document.visibilityState === 'hidden'", "document.addEventListener('visibilitychange', fbRelire);",
                 "function filmCarte1079(m)", "function mmCarte1079(m, c)", "data-fb=\"tout\"", "data-fb=\"forts\""):
        assert bout in BLOC, bout
    assert "${esc(nq(m.dom.nom))}${mmCarte1079(m, 'dom')}</span>${spk(0)}" in PAGE
    assert "${tete}${pxBoutonsMatch(m)}${carteFatigue1053(m)}${filmCarte1079(m)}" in PAGE
    assert "</div>${filmCarte1079(m)}${carteFatigue1053(m)}${p != null ? blocPlus() : blocCompte()}" in PAGE   # fiche verrouillée : pour tous
    for motif in INTERDITS:
        assert not re.search(motif, BLOC, re.I), motif
    assert not re.search(r"\d\s*%|%\s*\$\{", BLOC)                                                    # aucun % ajouté
    idx = open(os.path.join(R, "algo", "index.html"), encoding="utf-8").read()
    assert "capture" not in idx and idx.count('href="methode.html"') == 2
    css = PAGE[PAGE.index("/* 1079 : le film du match et le meilleur marqueur"):PAGE.index("</style>")]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css)                                                 # couleurs du thème seulement


@pytest.mark.skipif(NODE is None, reason="node absent")
def test_worker_mjs():
    r = subprocess.run([NODE, "--test", os.path.join(R, "workers", "algo", "test_basket_film_1079.mjs")], capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]


# ------------------------------------------------------------------ 2. de vrais matchs du dépôt (forme brute rebâtie)
def _brut(ev):
    """Jeu par jeu réduit [quart, chrono, équipe, joueur, type, points A, points B] → réponse PlayByPlay brute."""
    a = next(e[2] for e in ev if e[4] in ("2FGM", "3FGM", "FTM") and e[5])
    b = next(e[2] for e in ev if e[2] and e[2] != a)
    cles = {1: "FirstQuarter", 2: "SecondQuarter", 3: "ThirdQuarter", 4: "ForthQuarter", 5: "ExtraTime"}
    o = {"Live": False, "CodeTeamA": a, "CodeTeamB": b, **{k: [] for k in cles.values()}}
    for n, e in enumerate(ev):
        o[cles[min(e[0], 5)]].append({"NUMBEROFPLAY": n + 1, "CODETEAM": e[2], "PLAYER_ID": e[3], "PLAYTYPE": e[4],
                                      "PLAYER": f"NOM{e[3][-4:]}, PRENOM" if e[3].startswith("P") else "", "MARKERTIME": e[1],
                                      "POINTS_A": e[5], "POINTS_B": e[6]})
    return o


@pytest.mark.skipif(NODE is None, reason="node absent")
def test_vrais_matchs_du_depot(tmp_path):
    f = os.path.join(R, "basket", "brut", "pbp_E2025.json.gz")
    if not os.path.exists(f):
        pytest.skip("jeu par jeu absent")
    with gzip.open(f, "rt", encoding="utf-8") as x:
        M = json.load(x)["matchs"]
    choix = sorted(M)[:40]
    attendu = {}
    for g in choix:
        sc = [e for e in M[g] if e[5] is not None and e[6] is not None]
        attendu[g] = [sc[-1][5], sc[-1][6], len(M[g])]
    (tmp_path / "m.json").write_text(json.dumps({g: _brut(M[g]) for g in choix}), encoding="utf-8")
    (tmp_path / "h.mjs").write_text(r"""
import fs from 'node:fs'; import { pathToFileURL } from 'node:url';
const W = await import(pathToFileURL(process.argv[3]).href);
const M = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), out = {};
for (const [g, j] of Object.entries(M)) { const A = W.actionsEurope1079(j), f = W.filmBasket1079(A.L, false, A.etat === 'fini');
  out[g] = { etat: A.etat, a: f.a, b: f.b, n: f.ev.length, forts: f.ev.filter(e => e[8]).length, types: [...new Set(f.ev.map(e => e[2]))], long: f.ev.every(e => e.length === 10) }; }
console.log(JSON.stringify(out));
""", encoding="utf-8")
    r = subprocess.run([NODE, str(tmp_path / "h.mjs"), str(tmp_path / "m.json"), os.path.join(R, "workers", "algo", "worker.js")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    o = json.loads(r.stdout)
    for g in choix:
        x = o[g]
        assert x["etat"] == "fini" and x["long"], g
        assert [x["a"], x["b"]] == attendu[g][:2], g                                                 # le score final du jeu par jeu officiel
        assert 15 <= x["n"] <= attendu[g][2] * 0.4, (g, x["n"], attendu[g][2])                       # lisible : pas les 400 actions brutes
        assert 0 < x["forts"] < x["n"], g
        assert {"p3", "fq", "tm"} <= set(x["types"]), g


# ------------------------------------------------------------------ 3. la page, sous node (bouchons)
def _resume_nba(fini):
    plays, hs, as_ = [], 0, 0

    def p(q, clock, team, ty, ids, texte="", **k):
        nonlocal hs, as_
        if k.get("scoringPlay"):
            if team == "2":
                hs += k["scoreValue"]
            else:
                as_ += k["scoreValue"]
        plays.append({"period": {"number": q}, "clock": {"displayValue": clock}, "team": {"id": team} if team else None, "type": {"text": ty}, "text": texte,
                      "participants": [{"athlete": {"id": str(i)}} for i in ids], "homeScore": hs, "awayScore": as_, "scoringPlay": False, "scoreValue": 0, **k})
    tir = dict(scoringPlay=True, shootingPlay=True)
    for i in range(5):
        p(1, f"11:{50 - i * 5}", "2", "Jump Shot", [10], "Jayson Tatum makes 26-foot three point jumper", scoreValue=3, pointsAttempted=3, **tir)   # 15-0 : série
    p(1, "9:00", "18", "Full Timeout", [], "Knicks Full timeout")
    p(1, "0.0", "", "End Period", [], "End of the 1st Quarter")
    p(2, "11:00", "18", "Jump Shot", [20, 21], "Jalen Brunson makes 25-foot three point jumper (Josh Hart assists)", scoreValue=3, pointsAttempted=3, **tir)
    for i in range(3):
        p(2, f"10:{40 - i * 10}", "2", "Driving Layup Shot", [10], "Jayson Tatum makes layup", scoreValue=2, pointsAttempted=2, **tir)   # Tatum 21 pts
    if fini:
        p(4, "0.0", "", "End Game", [], "End of Game")
    lab = ["MIN", "FG", "3PT", "FT", "OREB", "DREB", "REB", "AST", "STL", "BLK", "TO", "PF", "+/-", "PTS"]
    ath = lambda i, nom, pts: {"athlete": {"id": str(i), "displayName": nom}, "stats": ["20", "1-1", "0-0", "0-0", "0", "0", "0", "0", "0", "0", "0", "0", "+1", str(pts)]}  # noqa: E731
    st = {"type": {"state": "post" if fini else "in", "name": "STATUS_FINAL" if fini else "STATUS_IN_PROGRESS", "completed": fini}, "period": 2, "displayClock": "10:20"}
    return {"header": {"competitions": [{"status": st, "competitors": [
        {"homeAway": "home", "score": str(hs), "team": {"id": "2", "abbreviation": "BOS"}, "linescores": [{"value": 15}, {"value": 6}]},
        {"homeAway": "away", "score": str(as_), "team": {"id": "18", "abbreviation": "NY"}, "linescores": [{"value": 0}, {"value": 3}]}]}]},
        "boxscore": {"players": [{"team": {"id": "2", "abbreviation": "BOS"}, "statistics": [{"labels": lab, "athletes": [ath(10, "Jayson Tatum", hs)]}]},
                                 {"team": {"id": "18", "abbreviation": "NY"}, "statistics": [{"labels": lab, "athletes": [ath(20, "Jalen Brunson", 3), ath(21, "Josh Hart", 0)]}]}]},
        "plays": plays}


HARNAIS = r"""
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
const [, , page, donnees, langue, wjs] = process.argv;
// 19/12/2026 (paquet 1082) : horloge FIXÉE (18/12/2026, 21 h 30 à Paris). Avec l'heure réelle, le match « terminé il y a
// 5 h » tombait la veille entre minuit et ~5 h (heure de Paris) et sortait de la liste du jour : le test échouait la nuit.
const _Date = Date, FIXE = _Date.parse('2026-12-18T20:30:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const W = await import(pathToFileURL(wjs).href);
const html = fs.readFileSync(page, 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const F = JSON.parse(fs.readFileSync(donnees, 'utf8'));
const NOW = Date.now(), iso = ms => new Date(NOW + ms).toISOString().slice(0, 16) + 'Z';
const NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off', 'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation'];
const eq = (c, n) => ({ code: c, nom: n });
const mE = { id: 'N2026_401', comp: 'N', debut: iso(-70 * 60e3), statut: 'a_venir', offert: true, dom: eq('BOS', 'Boston Celtics'), ext: eq('NY', 'New York Knicks'), p_dom: 64, score_dom: 114, score_ext: 108, joueurs: { dom: [], ext: [] } };
const mF = { id: 'N2026_402', comp: 'N', debut: iso(-5 * 3600e3), statut: 'termine', pd: 21, pe: 3, p_publie: 60, p_dom: 60, dom: eq('BOS', 'Boston Celtics'), ext: eq('NY', 'New York Knicks'), score_dom: 110, score_ext: 104,
  joueurs: { dom: [{ id: 'N:10', nom: 'Jayson Tatum', r: [30, 21].concat(Array(16).fill(0)) }], ext: [{ id: 'N:20', nom: 'Jalen Brunson', r: [30, 3].concat(Array(16).fill(0)) }] } };
const mV = { id: 'E2026_300', comp: 'E', debut: iso(5 * 3600e3), statut: 'a_venir', offert: true, dom: eq('MAD', 'REAL MADRID'), ext: eq('BAR', 'FC BARCELONA'), p_dom: 55, score_dom: 82, score_ext: 80, joueurs: { dom: [], ext: [] } };
const mL = { id: 'E2026_301', comp: 'E', debut: iso(-60 * 60e3), statut: 'a_venir', verrou: true, dom: eq('BAS', 'BASKONIA VITORIA-GASTEIZ'), ext: eq('ASV', 'LDLC ASVEL VILLEURBANNE'), p_dom: 52, score_dom: 80, score_ext: 79, joueurs: { dom: [], ext: [] } };
// le worker, sans réseau, fabrique les réponses : /basket/direct.json et /basket/match.json
const objets = { 'site/algo/basket_libre.json': JSON.stringify({ matchs: [mV, mL] }), 'site/algo/nba_libre.json': JSON.stringify({ matchs: [mE, mF] }) };
const envW = { COFFRE: { get: async k => k in objets ? { size: objets[k].length, body: new Response(objets[k]).body } : null } };
const src = u => u.includes('event=401') ? F.live : u.includes('event=402') ? F.fini : u.includes('PlayByPlay') ? F.europe : u.includes('/Header?') ? { ScoreA: '40', ScoreB: '38', Quarter: '2', RemainingPartialTime: '01:10', Live: true }
  : u.includes('/Boxscore?') ? { Stats: [{ totr: { Points: 40 }, PlayersStats: [{ Player_ID: 'P1', Player: 'HEZONJA, MARIO', Points: 18 }] }, { totr: { Points: 38 }, PlayersStats: [{ Player_ID: 'P2', Player: 'DE COLO, NANDO', Points: 11 }] }] } : null;
const lireW = async u => { const j = src(String(u)); return j ? new Response(JSON.stringify(j)) : new Response('', { status: 404 }); };
globalThis.fetch = lireW;
const FILMS = {};
for (const m of [mE, mF, mL]) FILMS[m.id] = await (await W.basketMatch(envW, new URL('https://gamesetalgo.com/basket/match.json?m=' + m.id), NOW, lireW, null)).json();
const DIRECT = await (await W.basketDirect(envW, NOW)).json();
let filmEnvoye = FILMS;
const D = { acces: 'libre', matchs: [mV, mL], stats: NOMS18.map(c => ({ cle: c, libelle: c })), equipes: {}, joueurs: {}, reperes: {} };
const NBA = { matchs: [mE, mF], joueurs: {}, equipes: {}, reperes: {}, stats_nba: { absentes_de_s: [] } };
const el = () => ({ innerHTML: '', textContent: '', value: '', dataset: {}, style: {}, childNodes: [], children: [], classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
  addEventListener() {}, setAttribute() {}, getAttribute: () => null, removeAttribute() {}, appendChild() {}, remove() {}, querySelector: () => null, querySelectorAll: () => [],
  insertAdjacentHTML() {}, focus() {}, setSelectionRange() {}, scrollIntoView() {}, closest: () => null });
const demandes = [], minuteries = [], ecoute = {};
const rep = j => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(JSON.parse(JSON.stringify(j))) });
const doc = { documentElement: { lang: langue, className: '', getAttribute: () => 'dark', setAttribute() {} }, querySelector: () => el(), querySelectorAll: () => [], getElementById: () => el(),
  createElement: () => el(), body: el(), addEventListener(t, f) { (ecoute[t] = ecoute[t] || []).push(f); } };
const fetchPage = (u, o) => { u = String(u); demandes.push([u, (o && o.cache) || null]);
  if (u === '/basket.json') return rep(D);
  if (u === '/nba.json') return rep(NBA);
  if (u === '/basket/direct.json') return rep(DIRECT);
  if (u.startsWith('/basket/match.json?m=')) { const id = decodeURIComponent(u.split('m=')[1]); return filmEnvoye[id] ? rep(filmEnvoye[id]) : Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({}) }); }
  return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) }); };
const env = { document: doc, fetch: fetchPage, localStorage: { getItem: () => null, setItem() {} }, navigator: { language: 'fr' }, window: {}, location: { hash: '', search: '', pathname: '/basket' },
  setInterval(f, ms) { minuteries.push([f, ms]); }, setTimeout: (f) => 0, scrollTo() {}, scrollY: 0, atob: s => s, Notification: {}, history: { pushState() {}, replaceState() {}, state: null },
  addEventListener() {}, matchMedia: () => ({ matches: false }), URLSearchParams };
const f = new Function(...Object.keys(env), js + `;return { E, FB, DIRECT: () => DIRECT, vueMatchs, vueMatch, rend, setMode(m) { FB_MODE = m; } };`);
const P = f(...Object.values(env));
const tic = () => new Promise(r => setTimeout(r, 30));
await tic(); await tic();
const out = {};
const nMatch = () => demandes.filter(d => d[0].startsWith('/basket/match.json')).length;
Object.assign(P.E, { vue: 'matchs', filtre: 'auj', comp: '' });
out.liste = P.vueMatchs();
out.n_liste = nMatch();                                                          // la liste ne lit aucun film
Object.assign(P.E, { vue: 'match', match: mE.id, onglet: 'joueurs' });
out.fiche_avant = P.vueMatch(); await tic();
out.fiche = P.vueMatch(); P.vueMatch(); P.vueMatch();
out.n1 = nMatch();                                                               // une seule demande malgré les rendus
P.setMode('forts'); out.fiche_forts = P.vueMatch(); P.setMode('tout');
const tick = minuteries.find(x => x[1] === 30000);
out.minuterie = !!tick;
P.FB[mE.id].t -= 31e3; tick[0](); await tic(); out.n2 = nMatch();               // fiche ouverte, match en cours : relu
doc.hidden = true; P.FB[mE.id].t -= 31e3; tick[0](); await tic(); out.n3 = nMatch();   // onglet caché : rien
doc.hidden = false; P.E.vue = 'matchs'; P.FB[mE.id].t -= 31e3; tick[0](); await tic(); out.n4 = nMatch();   // fiche fermée : rien
P.E.vue = 'match'; filmEnvoye = { ...FILMS, [mE.id]: { ...FILMS[mE.id], etat: 'fini', se: undefined } };
P.FB[mE.id].t -= 31e3; tick[0](); await tic(); out.n5 = nMatch(); out.fiche_finie = P.vueMatch();
P.FB[mE.id].t -= 31e3; tick[0](); for (const g of ecoute.visibilitychange || []) g(); await tic(); out.n6 = nMatch();   // terminé : plus rien
Object.assign(P.E, { vue: 'match', match: mF.id }); P.vueMatch(); await tic(); out.fiche_terminee = P.vueMatch();
Object.assign(P.E, { vue: 'match', match: mL.id }); P.vueMatch(); await tic(); out.fiche_verrou = P.vueMatch();
Object.assign(P.E, { vue: 'match', match: mV.id }); out.fiche_venir = P.vueMatch(); await tic();
out.venir = demandes.filter(d => d[0].includes(mV.id)).length;
out.cache = [...new Set(demandes.filter(d => d[0].startsWith('/basket/match.json')).map(d => d[1]))];
out.direct = DIRECT.matchs;
Object.assign(P.E, { vue: 'matchs' }); out.liste_fin = P.vueMatchs();
console.log(JSON.stringify(out));
"""


def _europe():
    q = {1: [], 2: []}
    a = b = 0
    for i in range(8):
        c, p, v = ("BAS", "P1", 3) if i % 2 == 0 else ("ASV", "P2", 2)
        a, b = (a + v, b) if c == "BAS" else (a, b + v)
        q[1 + i // 4].append({"CODETEAM": c, "PLAYER_ID": p, "PLAYTYPE": "3FGM" if v == 3 else "2FGM", "PLAYER": "HEZONJA, MARIO" if p == "P1" else "DE COLO, NANDO",
                              "MARKERTIME": f"0{9 - i}:00", "POINTS_A": a, "POINTS_B": b})
    q[1].append({"PLAYTYPE": "EP", "MARKERTIME": "00:00"})
    return {"Live": True, "CodeTeamA": "BAS", "CodeTeamB": "ASV", "FirstQuarter": q[1], "SecondQuarter": q[2]}


def _rendre(tmp_path, langue):
    (tmp_path / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    (tmp_path / "d.json").write_text(json.dumps({"live": _resume_nba(False), "fini": _resume_nba(True), "europe": _europe()}, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([NODE, str(tmp_path / "h.mjs"), os.path.join(R, "algo", "basket.html"), str(tmp_path / "d.json"), langue,
                        os.path.join(R, "workers", "algo", "worker.js")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(NODE is None, reason="node absent")
def test_page_carte_et_fiche(tmp_path):
    for langue in ("fr", "en"):
        fr = langue == "fr"
        o = _rendre(tmp_path, langue)
        d = o["direct"]
        assert d["N2026_401"]["mm"] == [["Tatum", 21], ["Brunson", 3]] and "se" not in d["N2026_401"]   # la série de Tatum a été coupée
        assert d["E2026_301"]["mm"] == [["Hezonja", 18], ["De Colo", 11]]
        # la carte : le meilleur marqueur sous chaque nom, pendant le direct et après ; aucun film demandé par la liste
        L = o["liste"]
        assert '<small class="mm">Tatum 21 pts</small>' in L and '<small class="mm">Brunson 3 pts</small>' in L
        assert '<small class="mm">Hezonja 18 pts</small>' in L                                     # match verrouillé : les faits pour tous
        assert L.count('class="mm"') == 6                                                          # 2 en direct NBA, 2 en direct Europe, 2 terminé ; rien à venir
        assert ("avant : 64 %" if fr else "before: 64 %") in L                                     # le % d'avant-match ne change pas
        assert o["n_liste"] == 0
        # la fiche d'un match en cours : le film, une seule demande malgré les rendus
        F = o["fiche"]
        assert "🎬 " + ("Le film du match" if fr else "Match timeline") in F and o["fiche_avant"].count("film-c") == 0
        assert o["n1"] == 1 and o["cache"] == ["no-cache"]
        assert ("Série <b>15-0</b> pour" if fr else "<b>15-0</b> run for") in F
        assert ("</b> à 3 points" if fr else "</b> three-pointer") in F and ("passe : Josh Hart" if fr else "assist: Josh Hart") in F
        assert ("atteint 20 points" if fr else "reaches 20 points") in F
        assert ("Fin du 1er quart-temps · 15-0" if fr else "End of Q1 · 15-0") in F
        assert ("Plus gros écart du match : <b>+18</b>" if fr else "Biggest lead of the match: <b>+18</b>") in F
        assert ("Temps mort <b>Knicks</b>" if fr else "Timeout <b>Knicks</b>") in F
        assert ("En direct, mis à jour toutes les 30 secondes" if fr else "Live, updated every 30 seconds") in F
        assert 'data-fb="tout" aria-pressed="true"' in F and 'data-fb="forts" aria-pressed="false"' in F
        G = o["fiche_forts"]
        assert 'data-fb="forts" aria-pressed="true"' in G and ("</b> à 3 points" if fr else "</b> three-pointer") not in G and ("Série <b>15-0</b>" if fr else "<b>15-0</b> run") in G
        # relu toutes les 30 s seulement fiche ouverte, match en cours, onglet visible ; plus rien une fois terminé
        assert o["minuterie"] and o["n2"] == 2 and o["n3"] == 2 and o["n4"] == 2 and o["n5"] == 3 and o["n6"] == 3
        assert ("Fin du match · 21-3" if fr else "Full time · 21-3") in o["fiche_finie"] and ("Terminé" if fr else "Finished") in o["fiche_finie"]
        assert ("Fin du match · 21-3" if fr else "Full time · 21-3") in o["fiche_terminee"]
        V = o["fiche_verrou"]
        assert "film-c" in V and ("Le film du match" if fr else "Match timeline") in V              # public : aussi sur un match verrouillé
        assert "film-c" not in o["fiche_venir"] and o["venir"] == 0                                  # à venir : rien demandé
        for t in (F, G, V, o["fiche_finie"]):
            bloc = t[t.index('<div class="carte film-c">'):]
            bloc = bloc[:bloc.index("</p></div>")]
            for motif in INTERDITS:
                assert not re.search(motif, bloc, re.I), motif
