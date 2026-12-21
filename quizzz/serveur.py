"""
Serveur du jeu de quiz.

Lancement :
    py -m pip install fastapi uvicorn
    py serveur.py

Puis ouvre http://localhost:8000 dans ton navigateur.
"""

import asyncio
import datetime
import hashlib
import json
import random
import re
import sqlite3
import string
import time
import urllib.request

import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from matching import verifier_reponse, normaliser, levenshtein, tolerance_fautes, meme_mot_au_pluriel

# --- Regles du jeu ---------------------------------------------------------

DUREE_MANCHE = 20           # secondes par question
FENETRE_APRES_PREMIER = 10  # temps laisse aux autres apres la 1re bonne reponse
OBJECTIF = 100              # score qui met fin a la partie
PAUSE_ENTRE_MANCHES = 5     # secondes d'affichage de la reponse
BONUS_PREMIER = 2           # points supplementaires pour celui qui trouve en 1er
JOUEURS_MAX = 10
DELAI_RECONNEXION = 180     # secondes avant de fermer un salon ou tout le monde est deconnecte
DELAI_ENVOI = 6             # au-dela, un telephone qui ne recoit plus est considere deconnecte
ATTENTE_IMAGE = 1.5         # premiere image d'une partie : temps laisse pour la charger

# --- Modes de jeu ---
MODES = ["escape","sabotage","imposteur","basique", "pouvoirs", "equipes", "survie", "blitz", "coop", "chacun",
         "tournoi", "bombe", "quittedouble",
         "sonore", "chronologie", "proche", "carte", "montre"]
# Modes "format de question" : toutes les questions sont d'un meme genre.
MODES_FORMAT = {"sonore": None, "chronologie": "chrono", "proche": "nombre", "carte": "carte"}
TEMPS_MONTRE = 60          # contre-la-montre : duree totale (s)
PAUSE_MONTRE = 1.2         # on montre la reponse un court instant
DUREE_CHRONO = 30          # ordonner 4 evenements prend plus de temps
DUREE_NOMBRE = 25
VIES_SURVIE = 3            # vies de depart en mode survie
DUREE_BLITZ = 8            # chrono court (s) en mode blitz
FENETRE_BLITZ = 4          # fenetre (s) apres la 1re bonne reponse en blitz
MANCHES_BLITZ = 20         # nb de manches par defaut en blitz
DELAI_ANNONCE = 4          # secondes d'affichage des annonces de tournoi
FUSE_MIN = 12              # duree mini (s) de la meche en mode bombe
FUSE_MAX = 22             # duree maxi (s) de la meche en mode bombe
START_QD = 100            # score de depart en mode quitte ou double
MANCHES_QD = 10           # nb de manches par defaut en quitte ou double
DUREE_MISE = 10           # secondes pour choisir sa mise

# --- Pouvoirs (phase 2) ---
SERIE_POUR_CHARGE = 3      # bonnes reponses d'affilee pour gagner 1 charge
COOLDOWN_POUVOIR = 8       # secondes de recharge entre deux pouvoirs
POUVOIRS = ["indice", "gel", "double", "skip"]
DUREE_GEL = 3              # secondes de blocage inflige par le gel

# --- Questions speciales ---
TYPES_SPECIAUX = ("citez", "duel", "chrono", "nombre", "carte")
# Modes ou les nouveaux formats (chrono/nombre/carte) peuvent se glisser
MODES_FORMATS_OK = ("basique", "pouvoirs", "equipes", "survie", "blitz", "coop")
PART_SPECIALES = 0.15      # proportion de questions speciales quand l'option est active

# --- Solo / defi du jour ---
MODES_SOLO = ["basique", "blitz", "survie", "quittedouble",
              "sonore", "chronologie", "proche", "carte", "montre"]
DEFI_N = 10                 # questions du defi du jour
REVISION_MAX = 10           # "Reviser mes erreurs" : questions par serie
REVISION_DUREE = 30         # chrono plus long : on revise, on ne court pas
DEFI_DUREE = 20             # chrono fixe du defi
DEFI_RAPIDE = 6             # trouve en moins de X s = case orange
DEFI_EPOCH = datetime.date(2026, 11, 1)   # defi n°1 = 2 novembre 2026
PAUSE_SOLO = 3              # pause plus courte quand on joue seul

# --- Reactions / avatars ---
REACTIONS = ["😂", "🔥", "😱", "👏", "🤯", "😭"]
DELAI_REACTION = 0.8        # anti-spam (s)

# --- Signalements : envoyes vers un webhook (Discord ou Google Sheet) ---
# Sur Render : Environment > SIGNALEMENTS_WEBHOOK = l'adresse du webhook.
WEBHOOK_SIGNALEMENTS = os.environ.get("SIGNALEMENTS_WEBHOOK", "").strip()
RAISONS = {"reponse": "Mauvaise réponse", "image": "Image cassée / pas claire",
           "question": "Question pas claire", "autre": "Autre"}

BASE = "questions.db"

CATEGORIES = ["algerie", "football", "nba", "sport", "anime",
              "film", "series", "culture_g", "geographie", "histoire", "physique",
              "musique", "animaux", "voitures", "jeuxvideo", "logos", "drapeaux",
              "aliments", "langues", "corps", "cuisine", "espace", "races",
              "nature", "jeuxsociete", "monuments", "tableaux", "instruments",
              "emojis", "anagrammes", "dinosaures", "stades", "pieges", "sons"]
# "Toutes les categories" = sans les sons (il faut un casque : on les choisit exprès)
CATEGORIES_DEFAUT = [c for c in CATEGORIES if c != "sons"]
DIFFICULTES = ["facile", "moyen", "difficile"]

app = FastAPI()
app.add_middleware(GZipMiddleware, minimum_size=2000)   # carte du monde, page
salons = {}

# Sert les images locales : depose tes photos dans un dossier "images"
# a cote de serveur.py, puis reference-les avec "/images/ta_photo.jpg".
os.makedirs("images", exist_ok=True)
app.mount("/images", StaticFiles(directory="images"), name="images")


def points_pour(secondes, duree=DUREE_MANCHE):
    """10 points si instantane, 1 point si on repond a la derniere seconde."""
    part = min(max(secondes / duree, 0), 1)
    return max(1, round(10 - 9 * part))


def indice_de(reponse):
    """Masque la reponse en revelant seulement la 1re lettre et la longueur.
    Ex. "The Dark Knight" -> "T•• •••• ••••••" (nb de mots + longueurs visibles)."""
    out = []
    premiere = True
    for ch in reponse:
        if ch.isalnum():
            out.append(ch.upper() if premiere else "•")
            premiere = False
        else:
            out.append(ch)
    return "".join(out)


# --- Acces aux questions ---------------------------------------------------

def _migrer_base():
    """Ajoute les colonnes des questions speciales si la base est ancienne."""
    try:
        conn = sqlite3.connect(BASE)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(questions)")}
        if "type" not in cols:
            conn.execute("ALTER TABLE questions ADD COLUMN type TEXT NOT NULL DEFAULT 'normal'")
        if "extra" not in cols:
            conn.execute("ALTER TABLE questions ADD COLUMN extra TEXT DEFAULT ''")
        conn.commit()
        conn.close()
    except Exception:
        pass


_migrer_base()

COLONNES = ("id, question, reponse, alias, categorie, difficulte, avec_image, "
            "url_image, sujet_image, type, extra, cle")


def _ligne_vers_question(ligne):
    try:
        extra = json.loads(ligne["extra"]) if ligne["extra"] else {}
    except (TypeError, ValueError):
        extra = {}
    return {
        "id": ligne["id"],
        "question": ligne["question"],
        "reponse": ligne["reponse"],
        "alias": json.loads(ligne["alias"]),
        "categorie": ligne["categorie"],
        "difficulte": ligne["difficulte"],
        "avec_image": ligne["avec_image"],
        "image": ligne["url_image"] if ligne["avec_image"] else "",
        "sujet_image": ligne["sujet_image"] or "",
        "qtype": ligne["type"] or "normal",
        "extra": extra,
    }


def piocher(categories, difficultes, deja_posees, types=None):
    conn = sqlite3.connect(BASE)
    conn.row_factory = sqlite3.Row
    trous_dif = ",".join("?" * len(difficultes))
    requete = (f"SELECT {COLONNES} "
               f"FROM questions WHERE difficulte IN ({trous_dif})")
    params = list(difficultes)
    if categories is not None:
        requete += f" AND categorie IN ({','.join('?' * len(categories))})"
        params += list(categories)
    if types:
        requete += f" AND type IN ({','.join('?' * len(types))})"
        params += list(types)
    if deja_posees:
        requete += f" AND id NOT IN ({','.join('?' * len(deja_posees))})"
        params += list(deja_posees)
    requete += " ORDER BY RANDOM() LIMIT 1"
    ligne = conn.execute(requete, params).fetchone()
    conn.close()
    if not ligne:
        return None
    return _ligne_vers_question(ligne)


def question_par_id(qid):
    conn = sqlite3.connect(BASE)
    conn.row_factory = sqlite3.Row
    ligne = conn.execute(f"SELECT {COLONNES} FROM questions WHERE id = ?",
                         (qid,)).fetchone()
    conn.close()
    return _ligne_vers_question(ligne) if ligne else None


def date_algerie():
    """Date du jour a Alger (UTC+1, pas d'heure d'ete)."""
    return (datetime.datetime.utcnow() + datetime.timedelta(hours=1)).date()


def numero_defi(jour):
    return (jour - DEFI_EPOCH).days


def choisir_defi(jour):
    """Les 10 questions du jour, identiques pour tout le monde : on classe les
    questions par une empreinte (date + question) et on prend les premieres,
    3 faciles / 4 moyennes / 3 difficiles, toutes de categories differentes."""
    conn = sqlite3.connect(BASE)
    lignes = conn.execute(
        "SELECT id, cle, categorie, difficulte FROM questions "
        "WHERE type = 'normal' AND categorie != 'sons'").fetchall()
    conn.close()
    graine = jour.isoformat()

    def empreinte(cle):
        return hashlib.sha1((graine + "|" + cle).encode("utf-8")).hexdigest()

    lignes.sort(key=lambda r: empreinte(r[1]))
    plan = ["facile"] * 3 + ["moyen"] * 4 + ["difficile"] * 3
    choisis, cats = [], set()
    for dif in plan:
        pris = None
        for r in lignes:
            if r[3] == dif and r[2] not in cats and r[0] not in choisis:
                pris = r
                break
        if pris is None:      # plus de categorie libre : on accepte un doublon
            pris = next((r for r in lignes if r[3] == dif and r[0] not in choisis),
                        None)
        if pris:
            choisis.append(pris[0])
            cats.add(pris[2])
    return choisis


def groupe_correspondant(saisie, groupes):
    """Index du groupe de reponses (liste d'alias) qui correspond a la saisie,
    en privilegiant une correspondance exacte, puis la plus proche. None sinon."""
    s = normaliser(saisie)
    if not s:
        return None
    meilleur, best_d = None, None
    for i, groupe in enumerate(groupes):
        for cand in groupe:
            c = normaliser(cand)
            if not c:
                continue
            if c == s:
                return i
            d = 0.5 if meme_mot_au_pluriel(s, c) else levenshtein(s, c)
            if (d == 0.5 or d <= tolerance_fautes(c)) and (best_d is None or d < best_d):
                meilleur, best_d = i, d
    return meilleur


def lire_nombre(texte):
    """'1 889', '8849m', '384 400 km', '384.400', '13,8' -> float (None si illisible)."""
    t = (texte or "").strip().lower()
    for c in (" ", "\u202f", "\xa0", "'", "\u2019"):
        t = t.replace(c, "")
    m = re.match(r"^-?[\d.,]*\d", t)
    if not m:
        return None
    n = m.group(0)
    if n.count(".") > 1:
        n = n.replace(".", "")
    if n.count(",") > 1:
        n = n.replace(",", "")
    if "." in n and "," in n:                       # le dernier separateur = decimale
        n = n.replace("." if n.rfind(",") > n.rfind(".") else ",", "")
    if n.count(".") == 1 and len(n.split(".")[1]) == 3:
        n = n.replace(".", "")                      # 384.400 = milliers
    try:
        return float(n.replace(",", "."))
    except ValueError:
        return None


def indice_question(question, pris=None):
    """Indice a diffuser a mi-temps. None = pas d'indice (duel)."""
    qt = question.get("qtype", "normal")
    if qt in ("duel", "chrono", "nombre"):
        return None
    if qt == "carte" and question["extra"].get("mode") == "cliquer":
        return None
    if qt == "citez":
        groupes = question["extra"].get("groupes", [])
        libres = [g for i, g in enumerate(groupes) if i not in (pris or {})]
        if not libres:
            return None
        return indice_de(random.choice(libres)[0])
    return indice_de(question["reponse"])


def signaler_question(qid):
    conn = sqlite3.connect(BASE)
    conn.execute("UPDATE questions SET signalements = signalements + 1 "
                 "WHERE id = ?", (qid,))
    conn.commit()
    conn.close()


