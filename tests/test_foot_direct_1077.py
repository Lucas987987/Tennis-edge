"""Paquet 1077 (Lucas, 18/12/2026 : « Est-ce que l'on peut avoir en direct les buteurs et passeurs ? Cartons etc. Les
stats ? ») — foot en direct : la chronologie (buts, passeurs, cartons, remplacements, VAR, mi-temps), les buteurs sous
le score de la carte et de la fiche, les statistiques comparées et les compositions marquées, d'après le résumé public
du match lu par le worker (/foot/match.json, une lecture par match et par période de cache) ; sur les pages Google d'un
match joué, les buteurs, passeurs et cartons déjà relevés par la collecte quotidienne (987). Des FAITS, publics.

Tout est isolé : formes ESPN fabriquées ici (header, keyEvents, boxscore, rosters ; details du tableau), faux fetch,
aucune lecture réseau, fichiers temporaires dans tmp_path, aucun fichier du dépôt écrit."""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "foot"))

WORKER = open(os.path.join(R, "workers", "algo", "worker.js"), encoding="utf-8").read()
PAGE = open(os.path.join(R, "algo", "foot.html"), encoding="utf-8").read()
BLOC = PAGE[PAGE.index("/* ------------------------------------------------------------------ 1077 :"):PAGE.index("/* 1077-fin */")]
SECTION = WORKER[WORKER.index("// ------------------------------------------------------------------ 1077 :"):WORKER.index("// ------------------------------------------------------------------ 334 :")]
NODE = shutil.which("node")


# ------------------------------------------------------------------ 1. sources
def test_sources_worker_et_workflow():
    assert "export async function footMatch(" in SECTION and "export function lireResumeFoot(" in SECTION      # une fonction à part
    assert "if (url.pathname === FOOT_MATCH) return footMatch(env, url);" in WORKER
    assert "export const FOOT_MATCH = '/foot/match.json';" in SECTION
    assert "cf: { cacheTtl: ttl, cacheEverything: true }" in SECTION and "FEUILLE_DIRECT_S = 30, FEUILLE_FINI_S = 3600" in SECTION
    assert "summary?event=${ref[1]}" in SECTION and "cache.match(cle)" in SECTION and "cache.put(cle, rep.clone())" in SECTION
    assert "FEUILLES_FOOT.set(id, v)" in SECTION                                       # une promesse partagée par match et par période
    for mot in ("RAPIDAPI", "CLE_PRIVEE", "autorise(", "Authorization"):
        assert mot not in SECTION, mot                                                # public, sans clé
    wf = open(os.path.join(R, ".github", "workflows", "deploy_algo.yml"), encoding="utf-8").read()
    assert "workers/algo/test_foot_direct_1077.mjs" in wf
    for nom in os.listdir(os.path.join(R, ".github", "workflows")):
        if nom.endswith((".yml", ".yaml")):
            for ligne in open(os.path.join(R, ".github", "workflows", nom), encoding="utf-8"):
                m = re.match(r"\s*(?:-\s+)?name:\s*(.*?)(?:\s+#.*)?$", ligne)
                if m:
                    assert ": " not in m.group(1), (nom, ligne)                       # un commentaire après « # » n'est pas le nom


def test_sources_page():
    for bout in ("fetch('/foot/match.json?m=' + encodeURIComponent(m.id), { cache: 'no-cache' })", "const FM_PAS = 30e3;",
                 "document.hidden === true || document.visibilityState === 'hidden'", "document.addEventListener('visibilitychange'",
                 "function filmHtml(m)", "function barresHtml(m, st)", "function butsLigne(m, camp)", "function marquesJoueurs(m)"):
        assert bout in BLOC, bout
    bas = BLOC.lower()
    for mot in ("marché", "pinnacle", "cote", "value", "conseil", "bookmaker", "closing", "clôture", "oddspapi", "à parier"):
        assert mot not in bas, mot
    assert not re.search(r"\bparis?\b", BLOC, re.I) and not re.search(r"\bbet", BLOC, re.I) and not re.search(r"\bodds\b", BLOC, re.I)
    assert "capture" not in open(os.path.join(R, "algo", "index.html"), encoding="utf-8").read()
    for script in re.findall(r"<script>(.*?)</script>", PAGE, flags=re.S):
        assert "</script" not in script


