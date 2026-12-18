#!/usr/bin/env python3
"""
Health check du système Tennis Edge.
Vérifie l'état de chaque composant et envoie un récap Telegram.
- Fraîcheur des fichiers de données
- Intégrité du backtest (colonnes, lignes collées)
- Quota des clés API The Odds
- Statut des derniers workflows GitHub
"""
import urllib.request, urllib.parse, json, os, sys, datetime

# ── Config ───────────────────────────────────────────────
TELEGRAM_TOKEN = os.environ.get('TELEGRAM_TOKEN', '')
TELEGRAM_CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID', '')
GH_OWNER = os.environ.get('GH_OWNER', 'Lucas987987')
GH_REPO = os.environ.get('GH_REPO', 'Tennis-edge')
GH_TOKEN = os.environ.get('GH_TOKEN', '')  # optionnel (pour statut workflows)

now = datetime.datetime.utcnow()
alerts = []   # problèmes détectés
infos = []    # lignes d'info (toujours affichées)

def _esc(s):
    """Échappe les caractères spéciaux HTML pour parse_mode=HTML (évite Bad Request)."""
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def _morceaux_tg(t, n=4000):
    """23/11/2026 (paquet 375) : Telegram refuse au-delà de 4 096 caractères ; coupe entre deux lignes."""
    out, cur = [], None
    for ligne in str(t or '').split('\n'):
        while len(ligne) > n:
            if cur is not None:
                out.append(cur)
                cur = None
            out.append(ligne[:n])
            ligne = ligne[n:]
        cur = ligne if cur is None else (cur + '\n' + ligne if len(cur) + 1 + len(ligne) <= n else (out.append(cur) or ligne))
    if cur is not None and cur.strip():
        out.append(cur)
    return out or ['']


def send_telegram(msg):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram non configuré, message:\n", msg)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    for morceau in _morceaux_tg(msg):
        data = urllib.parse.urlencode({
            'chat_id': TELEGRAM_CHAT_ID,
            'text': morceau,
            'parse_mode': 'HTML',
        }).encode()
        try:
            urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=20)
        except Exception as e:
            print(f"Erreur envoi Telegram: {getattr(e, 'code', type(e).__name__)}")

# ── 1. Fraîcheur des fichiers ────────────────────────────
def file_age_hours(path):
    if not os.path.exists(path): return None
    mtime = datetime.datetime.utcfromtimestamp(os.path.getmtime(path))
    return (now - mtime).total_seconds() / 3600

# CORRIGÉ LE 04/09/2026 (audit) : `closing_lines.json` était surveillé par
# son MTIME. En CI, le mtime de tout fichier suivi par git est celui du
# CHECKOUT -- 18h43:52 pour les deux fichiers ci-dessous lors du run de
# 18h43, alors que la dernière capture réelle datait de 18h40:17. Cette
# section répondait donc ✅ quoi qu'il arrive, y compris si la capture
# s'était arrêtée une semaine plus tôt : le filet quotidien du projet ne
# retenait rien. Même diagnostic que pour pipeline_status le 04/09 au
# matin, d'où était née _age_interne_h().
# `closing_lines.json` passe donc sous surveillance par HORODATAGE INTERNE
# (capture_state.json['last_capture_at'], écrit par le run qui capture) et
# sort de FILES. `backtest_tennis.csv` y reste : il est chargé à la main,
# son mtime git est un signal acceptable faute de mieux, et son seuil de
# 48 h tolère le décalage.
FILES = {
    'backtest_tennis.csv': 48,    # bouge quand tu charges des matchs
}
# players_data.json / resultats.json retirés des alertes : branche Sackmann/modèle
# DÉPRIORITISÉE (Sackmann injoignable sur ce runner ; le modèle Elo n'a pas d'edge).
# Les surveiller générerait de fausses alertes permanentes.
for f, max_h in FILES.items():
    age = file_age_hours(f)
    if age is None:
        alerts.append(f"❌ {f} INTROUVABLE")
    elif age > max_h:
        alerts.append(f"⚠️ {f} pas mis à jour depuis {age:.0f}h (seuil {max_h}h)")
    else:
        infos.append(f"✅ {f} ({age:.0f}h)")

