"""546 : « Suivre ce joueur » sur les pages joueurs (tennis, tennis de table, badminton) — sans compte, l'inscription
retient le joueur et le met en favori dès que le compte existe. Le texte dit ce qui est gratuit et ce qui est Plus."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as PS  # noqa: E402

lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_bouton_sur_les_trois_sports():
    t = lire('scripts/pages_seo.py')
    assert '{bloc_suivre(nom, L)}' in t
    for p, cle in (('tennis_de_table/pages_tt.py', 'data-cle="tt:'), ('badminton/pages_badminton.py', 'data-cle="bad:')):
        s = lire(p)
        assert cle in s and '{FAV_JOUEUR}' in s
        assert "'suivre='+encodeURIComponent(k)" in s
    assert "'suivre='+encodeURIComponent(k)" in PS.FAV_JOUEUR and 'b.hidden=false' in PS.FAV_JOUEUR
    h = PS.bloc_suivre('Jannik Sinner', 'fr')
    assert 'data-cle="Jannik Sinner"' in h and 'Avec Plus : une notification' in h and 'Compte gratuit' in h


def test_texte_honnete_gratuit_et_plus():
    # les notifications des favoris sont réservées à Plus : jamais promises avec le compte gratuit seul
    for L in ('fr', 'en'):
        assert ('Plus' in PS.SUIVRE_TXT[L]) and ('Plus' in PS.GC_T[L]['suivre'])
    i = lire('algo/index.html')
    assert 'Avec Plus, une notification à chacun de ses matchs.' in i


def test_inscription_retient_le_joueur():
    i = lire('algo/index.html')
    assert 'function traiterSuivre(){' in i and "const CLE_SUIVRE = 'gsa_suivre';" in i
    assert "else if (traiterSuivre()) {" in i and "Date.now() - x.t < 7 * 864e5" in i
    assert "/^tt:/.test(cle) ? '/tennis-de-table' : /^bad:/.test(cle) ? '/badminton'" in i
    assert "'suivre', 'suivre_ok', 'recherche'" in lire('workers/algo/ventes.js')   # 549 : + recherche
