# -*- coding: utf-8 -*-
"""Paquets 961 et 962 : foot — ⭐ équipes suivies et alertes (961), le foot dans le défi de l'Arena (962)."""
import os
import re
import shutil
import subprocess
import tempfile

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lire = lambda *p: open(os.path.join(R, *p), encoding="utf-8").read()  # noqa: E731
FOOT, ARENA = lire("algo", "foot.html"), lire("algo", "arena.html")
INTERDITS = (r"marché", r"pinnacle", r"\bvalue\b")   # « di.marches » (clé de données, paquet 949) n'est pas le mot


def scripts(html):
    return [m.group(2) for m in re.finditer(r"<script\b([^>]*)>(.*?)</script>", html, re.S)
            if "src=" not in m.group(1) and "ld+json" not in m.group(1) and m.group(2).strip()]


@pytest.mark.parametrize("nom,html", [("foot", FOOT), ("arena", ARENA)], ids=["foot", "arena"])   # 1012 : un identifiant court (la page entière dans l'identifiant dépassait la taille permise à l'environnement de node)
def test_js_des_pages_valide(nom, html):
    if not shutil.which("node"):
        pytest.skip("node absent")
    S = scripts(html)
    assert S
    for i, s in enumerate(S):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(s)
        try:
            r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
            assert r.returncode == 0, f"{nom} script {i} : {r.stderr[:400]}"
        finally:
            os.unlink(f.name)


def test_961_page_foot_etoiles():
    # une ⭐ par équipe sur le détail d'un match, les favoris du compte (préfixe « ft: »), l'invitation sans compte
    assert "const cleEq = (m, c) => `ft:eq:${m.div}:${m[c]}`" in FOOT
    assert "h += favBoutons(m) + '</div>';" in FOOT and "${b('dom')}${b('ext')}" in FOOT
    assert "fetch('/compte/api/favoris'" in FOOT and "type: 'joueur', cle, actif" in FOOT
    assert "fetch('/compte/api/moi'" in FOOT and "startsWith('ft:')" in FOOT
    assert "if (!FAV.connecte)" in FOOT and "Crée ton compte gratuit pour suivre tes équipes" in FOOT
    assert "/compte/api/push/cle" in FOOT and "data-ft-notif" in FOOT
    assert "${etoile(m, 'dom')}${esc(m.dom)}" in FOOT and "${etoile(m, 'ext')}${esc(m.ext)}" in FOOT
    # le bouton n'est pas dans une carte cliquable (pas de bouton dans un bouton)
    carte = FOOT[FOOT.index("function carte(m)"):FOOT.index("function filtres()")]
    assert "data-fav" not in carte


def test_961_worker():
    n, w = lire("workers", "algo", "notifs.js"), lire("workers", "algo", "worker.js")
    assert "export async function notifsFoot(env, lireDirect = null, maintenant = Date.now())" in n
    assert "ETAT_FOOT_R2 = 'notifs/etat_foot.json'" in n and "FOOT_R2 = 'site/algo/foot.json'" in n
    bloc = n[n.index("export async function notifsFoot"):n.index("// ------------------------------------------------------------------ 925")]
    assert bloc.index("await env.COFFRE.put(ETAT_FOOT_R2") < bloc.index("await distribuer(")   # l'état avant l'envoi
    assert "libre: true" in bloc                                                              # compte confirmé, sans Plus
    assert "timeZone: 'Europe/Paris'" in n
    cron = w.split("if (c === '7 * * * *')")[1].split("\n")[1]
    assert "notifsFoot(env, () => footDirectMatchs(env)).catch(() => null)" in cron
    assert "export async function footDirectMatchs(env" in w and "matchs: await footDirectMatchs(env, maintenant)" in w
    assert "'notifs/etat_foot.json'" not in w                                                 # aucune route vers l'état


def test_962_arena():
    js = lire("workers", "algo", "arena.js")
    assert "export function docFoot(doc)" in js and "export function candidatsFoot(doc, jour, maintenant)" in js
    assert "docs.foot = docFoot(await lireJsonCourt(env, FOOT_R2));" in js
    assert "/^(tt|bad|basket|foot):/" in js
    # le % n'est donné qu'une fois le match commencé (même règle que les autres sports)
    assert "...(commence && typeof (x.p_home ?? d.pct[m.uid]) === 'number' ? { p_home: x.p_home ?? d.pct[m.uid] } : {})" in js
    assert "m.sport==='foot'?'⚽ '" in ARENA and ARENA.count("m.sport==='foot'?'⚽ '") == 2
    assert "if(m.sport==='foot')return '/foot'" in ARENA
    assert "hors match nul" in ARENA and "excluding the draw" in ARENA
    assert "un match nul ne compte pour personne" in ARENA and "a draw counts for no one" in ARENA
    # 965 : le foot avant le tennis (2 places au plus)
    assert "(foot, tennis, basket les soirs" in ARENA and "(football, tennis, basketball on" in ARENA
    assert "choisis avant le tennis" in ARENA and "picked before tennis" in ARENA


def test_mots_interdits():
    # les ajouts 961 / 962 (ailleurs, « value » est l'attribut HTML des listes et « marches » une clé de données)
    ajout = FOOT[FOOT.index("961 : suivre ses équipes"):FOOT.index("function rend()")]
    regle = ARENA[ARENA.index("Les jours de foot, jusqu'à 2 des 5 matchs"):ARENA.index("Un match choisi le reste toute la journée")]
    n = lire("workers", "algo", "notifs.js")
    bloc = n[n.index("// ------------------------------------------------------------------ 961"):n.index("// ------------------------------------------------------------------ 925")]
    for nom, texte in (("foot", ajout), ("arena", regle), ("notifs", bloc)):
        for mot in INTERDITS + (r"\bparie", r"\bmise"):
            assert not re.search(mot, texte, re.I), (nom, mot)
    assert not re.search(r"marché|pinnacle", FOOT + ARENA, re.I)
