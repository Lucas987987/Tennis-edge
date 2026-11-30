"""595 : carte « bilan de la semaine » pour X — semaine écoulée (lundi → dimanche, Paris), seuil de 100 matchs, post
≤ 280 caractères, jamais de cote ni le mot « marché », envoyée au Telegram privé sans recopier la réponse."""
import datetime as dt
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import carte_bilan_x as C  # noqa: E402


def match(i, jour, p=0.8, gagne=True, circuit='CH'):
    return {'uid': f'{jour}_a{i}_b{i}', 'debut': f'{jour}T12:00', 'home': f'Alpha {i}', 'away': f'Beta {i}',
            'circuit': circuit, 'reel': {'gagnant': 'home' if gagne else 'away', 'interrompu': None},
            'premier': {'stats': {'p_home': p, 'vainqueur_juste': (p > 0.5) == gagne}}}


def resultats(n_semaine):
    m = [match(i, '2026-11-10', 0.6 + (i % 4) / 10, i % 3 != 0) for i in range(200)]
    m += [match(1000 + i, '2026-11-25', 0.55 + (i % 5) / 10, i % 4 != 0) for i in range(n_semaine)]
    m += [match(5000 + i, '2026-11-30', 0.9, False) for i in range(50)]      # semaine en cours : ignorée
    return {'matchs': m}


def test_semaine_ecoulee():
    lundi = dt.datetime(2026, 11, 30, 9, tzinfo=C.PARIS)
    assert C.semaine_ecoulee(lundi) == ('2026-11-23', '2026-11-29')
    dimanche = dt.datetime(2026, 12, 6, 23, tzinfo=C.PARIS)
    assert C.semaine_ecoulee(dimanche) == ('2026-11-23', '2026-11-29')


def test_semaine_affichee_et_post():
    c = C.chiffres(resultats(120), '2026-11-23', '2026-11-29', R)
    s = c['semaine']
    assert s['n'] == 120 and s['circuits'] == 'Challenger' and s['top']['n'] == 36
    assert c['cumul']['n'] == 320                                     # la semaine en cours n'entre pas
    t = C.texte_post(c)
    assert 'Bilan de la semaine (23–29 nov.)' in t and 'sur 120 matchs Challenger' in t
    assert 'https://gamesetalgo.com/bilans' in t and C.longueur_x(t) <= 280
    bas = t.lower()
    for mot in ('cote', 'marché', 'pari', 'mise', 'pinnacle', 'value'):
        assert mot not in bas


def test_petite_semaine_cumul_seul():
    c = C.chiffres(resultats(40), '2026-11-23', '2026-11-29', R)
    assert c['semaine'] is None
    t = C.texte_post(c)
    assert "Le bilan de l'algo depuis le 21 octobre" in t and 'sur 240 matchs' in t and C.longueur_x(t) <= 280


def test_dates_et_nombres():
    assert C.periode('2026-11-30', '2026-12-06') == 'Du 30 novembre au 6 décembre'
    assert C.periode_courte('2026-11-30', '2026-12-06') == '30 nov. – 6 déc.'
    assert C.date_longue('2026-11-01') == '1er novembre' and C.milliers(1933) == '1 933' and C.pc(67.04, 1) == '67,0 %'
    assert C.circuits_texte({'ATP': 1, 'WTA': 1, 'CH': 1}) == 'ATP, WTA et Challenger'


def test_workflow_prive_et_discret():
    s = open(os.path.join(R, '.github', 'workflows', 'carte_bilan_x.yml'), encoding='utf-8').read()
    assert "cron: '17 7 * * 1'" in s and 'TELEGRAM_CHAT_ID' in s and s.count('-o /dev/null') == 2
    assert 'git push' not in s and 'upload-artifact' not in s and 'cat bilan_x' not in s
