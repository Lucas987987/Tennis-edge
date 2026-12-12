"""895 (12/12/2026, Lucas : « rapport des blessures 23 h 30 mais le match à 23 h ») : un match qui commence avant
18 h 30 à New York n'avait jamais de rapport de 17 h avant son début, donc jamais d'absents dans son %. Pour lui, le
dernier rapport paru compte s'il est paru dans les 90 minutes avant le début. Les matchs du soir : inchangés (17 h)."""
import datetime as dt
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import fantome_nba as F  # noqa: E402

UTC = dt.timezone.utc


def _m(debut_utc, heure_ny):
    return {'date': debut_utc, 'jour': '2026-12-12', 'heure_ny': heure_ny, 'dom': 'MEM', 'ext': 'MIL'}


def _r(h):
    return {'heure': h, 'nom': f'r{h}', 'lignes': [['2026-12-12', 'MEM', 'X', 'Out', '']], 'non_transmis': []}


def test_seuil():
    assert F.seuil_rapport(_m('2026-12-12T22:00:00Z', 17 * 60)) == 15 * 60 + 30         # 17 h à New York
    assert F.seuil_rapport(_m('2026-12-13T00:30:00Z', 19 * 60 + 30)) == 17 * 60           # soir : inchangé
    assert F.seuil_rapport({'date': 'x'}) is None


def test_match_tot():
    m = _m('2026-12-12T22:00:00Z', 17 * 60)                       # 23 h à Paris
    avant = dt.datetime(2026, 12, 12, 21, 50, tzinfo=UTC)          # 16 h 50 à New York
    # sans « tot » : comme avant, aucun rapport de 17 h → rien
    assert F.rapport_utilisable({'2026-12-12': _r(17 * 60 + 30)}, m, avant) is None
    assert F.rapport_utilisable({}, m, avant, tot={'2026-12-12': _r(16 * 60 + 30)})['nom'] == 'r990'
    assert F.rapport_utilisable({}, m, avant, tot={'2026-12-12': _r(15 * 60)}) is None            # trop tôt (> 90 min avant)
    assert F.rapport_utilisable({}, m, avant, tot={'2026-12-12': _r(17 * 60)}) is None            # au début ou après
    assert F.rapport_utilisable({}, m, dt.datetime(2026, 12, 12, 21, 20, tzinfo=UTC), tot={'2026-12-12': _r(16 * 60 + 30)}) is None   # pas encore paru


def test_soir_inchange():
    m = _m('2026-12-13T00:30:00Z', 19 * 60 + 30)
    t = dt.datetime(2026, 12, 13, 0, 0, tzinfo=UTC)
    assert F.rapport_utilisable({'2026-12-12': _r(17 * 60 + 30)}, m, t, tot={'2026-12-12': _r(18 * 60)})['nom'] == 'r1050'
    assert F.rapport_utilisable({}, m, t, tot={'2026-12-12': _r(18 * 60)}) is None


def test_texte_appli():
    h = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
    assert 'vers 23 h 30' not in h and 'dès sa sortie, avant le match' in h
