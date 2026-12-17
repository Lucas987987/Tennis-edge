#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
archiver_vieux_mois.py — paquet 1014 (15/12/2026). LES VIEUX FICHIERS DE DONNÉES PARTENT AU COFFRE PRIVÉ (R2).

LA RÈGLE
  1. Seuls les fichiers des FAMILLES ci-dessous partent, jamais un autre. Une famille n'est dans cette table que si
     AUCUN script ne lit ses fichiers, ou si TOUS ses lecteurs ont le repli « absent localement → lu au coffre »
     (scripts/archive_io.py). Les dossiers lourds dont un lecteur relit tout sans repli sont dans LAISSES : ils restent
     au dépôt, et l'essai affiche leur poids pour qu'on sache ce qu'il resterait à gagner.
     Une famille à lecteurs nomme les workflows qui lancent ces lecteurs (workflows_lecteurs) : tant que l'un d'eux
     n'a pas l'étape « archive_io.py rapatrier » et l'index dans son extrait, la famille NE PART PAS (vérifié à
     chaque passage, dans les fichiers des workflows). Au 15/12/2026 : pronostic.yml est prêt, pages.yml pas encore
     (les relevés des sets et des jeux restent donc au dépôt ; rien n'y a l'âge de partir avant janvier 2027).
  2. Un fichier daté (semaine AAAA-Wss ou mois AAAA-MM dans son nom) part quand sa période est FINIE depuis plus de
     N mois (--mois, 2 par défaut : le 15/12, tout ce qui finit avant le 15/10). Une famille peut imposer un minimum
     de jours (jours_min). Les fichiers sans date d'une famille sans lecteur (vieux paquets .zip) partent tous.
  3. Seuls les fichiers SUIVIS par git comptent (git ls-files).
  4. Envoi vérifié AVANT tout retrait : le fichier est écrit au coffre sous prive/archive/<chemin du dépôt>, puis RELU
     depuis le coffre ; sa taille et sa somme SHA-256 doivent être celles du fichier local. Sinon il reste au dépôt.
     Un objet déjà présent au coffre avec un AUTRE contenu n'est jamais écrasé (le fichier reste au dépôt, signalé).
     Rien n'est jamais supprimé au coffre.
  5. Le retrait (git rm) se fait dans un second temps, sur la version la plus récente de main : un fichier qui a
     changé depuis l'envoi n'est pas retiré. Chaque fichier retiré est inscrit dans l'index archives_coffre.json
     (clé du coffre, taille, SHA-256, période, date) : c'est lui que lit archive_io.
  6. Retirer un fichier n'efface pas ses anciennes versions de l'historique git : le gain est sur ce que chaque run
     télécharge et sur la croissance à venir, pas sur le poids de l'historique. Aucune réécriture d'historique ici.
  7. Le journal ne montre que des chemins et des tailles.

Usage (workflow « Archiver les vieux mois au coffre ») :
  python scripts/archiver_vieux_mois.py --mois 2                     # essai : ce qui partirait, rien n'est touché
  python scripts/archiver_vieux_mois.py --mois 2 --reel --lot L.json # envoi vérifié ; L.json = fichiers vérifiés
  python scripts/archiver_vieux_mois.py --retirer L.json             # git rm des fichiers inchangés + index
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archive_io  # noqa: E402

MOIS_DEFAUT = 2

# lecteurs : qui lit ces fichiers, et pourquoi le retrait est sûr.
# 1057 (17/12/2026, Lucas : « passe les en privé ») : les relevés dérivés quittent git dès le premier passage de leur
# rédacteur (scripts/derives_prives.py, coffre prive/derives/) ; plus aucun n'étant suivi, la famille « derives »
# ci-dessous ne trouve plus rien à archiver (gardée pour un éventuel retour arrière, DERIVES_PRIVES=depot).
FAMILLES = [
    {'nom': 'derives',
     'regex': re.compile(r'^parts/hist_derives_(\d{4}-W\d{2})(?:_\d+)?\.jsonl(?:\.gz)?$'),
     # rattrapage_derives relit 60 jours de relevés pour ne pas redemander un match : jamais moins de 70 jours
     'jours_min': 70,
     'motif': 'parts/hist_derives_*', 'workflows_lecteurs': ('pages.yml', 'pronostic.yml'),
     'lecteurs': 'repli archive_io : scripts/bilan_derives.py, simulateur/etude_marches_derives.py (et carte_valeur '
                 'par lui) ; écrit par fetch_book_curves et rattrapage_derives (semaine en cours seulement)'},
    {'nom': 'courbes_racine',
     'regex': re.compile(r'^hist_(?:book|set1|set2)_(\d{4}-(?:W\d{2}|\d{2}))(?:_\d+)?\.jsonl(?:\.gz)?$'),
     'lecteurs': 'aucun : les lecteurs de courbes lisent parts/hist_*, jamais la racine'},
    {'nom': 'zips_racine',
     'regex': re.compile(r'^[^/]+\.zip$'), 'sans_date': True,
     'lecteurs': 'aucun : appliquer_paquet supprime le zip appliqué, ceux qui restent sont d\'anciens paquets'},
]

