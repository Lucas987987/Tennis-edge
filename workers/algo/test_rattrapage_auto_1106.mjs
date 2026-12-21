// 1106 (21/12/2026, Lucas : « oui active la sonde » — sans avoir à cliquer ; les déclenchements passent par le worker) —
// l'historique des compositions du foot en automatique (rattrapageComposAuto) : la sonde UNE fois (marqueur seulement si
// GitHub accepte, nouvel essai 10 minutes plus tard), les lots seulement si la sonde a trouvé des compositions, un à la fois
// (verrou), 6 par nuit au plus, l'étude une seule fois à la fin, le Telegram privé aux heures calmes, l'interrupteur.
// Horloge FIXÉE ; coffre, GitHub et Telegram bouchonnés ; ne lit aucun fichier hors du worker.
import test from 'node:test';
import assert from 'node:assert/strict';

const _Date = Date, FIXE = _Date.parse('2026-12-21T13:03:00Z');       // lundi 21/12/2026, 14 h 03 à Paris
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };

const { rattrapageComposAuto, RATTRAPAGE_AUTO, RATTRAPAGE_AVANCEMENT, RATTRAPAGE_LOTS_NUIT, fenetreLots, heureMessage, nuitRattrapage, messageProgression } = await import('./worker.js');

const T = (iso) => _Date.parse(iso);
function coffre(init = {}) {
  const m = new Map(Object.entries(init).map(([k, v]) => [k, typeof v === 'string' ? v : JSON.stringify(v)]));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, String(v)); } };
}
const etat = (C) => JSON.parse(C.m.get(RATTRAPAGE_AUTO) || 'null');
const avancer = (C, sec, v) => { const a = JSON.parse(C.m.get(RATTRAPAGE_AVANCEMENT) || '{}'); a[sec] = v; C.m.set(RATTRAPAGE_AVANCEMENT, JSON.stringify(a)); };
// GitHub et Telegram bouchonnés : statuts réglables, chaque appel noté
function reseau() {
  const R = { gh: 204, tg: true, dispatch: [], telegram: [] };
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.github.com/')) { R.dispatch.push({ u, corps: JSON.parse(o.body), h: o.headers }); return { status: R.gh, ok: R.gh >= 200 && R.gh < 300 }; }
    if (u.startsWith('https://api.telegram.org/')) { R.telegram.push({ u, corps: JSON.parse(o.body) }); return { status: R.tg ? 200 : 500, ok: R.tg }; }
    throw new Error('réseau interdit : ' + u);
  };
  return R;
}
const ENV = (C, plus = {}) => ({ GH_TOKEN: 'g', COFFRE: C, TELEGRAM_TOKEN: 'tk', TELEGRAM_CHAT_ID: 'prive', TELEGRAM_SITE_CHAT_ID: 'site', ...plus });
const SONDE_OK = (fin) => ({ fin, ok: true, saisons_ok: ['2526', '2324', '2223'], xg: false, message: 'MSG_SONDE_OK' });
const LOT = (fin, plus = {}) => ({ fin, n: 1, resumes: 1500, avec_compo: 1490, avec_xg: 0, matchs_listes: 300, reste_a_lire: 2000, termine: false,
  cumul: { lus: 1500, avec: 1490, abandons: 0 }, couverture_xg_7j: { jours: 7, termines: 60, avec_xg: 21, par_src: { f: 21 } }, ...plus });

test('1106 : fenêtres — lots de 21 h 03 à 5 h 13 UTC, une « nuit » par clé, messages de 8 h à 22 h (Paris)', () => {
  assert.equal(fenetreLots(T('2026-12-21T21:03:00Z')), true);
  assert.equal(fenetreLots(T('2026-12-22T05:13:00Z')), true);
  assert.equal(fenetreLots(T('2026-12-22T05:23:00Z')), false);          // trop tard : foot_prix (6 h 23) et foot_quotidien (6 h 41)
  assert.equal(fenetreLots(T('2026-12-21T20:53:00Z')), false);          // trop tôt : derniers coups d'envoi, foot_prix 19 h 23
  assert.equal(nuitRattrapage(T('2026-12-21T21:03:00Z')), nuitRattrapage(T('2026-12-22T05:13:00Z')));
  assert.notEqual(nuitRattrapage(T('2026-12-22T05:13:00Z')), nuitRattrapage(T('2026-12-22T21:03:00Z')));
  assert.equal(heureMessage(T('2026-12-21T07:03:00Z')), true);           // 8 h 03 Paris
  assert.equal(heureMessage(T('2026-12-21T06:53:00Z')), false);          // 7 h 53
  assert.equal(heureMessage(T('2026-12-21T20:53:00Z')), true);           // 21 h 53
  assert.equal(heureMessage(T('2026-12-21T21:03:00Z')), false);          // 22 h 03
  assert.equal(heureMessage(T('2026-06-21T06:03:00Z')), true);           // été : 8 h 03 Paris = 6 h 03 UTC
});

