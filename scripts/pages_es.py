"""scripts/pages_es.py — paquet 1247 (31/12/2026, Lucas : « fais tout… il faut qu'on perce »). LES PREMIÈRES PAGES EN
ESPAGNOL, pour Google (Espagne et Amérique latine) :

  /es                            Game Set Algo en español : ce que fait le site, les sports, la méthode, l'appli
  /es/pronosticos-tenis-hoy      les matchs de tennis du jour (heure de Madrid), les 2 matchs offerts avec le % de l'algo,
                                 les autres à l'affiche (le % seulement une fois le match commencé, comme sur le site)

Mêmes règles que les pages françaises et anglaises : aucune cote de bookmaker, aucun conseil, la « cote juste »
(1 / probabilité) seulement. L'appli elle-même reste en français et en anglais : les liens y mènent en anglais.
Appelé par scripts/pages_seo.py (main) avec le module lui-même (P) et l'index des matchs (S) ; jamais bloquant.
"""
from __future__ import annotations

import datetime as dt

try:
    from zoneinfo import ZoneInfo
    _MADRID = ZoneInfo('Europe/Madrid')
except Exception:  # noqa: BLE001
    _MADRID = dt.timezone(dt.timedelta(hours=1))

MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
APP = '/?lang=es'   # 1248 : l'application existe en espagnol
CHEMINS = ('/es', '/es/pronosticos-tenis-hoy', '/es/clasificaciones-atp-wta')   # 1254 : + clasificaciones


def fecha(iso: str) -> str:
    d = dt.date.fromisoformat(str(iso)[:10])
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]} de {d.year}"


def _local(iso: str) -> dt.datetime | None:
    try:
        d = dt.datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone(_MADRID)


def pc(x: float) -> str:
    return f"{100 * x:.0f} %"


def cuota_justa(p: float) -> str:
    return f"{1 / p:.2f}".replace('.', ',') if p > 0.01 else '—'


def gabarit(P, titre: str, desc: str, chemin: str, corps: str, alternos: dict | None = None) -> str:
    """La page complète (même style que les pages françaises et anglaises), en espagnol."""
    e = P.e
    url = P.SITE + chemin
    alt = ''.join(f'<link rel="alternate" hreflang="{l}" href="{e(P.SITE + c)}">' for l, c in (alternos or {}).items())
    alt += f'<link rel="alternate" hreflang="es" href="{e(url)}">'
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<script>{P.THEME_TETE}</script>
<title>{e(titre)}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">{alt}<meta name="theme-color" content="#0E0A24">
<meta property="og:title" content="{e(titre)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}"><meta property="og:type" content="website"><meta property="og:site_name" content="Game Set Algo">
<meta property="og:locale" content="es_ES"><meta property="og:image" content="{P.SITE}/partage.png">
<meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/icone-192.png">
<style>{P.CSS}</style></head><body><div class="w">
<header><img class="bm" src="/mascotte/logo-duo.svg" alt="" width="30" height="30" style="width:30px;height:30px;margin:-6px -2px -6px -4px;flex:none"><a href="/es">Game Set Algo</a><a class="lg" href="/">FR</a><a class="lg" href="/en">EN</a></header>
{corps}
<footer><p class="rs"><a href="https://x.com/GameSetAlgo" target="_blank" rel="noopener me">X @GameSetAlgo</a> · <a href="https://www.youtube.com/@GameSetAlgo" target="_blank" rel="noopener me">YouTube</a></p>
<p>Game Set Algo · información y probabilidades, nunca consejos de apuesta. Juega con responsabilidad · +18.</p></footer>
</div><script>{P.THEME_BASCULE}</script></body></html>
"""


def portada(P, S) -> str:
    """/es : la page d'accueil en espagnol."""
    e = P.e
    corps = (
        '<h1>Pronósticos deportivos por algoritmo: tenis, baloncesto y fútbol</h1>'
        '<p class="sub">Un algoritmo independiente de las casas de apuestas: no parte de las cuotas, simula cada partido 20 000 veces.</p>'
        '<div class="panel"><h2>🎾 Tenis</h2><ul class="l">'
        '<li>El % de victoria de cada partido ATP, WTA y Challenger, con su <b>cuota justa</b> (1 / probabilidad).</li>'
        '<li>El escenario completo: sets, juegos, aces, dobles faltas, tie-breaks, marcador exacto más probable.</li>'
        '<li>El directo punto por punto, el hilo del partido y la probabilidad en directo.</li>'
        '<li>Fichas de jugadores: resumen en 30 segundos, curva de nivel mes a mes, estilo de juego, cara a cara.</li>'
        '</ul><p><a class="cta" href="/es/pronosticos-tenis-hoy">Pronósticos de tenis de hoy →</a></p></div>'
        '<div class="panel"><h2>🏀 Baloncesto</h2><ul class="l"><li>NBA, EuroLeague y EuroCup: % y marcador esperado antes del partido.</li>'
        '<li>Estadísticas en directo, el desarrollo del partido y el mapa de tiros, zona por zona.</li></ul></div>'
        '<div class="panel"><h2>⚽ Fútbol</h2><ul class="l"><li>LaLiga, Premier League, Serie A, Bundesliga, Ligue 1, Liga Portugal, Eredivisie… '
        'y la Liga de Campeones.</li><li>1X2, número de goles, ambos marcan; clasificaciones, goleadores, asistentes, tarjetas.</li></ul></div>'
        '<div class="panel"><h2>📊 Todo se comprueba en público</h2><p>Cada % publicado antes del partido se compara después con el resultado, '
        'franja por franja: cuando el algoritmo anuncia un favorito al 70 %, ¿gana 7 veces de cada 10? Sin filtros, errores incluidos.</p>'
        '<p><a href="/en/accuracy">Ver la precisión del algoritmo (en inglés) →</a></p></div>'
        '<div class="panel"><h2>Cómo usarlo</h2><p>Con una cuenta gratuita ves el % de cada partido. El acceso Plus abre todo el detalle: '
        'escenario completo, directo, alertas en el móvil. La aplicación está en español.</p>'
        f'<p><a class="cta" href="{APP}&compte=inscription">Crear una cuenta gratuita</a> <a href="{APP}">Abrir la aplicación</a></p></div>')
    return gabarit(P, 'Game Set Algo: pronósticos de tenis, NBA y fútbol por algoritmo',
                   'Pronósticos de tenis, baloncesto y fútbol por algoritmo, independientes de las casas de apuestas: cada partido simulado '
                   '20 000 veces, % y cuota justa, directo y balance público.',
                   '/es', corps, {'fr': '/', 'en': '/?lang=en', 'x-default': '/'})


