"""621 (Lucas : « le bouche-à-oreille, que les partages amènent les partages » ; version sobre, la mascotte en petit) :
Arena — défie un ami (lien = code de parrainage, jamais les choix de l'autre), ta journée à partager ; parrainage visible
(bienvenue, section Plus, e-mail de bienvenue)."""
from pathlib import Path

R = Path(__file__).resolve().parents[1]
A = (R / 'algo/arena.html').read_text(encoding='utf-8')
I = (R / 'algo/index.html').read_text(encoding='utf-8')
W = (R / 'workers/algo/arena.js').read_text(encoding='utf-8')
C = (R / 'workers/algo/comptes.js').read_text(encoding='utf-8')
V = (R / 'workers/algo/ventes.js').read_text(encoding='utf-8')


def test_arena_defi_et_journee():
    for id_ in ('id="defi-recu"', 'id="defier"', 'id="journee"'):
        assert id_ in A, id_
    for cle in ('dfT:', 'dfGo:', 'jrPart:', 'rcGo:', 'rcOk:'):
        assert A.count(cle) == 2, cle
    assert '/mascotte/smash.svg' in A and "href=\"/?parrain='+RECU.code" in A
    assert "'https://gamesetalgo.com/arena?'+(lang==='en'?'lang=en&':'')+'defi='+c" in A
    assert "textes();charger().then(defiRecu);" in A
    for e in ("'arena_defi'", "'arena_defi_ouvert'", "'arena_journee'"):
        assert e in V, e


def test_worker_ne_montre_jamais_les_choix_du_rival():
    seg = W[W.index('async function rivauxDuJour'):W.index('async function idDuCode')]
    assert "out.push({ pseudo: r.pseudo || pseudoParDefaut(id), bons: s.bons, n: s.n });" in seg and 'choix:' not in seg.split('out.push')[1]
    assert "if (p === 'defi' && req.method === 'GET')" in W and "if (id === u.id) return rep({ ok: false, erreur: 'soi' }, 400);" in W


def test_parrainage_visible():
    assert 'id="plus-parrain"' in I and "(COMPTE ? blocParrainage() : '')" in I
    assert "pr_t:'Une semaine de Plus pour toi, une pour ton ami'" in I
    assert 'export function mailBienvenue' in C and 'mailBienvenue(u, base(req, env), u.lang || lang)' in C   # 624 : via premiereConfirmation
    seg = C[C.index('export function mailBienvenue'):C.index('export async function finsOffert')]
    for mot in ('cote', 'marché', 'Pinnacle'):
        assert mot not in seg, mot
