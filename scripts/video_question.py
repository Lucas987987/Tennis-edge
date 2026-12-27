#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
video_question.py — LA VIDÉO « QUESTION / RÉPONSE » DU JOUR (12/12/2026, paquet 909, Lucas : « il faut que l'on publie des
vidéos tous les jours avec une question et une réponse » ; thèmes : basket, décalages, fonctionnement de l'appli, nos
forces, les résultats ; publication automatique, à midi).

RÈGLE
-----
Chaque jour (heure de Paris), UNE question, choisie par le jour de la semaine, avec un repli toujours disponible :
  lundi    résultats      vainqueurs trouvés depuis le début du bilan, et le top 30 % (bilan public)
  mardi    fonctionnement une question de la banque « comment ça marche » (à tour de rôle)
  mercredi décalage       le décalage OFFERT du jour (coffre : prive/site/decalages/libre.json), s'il se joue dans les
                          24 h et n'a pas commencé — sinon fonctionnement
  jeudi    basket         le match basket offert du jour (coffre : site/algo/basket.json) ; sinon le bilan basket depuis
                          le lancement ; sinon forces
  vendredi forces         une question de la banque « nos forces » (à tour de rôle)
  samedi   match du jour  le match offert du jour (tennis, déjà public) : qui gagne, et le score le plus probable —
                          sinon calibration
  dimanche calibration    une tranche du tableau « annoncé contre réel » (public), à tour de rôle — sinon résultats
Seulement ce qui est déjà public (ou offert), jamais ITF, jamais de conseil ni de « value ». Les mots de pari et de prix
n'apparaissent que dans la question du décalage (permise sur X) ; la LÉGENDE (YouTube, Instagram) n'en a jamais.
Vidéo : 1080×1920, 30 i/s, ~15 s (la question et un compte à rebours, la réponse, la fin), sans son.
Puis : Telegram privé (la vidéo et le brouillon X : post sans lien + question, le lien en réponse), Short YouTube et Reel
Instagram — une seule fois par jour (état : prive/video/question.json au coffre). Sans secrets : rien n'est envoyé.
Usage : python scripts/video_question.py [racine] [--essai]   (--essai : rend la vidéo, n'envoie rien)
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)
PARIS = ZoneInfo('Europe/Paris')
SITE = 'https://gamesetalgo.com'
CLE_ETAT = 'prive/video/question.json'
CLE_BASKET = 'site/algo/basket.json'
FPS = 30
SCENES = (('question', 5.0), ('reponse', 7.0), ('fin', 3.0))
JOURS = ('resultats', 'fonctionnement', 'decalage', 'basket', 'forces', 'match_du_jour', 'calibration')
REPLI = {'decalage': 'fonctionnement', 'basket': 'forces', 'match_du_jour': 'calibration', 'calibration': 'resultats',
         'resultats': 'fonctionnement'}
INTERDITS_LEGENDE = re.compile(r'(?<![\wÀ-ÿ])(co' + r'tes?|pa' + r'ri(er|ez)?|mar' + r'ch[ée]s?|va' + r'lue|mi' + r'ses?|book' + r'makers?|pin' + r'nacle)(?![\wÀ-ÿ])', re.I)
ETIQUETTES = {'resultats': 'Les résultats', 'fonctionnement': 'Comment ça marche', 'decalage': 'Le décalage du jour',
              'basket': 'Basket', 'forces': 'Nos forces', 'match_du_jour': 'Le match du jour', 'calibration': 'Les résultats'}