def tenis_hoy(P, S, maintenant: str) -> str:
    """/es/pronosticos-tenis-hoy : les matchs du jour (heure de Madrid), comme /tennis-predictions-today."""
    e = P.e
    don = getattr(S, 'donnees', None) or {}
    ref = _local(maintenant if 'T' in maintenant else maintenant + 'T12:00Z')
    jour = (ref or dt.datetime.now(_MADRID)).date().isoformat()
    ms = []
    for m in don.get('matchs') or []:
        d = _local(m.get('debut_utc') or m.get('debut'))
        if (m.get('circuit') in P.CIRCUITS and P.UID.match(str(m.get('uid') or '')) and d and d.date().isoformat() == jour
                and m.get('home') and m.get('away')):
            ms.append((d, m))
    ms.sort(key=lambda x: (x[0], x[1]['uid']))
    of = [x.get('uid') for x in (don.get('match_du_jour'), don.get('match_offert')) if isinstance(x, dict) and x.get('jour') == jour]
    bloc_o, li = '', ''
    for d, m in ms:
        ph = m.get('p_home')
        if m['uid'] in of and not m.get('verrou') and isinstance(ph, (int, float)):
            bloc_o += (f'<div class="panel"><p class="sub">{e(m.get("tournoi") or "")} · {d:%H:%M}</p>'
                       f'<p><b>{e(m["home"])}</b> {pc(ph)} – {pc(1 - ph)} <b>{e(m["away"])}</b></p>'
                       f'<p><small>Cuota justa: {cuota_justa(ph)} – {cuota_justa(1 - ph)}</small></p>'
                       f'<a class="cta" href="{APP}#match={e(m["uid"])}">Ver el escenario completo</a></div>')
            continue
        if isinstance(ph, (int, float)) and ph != 0.5:
            f_, pf = (m['home'], ph) if ph >= 0.5 else (m['away'], 1 - ph)
            nota = f'{pc(pf)} para {f_} antes del partido'
        else:
            nota = '🔒 % antes del partido: con cuenta'
        li += f'<li><b>{e(m["home"])} – {e(m["away"])}</b> <small>{e(m.get("tournoi") or "")} · {d:%H:%M} · {e(nota)}</small></li>'
    if bloc_o:
        bloc_o = '<h2>Los 2 partidos gratuitos de hoy</h2><p class="sub">El % de victoria del algoritmo, abierto a todos.</p>' + bloc_o
    lista = (f'<h2>Todos los partidos de hoy</h2><ul class="l">{li}</ul>' if li else
             '<div class="panel"><p>Todavía no hay partidos publicados para hoy: los pronósticos salen a lo largo del día.</p></div>')
    corps = (f'<h1>Pronósticos de tenis de hoy</h1><p class="sub">{e(fecha(jour))} · {len(ms)} partidos simulados 20 000 veces cada uno · hora de Madrid</p>'
             f'{bloc_o}{lista}<div class="panel"><p>El % de cada partido es gratuito con una cuenta. Ningún consejo de apuesta: solo probabilidades.</p>'
             f'<a class="cta" href="{APP}&compte=inscription">Crear una cuenta gratuita</a> <a href="/es">¿Qué es Game Set Algo?</a></div>')
    return gabarit(P, f'Pronósticos de tenis de hoy ({fecha(jour)}): ATP, WTA y Challenger',
                   f'Pronósticos de tenis para hoy, {fecha(jour)}: cada partido ATP, WTA y Challenger simulado 20 000 veces. '
                   '2 partidos gratuitos con el % de victoria.',
                   '/es/pronosticos-tenis-hoy', corps, {'fr': '/tennis-predictions-today', 'en': '/en/tennis-predictions-today'})