# ── 1a. Capture : fraîcheur RÉELLE + budget de requêtes ──────────────────
# AJOUTÉ LE 04/09/2026. Deux signaux que rien ne surveillait :
#   - la capture a-t-elle tourné récemment ? (seul last_capture_at le dit)
#   - combien de requêtes OddsPapi consommées aujourd'hui ?
# Coût : 0 requête API, tout est déjà écrit dans capture_state.json.
CAPTURE_MAX_H = float(os.environ.get('CAPTURE_MAX_H', '6'))

# RELEVÉ DE 938 À 1400 LE 05/09/2026, après la découpe de capture_closing.
#
# 938 était calibré sur une cadence de capture de 5-10 min. La découpe du
# workflow (la capture prend 1,9 s, le post-traitement est parti dans
# courbes_alertes.yml) a permis de passer le cron Cloudflare à 3 min :
# ~20 captures/heure au lieu de 6, soit une consommation attendue autour de
# 840 req/jour contre 250 auparavant.
#
# Laisser 938 aurait fait sonner cette alerte à ~90 % TOUS LES MATINS, pour
# une consommation parfaitement nominale. Une alarme qui se déclenche chaque
# jour sans qu'il y ait rien à faire cesse d'être lue — et le jour où la
# consommation dérive vraiment, personne ne la voit. C'est le même mode de
# panne que les `|| true` avalés, par excès de bruit plutôt que de silence.
#
# 1400 vient du quota réel : 50 000 requêtes/mois, soit 1 613/jour sur un
# mois de 31 jours. 1400 laisse ~13 % de marge pour les passes étendues et
# les pics de calendrier (Grand Chelem : plus de tournois actifs, donc plus
# de requêtes par passe). 1400 x 31 = 43 400, sous le quota.
#
# Si la cadence change encore, c'est CETTE valeur qu'il faut revoir — pas le
# seuil de 90 % plus bas, qui reste le bon avertissement.
# MODIFIÉ LE 15/10/2026 : ce compteur ne voit QUE capture_closing (il lit
# capture_state.json). Fetch CLV, courbes des books, résultats... n'y sont
# pas : le présenter comme « requêtes OddsPapi aujourd'hui » sur le quota
# entier faisait croire à 12 % de consommation quand le vrai rythme était
# de ~2 400/jour. Il devient « capture seule », avec un budget de capture.
# Le VRAI total vient du bloc « Quota RapidAPI » plus bas (en-têtes API).
BUDGET_REQ_JOUR = int(os.environ.get('BUDGET_REQ_JOUR', '700'))
try:
    _cs = json.load(open('capture_state.json', encoding='utf-8'))
    _lc = datetime.datetime.fromisoformat(str(_cs['last_capture_at']).replace('Z', ''))
    _age_cap = (now - _lc).total_seconds() / 3600
    if _age_cap > CAPTURE_MAX_H:
        alerts.append(f"❌ Aucune capture depuis {_age_cap:.1f}h "
                      f"(seuil {CAPTURE_MAX_H:.0f}h) — worker Cloudflare et "
                      f"cron */5 tous deux muets ?")
    else:
        infos.append(f"✅ dernière capture il y a {_age_cap:.1f}h")
    _req = _cs.get('requetes_cumul_jour')
    if isinstance(_req, int):
        _pct = 100.0 * _req / BUDGET_REQ_JOUR if BUDGET_REQ_JOUR else 0
        _ligne = (f"capture seule aujourd'hui : {_req}/{BUDGET_REQ_JOUR} req "
                  f"({_pct:.0f}%) — le total réel est dans « Quota RapidAPI »")
        # 90 % : il reste de quoi finir la journée, mais c'est le moment de
        # le savoir -- pas une fois le 429 tombé et les closings perdus.
        (alerts if _pct >= 90 else infos).append(
            ("❌ " if _pct >= 90 else "✅ ") + _ligne)
    _ppd = _cs.get('passages_par_declencheur')
    if isinstance(_ppd, dict) and _ppd:
        infos.append("ℹ️ passages : " +
                     ", ".join(f"{k}={v}" for k, v in sorted(_ppd.items())))
