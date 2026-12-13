"""802 : la NBA dans la page basket (même forme que l'Europe), chargée depuis /nba.json quand elle est publiée."""
import pathlib

R = pathlib.Path(__file__).resolve().parents[1]
B = (R / 'algo/basket.html').read_text(encoding='utf-8')
W = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
P = (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')


def test_page_fusionne_la_nba():
    assert "const COMP = { E: 'EuroLeague', U: 'EuroCup', N: 'NBA' };" in B
    assert "fetch('/nba.json', {credentials: 'same-origin', cache: 'no-store'})" in B and 'function fusionNBA()' in B
    assert B.count('CHIPS_COMP()') == 3 and "['N', 'NBA']" in B
    assert "if (comp === 'N') return C || null;" in B                       # jamais les tables européennes pour la NBA
    assert 'function blocNBA(m, d)' in B and "if (m.comp === 'N') return blocNBA(m, d);" in B
    assert 'function bilanNBA()' in B and "${vueBilan()}${bilanNBA()}" in B and "${bloc(E.cl)}" in B   # 813 : onglets
    assert "tx('🧪 en rodage', '🧪 learning')" in B and B.count('class="rodage"') >= 3
    assert "const dispo = (comp, k) => !ABSENTES(comp).includes(k) && (!COMBO_PARTS[k] || comp === 'N');" in B   # 913
    assert "a = a.filter(x => x != null);" in B                              # stats absentes : pas de fausse moyenne


def test_worker_routes_nba():
    assert "'/nba.json': 'nba_plus.json'," in W   # 942 and "'/nba.json': 'nba_libre.json'," in W


def test_rien_de_publie_tant_que_lucas_ne_lance_pas():
    assert 'PUBLIER_NBA = True' in P and "LANCEMENT_NBA = '2026-12-09'" in P      # 807 : lancée


def test_pas_de_vocabulaire_interdit_dans_les_ajouts():
    corps = B[B.index('function blocNBA(m, d)'):B.index('function bonASavoir(m, d)')] + B[B.index('function bilanNBA()'):B.index('function vueBilan()')]
    import re
    for mot in (r'\bparis?\b(?! *\))', 'marché', 'odds', r'\bbets?\b'):
        assert not re.search(mot, corps.replace('heure de Paris', ''), re.I), mot


def test_entete_classements_813():
    # 813 (Lucas : « une entête pour trouver plus facilement les choses ») : onglets fixés en haut de la page Classement
    assert 'class="ong-cl" role="tablist"' in B and 'data-cl="${c}"' in B and '.ong-cl{position:sticky;top:0' in B
    assert "if (b.dataset.cl) { E.cl = b.dataset.cl; rend(); window.scrollTo(0, 0); return; }" in B
    assert "v === 'classement' ? vueClassement() :" in B
    assert "tx('Classements et bilan', 'Standings and record')" in B and "tx(' · conférence ', ' · ')" in B
