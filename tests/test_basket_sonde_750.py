"""750 : sonde des compositions (blessures EuroLeague, API officielle, BasketAPI)."""
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import sonde_compositions as S  # noqa: E402


def test_texte_et_statuts():
    h = '<html><script>x=1</script><h2>Partizan</h2><p>Carlik <b>Jones</b> is out with a knee injury.</p><p>Bob is questionable.</p></html>'
    T = S.texte_de_page(h)
    assert T == ['Partizan', 'Carlik Jones is out with a knee injury.', 'Bob is questionable.']
    assert S.statut_de(T[1]) == 'absent' and S.statut_de(T[2]) == 'incertain' and S.statut_de('Smith returned to action') == 'disponible'


def test_relier():
    J = {'PAR': {'JONES, CARLIK': 'P1', 'JONES, TYRIQUE': 'P2'}}
    r = S.relier('Carlik Jones is out', J)
    assert [x['id'] for x in r] == ['P1']


def test_budget_et_europeen():
    assert S.BUDGET_RAPID <= 20
    assert S.europeen({'tournament': {'name': 'Euroleague, Regular Season'}})
    assert not S.europeen({'tournament': {'name': 'ACB'}})
    w = (R / '.github/workflows/basket_sonde_compositions.yml').read_text(encoding='utf-8')
    assert 'secrets.RAPIDAPI_KEY' in w and 'contents: read' in w