@pytest.mark.skipif(NODE is None, reason="node absent")
def test_worker_mjs():
    r = subprocess.run([NODE, "--test", os.path.join(R, "workers", "algo", "test_foot_direct_1077.mjs")], capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]


# ------------------------------------------------------------------ 2. la page, sous node (bouchons des tests existants)
def _ke(i, texte, typ, minute, equipe, noms, **extra):
    x = {"id": str(i), "type": {"id": "0", "text": texte, "type": typ}, "clock": {"value": 0, "displayValue": minute}, "scoringPlay": False,
         "participants": [{"athlete": {"displayName": n}} for n in noms]}
    if equipe:
        x["team"] = {"id": equipe}
    x.update(extra)
    return x


def _resume(etat="in", detail="88'"):
    cpt = {"id": "704512", "date": "2026-12-18T19:45Z", "status": {"type": {"state": etat, "completed": etat == "post", "detail": detail, "shortDetail": detail}},
           "competitors": [{"id": "2999", "homeAway": "home", "score": "2", "team": {"id": "2999", "displayName": "Frosinone"}},
                           {"id": "112", "homeAway": "away", "score": "6", "team": {"id": "112", "displayName": "Lazio"}}]}
    ke = [_ke(1, "Goal", "goal", "12'", "112", ["Taty Castellanos", "Mattia Zaccagni"], scoringPlay=True),
          _ke(2, "Goal", "goal", "20'", "2999", ["Matías Soulé"], scoringPlay=True, text="Goal! Matías Soulé (Frosinone) left footed shot. Assisted by Luca Mazzitelli."),
          _ke(3, "Yellow Card", "yellow-card", "27'", "2999", ["Ilario Monterisi"]),
          _ke(4, "Goal - Header", "goal---header", "33'", "112", ["Mattéo Guendouzi", "Gustav Isaksen"], scoringPlay=True),
          _ke(5, "Penalty - Scored", "penalty---scored", "41'", "112", ["Taty Castellanos"], scoringPlay=True),
          _ke(6, "Own Goal", "own-goal", "45'+2'", "112", ["Ilario Monterisi"], scoringPlay=True),
          _ke(7, "Halftime", "halftime", "45'", None, []),
          _ke(8, "Substitution", "substitution", "46'", "2999", ["Kaio Jorge", "Marvin Çuni"], text="Substitution, Frosinone. Kaio Jorge replaces Marvin Çuni."),
          _ke(9, "Goal", "goal", "54'", "112", ["Taty Castellanos", "Mattia Zaccagni"], scoringPlay=True),
          _ke(10, "VAR - Goal Disallowed", "var", "58'", "2999", ["Kaio Jorge"]),
          _ke(11, "Goal", "goal", "65'", "2999", ["Kaio Jorge", "Matías Soulé"], scoringPlay=True),
          _ke(12, "Penalty - Missed", "penalty---missed", "70'", "2999", ["Matías Soulé"]),
          _ke(13, "Yellow Card", "yellow-card", "74'", "2999", ["Ilario Monterisi"]),
          _ke(14, "Red Card", "red-card", "74'", "2999", ["Ilario Monterisi"]),
          _ke(15, "Goal", "goal", "80'", "112", ["Pedro"], scoringPlay=True)]
    st = lambda v: [{"name": k, "displayValue": str(x)} for k, x in v.items()]  # noqa: E731
    onze = lambda noms: [{"starter": True, "jersey": str(i + 1), "formationPlace": str(i + 1), "athlete": {"displayName": n}, "position": {"abbreviation": "M"}}  # noqa: E731
                         for i, n in enumerate(noms)]
    fro = ["Michele Cerofolini", "Anthony Oyono", "Ilario Monterisi", "Mateus Lusuardi", "Riccardo Marchizza", "Luca Mazzitelli", "Francesco Gelli",
           "Matías Soulé", "Marvin Çuni", "Walid Cheddira", "Arijon Ibrahimović"]
    laz = ["Ivan Provedel", "Adam Marušić", "Mario Gila", "Alessio Romagnoli", "Nuno Tavares", "Nicolò Rovella", "Mattéo Guendouzi", "Gustav Isaksen",
           "Boulaye Dia", "Mattia Zaccagni", "Taty Castellanos"]
    return {"header": {"id": "704512", "competitions": [cpt]}, "keyEvents": ke,
            "boxscore": {"teams": [
                {"team": {"id": "112"}, "statistics": st({"possessionPct": "58.8", "totalShots": 17, "shotsOnTarget": 9, "wonCorners": 6, "foulsCommitted": 11,
                                                         "offsides": 2, "yellowCards": 1, "redCards": 0, "saves": 2, "totalPasses": 512, "accuratePasses": 457})},
                {"team": {"id": "2999"}, "statistics": st({"possessionPct": "41.2", "totalShots": 9, "shotsOnTarget": 4, "wonCorners": 4, "foulsCommitted": 14,
                                                          "offsides": 3, "yellowCards": 2, "redCards": 1, "saves": 3, "totalPasses": 356, "accuratePasses": 289})}]},
            "rosters": [{"homeAway": "home", "formation": "4-4-2", "team": {"id": "2999"}, "roster": onze(fro) + [{"starter": False, "jersey": "19", "athlete": {"displayName": "Kaio Jorge"}}]},
                        {"homeAway": "away", "formation": "4-2-3-1", "team": {"id": "112"}, "roster": onze(laz)}]}