def _poster_webhook(url, donnees):
    if "discord.com/api/webhooks" in url or "discordapp.com/api/webhooks" in url:
        corps = {"content": donnees["texte"][:1900]}
    else:
        corps = donnees
    req = urllib.request.Request(
        url, data=json.dumps(corps, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "BreakTheQuiz"},
        method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        r.read()


async def envoyer_signalement(question, raison, pseudo, derniere_saisie=""):
    """Envoie le signalement au webhook configure (sinon : rien, sans erreur)."""
    if not WEBHOOK_SIGNALEMENTS:
        return
    lib = RAISONS.get(raison, "Autre")
    texte = (f"🚩 **{lib}** — question #{question['id']} ({question['categorie']})\n"
             f"Q : {question['question']}\n"
             f"Réponse : {question['reponse']}\n"
             + (f"Image : {question['image']}\n" if question.get("image") else "")
             + (f"Le joueur a tapé : {derniere_saisie}\n" if derniere_saisie else "")
             + f"Signalé par {pseudo}")
    donnees = {
        "texte": texte, "date": datetime.datetime.utcnow().isoformat() + "Z",
        "id": question["id"], "categorie": question["categorie"],
        "question": question["question"], "reponse": question["reponse"],
        "image": question.get("image", ""), "raison": lib, "pseudo": pseudo,
        "saisie": derniere_saisie,
    }
    try:
        await asyncio.to_thread(_poster_webhook, WEBHOOK_SIGNALEMENTS, donnees)
    except Exception as e:
        print("Signalement non envoye :", e)


# --- Salon -----------------------------------------------------------------

MISSIONS = {"imposteur": 3, "escape": 2, "sabotage": 3}


from functools import lru_cache
from collections import deque

@lru_cache(maxsize=128)
def historique_modes_hote(jeton):
    return {}

def tirer(salon, mode, banque, nombre):
    # Une file par hôte et par jeu. Les clés déjà jouées passent en fin de file.
    if not hasattr(salon, "historique_modes"):
        salon.historique_modes = historique_modes_hote(salon.hote) if salon.hote else {}
    if mode not in salon.historique_modes:
        file = list(banque)
        random.shuffle(file)
        salon.historique_modes[mode] = (deque(file), deque(maxlen=10), [0])
    file, recents, compteur = salon.historique_modes[mode]
    resultat, themes = [], set()
    for _ in range(nombre):
        if compteur[0] >= len(banque):
            # Garder les dernières cartes en fin de paquet à la reprise.
            fin = min(40, len(file)//2)
            cartes = list(file)
            debut = cartes[:-fin]
            random.shuffle(debut)
            file.clear()
            file.extend(debut + cartes[-fin:])
            compteur[0] = 0
        # Priorité aux thèmes différents, parmi les prochaines cartes seulement.
        choix = 0
        for i, cle in enumerate(file):
            if i >= min(40, len(file), len(banque)-compteur[0]): break
            if mode == "imposteur":
                if any(a in recents for a in cle): continue
            elif banque[cle] in themes: continue
            choix = i
            break
        file.rotate(-choix)
        cle = file.popleft()
        file.rotate(choix)
        compteur[0] += 1
        resultat.append(cle)
        themes.add(banque[cle])
        if mode == "imposteur": recents.extend(cle)
    file.extend(resultat)
    return resultat

@lru_cache(maxsize=1)
def banque_images():
    familles = """lion|tigre|léopard|guépard|jaguar|puma|panthère des neiges
caracal|lynx roux|serval|chat des sables|chat sauvage|ocelot|lynx
loup|chacal|coyote|lycaon|hyène rayée|hyène tachetée|renard
fennec|renard|chacal|tanuki|loup à crinière
ours blanc|ours brun|ours noir|ours à lunettes|panda géant
panda roux|raton laveur|tanuki|blaireau|ratel|glouton
belette|hermine|fouine|putois|mangouste|suricate
gorille|chimpanzé|orang-outan|bonobo|gibbon
magot|patas|mandrill|nasique|babouin|ouistiti
tarsier|ouistiti|maki catta|paresseux|koala
éléphant d'afrique|éléphant d'asie|rhinocéros|hippopotame|buffle|girafe
zèbre|cheval de Przewalski|âne|okapi|cheval
lama|alpaga|vigogne|chameau de bactriane|dromadaire
vache|yak|bison|buffle|aurochs|bœuf musqué|gnou
mouton|chèvre|mouflon à manchettes|bouquetin|chamois|chèvre des montagnes rocheuses
cerf|daim|chevreuil|renne|élan|chamois
addax|koudou|bongo|oryx|saola|saïga|impala
gazelle|springbok|impala|dik-dik|gnou|oryx
sanglier|cochon|phacochère|tapir|hippopotame
écureuil|marmotte|hamster|gerboise|chinchilla|cochon d'inde|lapin
castor|loutre|capybara|ornithorynque|raton laveur
échidné|porc-épic|hérisson|pangolin|tatou|tamanoir
kangourou|quokka|koala|wombat|diable de tasmanie|opossum
phoque|otarie|morse|éléphant de mer|loutre de mer
dugong|lamantin|béluga|narval|grand dauphin|marsouin
baleine bleue|baleine à bosse|cachalot|orque|béluga|narval
requin blanc|requin grande gueule|requin-marteau|requin-baleine|raie manta
anchois|sardine|hareng|maquereau|morue|bar|thon albacore
brochet|perche|truite|saumon|esturgeon|poisson-chat|carpe koï
poisson rouge|carpe koï|poisson-clown|hippocampe|rascasse volante
anguille|murène|barracuda|espadon|piranha
calmar|pieuvre|seiche|nautile|méduse
crabe|homard|langoustine|bernard-l'ermite|limule
oursin|étoile de mer|méduse|hippocampe|poisson-lune
anaconda|python|cobra royal|mamba vert|vipère à cornes|serpent à sonnette
alligator|crocodile|dragon de komodo|tortue serpentine
tortue géante|tortue luth|tortue serpentine
grenouille|crapaud|axolotl|salamandre|triton crêté
gecko|caméléon|salamandre|dendrobate|triton crêté
aigle royal|faucon pèlerin|vautour|condor|pygargue à tête blanche|harpie féroce|gypaète barbu
hibou|chouette effraie|chouette hulotte|grand-duc d'europe|faucon pèlerin
autruche|émeu|nandou|casoar|kiwi|outarde houbara
flamant rose|grue|cigogne|héron|spatule|ibis rouge|marabout|messager sagittaire
canard colvert|cygne|oie|pélican|cormoran
mouette|goéland|albatros|fou de bassan|fou à pieds bleus|cormoran|pélican
manchot empereur|pingouin|macareux|fou à pieds bleus
coq|dinde|faisan|paon|grand tétras
ara|cacatoès|perroquet gris|perruche ondulée|kakapo
toucan|calao|quetzal|ara|oiseau de paradis|colibri
geai|pie|corbeau|merle|étourneau|pigeon
pinson|rouge-gorge|mésange|chardonneret|canari|moineau|rossignol|hirondelle
huppe|pivert|martin-pêcheur|kookaburra|tisserin
abeille|bourdon|frelon asiatique|luciole|cigale
coccinelle|doryphore|lucane cerf-volant|scarabée rhinocéros|fourmi
monarque|papillon machaon|libellule|criquet|mante religieuse
tarentule|veuve noire|scorpion|mille-pattes|mante religieuse
escargot|ver de terre|mille-pattes|fourmi
taupe|hérisson|chauve-souris|chouette|hibou
aigle|condor|vautour|faucon pèlerin
perruche|canari|perroquet gris
manchot|macareux|pingouin""".splitlines()
    with sqlite3.connect(BASE) as db:
        db.row_factory = sqlite3.Row
        photos = {r["reponse"].lower(): _ligne_vers_question(r) for r in db.execute(
            f"SELECT {COLONNES} FROM questions WHERE categorie='animaux' "
            "AND avec_image=1 AND url_image LIKE 'https%' AND type='normal'")}
    duos = {}
    for f in familles:
        noms = [n for n in f.split("|") if n in photos]
        for a in noms:
            for b in noms:
                if a < b and photos[a]["image"] != photos[b]["image"] and (a,b) not in {
                    ("cheval","cheval de przewalski"),("lynx","lynx roux")}:
                    duos[a,b] = f
    return photos, duos

def duo_images(salon):
    photos, duos = banque_images()
    paire = tirer(salon,"imposteur",duos,1)[0]
    return [photos[n] for n in random.sample(paire,2)]

def echantillon(salon, mode, liste):
    return tirer(salon, mode, dict.fromkeys(liste), 4)

def coffre(salon):
    # Chaque ligne associe un pays, sa capitale et un monument.
    lieux = [
        ("Algérie","Alger","Mémorial du Martyr"), ("France","Paris","Tour Eiffel"),
        ("Italie","Rome","Colisée"), ("Égypte","Le Caire","Pyramides de Gizeh"),
        ("Inde","New Delhi","Taj Mahal"), ("Chine","Pékin","Grande Muraille"),
        ("Japon","Tokyo","Mont Fuji"), ("Australie","Canberra","Opéra de Sydney"),
        ("Brésil","Brasília","Christ Rédempteur de Rio"), ("Grèce","Athènes","Parthénon")]
    dates = [(1969,"Premier pas sur la Lune"), (1989,"Chute du mur de Berlin"),
             (1912,"Naufrage du Titanic"), (1962,"Indépendance de l’Algérie"),
             (2007,"Premier iPhone"), (1998,"Premier Mondial gagné par la France"),
             (1945,"Fin de la Seconde Guerre mondiale"), (1889,"Inauguration de la tour Eiffel")]
    def melange(liste):
        return random.sample(liste, len(liste))

    def chiffres():
        return random.sample("0123456789", 4)

    etapes = []
    butin = []
    def ajouter(titre, consigne, fiches, solution, aide):
        butin.append(random.choice("0123456789"))
        etapes.append((titre, consigne, melange(fiches), "".join(solution), aide))

    villes = echantillon(salon,"lieux",lieux+[
        ("Tunisie","Tunis","Amphithéâtre d’El Jem"),("Maroc","Rabat","Mosquée Hassan II"),
        ("Espagne","Madrid","Sagrada Família"),("Portugal","Lisbonne","Tour de Belém"),
        ("Mexique","Mexico","Chichén Itzá"),("Pérou","Lima","Machu Picchu"),
        ("Royaume-Uni","Londres","Big Ben"),("Allemagne","Berlin","Porte de Brandebourg"),
        ("Jordanie","Amman","Pétra"),("Turquie","Ankara","Mosquée bleue d’Istanbul"),
        ("États-Unis","Washington","Statue de la Liberté"),("Cambodge","Phnom Penh","Angkor Vat"),
        ("Émirats arabes unis","Abou Dabi","Burj Khalifa"),("Russie","Moscou","Kremlin de Moscou")])
    code = chiffres()
    ajouter("Le passeport", "Reliez chaque monument à la capitale de son pays. Lisez les chiffres dans l’ordre des escales.",
            [f"Escale {i+1} · {m}" for i, (_,_,m) in enumerate(villes)] +
            [f"{c} → {n}" for (_,c,_),n in zip(villes,code)], code,
            "Pays à visiter dans l’ordre : " + " → ".join(p for p,_,_ in villes))
    refs = melange("ABCD")
    faits = sorted(echantillon(salon,"dates",dates+[
        (1789,"Prise de la Bastille"),(1930,"Premier Mondial de football masculin"),
        (1990,"Première CAN gagnée par l’Algérie"),(2019,"Deuxième CAN gagnée par l’Algérie"),
        (2004,"Lancement de Facebook"),(2005,"Première vidéo YouTube"),
        (1957,"Lancement de Spoutnik 1"),(1961,"Youri Gagarine dans l’espace"),
        (1997,"Sortie américaine du Titanic de James Cameron"),(2002,"Billets en euros en circulation"),
        (2010,"Premier Mondial de football masculin en Afrique"),(2022,"Mondial au Qatar"),
        (1804,"Sacre de Napoléon Ier"),(1914,"Début de la Première Guerre mondiale"),
        (1949,"Création de l’OTAN"),(1982,"Premier Mondial de football de l’Algérie")]))
    code = chiffres()
    ajouter("Les archives", "Classez les événements du plus ancien au plus récent. Chaque dossier porte un chiffre.",
            [f"{f} → fiche {a}" for (_,f),a in zip(faits,refs)] + [f"Fiche {a} = {n}" for a,n in zip(refs,code)], code,
            "Années dans l’ordre : " + " · ".join(str(a) for a,_ in faits))
    symboles = echantillon(salon,"symboles",["Lune","Clé","Soleil","Œil","Loup","Rose","Feu","Mer","Tour","Pont","Arc","Or","Lac","Vent","Aigle","Étoile","Croix","Anneau","Glace","Perle","Sable","Masque","Lame","Cœur"])
    code = chiffres()
    ajouter("Le circuit", "Suivez les fils depuis le départ. Notez le chiffre de chaque borne traversée.",
            ["Départ → "+symboles[0]] + [f"{a} mène à {b}" for a,b in zip(symboles,symboles[1:])] +
            [f"Borne {a} = {n}" for a,n in zip(symboles,code)], code, "Trajet : "+" → ".join(symboles))
    code = chiffres()
    decalages = random.sample(range(1,9),4)
    ajouter("Le brouilleur", "Soustrayez la clé du signal de la même fréquence. Si le résultat est négatif, ajoutez 10. Lisez de 1 à 4.",
            [f"F{i} · signal {(int(n)+d)%10}" for i,(n,d) in enumerate(zip(code,decalages),1)] +
            [f"F{i} · clé {d}" for i,d in enumerate(decalages,1)], code,
            f"Le premier chiffre est {code[0]}. Exemple : 2 − 5 donne 7 après ajout de 10.")
    ordre = random.sample(range(4),4)
    ajouter("La chambre forte", "Utilisez les quatre jetons gagnés. Reconstituez l’ordre des tiroirs puis tapez leurs valeurs.",
            [f"Position {i} → {sym}" for i,sym in enumerate(symboles,1)] + [f"{sym} → tiroir {a+1}" for sym,a in zip(symboles,ordre)],
            [butin[a] for a in ordre], "Commencez par le tiroir "+str(ordre[0]+1))
    return etapes, butin


class Mission:
    def __init__(self, salon):
        self.s = salon
        self.ids = [k for k,j in salon.joueurs.items() if j["ws"] is not None]
        self.noms = [f"{i+1} · {salon.joueurs[k]['pseudo']}" for i,k in enumerate(self.ids)]
        self.groupe = list(range(len(self.ids)))
        self.espion = random.choice(self.groupe) if salon.mode != "escape" else None
        self.exclu = None
        self.votes, self.mots = {}, {}
        self.indices = set()
        self.erreurs = 0
        self.cool = {}
        self.etape = 0
        self.reveil = asyncio.Event()
        self.photo = salon.mode == "imposteur"
        self.resultat = ""
        if self.photo:
            self.images = duo_images(salon)
            self.phase("mot", 75)
        else:
            self.salles, self.tresor = coffre(salon)
            self.phase("coffre", 900)

    def phase(self, nom, duree):
        self.nom = nom
        self.fin = time.monotonic()+duree
        self.cle = os.urandom(8).hex()

    def terminer(self, texte):
        self.resultat = texte
        self.phase("fin", 0)

    def avancer(self):
        if self.nom == "mot":
            self.phase("vote", 60)
        elif self.nom == "vote":
            scores = [list(self.votes.values()).count(i) for i in self.groupe]
            if scores.count(max(scores)) != 1:
                self.terminer("Égalité au vote. L’imposteur gagne !")
            elif scores.index(max(scores)) == self.espion:
                self.phase("chance", 25)
            else:
                self.terminer("Mauvais suspect ! L’imposteur gagne.")
        elif self.nom == "chance":
            self.terminer("Imposteur démasqué ! Le groupe gagne.")
        elif self.nom == "coffre":
            self.terminer("Temps écoulé ! " + ("Le traître gagne." if self.espion is not None else "Le coffre reste fermé."))

    def vue(self, i):
        m = dict(type="mission", phase=self.nom, cle=self.cle, moi=i, noms=self.noms,
                 reste=max(0,self.fin-time.monotonic()), traitre=i==self.espion,
                 vote=self.votes.get(i), nbVotes=len(self.votes), exclu=self.exclu)
        if self.nom == "fin":
            m.update(resultat=self.resultat, espion=self.espion)
            if self.photo:
                m.update(photos=[q["reponse"] for q in self.images], votes=self.votes)
            else:
                m.update(resolus=self.etape, solution=self.salles[min(self.etape,4)][3])
        elif self.photo:
            m.update(animal=self.images[int(i==self.espion)]["reponse"], image=self.images[int(i==self.espion)]["image"],
                     mots=self.mots if self.nom!="mot" else {}, donne=i in self.mots, nb=len(self.mots))
        else:
            titre,regle,cartes,_,aide = self.salles[self.etape]
            actifs = [x for x in self.groupe if x!=self.exclu and self.s.joueurs[self.ids[x]]["ws"] is not None] or self.groupe
            m.update(titre=titre, regle=regle, etape=self.etape, jetons=self.tresor[:self.etape],
                     cartes=[c for j,c in enumerate(cartes) if actifs[(j+self.etape)%len(actifs)]==i],
                     aide=aide if self.etape in self.indices else "", erreurs=self.erreurs,
                     danger=self.espion is not None)
        return m

    def action(self, k, msg):
        if k not in self.ids or msg.get("cle")!=self.cle or self.nom=="fin":
            return
        i = self.ids.index(k)
        if i==self.exclu:
            return
        now = time.monotonic()
        op = msg.get("op")
        val = str(msg.get("val",""))[:80].strip()
        if now>=self.fin:
            self.avancer()
        elif op=="mot" and self.nom=="mot" and i not in self.mots:
            q = self.images[int(i==self.espion)]
            if not val.isalpha() or len(val)>24 or verifier_reponse(val,q["reponse"],q["alias"]):
                return "Un seul mot, sans nommer l’un des animaux."
            self.mots[i]=val
            if len(self.mots)==len(self.ids):
                self.avancer()
        elif op=="vote" and self.nom in ("vote","coffre") and self.espion is not None and self.exclu is None:
            if val not in [str(x) for x in self.groupe if x!=i]:
                return
            if self.votes.get(i)==int(val):
                return
            self.votes[i]=int(val)
            if self.photo and len(self.votes)==len(self.ids):
                self.avancer()
            elif not self.photo and list(self.votes.values()).count(int(val))>len(self.ids)//2:
                self.exclu=int(val)
        elif op=="chance" and self.nom=="chance" and i==self.espion and val:
            q=self.images[0]
            if verifier_reponse(val,q["reponse"],q["alias"]):
                self.terminer("Bonne réponse ! L’imposteur sauve sa partie.")
            else:
                self.avancer()
        elif op=="code" and self.nom=="coffre":
            if len(val)!=4 or not val.isdigit():
                return "Il faut quatre chiffres."
            if now<self.cool.get(i,0):
                return "Attends quelques secondes avant de réessayer."
            if val!=self.salles[self.etape][3]:
                self.cool[i]=now+10
                self.erreurs+=1
                self.fin-=10
            else:
                self.etape+=1
                if self.etape==5:
                    self.terminer("Coffre ouvert ! L’équipe s’échappe.")
                else:
                    self.cle=os.urandom(8).hex()
        elif op=="aide" and self.nom=="coffre" and self.etape not in self.indices:
            self.indices.add(self.etape)
            self.fin-=30
        else:
            return
        if self.nom=="coffre" and self.fin<=now:
            self.avancer()
        self.reveil.set()

    async def jouer(self):
        while True:
            self.reveil.clear()
            fini = self.nom=="fin"
            await asyncio.gather(*(self.s.envoyer(self.s.joueurs[k], self.vue(i))
                                   for i,k in enumerate(self.ids)))
            if fini:
                self.s.etat="fini"
                return
            if time.monotonic()>=self.fin and self.nom!="fin":
                self.avancer()
            elif not self.reveil.is_set():
                try:
                    await asyncio.wait_for(self.reveil.wait(), max(0,self.fin-time.monotonic()))
                except asyncio.TimeoutError:
                    if self.nom!="fin" and time.monotonic()>=self.fin:
                        self.avancer()



FETE = {"bluff":3, "encheres":2, "telepathie":2, "rare":2, "auteur":3}
TRIO = {"contrat":2, "plafond":2, "confiance":2}
FETE.update(TRIO)
MISSIONS.update(FETE)
MODES.extend(FETE)

SUJETS = {
    "telepathie": [
        "Un plat qu’on mange pendant le Ramadan ?", "Un animal qui fait peur ?",
        "Une ville où partir en vacances ?", "Une couleur de voiture ?",
        "Un objet qu’on perd toujours ?", "Un fruit qu’on mange en été ?",
        "Un super-pouvoir que tout le monde voudrait ?", "Un ingrédient de pizza ?",
        "Un joueur de foot célèbre ?", "Un cadeau de dernière minute ?",
        "Un personnage de dessin animé ?", "Une boisson au petit déjeuner ?",
        "Une chose qu’on emporte à la plage ?", "Un métier rêvé quand on est enfant ?",
        "Un pays connu pour sa cuisine ?", "Un animal qui dort beaucoup ?"],
    "auteur": [
        "Quelle est ta pire excuse pour arriver en retard ?",
        "Quel talent inutile possèdes-tu ?", "Quelle chanson connais-tu par cœur ?",
        "Quel métier voulais-tu faire à dix ans ?", "Quelle est ta combinaison de plats la plus bizarre ?",
        "Quel achat regrettes-tu ?", "Quel film pourrais-tu regarder dix fois ?",
        "Que ferais-tu avec une journée d’invisibilité ?", "Quelle petite habitude te trahit ?",
        "Quelle est ta plus drôle erreur de message ?", "Quel est ton premier souvenir de vacances ?",
        "Quelle peur étrange avais-tu enfant ?", "Qu’emporterais-tu sur une île déserte ?",
        "À quel jeu es-tu mauvais perdant ?", "Quel surnom te donnerais-tu ?"]
}


SUJETS["telepathie"] += """Un truc qu’on achète à la station-service ?
Un mot qu’on crie devant un match ?
Une appli qu’on ouvre sans réfléchir ?
Une garniture de crêpe ?
Un parfum de glace ?
Un légume qui finit dans le couscous ?
Un gâteau de l’Aïd ?
Une ville algérienne au bord de la mer ?
Un pays du Maghreb ?
Une chose à tremper dans le café ?
Une sauce pour les frites ?
Un objet au fond du cartable ?
Un bruit qui empêche de dormir ?
Un animal qui pique ?
Un sport qui se joue avec un filet ?
Une pièce où cacher un cadeau ?
Un truc qui tombe en panne au pire moment ?
Un objet qu’on trouve dans la boîte à gants ?
Un cadeau pour la fête des mères ?
Un fruit difficile à éplucher ?
Une marque de baskets ?
Un objet à gonfler ?
Un métier où on porte un uniforme ?
Une chose qu’on vérifie avant de sortir ?
Un jeu de cartes ?
Un jeu auquel on jouait dans la cour ?
Un personnage qui porte une cape ?
Un méchant de cinéma ?
Une série à regarder en famille ?
Une chanson qu’on entend aux mariages ?
Un instrument très bruyant ?
Un animal qui vit dans le désert ?
Un truc qu’on fait quand le Wi-Fi coupe ?
Une excuse pour raccrocher ?
Un objet qu’on prête mais qu’on ne récupère jamais ?
Un truc qui fait peur dans le noir ?
Un aliment qui sent fort ?
Une boisson servie avec des glaçons ?
Une enseigne de fast-food ?
Un club de foot espagnol ?
Une célébrité avec une moustache ?
Une destination de voyage de noces ?
Un truc qu’on fait dans les bouchons ?
Une chose à ne jamais oublier à l’aéroport ?
Un animal qui marche lentement ?
Un sport où on porte un casque ?
Un objet qui roule ?
Un truc qui colle aux doigts ?
Une matière où on peut s’endormir ?
Un mot qu’on apprend en anglais dès le début ?
Une chose à faire pendant une coupure de courant ?
Un truc qu’on commande à partager ?
Une couleur de maillot de gardien ?
Un objet qu’on casse souvent ?
Une ville avec un métro ?
Un animal qu’on dessine en deux secondes ?
Un truc qui fond au soleil ?
Un objet à piles ?
Un aliment qu’on mange avec les mains ?
Une odeur qui rappelle l’enfance ?
Un métier qui commence très tôt ?
Une chose qu’on collectionne ?
Un truc qu’on laisse toujours pour demain ?
Un cadeau dans un paquet minuscule ?
Une chose qu’on fait devant un miroir ?
Un animal qu’on trouve sur un logo ?
Un objet de cuisine qui fait du bruit ?
Un truc qu’on regarde au cinéma avant le film ?
Un objet dans une salle d’attente ?
Un véhicule jaune ?
Une chose qui va toujours par deux ?
Un truc à faire quand il neige ?
Une marque de téléphone ?
Un aliment qu’on garde au congélateur ?
Un mot qui rime avec ballon ?
Un prénom qu’on donne à un chat ?
Un jeu vidéo de course ?
Un objet à emporter au camping ?
Un animal qui change de couleur ?
Un truc qui fait éternuer ?
Un endroit où on doit chuchoter ?
Une chose qu’on achète au stade ?
Un accessoire de magicien ?
Un plat meilleur le lendemain ?""".splitlines()
SUJETS["auteur"] += """Quel serait le titre du film sur ta vie ?
Quelle phrase dirait ta mère pour t’imiter ?
Tu ouvres un resto demain, quel est son nom ?
Quel emoji résume ton réveil ?
Quelle est la dernière chose que tu as dû réparer ?
Quel plat pourrais-tu manger sept jours de suite ?
Quelle règle inventerais-tu pour le groupe ?
Quel objet de ta chambre mérite une médaille ?
Tu deviens prof, quelle matière enseignes-tu ?
Quel détail peut gâcher ton sandwich ?
Quelle chanson lancerais-tu pour entrer sur un ring ?
Quel personnage fictif choisirais-tu comme coloc ?
Quelle corvée déléguerais-tu à un robot ?
Quel était ton dessin animé du matin ?
Quel mot prononçais-tu mal étant petit ?
Quelle est ta technique pour éviter la vaisselle ?
Que dirait ton téléphone s’il pouvait se plaindre ?
Quel serait ton premier achat avec un million de dinars ?
Quelle destination choisirais-tu pour un week-end gratuit ?
Quel aliment refuses-tu même par politesse ?
Quel est ton plus grand exploit en cuisine ?
Quelle est ta spécialité au barbecue ?
Tu rates ton avion, quelle en est la raison ?
Quel métier ne tiendrais-tu pas une journée ?
Quelle musique te fait danser malgré toi ?
Quelle phrase répètes-tu quand tu perds ?
Quel serait ton nom de rappeur ?
Ton équipe perd 4-0, quel discours fais-tu à la pause ?
Quelle invention inutile voudrais-tu breveter ?
Quel serait ton cri de guerre ?
Que caches-tu en premier quand des invités arrivent ?
Quelle mode aimerais-tu faire revenir ?
Quelle est ta commande habituelle au café ?
Quel objet prend trop de place dans tes poches ?
Dans quel univers de jeu vidéo passerais-tu une semaine ?
Tu gagnes une médaille pour quelle activité du quotidien ?
Ta voiture te donne un conseil, lequel ?
Quelle habitude de conduite te rend fou ?
Quelle était ta meilleure cachette enfant ?
Quelle est la dernière chose que tu as oubliée en sortant ?
Quel rôle aurais-tu dans un braquage de cinéma ?
Quel serait ton point faible dans un film de survie ?
Quelle excuse donnerais-tu pour quitter une réunion interminable ?
Quelle est ta première réaction quand internet coupe ?
Quel son mettrais-tu à la place de ton klaxon ?
Tu lances une chaîne YouTube, quel est ton premier tuto ?
Qu’est-ce qui te fait rire au mauvais moment ?
Quel aliment mériterait sa propre fête nationale ?
Quelle phrase écrirais-tu sur ton maillot ?
Quel était ton goûter préféré à la récré ?
Tu échanges ta voix avec une star, laquelle ?
Quel geste te trahit quand tu bluffes ?
Quel objet du salon sauverais-tu d’un déménagement express ?
Quelle serait ta première loi en tant que maire ?
Quel petit luxe te rend heureux ?
Quelle ville représente le mieux ton caractère ?
Que commanderais-tu à trois heures du matin ?
Quelle application supprimerais-tu pendant un mois ?
Quelle question poserais-tu à ton toi de 80 ans ?
Quel mot de darija apprendrais-tu à un touriste ?
Tu dois organiser une sortie pour tout le groupe, on va où ?
Quel sport aimerais-tu commenter en direct ?
Quelle serait ta devise de pirate ?
Quel objet banal te rend nostalgique ?
Quelle série mériterait une autre fin selon toi ?
Quel métier ferais-tu dans une autre vie ?
Quelle serait ta première phrase sur la Lune ?
Quel animal ferait un bon patron selon toi ?
Quel goût de chips inventerais-tu ?
Que mets-tu dans le panier sans regarder le prix ?
Quelle est la pire place dans une voiture selon toi ?
Si ton frigo avait un mot de passe, quel serait son indice ?
Quel conseil donnerais-tu à un nouveau dans ce groupe ?
Ton réveil peut te dire une seule phrase, laquelle ?
Quel est ton plan pour survivre à un mariage sans danser ?
Quelle tâche te prend toujours deux fois plus de temps que prévu ?
Quel détail remarques-tu en premier chez quelqu’un ?
Quelle tradition lancerais-tu entre potes ?
Quelle chanson choisirais-tu pour un karaoké en duo ?
Quel objet rachètes-tu parce que tu oublies où tu l’as rangé ?
Quelle est ta technique pour choisir une bonne pastèque ?
Tu dois imiter une pub, laquelle choisis-tu ?
Quelle nouvelle épreuve ajouterais-tu aux Jeux olympiques ?
Quel serait le nom du groupe si tu le renommais maintenant ?
À quoi ressemblerait ton dimanche parfait ?""".splitlines()

@lru_cache(maxsize=8)
def catalogue(filtre):
    with sqlite3.connect(BASE) as db:
        return {i:c for i,c,e in db.execute(
            f"SELECT id,categorie,extra FROM questions WHERE {filtre}")
            if filtre!="type='citez'" or len(json.loads(e or "{}").get("groupes",[]))>=6}

def lot_questions(salon,mode,filtre):
    ids=tirer(salon, "listes" if mode in ("encheres","rare") else mode, catalogue(filtre),5)
    with sqlite3.connect(BASE) as db:
        db.row_factory=sqlite3.Row
        return [_ligne_vers_question(db.execute(
            f"SELECT {COLONNES} FROM questions WHERE id=?", (i,)).fetchone()) for i in ids]

def sujets_fete(mode,salon):
    if mode in SUJETS:
        return [dict(question=q) for q in tirer(salon,mode,dict.fromkeys(SUJETS[mode]),5)]
    filtre = ("type='normal' AND categorie!='anagrammes' AND avec_image=0 AND difficulte IN ('moyen','difficile') "
              "AND length(reponse) BETWEEN 1 AND 60 AND coalesce(extra,'') NOT LIKE '%audio%'"
              if mode=="bluff" else "type='citez'")
    return lot_questions(salon,mode,filtre)


class Fete(Mission):
    """Les réponses et les auteurs restent côté serveur jusqu’au dépouillement."""
    def __init__(self, salon):
        self.s=salon
        self.mode=salon.mode
        self.ids=[k for k,j in salon.joueurs.items() if j["ws"] is not None]
        self.noms=[f"{i+1} · {salon.joueurs[k]['pseudo']}" for i,k in enumerate(self.ids)]
        self.groupe=list(range(len(self.ids)))
        self.points=[0]*len(self.ids)
        self.reveil=asyncio.Event()
        self.sujets=nouvelles_manches(self.mode,len(self.ids),salon) if self.mode in TRIO else sujets_fete(self.mode,salon)
        self.numero=-1
        self.suivante()

    def suivante(self):
        self.numero+=1
        self.q=self.sujets[self.numero]
        self.groupes=self.q.get("extra",{}).get("groupes",[])
        self.rep,self.votes={},{}
        self.bilan=[]
        self.sortis=set()
        self.meneur=None
        self.mise=0
        self.pris=[]
        self.depart=self.points.copy()
        self.phase("offre" if self.mode=="encheres" else "saisie",30 if self.mode!="auteur" else 45)

    def bilan_manche(self):
        for i,k in enumerate(self.ids):
            self.s.joueurs[k]["score"]=self.points[i]
        self.phase("bilan",10)

    def vue(self,i):
        m=dict(type="fete",mode=self.mode,phase=self.nom,cle=self.cle,moi=i,noms=self.noms,
               reste=max(0,self.fin-time.monotonic()),question=self.q["question"],
               numero=self.numero+1,total=len(self.sujets),points=self.points if self.nom in ("bilan","fin") else self.depart)
        if self.nom=="saisie":
            m.update(envoye=i in self.rep,nb=len(self.rep),texte=self.rep.get(i))
        elif self.nom=="choix":
            m.update(envoye=i in self.votes,nb=len(self.votes),
                     options=[[j,t] for j,t in enumerate(self.options) if j!=self.interdit.get(i)])
            if self.mode=="auteur":
                m.update(citation=self.rep[self.auteur],position=self.position+1,
                         nombre=len(self.ordre),aMoi=i==self.auteur)
        elif self.nom in ("offre","defi"):
            m.update(meneur=self.meneur,mise=self.mise,maxi=len(self.groupes),
                     sorti=i in self.sortis,abandons=len(self.sortis),pris=self.pris)
        else:
            m.update(bilan=self.bilan,gains=[v-w for v,w in zip(self.points,self.depart)])
        return m

    def preparer_bluff(self):
        self.options=[self.q["reponse"]]
        for t in self.rep.values():
            if t and not any(normaliser(t)==normaliser(a) for a in self.options):
                self.options.append(t)
        random.shuffle(self.options)
        self.interdit={i:next(j for j,a in enumerate(self.options) if normaliser(t)==normaliser(a))
                       for i,t in self.rep.items() if t}
        if len(self.options)==1:
            self.bilan=["Aucun bluff proposé. Réponse : "+self.q["reponse"]]
            self.bilan_manche()
        else:
            self.phase("choix",25)

    def citation(self):
        if self.position==len(self.ordre):
            if not self.bilan:
                self.bilan=["Tout le monde a passé."]
            self.bilan_manche()
            return
        self.auteur=self.ordre[self.position]
        self.options=self.noms
        self.interdit={i:i for i in self.groupe}
        self.votes={}
        self.phase("choix",15)

    def comparer(self):
        cles={}
        for i,t in self.rep.items():
            if t:
                cles[i]=groupe_correspondant(t,self.groupes) if self.mode=="rare" else normaliser(t)
        for i in self.groupe:
            k=cles.get(i)
            n=list(cles.values()).count(k)
            note=""
            if k is None or k=="":
                note=" · non reconnue" if self.rep.get(i) else ""
            elif self.mode=="rare":
                self.points[i]+=10 if n==1 else 0
                note=" · unique" if n==1 else " · doublon"
            else:
                self.points[i]+=n if n>1 else 0
                note=f" · ×{n}"
            self.bilan.append(self.noms[i]+" — "+(self.rep.get(i) or "Passé")+note)
        self.bilan_manche()

    def avancer(self):
        if self.nom=="bilan":
            if self.numero+1==len(self.sujets):
                self.phase("fin",0)
            else:
                self.suivante()
        elif self.nom=="offre":
            if self.meneur is None:
                self.bilan=["Aucune enchère. Aucun point."]
                self.bilan_manche()
            else:
                self.phase("defi",30)
        elif self.nom=="defi":
            gagne=len(self.pris)>=self.mise
            for i in self.groupe:
                if (i==self.meneur)==gagne:
                    self.points[i]+=10
            self.bilan=[f"{self.noms[self.meneur]} · {len(self.pris)}/{self.mise} · "+
                        ("Pari tenu !" if gagne else "Pari perdu."),", ".join(self.pris)]
            self.bilan_manche()
        elif self.nom=="saisie":
            if self.mode=="bluff":
                self.preparer_bluff()
            elif self.mode=="auteur":
                self.ordre=[i for i,t in self.rep.items() if t]
                random.shuffle(self.ordre)
                self.position=0
                self.citation()
            else:
                self.comparer()
        elif self.nom=="choix" and self.mode=="auteur":
            justes=[i for i,v in self.votes.items() if v==self.auteur]
            for i in justes:
                self.points[i]+=10
            self.bilan.append(f"« {self.rep[self.auteur]} » — {self.noms[self.auteur]} · {len(justes)} bonne(s) réponse(s)")
            self.position+=1
            self.citation()
        elif self.nom=="choix":
            self.bilan=["Vraie réponse · "+self.q["reponse"]]
            for i,v in self.votes.items():
                if self.options[v]==self.q["reponse"]:
                    self.points[i]+=10
            for i,j in self.interdit.items():
                n=list(self.votes.values()).count(j)
                self.points[i]+=5*n
                self.bilan.append(f"{self.noms[i]} · {self.rep[i]} · {n} piège(s) réussi(s)")
            self.bilan_manche()

    def action(self,k,msg):
        if k not in self.ids or msg.get("cle")!=self.cle or self.nom=="fin":
            return
        i=self.ids.index(k)
        op=msg.get("op")
        t=" ".join(str(msg.get("val","")).split())[:120]
        if time.monotonic()>=self.fin:
            self.avancer()
        elif self.nom=="saisie" and i not in self.rep and op in ("texte","passer"):
            if op=="passer":
                t=""
            elif not normaliser(t):
                return "Écris une réponse ou passe."
            elif self.mode=="bluff" and verifier_reponse(t,self.q["reponse"],self.q["alias"]):
                return "Trop proche de la vérité ! Invente une autre réponse."
            self.rep[i]=t
            if len(self.rep)==len(self.ids):
                self.avancer()
        elif self.nom=="choix" and op=="vote" and i not in self.votes:
            if self.mode=="auteur" and i==self.auteur:
                return
            if t not in [str(j) for j in range(len(self.options)) if j!=self.interdit.get(i)]:
                return
            self.votes[i]=int(t)
            if len(self.votes)==len(self.ids)-int(self.mode=="auteur"):
                self.avancer()
        elif self.nom=="offre" and i!=self.meneur and i not in self.sortis:
            if op=="passer":
                self.sortis.add(i)
            elif op=="mise" and t.isascii() and t.isdigit() and self.mise<int(t)<=len(self.groupes):
                self.mise=int(t)
                self.meneur=i
                self.fin=max(self.fin,time.monotonic()+6)
            else:
                return f"Annonce entre {self.mise+1} et {len(self.groupes)}."
            if len(self.sortis)+int(self.meneur is not None)==len(self.ids) or self.mise==len(self.groupes):
                self.avancer()
        elif self.nom=="defi" and i==self.meneur and op=="texte":
            j=groupe_correspondant(t,self.groupes)
            if j is None:
                return "Réponse non reconnue. Essaie une autre !"
            mot=self.groupes[j][0]
            if mot in self.pris:
                return "Déjà cité !"
            self.pris.append(mot)
            if len(self.pris)>=self.mise:
                self.avancer()
        else:
            return
        self.reveil.set()




# Une question existante et trois alternatives cohérentes, sans indice sur la bonne case.
DISTRACTEURS = {
    1:"Alger|Constantine|Annaba", 2:"Jean-Paul Sartre|André Gide|Victor Hugo",
    3:"Mont Chélia|Lalla Khedidja|Mont Toubkal",4:"Gazelle|Dromadaire|Aigle",
    5:"1982|1986|1994",6:"JS Kabylie|ES Sétif|USM Alger",
    8:"81|92|104",9:"Magic Johnson|Steve Nash|Chris Paul",
    10:"Gazon|Moquette|Dur",11:"Jenson Button|Damon Hill|Nigel Mansell",
    12:"Australie|Angleterre|France",14:"Madhouse|Toei Animation|Kyoto Animation",
    16:"Martin Scorsese|Steven Spielberg|David Fincher",17:"Old Boy|Burning|Dernier train pour Busan",
    19:"Vanille|Curcuma|Cannelle",20:"Plomb|Argent|Étain",21:"Nokia|Ericsson|Siemens",
    22:"Soudan|Égypte|Libye",23:"Bosphore|Ormuz|Malacca",25:"1954|1960|1965",
    26:"Néron|Auguste|Trajan",28:"Joule|Watt|Pascal",29:"Proton|Neutron|Photon",
    30:"Albert Einstein|Ernest Rutherford|Max Planck",31:"Oran|Constantine|Annaba",
    32:"Mer Noire|Mer Rouge|Mer Caspienne",33:"Dirham|Livre|Franc",34:"Gobi|Kalahari|Namib",
    35:"Chaâbi|Reggae|Fado",36:"Alpes|Andes|Pyrénées",37:"Tipaza|Djemila|Volubilis",
    38:"Houari Boumédiène|Chadli Bendjedid|Liamine Zéroual",
}


@lru_cache(maxsize=1)
def banque_confiance():
    prefixes=("Quelle est la capitale de","Quelle marque commercialise","Quel long métrage a remporté",
              "Qui signe la mise en scène","À qui doit-on la réalisation","Quel studio a développé",
              "Quelle série réunit","Dans quelle série lancée","À quel artiste ou groupe",
              "Quel club a remporté la f","Quel pays partage une fro","Quelle est cette langue",
              "Dans quel pays la monnaie","En quelle année a eu lieu")
    cartes, themes = dict(DISTRACTEURS), dict.fromkeys(DISTRACTEURS,"classique")
    with sqlite3.connect(BASE) as db:
        for p in prefixes:
            lignes=db.execute("SELECT id,reponse,alias FROM questions WHERE type='normal' "
                "AND avec_image=0 AND question LIKE ? AND length(reponse)<=40 "
                "AND coalesce(extra,'') NOT LIKE '%audio%'",(p+"%",)).fetchall()
            pool={normaliser(r):r for _,r,_ in lignes}
            for i,r,a in lignes:
                exclus={normaliser(t) for t in [r]+json.loads(a)}
                options=[v for k,v in pool.items() if k and k not in exclus]
                if len(options)>=3 and i not in cartes:
                    cartes[i]=options
                    themes[i]=p
    return cartes,themes

def nouvelles_manches(mode,n,salon):
    with sqlite3.connect(BASE) as db:
        db.row_factory=sqlite3.Row
        if mode=="confiance":
            banque,themes=banque_confiance()
            ids=tirer(salon,mode,themes,5*(n//2))
            cartes=[]
            for ident in ids:
                q=_ligne_vers_question(db.execute(f"SELECT {COLONNES} FROM questions WHERE id=?",(ident,)).fetchone())
                choix=[q["reponse"]]+(banque[ident].split("|") if ident in DISTRACTEURS else random.sample(banque[ident],3))
                random.shuffle(choix)
                cartes.append((q["question"],choix,choix.index(q["reponse"])))
            return [dict(question="Fais-moi confiance",cartes=cartes[i:i+n//2])
                    for i in range(0,len(cartes),n//2)]
        filtre=("type='nombre'" if mode=="plafond" else
                "type='normal' AND categorie!='anagrammes' AND avec_image=0 "
                "AND coalesce(extra,'') NOT LIKE '%audio%' AND length(reponse) BETWEEN 3 AND 45 "
                "AND difficulte IN ('facile','moyen')")
    return lot_questions(salon,mode,filtre)


def rotations(joueurs):
    # Alterner les partenaires et répartir les rôles, y compris le troisième poste.
    from itertools import combinations
    from collections import Counter
    rencontres,lectures,trios=Counter(),Counter(),Counter()
    def paires(g):
        return combinations(sorted(g),2)
    def candidat():
        ordre=random.sample(joueurs,len(joueurs))
        groupes=[ordre[j:j+2] for j in range(0,len(ordre)-1,2)]
        if len(ordre)%2:
            groupes[-1].append(ordre[-1])
        for g in groupes:
            g.sort(key=lambda i:lectures[i])
        return groupes
    def cout(gs):
        return (sum(rencontres[p]**2 for g in gs for p in paires(g)),
                sum(trios[i] for g in gs if len(g)==3 for i in g),
                sum(lectures[g[0]] for g in gs))
    tours=[]
    for _ in range(5):
        gs=min((candidat() for _ in range(120)),key=cout)
        for g in gs:
            rencontres.update(paires(g))
            lectures[g[0]]+=1
            if len(g)==3:
                trios.update(g)
        tours.append(gs)
    return tours


class Defis(Fete):
    def suivante(self):
        self.numero+=1
        self.q=self.sujets[self.numero]
        self.rep={}
        self.bilan=[]
        self.depart=self.points.copy()
        if self.mode=="contrat":
            if not self.numero:
                self.ordre=random.sample(self.groupe,len(self.ids))
                self.programme=random.sample(range(5),5)
            self.aides=set()
            self.cibles={i:random.choice([j for j in self.groupe if j!=i]) for i in self.groupe}
            self.objectifs={i:self.programme[(self.ordre.index(i)+self.numero)%5] for i in self.groupe}
            self.bons=[]
        elif self.mode=="confiance":
            if not self.numero:
                self.rotations=rotations(self.groupe)
            self.equipes=self.rotations[self.numero]
        self.phase(self.mode,35 if self.mode=="confiance" else 25)

    def mission_privee(self,i):
        return ["Sois le deuxième à trouver.","Réponds juste dans les 3 dernières secondes.",
                "Trouve avant "+self.noms[self.cibles[i]]+".","Trouve sans demander d’indice.",
                "Trouve dans les 10 premières secondes."][self.objectifs[i]]

    def vue(self,i):
        m=super().vue(i)
        if self.nom!=self.mode:
            return m
        m.pop("bilan",None)
        m.pop("gains",None)
        m.update(envoye=i in self.rep,nb=len(self.rep))
        if self.mode=="contrat":
            m.update(secret=self.mission_privee(i),trouves=len(self.bons),
                     aide=indice_de(self.q["reponse"]) if i in self.aides else "",
                     reussi=self.rep.get(i))
        elif self.mode=="plafond":
            m.update(unite=self.q["extra"].get("unite",""),estimation=self.rep.get(i))
        else:
            for g,(q,choix,_) in zip(self.equipes,self.q["cartes"]):
                if i not in g:
                    continue
                chef=g[0]
                m.update(equipe=g,envoye=chef in self.rep,nb=len(self.rep),groupes=len(self.equipes))
                if i==chef:
                    m.update(question=q)
                else:
                    m.update(question="Tes propositions",choix=[
                        [j,t] for j,t in enumerate(choix) if len(g)==2 or j//2+1==g.index(i)])
                break
        return m

    def avancer(self):
        if self.nom!=self.mode:
            return super().avancer()
        if self.mode=="contrat":
            self.bilan.append("Réponse · "+self.q["reponse"])
            for i in self.groupe:
                self.bilan.append(self.noms[i]+" · "+self.mission_privee(i)+" "+
                                  ("Bonus gagné !" if self.points[i]-self.depart[i]==15 else "Bonus manqué."))
        elif self.mode=="plafond":
            cible=self.q["extra"]["valeur"]
            meilleur=max((v for v in self.rep.values() if v<=cible),default=None)
            self.bilan.append("Réponse · "+self.q["reponse"])
            if meilleur is None:
                self.bilan.append("Aucune estimation sous le plafond ou à égalité. Aucun point.")
            for i,v in sorted(self.rep.items(),key=lambda p:-p[1]):
                if v==meilleur:
                    self.points[i]+=10
                self.bilan.append(self.noms[i]+" · "+str(v).removesuffix(".0").replace(".",",")+
                                  (" · Trop haut" if v>cible else " · +10" if v==meilleur else ""))
        else:
            for g,(q,choix,bonne) in zip(self.equipes,self.q["cartes"]):
                vote=self.rep.get(g[0])
                if vote==bonne:
                    for i in g:
                        self.points[i]+=10
                self.bilan.append(" + ".join(self.noms[i] for i in g)+" · "+q+" → "+choix[bonne]+
                                  (" ✓" if vote==bonne else " · Temps écoulé" if vote is None else " · Choix : "+choix[vote]))
        self.bilan_manche()

    def action(self,k,msg):
        if self.nom!=self.mode or k not in self.ids or msg.get("cle")!=self.cle:
            return
        i=self.ids.index(k)
        reste=self.fin-time.monotonic()
        op=msg.get("op")
        texte=str(msg.get("val","")).strip()[:100]
        if reste<=0:
            self.avancer()
        elif i in self.rep:
            return
        elif self.mode=="contrat":
            if op=="indice" and i not in self.aides:
                self.aides.add(i)
            elif op=="texte" and normaliser(texte):
                ok=verifier_reponse(texte,self.q["reponse"],self.q["alias"])
                self.rep[i]=ok
                if ok:
                    self.bons.append(i)
                    bonus=[len(self.bons)==2,reste<=3,self.cibles[i] not in self.bons,
                           i not in self.aides,reste>=15][self.objectifs[i]]
                    self.points[i]+=10+5*bonus
            else:
                return
        elif self.mode=="plafond":
            if op!="texte" or not re.fullmatch(r"-?\d{1,14}(?:[.,]\d{1,6})?",re.sub(r"\s","",texte)):
                return "Entre un nombre sans unité, par exemple 1 250 ou 13,8."
            self.rep[i]=float(re.sub(r"\s","",texte).replace(",","."))
        else:
            if op!="lettre" or texte not in ("0","1","2","3") or not any(i==g[0] for g in self.equipes):
                return
            self.rep[i]=int(texte)
        if self.nom==self.mode and len(self.rep)==(len(self.equipes) if self.mode=="confiance" else len(self.ids)):
            self.avancer()
        self.reveil.set()



class Salon:
    mission = None
    def __init__(self, code):
        self.code = code
        self.joueurs = {}          # jeton -> dict
        self.hote = None
        self.categories = list(CATEGORIES_DEFAUT)
        self.difficultes = list(DIFFICULTES)
        self.duree = DUREE_MANCHE       # chrono par question (reglable par l'hote)
        self.objectif = OBJECTIF        # score qui met fin a la partie
        self.manches_max = 0            # 0 = illimite (fin au score) ; sinon nb de manches
        self.equipes = False            # mode 2 equipes (Rouge vs Bleu)
        self.mode = "basique"           # basique|equipes|survie|blitz|coop|chacun|tournoi
        self.duree_courante = DUREE_MANCHE
        self.repondeurs = None          # None = tout le monde ; sinon set de jetons autorises
        self.tour_i = 0                 # index du joueur actif en mode "chacun son tour"
        self.mises = {}                 # jeton -> mise (mode quitte ou double)
        self.phase_mise = False         # True pendant la fenetre de mise (QD)
        self.etat = "salon"        # salon | manche | pause | fini
        self.question = None
        self.debut = 0
        self.fin_prevue = 0
        self.premier = None
        self.deja_posees = []
        self.numero = 0
        self.boucle = None
        self.indice_envoye = False
        self.stats = None
        # -- nouveautes --
        self.flou = False               # images floues qui se precisent
        self.speciales = True           # questions "Citez-en un" / "Lequel est le plus"
        self.solo = False               # partie solo (personne ne peut rejoindre)
        self.defi = None                # dict du defi du jour (mode "defi")
        self.revision = []              # ids a revoir (mode "revision")
        self.ordre_chrono = None        # chrono : ordre d'affichage des evenements
        self.fin_montre = 0             # contre-la-montre : heure de fin
        self.pris = {}                  # citez : index de groupe -> pseudo
        self.ctx_manche = {}
        self.historique = []            # recap de fin : une entree par question posee
        self.prochaine = None           # question deja tiree pendant la pause (image prechargee)
        self.dernier_fin = None         # dernier message fin_manche (pour ceux qui reviennent)
        self.dernier_precharge = None   # dernier message precharger

    # -- joueurs --

    def liste_joueurs(self):
        return [
            {"pseudo": j["pseudo"], "score": j["score"],
             "connecte": j["ws"] is not None, "hote": jeton == self.hote,
             "trouve": j.get("trouve", False), "equipe": j.get("equipe"),
             "vies": j.get("vies"), "elimine": j.get("elimine", False),
             "charges": j.get("charges", 0), "avatar": j.get("avatar", "")}
            for jeton, j in sorted(self.joueurs.items(),
                                   key=lambda x: -x[1]["score"])
        ]

    def actifs(self):
        return [j for j in self.joueurs.values() if j["ws"] is not None]

    def equilibrer(self):
        """Donne une equipe (A/B) a ceux qui n'en ont pas, en equilibrant."""
        for j in self.joueurs.values():
            if j.get("equipe") not in ("A", "B"):
                a = sum(1 for x in self.joueurs.values() if x.get("equipe") == "A")
                b = sum(1 for x in self.joueurs.values() if x.get("equipe") == "B")
                j["equipe"] = "A" if a <= b else "B"

    def scores_equipes(self):
        a = sum(j["score"] for j in self.joueurs.values() if j.get("equipe") == "A")
        b = sum(j["score"] for j in self.joueurs.values() if j.get("equipe") == "B")
        return {"A": a, "B": b}

    # -- modes --

    def duree_effective(self):
        if self.mode == "montre":
            return max(1, round(self.fin_montre - time.time()))
        if self.mode == "defi":
            return DEFI_DUREE
        if self.mode == "revision":
            return REVISION_DUREE
        base = DUREE_BLITZ if self.mode == "blitz" else self.duree
        qt = (self.question or {}).get("qtype")
        if qt == "chrono":
            return max(base, DUREE_CHRONO)
        if qt == "nombre":
            return max(base, DUREE_NOMBRE)
        return base

    def pause_effective(self):
        if self.mode == "montre":
            return PAUSE_MONTRE
        return PAUSE_SOLO if self.solo else PAUSE_ENTRE_MANCHES

    def fenetre_effective(self):
        return FENETRE_BLITZ if self.mode == "blitz" else FENETRE_APRES_PREMIER

    def score_collectif(self):
        return sum(j["score"] for j in self.joueurs.values())

    def en_jeu(self, j):
        """Un joueur qui peut encore repondre (non elimine en survie)."""
        return not (self.mode == "survie" and j.get("elimine"))

    def evaluer_fin(self):
        """Renvoie (fini?, extra) selon le mode."""
        if self.mode == "survie":
            vivants = [j for j in self.joueurs.values() if not j.get("elimine")]
            if len(vivants) == 0 or (len(self.joueurs) >= 2 and len(vivants) <= 1):
                return True, {"survivant": vivants[0]["pseudo"] if vivants else None}
            return False, {}
        if self.mode == "coop":
            s = self.score_collectif()
            if s >= self.objectif:
                return True, {"coop_reussi": True, "collectif": s}
            if self.manches_max and self.numero >= self.manches_max:
                return True, {"coop_reussi": False, "collectif": s}
            return False, {}
        if self.mode == "blitz":
            return (self.numero >= (self.manches_max or MANCHES_BLITZ)), {}
        if self.mode == "defi":
            return self.numero >= len(self.defi["ids"]), {}
        if self.mode == "revision":
            return self.numero >= len(self.revision), {}
        if self.mode == "montre":
            if time.time() < self.fin_montre - 0.5:
                return False, {}
            bonnes = {}
            for ent in self.historique:
                for ps, r in ent["joueurs"].items():
                    bonnes[ps] = bonnes.get(ps, 0) + (1 if r["trouve"] else 0)
            return True, {"montre": {"bonnes": bonnes, "questions": self.numero,
                                     "duree": TEMPS_MONTRE}}
        # basique / equipes
        if self.equipes:
            meilleur = max(self.scores_equipes().values(), default=0)
        else:
            meilleur = max((j["score"] for j in self.joueurs.values()), default=0)
        if meilleur >= self.objectif:
            return True, {}
        if self.manches_max and self.numero >= self.manches_max:
            return True, {}
        return False, {}

    # -- envoi --

    async def envoyer(self, joueur, message, texte=None):
        ws = joueur.get("ws")
        if ws is None:
            return
        try:
            await asyncio.wait_for(
                ws.send_text(texte or json.dumps(message, ensure_ascii=False)),
                timeout=DELAI_ENVOI)
        except Exception:
            # Connexion morte ou bloquee : on la ferme pour que le telephone
            # se reconnecte tout seul (il recuperera la manche en cours).
            if joueur.get("ws") is ws:
                joueur["ws"] = None
                asyncio.create_task(fermer_ws(ws))

    async def diffuser(self, message):
        # Envoi en parallele : un telephone lent ne retarde plus les autres.
        texte = json.dumps(message, ensure_ascii=False)
        await asyncio.gather(*(self.envoyer(j, message, texte)
                               for j in list(self.joueurs.values())))

    async def diffuser_etat(self):
        await self.diffuser({
            "type": "salon",
            "code": self.code,
            "etat": self.etat,
            "joueurs": self.liste_joueurs(),
            "categories": self.categories,
            "difficultes": self.difficultes,
            "objectif": self.objectif,
            "duree": self.duree,
            "manches_max": self.manches_max,
            "equipes": self.equipes,
            "mode": self.mode,
            "scores_equipes": self.scores_equipes() if self.equipes else None,
            "flou": self.flou, "speciales": self.speciales, "solo": self.solo,
        })

    # -- questions --

    def _piocher(self):
        """Choisit la prochaine question (file du defi, ou tirage au sort avec
        une part de questions speciales si l'option est active)."""
        if self.mode == "defi":
            i = self.numero
            ids = self.defi["ids"]
            return question_par_id(ids[i]) if i < len(ids) else None
        if self.mode == "revision":
            i = self.numero
            return question_par_id(self.revision[i]) if i < len(self.revision) else None
        if self.mode in MODES_FORMAT:
            return self._piocher_format()
        speciaux = (TYPES_SPECIAUX if self.mode in MODES_FORMATS_OK
                    else tuple(t for t in TYPES_SPECIAUX if t in ("citez", "duel")))
        if self.speciales and self.mode != "montre" and random.random() < PART_SPECIALES:
            types = [random.choice(speciaux)]
        else:
            types = ["normal"]
        q = piocher(self.categories, self.difficultes, self.deja_posees, types)
        if q is None and self.speciales:          # rien dans ce type : on elargit
            q = piocher(self.categories, self.difficultes, self.deja_posees,
                        ["normal"] + list(speciaux))
        if q is None:
            self.deja_posees = []
            q = piocher(self.categories, self.difficultes, [],
                        ["normal"] + (list(speciaux) if self.speciales else []))
        return q

    def _piocher_format(self):
        """Modes sonore / chronologie / proche / carte : un seul genre de question.
        On elargit (toutes difficultes, puis questions deja vues) si besoin."""
        qt = MODES_FORMAT[self.mode]
        cats = ["sons"] if self.mode == "sonore" else None
        types = ["normal"] if self.mode == "sonore" else [qt]
        tous = ["facile", "moyen", "difficile"]
        for difs, deja in ((self.difficultes, self.deja_posees), (tous, self.deja_posees),
                           (tous, [])):
            q = piocher(cats, difs or tous, deja, types)
            if q is not None:
                if not deja:
                    self.deja_posees = []
                return q
        return None

    def msg_manche(self, duree, ctx=None):
        """Message 'manche' envoye aux joueurs (aussi aux retardataires)."""
        q = self.question
        m = {
            "type": "manche", "numero": self.numero,
            "question": q["question"], "categorie": q["categorie"],
            "difficulte": q["difficulte"], "duree": duree,
            "image": q.get("image", ""), "mode": self.mode,
            "qtype": q.get("qtype", "normal"),
            "flou": bool(self.flou and q.get("image")),
            "ecoule": round(max(0.0, time.time() - self.debut), 1),
        }
        if self.mode == "defi":
            m["total"] = len(self.defi["ids"])
        if self.mode == "revision":
            m["total"] = len(self.revision)
        if m["qtype"] == "duel":
            m["options"] = [o[0] for o in q["extra"].get("options", [])]
        if q["extra"].get("audio"):
            m["audio"] = q["extra"]["audio"]
        if m["qtype"] == "chrono" and self.ordre_chrono:
            items = q["extra"].get("items", [])
            m["items"] = [items[k][0] for k in self.ordre_chrono]
        if m["qtype"] == "nombre":
            m["unite"] = q["extra"].get("unite", "")
        if m["qtype"] == "carte":
            mode = q["extra"].get("mode", "nommer")
            m["carte"] = {"mode": mode,
                          "iso": q["extra"].get("iso") if mode == "nommer" else None}
        if m["qtype"] == "citez":
            m["nb_reponses"] = len(q["extra"].get("groupes", []))
            m["pris"] = [[q["extra"]["groupes"][i][0], p]
                         for i, p in self.pris.items()]
        m.update(ctx or {})
        return m

    def _reset_manche(self, question):
        self.numero += 1
        self.question = question
        self.deja_posees.append(question["id"])
        self.ordre_chrono = None
        if question.get("qtype") == "chrono":
            n = len(question["extra"].get("items", []))
            perm = list(range(n))
            while n > 1 and perm == list(range(n)):
                random.shuffle(perm)
            self.ordre_chrono = perm
        self.premier = None
        self.indice_envoye = False
        self.pris = {}
        for j in self.joueurs.values():
            j["trouve"] = False
            j["bloque"] = False
            j["passe"] = False
            j["estimation"] = None
            j["gel_jusqua"] = 0
            j["double_arme"] = False
            j["t_trouve"] = None
            j["derniere_saisie"] = ""

    # -- partie --

    async def _run_manche(self, repondeurs=None, ctx=None):
        """Joue UNE manche (pioche, diffusion, attente, pause). repondeurs =
        set de jetons autorises a repondre (None = tous). ctx = champs ajoutes
        aux messages manche/fin_manche. Renvoie False si la banque est vide."""
        ctx = ctx or {}
        question, deja_prechargee = self.prochaine, self.prochaine is not None
        self.prochaine = None
        if question is None:
            question = self._piocher()
        if (question is not None and question.get("image") and not deja_prechargee
                and self.mode != "montre"):
            # Premiere question (ou pas tiree a l'avance) : on laisse les
            # telephones charger l'image avant de lancer le chrono.
            await self.diffuser(self.msg_precharger(question))
            await asyncio.sleep(ATTENTE_IMAGE)
        if question is None:
            await self.diffuser({"type": "erreur",
                                 "message": "Aucune question pour ces categories."})
            self.etat = "salon"
            await self.diffuser_etat()
            return False

        self._reset_manche(question)
        self.repondeurs = repondeurs
        duree = self.duree_effective()
        self.duree_courante = duree
        self.debut = time.time()
        self.fin_prevue = self.debut + duree
        self.etat = "manche"
        self.ctx_manche = ctx

        await self.diffuser(self.msg_manche(duree, ctx))

        def concernes():
            if repondeurs is not None:
                return [self.joueurs[k] for k in repondeurs
                        if k in self.joueurs and self.joueurs[k]["ws"] is not None]
            return [j for j in self.actifs() if self.en_jeu(j)]

        mi_temps = self.debut + duree / 2
        while time.time() < self.fin_prevue:
            presents = concernes()
            if presents and all(j.get("trouve") or j.get("bloque") for j in presents):
                break
            if (not self.indice_envoye and self.premier is None
                    and time.time() >= mi_temps):
                self.indice_envoye = True
                ind = indice_question(question, self.pris)
                if ind:
                    await self.diffuser({"type": "indice", "indice": ind})
            await asyncio.sleep(0.1)

        estimations = None
        if question.get("qtype") == "nombre":
            estimations = self._resoudre_nombre(question)

        if self.premier is None:
            self.stats["colles"] += 1

        # Defi du jour : on note le resultat de la question (pour la grille).
        if self.mode == "defi":
            for j in self.joueurs.values():
                if j.get("trouve"):
                    t = j.get("t_trouve") or 99
                    self.defi["grille"].append("vite" if t <= DEFI_RAPIDE else "ok")
                else:
                    self.defi["grille"].append("rate")
                break

        # Survie : perte de vie pour les connectes qui n'ont pas trouve.
        elimines_ce_tour = []
        if self.mode == "survie":
            for j in self.joueurs.values():
                if j.get("elimine") or j["ws"] is None:
                    continue
                if not j.get("trouve"):
                    j["vies"] = max(0, j.get("vies", VIES_SURVIE) - 1)
                    if j["vies"] == 0:
                        j["elimine"] = True
                        elimines_ce_tour.append(j["pseudo"])

        self._noter_historique(question, elimines_ce_tour)

        self.etat = "pause"
        extra_fin = {}
        if question.get("qtype") == "citez":
            extra_fin["trouvees"] = [[question["extra"]["groupes"][i][0], p]
                                     for i, p in self.pris.items()]
        if estimations is not None:
            extra_fin["estimations"] = estimations
            extra_fin["valeur"] = question["extra"].get("valeur")
        if question.get("qtype") == "carte":
            extra_fin["carte_iso"] = question["extra"].get("iso")
        if question["extra"].get("audio"):
            extra_fin["audio"] = question["extra"]["audio"]
        self.dernier_fin = {
            "type": "fin_manche", "reponse": question["reponse"],
            "qtype": question.get("qtype", "normal"), **extra_fin,
            "joueurs": self.liste_joueurs(), "mode": self.mode,
            "collectif": (self.score_collectif() if self.mode == "coop" else None),
            "elimines": elimines_ce_tour or None,
            "scores_equipes": (self.scores_equipes() if self.equipes else None),
            **ctx,
        }
        await self.diffuser(self.dernier_fin)
        # On tire tout de suite la question suivante pour que les telephones
        # chargent son image pendant la pause : plus de retard sur l'image.
        self.prochaine = self._piocher()
        if self.prochaine is not None and (self.prochaine.get("image")
                                           or self.prochaine["extra"].get("audio")):
            await self.diffuser(self.msg_precharger(self.prochaine))
        return True

    def msg_precharger(self, question):
        self.dernier_precharge = {"type": "precharger",
                                  "image": question.get("image", ""),
                                  "audio": question["extra"].get("audio", "")}
        return self.dernier_precharge

    async def resynchroniser(self, jeton):
        if self.mission and self.etat=="manche":
            self.mission.reveil.set()
            return
        """Remet a niveau un joueur qui (re)arrive en cours de partie."""
        j = self.joueurs.get(jeton)
        if not j or not self.question:
            return
        if self.etat == "manche":
            m = self.msg_manche(self.duree_courante, self.ctx_manche)
            if j.get("trouve"):
                m["deja_trouve"] = True
            elif j.get("bloque"):
                m["deja_bloque"] = True
            await self.envoyer(j, m)
        elif self.etat == "pause" and self.dernier_fin:
            m = self.msg_manche(self.duree_courante, self.ctx_manche)
            m["ecoule"] = self.duree_courante
            await self.envoyer(j, m)
            await self.envoyer(j, dict(self.dernier_fin, joueurs=self.liste_joueurs()))
            if self.dernier_precharge and self.prochaine is not None:
                await self.envoyer(j, self.dernier_precharge)

    async def jouer(self):
        self.stats = {"rapide_pseudo": None, "rapide_temps": None,
                      "firsts": {}, "colles": 0}
        self.tour_i = 0
        try:
            while self.etat != "fini":
                repondeurs, ctx = None, {}
                if self.mode == "chacun":
                    ordre = [k for k in self.joueurs
                             if self.joueurs[k]["ws"] is not None]
                    if not ordre:
                        await asyncio.sleep(0.3)
                        continue
                    actif = ordre[self.tour_i % len(ordre)]
                    self.tour_i += 1
                    repondeurs = {actif}
                    ctx = {"tour": self.joueurs[actif]["pseudo"]}

                ok = await self._run_manche(repondeurs, ctx)
                if not ok:
                    return

                fini, extra = self.evaluer_fin()
                if fini:
                    # On laisse le temps de lire la derniere reponse avant le score.
                    await asyncio.sleep(self.pause_effective())
                    self.etat = "fini"
                    if self.mode == "defi":
                        g = self.defi["grille"]
                        extra["defi"] = {
                            "numero": self.defi["numero"],
                            "date": self.defi["date"],
                            "grille": g, "total": len(self.defi["ids"]),
                            "trouves": sum(1 for x in g if x != "rate"),
                        }
                    await self.diffuser({
                        "type": "fin_partie", "joueurs": self.liste_joueurs(),
                        "stats": self.bilan_stats(), "mode": self.mode,
                        "scores_equipes": (self.scores_equipes()
                                           if self.equipes else None),
                        "manches": self.numero, "solo": self.solo,
                        "recap": self.historique,
                        **extra,
                    })
                    return

                await asyncio.sleep(self.pause_effective())
        except asyncio.CancelledError:
            raise
        except Exception as e:
            await self.diffuser({"type": "erreur", "message": str(e)})
            self.etat = "salon"
            await self.diffuser_etat()

    async def jouer_tournoi(self):
        """Bracket a elimination directe. Matches joues l'un apres l'autre ;
        tout le monde regarde, seuls les 2 duellistes repondent."""
        self.stats = {"rapide_pseudo": None, "rapide_temps": None,
                      "firsts": {}, "colles": 0}
        try:
            vivants = [k for k in self.joueurs if self.joueurs[k]["ws"] is not None]
            if len(vivants) < 2:
                await self.diffuser({"type": "erreur",
                    "message": "Il faut au moins 2 joueurs pour un tournoi."})
                self.etat = "salon"
                await self.diffuser_etat()
                return

            tour = 1
            while len(vivants) > 1:
                random.shuffle(vivants)
                paires, byes, i = [], [], 0
                while i < len(vivants):
                    if i + 1 < len(vivants):
                        paires.append((vivants[i], vivants[i + 1])); i += 2
                    else:
                        byes.append(vivants[i]); i += 1

                self.etat = "pause"
                await self.diffuser({
                    "type": "tournoi_tour", "tour": tour,
                    "paires": [[self.joueurs[a]["pseudo"], self.joueurs[b]["pseudo"]]
                               for a, b in paires],
                    "byes": [self.joueurs[b]["pseudo"] for b in byes],
                })
                await asyncio.sleep(DELAI_ANNONCE)

                gagnants = list(byes)
                for p1, p2 in paires:
                    g = await self._jouer_match(p1, p2)
                    if g is None:
                        return          # partie interrompue (banque vide)
                    gagnants.append(g)
                vivants = [k for k in gagnants if k in self.joueurs]
                if not vivants:
                    break
                tour += 1

            champion = vivants[0] if vivants else None
            self.etat = "fini"
            await self.diffuser({
                "type": "fin_partie", "joueurs": self.liste_joueurs(),
                "stats": self.bilan_stats(), "mode": "tournoi",
                "recap": self.historique,
                "champion": self.joueurs[champion]["pseudo"] if champion else None,
            })
        except asyncio.CancelledError:
            raise
        except Exception as e:
            await self.diffuser({"type": "erreur", "message": str(e)})
            self.etat = "salon"
            await self.diffuser_etat()

    async def _jouer_match(self, p1, p2):
        """Duel best-of-3 (premier a 2 manches gagnees). Renvoie le jeton
        gagnant, ou None si la banque est vide."""
        self.joueurs[p1]["match"] = 0
        self.joueurs[p2]["match"] = 0
        noms = [self.joueurs[p1]["pseudo"], self.joueurs[p2]["pseudo"]]
        q = 0
        while True:
            q += 1
            avant = {p1: self.joueurs[p1]["score"], p2: self.joueurs[p2]["score"]}
            ctx = {"match": noms,
                   "match_score": [self.joueurs[p1]["match"], self.joueurs[p2]["match"]],
                   "match_q": q}
            ok = await self._run_manche({p1, p2}, ctx)
            if not ok:
                return None
            d1 = self.joueurs[p1]["score"] - avant[p1]
            d2 = self.joueurs[p2]["score"] - avant[p2]
            if d1 > d2:
                self.joueurs[p1]["match"] += 1
            elif d2 > d1:
                self.joueurs[p2]["match"] += 1
            m1, m2 = self.joueurs[p1]["match"], self.joueurs[p2]["match"]
            await asyncio.sleep(PAUSE_ENTRE_MANCHES)   # lire la reponse avant la suite
            if (m1 >= 2 or m2 >= 2 or q >= 3) and (m1 != m2 or q >= 6):
                break

        gagnant = p1 if self.joueurs[p1]["match"] >= self.joueurs[p2]["match"] else p2
        perdant = p2 if gagnant == p1 else p1
        self.joueurs[perdant]["elimine"] = True
        self.etat = "pause"
        await self.diffuser({
            "type": "tournoi_match_fin", "noms": noms,
            "gagnant": self.joueurs[gagnant]["pseudo"],
            "perdant": self.joueurs[perdant]["pseudo"],
            "score": [self.joueurs[p1]["match"], self.joueurs[p2]["match"]],
        })
        await asyncio.sleep(DELAI_ANNONCE)
        return gagnant

    async def _manche_bombe(self, holder, bomb_end):
        """Une question posee au porteur de la bombe. La meche (bomb_end) est
        partagee : elle NE se reinitialise PAS entre les passes. Renvoie
        'passed' (bonne reponse), 'timeout' (meche ecoulee) ou 'empty'."""
        question = self._piocher()
        if question is None:
            await self.diffuser({"type": "erreur",
                                 "message": "Aucune question pour ces categories."})
            self.etat = "salon"
            await self.diffuser_etat()
            return "empty"

        self._reset_manche(question)
        self.repondeurs = {holder}
        reste = max(1.0, bomb_end - time.time())
        self.debut = time.time()
        self.duree_courante = reste
        self.fin_prevue = bomb_end
        self.etat = "manche"
        self.ctx_manche = {"tour": self.joueurs[holder]["pseudo"]}

        await self.diffuser(self.msg_manche(reste, self.ctx_manche))

        while time.time() < bomb_end:
            h = self.joueurs.get(holder)
            if h and h.get("trouve"):
                return "passed"
            if h and h.get("bloque"):        # duel rate : nouvelle question, meme porteur
                await asyncio.sleep(0.6)
                return "retry"
            await asyncio.sleep(0.05)
        return "timeout"

    async def jouer_bombe(self):
        """Patate chaude : le porteur doit repondre pour refiler la bombe. Quand
        la meche (cachee, aleatoire) explose, le porteur du moment perd une vie.
        Dernier joueur en vie gagne."""
        self.stats = {"rapide_pseudo": None, "rapide_temps": None,
                      "firsts": {}, "colles": 0}
        try:
            if len([k for k in self.joueurs if self.joueurs[k]["ws"] is not None]) < 2:
                await self.diffuser({"type": "erreur",
                    "message": "Il faut au moins 2 joueurs pour le mode Bombe."})
                self.etat = "salon"
                await self.diffuser_etat()
                return

            idx = 0
            while True:
                encore = [k for k in self.joueurs if not self.joueurs[k].get("elimine")]
                if len(encore) <= 1:
                    break
                fuse = random.uniform(FUSE_MIN, FUSE_MAX)
                bomb_end = time.time() + fuse
                exploded = None
                while time.time() < bomb_end:
                    vivants = [k for k in self.joueurs
                               if not self.joueurs[k].get("elimine")]
                    if len(vivants) <= 1:
                        break
                    holder = vivants[idx % len(vivants)]
                    res = await self._manche_bombe(holder, bomb_end)
                    if res == "empty":
                        return
                    if res == "passed":
                        idx += 1
                        continue
                    if res == "retry":
                        continue
                    exploded = holder     # timeout : la bombe pete sur le porteur
                    break

                if exploded is not None:
                    h = self.joueurs[exploded]
                    h["vies"] = max(0, h.get("vies", VIES_SURVIE) - 1)
                    if h["vies"] == 0:
                        h["elimine"] = True
                    self.etat = "pause"
                    await self.diffuser({
                        "type": "bombe_explose", "pseudo": h["pseudo"],
                        "vies": h["vies"], "elimine": h["elimine"],
                        "joueurs": self.liste_joueurs(),
                    })
                    await asyncio.sleep(DELAI_ANNONCE)
                    idx += 1

            vivants = [k for k in self.joueurs if not self.joueurs[k].get("elimine")]
            champion = vivants[0] if vivants else None
            self.etat = "fini"
            await self.diffuser({
                "type": "fin_partie", "joueurs": self.liste_joueurs(),
                "stats": self.bilan_stats(), "mode": "bombe",
                "survivant": self.joueurs[champion]["pseudo"] if champion else None,
            })
        except asyncio.CancelledError:
            raise
        except Exception as e:
            await self.diffuser({"type": "erreur", "message": str(e)})
            self.etat = "salon"
            await self.diffuser_etat()

    async def jouer_quittedouble(self):
        """Quitte ou double : chacun part de START_QD points. Avant chaque
        question, on mise une part de son capital ; bonne reponse -> on gagne
        la mise, sinon on la perd (plancher a 0). Meilleur score a la fin."""
        self.stats = {"rapide_pseudo": None, "rapide_temps": None,
                      "firsts": {}, "colles": 0}
        try:
            for j in self.joueurs.values():
                j["score"] = START_QD
            n_max = self.manches_max or MANCHES_QD
            while self.numero < n_max and self.etat != "fini":
                # -- phase de mise --
                self.mises = {}
                self.phase_mise = True
                self.etat = "pause"
                await self.diffuser({
                    "type": "mise_debut", "duree": DUREE_MISE,
                    "manche": self.numero + 1, "manches_max": n_max,
                    "joueurs": self.liste_joueurs(),
                })
                t_fin = time.time() + DUREE_MISE
                while time.time() < t_fin:
                    presents = [k for k, j in self.joueurs.items()
                                if j["ws"] is not None and j["score"] > 0]
                    if presents and all(k in self.mises for k in presents):
                        break
                    await asyncio.sleep(0.1)
                self.phase_mise = False

                # clamp des mises au capital courant (defaut 0 si pas de mise)
                mise_tour = {}
                for k, j in self.joueurs.items():
                    m = max(0, min(int(self.mises.get(k, 0)), j["score"]))
                    mise_tour[k] = m

                # -- question --
                ctx = {"mises": {self.joueurs[k]["pseudo"]: v
                                 for k, v in mise_tour.items() if v > 0}}
                ok = await self._run_manche(None, ctx)
                if not ok:
                    return

                # -- application des mises --
                details = []
                for k, j in self.joueurs.items():
                    m = mise_tour.get(k, 0)
                    if j.get("trouve"):
                        j["score"] += m
                        delta = m
                    else:
                        j["score"] = max(0, j["score"] - m)
                        delta = -m
                    if m > 0 or j["ws"] is not None:
                        details.append({"pseudo": j["pseudo"], "mise": m,
                                        "trouve": bool(j.get("trouve")),
                                        "delta": delta, "score": j["score"]})
                await self.diffuser({
                    "type": "qd_resultat", "details": details,
                    "joueurs": self.liste_joueurs(),
                })
                await asyncio.sleep(self.pause_effective())

            self.etat = "fini"
            await self.diffuser({
                "type": "fin_partie", "joueurs": self.liste_joueurs(),
                "stats": self.bilan_stats(), "mode": "quittedouble",
                "solo": self.solo, "recap": self.historique,
            })
        except asyncio.CancelledError:
            raise
        except Exception as e:
            await self.diffuser({"type": "erreur", "message": str(e)})
            self.etat = "salon"
            await self.diffuser_etat()

    def bilan_stats(self):
        s = self.stats or {}
        firsts = s.get("firsts") or {}
        roi = max(firsts.items(), key=lambda x: x[1]) if firsts else None
        return {
            "plus_rapide": ({"pseudo": s["rapide_pseudo"],
                             "temps": round(s["rapide_temps"], 1)}
                            if s.get("rapide_pseudo") else None),
            "roi_premier": ({"pseudo": roi[0], "n": roi[1]} if roi else None),
            "colles": s.get("colles", 0),
        }

    async def traiter_reponse(self, jeton, texte):
        if self.etat != "manche" or not self.question:
            return
        joueur = self.joueurs.get(jeton)
        if not joueur or joueur.get("trouve") or joueur.get("bloque"):
            return
        if not self.en_jeu(joueur):        # elimine (survie/tournoi) : spectateur
            return
        if self.repondeurs is not None and jeton not in self.repondeurs:
            return                          # pas ton tour (chacun / duel tournoi)
        if time.time() < joueur.get("gel_jusqua", 0):   # gele par un adversaire
            await self.envoyer(joueur, {"type": "gele"})
            return

        joueur["derniere_saisie"] = (texte or "").strip()[:60]
        q = self.question
        qtype = q.get("qtype", "normal")
        texte_public = None          # citez : la reponse prise est montree a tous

        if qtype == "citez":
            groupes = q["extra"].get("groupes", [])
            g = groupe_correspondant(texte, groupes)
            if g is not None and g in self.pris:
                await self.envoyer(joueur, {"type": "deja_pris",
                                            "texte": groupes[g][0],
                                            "par": self.pris[g]})
                return
            bon = g is not None
            if bon:
                self.pris[g] = joueur["pseudo"]
                texte_public = groupes[g][0]
        elif qtype == "duel":
            options = q["extra"].get("options", [])
            g = groupe_correspondant(texte, options)
            bon = (g is not None and g == q["extra"].get("bonne"))
            if g is not None and not bon:
                # Un seul essai : mauvaise option = bloque pour la manche.
                joueur["bloque"] = True
                joueur["serie"] = 0
                await self.envoyer(joueur, {"type": "duel_rate"})
                await self.diffuser({"type": "essai", "pseudo": joueur["pseudo"],
                                     "bon": False, "bloque": True, "texte": ""})
                return
        elif qtype == "chrono":
            ordre = self.ordre_chrono or []
            try:
                idx = [int(x) for x in (texte or "").split(",")]
            except ValueError:
                return
            if sorted(idx) != list(range(len(ordre))):
                return
            # les evenements sont ranges du plus ancien au plus recent en base
            bon = [ordre[i] for i in idx] == list(range(len(ordre)))
            if not bon:
                await self._un_seul_essai_rate(joueur, {"type": "chrono_rate"})
                return
        elif qtype == "nombre":
            v = lire_nombre(texte)
            # "42.195" : milliers ou decimales ? On garde la lecture la plus proche.
            brut = (texte or "").strip().replace(" ", "")
            if v is not None and re.match(r"^-?\d+\.\d{3}(?!\d)", brut):
                alt = float(re.match(r"^-?\d+\.\d{3}", brut).group(0))
                cible = float(q["extra"].get("valeur", 0))
                if abs(alt - cible) < abs(v - cible):
                    v = alt
            if v is None:
                await self.envoyer(joueur, {"type": "rate"})
                return
            joueur["estimation"] = v
            joueur["t_estim"] = time.time() - self.debut
            joueur["bloque"] = True              # une seule estimation par question
            await self.envoyer(joueur, {"type": "estimation_ok", "valeur": v})
            await self.diffuser({"type": "essai", "pseudo": joueur["pseudo"],
                                 "bon": False, "texte": "🔒 a donné son estimation"})
            return
        elif qtype == "carte" and q["extra"].get("mode") == "cliquer":
            bon = (texte or "").strip() == str(q["extra"].get("iso"))
            if not bon:
                await self._un_seul_essai_rate(
                    joueur, {"type": "carte_rate", "clic": (texte or "")[:4]})
                return
        else:
            bon = verifier_reponse(texte, q["reponse"], q["alias"])

        if not bon:
            await self.envoyer(joueur, {"type": "rate"})
            joueur["serie"] = 0            # une erreur casse la serie
            # On montre l'essai rate a tout le monde (le fil des reponses).
            essai = (texte or "").strip()[:40]
            if essai and qtype != "duel":
                await self.diffuser({
                    "type": "essai",
                    "pseudo": joueur["pseudo"],
                    "texte": essai,
                    "bon": False,
                })
            return

        joueur["t_trouve"] = time.time() - self.debut

        # Mode "quitte ou double" : une bonne reponse marque seulement "trouve".
        # La mise est appliquee en fin de manche (aucun point de vitesse, aucune
        # charge de pouvoir).
        if self.mode == "quittedouble":
            joueur["trouve"] = True
            premier = self.premier is None
            if premier:
                self.premier = jeton
                self.fin_prevue = min(time.time() + self.fenetre_effective(),
                                      self.debut + self.duree_courante)
            if self.stats is not None:
                ec = time.time() - self.debut
                if (self.stats["rapide_temps"] is None
                        or ec < self.stats["rapide_temps"]):
                    self.stats["rapide_temps"] = ec
                    self.stats["rapide_pseudo"] = joueur["pseudo"]
                if premier:
                    self.stats["firsts"][joueur["pseudo"]] = (
                        self.stats["firsts"].get(joueur["pseudo"], 0) + 1)
            await self.diffuser({"type": "essai", "pseudo": joueur["pseudo"],
                                 "bon": True, "texte": texte_public})
            await self.envoyer(joueur, {"type": "trouve", "points": 0,
                                        "premier": premier, "double": False})
            await self.diffuser({
                "type": "quelquun_a_trouve", "pseudo": joueur["pseudo"],
                "premier": premier,
                "fin_dans": max(0, round(self.fin_prevue - time.time())),
                "joueurs": self.liste_joueurs(),
            })
            return

        ecoule = time.time() - self.debut
        gagnes = points_pour(ecoule, self.duree_courante)
        premier = self.premier is None
        if premier:
            self.premier = jeton
            gagnes += BONUS_PREMIER
            # La manche se termine plus tard, sans depasser la duree prevue.
            self.fin_prevue = min(time.time() + self.fenetre_effective(),
                                  self.debut + self.duree_courante)

        # Pouvoir "double ou rien" arme : points de la manche doubles.
        double = joueur.get("double_arme")
        if double:
            gagnes *= 2
            joueur["double_arme"] = False

        joueur["score"] += gagnes
        joueur["trouve"] = True

        # Serie de bonnes reponses -> charges de pouvoir (mode "pouvoirs" seul).
        if self.mode == "pouvoirs":
            joueur["serie"] = joueur.get("serie", 0) + 1
            if joueur["serie"] % SERIE_POUR_CHARGE == 0:
                joueur["charges"] = min(3, joueur.get("charges", 0) + 1)
                await self.envoyer(joueur, {"type": "charge_gagnee",
                                            "charges": joueur["charges"]})

        # Stats de la partie (podium + faits rigolos).
        if self.stats is not None:
            if (self.stats["rapide_temps"] is None
                    or ecoule < self.stats["rapide_temps"]):
                self.stats["rapide_temps"] = ecoule
                self.stats["rapide_pseudo"] = joueur["pseudo"]
            if premier:
                self.stats["firsts"][joueur["pseudo"]] = (
                    self.stats["firsts"].get(joueur["pseudo"], 0) + 1)

        # Bonne reponse : on l'annonce dans le fil SANS reveler le mot.
        await self.diffuser({
            "type": "essai",
            "pseudo": joueur["pseudo"],
            "bon": True,
            "texte": texte_public,
        })

        await self.envoyer(joueur, {
            "type": "trouve", "points": gagnes, "premier": premier,
            "double": double})
        await self.diffuser({
            "type": "quelquun_a_trouve",
            "pseudo": joueur["pseudo"],
            "premier": premier,
            "fin_dans": max(0, round(self.fin_prevue - time.time())),
            "joueurs": self.liste_joueurs(),
        })

    async def _un_seul_essai_rate(self, joueur, message):
        """Formats a un seul essai (chrono, carte a toucher) : rate = bloque."""
        joueur["bloque"] = True
        joueur["serie"] = 0
        await self.envoyer(joueur, message)
        await self.diffuser({"type": "essai", "pseudo": joueur["pseudo"],
                             "bon": False, "bloque": True, "texte": ""})

    def _resoudre_nombre(self, question):
        """Plus proche gagne : points selon la precision de chaque estimation,
        bonus pour le plus proche. Renvoie [[pseudo, estimation, points, meilleur]]."""
        ex = question["extra"]
        v = float(ex.get("valeur", 0))
        annee = ex.get("mode") == "annee"
        res = []
        for jeton, j in self.joueurs.items():
            e = j.get("estimation")
            if e is None:
                continue
            err = abs(e - v)
            if annee:
                pts = (10 if err < 0.5 else 8 if err <= 2 else 6 if err <= 5
                       else 4 if err <= 10 else 2 if err <= 25 else 0)
            else:
                r = err / abs(v) if v else (0 if err == 0 else 1)
                pts = (10 if r <= 0.02 else 8 if r <= 0.05 else 6 if r <= 0.10
                       else 4 if r <= 0.25 else 2 if r <= 0.5 else 0)
            res.append([jeton, j, e, err, pts])
        if not res:
            return []
        meilleur = min(r[3] for r in res)
        sortie = []
        for jeton, j, e, err, pts in res:
            top = (err == meilleur and pts > 0)
            if top:
                pts += BONUS_PREMIER
                if self.premier is None:
                    self.premier = jeton
            j["score"] += pts
            j["trouve"] = pts >= 4               # assez proche pour compter "trouve"
            j["t_trouve"] = j.get("t_estim")
            sortie.append([j["pseudo"], e, pts, top])
        sortie.sort(key=lambda x: -x[2])
        return sortie

    def _noter_historique(self, question, elimines_ce_tour=()):
        """Garde la question, la bonne reponse et le resultat de chacun (recap)."""
        ent = {
            "id": question.get("id"), "n": self.numero, "question": question["question"],
            "categorie": question["categorie"], "image": question.get("image", ""),
            "qtype": question.get("qtype", "normal"), "reponse": question["reponse"],
            "joueurs": {},
        }
        if ent["qtype"] == "citez":
            ent["trouvees"] = [[question["extra"]["groupes"][i][0], p]
                               for i, p in self.pris.items()]
        for k, j in self.joueurs.items():
            if self.repondeurs is not None and k not in self.repondeurs:
                continue
            if (self.repondeurs is None and not self.en_jeu(j)
                    and j["pseudo"] not in (elimines_ce_tour or ())):
                continue
            ent["joueurs"][j["pseudo"]] = {
                "trouve": bool(j.get("trouve")),
                "temps": (round(j["t_trouve"], 1) if j.get("trouve") and j.get("t_trouve")
                          else None),
                "saisie": "" if j.get("trouve") else j.get("derniere_saisie", ""),
                "passe": bool(j.get("passe")),
            }
        self.historique.append(ent)
        if len(self.historique) > 60:          # parties tres longues : on garde la fin
            self.historique = self.historique[-60:]

    def lancer(self):
        """Remet les compteurs a zero et lance la boucle du mode choisi.
        Renvoie False si une partie tourne deja (verrou anti double-lancement)."""
        if not (self.etat in ("salon", "fini")
                and (self.boucle is None or self.boucle.done())):
            return False
        for j in self.joueurs.values():
            j["score"] = 0
            j["trouve"] = False
            j["bloque"] = False
            j["vies"] = VIES_SURVIE
            j["elimine"] = False
            j["charges"] = 0
            j["serie"] = 0
            j["cooldown"] = 0
            j["gel_jusqua"] = 0
            j["double_arme"] = False
            j["match"] = 0
        self.deja_posees = []
        self.numero = 0
        self.repondeurs = None
        self.historique = []
        self.prochaine = None
        self.dernier_fin = None
        self.dernier_precharge = None
        if self.mode == "montre":
            self.fin_montre = time.time() + TEMPS_MONTRE
        if self.mode == "defi":
            self.defi["grille"] = []
        self.question = None
        fabrique = Defis if self.mode in TRIO else Fete if self.mode in FETE else Mission
        self.mission = fabrique(self) if self.mode in MISSIONS else None
        self.etat = "manche"   # verrou synchrone anti double-lancement
        if self.mission:
            self.boucle = asyncio.create_task(self.mission.jouer())
        elif self.mode == "tournoi":
            self.boucle = asyncio.create_task(self.jouer_tournoi())
        elif self.mode == "bombe":
            self.boucle = asyncio.create_task(self.jouer_bombe())
        elif self.mode == "quittedouble":
            self.boucle = asyncio.create_task(self.jouer_quittedouble())
        else:
            self.boucle = asyncio.create_task(self.jouer())
        return True

    async def utiliser_pouvoir(self, jeton, pouvoir, cible=None):
        """Depense 1 charge pour declencher un pouvoir (conditions: manche en
        cours, joueur en jeu qui n'a pas encore trouve, charge dispo, recharge
        ecoulee)."""
        if self.mode != "pouvoirs":
            return                          # pouvoirs reserves au mode dedie
        if self.etat != "manche" or pouvoir not in POUVOIRS:
            return
        j = self.joueurs.get(jeton)
        if (not j or j.get("trouve") or j.get("bloque") or not self.en_jeu(j)
                or j["ws"] is None):
            return
        if self.repondeurs is not None and jeton not in self.repondeurs:
            return                          # pouvoir reserve aux repondeurs actifs
        maintenant = time.time()
        if j.get("charges", 0) < 1 or maintenant < j.get("cooldown", 0):
            await self.envoyer(j, {"type": "pouvoir_refuse"})
            return

        if pouvoir == "indice":
            ind = indice_question(self.question, self.pris)
            if not ind:                     # pas d'indice possible (duel)
                await self.envoyer(j, {"type": "pouvoir_refuse",
                                       "raison": "Pas d'indice sur cette question"})
                return
            await self.envoyer(j, {"type": "indice", "indice": ind})
        elif pouvoir == "gel":
            for k, autre in self.joueurs.items():
                if (k != jeton and autre["ws"] is not None
                        and self.en_jeu(autre) and not autre.get("trouve")):
                    autre["gel_jusqua"] = maintenant + DUREE_GEL
                    await self.envoyer(autre, {"type": "gele_debut",
                                               "duree": DUREE_GEL,
                                               "par": j["pseudo"]})
        elif pouvoir == "double":
            j["double_arme"] = True
        elif pouvoir == "skip":
            # Passe la manche sans penalite : compte comme "traite" (protege
            # d'une perte de vie en survie) mais ne rapporte aucun point.
            j["trouve"] = True

        j["charges"] = j.get("charges", 0) - 1
        j["cooldown"] = maintenant + COOLDOWN_POUVOIR
        await self.envoyer(j, {"type": "pouvoir_ok", "pouvoir": pouvoir,
                               "charges": j["charges"]})
        # Petit avis public que quelqu'un a joue un pouvoir (ambiance).
        await self.diffuser({"type": "pouvoir_joue",
                             "pseudo": j["pseudo"], "pouvoir": pouvoir})


async def fermer_ws(ws):
    try:
        await asyncio.wait_for(ws.close(), timeout=3)
    except Exception:
        pass


def nouveau_code():
    while True:
        code = "".join(random.choices(string.ascii_uppercase, k=4))
        if code not in salons:
            return code


# --- Routes ----------------------------------------------------------------

# Version de la page : change a chaque mise en ligne. L'appli installee sur le
# telephone la compare pour se recharger toute seule quand le site a change.
PAS_DE_CACHE = {"Cache-Control": "no-cache"}
_page = {"mtime": None, "html": "", "version": ""}


def page_accueil():
    m = os.path.getmtime("index.html")
    if _page["mtime"] != m:
        brut = open("index.html", encoding="utf-8").read()
        v = hashlib.sha1(brut.encode("utf-8")).hexdigest()[:10]
        _page.update(mtime=m, version=v, html=brut.replace("__VERSION__", v))
    return _page


@app.get("/")
async def accueil():
    return HTMLResponse(page_accueil()["html"], headers=PAS_DE_CACHE)


@app.get("/version")
async def version():
    return JSONResponse({"v": page_accueil()["version"]},
                        headers={"Cache-Control": "no-store"})


# --- Appli installable (PWA) ---
# Fichiers a plat dans le dossier (pwa-*.png, pwa-sw.js, pwa-manifest.webmanifest)
# pour rester simples a envoyer sur GitHub.
FICHIERS_PWA = {"icon-192.png", "icon-512.png", "icon-maskable-512.png",
                "apple-touch-icon.png", "favicon-48.png"}


@app.get("/pwa/{nom}")
async def fichier_pwa(nom: str):
    if nom not in FICHIERS_PWA:
        return Response(status_code=404)
    return FileResponse(f"pwa-{nom}", media_type="image/png",
                        headers={"Cache-Control": "public, max-age=604800"})


@app.get("/manifest.webmanifest")
async def manifeste():
    return FileResponse("pwa-manifest.webmanifest",
                        media_type="application/manifest+json")


@app.get("/carte.json")
async def carte_monde():
    # Carte du monde pre-projetee (Natural Earth, domaine public) : chemins SVG par pays.
    return FileResponse("pwa-carte.json", media_type="application/json",
                        headers={"Cache-Control": "public, max-age=604800"})


@app.get("/sw.js")
async def service_worker():
    # Servi a la racine pour que le service worker couvre tout le site.
    return FileResponse("pwa-sw.js", media_type="application/javascript",
                        headers={"Cache-Control": "no-cache"})


@app.websocket("/ws")
async def websocket(ws: WebSocket):
    await ws.accept()
    salon = None
    jeton = None

    try:
        while True:
            try:
                message = json.loads(await ws.receive_text())
            except (ValueError, TypeError):
                continue
            if not isinstance(message, dict):
                continue
            action = message.get("type")

            # --- battement de coeur : le telephone verifie que la connexion vit ---
            if action == "ping":
                if salon is not None and jeton in salon.joueurs \
                        and salon.joueurs[jeton]["ws"] is not ws:
                    # Le serveur avait lache ce telephone : on le force a se reconnecter.
                    await fermer_ws(ws)
                    break
                await ws.send_text('{"type":"pong"}')
                continue

            # --- entrer dans un salon ---
            if action in ("creer", "rejoindre") and salon is None:
                pseudo = (message.get("pseudo") or "").strip()[:16]
                jeton = message.get("jeton") or ""
                if not pseudo or not jeton:
                    await ws.send_text(json.dumps({
                        "type": "erreur", "message": "Choisis un pseudo."}))
                    continue

                ids_rev = []
                if action == "creer" and isinstance(message.get("revision"), list):
                    for x in message["revision"][:REVISION_MAX]:
                        try:
                            x = int(x)
                        except (TypeError, ValueError):
                            continue
                        if x not in ids_rev and question_par_id(x):
                            ids_rev.append(x)
                    if not ids_rev:
                        await ws.send_text(json.dumps({
                            "type": "erreur",
                            "message": "Rien à réviser pour l'instant."}))
                        continue

                if action == "creer":
                    code = nouveau_code()
                    salons[code] = Salon(code)
                    salon = salons[code]
                    salon.hote = jeton
                    if message.get("solo") or message.get("defi"):
                        salon.solo = True
                    if message.get("defi"):
                        jour = date_algerie()
                        salon.mode = "defi"
                        salon.defi = {"date": jour.isoformat(),
                                      "numero": numero_defi(jour),
                                      "ids": choisir_defi(jour), "grille": []}
                    elif ids_rev:
                        salon.solo = True
                        salon.mode = "revision"
                        salon.revision = ids_rev
                else:
                    code = (message.get("code") or "").strip().upper()
                    salon = salons.get(code)
                    if salon is None:
                        await ws.send_text(json.dumps({
                            "type": "erreur",
                            "message": "Ce code ne correspond a aucun salon."}))
                        continue
                    if salon.solo and jeton not in salon.joueurs:
                        await ws.send_text(json.dumps({
                            "type": "erreur",
                            "message": "Ce salon est une partie solo."}))
                        salon = None
                        continue
                    if (jeton not in salon.joueurs
                            and len(salon.joueurs) >= JOUEURS_MAX):
                        await ws.send_text(json.dumps({
                            "type": "erreur", "message": "Le salon est plein."}))
                        salon = None
                        continue

                if salon.mission and salon.etat=="manche" and jeton not in salon.mission.ids:
                    await ws.send_text(json.dumps(dict(type="erreur",message="Mission en cours. Reviens à la prochaine partie.")))
                    salon=None
                    continue
                avatar = (message.get("avatar") or "").strip()[:8]
                if jeton in salon.joueurs:
                    # Reconnexion : on recupere le score. L'ancienne connexion
                    # (souvent morte sans le savoir) est fermee proprement.
                    ancien = salon.joueurs[jeton].get("ws")
                    if ancien is not None and ancien is not ws:
                        asyncio.create_task(fermer_ws(ancien))
                    salon.joueurs[jeton]["ws"] = ws
                    salon.joueurs[jeton]["pseudo"] = pseudo
                    salon.joueurs[jeton]["avatar"] = avatar
                else:
                    salon.joueurs[jeton] = {
                        "pseudo": pseudo, "score": 0, "ws": ws,
                        "trouve": False, "equipe": None, "avatar": avatar}
                    if salon.equipes:
                        salon.equilibrer()
                if salon.hote not in salon.joueurs:
                    salon.hote = jeton

                await ws.send_text(json.dumps({
                    "type": "entre", "code": salon.code, "jeton": jeton,
                    "solo": salon.solo, "mode": salon.mode, "etat": salon.etat,
                    "defi": ({"numero": salon.defi["numero"]}
                             if salon.defi else None),
                    "revision": len(salon.revision) or None}, ensure_ascii=False))
                await salon.diffuser_etat()

                # Le defi demarre tout seul des l'arrivee du joueur.
                if salon.mode in ("defi", "revision") and salon.etat == "salon":
                    salon.lancer()
                    continue

                # Le retardataire (ou celui qui revient) recupere la manche en cours.
                await salon.resynchroniser(jeton)
                continue

            if salon is None:
                continue

            if salon.joueurs[jeton]["ws"] is not ws:
                break
            if salon.mission and salon.etat=="manche":
                if action=="mission":
                    erreur=salon.mission.action(jeton,message)
                    if erreur:
                        await salon.envoyer(salon.joueurs[jeton],dict(type="alerte",message=erreur))
                continue
            if action=="retour" and salon.etat=="fini" and salon.mission:
                salon.etat="salon"
                salon.mission=None
                await salon.diffuser_etat()
                continue
            if action=="demarrer" and salon.mode in MISSIONS:
                minimum=MISSIONS[salon.mode]
                maximum=JOUEURS_MAX if salon.mode in FETE else 8
                if not minimum<=len(salon.actifs())<=maximum:
                    await salon.envoyer(salon.joueurs[jeton],dict(type="alerte",message=f"Il faut de {minimum} à {maximum} joueurs connectés."))
                    continue
            # --- reglages, reserves a l'hote ---
            if action == "reglages" and jeton == salon.hote:
                cats = [c for c in message.get("categories", [])
                        if c in CATEGORIES]
                difs = [d for d in message.get("difficultes", [])
                        if d in DIFFICULTES]
                salon.categories = cats or list(CATEGORIES_DEFAUT)
                salon.difficultes = difs or list(DIFFICULTES)
                if "duree" in message:
                    try:
                        salon.duree = max(10, min(40, int(message["duree"])))
                    except (TypeError, ValueError):
                        pass
                if "objectif" in message:
                    try:
                        salon.objectif = max(20, min(300, int(message["objectif"])))
                    except (TypeError, ValueError):
                        pass
                if "manches_max" in message:
                    try:
                        salon.manches_max = max(0, min(50, int(message["manches_max"])))
                    except (TypeError, ValueError):
                        pass
                if "flou" in message:
                    salon.flou = bool(message["flou"])
                if "speciales" in message:
                    salon.speciales = bool(message["speciales"])
                await salon.diffuser_etat()

            elif action == "mode" and jeton == salon.hote:
                m = message.get("mode")
                if salon.solo and m not in MODES_SOLO:
                    m = None
                if salon.mode in ("defi", "revision"):
                    m = None
                if m in MODES and salon.etat in ("salon", "fini"):
                    salon.mode = m
                    salon.equipes = (m == "equipes")
                    if salon.equipes:
                        salon.equilibrer()
                    await salon.diffuser_etat()

            elif action == "pouvoir":
                await salon.utiliser_pouvoir(jeton, message.get("pouvoir"),
                                             message.get("cible"))

            elif action == "choisir_equipe":
                e = message.get("equipe")
                if e in ("A", "B") and jeton in salon.joueurs:
                    salon.joueurs[jeton]["equipe"] = e
                    await salon.diffuser_etat()

            elif action == "demarrer":
                # N'importe quel joueur peut (re)lancer : le gagnant n'est pas
                # forcement l'hote. Le defi du jour ne se rejoue pas.
                if salon.mode not in ("defi", "revision"):
                    salon.lancer()

            elif action == "miser":
                if (salon.mode == "quittedouble" and salon.phase_mise
                        and jeton in salon.joueurs):
                    try:
                        salon.mises[jeton] = max(0, int(message.get("mise", 0)))
                    except (TypeError, ValueError):
                        pass

            elif action == "reponse":
                await salon.traiter_reponse(jeton, message.get("texte", ""))

            elif action == "passer":
                # Solo uniquement (pas le defi) : on abandonne la question en
                # cours au lieu d'attendre la fin du chrono.
                j = salon.joueurs.get(jeton)
                if (salon.solo and salon.mode != "defi" and salon.etat == "manche"
                        and j and not j.get("trouve")):
                    j["passe"] = True
                    j["bloque"] = True

            elif action == "signaler":
                q = salon.question
                j = salon.joueurs.get(jeton)
                deja = j.setdefault("signales", set()) if j else set()
                if q and j and q["id"] not in deja:
                    deja.add(q["id"])
                    signaler_question(q["id"])
                    asyncio.create_task(envoyer_signalement(
                        q, message.get("raison", "autre"), j["pseudo"],
                        j.get("derniere_saisie", "")))

            elif action == "reaction":
                emo = message.get("emoji")
                j = salon.joueurs.get(jeton)
                maintenant = time.time()
                if (j and emo in REACTIONS and not salon.solo
                        and maintenant - j.get("t_reaction", 0) >= DELAI_REACTION):
                    j["t_reaction"] = maintenant
                    await salon.diffuser({"type": "reaction", "emoji": emo,
                                          "pseudo": j["pseudo"],
                                          "avatar": j.get("avatar", "")})

    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        # Seulement si c'est bien CETTE connexion qui est enregistree : si le
        # joueur s'est deja reconnecte, on ne coupe pas sa nouvelle connexion.
        if salon and jeton in salon.joueurs:
            if salon.joueurs[jeton]["ws"] is ws:
                salon.joueurs[jeton]["ws"] = None
                if salon.mission:
                    salon.mission.reveil.set()
                try:
                    await salon.diffuser_etat()
                except Exception:
                    pass
            # Salon vide : on le supprime apres le delai de reconnexion.
            if not salon.actifs():
                await asyncio.sleep(DELAI_RECONNEXION)
                if salon.code in salons and not salon.actifs():
                    if salon.boucle:
                        salon.boucle.cancel()
                    salons.pop(salon.code, None)


if __name__ == "__main__":
    import socket
    import uvicorn

    try:
        ip = socket.gethostbyname(socket.gethostname())
    except Exception:
        ip = "ton-ip-locale"

    print("\n" + "=" * 52)
    print("  Serveur lance.")
    print(f"  Sur ce PC        : http://localhost:8000")
    print(f"  Sur le wifi      : http://{ip}:8000")
    print("  Arreter          : Ctrl + C")
    print("=" * 52 + "\n")

    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