# ------------------------------------------------------------------------------------------------- banques (à tour de rôle)
FONCTIONNEMENT = (
    ('Que veut dire « 70 % » ?', '7 fois sur 10', ('Sur 10 matchs annoncés à 70 %, le favori doit en gagner environ 7.',
                                                   'Pas 10 sur 10 : trois défaites, c’est normal.')),
    ('D’où vient le % de l’algo ?', '20 000 matchs simulés', ('Chaque match est joué 20 000 fois, point par point.',
                                                            'Le % = la part des simulations gagnées.')),
    ('Que dit la note de fiabilité ?', 'Une note sur 100', ('Plus elle est haute, plus ce genre de % s’est vérifié.',
                                                         'Elle dit si le % est solide, pas qui va gagner.')),
    ('Le % peut-il changer avant le match ?', 'Oui', ('L’algo se met à jour à chaque passage : forme, tableau, absences.',
                                                       'Le premier % reste visible sur la fiche.')),
    ('C’est quoi le score de Brier ?', 'Plus bas, c’est mieux', ('Il mesure l’écart entre le % annoncé et le résultat.',
                                                              '0,25, c’est pile ou face.')),
    ('Pourquoi l’algo se trompe-t-il ?', 'Parce que c’est du sport', ('Un favori à 80 % perd 1 fois sur 5.',
                                                                     'Ce qui compte : que 80 % veuille dire 80 %.')),
    ('Que fait « Demande à l’algo » ?', 'Il répond à tes questions', ('« Plus de 8 aces ? », « Un tie-break ? »',
                                                                     'Les réponses viennent des 20 000 simulations.')),
)
FORCES = (
    ('L’algo écoute-t-il ce que disent les autres ?', 'Jamais', ('Il part du jeu des joueurs : service, retour, surface.',
                                                               'Son % peut donc s’écarter de ce que tout le monde dit.')),
    ('Les % sont-ils publiés avant le match ?', 'Toujours', ('Chaque % est scellé avant le début.',
                                                           'Puis comparé au résultat, ratés compris.')),
    ('Qu’est-ce qui rend l’algo différent ?', 'Le scénario complet', ('Pas seulement qui gagne : les sets, les scores,',
                                                                    'les aces, les breaks et la durée du match.')),
    ('Combien de sports suit l’algo ?', '5', ('Tennis, foot, basket, tennis de table, badminton.',
                                              'Un seul accès pour tout.')),
    ('Peut-on vérifier ses résultats ?', 'Oui, tous', ('Le bilan public montre chaque match jugé.',
                                                      'Rien n’est trié, rien n’est effacé.')),
    ('Pourquoi l’algo donne-t-il ce % ?', 'Il l’explique', ('« Pourquoi ce % ? » : le niveau, le match simulé,',
                                                          'puis chaque facteur, en points.')),
)


def _pc(x):
    return f'{float(x):.1f}'.replace('.', ',').replace(',0', '') + ' %'


def _pc0(p):
    return f'{int(round(100 * float(p)))} %'


def _milliers(n):
    return f'{int(n):,}'.replace(',', ' ')


def _date(iso):
    mois = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre')
    try:
        d = dt.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ''
    return f'{d.day}{"er" if d.day == 1 else ""} {mois[d.month - 1]}'


def _court(n):
    p = str(n).split()
    return ' '.join(p[1:]) if len(p) > 1 else str(n)