def _tableau():
    d = lambda m, eq, nom, **k: {"type": {"id": "70", "text": k.pop("texte", "Goal")}, "clock": {"displayValue": m}, "team": {"id": eq},  # noqa: E731
                                 "scoringPlay": k.pop("but", True), "athletesInvolved": [{"displayName": nom}], **k}
    return {"events": [{"id": "704512", "competitions": [{"id": "704512", "status": {"type": {"state": "in", "shortDetail": "88'"}},
            "competitors": [{"id": "2999", "homeAway": "home", "score": "2", "team": {"id": "2999", "displayName": "Frosinone"}},
                            {"id": "112", "homeAway": "away", "score": "6", "team": {"id": "112", "displayName": "Lazio"}}],
            "details": [d("12'", "112", "Taty Castellanos"), d("20'", "2999", "Matías Soulé"), d("33'", "112", "Mattéo Guendouzi"),
                        d("41'", "112", "Taty Castellanos", penaltyKick=True, texte="Penalty - Scored"), d("45'+2'", "112", "Ilario Monterisi", ownGoal=True, texte="Own Goal"),
                        d("54'", "112", "Taty Castellanos"), d("65'", "2999", "Kaio Jorge"), d("74'", "2999", "Ilario Monterisi", but=False, redCard=True, texte="Red Card"),
                        d("80'", "112", "Pedro")]}]}]}


