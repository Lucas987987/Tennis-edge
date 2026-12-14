// Paquet 995 (14/12/2026, Lucas : « la Ligue des champions sur X, en vidéo, et dans les alertes des équipes suivies »).
// Alertes : un match de coupe porte les noms ESPN ; l'équipe est suivie sous son identité de championnat (« ft:eq:E0:Arsenal ») —
//   la clé « clubs » du bloc de la coupe fait le lien : matin, coup d'envoi, résultat (cron horaire) et buts (cron de la minute).
// Vidéo : le worker lance video_question.yml (sujet « cl ») les jours de match de Ligue des champions, une fois, de 15 h à 19 h.
import test from 'node:test';
import assert from 'node:assert/strict';
import { videoFootCL, matchCLDuJour, VIDEO_CL_AUTO, footDirectCoupes, REELS } from './worker.js';
import * as N from './notifs.js';
import { liensCoupes, clesEquipe, lignesFoot, evenementsFoot, notifsFoot, notifsButsFoot, veilleCoupes, butsFoot, cleFoot,
  FOOT_R2, INDEX_R2, ETAT_FOOT_R2, FOOT_VEILLE_R2, ETAT_BUTS_R2 } from './notifs.js';

const P = { '1n2': { 1: 0.46, N: 0.27, 2: 0.27 } };
const F = (div, date, hUtc, dom, ext, x = {}) => ({ id: `${div}:${date}:${dom}:${ext}`, div, comp: div, date, debut: `${date}T${hUtc}Z`, dom, ext, p: P, ...x });
const CLUBS = { Arsenal: ['E0', 'Arsenal'], 'Paris Saint-Germain': ['F1', 'Paris SG'], 'Bayern Munich': ['D1', 'Bayern Munich'] };
const CL1 = F('CL', '2026-12-09', '20:00', 'Paris Saint-Germain', 'Arsenal');     // 21 h à Paris
const CL2 = F('CL', '2026-12-09', '17:45', 'Celtic', 'Bayern Munich', { p: { 'plus2.5': 0.6 } });
const EL1 = F('EL', '2026-12-10', '20:00', 'Lyon', 'FC Porto');
const L1 = F('F1', '2026-12-09', '18:00', 'Lens', 'Nice');
const DOC = { matchs: [CL1, CL2, EL1, L1], competitions: { CL: { clubs: CLUBS }, EL: { clubs: { Lyon: ['F1', 'Lyon'], Arsenal: ['XX', 'Faux'] } }, ECL: { clubs: 'illisible' } } };
const T9 = Date.UTC(2026, 11, 9, 8, 7);                                            // mercredi 9/12, 9 h 07 à Paris

test('995 : le lien coupe → championnat (clé « clubs »), et les clés d\'une équipe', () => {
  const L = liensCoupes(DOC);
  assert.deepEqual(L.Arsenal, ['E0', 'Arsenal']);                                 // la première coupe qui connaît le club l'emporte
  assert.deepEqual(L['Paris Saint-Germain'], ['F1', 'Paris SG']);
  assert.deepEqual(L.Lyon, ['F1', 'Lyon']);
  assert.deepEqual(liensCoupes(null), {});
  assert.deepEqual(liensCoupes({ competitions: { CL: { clubs: { A: ['E0'], B: null, C: ['', 'x'] } } } }), {});
  assert.deepEqual(clesEquipe(CL1, 'dom', L), ['ft:eq:CL:Paris Saint-Germain', 'ft:eq:EL:Paris Saint-Germain', 'ft:eq:ECL:Paris Saint-Germain', 'ft:eq:F1:Paris SG']);
  assert.deepEqual(clesEquipe(CL2, 'dom', L), ['ft:eq:CL:Celtic', 'ft:eq:EL:Celtic', 'ft:eq:ECL:Celtic']);   // connu seulement par les coupes
  assert.deepEqual(clesEquipe(L1, 'dom', L), ['ft:eq:F1:Lens']);                  // championnat : inchangé
  assert.deepEqual(clesEquipe(CL1, 'ext', { toString: ['E0', 'x'] }), ['ft:eq:CL:Arsenal', 'ft:eq:EL:Arsenal', 'ft:eq:ECL:Arsenal']);
});

