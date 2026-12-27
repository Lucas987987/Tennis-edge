"""897 (12/12/2026, Lucas : « fais A et B ») :
A. Chaque brouillon X (tennis et basket) arrive en deux parties : le POST sans aucun lien, terminé par une question
   s'il reste la place (≤ 280), puis la RÉPONSE à mettre dessous, avec le lien et sa phrase d'annonce.
B. Sous la vidéo du matin prête pour X (tennis : courte FR ; basket : match FR), le texte du post (sans lien, avec une
   question) et la réponse avec le lien (?source=x), à copier d'un appui (<code>)."""
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
for d in ('scripts', 'basket'):
    sys.path.insert(0, str(R / d))
import post_offerts as B  # noqa: E402
import post_x_tennis as T  # noqa: E402
import textes_x_video as V  # noqa: E402

URL = re.compile(r'https?://')


def test_scinder():
    for M in (T, B):
        post, rep = M.scinder_x("🎾 Match offert\n\nA – B\n\nL'algo a simulé ce match. L'analyse complète est gratuite :\nhttps://gamesetalgo.com/match/a-b", 'Et toi ?')
        assert not URL.search(post) and post.endswith("L'algo a simulé ce match.\n\nEt toi ?")
        assert rep == "L'analyse complète est gratuite : https://gamesetalgo.com/match/a-b"
        post, rep = M.scinder_x('Chiffre.\n24 derniers mois. Toutes les curiosités : https://gamesetalgo.com/x')
        assert post == 'Chiffre.\n24 derniers mois.' and rep == 'Toutes les curiosités : https://gamesetalgo.com/x'
        post, rep = M.scinder_x('Bilan\n\nChaque pronostic reste en ligne :\nhttps://gamesetalgo.com/bilans', 'Q ?')
        assert post == 'Bilan\n\nQ ?' and rep.startswith('Chaque pronostic reste en ligne : https://')
        assert M.scinder_x('Sans lien ?', 'Q ?') == ('Sans lien ?', '')                       # finit déjà par une question
        long_ = 'x' * 270 + '\nhttps://gamesetalgo.com'
        assert M.scinder_x(long_, 'Une question en trop ?')[0] == 'x' * 270                  # pas la place : pas de question


def test_brouillon_et_branchement():
    b = T.brouillon_x('Bilan\n\nhttps://gamesetalgo.com/bilans', 'Q ?')
    haut, bas = b.split('↪️')
    assert not URL.search(haut) and URL.search(bas)
    s = (R / 'scripts' / 'post_x_tennis.py').read_text(encoding='utf-8')
    assert 'brouillon_x(p, QUESTIONS_X.get(k)) for k, p in neufs' in s
    s = (R / 'basket' / 'post_offerts.py').read_text(encoding='utf-8')
    assert "corps_ = brouillon_x(textes[k], q) if k in QUESTIONS_X else textes[k]" in s and "'telegram'" not in str(B.QUESTIONS_X)


def test_passage_tennis_sans_lien_dans_les_posts(monkeypatch):
    monkeypatch.setattr(T, 'lire_json_url', lambda *_a, **_k: {})        # pas de réseau : les données du dépôt
    envois = []
    T.passage(str(R), None, envoyer=lambda t: envois.append(t) or True, journal=lambda *_: None)
    verifier_sans_lien(envois)


def verifier_sans_lien(envois):
    for e in envois:
        blocs = e.split('— — —')
        if e.startswith('🧵 Fil X de la semaine'):            # 1131 : fil du dimanche (698), son DERNIER tweet, déjà une réponse, porte le lien
            assert URL.search(blocs[-1])
            blocs = blocs[:-1]
        for bloc in blocs:
            assert not URL.search(bloc.split('↪️')[0]), bloc


def test_fil_du_dimanche(monkeypatch):
    # 1131 : le test ci-dessus ne cassait que le dimanche, quand le bilan du site était là ; ici, ce cas à coup sûr
    import datetime as dt
    import fils_x
    fil = ('Titre', ['Un.', 'Deux.', 'Trois :\nhttps://gamesetalgo.com/bilans'])
    monkeypatch.setattr(T, 'lire_json_url', lambda *_a, **_k: {})
    monkeypatch.setattr(fils_x, 'fil_de_la_semaine', lambda *_: fil)
    envois = []
    T.passage(str(R), None, maintenant=dt.datetime(2026, 12, 27, 9, tzinfo=dt.timezone.utc),
              envoyer=lambda t: envois.append(t) or True, journal=lambda *_: None)
    assert envois and envois[0].startswith('🧵 Fil X de la semaine')
    verifier_sans_lien(envois)


def test_textes_video():
    p, r = V.textes_tennis('A – B', "Open d'Australie", 'atp-2027-a-b')
    assert not URL.search(p) and p.endswith('?') and len(p) <= 280
    assert r.endswith('/match/atp-2027-a-b?source=x')
    p, r = V.textes_basket('E2026_142', 'Real Madrid – Olympiacos', 'EuroLeague')
    assert not URL.search(p) and r.endswith('/basket/match/e2026-142?source=x')
    assert V.textes_basket('N_401', 'A – B', 'NBA')[1].endswith('/basket?comp=N&source=x')
    m = V.message('Qui ?', 'lien : https://gamesetalgo.com')
    assert m.count('<code>') == 2
    for p_ in V.textes_tennis('A', '', '')[0], V.textes_basket('', 'A', '')[0]:
        assert not re.search(r'(?i)\b(cotes?|pari|parier|mise|value)\b', p_)


def test_workflows():
    w = (R / '.github' / 'workflows' / 'video_simulation.yml').read_text(encoding='utf-8')
    assert '/scripts/textes_x_video.py' in w and 'python scripts/textes_x_video.py tennis "${TITRE}" "${TOURNOI}" "${UID}"' in w
    w = (R / '.github' / 'workflows' / 'basket_video.yml').read_text(encoding='utf-8')
    assert '/scripts/textes_x_video.py' in w and 'python scripts/textes_x_video.py basket "${ID}" "${TITRE}" "${COMP}"' in w