HARNAIS = r"""
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
const [, , page, donnees, langue] = process.argv;
// 19/12/2026 (paquet 1081) : horloge FIXÉE (18/12/2026, 21 h 30 à Paris). Avec l'heure réelle, « un match commencé il y a
// 85 minutes » tombait la veille entre minuit et 1 h 25 (heure de Paris) et sortait du filtre « Aujourd'hui ».
const _Date = Date, FIXE = _Date.parse('2026-12-18T20:30:00Z');
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };
const W = await import(pathToFileURL(process.argv[5]).href);
const html = fs.readFileSync(page, 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const F = JSON.parse(fs.readFileSync(donnees, 'utf8'));
// les dates du direct : un match commencé il y a 85 minutes, un match à venir
const debut = new Date(Date.now() - 85 * 60e3).toISOString().slice(0, 16) + 'Z', jour = W.jourLondres(debut);
const tab = JSON.parse(JSON.stringify(F.tableau)); tab.events[0].date = debut; tab.events[0].competitions[0].date = debut;
const ID = `I1:${jour}:Frosinone:Lazio`, VENIR = 'I1:2099-01-01:Roma:Napoli';
const DIRECT = { matchs: W.lireTableauFoot(tab, 'I1', { I1: { Frosinone: 'Frosinone', Lazio: 'Lazio' } }) };
let feuilleEnvoyee = { maj: new Date().toISOString(), ...W.lireResumeFoot(F.resume) };
const el = () => ({ innerHTML: '', remove() {}, setAttribute() {}, dataset: {}, parentNode: { dataset: {} }, textContent: '' });
const demandes = [], minuteries = [], ecoute = {};
const rep = j => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(JSON.parse(JSON.stringify(j))) });
const doc = { documentElement: { lang: langue, getAttribute: () => 'dark', setAttribute() {} }, querySelector: () => el(), querySelectorAll: () => [],
  addEventListener(t, f) { (ecoute[t] = ecoute[t] || []).push(f); } };
const env = { document: doc,
  fetch: (u, o) => { u = String(u); demandes.push([u, (o && o.cache) || null]);
    if (u === '/foot/direct.json') return rep(DIRECT);
    if (u.startsWith('/foot/match.json?m=')) return decodeURIComponent(u.split('m=')[1]) === ID ? rep(feuilleEnvoyee) : Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({}) });
    return new Promise(() => {}); },
  localStorage: { getItem: () => null, setItem() {} }, navigator: {}, window: {}, location: { hash: '', search: '', pathname: '/foot' },
  setInterval(f, ms) { minuteries.push([f, ms]); }, scrollTo() {}, atob: s => s, Notification: {}, history: { pushState() {}, replaceState() {} }, addEventListener() {} };
const f = new Function(...Object.keys(env), js + `;return { set(d) { D = d; }, E, FM, vueMatchs, vueMatch, ongletsMatch, suivreDirect, rend };`);
const P = f(...Object.values(env));
const tic = () => new Promise(r => setTimeout(r, 20));
const m = (id, debut_, x = {}) => ({ id, div: 'I1', comp: 'Serie A', date: debut_.slice(0, 10), debut: debut_, dom: id.split(':')[2], ext: id.split(':')[3], ...x });
P.set({ acces: 'libre', championnats: { I1: { nom: 'Serie A', publiables: ['1n2'] } }, competitions: {},
  matchs: [m(ID, debut, { verrou: true }), m(VENIR, '2099-01-01T19:45Z', { verrou: true })] });
const out = {};
P.suivreDirect(); await tic();
Object.assign(P.E, { vue: 'matchs', filtre: 'auj', comp: '' });
out.liste = P.vueMatchs();
const nMatch = () => demandes.filter(d => d[0].startsWith('/foot/match.json')).length;
out.avant_liste = nMatch();                                                     // la liste ne lit aucune feuille
Object.assign(P.E, { vue: 'match', match: ID, mo: 'tout' });
out.fiche_avant = P.vueMatch(); await tic();
for (const mo of ['tout', 'stats', 'compo']) { P.E.mo = mo; out['fiche_' + mo] = P.vueMatch(); }
out.onglets = P.ongletsMatch(m(ID, debut)).map(x => x[0]);
P.E.mo = 'tout'; P.vueMatch(); P.vueMatch();
out.n1 = nMatch();                                                              // une seule demande malgré les rendus
out.carte_feuille = P.vueMatchs();
const tick = minuteries.find(x => x[1] === 30000);
out.minuterie = !!tick;
P.FM[ID].t -= 31e3; tick[0](); await tic(); out.n2 = nMatch();                  // fiche ouverte, match en cours : relue
doc.hidden = true; P.FM[ID].t -= 31e3; tick[0](); await tic(); out.n3 = nMatch();   // onglet caché : rien
doc.hidden = false; P.E.vue = 'matchs'; P.FM[ID].t -= 31e3; tick[0](); await tic(); out.n4 = nMatch();   // fiche fermée : rien
P.E.vue = 'match'; feuilleEnvoyee = { ...feuilleEnvoyee, etat: 'fini', detail: 'FT' };
P.FM[ID].t -= 31e3; tick[0](); await tic(); out.n5 = nMatch(); out.fiche_finie = P.vueMatch();
P.FM[ID].t -= 31e3; tick[0](); for (const g of ecoute.visibilitychange || []) g(); await tic(); out.n6 = nMatch();   // terminé : plus rien
Object.assign(P.E, { vue: 'match', match: VENIR, mo: 'tout' }); out.fiche_venir = P.vueMatch(); await tic();
out.venir = demandes.filter(d => d[0].includes(encodeURIComponent(VENIR))).length;
out.cache = demandes.filter(d => d[0].startsWith('/foot/match.json')).map(d => d[1]);
console.log(JSON.stringify(out));
"""