test('1106 : hors des minutes en :x3, interrupteur (variable ou coffre), sans jeton → rien, sans lecture ni réseau', async () => {
  const R = reseau();
  let lu = 0; const C0 = { get: async () => { lu++; return null; }, put: async () => {} };
  for (const h of ['2026-12-21T13:00:00Z', '2026-12-21T13:04:00Z', '2026-12-21T13:14:00Z'])
    assert.equal(await rattrapageComposAuto(ENV(C0), T(h)), 'rien');
  assert.equal(lu, 0);
  assert.equal(await rattrapageComposAuto(ENV(C0, { FOOT_RATTRAPAGE_AUTO: '0' })), 'coupe');
  assert.equal(lu, 0);
  const C = coffre({ [RATTRAPAGE_AUTO]: { arret: true } });
  assert.equal(await rattrapageComposAuto(ENV(C)), 'coupe');
  assert.equal(await rattrapageComposAuto({ COFFRE: coffre() }), 'sans_jeton');
  assert.equal(await rattrapageComposAuto({ GH_TOKEN: 'g' }), 'sans_jeton');
  assert.equal(R.dispatch.length + R.telegram.length, 0);
  // la variable « 1 » (wrangler.toml) ou absente : actif
  assert.equal(await rattrapageComposAuto(ENV(coffre(), { FOOT_RATTRAPAGE_AUTO: '1' })), 'sonde_lancee');
});

test('1106 : la sonde UNE SEULE FOIS, tout de suite ; marqueur seulement si GitHub accepte (2xx), nouvel essai 10 min plus tard', async () => {
  const R = reseau(); R.gh = 500;
  const C = coffre(), env = ENV(C);
  assert.equal(await rattrapageComposAuto(env), 'refus_500');               // horloge fixée : 14 h 03 Paris
  assert.equal(C.m.has(RATTRAPAGE_AUTO), false);
  R.gh = 422;
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T13:13:00Z')), 'refus_422');
  assert.equal(C.m.has(RATTRAPAGE_AUTO), false);
  R.gh = 204;
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T13:23:00Z')), 'sonde_lancee');
  assert.equal(R.dispatch.length, 3);
  assert.match(R.dispatch[2].u, /\/repos\/Lucas987987\/Tennis-edge\/actions\/workflows\/foot_rattrapage_compos\.yml\/dispatches$/);
  assert.deepEqual(R.dispatch[2].corps, { ref: 'main', inputs: { mode: 'sonde', lot: '1500', depuis: '2022', auto: 'true' } });
  assert.equal(R.dispatch[2].h.Authorization, 'Bearer g');
  assert.deepEqual(etat(C).sonde, { t: T('2026-12-21T13:23:00Z') });
  for (const h of ['2026-12-21T13:33:00Z', '2026-12-21T21:03:00Z', '2026-12-22T03:03:00Z'])
    assert.equal(await rattrapageComposAuto(env, T(h)), 'attente_sonde');  // jamais relancée, même la nuit
  assert.equal(R.dispatch.length, 3);
  // un autre statut 2xx (200) vaut aussi acceptation
  const R2 = reseau(); R2.gh = 200; const C2 = coffre();
  assert.equal(await rattrapageComposAuto(ENV(C2)), 'sonde_lancee');
  assert.ok(etat(C2).sonde);
  // une sonde déjà faite à la main (avancement présent) : pas relancée
  const R3 = reseau(); const C3 = coffre({ [RATTRAPAGE_AVANCEMENT]: { sonde: SONDE_OK('2026-12-21T10:00Z') } });
  assert.equal(await rattrapageComposAuto(ENV(C3)), 'hors_fenetre');
  assert.equal(R3.dispatch.length, 0);
  assert.equal(etat(C3).sonde.deja, true);
});