except (OSError, ValueError, KeyError, TypeError) as _e:
    alerts.append(f"❌ capture_state.json illisible ({_esc(_e)}) — "
                  f"fraîcheur de la capture NON vérifiée.")

# ── 1b. Quota RapidAPI RÉEL (ajouté le 15/10/2026) ───────────────────────
# Une requête légère (/sports) : RapidAPI renvoie dans ses en-têtes le quota
# du MOIS pour TOUS les usages (capture, CLV, courbes, résultats, sondes).
# Coût : 1 requête par health check. On compare au relevé précédent
# (api_quota_state.json, commité par ce workflow) pour obtenir la
# consommation réelle sur la période, et au rythme tenable jusqu'au
# renouvellement.
QUOTA_STATE = 'api_quota_state.json'
quota_lines = []
if os.environ.get('RAPIDAPI_KEY'):
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import oddspapi_v5 as _ov
        _ov.CONSOMMATEUR = 'sondes'      # 1072 : le relevé du matin compte au poste « sondes » du quota commun
        _ov.get_sports()
        _q = dict(_ov.QUOTA)
        _lim, _rest, _reset = _q.get('limit'), _q.get('remaining'), _q.get('reset_s')
        if _lim and _rest is not None:
            _used = _lim - _rest
            _ligne = (f"{_rest:,} restantes sur {_lim:,} "
                      f"({100.0 * _used / _lim:.1f} % utilisé)").replace(',', ' ')
            quota_lines.append(("✅ " if _rest > 0.10 * _lim else "❌ ") + _ligne)
            _par_jour = None
            if _reset:
                _jours = _reset / 86400.0
                _fin = now + datetime.timedelta(seconds=_reset)
                _par_jour = _rest / max(_jours, 0.01)
                quota_lines.append(f"ℹ️ renouvellement le {_fin:%d/%m %Hh%M} UTC "
                                   f"(dans {_jours:.1f} j) → {_par_jour:.0f} req/jour tenables")
            try:
                _prev = json.load(open(QUOTA_STATE, encoding='utf-8'))
                _dt_h = (now - datetime.datetime.fromisoformat(_prev['at'])).total_seconds() / 3600
                _conso = _prev['remaining'] - _rest
                if _conso >= 0 and _dt_h >= 1:
                    _rythme = _conso * 24 / _dt_h
                    _l = (f"consommé depuis le dernier relevé ({_dt_h:.0f} h) : "
                          f"{_conso} req, soit {_rythme:.0f}/jour")
                    # 23/10/2026 : le rattrapage nocturne des courbes des books
                    # (fetch_book_curves, jusqu'à 2 500 req) s'arrête SEUL quand
                    # il ne reste que la réserve du projet jusqu'au renouvellement.
                    # Le compter dans le rythme donnait une fausse alerte chaque
                    # jour : on juge le RESTE du projet, seul vrai risque.
                    _courbes = 0
                    try:
                        _cc = json.load(open('courbes_couverture.json', encoding='utf-8'))
                        _fin_c = datetime.datetime.fromisoformat(_cc['quota_fin']['a'])
                        if datetime.datetime.fromisoformat(_prev['at']) < _fin_c <= now:
                            _courbes = int(_cc.get('demandes') or 0)
                    except (OSError, ValueError, KeyError, TypeError):
                        _cc = None
                    if 0 < _courbes <= _conso:
                        _reste = (_conso - _courbes) * 24 / _dt_h
                        _res_j = int((_cc or {}).get('capture_reservee_par_jour') or 0)
                        _marge = (_rest - int(_res_j * (_reset or 0) / 86400.0) - 2000) if _res_j else None
                        _l += (f" — dont {_courbes} pour le rattrapage des courbes des books, "
                               f"reste du projet {_reste:.0f}/jour")
                        if _marge is not None:
                            quota_lines.append(
                                "ℹ️ rattrapage des courbes : " + (f"encore ~{_marge:,} req avant son arrêt automatique"
                                                                 .replace(',', ' ') if _marge > 0 else
                                                                 "arrêté (il ne reste que la réserve)"))
                        _rythme = _reste
                    if _par_jour is not None and _rythme > _par_jour:
                        alerts.append(f"❌ Quota RapidAPI : rythme {_rythme:.0f}/jour au-dessus "
                                      f"du tenable ({_par_jour:.0f}/jour) — épuisement avant le renouvellement")
                        quota_lines.append("⚠️ " + _l)
                    else:
                        quota_lines.append("✅ " + _l)
                elif _conso < 0:
                    quota_lines.append("ℹ️ quota renouvelé depuis le dernier relevé")
            except (OSError, ValueError, KeyError, TypeError):
                quota_lines.append("ℹ️ premier relevé : le rythme sera calculé au prochain")
            try:
                json.dump({'at': now.isoformat(), 'remaining': _rest, 'limit': _lim,
                           'reset_s': _reset}, open(QUOTA_STATE, 'w', encoding='utf-8'))
            except OSError:
                pass
            if _rest <= 0.10 * _lim:
                alerts.append(f"❌ Quota RapidAPI presque épuisé : {_rest} restantes")
            # 1072 (18/12/2026, Lucas : « Ok revois le quota oddspapi ») : les postes du quota commun arrêtés par leur
            # part ou par le plancher des priorités (scripts/quota_oddspapi.py) — des noms de postes et des nombres.
            try:
                import quota_oddspapi as _Q
                _cf = _Q._client()
                if _cf is not None:
                    _doc = _Q.fusionner(_Q.charger(_cf), {}, _q, now.replace(tzinfo=datetime.timezone.utc))
                    _m = now.replace(tzinfo=datetime.timezone.utc)
                    _arr = [p for p in _Q.PARTS if not _Q.decider(_doc, p, 1, _m)['ok']]
                    quota_lines.append("ℹ️ quota commun : " + (f"postes arrêtés : {', '.join(_arr)}" if _arr
                                                                else "tous les postes peuvent dépenser"))
            except Exception:  # noqa: BLE001
                pass
        else:
            quota_lines.append("⚠️ en-têtes de quota absents de la réponse RapidAPI "
                               f"({_esc(_q.get('brut') or 'aucun')})")
    except Exception as _e:
        quota_lines.append(f"⚠️ quota RapidAPI non lu ({_esc(_e)})")