def _rendre(tmp_path, langue):
    (tmp_path / "h.mjs").write_text(HARNAIS, encoding="utf-8")
    (tmp_path / "d.json").write_text(json.dumps({"resume": _resume(), "tableau": _tableau()}, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([NODE, str(tmp_path / "h.mjs"), os.path.join(R, "algo", "foot.html"), str(tmp_path / "d.json"), langue,
                        os.path.join(R, "workers", "algo", "worker.js")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(NODE is None, reason="node absent")
def test_fiche_et_carte_en_direct(tmp_path):
    for langue in ("fr", "en"):
        fr = langue == "fr"
        o = _rendre(tmp_path, langue)
        for k, v in o.items():
            if isinstance(v, str):
                for mauvais in ("undefined", "NaN", "null", "[object", "Invalid Date"):
                    assert mauvais not in v, (langue, k, mauvais)
        # --- la carte de la liste : les buteurs sous chaque équipe, d'après le tableau (aucune feuille lue)
        L = o["liste"]
        assert o["avant_liste"] == 0
        assert '<span class="bl"><span>⚽ Taty Castellanos 12&#39;, 41&#39; (pen.), 54&#39;</span>' in L
        assert "⚽ Matías Soulé 20&#39;" in L and "⚽ Kaio Jorge 65&#39;" in L and "Pedro 80&#39;" in L
        assert ("⚽ Ilario Monterisi 45&#39;+2&#39; (csc)" if fr else "⚽ Ilario Monterisi 45&#39;+2&#39; (o.g.)") in L
        assert '<span class="r">🟥 Ilario Monterisi 74&#39;</span>' in L and "● 88&#39;" in L
        assert L.index("Frosinone") < L.index("Matías Soulé") < L.index(">Lazio<") < L.index("Taty Castellanos")   # chaque ligne sous son équipe
        # --- la fiche : score en direct, buteurs, chronologie d'abord, statistiques
        t = o["fiche_tout"]
        assert '<p class="sc-f"><b>2 – 6</b> <span class="ko">● 88&#39;</span></p>' in t and '<div class="bts">' in t
        assert ("Le film du match" if fr else "Match timeline") in t and t.index('class="film"') < t.index("📊")
        for bout in (("passe décisive : Mattia Zaccagni", "passe décisive : Luca Mazzitelli", "contre son camp", "penalty manqué", "2e carton jaune : expulsé",
                      "VAR · but refusé", "↑ Kaio Jorge", "↓ Marvin Çuni", "Mi-temps · 1-4", "Statistiques du match", "Possession", "58,8 %", "Tirs cadrés",
                      "Arrêts du gardien", "Précision des passes", "89 %", "81 %", "mis à jour toutes les 30 secondes")
                     if fr else ("assist: Mattia Zaccagni", "own goal", "missed penalty", "second yellow: sent off", "VAR · goal disallowed", "Half-time · 1-4",
                                 "Match stats", "58.8%", "Pass accuracy", "updated every 30 seconds")):
            assert bout in t, (langue, bout)
        assert t.count('<li class="d') + t.count('<li class="x') == 13 and t.count('class="sep"') == 1      # 15 faits, le rouge en double retiré, la mi-temps à part
        assert '<li class="x but"><span class="mn">12&#39;</span>' in t and '<li class="d"><span class="mn">27&#39;</span><span class="ic" aria-hidden="true">🟨</span>' in t
        assert 'style="width:58.8%"' in t and 'style="width:41.2%"' in t                                   # barres comparées
        assert "Mattéo Guendouzi" in t and "Nicolò Rovella" in t                                          # noms tels que la source les écrit
        assert o["fiche_stats"].count('class="film"') == 1 and "📊" in o["fiche_stats"]
        assert "stats" in o["onglets"] and "compo" in o["onglets"]
        # --- les compositions de la feuille, marquées
        c = o["fiche_compo"]
        assert '<span class="sys">4-2-3-1</span>' in c and "Taty Castellanos <span class=\"mq\">⚽⚽⚽</span>" in c
        assert "Mattia Zaccagni <span class=\"mq\">👟👟</span>" in c and "Ilario Monterisi <span class=\"mq\">🟨⚽<sup>csc</sup>🟨🟥</span>" in c
        assert "Marvin Çuni <span class=\"mq\"><sup>↓46&#39;</sup></span>" in c and "Kaio Jorge <span class=\"mq\"><sup>↑46&#39;</sup>⚽</span>" in c
        assert "film" not in c and "📊" not in c
        # --- jamais de rafale : une demande par période, rien onglet caché ni fiche fermée, plus rien une fois terminé
        assert o["n1"] == 1 and o["minuterie"] and o["n2"] == 2 and o["n3"] == 2 and o["n4"] == 2 and o["n5"] == 3 and o["n6"] == 3
        assert set(o["cache"]) == {"no-cache"}
        fin = o["fiche_finie"]
        assert ("Fin du match · 2-6" if fr else "Full time · 2-6") in fin and "● 88" not in fin
        assert o["venir"] == 0 and ("Le film du match" if fr else "Match timeline") not in o["fiche_venir"]       # pas commencé : aucune lecture
        # --- des faits : aucun % ni mot interdit dans ce qui est ajouté
        for k in ("fiche_tout", "fiche_compo"):
            assert not re.search(r"pinnacle|marché|\bcotes?\b|value", o[k], re.I)


# ------------------------------------------------------------------ 3. pages Google d'un match joué
def _match_joue(chrono=True):
    m = {"id": "I1:2026-12-14:Frosinone:Lazio", "div": "I1", "date": "2026-12-14", "debut": "2026-12-14T19:45Z", "heure": "20:45",
         "dom": "Frosinone", "ext": "Lazio", "fini": True, "score": [2, 6], "p": {"1n2": {"1": 0.2, "N": 0.25, "2": 0.55}}}
    if chrono:
        m["chrono"] = {"ev": [["12'", "but", "ext", "Taty Castellanos", "Mattia Zaccagni"], ["20'", "but", "dom", "Matías Soulé", ""],
                              ["41'", "pen", "ext", "Taty Castellanos", ""], ["45'+2'", "csc", "ext", "Ilario Monterisi", ""],
                              ["54'", "but", "ext", "Taty Castellanos", "Mattia Zaccagni"], ["61'", "jaune", "ext", "Nicolò Rovella", ""],
                              ["74'", "rouge", "dom", "Ilario Monterisi", ""], ["80'", "but", "ext", "Pedro", ""], ["x"], None]}
    return m


def test_pages_google_match_joue(monkeypatch):
    import pages_foot as PG
    p = PG.panneau_buteurs(_match_joue())
    assert "<h2>Buteurs, passeurs et cartons</h2>" in p and "<b>Frosinone</b><br>⚽ Matías Soulé 20&#x27;<br>🟥 Ilario Monterisi 74&#x27;" in p
    assert "⚽ Taty Castellanos 12&#x27;, 41&#x27; (pen.), 54&#x27; · Ilario Monterisi 45&#x27;+2&#x27; (csc) · Pedro 80&#x27;" in p
    assert "👟 Passes décisives : Mattia Zaccagni (2)" in p and "🟨 Nicolò Rovella 61&#x27;" in p
    en = PG.panneau_buteurs(_match_joue(), "en")
    assert "Scorers, assists and cards" in en and "👟 Assists: Mattia Zaccagni (2)" in en and "(o.g.)" in en
    assert PG.panneau_buteurs(_match_joue(False)) == "" and PG.panneau_buteurs({**_match_joue(), "fini": False}) == ""
    assert PG.panneau_buteurs({**_match_joue(False), "chrono": {"ev": "x"}}) == ""
    # la page du match joué (championnat) : le panneau sous le score ; aucun fichier lu
    monkeypatch.setattr(PG, "lignes_saison", lambda div, saison: [])
    monkeypatch.setattr(PG, "face_a_face", lambda div, dom, ext: [])
    monkeypatch.setattr(PG.CO, "DIVS", {**PG.CO.DIVS, "I1": PG.CO.DIVS.get("I1", "Serie A")})
    for L in ("fr", "en"):
        _, h = PG.page_match(_match_joue(), "2627", L)
        assert h.index('class="sc"') < h.index("Buteurs, passeurs et cartons" if L == "fr" else "Scorers, assists and cards")
        assert "Taty Castellanos" in h and "undefined" not in h and "None" not in h
    src = open(os.path.join(R, "foot", "pages_foot.py"), encoding="utf-8").read()
    assert src.count("{panneau_buteurs(m, L)}") == 2                                   # championnat et coupe ; aucune nouvelle famille de pages