test('995 : matin, coup d\'envoi, résultat — le favori de championnat reçoit ses matchs de coupe', () => {
  const L = liensCoupes(DOC), ev = evenementsFoot(DOC.matchs, null, {}, T9);
  assert.deepEqual(ev.jour.map((m) => m.dom), ['Celtic', 'Lens', 'Paris Saint-Germain']);
  const arsenal = new Set([cleFoot('E0', 'Arsenal')]), psg = new Set([cleFoot('F1', 'Paris SG')]);
  assert.deepEqual(lignesFoot('jour', ev.jour, arsenal, 'fr', T9, L), ["Paris Saint-Germain – Arsenal à 21 h 00 (l'algo : Arsenal 27 %)"]);
  assert.deepEqual(lignesFoot('jour', ev.jour, psg, 'en', T9, L), ['Paris Saint-Germain vs Arsenal at 21:00 (the algo: Paris Saint-Germain 46%)']);
  assert.deepEqual(lignesFoot('jour', ev.jour, new Set([cleFoot('D1', 'Bayern Munich')]), 'fr', T9, L), ['Celtic – Bayern Munich à 18 h 45']);   // 1N2 non publié : pas de %
  assert.deepEqual(lignesFoot('jour', ev.jour, new Set([cleFoot('CL', 'Celtic')]), 'fr', T9, L), ['Celtic – Bayern Munich à 18 h 45']);         // suivi sous le nom de coupe
  assert.deepEqual(lignesFoot('jour', ev.jour, new Set([cleFoot('EL', 'Celtic')]), 'fr', T9, L), ['Celtic – Bayern Munich à 18 h 45']);         // … posé un soir d'une autre coupe
  assert.deepEqual(lignesFoot('jour', ev.jour, new Set([cleFoot('E1', 'Arsenal'), cleFoot('F1', 'Arsenal')]), 'fr', T9, L), []);                // même nom, autre championnat : non
  assert.deepEqual(lignesFoot('jour', ev.jour, arsenal, 'fr', T9), []);           // sans lien (961) : comme avant
  assert.deepEqual(lignesFoot('jour', ev.jour, new Set([...arsenal, ...psg]), 'fr', T9, L).length, 1);   // les deux clubs suivis : une ligne
  const t21 = Date.UTC(2026, 11, 9, 20, 7);
  const e2 = evenementsFoot(DOC.matchs, { [CL2.id]: { a: 1, b: 3, etat: 'fini' } }, {}, t21);
  assert.deepEqual(lignesFoot('debut', e2.debut, arsenal, 'fr', t21, L), ["Paris Saint-Germain – Arsenal : c'est parti (21 h 00)"]);
  assert.deepEqual(lignesFoot('fin', e2.fin, new Set([cleFoot('D1', 'Bayern Munich')]), 'fr', t21, L), ['Celtic 1-3 Bayern Munich']);
  for (const l of lignesFoot('jour', ev.jour, new Set([...arsenal, ...psg, cleFoot('D1', 'Bayern Munich')]), 'fr', T9, L)) assert.ok(!/co[t]e|pa[r]i\b|march[ée]|va[l]ue/i.test(l), l);
});