RONDAS = {'W': 'título', 'F': 'final', 'SF': 'semifinal', 'QF': 'cuartos', 'R16': 'octavos', 'R32': '2.ª ronda', 'R64': '1.ª ronda', 'R128': '1.ª ronda'}


def clasificaciones(P) -> str:
    """1254 (31/12/2026, Lucas : « On fait tout ») : /es/clasificaciones-atp-wta — los rankings oficiales del día con los
    puntos que defender (las mismas cifras que la página francesa /classements, simulateur/points_defendre.py)."""
    e = P.e
    C = P.CLASSEMENTS_OFF[0]
    D = P.PTS_DEF[0]
    sem = D['sem'] if D else 5
    corps = '<h1>Rankings ATP y WTA</h1>'
    if not C:
        corps += '<p class="sub">Rankings no disponibles por ahora.</p>'
    else:
        corps += (f'<p class="sub">Rankings oficiales a {e(fecha(C["jour"]))}. «Por defender»: puntos ganados el año pasado en los '
                  f'torneos de las {sem} próximas semanas (estimación con el baremo oficial del cuadro final, sin previas ni bonus; '
                  'el ranking oficial manda).</p><div class="panel">')
        for c in ('ATP', 'WTA'):
            lig = ''
            for r, n, pts in (C.get(c) or [])[:200]:
                k = P.PSA.cle(n)
                pd_ = P.points_a_defendre(k)
                det = ' · '.join(f'{x[1]} ({RONDAS.get(x[2], x[2])})' for x in ((D or {}).get('j') or {}).get(k) or [])
                lig += (f'<tr><td>{r}</td><td style="text-align:left">{e(n)}</td><td>{pts}</td>'
                        f'<td title="{e(det)}">{(pd_ or "—") if pd_ is not None else "—"}</td></tr>')
            if lig:
                corps += (f'<h2 style="margin:14px 0 6px">{c}</h2><table class="niv-t" style="width:100%"><thead><tr><th>Puesto</th>'
                          f'<th style="text-align:left">Jugador</th><th>Puntos</th><th>Por defender</th></tr></thead><tbody>{lig}</tbody></table>')
        corps += '</div>'
    corps += f'<p><a class="cta" href="{APP}">Abrir la aplicación</a> <a href="/es/pronosticos-tenis-hoy">Pronósticos de tenis de hoy →</a></p>'
    return gabarit(P, 'Rankings ATP y WTA de hoy y puntos por defender · Game Set Algo',
                   'Los rankings oficiales ATP y WTA del día y los puntos que cada jugador defiende en las próximas semanas. Gratis, sin cuenta.',
                   '/es/clasificaciones-atp-wta', corps, {'fr': '/classements', 'en': '/en/classements'})


def pages(P, S, maintenant: str) -> list[tuple[str, str]]:
    """[(fichier relatif, html)] — écrits par pages_seo sous es/."""
    return [('es/index.html', portada(P, S)), ('es/pronosticos-tenis-hoy.html', tenis_hoy(P, S, maintenant)),
            ('es/clasificaciones-atp-wta.html', clasificaciones(P))]