test('1106 : sonde sans compositions → Lucas prévenu UNE fois (Telegram privé), rien d’autre ne part, même la nuit', async () => {
  const R = reseau(); const C = coffre(), env = ENV(C);
  await rattrapageComposAuto(env);                                             // sonde lancée à 13 h 03 UTC
  avancer(C, 'sonde', { fin: '2026-12-21T13:05Z', ok: false, saisons_ok: [], message: 'MSG_SONDE_VIDE' });
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T13:13:00Z')), 'sonde_vide');
  assert.equal(R.telegram.length, 1);
  assert.equal(R.telegram[0].corps.chat_id, 'prive');                         // le Telegram PRIVÉ, pas le canal du site
  assert.equal(R.telegram[0].corps.text, 'MSG_SONDE_VIDE');
  assert.match(R.telegram[0].u, /^https:\/\/api\.telegram\.org\/bottk\/sendMessage$/);
  for (const h of ['2026-12-21T13:23:00Z', '2026-12-21T21:03:00Z', '2026-12-22T01:03:00Z', '2026-12-22T08:03:00Z'])
    assert.equal(await rattrapageComposAuto(env, T(h)), 'sonde_vide');
  assert.equal(R.dispatch.length, 1); assert.equal(R.telegram.length, 1);
});

test('1106 : sonde sans compte rendu au bout de 3 h → prévenu une fois (heures calmes) ; Telegram en échec → réessayé', async () => {
  const R = reseau(); const C = coffre(), env = ENV(C);
  await rattrapageComposAuto(env);
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T15:53:00Z')), 'attente_sonde');
  assert.equal(R.telegram.length, 0);
  R.tg = false;
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T16:13:00Z')), 'attente_sonde');
  assert.equal(R.telegram.length, 1); assert.equal(etat(C).alerte_sonde, undefined);   // pas parti : pas noté
  R.tg = true;
  await rattrapageComposAuto(env, T('2026-12-21T16:23:00Z'));
  assert.equal(etat(C).alerte_sonde, T('2026-12-21T16:23:00Z'));
  await rattrapageComposAuto(env, T('2026-12-21T16:33:00Z'));
  assert.equal(R.telegram.length, 2);
  // un compte rendu ANTÉRIEUR au lancement ne compte pas
  const C2 = coffre(); await rattrapageComposAuto(ENV(C2));
  avancer(C2, 'sonde', SONDE_OK('2026-12-20T10:00Z'));
  assert.equal(await rattrapageComposAuto(ENV(C2), T('2026-12-21T13:13:00Z')), 'attente_sonde');
});

test('1106 : sonde réussie → message aux heures calmes ; lots la nuit seulement, UN À LA FOIS (verrou), 6 par nuit au plus', async () => {
  const R = reseau(); const C = coffre(), env = ENV(C);
  await rattrapageComposAuto(env);
  avancer(C, 'sonde', SONDE_OK('2026-12-21T13:05Z'));
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T13:13:00Z')), 'hors_fenetre');   // le jour : pas de lot
  assert.deepEqual(R.telegram.map((x) => x.corps.text), ['MSG_SONDE_OK']);
  assert.equal(R.dispatch.length, 1);
  // 21 h 03 UTC : premier lot
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T21:03:00Z')), 'lot_lance');
  assert.deepEqual(R.dispatch[1].corps, { ref: 'main', inputs: { mode: 'lot', lot: '1500', depuis: '2022', auto: 'true' } });
  let e = etat(C);
  assert.equal(e.verrou.t, T('2026-12-21T21:03:00Z')); assert.equal(e.lots, 1);
  // tant que le lot n'a pas rendu compte : jamais deux en parallèle
  for (const h of ['2026-12-21T21:13:00Z', '2026-12-21T21:43:00Z', '2026-12-21T22:23:00Z'])
    assert.equal(await rattrapageComposAuto(env, T(h)), 'en_cours');
  assert.equal(R.dispatch.length, 2);
  // compte rendu du lot → le suivant part au créneau suivant ; et ainsi de suite jusqu'au plafond de la nuit
  let t = T('2026-12-21T21:03:00Z');
  for (let k = 2; k <= RATTRAPAGE_LOTS_NUIT; k++) {
    avancer(C, 'lot', LOT(new Date(t + 55 * 60e3).toISOString().slice(0, 16) + 'Z', { n: k - 1 }));
    t += 60 * 60e3;
    assert.equal(await rattrapageComposAuto(env, t), 'lot_lance', 'lot ' + k);
  }
  assert.equal(R.dispatch.length, 1 + RATTRAPAGE_LOTS_NUIT);
  avancer(C, 'lot', LOT(new Date(t + 55 * 60e3).toISOString().slice(0, 16) + 'Z', { n: 6 }));
  assert.equal(await rattrapageComposAuto(env, t + 60 * 60e3), 'plafond');                  // 7e lot de la nuit : non
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T05:13:00Z')), 'plafond');
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T05:23:00Z')), 'hors_fenetre');
  assert.equal(R.dispatch.length, 1 + RATTRAPAGE_LOTS_NUIT);
  // la nuit suivante : de nouveau permis
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T21:03:00Z')), 'lot_lance');
  e = etat(C);
  assert.equal(e.lots, 7); assert.equal(e.nuits[nuitRattrapage(T('2026-12-22T21:03:00Z'))], 1);
  // GitHub refuse un lot : rien de noté (pas de verrou), nouvel essai 10 minutes plus tard
  avancer(C, 'lot', LOT('2026-12-22T21:58Z', { n: 7 }));
  R.gh = 503;
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T22:03:00Z')), 'refus_503');
  assert.equal(etat(C).verrou, null); assert.equal(etat(C).lots, 7);
  R.gh = 204;
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T22:13:00Z')), 'lot_lance');
});

