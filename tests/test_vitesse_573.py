"""573 — vitesse de l'accueil : données demandées dès le début de la page, bilan après match allégé au premier
affichage (le détail suit dans site_plus.json), borne montée après le premier affichage, mesure anonyme chez les
vrais visiteurs (4 tranches)."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import site_leger as SL  # noqa: E402

PAGE = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def test_donnees_demandees_des_le_debut():
    i = PAGE.index('window.__SITE0={v:v,p:fetch("site.json?v="+v)')
    assert i < PAGE.index('<style') and i < PAGE.index('</head>')
    tete = PAGE[PAGE.rindex('<script>', 0, i):PAGE.index('</script>', i)]
    for mode in ('video', 'carte', 'bilan', 'semaine', 'projections'):      # les modes image lisent donnees.json
        assert f'q.get("{mode}")' in tete
    assert 'Math.floor(Date.now()/60000)' in tete                          # même minute que lireJson
    assert "((window.__SITE0 && window.__SITE0.p) || lireJson('site.json')).catch(() => lireJson('donnees.json'))" in PAGE
    assert 'capture' not in PAGE


def test_bilan_apres_match_allege_puis_complet():
    doc = {'matchs': [], 'bilan': {'global': {}},
           'apres_match': {'u1': {'uid': 'u1', 'reel': {'gagnant': 'home', 'score': '6-4 6-4'},
                                  'prevu': {'p_home': .6}, 'ecarts': {'vainqueur_juste': True}}}}
    site, plus = SL.decouper(doc)
    assert site['apres_match']['u1'] == {'uid': 'u1', 'reel': {'gagnant': 'home', 'score': '6-4 6-4'}}
    assert plus['apres_match']['u1']['ecarts'] == {'vainqueur_juste': True}
    assert SL.libre(site)['apres_match']['u1'].get('reel')                 # les matchs terminés restent reconnus
    assert 'if (p && p.apres_match && D.apres_match) p.apres_match = Object.assign({}, D.apres_match, p.apres_match);' in PAGE


def test_borne_montee_apres_le_premier_affichage():
    assert 'requestAnimationFrame(() => setTimeout(monterBorne, 0))' in PAGE
    assert 'if (jeton !== JETON_BORNE' in PAGE and 'JETON_BORNE++;' in PAGE


def test_mesure_anonyme_de_la_vitesse():
    assert 'rendTout(); vitesseAccueil();' in PAGE
    ventes = open(os.path.join(R, 'workers', 'algo', 'ventes.js'), encoding='utf-8').read()
    for e in ('vitesse_rapide', 'vitesse_moyenne', 'vitesse_lente', 'vitesse_tres_lente'):
        assert f"'{e}'" in PAGE and f"'{e}'" in ventes