else:
    quota_lines.append("⚠️ RAPIDAPI_KEY absente : quota réel non vérifié")

# players_data.json : info seulement (non bloquant — Elo/Sackmann déprioritisé)
_pa = file_age_hours('players_data.json')
if _pa is not None:
    infos.append(f"ℹ️ players_data.json {_pa:.0f}h (Elo/Sackmann déprioritisé, non bloquant)")

# ── 1b. Résultats : source ACTIVE = API (set_results.json), plus Sackmann ──
if os.path.exists('set_results.json'):
    try:
        sr = json.load(open('set_results.json'))
        n = len(sr) if isinstance(sr, dict) else 0
        infos.append(f"✅ set_results.json: {n} matchs résolus (API oddspapi)")
    except Exception as e:
        alerts.append(f"❌ Erreur lecture set_results.json: {_esc(e)}")
else:
    infos.append("ℹ️ set_results.json absent (pas encore de résultats API)")

# ── 2. Intégrité du backtest ─────────────────────────────if os.path.exists('backtest_tennis.csv'):
    try:
        with open('backtest_tennis.csv') as fh:
            lines = [l for l in fh.read().split('\n') if l.strip()]
        if lines:
            ncol = len(lines[0].split(';'))
            bad = sum(1 for l in lines[1:] if len(l.split(';')) != ncol)
            n = len(lines) - 1
            if bad > 0:
                alerts.append(f"⚠️ backtest: {bad} ligne(s) mal formée(s) sur {n}")
            else:
                infos.append(f"✅ backtest intègre ({n} matchs, {ncol} col)")
    except Exception as e:
        alerts.append(f"❌ Erreur lecture backtest: {_esc(e)}")

