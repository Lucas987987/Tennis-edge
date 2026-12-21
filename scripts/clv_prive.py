#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
clv_prive.py — 1109 (21/12/2026, Lucas : « enlève du dépôt les cotes Pinnacle publiques ») : LES COURBES COMPLÈTES DU
BOOK DE RÉFÉRENCE (clv_history/clv_history_AAAA-MM[_n].jsonl, écrites par scripts/fetch_clv.py via scripts/clv_store.py)
QUITTENT LE DÉPÔT PUBLIC. Le coffre R2 privé fait foi ; git n'en reçoit plus aucune copie (.gitignore : /clv_history/).

Même esprit que les autres familles privées (scripts/partitions_privees.py, scripts/courbes_privees.py, paquets
1057-1058), adapté à des partitions MENSUELLES (rotation _2, _3… au-delà de 8 Mo, voir clv_store.py) rangées dans
leur propre dossier :

  Clé au coffre   prive/clv_history/<nom du fichier> (partitions + MIGRATION.json d'origine, tels quels).
  Marqueur        prive/clv_history/_migration_1109.json — posé par scripts/coffre_clv_1109.py une fois TOUT
                  l'historique git recopié et vérifié (sha256, lignes). Tant qu'il manque, aucun rédacteur n'écrit au
                  coffre : une ligne neuve envoyée avant l'historique changerait l'ordre des lignes (les lecteurs
                  gardent « le dernier gagnant » par match).
  Lecteurs        tirer : rapatrie toutes les partitions dans clv_history/ (dossier ignoré par git, exclu aussi par
                  .git/info/exclude sur le runner) ; les scripts lisent comme avant (clv_store, clv_source, glob).
                  Coffre absent : rien n'est rapatrié, les lecteurs voient un historique vide (repli prévu partout :
                  clv_store.exists() faux) et le journal l'annonce (::warning::).
  Rédacteurs      tirer --ecrivain au début (sortie 1 si le coffre est injoignable, incomplet ou sans marqueur : la
                  collecte est sautée, rien n'est perdu, reprise au passage suivant), puis envoyer après l'écriture :
                  chaque partition changée depuis le tirage est FUSIONNÉE dans la copie du coffre (ajout seul : la
                  version du coffre, puis les lignes locales qu'elle n'a pas), écriture CONDITIONNELLE
                  (If-Match / If-None-Match) reprise jusqu'à 5 fois, puis RELECTURE : chaque ligne locale doit y être.
                  envoyer --remplacer (réparateurs manuels clean_clv_metrics / repair_curve_sides, qui RÉÉCRIVENT des
                  lignes) : la partition du coffre est remplacée seulement si elle n'a pas bougé depuis le tirage
                  (sinon échec, job rouge, rien d'écrasé ; relancer).
                  Sortie 1 si une partition n'a pas pu être sauvegardée (le job s'arrête avant d'envoyer closing_lines :
                  les matchs restent « à faire » et seront redemandés).

Journaux d'Actions publics : des NOMBRES seulement — jamais un nom de fichier, une cote, un book ni un joueur.

Usage : python scripts/clv_prive.py tirer [--ecrivain] | envoyer [--remplacer] | etat
"""
import hashlib
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import r2_io  # noqa: E402

DOSSIER = 'clv_history'
PREFIXE = 'prive/clv_history/'                      # même racine « prive/ » que scripts/coffre.py
MARQUEUR = '_migration_1109.json'                   # sous PREFIXE ; posé par scripts/coffre_clv_1109.py
ANNEXES = ('MIGRATION.json',)                       # fichiers rangés tels quels (la vérification d'origine)
PARTITION = re.compile(r'^clv_history_(\d{4}-\d{2})(?:_(\d+))?\.jsonl$')   # même règle que clv_store._NAME
VU = '.coffre_vu.json'                              # dans DOSSIER (ignoré par git) : versions du coffre tirées ici
EXCLUSIONS = ('/clv_history/', '/clv_history.jsonl')
ESSAIS = 5


def _sha(data):
    return hashlib.sha256(data or b'').hexdigest()


def _lire(p):
    try:
        with open(p, 'rb') as f:
            return f.read()
    except OSError:
        return None


def est_partition(nom):
    return bool(PARTITION.match(os.path.basename(nom)))


def est_fichier(nom):
    nom = os.path.basename(nom)
    return est_partition(nom) or nom in ANNEXES


def cle(nom):
    return PREFIXE + os.path.basename(nom)


def ordre(nom):
    """Ordre d'écriture de clv_store : (mois, numéro de rotation)."""
    m = PARTITION.match(os.path.basename(nom))
    return (m.group(1), int(m.group(2) or 1)) if m else ('', 0)


def lignes(octets):
    return [x for x in (octets or b'').split(b'\n') if x.strip()]


def fusion(distant, local):
    """Ajout seul : la version du coffre, puis les lignes locales qu'elle n'a pas (jamais plus courte que distant)."""
    if distant is None:
        return local
    if local is None or local == distant or distant.startswith(local):
        return distant
    if local.startswith(distant):
        return local
    vues = set(distant.splitlines())
    ajout = [x for x in local.splitlines() if x.strip() and x not in vues]
    tete = distant if distant.endswith(b'\n') or not distant else distant + b'\n'
    return tete + b''.join(x + b'\n' for x in ajout)


def manquantes(ref, octets):
    """Lignes de octets absentes de ref."""
    vues = set(lignes(ref))
    return [x for x in lignes(octets) if x not in vues]


def _chemin(racine, nom):
    return os.path.join(racine, DOSSIER, os.path.basename(nom))


def locaux(racine='.'):
    d = os.path.join(racine, DOSSIER)
    noms = [n for n in (os.listdir(d) if os.path.isdir(d) else []) if est_partition(n)]
    return sorted(noms, key=ordre)


# ── état local du runner (jamais publié : le dossier entier est ignoré par git) ──────────────────────────────────────
def lire_vu(racine='.'):
    try:
        with open(os.path.join(racine, DOSSIER, VU), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def ecrire_vu(racine, vu):
    try:
        r2_io._write_atomic(os.path.join(racine, DOSSIER, VU), json.dumps(vu, sort_keys=True).encode('utf-8'))
    except OSError:
        pass


def exclure(racine='.'):
    """Les fichiers rapatriés ne sont jamais republiés par ce runner (.git/info/exclude, jamais commité)."""
    p = os.path.join(racine, '.git', 'info', 'exclude')
    if not os.path.isdir(os.path.dirname(p)):
        return False
    deja = (_lire(p) or b'').decode('utf-8', 'replace').splitlines()
    manque = [e for e in EXCLUSIONS if e not in deja]
    if manque:
        with open(p, 'a', encoding='utf-8') as f:
            f.write('\n# courbes du book de référence au coffre privé (scripts/clv_prive.py)\n' + '\n'.join(manque) + '\n')
    return True


# ── coffre ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def liste_coffre(r2):
    """({nom: taille} des fichiers de la famille au coffre, marqueur présent ?)."""
    out, marque = {}, False
    for k, taille in r2.list(PREFIXE):
        n = k[len(PREFIXE):]
        if n == MARQUEUR:
            marque = True
        elif '/' not in n and est_fichier(n):
            out[n] = int(taille or 0)
    return out, marque


def marqueur(r2):
    """Contenu du marqueur de migration (dict) ou None."""
    got = r2.get(PREFIXE + MARQUEUR)
    if got is None:
        return None
    try:
        d = json.loads(got.decode('utf-8'))
        return d if isinstance(d, dict) else None
    except ValueError:
        return None


def tirer(r2, racine='.'):
    """Rapatrie dans clv_history/ chaque fichier du coffre. Une copie locale d'une partition est FUSIONNÉE (jamais une
    ligne locale perdue) ; MIGRATION.json : la copie du coffre fait foi. Rend {'coffre', 'telecharges', 'gardes',
    'echecs', 'marqueur'}."""
    st = {'coffre': 0, 'telecharges': 0, 'gardes': 0, 'echecs': 0, 'marqueur': False}
    os.makedirs(os.path.join(racine, DOSSIER), exist_ok=True)
    exclure(racine)
    if r2 is None:
        return st
    try:
        liste, st['marqueur'] = liste_coffre(r2)
    except Exception:  # noqa: BLE001 — coffre indisponible : copies locales seulement
        st['echecs'] += 1
        return st
    vu = lire_vu(racine)
    for nom in sorted(liste, key=lambda n: (not est_partition(n), ordre(n), n)):
        p = _chemin(racine, nom)
        local = _lire(p)
        v = vu.get(nom) or {}
        if local is not None and v.get('taille') == liste[nom] and _sha(local) == v.get('sha256'):
            st['gardes'] += 1                          # déjà tirée dans ce job, inchangée des deux côtés
            st['coffre'] += 1
            continue
        try:
            got = r2.get_with_etag(cle(nom))
        except Exception:  # noqa: BLE001
            st['echecs'] += 1
            continue
        if got is None:
            st['echecs'] += 1
            continue
        distant = got[0]
        neuf = fusion(distant, local) if est_partition(nom) else distant
        if neuf != local:
            r2_io._write_atomic(p, neuf)
            st['telecharges'] += 1
        vu[nom] = {'taille': len(distant), 'sha256': _sha(distant), 'etag': got[1]}
        st['coffre'] += 1
    ecrire_vu(racine, vu)
    return st


def envoyer_un(r2, nom, data):
    """Ajout seul : fusionne data dans la copie du coffre (écriture conditionnelle), puis RELIT. Rend (ok, (octets,
    etag) du coffre). Jamais d'exception."""
    k = cle(nom)
    try:
        for _ in range(ESSAIS):
            got = r2.get_with_etag(k)
            cible = fusion(got[0] if got else None, data)
            if got is not None and cible == got[0]:
                break
            try:
                r2.put(k, cible, create_only=got is None, if_match=got[1] if got else None,
                       content_type='application/x-ndjson')
                break
            except r2_io.PreconditionFailed:
                continue
        else:
            return False, None
        got = r2.get_with_etag(k)                     # relecture : chaque ligne locale doit y être
        if got is None or manquantes(got[0], data):
            return False, None
        return True, got
    except Exception:  # noqa: BLE001
        return False, None


def remplacer_un(r2, nom, data, vu_nom):
    """Réparateurs : remplace la partition du coffre si elle n'a pas bougé depuis le tirage (empreinte notée). Rend
    (ok, (octets, etag))."""
    k = cle(nom)
    try:
        got = r2.get_with_etag(k)
        if got is not None and _sha(got[0]) != (vu_nom or {}).get('sha256'):
            return False, None                        # écrite par un autre run depuis le tirage : rien d'écrasé
        if got is None or got[0] != data:
            r2.put(k, data, create_only=got is None, if_match=got[1] if got else None,
                   content_type='application/x-ndjson')
        got = r2.get_with_etag(k)
        if got is None or got[0] != data:
            return False, None
        return True, got
    except Exception:  # noqa: BLE001 — PreconditionFailed compris : un autre run a écrit entre-temps
        return False, None


def envoyer(r2, racine='.', remplacer=False):
    """Fin de passage d'un rédacteur : chaque partition changée depuis le tirage part au coffre. Rend (code, bilan) —
    code 1 si une partition de ce passage n'est pas sauvegardée."""
    vu = lire_vu(racine)
    st = {'envoyes': 0, 'inchanges': 0, 'echecs': 0}
    changes = []
    for nom in locaux(racine):
        data = _lire(_chemin(racine, nom)) or b''
        if _sha(data) == (vu.get(nom) or {}).get('sha256'):
            st['inchanges'] += 1
        else:
            changes.append((nom, data))
    if not changes:
        return 0, st
    if r2 is None:
        st['echecs'] = len(changes)
        return 1, st
    try:
        marque = liste_coffre(r2)[1]
    except Exception:  # noqa: BLE001
        marque = False
    if not marque:                                    # avant la migration vérifiée : jamais d'écriture (ordre des lignes)
        st['echecs'] = len(changes)
        return 1, st
    for nom, data in changes:
        ok, got = (remplacer_un(r2, nom, data, vu.get(nom)) if remplacer else envoyer_un(r2, nom, data))
        if ok:
            st['envoyes'] += 1
            vu[nom] = {'taille': len(got[0]), 'sha256': _sha(got[0]), 'etag': got[1]}
        else:
            st['echecs'] += 1
    ecrire_vu(racine, vu)
    return (1 if st['echecs'] else 0), st


def etat(r2, racine='.'):
    liste, marque = liste_coffre(r2) if r2 is not None else ({}, False)
    return {'coffre': len(liste), 'octets_coffre': sum(liste.values()), 'marqueur': marque,
            'locaux': len(locaux(racine))}


# ── ligne de commande (des nombres seulement) ────────────────────────────────────────────────────────────────────────
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    action = argv[0] if argv else ''
    if action not in ('tirer', 'envoyer', 'etat'):
        print(__doc__)
        return 2
    r2 = r2_io.client(quiet=True)
    if action == 'etat':
        e = etat(r2)
        print(f"Courbes CLV{'' if r2 else ' (R2 absent)'} : {e['coffre']} fichier(s) au coffre "
              f"({e['octets_coffre'] / 1e6:.1f} Mo), {e['locaux']} partition(s) sur ce runner, "
              f"marqueur de migration {'posé' if e['marqueur'] else 'absent'}")
        return 0
    if action == 'tirer':
        ecrivain = '--ecrivain' in argv
        st = tirer(r2, '.')
        print(f"Courbes CLV{'' if r2 else ' (R2 absent)'} : {st['coffre']} fichier(s) du coffre, "
              f"{st['telecharges']} écrit(s) sur ce runner, {st['gardes']} déjà à jour, {st['echecs']} échec(s), "
              f"marqueur {'posé' if st['marqueur'] else 'absent'}")
        if r2 is None or st['echecs'] or not st['marqueur']:
            print("::warning::courbes CLV : coffre R2 indisponible, incomplet ou pas encore migré — lecture partielle")
            if ecrivain:
                print("::warning::courbes CLV : collecte sautée à ce passage (rien n'est perdu, reprise au passage suivant)")
                return 1
        return 0
    code, st = envoyer(r2, '.', remplacer='--remplacer' in argv)
    print(f"Courbes CLV{'' if r2 else ' (R2 absent)'} : {st['envoyes']} partition(s) envoyée(s) et vérifiée(s) au "
          f"coffre, {st['inchanges']} inchangée(s), {st['echecs']} échec(s)")
    if code:
        print(f"::error::courbes CLV : {st['echecs']} partition(s) de ce passage NON sauvegardée(s) au coffre — rien "
              f"n'est écrasé ; les étapes suivantes sont sautées, reprise au passage suivant")
    return code


if __name__ == '__main__':
    sys.exit(main())