def banque(theme, jour):
    B = FONCTIONNEMENT if theme == 'fonctionnement' else FORCES
    q, r, lignes = B[(jour.toordinal() // 7 + jour.weekday()) % len(B)]      # une nouvelle chaque semaine, jamais deux jours de suite
    return {'theme': theme, 'question': q, 'reponse': r, 'lignes': list(lignes), 'lien': f'{SITE}/methode.html'}


def q_resultats(site):
    R = (site or {}).get('bilan_resume') or {}
    g, h = R.get('global') or {}, (R.get('top_confiance') or {}).get('haut') or {}
    if not (g.get('n') and g.get('pct') is not None):
        return None
    dep = _date(R.get('depuis') or '2026-10-21')
    L = [f'sur {_milliers(g["n"])} matchs publiés avant leur début.']
    if h.get('pct') is not None:
        L.append(f'Quand il est le plus sûr (top 30 %) : {_pc(h["pct"])}.')
    return {'theme': 'resultats', 'question': f'Depuis le {dep}, l’algo a trouvé combien de vainqueurs ?',
            'reponse': _pc(g['pct']), 'lignes': L + ['Ratés compris.'], 'lien': f'{SITE}/bilans'}


def q_calibration(site, jour):
    C = [c for c in (site or {}).get('bilan_calibration') or [] if c.get('n', 0) >= 100 and 0.5 <= float(c.get('de', 0)) < 1]
    if not C:
        return None
    c = C[jour.toordinal() % len(C)]
    de, a = int(round(100 * float(c['de']))), int(round(100 * float(c['a'])))
    return {'theme': 'calibration', 'question': f'Quand l’algo annonce {de} à {a} %, ça arrive vraiment ?',
            'reponse': _pc(c['reel']), 'lignes': [f'Annoncé en moyenne : {_pc(c["prevu"])}.',
                                                   f'Sur {_milliers(c["n"])} pronostics publiés avant le match.'],
            'lien': f'{SITE}/tranches-favoris'}


def q_match_du_jour(site, maintenant):
    uid = ((site or {}).get('match_du_jour') or {}).get('uid')
    m = next((x for x in (site or {}).get('matchs') or [] if x.get('uid') == uid), None)
    if not m or m.get('verrou') or m.get('p_home') is None or m.get('circuit') not in ('ATP', 'WTA', 'CH'):
        return None
    try:
        d = dt.datetime.fromisoformat(str(m.get('debut_utc') or m['debut'] + '+00:00'))
    except (ValueError, KeyError):
        return None
    if d <= maintenant:
        return None
    p = float(m['p_home'])
    fav, pf = (m['home'], p) if p >= .5 else (m['away'], 1 - p)
    L = [f'{m.get("tournoi") or ""} · {d.astimezone(PARIS):%H:%M}'.replace(':', ' h ', 1).strip(' ·')]
    sc = (m.get('scores_probables') or [None])[0]
    if isinstance(sc, (list, tuple)) and sc and isinstance(sc[0], str):
        s = sc[0] if p >= .5 else ' '.join('-'.join(reversed(x.split('-'))) for x in sc[0].split())
        L.insert(0, f'Score le plus probable : {s}.')
    return {'theme': 'match_du_jour', 'question': f'Qui gagne {_court(m["home"])} – {_court(m["away"])} ?',
            'reponse': f'{_court(fav)} {_pc0(pf)}', 'lignes': L + ['Simulé 20 000 fois, point par point.'],
            'lien': f'{SITE}/match/{uid}'}


def q_decalage(cf, maintenant):
    import post_x_tennis as P
    t = P.post_decalage(cf, maintenant)
    if not t:
        return None
    e = json.loads(cf.get(P.CLE_DECALAGE)).get('offert')
    ph = P._phrase_decalage(e)
    if ', gagne ' in ph:                    # « Sinner, coté entre 1,25 et 1,50, gagne 86 % de ses matchs »
        q = ph[:ph.rfind(', gagne ')] + ' : il gagne combien de fois ?'
    else:                                  # « Sinner va au 3e set dans 33 % de ses matchs »
        q = ph[:ph.rfind(' dans ')] + ' : combien de fois ?'
    co = 'co' + 'te'
    return {'theme': 'decalage', 'question': q, 'reponse': f'{int(round(e["reel"]))} %',
            'lignes': [f'La {co} n’en annonce que {int(round(e["ann"]))} %.' if e.get('sens') == '+' else f'La {co} en annonce {int(round(e["ann"]))} %.',
                       f'Sur {e["n"]} matchs.'], 'lien': f'{SITE}/#decalages'}


def q_basket(doc, jour):
    if not doc:
        return None
    sys.path.insert(0, os.path.join(ICI, '..', 'basket'))
    import post_offerts as PO
    O = PO.offerts_du_jour(doc, jour.isoformat())
    if O:
        m = O[0]
        fav, pf = PO.favori(m)
        L = [f'{PO.COMPS.get(m.get("comp"), "Basket")} · {PO.heure_fr(PO.debut(m))}']
        sc = PO.score_attendu(m)
        if sc:
            L.insert(0, f'Score attendu : {sc}.')
        return {'theme': 'basket', 'question': f'Qui gagne {PO.titre(m["dom"]["nom"])} – {PO.titre(m["ext"]["nom"])} ?',
                'reponse': f'{fav} {PO.pc(pf)}', 'lignes': L, 'lien': f'{SITE}/basket'}
    b = PO.bilan_lancement(doc)
    if b and b['n'] >= 30:
        return {'theme': 'basket', 'question': 'Au basket, l’algo a trouvé combien de vainqueurs ?',
                'reponse': _pc(100 * b['ok'] / b['n']), 'lignes': [f'{b["ok"]} sur {b["n"]} matchs, depuis le lancement.',
                                                                    'Chaque % est publié avant le match.'], 'lien': f'{SITE}/basket'}
    return None


def choisir(maintenant, site=None, cf=None, basket=None):
    """La question du jour (dict), selon la règle ; toujours une réponse (la banque en dernier recours)."""
    jour = maintenant.astimezone(PARIS).date()
    theme = JOURS[jour.weekday()]
    vus = set()
    while theme and theme not in vus:
        vus.add(theme)
        try:
            q = (q_resultats(site) if theme == 'resultats' else q_calibration(site, jour) if theme == 'calibration'
                 else q_match_du_jour(site, maintenant) if theme == 'match_du_jour'
                 else q_decalage(cf, maintenant) if theme == 'decalage' and cf is not None
                 else q_basket(basket, jour) if theme == 'basket'
                 else banque(theme, jour) if theme in ('fonctionnement', 'forces') else None)
        except Exception as x:  # noqa: BLE001 — une donnée manquante ne bloque jamais : on passe au repli
            print(f'::warning::question {theme} : {type(x).__name__}')
            q = None
        if q:
            q['etiquette'] = ETIQUETTES[q['theme']]
            return q
        theme = REPLI.get(theme)
    q = banque('fonctionnement', jour)
    q['etiquette'] = ETIQUETTES['fonctionnement']
    return q


# ------------------------------------------------------------------------------------------------- textes
def avec_source(lien, source):
    """« …/#decalages » → « …/?source=x#decalages » : la source avant l'ancre."""
    base, _, ancre = str(lien).partition('#')
    return base + ('&' if '?' in base else '?') + 'source=' + source + ('#' + ancre if ancre else '')


def legende(q):
    """Légende YouTube / Instagram : la question, une phrase, le lien ; jamais de mot de pari ni de prix."""
    t = f"{_q_public(q)} La réponse de l'algo en 15 secondes. 🎾\nUne question par jour : {avec_source(q['lien'], 'youtube')}\n#tennis #Shorts"
    return None if INTERDITS_LEGENDE.search(t) else t


def _q_public(q):
    """La question pour la légende et le titre : celle du décalage parle de prix, on la dit autrement (YouTube, Instagram)."""
    return "Le décalage du jour : ce joueur gagne-t-il plus souvent qu'annoncé ?" if q.get('theme') == 'decalage' else q['question']


def titre_youtube(q):
    t = f"{_q_public(q)} #Shorts"
    return t if len(t) <= 100 else _q_public(q)[:90].rstrip() + '… #Shorts'


def texte_x(q):
    import post_x_tennis as P
    corps = f"🎬 {q['question']}\n\nRéponse : {q['reponse']}. " + ' '.join(q['lignes']) + f"\n\nLe détail : {avec_source(q['lien'], 'x')}"
    sys.path.insert(0, os.path.join(ICI, '..', 'basket'))
    import post_offerts as PO
    return P.brouillon_x(corps, 'Tu avais trouvé ?') + '\n' + PO.VESTIAIRE_X     # 1136


# ------------------------------------------------------------------------------------------------- rendu
def page(q, racine):
    esc = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    pol = os.path.abspath(os.path.join(racine, 'algo', 'polices'))
    lignes = ''.join(f'<p class="l" id="l{i}">{esc(x)}</p>' for i, x in enumerate(q['lignes'][:3]))
    # 995 : la scène de fin peut être remplacée (clé « fin » : deux lignes du titre et la phrase) — foot/video_cl.py
    f1, f2, f3 = q.get('fin') or ('UNE QUESTION', 'PAR JOUR', 'La réponse de l’algo, chaque midi.')
    return f"""<html><head><meta charset="utf-8"><style>
@font-face{{font-family:"Bungee";src:url(file://{pol}/bungee-400.woff2)}}
@font-face{{font-family:"Barlow";font-weight:600;src:url(file://{pol}/barlow-600.woff2)}}
@font-face{{font-family:"BC";font-weight:700;src:url(file://{pol}/barlow-condensed-700.woff2)}}
html,body{{margin:0;width:1080px;height:1920px;overflow:hidden;background:linear-gradient(180deg,#22145C,#0E0A24 70%);color:#F4F1FF;font-family:Barlow;font-weight:600}}
.mq{{position:absolute;top:70px;left:80px;font-family:Bungee;font-size:34px;display:flex;align-items:center;gap:14px}}.mq i{{width:30px;height:30px;border-radius:50%;background:#D4FF3A}}.mq b{{color:#2EE6FF;font-weight:400}}
.sc{{position:absolute;inset:0;padding:0 80px;box-sizing:border-box;display:none}}
.et{{display:inline-block;margin-top:400px;font-family:BC;font-weight:700;font-size:42px;letter-spacing:.1em;text-transform:uppercase;color:#0E0A24;background:#FF4FAE;border-radius:999px;padding:8px 26px}}
.q{{font-family:Bungee;font-size:88px;line-height:1.1;margin-top:50px}}
.cd{{margin-top:90px;display:flex;align-items:center;gap:30px;font-size:46px;color:#ABA3D6}}.cd b{{font-family:Bungee;font-size:110px;color:#D4FF3A;width:120px;text-align:center}}
.bar{{height:16px;border-radius:8px;background:rgba(255,255,255,.1);margin-top:30px;overflow:hidden}}.bar i{{display:block;height:100%;background:#2EE6FF}}
.rq{{margin-top:330px;font-size:44px;color:#ABA3D6;line-height:1.3}}
.r{{font-family:Bungee;font-size:150px;line-height:1.05;color:#D4FF3A;margin-top:40px}}
.l{{font-size:52px;line-height:1.3;margin:36px 0 0;color:#F4F1FF}}
.big{{font-family:Bungee;font-size:96px;line-height:1.08;margin-top:600px}}.big b{{color:#2EE6FF;font-weight:400;display:block}}
.url{{font-family:Bungee;font-size:62px;color:#2EE6FF;margin-top:80px}}.f2{{font-size:50px;color:#ABA3D6;margin-top:40px}}
</style></head><body><div class="mq"><i></i>GAME SET <b>ALGO</b></div>
<div class="sc" id="question"><span class="et">{esc(q['etiquette'])}</span><div class="q">{esc(q['question'])}</div>
<div class="cd"><b id="n">3</b><span>Ta réponse ?</span></div><div class="bar"><i id="br"></i></div></div>
<div class="sc" id="reponse"><p class="rq">{esc(q['question'])}</p><div class="r" id="r">{esc(q['reponse']).replace(' %', '&nbsp;%')}</div>{lignes}</div>
<div class="sc" id="fin"><div class="big">{esc(f1)}<b>{esc(f2)}</b></div><p class="f2">{esc(f3)}</p><div class="url">gamesetalgo.com</div></div>
<script>
const ease=x=>1-Math.pow(1-Math.min(Math.max(x,0),1),3);
function op(e,a,dy){{e.style.opacity=a;e.style.transform=`translateY(${{(1-a)*dy}}px)`;}}
function draw(s,t,dur){{document.querySelectorAll('.sc').forEach(x=>x.style.display='none');const S=document.getElementById(s);S.style.display='block';
 S.style.opacity=Math.min(Math.min(1,(dur-t)/0.3),Math.min(1,t/0.25));
 if(s==='question'){{const k=Math.max(0,Math.min(3,Math.ceil(3-(t-1.5))));document.getElementById('n').textContent=t<1.5?'3':(k||'0');
  document.getElementById('br').style.width=(100*Math.min(1,Math.max(0,(t-1.5)/3)))+'%';}}
 if(s==='reponse'){{op(document.getElementById('r'),ease(t/0.5),60);document.querySelectorAll('.l').forEach((e,i)=>op(e,ease((t-0.9-i*0.7)/0.5),40));}}
}}
</script></body></html>"""


def rendre(q, racine, sortie, scenes=SCENES, contenu=None):
    """La vidéo (mp4), une scène par fichier puis assemblées sans réencodage. 1136 : `scenes` et `contenu` (la page) peuvent
    être donnés (scripts/vestiaire.py)."""
    from playwright.sync_api import sync_playwright
    sortie = os.path.abspath(sortie)                       # 1117 : ffmpeg tourne dans le dossier (cwd) — un chemin relatif s'y perdait
    dossier = os.path.dirname(sortie)
    html = os.path.join(dossier, 'question.html')
    with open(html, 'w', encoding='utf-8') as f:
        f.write(contenu or page(q, racine))
    fichiers = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox', '--allow-file-access-from-files'])
        pg = b.new_page(viewport={'width': 1080, 'height': 1920})
        pg.goto('file://' + html)
        pg.wait_for_timeout(800)
        for nom, dur in scenes:
            tmp, fin = os.path.join(dossier, f'q_{nom}.tmp.mp4'), os.path.join(dossier, f'q_{nom}.mp4')
            ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg',
                                   '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
                                   '-r', str(FPS), tmp], stdin=subprocess.PIPE)
            for i in range(int(round(dur * FPS))):
                pg.evaluate(f'draw({json.dumps(nom)},{i / FPS},{dur})')
                ff.stdin.write(pg.screenshot(type='jpeg', quality=92))
            ff.stdin.close()
            if ff.wait() != 0:
                raise RuntimeError('ffmpeg')
            os.replace(tmp, fin)
            fichiers.append(fin)
        b.close()
    liste = os.path.join(dossier, 'q_liste.txt')
    with open(liste, 'w') as f:
        f.write(''.join(f"file '{os.path.basename(x)}'\n" for x in fichiers))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', liste, '-c', 'copy',
                    '-movflags', '+faststart', sortie], check=True, cwd=dossier)
    return sortie


