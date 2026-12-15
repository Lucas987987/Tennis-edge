"""615 : 3 jours d'accès Plus offerts — annoncés aux visiteurs sans compte (section Plus, bouton, message d'inscription),
message de bienvenue propre à l'essai ; durée réglée par la variable ESSAI_JOURS du worker (wrangler.toml)."""
import re
from pathlib import Path

R = Path(__file__).resolve().parents[1]
I = (R / 'algo/index.html').read_text(encoding='utf-8')
W = (R / 'workers/algo/wrangler.toml').read_text(encoding='utf-8')
C = (R / 'workers/algo/comptes.js').read_text(encoding='utf-8')
K = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')


def test_variable_et_cron():
    assert re.search(r'^ESSAI_JOURS = "3"', W, re.M)
    assert 'essaiFondateurs(env).catch(() => null)' in K and re.search(r"import \{[^}]*essaiFondateurs[^}]*\} from './comptes.js'", K)   # 620 : + finsOffert dans l'import
    assert "const essai = deja ? false : offrirEssai(u, joursEssai(env));" in C   # 624 : dans premiereConfirmation (e-mail ou Google) ; 1010 : un essai par appareil
    assert "if (nouveau) essai = await premiereConfirmation(" in C
    seg = C[C.index('export function mailEssai'):C.index('export const FIN_OFFERT_H')]   # 620 : le seul e-mail de l'essai
    for mot in ('cote', 'marché', 'Pinnacle', 'pari'):
        assert mot not in seg, mot


def test_site_annonce_l_essai():
    for cle in ('cp_essai_ok:', 'plus_essai:'):
        assert I.count(cle) == 2, cle                                    # FR + EN
    assert '3 jours d’accès Plus offerts' in I and '3 days of Plus access' in I
    assert 'id="plus-essai" data-t="plus_essai"' in I
    assert "pe.hidden = !!COMPTE" in I
    assert "(r.essai ? '?bienvenue=essai' : '?bienvenue=1')" in I and "bv === 'essai' ? 'cp_essai_ok'" in I
    assert "verrou_cta_compte:'Créer un compte · 3 jours offerts'" in I