function coffre(docs = {}) {
  const m = new Map(Object.entries(docs).map(([k, v]) => [k, JSON.stringify(v)]));
  return { m, lus: [], get: async function (k) { this.lus.push(k); return m.has(k) ? { text: async () => m.get(k), body: m.get(k), size: m.get(k).length, etag: 'e' } : null; }, put: async (k, v) => { m.set(k, String(v)); return { key: k }; } };
}
async function telephone(n) {
  const p = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
  const pub = new Uint8Array(await crypto.subtle.exportKey('raw', p.publicKey)), auth = crypto.getRandomValues(new Uint8Array(16));
  return { e: `https://fcm.googleapis.com/fcm/send/tel${n}`, k: N.b64u(pub), s: N.b64u(auth) };
}
async function monde() {
  const tA = await telephone('A'), tB = await telephone('B'), tC = await telephone('C');
  const C = coffre({
    [FOOT_R2]: DOC,
    [INDEX_R2]: { v: 1, u: { a: { j: [cleFoot('E0', 'Arsenal')], m: [], a: [tA], lang: 'fr' }, b: { j: [cleFoot('F1', 'Lens'), 'Sinner'], m: [], a: [tB], lang: 'fr' }, c: { j: [cleFoot('CL', 'Celtic')], m: [], a: [tC], lang: 'en' } } },
    'comptes/u/a.json': { id: 'a', email: 'a@exemple.fr', verifie: true, acces: { formule: null, jusqu_au: null }, push: [tA] },
    'comptes/u/b.json': { id: 'b', email: 'b@exemple.fr', verifie: true, acces: { formule: null, jusqu_au: null }, push: [tB] },
    'comptes/u/c.json': { id: 'c', email: 'c@exemple.fr', verifie: true, acces: { formule: null, jusqu_au: null }, push: [tC] },
  });
  return { C, env: { COFFRE: C, CLE_PRIVEE: 'k'.repeat(40) }, tA, tB, tC };
}

test('995 : notifsFoot — le suiveur d\'Arsenal (championnat) est prévenu de son match de Ligue des champions ; la veille des buts est écrite', async () => {
  const { C, env, tA, tB, tC } = await monde();
  const envois = [], vraiFetch = globalThis.fetch;
  globalThis.fetch = async (u) => { envois.push(String(u)); return new Response('', { status: 201 }); };
  try {
    let r = await notifsFoot(env, async () => ({}), T9);                           // 9 h 07 : « joue aujourd'hui »
    assert.deepEqual([r.envoyes, r.prevus], [3, 3]);
    assert.deepEqual(envois.sort(), [tA.e, tB.e, tC.e].sort());
    assert.equal((await notifsFoot(env, async () => ({}), T9)).calme, true);       // jamais deux fois
    assert.equal(C.m.has(FOOT_VEILLE_R2), false);                                  // rien dans les 75 minutes : aucune écriture
    // 18 h 07 à Paris : Celtic – Bayern (18 h 45) entre dans la veille ; 20 h 07 : + Paris – Arsenal (21 h)
    await notifsFoot(env, async () => ({}), Date.UTC(2026, 11, 9, 17, 7));
    let V = JSON.parse(C.m.get(FOOT_VEILLE_R2)).matchs;
    assert.deepEqual(V.map((m) => m.id), [CL2.id]);
    assert.deepEqual(V[0].k.ext, ['ft:eq:CL:Bayern Munich', 'ft:eq:EL:Bayern Munich', 'ft:eq:ECL:Bayern Munich', 'ft:eq:D1:Bayern Munich']);
    const n0 = envois.length;
    r = await notifsFoot(env, async () => ({}), Date.UTC(2026, 11, 9, 19, 7));
    V = JSON.parse(C.m.get(FOOT_VEILLE_R2)).matchs;
    assert.deepEqual(V.map((m) => m.id), [CL2.id, CL1.id]);
    r = await notifsFoot(env, async () => ({}), Date.UTC(2026, 11, 9, 20, 7));     // coup d'envoi de Paris – Arsenal : au suiveur d'Arsenal
    assert.equal(envois.filter((u) => u === tA.e).length, 2);
    assert.ok(envois.length > n0);
    assert.ok(JSON.parse(C.m.get(ETAT_FOOT_R2)).faits['d|' + CL1.id]);
  } finally { globalThis.fetch = vraiFetch; }
});

