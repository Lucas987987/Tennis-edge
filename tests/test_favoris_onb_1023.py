"""1023 (Lucas, 15/12/2026) — à l'inscription, « Qui veux-tu suivre ? » : choisir ses favoris (tennis, foot, NBA, basket
Europe) puis activer les alertes ; ouvert à la confirmation du compte, depuis l'e-mail de bienvenue et par une petite
notification tant qu'un compte n'a aucun favori."""
import json
import pathlib
import subprocess

R = pathlib.Path(__file__).resolve().parents[1]
H = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
C = (R / 'workers' / 'algo' / 'comptes.js').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')


def test_cles_des_favoris_comme_les_pages_et_les_alertes():
    assert "`ft:eq:${d}:${n}`" in H                          # foot : ft:eq:<div>:<équipe football-data>
    assert "cle: `bk:eq:${k}`" in H                          # basket et NBA : bk:eq:<comp>:<code>
    for d, n in (('F1', 'Paris SG'), ('E0', 'Man City'), ('SP1', 'Real Madrid'), ('D1', 'Bayern Munich'), ('I1', 'Inter')):
        assert f"['{d}', '{n}'" in H
    assert "apiCompte('favoris', { type: 'joueur', cle, actif })" in H   # l'API existante, une écriture à la fois


def test_declencheurs():
    assert "Q.get('bienvenue') && COMPTE && !onbFavs().size" in H         # à la confirmation
    assert "Q.get('favoris') && COMPTE" in H                               # lien de l'e-mail
    assert 'function toastOnb()' in H and "3 * 864e5" in H                 # petite notification, 3 jours si refermée
    assert "onbFavs().size) return" in H                                   # jamais pour un compte qui a des favoris


def test_deux_etapes_et_alertes():
    assert "ONB.etape = 2" in H and "actionNotifs('on')" in H
    assert "nt_ios" in H and "nt_bloque" in H                              # iPhone hors appli, refus : dit, sans insister
    assert "#onb-suite{position:sticky" in H


def test_texte_public_sans_vocabulaire_interdit():
    i, j = H.index('// 1023 (Lucas, 15/12/2026'), H.index('// 1020 (Lucas, 15/12/2026 : « mets')
    bloc = H[i:j].lower()
    for mot in ('cote', 'marché', 'pinnacle', 'parier', ' mise'):   # « value » : attribut HTML du champ de recherche
        assert mot not in bloc, mot


def test_email_de_bienvenue():
    seg = C[C.index('export function mailBienvenue'):C.index('export async function finsOffert')]
    assert "'Choisir mes favoris'" in seg and '/?favoris=1' in seg
    assert 'Première chose à faire : choisis tes joueurs et tes équipes préférés.' in seg


def test_evenements_comptes():
    for k in ('onb_ouvert', 'onb_toast', 'onb_fini', 'onb_alertes', 'oj_tennis', 'tuile_matchs'):
        assert f"'{k}'" in V and f"{k}:" in V, k


def test_mail_rendu_par_node(tmp_path):
    js = ("import { mailBienvenue } from './comptes.js';"
          "const u = { acces: {}, parrain_code: '' };"
          "const m = mailBienvenue(u, 'https://gamesetalgo.com'); console.log(JSON.stringify({ h: m.html, t: m.texte }));")
    out = subprocess.run(['node', '--input-type=module', '-e', js], cwd=R / 'workers' / 'algo', capture_output=True, text=True, timeout=60)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert 'https://gamesetalgo.com/?favoris=1' in r['h'] and r['t'].startswith('Première chose à faire')
