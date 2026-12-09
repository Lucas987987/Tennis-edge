"""779 : 💬 Demander sur chaque match de tennis à venir (comme le basket) ; la question rapide choisie reste entourée."""
import pathlib

R = pathlib.Path(__file__).resolve().parents[1]
I = (R / 'algo/index.html').read_text(encoding='utf-8')
B = (R / 'algo/basket.html').read_text(encoding='utf-8')


def test_tennis_bouton_demander():
    assert "const qaL = m.simulation && p != null && utc(m.debut).getTime() > Date.now();" in I
    assert 'class="qa-l" data-qa="${esc(m.uid)}"' in I and "button[data-qa]" in I
    assert "if (ouvrirMatch(q.dataset.qa, false)) allerQa();" in I
    assert '.list li.avec-qa .match-open{padding-bottom:46px}' in I


def test_puces_choisies():
    assert "c.classList.toggle('on', c === b); c.setAttribute('aria-pressed', String(c === b));" in I and '.panel.qa .qa-s.on{' in I
    assert "class=\"puce${E.ds === k2 && E.dn === n ? ' choisie' : ''}\"" in B and '.puce.choisie{' in B


def test_video_basket_781():
    assert "const VIDEO_BASKET = { fr: 'LUe0tKOG7l8', en: 'uPZxRGn71lI' };" in B
    assert 'https://www.youtube-nocookie.com/embed/${id}' in B and "${carteTuto()}" in B
    assert "querySelector('input:focus,select:focus,.tuto-cadre')" in B          # le direct ne relance pas la vidéo
    w = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
    assert 'https://www.youtube-nocookie.com' in w                                # le lecteur est permis par la page


def test_video_basket_complete_820():
    assert "const VIDEO_BASKET_COMPLET = { fr: 'gUPT2hh45xI', en: '3csB0I7qAig' };" in B
    assert 'data-tuto="complet"' in B and 'data-tuto="court"' in B and '.tuto-court{' in B
    assert "TUTO_OUVERT = b.dataset.tuto === 'court' ? 'court' : 'complet'" in B