test('995 : veille et buts — règles pures', () => {
  const L = liensCoupes(DOC), t = Date.UTC(2026, 11, 9, 19, 7);
  assert.deepEqual(veilleCoupes(DOC.matchs, L, t).map((m) => m.id), [CL2.id, CL1.id]);                      // jamais un championnat, ni la coupe du lendemain
  assert.deepEqual(veilleCoupes(DOC.matchs, L, Date.UTC(2026, 11, 9, 18, 30)).map((m) => m.id), [CL2.id]);  // 21 h : dans 90 min, pas encore
  assert.deepEqual(veilleCoupes(DOC.matchs, L, Date.UTC(2026, 11, 9, 21, 20)).map((m) => m.id), [CL1.id]);  // 18 h 45 + 3 h 30 : sorti
  assert.deepEqual(veilleCoupes([{ ...CL1, fini: true, score: [1, 0] }, null, {}], L, t).length, 0);         // fini au coffre, déchets
  assert.deepEqual(veilleCoupes([CL1, CL1], L, t).length, 1);                                                // doublon ignoré
  const m = veilleCoupes(DOC.matchs, L, t)[1];
  let r = butsFoot([m], { [m.id]: { a: 0, b: 0, etat: 'live', detail: "3'" } }, {}, 1);
  assert.deepEqual([r.buts.length, r.vus[m.id]], [0, [0, 0, 1, 0]]);                                         // première lecture : on pose le score
  r = butsFoot([m], { [m.id]: { a: 1, b: 0, etat: 'live', detail: "23'" } }, r.vus, 2);
  assert.deepEqual(r.buts.map((x) => [x.a, x.b, x.cote, x.detail]), [[1, 0, 'dom', "23'"]]);
  assert.equal(butsFoot([m], { [m.id]: { a: 1, b: 0, etat: 'live' } }, r.vus, 3).buts.length, 0);           // même score : rien
  let s = butsFoot([m], { [m.id]: { a: 0, b: 0, etat: 'live' } }, r.vus, 4);                                 // but annulé : corrigé sans alerte
  assert.deepEqual([s.buts.length, s.vus[m.id].slice(0, 2)], [0, [0, 0]]);
  s = butsFoot([m], { [m.id]: { a: 2, b: 1, etat: 'fini', detail: 'FT' } }, r.vus, 5);                      // deux buts d'un coup : pas d'auteur ; fini : marqué
  assert.deepEqual([s.buts[0].cote, s.buts[0].detail, s.vus[m.id][3]], [null, '', 1]);
  assert.equal(butsFoot([m], { [m.id]: { a: 3, b: 0, etat: 'live' } }, {}, 6).buts.length, 0);              // score déjà monté à la première lecture : pas d'alerte
  assert.equal(butsFoot([m], { [m.id]: { a: '1', b: 0 } }, r.vus, 7).buts.length, 0);                        // score illisible : rien
  assert.equal(butsFoot([m], null, r.vus, 8).buts.length, 0);
});