# (préfixe de chemin, pourquoi ça reste). L'essai affiche leur poids, et la part datée d'avant la limite.
LAISSES = [
    # 1058 (17/12/2026, Lucas : « passe entièrement en privé les courbes de prix des books ») : plus aucune courbe
    # suivie par git après le premier passage de fetch_book_curves (scripts/courbes_privees.py)
    ('parts/hist_book_', 'autre outil : coffre privé R2 (scripts/courbes_privees.py, et hist_r2.py pour les semaines closes)'),
    ('parts/hist_set1_', 'idem'),
    ('parts/hist_set2_', 'idem'),
    ('parts/pm_ticks_', 'autre outil : « Archive Ticks » chaque jour (7 jours gardés)'),
    ('parts/kx_ticks_', 'idem'),
    ('clv_history/', 'relu en entier par une trentaine de scripts (clv_store) et réécrit par deux réparateurs : pas de repli'),
    ('closing_lines/', 'relu en entier (closing_store) : pas de repli'),
    ('odds_alerts_log/', 'relu en entier (alerts_store) : pas de repli ; petit'),
    ('registres_marches/', 'relu en entier à chaque passage des deux collecteurs : pas de repli'),
    ('historique/', 'données d\'apprentissage relues en entier (Elo, profils, études)'),
    ('simulateur/journal_pronostics/', 'relu en entier par une trentaine de scripts du simulateur'),
    ('feuilles/', 'relu en entier (feuilles de match, classements)'),
    ('feuilles_points/', 'relu en entier'),
    ('resultats_itf/', 'relu en entier (Elo, identités, études)'),
    ('basket/', 'saisons relues en entier par le modèle basket'),
]

_DATE = re.compile(r'(\d{4})-(?:(\d{2})-(\d{2})|W(\d{2})|(\d{2}))(?!\d)')


def fin_periode(texte):
    """Dernier jour de la période d'un libellé AAAA-MM-JJ, AAAA-Wss ou AAAA-MM ; None si ce n'en est pas un."""
    m = _DATE.search(texte or '')
    if not m:
        return None
    a, mo, j, sem, mois = m.groups()
    try:
        if sem:
            return dt.date.fromisocalendar(int(a), int(sem), 7)
        if j:
            return dt.date(int(a), int(mo), int(j))
        suivant = dt.date(int(a) + (int(mois) == 12), int(mois) % 12 + 1, 1)
        return suivant - dt.timedelta(days=1)
    except ValueError:
        return None


