"""917 : statistiques de match annoncées v2 (simulateur/etude_stats_match_v2.py) — règle écrite avant, verdict à la
lettre, rien d'autre que ce qui est retenu ne change sur le site, forme lue strictement avant le jour du match."""
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'simulateur'))
import etude_stats_match_v2 as T2  # noqa: E402
import vitrine as VI  # noqa: E402

J = json.loads((R / 'simulateur' / 'etude_stats_match_v2.json').read_text(encoding='utf-8'))


def test_regle_et_verdicts():
    assert J['paquet'] == 917 and J['regle'].startswith('RÈGLE') and 'AVANT tout calcul' in J['regle']
    assert J['coupure'] == '2026-11-21' and J['fin'] == '2026-12-12'
    for c, S in J['circuits'].items():
        for k, b in S.items():
            if 'juge' not in b:
                assert b['retenu'] is False
                continue
            j = b['juge']
            attendu = b['cas_juges'] >= 1000 and j['gain_pct'] >= 1.0 and j['z'] > 3.0 and b['fourchette_jugee']['bonne_80']
            assert b['retenu'] == attendu, (c, k)
            assert b['jugeable'] == (b['cas_juges'] >= 1000)
    assert not J['circuits']['ATP']['aces']['jugeable'] and not J['circuits']['WTA']['aces']['jugeable']


def test_aucun_nom_dans_le_rapport():
    t = json.dumps(J, ensure_ascii=False)
    for mot in ('home', 'away', 'uid', 'Pinnacle', 'marché'):
        assert mot not in t


def test_forme_strictement_avant():
    H = {'jean dupont': [('2026-11-01', {'aces': 4}, {'aces': 1}), ('2026-11-05', {'aces': 10}, {'aces': 3}),
                         ('2026-11-09', {'aces': 99}, {'aces': 99})]}
    assert T2.forme(H, 'Jean Dupont (1999)', '2026-11-09', 'aces') == (7.0, 2)
    assert T2.forme(H, 'Jean Dupont', '2026-11-09', 'aces', subie=True) == (2.0, 2)
    assert T2.forme(H, 'Inconnu', '2026-11-09', 'aces') == (None, 0)
    assert T2.ramene(None, 0, 5.0) == 5.0 and abs(T2.ramene(8.0, 3, 5.0) - 6.5) < 1e-12


def test_site_ne_change_que_ce_qui_est_retenu():
    regles = VI.lire_stats_v2(str(R))
    retenus = {(c, k) for c, S in J['circuits'].items() for k, b in S.items() if b.get('retenu')}
    assert {(c, k) for c, S in regles.items() for k in S} == retenus
    fp = [{'aces': 5.0, 'breaks': 2.0}, {'aces': 3.0, 'breaks': 1.0}]
    fq = [{'aces': [2.0, 9.0], 'breaks': [0.0, 4.0]}, {'aces': [1.0, 6.0], 'breaks': [0.0, 3.0]}]
    m = {'debut': '2026-12-20T10:00:00+00:00', 'home': 'Jean Dupont', 'away': 'Paul Martin', 'en_salle': False, 'meilleur_des': 3}
    H = {'jean dupont': [('2026-12-01', {'aces': 12}, {'aces': 2})] * 10, 'paul martin': [('2026-12-01', {'aces': 1}, {'aces': 9})] * 10}
    assert VI.v2_feuille('CH', m, fp, fq, regles={}, hist=H) == (fp, fq)            # rien de retenu : inchangé
    assert VI.v2_feuille('CH', m, fp, fq, regles=regles, hist=None) == (fp, fq)     # sans historique : inchangé
    if ('CH', 'aces') in retenus:
        fp2, fq2 = VI.v2_feuille('CH', m, fp, fq, regles=regles, hist=H)
        assert fp2[0]['breaks'] == 2.0 and fq2[0]['breaks'] == [0.0, 4.0]          # statistique non retenue : inchangée
        assert fp2[0]['aces'] != 5.0 and fq2[0]['aces'][0] <= fp2[0]['aces'] <= fq2[0]['aces'][1]
        assert fq2[0]['aces'] == [float(int(v)) for v in fq2[0]['aces']]            # un compte : fourchette en entiers
        assert fp2[0]['aces'] > fp2[1]['aces']                                    # grosse forme au service contre petite
        assert VI.v2_feuille('ATP', m, fp, fq, regles=regles, hist=H) == (fp, fq)   # autre circuit : inchangé


def test_branchement_vitrine():
    src = (R / 'simulateur' / 'vitrine.py').read_text(encoding='utf-8')
    assert "fpr, fqr = recaler_feuille(m.get('circuit'), fp0, fq0)" in src and "fpv, fqv = v2_feuille(m.get('circuit'), m, fpr, fqr)" in src
    assert "**({'feuille_prevue_avant_v2': fpr} if fpv is not fpr else {})" in src
    am = (R / 'simulateur' / 'apres_match.py').read_text(encoding='utf-8')
    assert "{'feuille_avant_v2': ligne['feuille_prevue_avant_v2']}" in am                 # pas de boucle pour une étude future
    et = (R / 'simulateur' / 'etude_stats_match_v2.py').read_text(encoding='utf-8')
    assert "d.get('feuille_avant_v2') or d.get('feuille')" in et
    assert not [l for l in et.split(chr(10)) if l.startswith('import numpy')]                 # le site n'a pas besoin de numpy
    assert "'stats_plus': stats_plus(v, fpv)," in src and "'feuille_prevue': fpv," in src and "'feuille_fourchette': fqv," in src
    w = (R / '.github' / 'workflows' / 'pronostics_quotidien.yml').read_text(encoding='utf-8')
    assert '/feuilles/' in w and '/historique/' in w and '/simulateur/' in w


def test_feuille_du_match_ecartee():
    """Relecture 917 : la feuille du match lui-même, datée de la veille (commencé la veille, figé le jour même), n'entre
    pas dans la forme ; une autre feuille de la veille, contre un autre adversaire, y entre."""
    H = {'jean dupont': [('2026-11-24', {'aces': 20}, {'aces': 0}, 'paul martin'), ('2026-11-24', {'aces': 6}, {'aces': 2}, 'luc petit')]}
    assert T2.forme(H, 'Jean Dupont', '2026-11-25', 'aces', adversaire='Paul Martin') == (6.0, 1)
    assert T2.forme(H, 'Jean Dupont', '2026-11-25', 'aces') == (13.0, 2)