test('995 : notifsButsFoot — une lecture par minute hors match ; un but = une alerte aux suiveurs, jamais deux fois', async () => {
  const { C, env, tA, tB, tC } = await monde();
  const envois = [], vraiFetch = globalThis.fetch;
  globalThis.fetch = async (u) => { envois.push(String(u)); return new Response('', { status: 201 }); };
  try {
    let lectures = 0, score = { a: 0, b: 0, etat: 'live', detail: "1'" }, demandes = [];
    const direct = async (divs) => { lectures++; demandes = divs; return { [CL1.id]: score }; };
    assert.equal((await notifsButsFoot(env, direct, T9)).calme, true);             // pas de veille : une seule lecture du coffre, pas de direct
    assert.deepEqual([C.lus.filter((k) => k === FOOT_VEILLE_R2).length, C.lus.length, lectures], [1, 1, 0]);
    await notifsFoot(env, async () => ({}), Date.UTC(2026, 11, 9, 19, 7));         // le passage horaire écrit la veille
    envois.length = 0;
    let r0 = await notifsButsFoot(env, direct, Date.UTC(2026, 11, 9, 19, 30));     // 20 h 30 : seul Celtic – Bayern joue, absent du direct
    assert.deepEqual([r0.envoyes, lectures, envois.length, C.m.has(ETAT_BUTS_R2)], [0, 1, 0, false]);
    const t = Date.UTC(2026, 11, 9, 20, 2);
    let r = await notifsButsFoot(env, direct, t);                                  // 21 h 02 : première lecture, 0-0
    assert.deepEqual([r.envoyes, envois.length], [0, 0]);
    assert.deepEqual(demandes, ['CL']);
    score = { a: 0, b: 1, etat: 'live', detail: "17'" };
    r = await notifsButsFoot(env, direct, t + 16 * 60e3);                          // but d'Arsenal : au suiveur d'Arsenal (championnat) seulement
    assert.deepEqual([r.envoyes, r.prevus], [1, 1]);
    assert.deepEqual(envois, [tA.e]);
    assert.deepEqual(JSON.parse(C.m.get(ETAT_BUTS_R2)).s[CL1.id].slice(0, 2), [0, 1]);
    r = await notifsButsFoot(env, direct, t + 17 * 60e3);                          // la minute suivante : rien
    assert.deepEqual([r.envoyes, envois.length], [0, 1]);
    score = { a: 1, b: 1, etat: 'fini', detail: 'FT' };
    r = await notifsButsFoot(env, direct, t + 110 * 60e3);                         // égalisation vue en même temps que la fin
    assert.deepEqual([r.envoyes, envois.length], [1, 2]);
    const avant = lectures;
    r = await notifsButsFoot(env, direct, t + 111 * 60e3);                         // Paris – Arsenal fini au direct, Celtic – Bayern hors fenêtre : plus aucune lecture
    assert.deepEqual([r.calme, lectures - avant, envois.length], [true, 0, 2]);
    // sans direct ou direct en panne : rien, et rien n'est marqué
    assert.deepEqual(await notifsButsFoot(env, null, t), { envoyes: 0 });
    const { C: C2, env: env2 } = await monde();
    C2.m.set(FOOT_VEILLE_R2, C.m.get(FOOT_VEILLE_R2));
    assert.equal((await notifsButsFoot(env2, async () => { throw new Error('panne'); }, t)).sans_direct, true);
    assert.equal(C2.m.has(ETAT_BUTS_R2), false);
    // l'état est écrit AVANT l'envoi : un envoi qui échoue ne rejoue pas le but
    C2.m.set(ETAT_BUTS_R2, JSON.stringify({ s: { [CL1.id]: [0, 0, t, 0] } }));
    const lent = { ...C2, lus: [], get: async (k) => { if (k === INDEX_R2) throw new Error('panne'); return C2.get(k); } };
    await notifsButsFoot({ COFFRE: lent, CLE_PRIVEE: 'k'.repeat(40) }, async () => ({ [CL1.id]: { a: 1, b: 0, etat: 'live', detail: "9'" } }), t + 9 * 60e3).catch(() => null);
    assert.deepEqual(JSON.parse(C2.m.get(ETAT_BUTS_R2)).s[CL1.id].slice(0, 2), [1, 0]);
    void tB; void tC;
  } finally { globalThis.fetch = vraiFetch; }
});

test('995 : textes des buts — français, anglais, aucun mot de prix', () => {
  const m = { dom: 'Paris Saint-Germain', ext: 'Arsenal' };
  assert.equal(N.TXT_BUT.fr.l(m, 1, 0, 'Paris Saint-Germain', "23'"), "But de Paris Saint-Germain ! Paris Saint-Germain 1-0 Arsenal (23')");
  assert.equal(N.TXT_BUT.en.l(m, 1, 2, 'Arsenal', ''), 'Arsenal score! Paris Saint-Germain 1-2 Arsenal');
  assert.equal(N.TXT_BUT.fr.l(m, 2, 2, null, ''), 'Paris Saint-Germain 2-2 Arsenal');
  assert.equal(N.TXT_BUT.fr.t(), '⚽ But !');
});

test('995 : footDirectCoupes — seulement les coupes demandées, noms ESPN', async () => {
  const vraiFetch = globalThis.fetch, appels = [];
  const ev = { competitions: [{ date: '2026-12-09T20:00Z', status: { type: { state: 'in', shortDetail: "67'" } },
    competitors: [{ homeAway: 'home', score: '1', team: { displayName: 'Paris Saint-Germain' } }, { homeAway: 'away', score: '0', team: { displayName: 'Arsenal' } }] }] };
  globalThis.fetch = async (u) => { appels.push(String(u)); if (String(u).includes('uefa.europa')) throw new Error('panne'); return new Response(JSON.stringify({ events: [ev] })); };
  try {
    const o = await footDirectCoupes(['CL', 'CL', 'F1', 'EL', 'XX']);
    assert.deepEqual(o, { [CL1.id]: { a: 1, b: 0, etat: 'live', detail: "67'" } });
    assert.equal(appels.length, 2);
    assert.ok(appels.every((u) => /uefa\.(champions|europa)\/scoreboard$/.test(u)));
    assert.deepEqual(await footDirectCoupes(null), {});
  } finally { globalThis.fetch = vraiFetch; }
});