# ── 3. Quota des clés API ────────────────────────────────
def check_key(i):
    k = os.environ.get(f'ODDS_API_KEY_{i}')
    if not k: return None
    url = f"https://api.the-odds-api.com/v4/sports/?apiKey={k}"
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            remaining = r.headers.get('x-requests-remaining')
            return int(remaining) if remaining else -1
    except Exception:
        return -2  # clé morte / erreur

key_lines = []
for i in range(1, 8):  # jusqu'à 7 clés
    rem = check_key(i)
    if rem is None: continue
    if rem == -2:
        alerts.append(f"❌ Clé {i} ne répond pas (morte/invalide ?)")
        key_lines.append(f"❌ Clé {i}: erreur")
    elif rem == -1:
        key_lines.append(f"⚠️ Clé {i}: quota inconnu")
    elif rem < 50:
        alerts.append(f"⚠️ Clé {i} presque épuisée ({rem} req)")
        key_lines.append(f"⚠️ Clé {i}: {rem} req")
    else:
        key_lines.append(f"✅ Clé {i}: {rem} req")

# ── 4. Workflows ratés ou annulés sur 24 h ──────────────
# 06/11/2026 (paquet 200) : avant, seuls les 10 derniers runs TOUS workflows confondus étaient lus (quelques minutes
# d'activité : la capture tourne en continu) ; un échec du matin passait inaperçu, et un run ANNULÉ (la vidéo du
# 05/11, délai dépassé) ne comptait pas. Le jeton du run a maintenant le droit « actions: read » (health_check.yml).
if GH_TOKEN:
    try:
        import sante_algo
        n_runs, echecs = sante_algo.echecs_workflows(GH_OWNER, GH_REPO, GH_TOKEN)
        if echecs:
            for nom, concl, n, lien in echecs[:8]:
                mot = {'failure': 'échoué', 'cancelled': 'annulé', 'timed_out': 'délai dépassé'}.get(concl, concl)
                alerts.append(f"❌ « {_esc(nom)} » : {n} run(s) {mot} en 24 h — <a href=\"{_esc(lien)}\">dernier</a>")
        else:
            infos.append(f"✅ Workflows : {n_runs} runs en 24 h, aucun échec")
    except Exception as e:
        infos.append(f"(statut workflows indisponible: {_esc(e)})")

# ── 5. L'algo et ses données (sante_algo.py, 06/11/2026) ──
algo_lines = []
try:
    import sante_algo
    _a, _i = sante_algo.controles('.', datetime.datetime.now(datetime.timezone.utc))
    alerts.extend(_esc(x) for x in _a)
    algo_lines = [_esc(x) for x in _i]
except Exception as e:
    alerts.append(f"⚠️ Contrôles de l'algo impossibles : {_esc(e)}")

# ── Construction du message ──────────────────────────────
header = "🔴 <b>HEALTH CHECK — Problèmes détectés</b>" if alerts else "🟢 <b>HEALTH CHECK — Tout va bien</b>"
parts = [header, f"<i>{now.strftime('%Y-%m-%d %H:%M UTC')}</i>", ""]

if alerts:
    parts.append("<b>⚠️ À vérifier :</b>")
    parts.extend(alerts)
    parts.append("")

if quota_lines:
    parts.append("<b>Quota RapidAPI (OddsPapi, tous scripts) :</b>")
    parts.extend(quota_lines)
    parts.append("")

if key_lines:
    parts.append("<b>Clés The Odds API (autre fournisseur, games_markets) :</b>")
    parts.extend(key_lines)
    parts.append("")

# AJOUTÉ LE 16/10/2026 : croissance du dépôt sur 24 h (croissance_depot.py,
# lancé juste avant dans health_check.yml). Absent ou illisible : rien.
try:
    import croissance_depot
    with open('croissance_depot.json', encoding='utf-8') as _f:
        _ligne = croissance_depot.ligne_telegram(json.load(_f))
    if _ligne:
        parts.append(f"📦 {_esc(_ligne)}")
        parts.append("")
except Exception:
    pass

if algo_lines:
    parts.append("<b>Algo :</b>")
    parts.extend(algo_lines)
    parts.append("")

parts.append("<b>Composants :</b>")
parts.extend(infos)

msg = "\n".join(parts)
print(msg)
send_telegram(msg)
