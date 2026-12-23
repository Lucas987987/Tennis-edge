"""1119 (Lucas, 23/12/2026, maquette validée : « une entrée simple qui explique les choses ») — l'accueil : une promesse, une
phrase, un bouton, ce que fait le site (matchs, équipes, joueurs, bilan), un scénario ouvert, puis l'accès Plus."""
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import pre_rendu_preuve as PR  # noqa: E402

H = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')
CLES = ('cta_note', 'mn_arena', 'af_titre', 'pied_pages', 'cm_tout_s', 'hp_m_t', 'hp_m', 'hp_e_t', 'hp_e', 'hp_j_t', 'hp_j', 'hp_b_t',
        'hp_b', 'hp_titre', 'ap_txt', 'ap_lien')


def test_ordre_de_l_entree():
    ordre = [H.index(x) for x in ('<h1 class="titre-seo"', '<p class="accroche"', 'id="pv-cta"', 'id="offerts-jour"',
                                  'id="acc-plus"', 'id="hp"', 'id="tuiles-acc"', 'id="atouts-band"', 'id="bilan-h"', 'id="preuve"')]
    assert ordre == sorted(ordre)
    entree = H[H.index('<div class="hero">'):H.index('id="atouts-band"')]
    assert 'pv-pct' not in entree and 'vainqueurs trouvés' not in entree      # pas de % de réussite à l'entrée (tennis seulement)


def test_textes_dans_les_deux_langues():
    for k in CLES:
        assert len(re.findall(r'(?<![\w"])' + k + r':"', H)) == 2 and f'"{k}":"' in H and f'data-t="{k}"' in H, k
    entree = H[H.index('<div class="hero">'):H.index('id="atouts-band"')].lower()
    entree = entree.replace('le bilan de chaque joueur selon sa cote', '')     # 1120 : l'avantage Plus, validé ; jamais une cote
    for mot in ('marché', 'bookmaker', 'pinnacle', 'kalshi', ' parier', ' cote'):
        assert mot not in entree, mot


def test_un_seul_onglet_basket():
    assert "f === 'Tennis' || f === 'Foot' ? f : 'Basket'" in H


def test_plus_sur_l_accueil():
    assert "ap.hidden = abo" in H and 'data-tuile="plus" data-t="ap_lien"' in H and "'tuile_plus'" in V
    i = H.index('function majPrixPlus()')
    assert "document.getElementById('ap-prix')" in H[i:i + 700]              # les prix viennent du serveur, jamais écrits en dur
    bloc = H[H.index('<section id="acc-plus"'):H.index('</section>', H.index('<section id="acc-plus"'))]
    assert '€' not in bloc


def test_concours_aux_dates_du_reglement():
    C = (R / 'workers' / 'algo' / 'concours.js').read_text(encoding='utf-8')
    assert "du: '2027-01-17', au: '2027-01-31'" in C and "auj < '2027-01-17'" in H and "auj <= '2027-01-31'" in H


def test_pied_rien_de_perdu_et_liens_legaux_visibles():
    p = H[H.index('<footer>'):H.index('</footer>')]
    avant, repli = p.split('<details class="pied-pages">')
    for k in ('lg_mentions', 'lg_confid', 'lg_resilier'):
        assert f'data-t="{k}"' in avant, k
    for k in ('cm_court', 'qs_court', 'nv_lien', 'lg_cgu', 'lg_cgv', 'lg_matchs', 'lg_joueurs', 'lg_tournois', 'lg_bilans', 'lg_saison',
              'lg_tt', 'lg_bad', 'lg_basket', 'lg_foot', 'lg_integrer'):
        assert f'data-t="{k}"' in repli, k


def test_nombre_de_matchs_pre_ecrit():
    r = {'global': {'n': 2594, 'pct': 68.7}, 'top_confiance': {'haut': {'pct': 80}}, 'depuis': '2026-10-21'}
    assert re.search(r'<span id="hp-n">Déjà 2.594 matchs de tennis vérifiés\.</span>', PR.pre_rendre(H, r))