test('1106 : un message de progression par jour au plus (heures calmes), seulement s’il y a du neuf', async () => {
  const R = reseau(); const C = coffre(), env = ENV(C);
  await rattrapageComposAuto(env);
  avancer(C, 'sonde', SONDE_OK('2026-12-21T13:05Z'));
  await rattrapageComposAuto(env, T('2026-12-21T13:13:00Z'));                // message de la sonde
  await rattrapageComposAuto(env, T('2026-12-21T21:03:00Z'));                // lot 1
  avancer(C, 'lot', LOT('2026-12-21T21:58Z'));
  await rattrapageComposAuto(env, T('2026-12-21T22:03:00Z'));                // lot 2 (la nuit : aucun message)
  assert.equal(R.telegram.length, 1);
  avancer(C, 'lot', LOT('2026-12-21T22:58Z', { n: 2, cumul: { lus: 3000, avec: 2980, abandons: 1 } }));
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T07:03:00Z')), 'hors_fenetre');   // 8 h 03 Paris
  assert.equal(R.telegram.length, 2);
  const txt = R.telegram[1].corps.text;
  assert.match(txt, /2 lot\(s\) lancé\(s\), dont 2 cette nuit/);
  assert.match(txt, /3000 matchs lus, 2980 avec composition/);
  assert.match(txt, /xG des matchs du site \(7 derniers jours\) : 21\/60/);
  assert.equal(R.telegram[1].corps.chat_id, 'prive');
  for (const h of ['2026-12-22T07:13:00Z', '2026-12-22T12:03:00Z', '2026-12-22T20:53:00Z']) await rattrapageComposAuto(env, T(h));
  assert.equal(R.telegram.length, 2);                                         // une fois par jour
  // le lendemain, sans nouveau compte rendu : rien ; avec : un message
  await rattrapageComposAuto(env, T('2026-12-23T07:03:00Z'));
  assert.equal(R.telegram.length, 2);
  avancer(C, 'lot', LOT('2026-12-23T07:20Z', { n: 3 }));
  await rattrapageComposAuto(env, T('2026-12-23T07:33:00Z'));
  assert.equal(R.telegram.length, 3);
  assert.doesNotMatch(messageProgression({ lots: 1 }, LOT('x'), FIXE), /undefined|NaN|champ du fournisseur/);
  assert.match(messageProgression({ lots: 1 }, LOT('x', { couverture_xg_7j: { termines: 9, avec_xg: 4, xg_noms_f: ['expectedGoals'] } }), FIXE),
    /4\/9 matchs terminés archivés \(champ du fournisseur : expectedGoals\)/);
});

test('1106 : verrou expiré (90 min sans compte rendu) → lot suivant ; 3 de suite → arrêt et Lucas prévenu une fois', async () => {
  const R = reseau(); const C = coffre(), env = ENV(C);
  await rattrapageComposAuto(env);
  avancer(C, 'sonde', SONDE_OK('2026-12-21T13:05Z'));
  await rattrapageComposAuto(env, T('2026-12-21T13:13:00Z'));
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T21:03:00Z')), 'lot_lance');
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T22:23:00Z')), 'en_cours');    // 80 min
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T22:33:00Z')), 'lot_lance');   // 90 min : verrou expiré
  assert.equal(etat(C).expires, 1);
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T00:03:00Z')), 'lot_lance');
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T01:33:00Z')), 'bloque');      // 3e expiration
  assert.equal(R.dispatch.length, 4);
  assert.equal(R.telegram.length, 1);                                         // la nuit : pas de message
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T07:03:00Z')), 'bloque');
  assert.equal(R.telegram.length, 2); assert.match(R.telegram[1].corps.text, /arrêté/);
  await rattrapageComposAuto(env, T('2026-12-22T07:13:00Z'));
  assert.equal(R.telegram.length, 2); assert.equal(R.dispatch.length, 4);
  // des lots qui ne lisent rien (compte rendu à zéro) arrêtent aussi
  const R2 = reseau(); const C2 = coffre(); const env2 = ENV(C2);
  await rattrapageComposAuto(env2);
  avancer(C2, 'sonde', SONDE_OK('2026-12-21T13:05Z'));
  let t = T('2026-12-21T21:03:00Z');
  for (let k = 0; k < 3; k++) {
    assert.equal(await rattrapageComposAuto(env2, t), 'lot_lance');
    avancer(C2, 'lot', LOT(new Date(t + 5 * 60e3).toISOString().slice(0, 16) + 'Z', { resumes: 0, matchs_listes: 0 }));
    t += 10 * 60e3;
  }
  assert.equal(await rattrapageComposAuto(env2, t), 'bloque');
  assert.equal(R2.dispatch.length, 4);
});