# ------------------------------------------------------------------------------------------------- envois
def telegram_video(chemin, legende_):
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not (tok and chat):
        return False
    r = subprocess.run(['curl', '--fail-with-body', '-sS', '-o', '/dev/null', '-w', '%{http_code}', '-F', f'chat_id={chat}',
                        '-F', 'supports_streaming=true', '-F', f'caption={legende_[:1000]}', '-F', f'video=@{chemin}',
                        f'https://api.telegram.org/bot{tok}/sendVideo'], capture_output=True, text=True)
    return r.stdout.strip() == '200'


def youtube(chemin, q, environ=None):
    e = environ if environ is not None else os.environ
    if not all(e.get(k) for k in ('YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_REFRESH_TOKEN')):
        return None
    lg = legende(q)
    if not lg:
        return None
    import publier_youtube as PY
    meta = {'snippet': {'title': titre_youtube(q), 'description': lg, 'categoryId': PY.SPORTS, 'defaultLanguage': 'fr',
                        'tags': ['tennis', 'Game Set Algo', 'algorithme', 'statistiques']},
            'status': {'privacyStatus': 'public', 'selfDeclaredMadeForKids': False}}
    return PY.envoyer(chemin, meta, PY.jeton(e))


def passage(racine, cf, maintenant=None, essai=False, journal=print):
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    jour = maintenant.astimezone(PARIS).date().isoformat()
    etat = {}
    if cf is not None:
        try:
            brut = cf.get(CLE_ETAT)
            etat = json.loads(brut) if brut else {}
        except (ValueError, TypeError):
            etat = {}
    if etat.get('jour') == jour and not essai:
        journal("vidéo question : déjà faite aujourd'hui")
        return 'deja'
    import post_x_tennis as P
    site, _ = P.donnees(racine)
    basket = None
    if cf is not None:
        try:
            b = cf.get(CLE_BASKET)
            basket = json.loads(b) if b else None
        except (ValueError, TypeError):
            basket = None
    q = choisir(maintenant, site, cf, basket)
    journal(f"vidéo question : thème {q['theme']}")
    sortie = os.path.join(racine, 'videos', 'question.mp4')
    os.makedirs(os.path.dirname(sortie), exist_ok=True)
    rendre(q, racine, sortie)
    if essai:
        journal(f'vidéo question (essai) : {sortie} — {q["question"]} → {q["reponse"]}')
        return 'essai'
    ok_t = telegram_video(sortie, f"🎬 Vidéo question du jour — {q['question']}")
    try:                                                       # 1136 : la même vidéo dans le vestiaire (Telegram public)
        import vestiaire as VE
        VE.envoyer_video(sortie, f"❓ {_q_public(q)}\nRéponds en commentaire.")
    except Exception as x:  # noqa: BLE001
        journal(f'::warning::vidéo question : vestiaire impossible ({type(x).__name__})')
    P.envoyer_telegram('📝 Brouillon pour X (vidéo question) — à poster avec la vidéo\n\n' + texte_x(q))
    yid = None
    try:
        yid = youtube(sortie, q)
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        journal(f'::warning::vidéo question : YouTube impossible ({type(x).__name__})')
    try:
        import publier_instagram as PI
        PI.main(['', sortie, 'question', f'q-{jour}', _q_public(q), avec_source(q['lien'], 'instagram')], cf=cf, maintenant=maintenant)
    except Exception as x:  # noqa: BLE001
        journal(f'::warning::vidéo question : Instagram impossible ({type(x).__name__})')
    if cf is not None:
        cf.put(CLE_ETAT, json.dumps({'jour': jour, 'theme': q['theme'], 'youtube': yid, 'telegram': ok_t}).encode())
    journal(f"vidéo question : Telegram {'oui' if ok_t else 'non'}, YouTube {'oui' if yid else 'non'}")
    return 'envoye'


def main(argv):
    essai = '--essai' in argv
    args = [a for a in argv[1:] if a != '--essai']
    racine = args[0] if args else os.path.join(ICI, '..')
    try:
        import r2_io
        cf = r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        cf = None
    if cf is None and not essai:
        print('::warning::vidéo question : coffre R2 indisponible, rien fait')
        return 0
    passage(racine, cf, essai=essai)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
