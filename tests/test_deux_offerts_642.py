"""642 : deux matchs offerts par jour — le match du jour et un second match, même règle neutre (somme des Elo),
l'autre grand circuit d'abord ; jamais la confiance de l'algo. Visibles en entier dans la version libre."""
import datetime as dt
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
sys.path.insert(0, os.path.join(R, 'scripts'))
sys.path.insert(0, os.path.join(R, 'tests'))
import vitrine as V  # noqa: E402
import site_leger as SL  # noqa: E402
import controle_fuites as CF  # noqa: E402
from test_vitrine import match, ETAT, MAINTENANT  # noqa: E402

ETAT2 = {'joueurs': {**ETAT['joueurs'], 'g': {'elo': 1900}, 'h': {'elo': 1900}, 'i': {'elo': 2500}, 'j': {'elo': 2500}}}


def test_autre_circuit_dabord_jamais_la_confiance():
    L = [match('gros_atp', '2026-10-24T13:00', 'ATP', .52, ['e', 'f']),     # match du jour (4600)
         match('atp2', '2026-10-24T14:00', 'ATP', .55, ['a', 'b']),        # 4000, même circuit
         match('wta_sur', '2026-10-24T15:00', 'WTA', .97, ['c', 'd']),     # algo très sûr, petite affiche (3000)
         match('wta', '2026-10-24T16:00', 'WTA', .51, ['g', 'h']),         # 3800 : la plus belle affiche WTA
         match('ch', '2026-10-24T12:00', 'CH', .5, ['i', 'j'])]            # plus gros Elo, mais Challenger
    mdj = V.choisir_match_du_jour(L, ETAT2, MAINTENANT)
    assert mdj['uid'] == 'gros_atp'
    o = V.choisir_match_offert(L, ETAT2, MAINTENANT, mdj)
    assert o['uid'] == 'wta' and o['jour'] == mdj['jour']
    assert V.choisir_match_offert(L, ETAT2, MAINTENANT, mdj, exclus=['wta'])['uid'] == 'wta_sur'   # déjà au défi : écarté
    sans_wta = [m for m in L if m['circuit'] != 'WTA']
    assert V.choisir_match_offert(sans_wta, ETAT2, MAINTENANT, mdj)['uid'] == 'atp2'               # pas de WTA : ATP
    assert V.choisir_match_offert([L[0], L[4]], ETAT2, MAINTENANT, mdj)['uid'] == 'ch'             # puis Challenger
    assert V.choisir_match_offert([L[0]], ETAT2, MAINTENANT, mdj) is None
    assert V.choisir_match_offert(L, ETAT2, MAINTENANT, None) is None


def test_garde_toute_la_journee():
    L = [match('gros_atp', '2026-10-24T13:00', 'ATP', .52, ['e', 'f']), match('wta', '2026-10-24T16:00', 'WTA', .51, ['g', 'h']),
         match('wta_b', '2026-10-24T17:00', 'WTA', .51, ['c', 'd'])]
    mdj = {'jour': '2026-10-24', 'uid': 'gros_atp'}
    assert V.choisir_match_offert(L, ETAT2, MAINTENANT, mdj, {'jour': '2026-10-24', 'uid': 'wta_b'})['uid'] == 'wta_b'
    assert V.choisir_match_offert(L, ETAT2, MAINTENANT, mdj, {'jour': '2026-10-23', 'uid': 'wta_b'})['uid'] == 'wta'
    assert V.choisir_match_offert(L, ETAT2, MAINTENANT, mdj, {'jour': '2026-10-24', 'uid': 'gros_atp'})['uid'] == 'wta'


def test_defi_sans_les_deux_offerts():
    L = [match(f'm{i}', '2026-10-24T13:00', 'ATP', .6, ['a', 'b']) for i in range(8)]
    d = V.choisir_defi(L, ETAT2, MAINTENANT, {'uid': 'm0'}, None, {}, offert2={'uid': 'm1'})
    pris = {x['uid'] for x in d['matchs']}
    assert 'm0' not in pris and 'm1' not in pris and len(pris) == 5


def test_version_libre_et_fuites(tmp_path):
    site = {'match_du_jour': {'uid': 'u1'}, 'match_offert': {'uid': 'u2'},
            'matchs': [{'uid': u, 'debut': '2099-01-01T10:00', 'home': 'A', 'away': 'B', 'p_home': .6, 'sets': {}} for u in ('u1', 'u2', 'u3')]}
    lib = SL.libre(site, dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc))
    par = {m['uid']: m for m in lib['matchs']}
    assert not par['u1'].get('verrou') and not par['u2'].get('verrou') and par['u3']['verrou'] and 'p_home' not in par['u3'] and 'sets' not in par['u3']   # 697 : le % avec un compte seulement
    assert lib['match_offert'] == {'uid': 'u2'}
    (tmp_path / 'algo').mkdir()
    (tmp_path / 'algo' / 'donnees.json').write_text(json.dumps(site), encoding='utf-8')
    assert CF.matchs_a_venir(str(tmp_path), '2026-01-01T00:00') == {'u3'}


def test_textes_deux_offerts():
    i = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    assert "Deux matchs restent offerts à tous, chaque jour." in i and 'Two matches stay free for everyone, every day.' in i
    assert 'le match du jour est offert' not in i.lower()
    assert 'id="mdj-offert"' in i and 'function rendOffert()' in i and "D.match_offert" in i
    assert "mdj_offert:'🎁 Also free today'" in i
