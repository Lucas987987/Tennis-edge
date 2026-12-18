#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/raisons_absence.py — paquet 1075 (18/12/2026, Lucas : « les raisons d'absence NBA sont en anglais : N'ont pas
joué : … (left hamstring strain) »). LA RAISON D'UNE ABSENCE NBA, EN FRANÇAIS, à la génération des fichiers du site.

Deux sources, deux écritures :
  * la feuille ESPN (basket/nba/brut, colonne « absents ») : « LEFT HAMSTRING STRAIN », « SPRAINED RIGHT ANKLE »,
    « COACH'S DECISION », « SORE LOWER BACK »… ;
  * le rapport officiel des blessures (basket/nba/blessures) : « Injury/Illness - Left Hamstring Strain »,
    « G League - Two-Way », « Not With Team », « Rest », « Personal Reasons »…
traduire(texte) → (français, anglais) : le français construit correctement (« élongation à l'ischio-jambier gauche »,
« entorse de la cheville droite », « opération du genou droit »), et une version anglaise RECONSTRUITE à partir des
seuls mots reconnus (pour l'appli en anglais). Le texte d'origine n'est jamais recopié : une raison non reconnue
devient « blessure » (s'il s'agit visiblement d'une blessure) ou « absent ».
Aucun modèle, aucun calcul : seulement de l'affichage. Sans dépendance (stdlib).
"""
import re
import unicodedata

# ---------------------------------------------------------------------------------------- raisons entières (non médicales)
# motif sur le texte normalisé (minuscules, sans accents, ponctuation → espaces) → (français, anglais)
SPECIALES = (
    (r"^(dnp )?coach ?s decision$|^dnp cd$|^coach decision$", ("choix de l'entraîneur", "coach's decision")),
    (r"^(rest ?)+$|^resting$|^load management$", ('repos', 'rest')),
    (r"^personal( reasons?)?$|^family( reasons?)?$", ('raisons personnelles', 'personal reasons')),
    (r"^(suspended by (the )?league|league suspension|suspension|suspended)$", ('suspension', 'suspension')),
    (r"^suspended by (the )?team$|^team suspension$", ('suspendu par son équipe', 'suspended by the team')),
    (r"^not with (the )?team g league", ('envoyé en G League', 'G League assignment')),
    (r"^not with (the )?team", ("absent de l'équipe", 'not with the team')),
    (r"^g league two way$|^two way( contract)?$", ('G League (contrat two-way)', 'G League (two-way contract)')),
    (r"^g league( on)? assignment$|^g league$|^d league$", ('envoyé en G League', 'G League assignment')),
    (r"^ineligible( to play)?$", ('pas autorisé à jouer', 'ineligible to play')),
    (r"^health (and )?safety( protocols?)?$", ('protocole sanitaire', 'health and safety protocols')),
    (r"^concussion protocol$", ('protocole commotion cérébrale', 'concussion protocol')),
    (r"^concussion$", ('commotion cérébrale', 'concussion')),
    (r"^return to competition reconditioning$|^reconditioning$", ('remise en condition', 'reconditioning')),
    (r"^injury management$", ('gestion de blessure', 'injury management')),
    (r"^surgery rehab$", ('rééducation après une opération', 'post-surgery rehab')),
    (r"^trade( pending)?$|^traded$", ('transfert en cours', 'trade')),
    (r"^(n a |na |non covid |general |stomach |gastrointestinal |illness )*illness( non covid)?$|^virus$|^sick$|^non covid illness$",
     ('maladie', 'illness')),
    (r"^flu( like symptoms)?$", ('syndrome grippal', 'flu-like symptoms')),
    (r"^gastroenteritis$", ('gastro-entérite', 'gastroenteritis')),
    (r"^upper respiratory infection$|^respiratory infection$", ('infection respiratoire', 'respiratory infection')),
    (r"^migraine$|^migraines$|^headache$", ('migraine', 'migraine')),
    (r"^dental pain$", ('douleur dentaire', 'dental pain')),
    (r"^sports hernia$", ('pubalgie', 'sports hernia')),
    (r"^(lumbar )?dis[ck] herniation$", ('hernie discale', 'disc herniation')),
    (r"^injury illness$|^injury or illness$", ('blessure ou maladie', 'injury or illness')),
    (r"^(injured|injury)$", ('blessure', 'injury')),
    (r"^did not dress$|^inactive$|^dnp$|^dnd$|^$", ('absent', 'out')),
)
_SPECIALES = tuple((re.compile(a), b) for a, b in SPECIALES)
# mots de remplissage du rapport officiel, retirés avant de chercher une raison entière (« N/A; Concussion »,
# « Illness; Non-COVID related », « Not Available; Migraine »)
_REMPLISSAGE = re.compile(r'\b(n a|na|not available|non covid|covid|related|general|body|medical|management|evaluation|'
                          r'recovery|protocols)\b')
# mots-clés cherchés n'importe où, quand aucune partie du corps n'est nommée (« Illness; Respiratory issue »,
# « Right Lung; Pneumothorax », « Stomach; Virus ») → (français, anglais) ; le premier trouvé l'emporte
MOTS_CLES = (
    (r'concussion (like symptoms|protocol)|concussion protocol', ('protocole commotion cérébrale', 'concussion protocol')),
    (r'concussion', ('commotion cérébrale', 'concussion')),
    (r'sports hernia|(athletic )?pubalgia', ('pubalgie', 'sports hernia')),
    (r'cramps?|cramping', ('crampes', 'cramps')),
    (r'dehydration', ('déshydratation', 'dehydration')),
    (r'pneumothorax', ('pneumothorax', 'pneumothorax')),
    (r'append(icitis|ectomy)', ('appendicite', 'appendicitis')),
    (r'retinal detachment|retinal', ('décollement de la rétine', 'retinal detachment')),
    (r'migraines?|headaches?', ('migraine', 'migraine')),
    (r'dizziness|vertigo', ('vertiges', 'dizziness')),
    (r'food poisoning', ('intoxication alimentaire', 'food poisoning')),
    (r'gastroenteritis', ('gastro-entérite', 'gastroenteritis')),
    (r'respiratory', ('problème respiratoire', 'respiratory issue')),
    (r'flu|illness|ilness|virus|sick|congestion|stomach|cold|strep throat|pharyngitis|mononucleosis|asthma\w*|sinus\w*|'
     r'allergic reaction|fever', ('maladie', 'illness')),
    (r'dental', ('soins dentaires', 'dental care')),
    (r'family|personal', ('raisons personnelles', 'personal reasons')),
    (r'face ?mask', ('masque de protection au visage', 'face mask')),
)
_MOTS_CLES = tuple((re.compile(r'\b(?:' + a + r')\b'), b) for a, b in MOTS_CLES)

# --------------------------------------------------------------------------------------------------- parties du corps
# anglais → (français, genre de l'article : m / f / pm / pf, élision, genre de l'adjectif m / f, centrale, anglais)
# « centrale » : partie sans côté naturel (dos, cou…) → le côté s'écrit « , côté gauche ».
# Ordre : du plus précis au plus général (la première partie trouvée dans cet ordre l'emporte).
PARTIES = (
    ('plantar fascia', ('fascia plantaire', 'm', False, 'm', False, 'plantar fascia')),
    ('plantar plate', ('plaque plantaire', 'f', False, 'f', False, 'plantar plate')),
    ('achilles tendon', ("tendon d'Achille", 'm', False, 'm', False, 'Achilles tendon')),
    ('achilles', ("tendon d'Achille", 'm', False, 'm', False, 'Achilles tendon')),
    ('patellar tendon', ('tendon rotulien', 'm', False, 'm', False, 'patellar tendon')),
    ('patella tendon', ('tendon rotulien', 'm', False, 'm', False, 'patellar tendon')),
    ('hip flexor', ('fléchisseur de la hanche', 'm', False, 'f', False, 'hip flexor')),
    ('rotator cuff', ('coiffe des rotateurs', 'f', False, 'f', False, 'rotator cuff')),
    ('ac joint', ('articulation acromio-claviculaire', 'f', True, 'f', False, 'AC joint')),
    ('sciatic nerve', ('nerf sciatique', 'm', False, 'm', False, 'sciatic nerve')),
    ('cervical thoracic', ('haut du dos', 'm', False, 'm', True, 'upper back')),
    ('cervical spine', ('cervicales', 'pf', False, 'f', True, 'cervical spine')),
    ('upper back', ('haut du dos', 'm', False, 'm', True, 'upper back')),
    ('lower back', ('bas du dos', 'm', False, 'm', True, 'lower back')),
    ('low back', ('bas du dos', 'm', False, 'm', True, 'lower back')),
    ('lower leg', ('bas de la jambe', 'm', False, 'f', False, 'lower leg')),
    ('big toe', ('gros orteil', 'm', False, 'm', False, 'big toe')),
    ('great toe', ('gros orteil', 'm', False, 'm', False, 'big toe')),
    ('small toe', ('petit orteil', 'm', False, 'm', False, 'small toe')),
    ('upper trap', ('trapèze', 'm', False, 'm', False, 'trapezius')),
    ('posterior tibialis', ('tibial postérieur', 'm', False, 'm', False, 'posterior tibialis')),
    ('mid foot', ('médio-pied', 'm', False, 'm', False, 'midfoot')),
    ('5th metatarsal', ('cinquième métatarsien', 'm', False, 'm', False, 'fifth metatarsal')),
    ('fifth metatarsal', ('cinquième métatarsien', 'm', False, 'm', False, 'fifth metatarsal')),
    ('hamstrings', ('ischio-jambiers', 'pm', True, 'm', False, 'hamstrings')),
    ('hamstring', ('ischio-jambier', 'm', True, 'm', False, 'hamstring')),
    ('acl', ('ligament croisé antérieur', 'm', False, 'm', False, 'ACL')),
    ('mcl', ('ligament latéral interne', 'm', False, 'm', False, 'MCL')),
    ('meniscus', ('ménisque', 'm', False, 'm', False, 'meniscus')),
    ('meniscal', ('ménisque', 'm', False, 'm', False, 'meniscus')),
    ('navicular', ('os naviculaire', 'm', True, 'm', False, 'navicular')),
    ('lisfranc', ('articulation de Lisfranc', 'f', True, 'f', False, 'Lisfranc joint')),
    ('metatarsal', ('métatarsien', 'm', False, 'm', False, 'metatarsal')),
    ('metacarpal', ('métacarpe', 'm', False, 'm', False, 'metacarpal')),
    ('ankle', ('cheville', 'f', False, 'f', False, 'ankle')),
    ('knee', ('genou', 'm', False, 'm', False, 'knee')),
    ('calf', ('mollet', 'm', False, 'm', False, 'calf')),
    ('soleus', ('soléaire', 'm', False, 'm', False, 'soleus')),
    ('groin', ('aine', 'f', True, 'f', False, 'groin')),
    ('adductor', ('adducteur', 'm', True, 'm', False, 'adductor')),
    ('abductor', ('abducteur', 'm', True, 'm', False, 'abductor')),
    ('hip', ('hanche', 'f', False, 'f', False, 'hip')),
    ('back', ('dos', 'm', False, 'm', True, 'back')),
    ('lumbar', ('lombaires', 'pf', False, 'f', True, 'lumbar spine')),
    ('cervical', ('cervicales', 'pf', False, 'f', True, 'cervical spine')),
    ('neck', ('cou', 'm', False, 'm', True, 'neck')),
    ('shoulder', ('épaule', 'f', True, 'f', False, 'shoulder')),
    ('elbow', ('coude', 'm', False, 'm', False, 'elbow')),
    ('forearm', ('avant-bras', 'm', True, 'm', False, 'forearm')),
    ('triceps', ('triceps', 'm', False, 'm', False, 'triceps')),
    ('tricep', ('triceps', 'm', False, 'm', False, 'triceps')),
    ('biceps', ('biceps', 'm', False, 'm', False, 'biceps')),
    ('arm', ('bras', 'm', False, 'm', False, 'arm')),
    ('wrist', ('poignet', 'm', False, 'm', False, 'wrist')),
    ('hand', ('main', 'f', False, 'f', False, 'hand')),
    ('thumb', ('pouce', 'm', False, 'm', False, 'thumb')),
    ('finger', ('doigt', 'm', False, 'm', False, 'finger')),
    ('fingers', ('doigts', 'pm', False, 'm', False, 'fingers')),
    ('foot', ('pied', 'm', False, 'm', False, 'foot')),
    ('heel', ('talon', 'm', False, 'm', False, 'heel')),
    ('toe', ('orteil', 'm', True, 'm', False, 'toe')),
    ('quadriceps', ('quadriceps', 'm', False, 'm', False, 'quadriceps')),
    ('quad', ('quadriceps', 'm', False, 'm', False, 'quadriceps')),
    ('quadricep', ('quadriceps', 'm', False, 'm', False, 'quadriceps')),
    ('thigh', ('cuisse', 'f', False, 'f', False, 'thigh')),
    ('shin', ('tibia', 'm', False, 'm', False, 'shin')),
    ('tibia', ('tibia', 'm', False, 'm', False, 'tibia')),
    ('fibula', ('péroné', 'm', False, 'm', False, 'fibula')),
    ('patella', ('rotule', 'f', False, 'f', False, 'patella')),
    ('leg', ('jambe', 'f', False, 'f', False, 'leg')),
    ('glute', ('fessier', 'm', False, 'm', False, 'glute')),
    ('gluteus', ('fessier', 'm', False, 'm', False, 'glute')),
    ('oblique', ('oblique', 'm', True, 'm', False, 'oblique')),
    ('abdominal', ('abdominaux', 'pm', True, 'm', True, 'abdominal')),
    ('abdomen', ('abdominaux', 'pm', True, 'm', True, 'abdominal')),
    ('rib', ('gril costal', 'm', False, 'm', True, 'rib')),
    ('ribcage', ('gril costal', 'm', False, 'm', True, 'rib cage')),
    ('thoracic', ('haut du dos', 'm', False, 'm', True, 'upper back')),
    ('ischial tuberosity', ('ischion', 'm', True, 'm', False, 'ischial tuberosity')),
    ('ribs', ('gril costal', 'm', False, 'm', True, 'ribs')),
    ('pelvic', ('bassin', 'm', False, 'm', True, 'pelvis')),
    ('pelvis', ('bassin', 'm', False, 'm', True, 'pelvis')),
    ('tailbone', ('coccyx', 'm', False, 'm', True, 'tailbone')),
    ('chest', ('poitrine', 'f', False, 'f', True, 'chest')),
    ('nose', ('nez', 'm', False, 'm', True, 'nose')),
    ('nasal', ('nez', 'm', False, 'm', True, 'nose')),
    ('face', ('visage', 'm', False, 'm', True, 'face')),
    ('facial', ('visage', 'm', False, 'm', True, 'face')),
    ('jaw', ('mâchoire', 'f', False, 'f', True, 'jaw')),
    ('head', ('tête', 'f', False, 'f', True, 'head')),
    ('eye', ('œil', 'm', True, 'm', False, 'eye')),
    ('corneal', ('cornée', 'f', False, 'f', False, 'cornea')),
    ('tooth', ('dent', 'f', False, 'f', True, 'tooth')),
    ('ear', ('oreille', 'f', True, 'f', False, 'ear')),
    ('mouth', ('bouche', 'f', False, 'f', True, 'mouth')),
    ('sternum', ('sternum', 'm', False, 'm', True, 'sternum')),
    ('sacroiliac', ('articulation sacro-iliaque', 'f', True, 'f', False, 'sacroiliac joint')),
    ('midfoot', ('médio-pied', 'm', False, 'm', False, 'midfoot')),
    ('core', ('sangle abdominale', 'f', False, 'f', True, 'core')),
)
_PARTIES = tuple((re.compile(r'\b' + re.escape(k) + r'\b'), k, v) for k, v in PARTIES)

# ------------------------------------------------------------------------------------------------------ types de lésion
# motif anglais → (français, préposition « a » (au / à la / à l' / aux) ou « de » (du / de la / de l' / des), anglais)
# Ordre de priorité : la première trouvée l'emporte (« Contusion / Bone Bruise » → contusion ; « Repair / Surgery » → opération).
TYPES = (
    (r'patellofemoral pain syndrome', ('syndrome fémoro-patellaire', None, 'patellofemoral pain syndrome')),
    (r'plantar fasciitis', ('fasciite plantaire', 'a', 'plantar fasciitis')),
    (r'injury management', ("gestion d'une blessure", 'a', 'injury management')),
    (r'injury recovery', ('retour de blessure', 'a', 'injury recovery')),
    (r'stress fracture', ('fracture de fatigue', 'a', 'stress fracture')),
    (r'avulsion fracture', ('fracture par arrachement', 'a', 'avulsion fracture')),
    (r'stress reaction', ('réaction de stress osseux', 'a', 'stress reaction')),
    (r'bone bruise', ('contusion osseuse', 'a', 'bone bruise')),
    (r'bone edema|bone oedema', ('œdème osseux', 'a', 'bone edema')),
    (r'partially torn|partial tear', ('déchirure partielle', 'de', 'partial tear')),
    (r'surgery|repair|surgical', ('opération', 'de', 'surgery')),
    (r'arthroscopy', ('arthroscopie', 'de', 'arthroscopy')),
    (r'fracture[sd]?|broken', ('fracture', 'de', 'fracture')),
    (r'rupture[sd]?|ruptured', ('rupture', 'de', 'rupture')),
    (r'tear|torn', ('déchirure', 'de', 'tear')),
    (r'dislocation|dislocated', ('luxation', 'de', 'dislocation')),
    (r'subluxation', ('subluxation', 'de', 'subluxation')),
    (r'hyperextension|hyperextended', ('hyperextension', 'de', 'hyperextension')),
    (r'sprains?|sprained', ('entorse', 'de', 'sprain')),
    (r'strains?|strained|pulled', ('élongation', 'a', 'strain')),
    (r'contusions?|contused|bruise[sd]?', ('contusion', 'a', 'contusion')),
    (r'tendinitis|tendonitis', ('tendinite', 'de', 'tendinitis')),
    (r'tendinopathy|tendinosis|tendonopathy|tendonipathy', ('tendinopathie', 'de', 'tendinopathy')),
    (r'bursitis', ('bursite', 'de', 'bursitis')),
    (r'impingement', ('conflit articulaire', 'a', 'impingement')),
    (r'inflammation|inflamed', ('inflammation', 'de', 'inflammation')),
    (r'effusion', ('épanchement', 'a', 'effusion')),
    (r'swelling|swollen', ('gonflement', 'de', 'swelling')),
    (r'infection', ('infection', 'a', 'infection')),
    (r'irritation', ('irritation', 'de', 'irritation')),
    (r'abrasion|laceration', ('lésion', 'a', 'abrasion')),
    (r'spasms?', ('contractures', 'a', 'spasms')),
    (r'soreness|sore|pain', ('douleur', 'a', 'soreness')),
    (r'discomfort', ('gêne', 'a', 'discomfort')),
    (r'tightness|tight', ('tension', 'a', 'tightness')),
    (r'stiffness|stiff', ('raideur', 'a', 'stiffness')),
    (r'splint', ('attelle', 'a', 'splint')),
    (r'rehab(ilitation)?', ('rééducation', 'de', 'rehab')),
    (r'injury|injured', ('blessure', 'a', 'injury')),
)
_TYPES = tuple((re.compile(r'\b(?:' + a + r')\b'), b) for a, b in TYPES)
_COTES = (('left', 'gauche', 'gauche', 'left'), ('right', 'droit', 'droite', 'right'))
# mots qui montrent qu'il s'agit d'une blessure, même non reconnue → « blessure » plutôt que « absent »
_MEDICAL = re.compile(r'\b(injur\w*|illness|left|right|bilateral|surgery|strain\w*|sprain\w*|sore\w*|pain|fractur\w*|tear|torn|'
                      r'tendon\w*|muscle|bone|ligament|protocol|medical|knee|ankle|foot|hand|back)\b')


def normaliser(texte):
    """« Injury/Illness - Left Hamstring; Strain » → « injury illness left hamstring strain » (minuscules, sans accents,
    ponctuation → espaces, parenthèses retirées)."""
    s = unicodedata.normalize('NFD', str(texte or '').lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r'\([^)]*\)', ' ', s).replace('&', ' and ').replace("'", ' ').replace('’', ' ')
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def _article(prep, genre, elision):
    """« a » / « de » + l'article défini qui va avec la partie du corps."""
    if genre in ('pm', 'pf'):
        return 'aux ' if prep == 'a' else 'des '
    if elision:
        return "à l'" if prep == 'a' else "de l'"
    if genre == 'f':
        return 'à la ' if prep == 'a' else 'de la '
    return 'au ' if prep == 'a' else 'du '


def _morceau(s):
    """Un morceau déjà normalisé (sans « injury/illness - ») → (français, anglais) ou None si rien n'est reconnu."""
    propre = re.sub(r'\s+', ' ', _REMPLISSAGE.sub(' ', s)).strip()
    for rx, (fr, en) in _SPECIALES:
        if rx.search(s) or (propre and propre != s and rx.search(propre)):
            return fr, en
    if not any(rx.search(s) for rx, _, _ in _PARTIES):
        for rx, (fr, en) in _MOTS_CLES:
            if rx.search(s):
                return fr, en
    reste = s
    typ = None
    for rx, t in _TYPES:
        m = rx.search(reste)
        if m:
            typ = t
            break
    if typ is not None:                                        # tous les mots de lésion sont retirés avant de chercher la partie
        for rx, _ in _TYPES:
            reste = rx.sub(' ', reste)
    part = None
    for rx, k, v in _PARTIES:
        if rx.search(reste):
            part = v
            break
    bilateral = bool(re.search(r'\bbilateral\b|\bboth\b', s))
    cote = None
    for en_c, fr_m, fr_f, en_ in _COTES:
        if re.search(r'\b' + en_c + r'\b', s):
            cote = (fr_m, fr_f, en_)
            break
    if typ is None and part is None:
        return None
    t_fr, prep, t_en = typ if typ else ('blessure', 'a', 'injury')
    if part is None:                                           # « TENDINITIS », « Right Bone Bruise » : la lésion seule
        fr, en = t_fr, t_en
        if cote:
            fr += f', côté {cote[0]}'
            en = f'{cote[2]} {en}'
        return fr, en
    p_fr, genre, elision, adj, centrale, p_en = part
    if prep is None:
        prep = 'a'
    fr = f'{t_fr} {_article(prep, genre, elision)}{p_fr}'
    en = f'{p_en} {t_en}'
    if bilateral:
        fr += ', des deux côtés'
        en = f'bilateral {en}'
    elif cote:
        if centrale:
            fr += f', côté {cote[0]}'
        else:
            fr += ' ' + (cote[1] if adj == 'f' else cote[0]) + ('s' if genre in ('pm', 'pf') else '')
        en = f'{cote[2]} {en}'
    return fr, en


def _complet(s):
    """Un morceau qui dit à lui seul quelque chose : une raison entière (repos, maladie…), ou une partie ET une lésion."""
    if any(rx.search(s) for rx, _ in _SPECIALES):
        return True
    reste = s
    a_type = False
    for rx, _ in _TYPES:
        if rx.search(reste):
            a_type = True
        reste = rx.sub(' ', reste)
    return a_type and any(rx.search(reste) for rx, _, _ in _PARTIES)


def traduire(texte):
    """La raison d'une absence (ESPN ou rapport officiel) → (français, anglais). Jamais le texte d'origine : une raison
    non reconnue → (« blessure », « injury ») si elle parle visiblement d'une blessure, sinon (« absent », « out »)."""
    brut = str(texte or '').strip()
    s0 = unicodedata.normalize('NFD', brut.lower())
    s0 = ''.join(c for c in s0 if not unicodedata.combining(c))
    # « Injury/Illness - Left Ankle Sprain » : le préfixe du rapport officiel ne dit rien de plus que la suite
    blessure_annoncee = bool(re.match(r'\s*(did not dress\s*-\s*)?injury\s*/\s*illness\b', s0))
    s0 = re.sub(r'^\s*(did not dress\s*-\s*)?injury\s*/\s*illness\s*(-\s*)?', '', s0)
    if blessure_annoncee and not normaliser(s0):
        return 'blessure ou maladie', 'injury or illness'
    # « ; » sépare tantôt la partie et la lésion (« Left Ankle; Sprain », anciens rapports), tantôt deux blessures
    # (« Right Hamstring Strain; Left Ankle Sprain ») : on ne coupe que si chaque morceau se suffit à lui-même.
    morceaux = [x for x in (normaliser(x) for x in s0.split(';')) if x]
    if len(morceaux) > 1 and not all(_complet(x) for x in morceaux):
        morceaux = [' '.join(morceaux)]
    morceaux = morceaux or ['']
    fr, en = [], []
    for x in morceaux:
        r = _morceau(x)
        if r is None:
            r = ('blessure', 'injury') if (blessure_annoncee or _MEDICAL.search(x)) else ('absent', 'out')
        if r[0] not in fr:
            fr.append(r[0])
            en.append(r[1])
    if len(fr) > 1 and ('absent' in fr or 'blessure' in fr):     # « gestion d'une blessure… et blessure » : le vague s'efface
        garde = [i for i, f in enumerate(fr) if f not in ('absent', 'blessure')]
        if garde:
            fr, en = [fr[i] for i in garde], [en[i] for i in garde]
    return ' et '.join(fr), ' and '.join(en)


def liste_publique(L):
    """Une liste d'absents ou d'incertains du rapport officiel, [[id, nom, statut, raison]] → [[id, nom, statut,
    raison en français, raison en anglais]] : la raison d'origine (anglais brut) ne part pas dans le fichier public."""
    out = []
    for x in L or []:
        if not isinstance(x, (list, tuple)) or len(x) < 3:
            continue
        fr, en = traduire(x[3]) if len(x) > 3 and x[3] else ('', '')
        out.append([x[0], x[1], x[2], fr, en])
    return out


def listes_publiques(D):
    """{dom: [...], ext: [...]} → même forme, raisons traduites (liste_publique)."""
    return {c: liste_publique(L) for c, L in (D or {}).items()}