def limite(aujourdhui, mois):
    """Le même jour, `mois` mois plus tôt (ramené au dernier jour du mois s'il n'existe pas)."""
    n = aujourdhui.year * 12 + aujourdhui.month - 1 - int(mois)
    a, m = divmod(n, 12)
    m += 1
    dernier = (dt.date(a + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(a, m, min(aujourdhui.day, dernier))


def prete(f, racine='.'):
    """Vrai si tous les workflows qui lancent les lecteurs de cette famille remplissent le cache d'archive et ont
    l'index dans leur extrait. Une famille sans lecteur est toujours prête."""
    for wf in f.get('workflows_lecteurs') or ():
        try:
            with open(os.path.join(racine, '.github', 'workflows', wf), encoding='utf-8') as fh:
                y = fh.read()
        except OSError:
            return False
        if f"archive_io.py rapatrier '{f['motif']}'" not in y or archive_io.INDEX not in y or 'scripts/archive_io.py' not in y:
            return False
    return True


def famille_de(chemin):
    for f in FAMILLES:
        m = f['regex'].match(chemin)
        if m:
            return f, (m.group(1) if m.groups() else None)
    return None, None


def a_archiver(chemin, aujourdhui, mois):
    """(famille, période) si ce fichier doit partir, sinon None."""
    f, periode = famille_de(chemin)
    if f is None:
        return None
    if f.get('sans_date'):
        return f['nom'], None
    fin = fin_periode(periode)
    if fin is None:
        return None
    lim = limite(aujourdhui, mois)
    if f.get('jours_min'):
        lim = min(lim, aujourdhui - dt.timedelta(days=f['jours_min']))
    return (f['nom'], periode) if fin < lim else None


def suivis(racine='.'):
    """Chemins suivis par git (avec des « / ») ; liste vide si git ne répond pas : rien ne part."""
    try:
        r = subprocess.run(['git', '-C', racine, 'ls-files', '-z'], capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    return [c for c in r.stdout.decode('utf-8', 'replace').split('\0') if c]


def _taille(racine, chemin):
    try:
        return os.path.getsize(os.path.join(racine, *chemin.split('/')))
    except OSError:
        return 0


def plan(racine='.', mois=MOIS_DEFAUT, aujourdhui=None, fichiers=None):
    """{'partent': [{chemin, octets, famille, periode}], 'laisses': [{prefixe, raison, octets, octets_vieux}]}."""
    aujourdhui = aujourdhui or dt.datetime.now(dt.timezone.utc).date()
    fichiers = suivis(racine) if fichiers is None else list(fichiers)
    lim = limite(aujourdhui, mois)
    partent, laisses = [], {p: {'prefixe': p, 'raison': r, 'octets': 0, 'octets_vieux': 0} for p, r in LAISSES}
    pretes = {f['nom']: prete(f, racine) for f in FAMILLES}
    for f in FAMILLES:
        if not pretes[f['nom']]:
            p_ = f['motif'].rstrip('*')
            laisses[p_] = {'prefixe': p_, 'octets': 0, 'octets_vieux': 0,
                           'raison': 'en attente : un workflow lecteur n\'a pas encore l\'étape « archive_io.py rapatrier » ('
                                     + ', '.join(f['workflows_lecteurs']) + ')'}
    for c in sorted(fichiers):
        if not os.path.isfile(os.path.join(racine, *c.split('/'))):
            continue
        quoi = a_archiver(c, aujourdhui, mois)
        if quoi and not pretes[quoi[0]]:
            quoi = None
        if quoi:
            partent.append({'chemin': c, 'octets': _taille(racine, c), 'famille': quoi[0], 'periode': quoi[1]})
            continue
        for p in laisses:
            if c.startswith(p):
                o = _taille(racine, c)
                laisses[p]['octets'] += o
                fin = fin_periode(c.rsplit('/', 1)[-1])
                if fin is not None and fin < lim:
                    laisses[p]['octets_vieux'] += o
                break
    return {'limite': lim.isoformat(), 'mois': int(mois), 'partent': partent,
            'laisses': [v for v in laisses.values() if v['octets']]}


def _mo(o):
    return f"{o / 1e6:8.1f} Mo"


def afficher(p, sortie=print):
    sortie(f"Limite : période finie avant le {p['limite']} ({p['mois']} mois).")
    sortie(f"Partiraient au coffre : {len(p['partent'])} fichier(s), {_mo(sum(x['octets'] for x in p['partent'])).strip()}")
    for x in p['partent']:
        sortie(f"  {_mo(x['octets'])}  {x['chemin']}")
    if p['laisses']:
        sortie('Restent au dépôt (un lecteur les relit en entier, ou un autre outil s\'en charge) :')
        for v in sorted(p['laisses'], key=lambda v: -v['octets']):
            sortie(f"  {_mo(v['octets'])}  {v['prefixe']:<32} dont {_mo(v['octets_vieux']).strip()} d'avant la limite — {v['raison']}")


def envoyer(p, coffre, racine='.', aujourdhui=None, sortie=print):
    """Envoie et VÉRIFIE chaque fichier du plan. Rend {chemin: entrée d'index} des seuls fichiers vérifiés."""
    aujourdhui = aujourdhui or dt.datetime.now(dt.timezone.utc).date()
    lot = {}
    for x in p['partent']:
        c = x['chemin']
        try:
            with open(os.path.join(racine, *c.split('/')), 'rb') as f:
                octets = f.read()
        except OSError:
            sortie(f"  illisible, laissé : {c}")
            continue
        k, somme = archive_io.cle(c), archive_io.sha256(octets)
        try:
            deja = coffre.get(k)
            if deja is not None and (len(deja) != len(octets) or archive_io.sha256(deja) != somme):
                sortie(f"::warning::déjà au coffre avec un autre contenu, laissé au dépôt : {c}")
                continue
            if deja is None:
                coffre.put(k, octets)
                relu = coffre.get(k)                                   # relu depuis le coffre, pas depuis la mémoire
                if relu is None or len(relu) != len(octets) or archive_io.sha256(relu) != somme:
                    sortie(f"::warning::relecture du coffre différente, laissé au dépôt : {c}")
                    continue
        except Exception as e:  # noqa: BLE001 — le nom de l'erreur seulement (jamais une adresse ni une clé)
            sortie(f"::warning::envoi impossible ({type(e).__name__}), laissé au dépôt : {c}")
            continue
        lot[c] = {'cle': k, 'octets': len(octets), 'sha256': somme, 'famille': x['famille'],
                  'periode': x['periode'], 'archive_le': aujourdhui.isoformat()}
        sortie(f"  vérifié au coffre {_mo(len(octets))}  {c}")
    return lot


def _git_rm(racine, chemin):
    r = subprocess.run(['git', '-C', racine, 'rm', '-q', '--', chemin], capture_output=True)
    return r.returncode == 0


def retirer(lot, racine='.', git_rm=_git_rm, sortie=print):
    """Retire du dépôt les fichiers du lot restés IDENTIQUES à ce qui est au coffre, et les inscrit à l'index.
    Rend le nombre d'octets retirés. Relançable : un fichier déjà retiré et déjà inscrit est simplement passé."""
    index = archive_io.charger_index(racine)
    gagne = 0
    for c in sorted(lot):
        e = lot[c]
        try:
            with open(os.path.join(racine, *c.split('/')), 'rb') as f:
                octets = f.read()
        except OSError:
            continue                                                   # déjà retiré (ou jamais là) : rien à faire
        if len(octets) != e['octets'] or archive_io.sha256(octets) != e['sha256']:
            sortie(f"  a changé depuis l'envoi, laissé au dépôt : {c}")
            continue
        if not git_rm(racine, c):
            sortie(f"  retrait refusé par git, laissé au dépôt : {c}")
            continue
        index['fichiers'][c] = e
        gagne += e['octets']
        sortie(f"  retiré du dépôt {_mo(e['octets'])}  {c}")
    if gagne:
        archive_io.ecrire_index(index, racine)
    return gagne


def _resume(lignes):
    chemin = os.environ.get('GITHUB_STEP_SUMMARY')
    if chemin:
        try:
            with open(chemin, 'a', encoding='utf-8') as f:
                f.write('\n'.join(lignes) + '\n')
        except OSError:
            pass


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--mois', default=str(MOIS_DEFAUT))
    ap.add_argument('--reel', action='store_true')
    ap.add_argument('--lot')
    ap.add_argument('--retirer')
    ap.add_argument('--racine', default='.')
    a = ap.parse_args(argv)
    if a.retirer:
        with open(a.retirer, encoding='utf-8') as f:
            lot = json.load(f)
        gagne = retirer(lot, a.racine)
        print(f"Retiré du dépôt : {gagne / 1e6:.1f} Mo")
        return 0
    try:
        mois = int(str(a.mois).strip())
    except ValueError:
        print("::error::« mois » doit être un nombre entier")
        return 2
    if mois < 1:
        print('::error::« mois » doit valoir 1 au moins (la période en cours ne part jamais)')
        return 2
    p = plan(a.racine, mois)
    lignes = []
    afficher(p, lignes.append)
    print('\n'.join(lignes))
    if not a.reel:
        print('ESSAI : rien n\'a été envoyé ni retiré.')
        _resume(['### Archive au coffre — essai', '```'] + lignes + ['```'])
        return 0
    import r2_io
    coffre = r2_io.client()
    if coffre is None:
        print('::error::coffre R2 indisponible : rien envoyé, rien retiré')
        return 1
    lot = envoyer(p, coffre, a.racine)
    if a.lot:
        with open(a.lot, 'w', encoding='utf-8') as f:
            json.dump(lot, f, ensure_ascii=False)
    total = sum(e['octets'] for e in lot.values())
    print(f"Vérifiés au coffre : {len(lot)} fichier(s) sur {len(p['partent'])}, {total / 1e6:.1f} Mo")
    _resume(['### Archive au coffre', f"{len(lot)} fichier(s) vérifié(s) au coffre, {total / 1e6:.1f} Mo à retirer du dépôt"])
    return 0


if __name__ == '__main__':
    sys.exit(main())
