#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
coffre_releves_1111.py — 1111 (22/12/2026, Lucas : « retire les autres relevés ») : MIGRATION SANS PERTE de nos relevés
encore présents dans le dépôt public vers le coffre R2 privé (familles et clés : scripts/releves_prives.py). Même
méthode que le paquet 1109 (scripts/coffre_clv_1109.py).

Le paquet 1111 retire ces fichiers du dépôt au moment où il est appliqué (SUPPRIMER_1111.txt). Ils sont donc lus dans
l'HISTORIQUE GIT : pour chaque famille, le dernier commit qui touche ses chemins (git log -1 -- …) — s'il ne les
contient plus (c'est le commit qui les a retirés), son parent ; le parent du dernier retrait et HEAD (s'ils y sont
encore ou de nouveau) sont lus aussi et FUSIONNÉS pour les fichiers en ajout seul (aucune ligne perdue). Chaque chemin de
l'inventaire (releves_prives.AVANT_1111) doit être retrouvé, sinon la famille échoue (extrait trop court ?).

Pour chaque fichier :
  1. envoi au coffre sous la clé de sa famille :
       partitions (courbes, derives, pm_ticks, reliques, alertes) : FUSION par lignes avec la copie du coffre (qui peut
       déjà être plus longue : copies R2 des collecteurs), écriture conditionnelle ; manifestes hist et pm mis à jour ;
       alertes : les copies « chaudes » (chaud/journaux/odds_alerts_log/…, scripts/journaux_chauds.py), qui peuvent avoir
       jusqu'à 2 h de lignes de plus que la photo git, sont fusionnées aussi ; MIGRATION.json posé s'il manque ;
       fichiers entiers (csv, json, md) : créés s'ils manquent ; si le coffre a déjà une AUTRE version (son rédacteur
       l'y envoie depuis le paquet 352 : book_lag, calibration), elle est gardée et la version du dépôt est rangée à
       part (prive/releves_1111/depot/<chemin>) ; un journal .jsonl est fusionné par lignes ;
  2. RELECTURE : la copie du coffre doit être identique au contenu git (sha256 et nombre de lignes égaux), ou le
     prolonger, ou contenir toutes ses lignes ; sinon échec.
Si tout est vérifié pour une famille : MARQUEUR prive/releves_1111/_migration_<famille>.json (empreintes git et coffre
de chaque fichier, statuts). Sans ce marqueur, aucun rédacteur de la famille n'écrit (scripts/releves_prives.py).

pin_cotes (même paquet) : le champ quitte les anciens journaux de pronostics (simulateur/pronostics_log.jsonl : 81
lignes ; simulateur/journal_pronostics/2026-10-22 … 26.jsonl.gz : 1 661 lignes) ; seule cette clé change, le reste de
chaque ligne est identique octet pour octet. Avant cela : copie de sûreté au coffre, comme 1109 (prive/pin_cotes/) —
les fichiers d'origine tels quels (prive/releves_1111/pin_cotes/originaux/<chemin>, sha256 vérifié) et les valeurs
ligne par ligne (prive/pin_cotes/pin_cotes_1111.json). Contrôle de preuve (journaux en ajout seul, leur date dans git
fait foi) : chaque ligne de HEAD doit être la ligne d'origine sans la clé pin_cotes (nombres au marqueur).

IDEMPOTENT : relancé, il relit l'historique git ; si le marqueur décrit déjà ces mêmes contenus (sha256 git), rien
n'est téléchargé ni réécrit. --verifier : relecture complète du coffre quand même. --famille a,b : seulement celles-là.
Journal d'Actions public : des NOMBRES seulement (lancé par scripts/discret.py).

