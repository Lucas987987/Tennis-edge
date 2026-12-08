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