test('995 : la vidéo de Ligue des champions — les jours de match seulement, une fois, de 15 h à 19 h (Paris)', async () => {
  const vraiFetch = globalThis.fetch, appels = []; let statut = 204;
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: statut }); };
  const C = () => { const m = new Map(); return { m, async get(k) { return m.has(k) ? { text: async () => m.get(k) } : null; }, async put(k, v) { m.set(k, v); } }; };
  try {
    const env = { GH_TOKEN: 'g', COFFRE: C() };
    env.COFFRE.m.set('site/algo/foot_libre.json', JSON.stringify({ matchs: [{ ...CL1, p: undefined }, L1] }));
    assert.equal(await videoFootCL(env, Date.UTC(2026, 11, 9, 13, 7)), 'hors_heure');          // 14 h 07 à Paris
    statut = 422;
    assert.equal(await videoFootCL(env, Date.UTC(2026, 11, 9, 14, 7)), 'refus_422');           // 15 h 07 : refus, l'heure suivante réessaie
    statut = 204;
    assert.equal(await videoFootCL(env, Date.UTC(2026, 11, 9, 15, 7)), 'lancee');
    assert.match(appels.at(-1).u, /video_question\.yml\/dispatches$/);
    assert.deepEqual(appels.at(-1).corps, { ref: 'main', inputs: { essai: 'false', sujet: 'cl' } });
    assert.equal(JSON.parse(env.COFFRE.m.get(VIDEO_CL_AUTO)).jour, '2026-12-09');
    assert.equal(await videoFootCL(env, Date.UTC(2026, 11, 9, 16, 7)), 'deja');
    assert.equal(await videoFootCL(env, Date.UTC(2026, 11, 9, 18, 7)), 'hors_heure');          // 19 h 07
    const n = appels.length;
    assert.equal(await videoFootCL(env, Date.UTC(2026, 11, 10, 14, 7)), 'pas_de_cl');          // jeudi : Ligue Europa seulement → rien, rien de noté
    assert.equal(appels.length, n);
    assert.equal(JSON.parse(env.COFFRE.m.get(VIDEO_CL_AUTO)).jour, '2026-12-09');
    assert.equal(await videoFootCL({ GH_TOKEN: 'g', COFFRE: C() }, Date.UTC(2026, 11, 9, 15, 7)), 'pas_de_cl');   // pas de document
    assert.equal(await videoFootCL({ COFFRE: C() }, Date.UTC(2026, 11, 9, 15, 7)), 'sans_jeton');
    // un match de CL déjà commencé, fini, ou d'un autre jour de Paris : pas un jour de vidéo
    const t = Date.UTC(2026, 11, 9, 15, 7);
    assert.equal(matchCLDuJour({ matchs: [CL1] }, t), true);
    assert.equal(matchCLDuJour({ matchs: [{ ...CL1, fini: true }] }, t), false);
    assert.equal(matchCLDuJour({ matchs: [{ ...CL1, debut: '2026-12-09T14:00Z' }] }, t), false);
    assert.equal(matchCLDuJour({ matchs: [{ ...CL1, debut: '2026-12-09T23:30Z' }] }, t), false);   // 0 h 30 le 10 à Paris
    assert.equal(matchCLDuJour({ matchs: [EL1, L1, null] }, t), false);
    assert.equal(matchCLDuJour(null, t), false);
  } finally { globalThis.fetch = vraiFetch; }
});

test('995 : /reels/foot.mp4 (et question.mp4) servis pour Instagram', () => {
  for (const s of ['tennis', 'basket', 'joueur', 'question', 'foot']) assert.ok(REELS.test(`/reels/${s}.mp4`), s);
  assert.ok(!REELS.test('/reels/autre.mp4') && !REELS.test('/reels/../foot.mp4'));
});
