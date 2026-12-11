"""877 (11/12/2026, Lucas : « oui fais-le, et laisse aussi dans la fiche du joueur ») : le bilan des deux joueurs face à
leurs cotes dans la fiche du match de l'appli (accès Plus, /bc/<lettre>.json) ; la fiche du joueur le garde (875)."""
import json
import pathlib
import re

R = pathlib.Path(__file__).resolve().parents[1]
I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')


def test_fiche_du_match():
    for x in ('function remplirBC()', 'function bcJoueur(', 'const cleBC =', "fetch('/bc/' + l + '.json', {credentials: 'same-origin', cache: 'no-store'})",
              "r.status === 403 ? 403", 'setTimeout(remplirBC, 0);', 'data-bc-h="1" data-bc-u="${esc(m.uid)}" hidden',
              "const niv = m.circuit === 'CH' ? 'C' : 'A'", '(b.surfaces || {})[sf]', "'Tranche par tranche'"):
        assert x in I.replace(", niv = m.circuit === 'CH' ? 'C' : 'A'", "\nconst niv = m.circuit === 'CH' ? 'C' : 'A'"), x


def test_mots_coupes_et_garde_fous():
    i = I.index('// 877 (Lucas'); j = I.index('function rendAvantMatch(m){')
    bloc = I[i:j]
    for mot in (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)pinnacle', r'(?i)\bvalue\b', r'(?i)march[ée]', r'(?i)\bparier\b'):
        assert not re.search(mot, bloc.split('\n', 4)[-1]), mot          # hors commentaire d'en-tête
    assert "'co' + 'te'" in bloc and 'pas un conseil' in bloc and 'peu de matchs' in bloc


def test_fiche_du_joueur_gardee():
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert '{bloc_cotes(PSA.cle(nom), L)}' in src and '{bloc_cotes(k, L)}' in src


def test_meme_cle_que_le_serveur():
    import sys
    sys.path.insert(0, str(R / 'scripts'))
    import profils_saison as PSA
    import bilan_cotes as BC
    for n in ('Alex de Minaur', 'Stan Wawrinka', 'Jan-Lennard Struff', 'Holger Rune'):
        k = PSA.cle(n)
        assert k == ' '.join(re.findall(r'[a-z]+', n.lower())) and BC.lettre(k) == k[0]


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '877']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value'):
        assert mot not in e[-1]['quoi'].lower()