Usage : python scripts/coffre_releves_1111.py migrer [--verifier] [--famille a,b] [--racine R]
"""
import datetime as dt
import gzip
import hashlib
import json
import re
import subprocess
import sys
import os

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import r2_io  # noqa: E402
import releves_prives as RP  # noqa: E402

PAQUET = 1111
CHAUD = 'chaud/journaux/'                              # scripts/journaux_chauds.py (PREFIXE)
DEPOT = RP.PREFIXE + 'depot/'                          # version du dépôt quand le coffre en a une autre (fichiers entiers)
PIN_ORIGINAUX = RP.PREFIXE + 'pin_cotes/originaux/'
CLE_PIN = 'prive/pin_cotes/pin_cotes_1111.json'
FICHIERS_PIN = ('simulateur/pronostics_log.jsonl',) + tuple(
    f'simulateur/journal_pronostics/2026-10-{j}.jsonl.gz' for j in (22, 23, 24, 25, 26))
_PIN_VALEUR = re.compile(rb'"pin_cotes"\s*:\s*[\[{0-9-]')


def _sha(data):
    return hashlib.sha256(data or b'').hexdigest()


def _git(racine, *args):
    r = subprocess.run(['git', '-C', racine, *args], capture_output=True)
    if r.returncode:
        raise RuntimeError('git ' + args[0])
    return r.stdout


def _arbre(racine, commit, fam):
    """Chemins de la famille présents au commit donné."""
    try:
        sortie = _git(racine, 'ls-tree', '-r', '--name-only', commit, '--', *RP.chemins_git(fam))
    except RuntimeError:
        return []
    return [p for p in sortie.decode('utf-8', 'replace').splitlines() if RP.famille_de(p) == fam]


def _un(racine, args, chemins):
    try:
        return _git(racine, 'log', '-1', '--format=%H', *args, '--', *chemins).decode().strip()
    except RuntimeError:
        return ''


def _verifie(racine, c):
    try:
        return _git(racine, 'rev-parse', '--verify', '-q', c + '^{commit}').decode().strip()
    except RuntimeError:
        return ''


def commits_sources(racine, fam):
    """Commits dont le contenu de la famille est à recopier (le premier fait la base). Peut être vide."""
    chemins = RP.chemins_git(fam)
    out = []
    dernier = _un(racine, [], chemins)
    if dernier:
        out.append(dernier if _arbre(racine, dernier, fam) else dernier + '^')
    retrait = _un(racine, ['--diff-filter=D'], chemins)
    if retrait:
        out.append(retrait + '^')
    if _arbre(racine, 'HEAD', fam):
        out.append('HEAD')
    vus, res = set(), []
    for c in out:
        sha = _verifie(racine, c)
        if sha and sha not in vus and _arbre(racine, sha, fam):
            vus.add(sha)
            res.append(sha)
    return res


def _ajout_seul(chemin):
    spec = RP.FAMILLES[RP.famille_de(chemin)]
    nom = os.path.basename(chemin)
    if spec['type'] in ('parties', 'figes'):
        return True
    if spec['type'] == 'dossier':
        return nom not in spec['annexes']
    return RP.est_jsonl(chemin)


def versions_git(racine, fam, inventaire=None):
    """({chemin: octets}, [commits], [chemins de l'inventaire introuvables])."""
    commits = commits_sources(racine, fam)
    out = {}
    for c in commits:
        for p in _arbre(racine, c, fam):
            data = _git(racine, 'cat-file', 'blob', f'{c}:{p}')
            if p not in out:
                out[p] = data
            elif _ajout_seul(p):
                out[p] = RP.fusion(p, out[p], data)
    manquants = []
    inventaire = RP.AVANT_1111 if inventaire is None else inventaire
    for p in sorted(x for x in inventaire if RP.famille_de(x) == fam and x not in out):
        c = _un(racine, [], [p])                       # retiré à part : le dernier commit qui le contient
        if c and not _arbre_a(racine, c, p):
            c = c + '^'
        sha = _verifie(racine, c) if c else ''
        try:
            out[p] = _git(racine, 'cat-file', 'blob', f'{sha}:{p}') if sha else None
        except RuntimeError:
            out[p] = None
        if out[p] is None:
            out.pop(p)
            manquants.append(p)
        elif sha not in commits:
            commits.append(sha)
    return out, commits, manquants


def _arbre_a(racine, commit, chemin):
    try:
        return bool(_git(racine, 'ls-tree', '--name-only', commit, '--', chemin).strip())
    except RuntimeError:
        return False


def _nb_lignes(nom, data):
    return len(RP.lignes(nom, data))


def _statut(nom, git, coffre):
    if coffre is None:
        return 'echec'
    if coffre == git:
        return 'identique'
    if coffre.startswith(git) and (nom.endswith('.gz') or not git or git.endswith(b'\n')):
        return 'prolonge'
    try:
        if not RP.manquantes(nom, coffre, git):
            return 'fusionne'
    except Exception:  # noqa: BLE001 — copie illisible
        return 'echec'
    return 'echec'


def cle_de(chemin):
    fam = RP.famille_de(chemin)
    spec = RP.FAMILLES[fam]
    if spec['type'] == 'entiers':
        return RP.cle_entier(chemin)
    return spec['prefixe'] + os.path.basename(chemin)


def _envoyer_entier(r2, chemin, data):
    """(statut, octets du coffre) pour un fichier réécrit (csv, json, md)."""
    k = cle_de(chemin)
    got = r2.get_with_etag(k)
    if got is None:
        try:
            r2.put(k, data, create_only=True, content_type=RP._type(chemin))
        except r2_io.PreconditionFailed:
            pass
        got = r2.get_with_etag(k)
        if got is None:
            return 'echec', None
    if got[0] == data:
        return 'identique', got[0]
    k2 = DEPOT + chemin                               # le coffre a une autre version (son rédacteur) : elle reste
    try:
        deja = r2.get(k2)
        if deja != data:
            if deja is not None:
                k2 = f'{k2}.{_sha(data)[:12]}'
            r2.put(k2, data, content_type=RP._type(chemin))
        ok = r2.get(k2) == data
    except Exception:  # noqa: BLE001
        ok = False
    return ('garde_coffre' if ok else 'echec'), got[0]


def _deja_fait(marque, versions):
    if not marque or marque.get('paquet') != PAQUET:
        return False
    f = marque.get('fichiers') or {}
    return set(f) == set(versions) and all((f.get(p) or {}).get('sha256_git') == _sha(d) for p, d in versions.items())


def _ecrire_marqueur(r2, fam, doc):
    corps = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True).encode('utf-8')
    try:
        r2.put(RP.cle_marqueur(fam), corps, content_type='application/json')
        return r2.get(RP.cle_marqueur(fam)) == corps
    except Exception:  # noqa: BLE001
        return False


def _chaud_alertes(r2, fam, versions, st):
    """Lignes des copies chaudes (journaux_chauds) absentes du coffre : fusionnées. Rend le nombre d'échecs."""
    spec = RP.FAMILLES[fam]
    pre = CHAUD + spec['dossier'] + '/'
    echecs = 0
    try:
        noms = [k[len(pre):] for k, _ in r2.list(pre) if spec['regex'].match(k[len(pre):])]
    except Exception:  # noqa: BLE001
        return 1
    for n in sorted(noms):
        data = r2.get(pre + n)
        if not data:
            continue
        avant = r2.get(spec['prefixe'] + n)
        ok, v, _ = RP.envoyer_ajout(r2, spec['prefixe'] + n, n, data)
        if not ok:
            echecs += 1
            continue
        st['lignes_chaudes'] += max(0, _nb_lignes(n, v) - _nb_lignes(n, avant))
    return echecs


def controle_migration_json(versions, fam):
    """Contrôle contre MIGRATION.json (git) comme en 1109 : partitions d'origine (préfixes sha256) et ancien fichier."""
    spec = RP.FAMILLES[fam]
    res = {'present': False, 'listees': 0, 'conformes': 0, 'ancien_fichier': None}
    brut = versions.get(spec['dossier'] + '/MIGRATION.json')
    if not brut:
        return res
    try:
        m = json.loads(brut.decode('utf-8'))
    except ValueError:
        return res
    res['present'] = True
    for p in m.get('partitions') or []:
        res['listees'] += 1
        data = versions.get(spec['dossier'] + '/' + str(p.get('fichier'))) or b''
        tete = data[:int(p.get('octets') or 0)]
        if len(tete) == p.get('octets') and _sha(tete) == p.get('sha256') and tete.count(b'\n') == p.get('lignes'):
            res['conformes'] += 1
    taille = m.get('legacy_size')
    if taille:
        parts = sorted((p for p in versions if spec['regex'].match(os.path.basename(p))),
                       key=lambda p: (spec['regex'].match(os.path.basename(p)).group('mois'),
                                      int(spec['regex'].match(os.path.basename(p)).group(2) or 1)))
        tete = b''.join(versions[p] for p in parts)[:int(taille)]
        res['ancien_fichier'] = (len(tete) == taille and _sha(tete) == m.get('legacy_sha256')
                                 and tete.count(b'\n') == m.get('legacy_lignes'))
    return res


def migrer_famille(r2, fam, racine='.', verifier=False, maintenant=None, inventaire=None):
    """Rend (code, bilan). code 0 : tout est au coffre, vérifié, marqueur posé (ou déjà posé pour ces contenus)."""
    spec = RP.FAMILLES[fam]
    st = {'fichiers': 0, 'lignes_git': 0, 'octets_git': 0, 'identiques': 0, 'prolonges': 0, 'fusionnes': 0,
          'gardes_coffre': 0, 'echecs': 0, 'manquants': 0, 'deja': False, 'marqueur': False, 'commits': 0,
          'lignes_chaudes': 0}
    versions, commits, manquants = versions_git(racine, fam, inventaire)
    st.update(commits=len(commits), fichiers=len(versions), manquants=len(manquants),
              octets_git=sum(len(d) for d in versions.values()),
              lignes_git=sum(_nb_lignes(p, d) for p, d in versions.items()))
    if not versions:
        st['echecs'] = st['manquants'] or 1
        return 1, st
    marque = RP.marqueur(r2, fam)
    if not verifier and not manquants and _deja_fait(marque, versions):
        st['deja'] = st['marqueur'] = True
        return 0, st
    fichiers, maj = {}, {}
    for p in sorted(versions):
        data = versions[p]
        nom = os.path.basename(p)
        k = cle_de(p)
        if spec['type'] == 'entiers' and not RP.est_jsonl(p):
            statut, v = _envoyer_entier(r2, p, data)
        elif spec['type'] == 'dossier' and nom in spec['annexes']:
            try:                                       # MIGRATION.json : posé tel quel s'il manque, jamais écrasé
                if r2.get(k) is None:
                    r2.put(k, data, create_only=True, content_type='application/json')
                v = r2.get(k)
                statut = 'identique' if v == data else ('garde_coffre' if v is not None else 'echec')
            except Exception:  # noqa: BLE001
                statut, v = 'echec', None
        else:
            ok, v, etag = RP.envoyer_ajout(r2, k, nom, data)
            statut = _statut(nom, data, v) if ok else 'echec'
            man = spec.get('manifeste')
            if ok and man and r2_io.FAMILIES[man]['regex'].match(nom):
                maj[nom] = r2_io.entry_for(man, nom, v, etag, _nb_lignes(nom, v))
        cle_st = {'identique': 'identiques', 'prolonge': 'prolonges', 'fusionne': 'fusionnes',
                  'garde_coffre': 'gardes_coffre', 'echec': 'echecs'}[statut]
        st[cle_st] += 1
        fichiers[p] = {'cle': k, 'sha256_git': _sha(data), 'octets_git': len(data), 'lignes_git': _nb_lignes(nom, data),
                       'sha256_coffre': _sha(v) if v is not None else None,
                       'octets_coffre': len(v) if v is not None else None,
                       'lignes_coffre': _nb_lignes(nom, v) if v is not None else None, 'statut': statut}
    if maj:
        try:
            r2_io.save_manifest(r2, spec['manifeste'], maj)
        except Exception:  # noqa: BLE001
            st['echecs'] += 1
    controle = None
    if spec['type'] == 'dossier':
        st['echecs'] += _chaud_alertes(r2, fam, versions, st)
        controle = controle_migration_json(versions, fam)
    st['echecs'] += st['manquants']
    if st['echecs']:
        return 1, st
    doc = {'paquet': PAQUET, 'famille': fam,
           'le': (maintenant or dt.datetime.now(dt.timezone.utc)).isoformat(timespec='seconds'),
           'commits_sources': commits, 'fichiers': fichiers, 'lignes_git': st['lignes_git'],
           'octets_git': st['octets_git'], 'lignes_chaudes_ajoutees': st['lignes_chaudes'],
           'controle_migration_json': controle}
    st['marqueur'] = _ecrire_marqueur(r2, fam, doc)
    return (0 if st['marqueur'] else 1), st


# ── pin_cotes : copie de sûreté, puis contrôle de preuve ─────────────────────────────────────────────────────────────
def _texte(chemin, data):
    if data is None:
        return None
    return (gzip.decompress(data) if chemin.endswith('.gz') else data).decode('utf-8')


def source_pin(racine, chemin, profondeur=60):
    """(commit, octets) de la version la plus récente qui porte encore des valeurs pin_cotes, ou (None, None)."""
    try:
        commits = _git(racine, 'log', f'-n{profondeur}', '--format=%H', '--', chemin).decode().split()
    except RuntimeError:
        return None, None
    for c in commits:
        try:
            data = _git(racine, 'cat-file', 'blob', f'{c}:{chemin}')
        except RuntimeError:
            continue                                   # commit qui a retiré le fichier
        if _PIN_VALEUR.search(gzip.decompress(data) if chemin.endswith('.gz') else data):
            return c, data
    return None, None


def valeurs_pin(texte):
    """[[numéro de ligne, uid, pronostique_le, valeur]] des lignes à valeur pin_cotes non nulle."""
    out = []
    for i, l in enumerate(texte.split('\n')):
        if '"pin_cotes"' not in l:
            continue
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get('pin_cotes') is not None:
            out.append([i, r.get('uid'), r.get('pronostique_le'), r['pin_cotes']])
    return out


def controle_preuve(source_txt, tete_txt):
    """Chaque ligne de HEAD = la ligne d'origine sans la clé pin_cotes (lignes ajoutées après : permises)."""
    res = {'lignes_origine': 0, 'identiques_hors_cle': 0, 'differentes': 0, 'ajoutees_apres': 0, 'tete_avec_valeur': 0}
    a = [x for x in source_txt.split('\n')]
    b = [x for x in tete_txt.split('\n')]
    if a and a[-1] == '':
        a.pop()
    if b and b[-1] == '':
        b.pop()
    res['lignes_origine'] = len(a)
    for i, l in enumerate(a):
        attendu, _ = RP.retirer_pin_cotes_ligne(l)
        if i < len(b) and b[i] == attendu:
            res['identiques_hors_cle'] += 1
        else:
            res['differentes'] += 1
    res['ajoutees_apres'] = max(0, len(b) - len(a))
    res['tete_avec_valeur'] = len(valeurs_pin(tete_txt))
    return res


def migrer_pin_cotes(r2, racine='.', verifier=False, maintenant=None):
    st = {'fichiers': 0, 'valeurs': 0, 'copies': 0, 'echecs': 0, 'differentes': 0, 'deja': False, 'marqueur': False}
    marque = RP.marqueur(r2, 'pin_cotes')
    fichiers = {}
    try:
        ancien = json.loads((r2.get(CLE_PIN) or b'{}').decode('utf-8'))
    except Exception:  # noqa: BLE001
        ancien = {}
    doc_vals = dict(ancien.get('fichiers') or {})
    for chemin in FICHIERS_PIN:
        if not _un(racine, [], [chemin]):              # jamais dans ce dépôt : rien à sauver
            continue
        c, data = source_pin(racine, chemin)
        e = (marque or {}).get('fichiers', {}).get(chemin) if marque else None
        if data is None:
            if e and e.get('copie_verifiee'):          # déjà sauvé lors d'un passage précédent
                fichiers[chemin] = e
                st['fichiers'] += 1
                st['valeurs'] += int(e.get('valeurs') or 0)
                continue
            st['echecs'] += 1
            continue
        st['fichiers'] += 1
        if not verifier and e and e.get('sha256_origine') == _sha(data) and e.get('copie_verifiee'):
            fichiers[chemin] = e
            st['valeurs'] += int(e.get('valeurs') or 0)
            continue
        k = PIN_ORIGINAUX + chemin
        try:
            deja = r2.get(k)
            if deja is not None and deja != data:
                k = f'{k}.{_sha(data)[:12]}'
                deja = r2.get(k)
            if deja != data:
                r2.put(k, data, content_type='application/octet-stream')
            copie = r2.get(k) == data
        except Exception:  # noqa: BLE001
            copie = False
        st['copies'] += int(copie)
        src_txt = _texte(chemin, data)
        vals = valeurs_pin(src_txt)
        st['valeurs'] += len(vals)
        doc_vals[chemin] = vals
        try:
            tete = _texte(chemin, _git(racine, 'cat-file', 'blob', f'HEAD:{chemin}'))
        except RuntimeError:
            tete = None
        preuve = controle_preuve(src_txt, tete) if tete is not None else None
        if preuve:
            st['differentes'] += preuve['differentes']
        fichiers[chemin] = {'commit_origine': c, 'sha256_origine': _sha(data), 'octets_origine': len(data), 'cle': k,
                            'copie_verifiee': copie, 'valeurs': len(vals), 'preuve': preuve}
        if not copie:
            st['echecs'] += 1
    if doc_vals != (ancien.get('fichiers') or {}):
        corps = json.dumps({'paquet': PAQUET, 'source': 'anciens journaux des pronostics (champ retiré du dépôt public)',
                            'format': '[numéro de ligne, uid, pronostique_le, valeur]', 'fichiers': doc_vals},
                           ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        try:
            r2.put(CLE_PIN, corps, content_type='application/json')
            if r2.get(CLE_PIN) != corps:
                st['echecs'] += 1
        except Exception:  # noqa: BLE001
            st['echecs'] += 1
    if st['echecs']:
        return 1, st
    if marque and not verifier and marque.get('fichiers') == fichiers:
        st['deja'] = st['marqueur'] = True
        return 0, st
    doc = {'paquet': PAQUET, 'famille': 'pin_cotes',
           'le': (maintenant or dt.datetime.now(dt.timezone.utc)).isoformat(timespec='seconds'), 'fichiers': fichiers}
    st['marqueur'] = _ecrire_marqueur(r2, 'pin_cotes', doc)
    return (0 if st['marqueur'] else 1), st


ORDRE = ['reliques', 'alertes', 'backtest', 'money_flow', 'soft_openings', 'book_index', 'book_lag', 'calibration',
         'opening_value', 'drift', 'value_clv', 'pipeline_status', 'rapport_backtest', 'rapport_match_simule',
         'rapport_favori', 'derives', 'pm_ticks', 'courbes']


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] != 'migrer':
        print(__doc__)
        return 2
    racine = argv[argv.index('--racine') + 1] if '--racine' in argv[:-1] else '.'
    voulues = ORDRE + ['pin_cotes']
    if '--famille' in argv[:-1]:
        voulues = [x.strip() for x in argv[argv.index('--famille') + 1].split(',') if x.strip()]
        if not voulues or any(x not in ORDRE + ['pin_cotes'] for x in voulues):
            print(__doc__)
            return 2
    verifier = '--verifier' in argv
    r2 = r2_io.client(quiet=True)
    if r2 is None:
        print("::error::coffre R2 indisponible (secrets absents) — rien n'est migré, rien n'est perdu (historique git)")
        return 1
    code = 0
    for fam in voulues:
        if fam == 'pin_cotes':
            c, st = migrer_pin_cotes(r2, racine, verifier)
            print(f"Relevés pin_cotes : {st['fichiers']} fichier(s), {st['valeurs']} valeur(s) au coffre, {st['copies']} "
                  f"copie(s) d'origine vérifiée(s), {st['differentes']} ligne(s) qui diffèrent hors de la clé, "
                  f"{st['echecs']} échec(s) ; marqueur {'déjà posé' if st['deja'] else ('posé' if st['marqueur'] else 'NON posé')}")
            if st['differentes']:
                print(f"::warning::pin_cotes : {st['differentes']} ligne(s) des journaux diffèrent d'autre chose que la clé "
                      f"retirée (voir le marqueur au coffre)")
        else:
            try:
                c, st = migrer_famille(r2, fam, racine, verifier)
            except RuntimeError as e:
                print(f"::error::relevés {fam} : migration impossible ({e})")
                code = 1
                continue
            print(f"Relevés {fam} : {st['fichiers']} fichier(s) lus dans {st['commits']} commit(s) git "
                  f"({st['lignes_git']} lignes, {st['octets_git'] / 1e6:.1f} Mo)"
                  + (" — déjà migré et vérifié pour ces mêmes contenus" if st['deja'] else
                     f" ; {st['identiques']} identique(s), {st['prolonges']} prolongé(s), {st['fusionnes']} fusionné(s), "
                     f"{st['gardes_coffre']} gardé(s) au coffre (copie du dépôt à part), {st['lignes_chaudes']} ligne(s) "
                     f"chaude(s) ajoutée(s), {st['manquants']} introuvable(s), {st['echecs']} échec(s) ; marqueur "
                     f"{'posé' if st['marqueur'] else 'NON posé'}"))
        if c:
            print(f"::error::relevés {fam} : migration incomplète, marqueur non posé — relancer (rien n'est perdu : "
                  f"historique git)")
        code = max(code, c)
    return code


if __name__ == '__main__':
    sys.exit(main())