test('1106 : rattrapage terminé → l’étude UNE fois (la nuit), puis son résultat au matin, puis plus rien', async () => {
  const R = reseau(); const C = coffre(), env = ENV(C);
  await rattrapageComposAuto(env);
  avancer(C, 'sonde', SONDE_OK('2026-12-21T13:05Z'));
  await rattrapageComposAuto(env, T('2026-12-21T13:13:00Z'));
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T21:03:00Z')), 'lot_lance');
  avancer(C, 'lot', LOT('2026-12-21T21:58Z', { reste_a_lire: 0, termine: true, cumul: { lus: 12000, avec: 11800, abandons: 0 } }));
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T22:03:00Z')), 'etude_lancee');
  assert.deepEqual(R.dispatch.at(-1).corps, { ref: 'main', inputs: { mode: 'etude', lot: '1500', depuis: '2022', auto: 'true' } });
  for (const h of ['2026-12-21T22:13:00Z', '2026-12-22T02:03:00Z'])
    assert.equal(await rattrapageComposAuto(env, T(h)), 'attente_etude');
  assert.equal(R.dispatch.length, 3);                                         // sonde, 1 lot, 1 étude
  avancer(C, 'etude', { fin: '2026-12-21T22:09Z', verdict: 'pas_assez_de_donnees', message: 'MSG_ETUDE' });
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T02:13:00Z')), 'attente_message');   // la nuit : on attend 8 h
  assert.equal(R.telegram.length, 1);
  assert.equal(await rattrapageComposAuto(env, T('2026-12-22T07:03:00Z')), 'fini');
  assert.equal(R.telegram.length, 2);
  assert.match(R.telegram[1].corps.text, /^MSG_ETUDE\nRattrapage terminé : 1 lot\(s\) · 12000 matchs lus, 11800 avec composition\.$/);
  for (const h of ['2026-12-22T07:13:00Z', '2026-12-22T21:03:00Z', '2026-12-29T21:03:00Z'])
    assert.equal(await rattrapageComposAuto(env, T(h)), 'fini');
  assert.equal(R.dispatch.length, 3); assert.equal(R.telegram.length, 2);
  // le jour, un rattrapage fini attend la fenêtre de nuit pour l'étude ; GitHub refuse → nouvel essai
  const R2 = reseau(); const C2 = coffre({ [RATTRAPAGE_AVANCEMENT]: { sonde: SONDE_OK('2026-12-21T10:00Z'), lot: LOT('2026-12-21T12:00Z', { termine: true, reste_a_lire: 0 }) } });
  assert.equal(await rattrapageComposAuto(ENV(C2)), 'hors_fenetre');
  R2.gh = 500;
  assert.equal(await rattrapageComposAuto(ENV(C2), T('2026-12-21T21:03:00Z')), 'refus_500');
  R2.gh = 204;
  assert.equal(await rattrapageComposAuto(ENV(C2), T('2026-12-21T21:13:00Z')), 'etude_lancee');
  assert.equal(R2.dispatch.filter((x) => x.corps.inputs.mode === 'etude').length, 2);
  assert.equal(R2.dispatch.filter((x) => x.corps.inputs.mode === 'lot').length, 0);       // terminé : aucun lot de plus
});

test('1106 : sans Telegram configuré, l’enchaînement continue (les messages attendent)', async () => {
  const R = reseau(); const C = coffre(), env = { GH_TOKEN: 'g', COFFRE: C };
  await rattrapageComposAuto(env);
  avancer(C, 'sonde', SONDE_OK('2026-12-21T13:05Z'));
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T13:13:00Z')), 'hors_fenetre');
  assert.equal(await rattrapageComposAuto(env, T('2026-12-21T21:03:00Z')), 'lot_lance');
  assert.equal(R.telegram.length, 0); assert.equal(etat(C).msg_sonde, undefined);
});
