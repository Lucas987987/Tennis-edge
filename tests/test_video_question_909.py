"""909 (12/12/2026, Lucas : « des vidéos tous les jours avec une question et une réponse ») — règle :
scripts/video_question.py. Un thème par jour de la semaine, avec repli ; seulement des données publiques ou offertes ;
la légende (YouTube, Instagram) sans mot de pari ni de prix ; une seule fois par jour."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'scripts'))
import post_x_tennis as P  # noqa: E402
import video_question as V  # noqa: E402

UTC = dt.timezone.utc
SITE = {'bilan_resume': {'depuis': '2026-10-21', 'global': {'n': 2402, 'pct': 68.5}, 'top_confiance': {'haut': {'n': 700, 'pct': 84.9}}},
        'bilan_calibration': [{'de': .7, 'a': .8, 'n': 447, 'prevu': 74.5, 'reel': 76.3}],
        'match_du_jour': {'uid': 'm1'},
        'matchs': [{'uid': 'm1', 'home': 'Jannik Sinner', 'away': 'Holger Rune', 'p_home': .72, 'circuit': 'ATP', 'tournoi': 'Brisbane',
                    'debut_utc': '2027-01-02T09:00:00+00:00', 'scores_probables': [['6-4 6-3', .12]]}]}


class CF:
    def __init__(self, off=None):
        self.o = {P.CLE_DECALAGE: json.dumps({'offert': off}).encode()} if off else {}

    def get(self, k):
        return self.o.get(k)

    def put(self, k, v):
        self.o[k] = v


def test_un_theme_par_jour_et_replis():
    lundi = dt.datetime(2026, 12, 28, 8, tzinfo=UTC)
    th = [V.choisir(lundi + dt.timedelta(days=d), SITE, CF(), None)['theme'] for d in range(7)]
    assert th == ['resultats', 'fonctionnement', 'fonctionnement', 'forces', 'forces', 'match_du_jour', 'calibration']
    q = V.choisir(dt.datetime(2027, 1, 2, 8, tzinfo=UTC), SITE, CF(), None)
    assert q['question'] == 'Qui gagne Sinner – Rune ?' and q['reponse'] == 'Sinner 72 %' and 'Score le plus probable : 6-4 6-3.' in q['lignes']
    assert V.choisir(dt.datetime(2027, 1, 2, 10, tzinfo=UTC), SITE, CF(), None)['theme'] == 'calibration'   # match commencé
    assert V.choisir(lundi, {}, None, None)['theme'] == 'fonctionnement'                                    # rien : la banque
    mar, mer = (V.choisir(lundi + dt.timedelta(days=d), {}, None, None)['question'] for d in (1, 2))
    assert mar != mer                                                                                         # jamais deux fois de suite


def test_decalage_et_basket():
    off = {'debut': '2026-12-30T12:00Z', 'tournoi': 'Brisbane', 'circuit': 'ATP', 'joueur': 'Jannik Sinner', 'adv': 'Holger Rune',
           'type': 'tr', 'q': '1,25–1,50', 'n': 114, 'v': 98, 'reel': 86.0, 'ann': 74.0, 'pts': 12.0, 'sens': '+'}
    assert V.choisir(dt.datetime(2026, 12, 30, 10, tzinfo=UTC), {}, CF(off), None)['theme'] != 'decalage'   # 982 : coupé
    import post_x_tennis as PX
    PX.DECALAGE_X = True
    try:
        q = V.choisir(dt.datetime(2026, 12, 30, 10, tzinfo=UTC), {}, CF(off), None)
    finally:
        PX.DECALAGE_X = False
    assert q['theme'] == 'decalage' and q['question'] == 'Jannik Sinner, coté entre 1,25 et 1,50 : il gagne combien de fois ?'
    assert q['reponse'] == '86 %' and 'cot' not in V.legende(q) and 'cot' not in V.titre_youtube(q) and 'coté entre' in V.texte_x(q)
    b = {'matchs': [{'id': 1, 'offert': True, 'statut': 'a_venir', 'p_dom': 61.0, 'debut': '2026-12-31T19:00:00Z', 'comp': 'E',
                     'dom': {'nom': 'REAL MADRID'}, 'ext': {'nom': 'PANATHINAIKOS'}, 'score_dom': 84, 'score_ext': 79}]}
    q = V.choisir(dt.datetime(2026, 12, 31, 8, tzinfo=UTC), {}, CF(), b)
    assert q['theme'] == 'basket' and q['reponse'] == 'Real Madrid 61 %' and 'Score attendu : 84-79.' in q['lignes']


def test_textes():
    for q in [V.banque('fonctionnement', dt.date(2026, 12, 1) + dt.timedelta(days=i)) for i in range(7)] + \
             [V.banque('forces', dt.date(2026, 12, 1) + dt.timedelta(days=i)) for i in range(7)]:
        q['etiquette'] = 'x'
        lg = V.legende(q)
        assert lg and 'source=youtube' in lg and V.titre_youtube(q).endswith('#Shorts') and len(V.titre_youtube(q)) <= 100
        post, _, rep = V.texte_x(q).partition('↪️')
        assert 'http' not in post and 'source=x' in rep
    assert V.avec_source('https://gamesetalgo.com/#decalages', 'x') == 'https://gamesetalgo.com/?source=x#decalages'


def test_page_et_branchements():
    h = V.page({'etiquette': 'Les résultats', 'question': 'Q <b>?', 'reponse': '68 %', 'lignes': ['a', 'b']}, str(R))
    assert 'Q &lt;b&gt;?' in h and 'id="l1"' in h and 'UNE QUESTION<b>PAR JOUR</b>' in h
    w = (R / '.github/workflows/video_question.yml').read_text(encoding='utf-8')
    assert w.splitlines()[0] == 'name: Vidéo - question du jour (paquet 909)' and '/scripts/video_question.py' in w and '/algo/polices/' in w
    k = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
    assert 'videoQuestion(env).catch(() => null)]));' in k
    i = (R / 'scripts/publier_instagram.py').read_text(encoding='utf-8')
    assert "'question': legende_question" in i
