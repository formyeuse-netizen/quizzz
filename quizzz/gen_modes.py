# -*- coding: utf-8 -*-
"""Contenu des nouveaux modes (novembre 2026) :
  - Quiz sonore (categorie "sons") : cris d'animaux, hymnes nationaux, instruments.
    Fichiers audio libres de Wikimedia Commons (version mp3 pour l'iPhone).
  - Chronologie (type "chrono") : 4 evenements a remettre dans l'ordre.
  - Plus proche gagne (type "nombre") : une estimation, le plus proche marque.
  - Carte du monde (type "carte") : nommer le pays en orange / toucher le pays.
    py gen_modes.py   puis   py charger.py lot_modes.json
"""
import hashlib, json, urllib.parse
import pycountry                       # pip install pycountry (codes ISO numeriques)
from pays_data import PAYS

OUT = []


def ajouter(**q):
    q.setdefault("alias", [])
    OUT.append(q)


def url_audio(fichier):
    """URL mp3 d'un fichier audio de Commons (transcodage pour ogg/oga/opus/wav/flac)."""
    f = fichier.replace(" ", "_")
    h = hashlib.md5(f.encode("utf-8")).hexdigest()
    e = urllib.parse.quote(f)
    if f.lower().endswith(".mp3"):
        return f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{e}"
    return f"https://upload.wikimedia.org/wikipedia/commons/transcoded/{h[0]}/{h[:2]}/{e}/{e}.mp3"


# =================================================================== SONS
ANIMAUX = [
    ("Single Cow Moo.ogg", "vache", ["boeuf", "taureau", "veau"], "facile"),
    ("Elephant voice - trumpeting.ogg", "éléphant", ["elephant"], "moyen"),
    ("Hoolock Gibbon Call.ogg", "gibbon", ["singe"], "difficile"),
    ("Wolf howls.ogg", "loup", ["loups"], "facile"),
    ("Medium rooster crowing.ogg", "coq", ["poule", "poulet"], "facile"),
    ("Bear growl.ogg", "ours", [], "moyen"),
    ("Barking of a dog.ogg", "chien", [], "facile"),
    ("Felis silvestris catus meows.ogg", "chat", ["chaton"], "facile"),
    ("Wiehern.ogg", "cheval", ["jument", "poney"], "facile"),
    ("MalePeacockCall.ogg", "paon", [], "difficile"),
    ("Talking Parrot (Psittacula krameri).ogg", "perroquet", ["perruche"], "moyen"),
    ("Herd of goats bleating.ogg", "chèvre", ["chevre", "chevres", "bouc"], "moyen"),
    ("Dove cooing.ogg", "pigeon", ["colombe", "tourterelle"], "moyen"),
    ("Sheep bleating.ogg", "mouton", ["brebis", "agneau", "moutons"], "facile"),
    ("Single Frog Croak.oga", "grenouille", ["crapaud"], "moyen"),
    ("Humpback-Whale-Song-and-Foraging-Behavior-on-an-Antarctic-Feeding-Ground-pone.0051214.s001.oga",
     "baleine", ["baleine a bosse"], "moyen"),
    ("Cicada sound.ogg", "cigale", [], "moyen"),
    ("Pig grunt - Erdie.ogg", "cochon", ["porc", "sanglier", "cochons"], "moyen"),
    ("Bee buzzing sound (animal noises).opus", "abeille", ["abeilles", "bourdon", "guepe"], "facile"),
    ("Forest Raven Call.ogg", "corbeau", ["corneille", "grand corbeau"], "moyen"),
    ("Killer whale simple.ogg", "orque", ["epaulard", "baleine tueuse"], "difficile"),
    ("Meleagris gallopavo - Wild Turkey XC136045.ogg", "dindon", ["dinde"], "moyen"),
    ("Giggling call of a spotted hyena (Crocuta crocuta) - 1472-6785-10-9-S1.oga", "hyène", ["hyene"], "difficile"),
    ("Strix aluco male.oga", "chouette", ["hibou", "chouette hulotte"], "moyen"),
    ("Great Spotted Woodpecker drum.ogg", "pic", ["pic vert", "pivert", "pic epeiche"], "difficile"),
    ("157763 felix-blume a-donkey-is-braying-in-his-enclosure-in-south-of-france.wav", "âne", ["ane"], "facile"),
    ("Field cricket Gryllus pennsylvanicus.ogg", "grillon", ["criquet", "sauterelle"], "difficile"),
    ("Black-headed Gull call - Bærum, Norway 2021-04-11.mp3", "mouette", ["goeland", "goéland"], "moyen"),
    ("Cuculus canorus - Common Cuckoo XC108332.mp3", "coucou", [], "moyen"),
    ("Pekin duck & mallard.ogg", "canard", ["canards", "cane"], "facile"),
    ("Mosquito attack.ogg", "moustique", ["mouche"], "facile"),
    ("Dacelo novaeguineae ANWC X00520.opus", "kookaburra", ["martin chasseur"], "difficile"),
    ("Šakal zavija.flac", "chacal", [], "difficile"),
    ("Lion raring-sound1TamilNadu178.ogg", "lion", ["lionne"], "facile"),
    ("Pant-hoot call made by a male chimpanzee.ogg", "chimpanzé", ["chimpanze", "singe"], "moyen"),
    ("Geese Honking (loud).ogg", "oie", ["oies", "bernache"], "moyen"),
    ("Hen announcing shes lain an egg.ogg", "poule", ["poules", "poulet"], "facile"),
    ("Male Blackbird song 01.ogg", "merle", [], "difficile"),
]
for f, rep, al, dif in ANIMAUX:
    ajouter(categorie="sons", difficulte=dif, question="🔊 Quel animal fait ce bruit ?",
            reponse=rep, alias=al, extra={"audio": url_audio(f)}, cle_extra=f)

P = {code: (nom, al) for code, nom, cap, dif, al, alc in PAYS}
HYMNES = [
    ("dz", "Kassaman instrumental.ogg", "facile"), ("fr", "La Marseillaise.ogg", "facile"),
    ("us", "Star Spangled Banner instrumental.ogg", "moyen"),
    ("gb", "U.S. Navy Band - God Save the King.oga", "moyen"),
    ("de", "German national anthem performed by the US Navy Band.ogg", "moyen"),
    ("it", "National anthem of Italy - U.S. Navy Band (short version).ogg", "moyen"),
    ("es", "Marcha Real-Royal March by US Navy Band.ogg", "difficile"),
    ("ru", "Russian anthem instrumental.oga", "moyen"),
    ("cn", "March of the Volunteers instrumental.ogg", "difficile"),
    ("jp", "Kimi ga Yo instrumental.ogg", "difficile"),
    ("br", "Hino Nacional Brasileiro instrumental.ogg", "difficile"),
    ("ar", "Himno Nacional Argentino short instrumental.ogg", "difficile"),
    ("mx", "Himno Nacional Mexicano instrumental.ogg", "difficile"),
    ("ca", "United States Navy Band - O Canada.ogg", "moyen"),
    ("ma", "National Anthem of Morocco.ogg", "moyen"),
    ("tn", "Humat al-Hima.ogg", "moyen"),
    ("eg", "Bilady, Bilady, Bilady.ogg", "moyen"),
    ("sa", "Saudi Arabian national anthem, performed by the United States Navy Band.oga", "difficile"),
    ("tr", "Istiklâl Marsi instrumetal.ogg", "difficile"),
    ("in", "Jana Gana Mana instrumental.ogg", "difficile"),
    ("pt", "A Portuguesa.ogg", "difficile"),
    ("nl", "United States Navy Band - Het Wilhelmus.ogg", "difficile"),
    ("be", "La Brabançonne.oga", "difficile"),
    ("ch", "Swiss Psalm.ogg", "difficile"),
    ("gr", "Hymn to liberty instrumental.oga", "difficile"),
    ("qa", "National anthem of Qatar.ogg", "difficile"),
    ("sn", "National Anthem of Senegal.ogg", "difficile"),
    ("kr", "The National Anthem of the Republic of Korea.ogg", "difficile"),
    ("iq", "United States Navy Band - Mawtini.ogg", "difficile"),
    ("pk", "Pakistani national anthem - United States Navy Band.ogg", "difficile"),
    ("ie", "United States Navy Band - Amhrán na bhFiann.ogg", "difficile"),
    ("pl", "Mazurek Dabrowskiego.ogg", "difficile"),
    ("no", "Norway (National Anthem).ogg", "difficile"),
    ("se", "United States Navy Band - Sweden.ogg", "difficile"),
    ("za", "South African national anthem.oga", "difficile"),
    ("ly", "Libya, Libya, Libya instrumental.ogg", "difficile"),
]
for code, f, dif in HYMNES:
    nom, al = P[code]
    ajouter(categorie="sons", difficulte=dif, question="🔊 De quel pays est cet hymne national ?",
            reponse=nom, alias=al, extra={"audio": url_audio(f)}, cle_extra=f)

INSTRUMENTS = [
    ("Partita No.2 J.S.Bach (Allemanda).ogg", "violon", [], "facile"),
    ("Satie Gymnopedie No. 3 for piano solo 01.wav", "piano", [], "facile"),
    ("AcousticGuitarSample.ogg", "guitare", ["guitare acoustique", "guitare seche"], "facile"),
    ("Bach - Partita For Solo Flute - Modern Flute - 4. Bouree.ogg", "flûte", ["flute", "flute traversiere"], "moyen"),
    ("Flaggenparade der deutschen Bundeswehr, Trompetensignal (Studio).ogg", "trompette", ["clairon"], "moyen"),
    ("Accordion chords-01.ogg", "accordéon", ["accordeon"], "moyen"),
    ("Blues Harp1.ogg", "harmonica", [], "moyen"),
    ("Sitar sample yaman.ogg", "sitar", [], "difficile"),
    ("Didgeridoo sound.ogg", "didgeridoo", [], "moyen"),
    ("Georg Philipp Telemann - Fantasia No 11 - Soprano saxophone - David Hernando Vitores.ogg", "saxophone", ["sax"], "difficile"),
    ("Hartford City Presbyterian Pipe Organ.ogg", "orgue", [], "moyen"),
    ("JOHN MICHEL CELLO-J S BACH CELLO SUITE 1 in G Prelude.ogg", "violoncelle", [], "difficile"),
    ("Cool in Rhythmn basset clarinet solo improvisation 2008.ogg", "clarinette", [], "difficile"),
    ("Darbuka.ogg", "darbouka", ["derbouka", "darbuka", "tambour"], "moyen"),
    ("Tabla drums demo.oga", "tabla", [], "difficile"),
    ("Ukulele playing.ogg", "ukulélé", ["ukulele"], "difficile"),
    ("Epro theremin middle bach.ogg", "thérémine", ["theremine", "theremin"], "difficile"),
    ("Kalimba Sample.ogg", "kalimba", ["sanza", "mbira"], "difficile"),
    ("Koto performance.ogg", "koto", [], "difficile"),
    ("Double tracked distorted electric guitar playing chords.ogg", "guitare électrique", ["guitare electrique", "guitare"], "facile"),
    ("Jazz walking bass on double bass.oga", "contrebasse", ["basse"], "difficile"),
    ("Church bells - Leverkusen, 2007.oga", "cloches", ["cloche", "cloches d eglise"], "facile"),
    ("Xylophone jingle.wav", "xylophone", ["glockenspiel", "marimba"], "moyen"),
    ("MicroKORG Demo.ogg", "synthétiseur", ["synthetiseur", "synthe", "clavier"], "moyen"),
]
for f, rep, al, dif in INSTRUMENTS:
    ajouter(categorie="sons", difficulte=dif, question="🔊 Quel instrument entends-tu ?",
            reponse=rep, alias=al, extra={"audio": url_audio(f)}, cle_extra=f)

# ============================================================== CHRONOLOGIE
# Chaque serie : (categorie, difficulte, [(evenement, annee) x4]) - l'ordre ici
# n'a pas d'importance, il est trie par annee.
CHRONOS = [
    ("histoire", "facile", [("Construction des pyramides de Gizeh", -2560), ("Fondation de Rome", -753),
                            ("Chute de l'Empire romain d'Occident", 476), ("Christophe Colomb arrive en Amérique", 1492)]),
    ("histoire", "moyen", [("Révolution française", 1789), ("Napoléon sacré empereur", 1804),
                           ("Bataille de Waterloo", 1815), ("Abolition de l'esclavage en France", 1848)]),
    ("histoire", "moyen", [("Début de la Première Guerre mondiale", 1914), ("Révolution russe", 1917),
                           ("Krach de Wall Street", 1929), ("Début de la Seconde Guerre mondiale", 1939)]),
    ("histoire", "facile", [("Fin de la Seconde Guerre mondiale", 1945), ("Construction du mur de Berlin", 1961),
                            ("Premier pas sur la Lune", 1969), ("Chute du mur de Berlin", 1989)]),
    ("histoire", "difficile", [("Imprimerie de Gutenberg", 1450), ("Les 95 thèses de Luther", 1517),
                               ("Galilée observe les lunes de Jupiter", 1610), ("Newton publie sa loi de la gravitation", 1687)]),
    ("histoire", "moyen", [("Assassinat de Jules César", -44), ("Mort du prophète Mohammed", 632),
                           ("Couronnement de Charlemagne", 800), ("Première croisade", 1096)]),
    ("histoire", "moyen", [("Indépendance des États-Unis", 1776), ("Début de la guerre de Sécession", 1861),
                           ("Assassinat d'Abraham Lincoln", 1865), ("Premier vol des frères Wright", 1903)]),
    ("histoire", "facile", [("Mandela devient président de l'Afrique du Sud", 1994), ("Attentats du 11 septembre", 2001),
                            ("Printemps arabe", 2011), ("Pandémie de Covid-19", 2020)]),
    ("histoire", "difficile", [("Début du règne de Ramsès II", -1279), ("Mort d'Alexandre le Grand", -323),
                               ("Hannibal traverse les Alpes", -218), ("Mort de Cléopâtre", -30)]),
    ("histoire", "difficile", [("Peste noire en Europe", 1347), ("Prise de Constantinople par les Ottomans", 1453),
                               ("Chute de Grenade", 1492), ("Départ de l'expédition de Magellan", 1519)]),
    ("histoire", "moyen", [("Fin de l'Empire ottoman", 1922), ("Indépendance de l'Inde", 1947),
                           ("Indépendance du Maroc et de la Tunisie", 1956), ("Indépendance de l'Algérie", 1962)]),
    ("histoire", "moyen", [("Révolution iranienne", 1979), ("Fin de l'URSS", 1991),
                           ("Guerre d'Irak", 2003), ("Vote du Brexit", 2016)]),
    ("histoire", "moyen", [("Naissance de Léonard de Vinci", 1452), ("Naissance de Shakespeare", 1564),
                           ("Naissance de Napoléon", 1769), ("Naissance d'Albert Einstein", 1879)]),
    ("histoire", "difficile", [("Naissance d'Avicenne", 980), ("Naissance d'Ibn Battuta", 1304),
                               ("Naissance d'Ibn Khaldoun", 1332), ("Naissance de l'émir Abdelkader", 1808)]),
    ("algerie", "facile", [("Prise d'Alger par la France", 1830), ("Reddition de l'émir Abdelkader", 1847),
                           ("Déclenchement de la guerre d'indépendance", 1954), ("Indépendance de l'Algérie", 1962)]),
    ("algerie", "moyen", [("Massacres du 8 mai 1945", 1945), ("Congrès de la Soummam", 1956),
                          ("Indépendance de l'Algérie", 1962), ("Nationalisation des hydrocarbures", 1971)]),
    ("algerie", "moyen", [("L'Algérie bat la RFA au Mondial", 1982), ("Première CAN remportée par l'Algérie", 1990),
                          ("Huitième de finale au Mondial du Brésil", 2014), ("Deuxième CAN remportée par l'Algérie", 2019)]),
    ("algerie", "difficile", [("Fondation d'Alger par Bologhine ibn Ziri", 950), ("Début de la dynastie zianide à Tlemcen", 1236),
                              ("Les frères Barberousse à Alger", 1516), ("Prise d'Alger par la France", 1830)]),
    ("algerie", "moyen", [("Ben Bella premier président", 1963), ("Boumédiène prend le pouvoir", 1965),
                          ("Chadli Bendjedid président", 1979), ("Abdelaziz Bouteflika élu président", 1999)]),
    ("algerie", "difficile", [("Kateb Yacine publie Nedjma", 1956), ("Albert Camus prix Nobel", 1957),
                              ("Assia Djebar élue à l'Académie française", 2005), ("Kamel Daoud prix Goncourt", 2024)]),
    ("algerie", "difficile", [("Fondation de Timgad", 100), ("Construction de la mosquée Ketchaoua", 1612),
                              ("Construction de la Grande Poste d'Alger", 1910), ("Inauguration du Maqam Echahid", 1982)]),
    ("culture_g", "facile", [("Invention du téléphone", 1876), ("Ampoule électrique d'Edison", 1879),
                             ("Premier vol des frères Wright", 1903), ("Première télévision (Baird)", 1926)]),
    ("culture_g", "moyen", [("Naissance d'Internet (ARPANET)", 1969), ("Premier PC d'IBM", 1981),
                            ("Invention du Web", 1989), ("Création de Google", 1998)]),
    ("culture_g", "facile", [("Création de Facebook", 2004), ("Création de YouTube", 2005),
                             ("Premier iPhone", 2007), ("Création d'Instagram", 2010)]),
    ("culture_g", "facile", [("Création de Twitter", 2006), ("Création de WhatsApp", 2009),
                             ("Création de Snapchat", 2011), ("Lancement de ChatGPT", 2022)]),
    ("espace", "moyen", [("Spoutnik, premier satellite", 1957), ("Gagarine, premier homme dans l'espace", 1961),
                         ("Premier pas sur la Lune", 1969), ("Premier module de la Station spatiale internationale", 1998)]),
    ("culture_g", "difficile", [("Découverte de la pénicilline", 1928), ("Structure de l'ADN", 1953),
                                ("Première greffe du cœur", 1967), ("Clonage de la brebis Dolly", 1996)]),
    ("physique", "difficile", [("Copernic : la Terre tourne autour du Soleil", 1543), ("Newton publie les Principia", 1687),
                               ("Darwin publie L'Origine des espèces", 1859), ("Einstein : relativité restreinte", 1905)]),
    ("voitures", "moyen", [("Machine à vapeur de James Watt", 1769), ("Locomotive de Stephenson", 1829),
                           ("Première automobile de Benz", 1886), ("Ford T", 1908)]),
    ("film", "moyen", [("Première photographie (Niépce)", 1826), ("Cinématographe des frères Lumière", 1895),
                       ("Premier film parlant", 1927), ("Premier film Star Wars", 1977)]),
    ("film", "facile", [("Titanic", 1997), ("Matrix", 1999), ("Avatar", 2009), ("Avengers: Endgame", 2019)]),
    ("film", "moyen", [("Blanche-Neige (Disney)", 1937), ("Le Roi lion", 1994), ("Toy Story", 1995),
                       ("La Reine des neiges", 2013)]),
    ("film", "moyen", [("Le Parrain", 1972), ("Les Dents de la mer", 1975), ("E.T.", 1982), ("Jurassic Park", 1993)]),
    ("film", "moyen", [("Pirates des Caraïbes", 2003), ("The Dark Knight", 2008), ("Inception", 2010), ("Joker", 2019)]),
    ("series", "moyen", [("Friends", 1994), ("Les Soprano", 1999), ("Breaking Bad", 2008), ("Game of Thrones", 2011)]),
    ("anime", "moyen", [("Dragon Ball", 1986), ("One Piece", 1999), ("Naruto", 2002), ("L'Attaque des Titans", 2013)]),
    ("musique", "moyen", [("Naissance de Mozart", 1756), ("9e symphonie de Beethoven", 1824),
                          ("Premier album des Beatles", 1963), ("Thriller de Michael Jackson", 1982)]),
    ("sport", "moyen", [("Premiers Jeux olympiques modernes", 1896), ("Première Coupe du monde de football", 1930),
                        ("Premier titre mondial de Pelé", 1958), ("La France championne du monde", 1998)]),
    ("football", "facile", [("Maradona champion du monde", 1986), ("La France championne du monde", 1998),
                            ("L'Espagne championne du monde", 2010), ("Messi champion du monde", 2022)]),
    ("sport", "moyen", [("Premier titre NBA de Michael Jordan", 1991), ("Premier Wimbledon de Federer", 2003),
                        ("Usain Bolt court le 100 m en 9\"58", 2009), ("Messi champion du monde", 2022)]),
    ("nature", "difficile", [("Formation de la Terre", -4500000000), ("Disparition des dinosaures", -66000000),
                             ("Apparition d'Homo sapiens", -300000), ("Peintures de la grotte de Lascaux", -17000)]),
    ("geographie", "moyen", [("Création de l'ONU", 1945), ("Création de l'OUA (Union africaine)", 1963),
                             ("Traité de Maastricht", 1992), ("Pièces et billets en euros", 2002)]),
    ("jeuxvideo", "facile", [("Pong", 1972), ("Pac-Man", 1980), ("Super Mario Bros.", 1985), ("Minecraft", 2011)]),
    ("jeuxvideo", "facile", [("PlayStation", 1994), ("Xbox", 2001), ("Wii", 2006), ("Nintendo Switch", 2017)]),
    ("jeuxvideo", "moyen", [("Pokémon Rouge et Vert", 1996), ("GTA San Andreas", 2004),
                            ("League of Legends", 2009), ("Fortnite", 2017)]),
    ("monuments", "moyen", [("Colisée de Rome", 80), ("Début de Notre-Dame de Paris", 1163),
                            ("Début du Taj Mahal", 1632), ("Tour Eiffel", 1889)]),
    ("monuments", "moyen", [("Statue de la Liberté", 1886), ("Empire State Building", 1931),
                            ("Opéra de Sydney", 1973), ("Burj Khalifa", 2010)]),
    ("monuments", "difficile", [("Grande Mosquée de Kairouan", 670), ("Mosquée de Cordoue", 785),
                                ("Début de l'Alhambra", 1238), ("Mosquée Hassan II", 1993)]),
    ("culture_g", "moyen", [("Premier SMS", 1992), ("Création de Wikipédia", 2001),
                            ("Création du Bitcoin", 2009), ("Premier iPad", 2010)]),
]


def fmt_annee(a):
    if a <= -1000000:
        v = -a / 1e9 if a <= -1e9 else -a / 1e6
        u = "milliards" if a <= -1e9 else "millions"
        return f"il y a {v:g} {u} d'années".replace(".", ",")
    if a < 0:
        return f"{-a} av. J.-C." if a > -10000 else f"il y a {(-a):,} ans".replace(",", " ")
    return str(a)


for cat, dif, evs in CHRONOS:
    evs = sorted(evs, key=lambda e: e[1])
    assert len({e[1] for e in evs}) == 4, evs
    ajouter(type="chrono", categorie=cat, difficulte=dif,
            question="📅 Remets dans l'ordre chronologique, du plus ancien au plus récent",
            reponse=" → ".join(f"{t} ({fmt_annee(a)})" for t, a in evs),
            extra={"items": [[t, a] for t, a in evs]}, cle_extra=evs[0][0] + evs[3][0])

# ============================================================ PLUS PROCHE
# (categorie, difficulte, question, valeur, mode, unite)
NOMBRES = [
    ("monuments", "facile", "En quelle année la tour Eiffel a-t-elle été inaugurée ?", 1889, "annee", ""),
    ("histoire", "facile", "En quelle année l'homme a-t-il marché sur la Lune pour la première fois ?", 1969, "annee", ""),
    ("histoire", "facile", "En quelle année le mur de Berlin est-il tombé ?", 1989, "annee", ""),
    ("histoire", "facile", "En quelle année Christophe Colomb est-il arrivé en Amérique ?", 1492, "annee", ""),
    ("histoire", "facile", "En quelle année a commencé la Révolution française ?", 1789, "annee", ""),
    ("histoire", "moyen", "En quelle année le Titanic a-t-il coulé ?", 1912, "annee", ""),
    ("culture_g", "moyen", "En quelle année Google a-t-il été créé ?", 1998, "annee", ""),
    ("culture_g", "moyen", "En quelle année le premier iPhone est-il sorti ?", 2007, "annee", ""),
    ("histoire", "difficile", "En quelle année Napoléon est-il mort ?", 1821, "annee", ""),
    ("musique", "difficile", "En quelle année Mozart est-il né ?", 1756, "annee", ""),
    ("histoire", "facile", "En quelle année la Seconde Guerre mondiale s'est-elle terminée ?", 1945, "annee", ""),
    ("football", "moyen", "En quelle année a eu lieu la première Coupe du monde de football ?", 1930, "annee", ""),
    ("algerie", "moyen", "En quelle année le Maqam Echahid a-t-il été inauguré ?", 1982, "annee", ""),
    ("algerie", "facile", "En quelle année la France a-t-elle pris Alger ?", 1830, "annee", ""),
    ("algerie", "moyen", "En quelle année a eu lieu le Congrès de la Soummam ?", 1956, "annee", ""),
    ("algerie", "moyen", "En quelle année l'Algérie a-t-elle gagné sa première Coupe d'Afrique ?", 1990, "annee", ""),
    ("culture_g", "difficile", "Vers quelle année Gutenberg a-t-il inventé l'imprimerie ?", 1450, "annee", ""),
    ("histoire", "moyen", "En quelle année les frères Wright ont-ils fait le premier vol en avion ?", 1903, "annee", ""),
    ("film", "moyen", "En quelle année est sorti le premier film Star Wars ?", 1977, "annee", ""),
    ("culture_g", "moyen", "En quelle année Facebook a-t-il été créé ?", 2004, "annee", ""),
    ("espace", "moyen", "En quelle année Spoutnik, le premier satellite, a-t-il été lancé ?", 1957, "annee", ""),
    ("physique", "difficile", "En quelle année Albert Einstein est-il né ?", 1879, "annee", ""),
    ("histoire", "difficile", "En quelle année Constantinople est-elle tombée aux mains des Ottomans ?", 1453, "annee", ""),
    ("histoire", "difficile", "En quelle année Charlemagne a-t-il été couronné empereur ?", 800, "annee", ""),
    ("monuments", "difficile", "En quelle année le Colisée de Rome a-t-il été inauguré ?", 80, "annee", ""),
    ("jeuxvideo", "moyen", "En quelle année Super Mario Bros. est-il sorti ?", 1985, "annee", ""),
    ("film", "moyen", "En quelle année le film Titanic est-il sorti ?", 1997, "annee", ""),
    ("histoire", "moyen", "En quelle année a commencé la Première Guerre mondiale ?", 1914, "annee", ""),
    ("geographie", "facile", "Quelle est la hauteur de l'Everest (en mètres) ?", 8849, "relatif", "m"),
    ("geographie", "moyen", "Quelle est la longueur du Nil (en km) ?", 6650, "relatif", "km"),
    ("espace", "moyen", "Quelle est la distance moyenne entre la Terre et la Lune (en km) ?", 384400, "relatif", "km"),
    ("physique", "moyen", "Quelle est la vitesse de la lumière (en km par seconde) ?", 299792, "relatif", "km/s"),
    ("algerie", "moyen", "Quelle est la superficie de l'Algérie (en km²) ?", 2381741, "relatif", "km²"),
    ("monuments", "moyen", "Quelle est la hauteur de la tour Eiffel, antennes comprises (en mètres) ?", 330, "relatif", "m"),
    ("monuments", "moyen", "Quelle est la hauteur de la Burj Khalifa (en mètres) ?", 828, "relatif", "m"),
    ("geographie", "moyen", "Combien de pays sont membres de l'ONU ?", 193, "relatif", "pays"),
    ("espace", "difficile", "Quelle est la température à la surface du Soleil (en °C) ?", 5500, "relatif", "°C"),
    ("espace", "moyen", "Quelle est la distance moyenne entre la Terre et le Soleil (en millions de km) ?", 150, "relatif", "millions de km"),
    ("geographie", "difficile", "Quel est le diamètre de la Terre (en km) ?", 12742, "relatif", "km"),
    ("geographie", "difficile", "Quelle est la profondeur de la fosse des Mariannes (en mètres) ?", 11000, "relatif", "m"),
    ("animaux", "moyen", "Quelle vitesse maximale peut atteindre un guépard (en km/h) ?", 110, "relatif", "km/h"),
    ("animaux", "difficile", "Combien pèse environ une baleine bleue adulte (en tonnes) ?", 150, "relatif", "tonnes"),
    ("animaux", "moyen", "Quelle taille peut atteindre une girafe mâle (en mètres) ?", 5.5, "relatif", "m"),
    ("espace", "difficile", "Quel est l'âge de l'Univers (en milliards d'années) ?", 13.8, "relatif", "milliards d'années"),
    ("algerie", "difficile", "Quelle est l'altitude du mont Tahat, point culminant de l'Algérie (en mètres) ?", 2908, "relatif", "m"),
    ("geographie", "moyen", "Quelle est la superficie du Sahara (en millions de km²) ?", 9, "relatif", "millions de km²"),
    ("geographie", "facile", "Combien de pays compte l'Afrique ?", 54, "relatif", "pays"),
    ("culture_g", "facile", "Combien d'étoiles y a-t-il sur le drapeau des États-Unis ?", 50, "relatif", "étoiles"),
    ("langues", "difficile", "Combien de langues sont parlées dans le monde, environ ?", 7000, "relatif", "langues"),
    ("geographie", "difficile", "Quelle est la distance entre Alger et Paris à vol d'oiseau (en km) ?", 1345, "relatif", "km"),
    ("monuments", "difficile", "Quelle était la hauteur d'origine de la pyramide de Khéops (en mètres) ?", 146, "relatif", "m"),
    ("monuments", "difficile", "Quelle est la longueur totale de la Grande Muraille de Chine (en km) ?", 21196, "relatif", "km"),
    ("physique", "moyen", "Quelle est la vitesse du son dans l'air (en mètres par seconde) ?", 343, "relatif", "m/s"),
    ("culture_g", "moyen", "Combien de secondes y a-t-il dans une journée ?", 86400, "relatif", "secondes"),
    ("nba", "moyen", "Combien de titres NBA Michael Jordan a-t-il remportés ?", 6, "relatif", "titres"),
    ("sport", "moyen", "Quelle est la distance d'un marathon (en km) ?", 42.195, "relatif", "km"),
    ("corps", "moyen", "Combien de battements par minute fait le cœur d'un adulte au repos, environ ?", 70, "relatif", "battements/min"),
    ("corps", "difficile", "Combien de litres d'air un adulte respire-t-il par jour, environ ?", 11000, "relatif", "litres"),
    ("espace", "moyen", "Combien de jours dure une année sur Mars, environ ?", 687, "relatif", "jours"),
    ("geographie", "difficile", "Quelle est la superficie de la France métropolitaine (en km²) ?", 551695, "relatif", "km²"),
    ("geographie", "moyen", "Combien de fuseaux horaires compte la Russie ?", 11, "relatif", "fuseaux"),
    ("animaux", "difficile", "Combien de temps une tortue géante peut-elle vivre (en années) ?", 150, "relatif", "ans"),
]


# --- Lot 2 : en quelle annee ? (annee)
A = "annee"
for cat, dif, qu, v in [
    ("monuments", "moyen", "En quelle année la statue de la Liberté a-t-elle été inaugurée ?", 1886),
    ("monuments", "moyen", "En quelle année l'Empire State Building a-t-il été achevé ?", 1931),
    ("monuments", "moyen", "En quelle année l'Opéra de Sydney a-t-il été inauguré ?", 1973),
    ("monuments", "moyen", "En quelle année la Burj Khalifa a-t-elle été inaugurée ?", 2010),
    ("monuments", "moyen", "En quelle année le tunnel sous la Manche a-t-il ouvert ?", 1994),
    ("monuments", "difficile", "En quelle année la construction du Taj Mahal a-t-elle commencé ?", 1632),
    ("monuments", "difficile", "En quelle année la construction de Notre-Dame de Paris a-t-elle commencé ?", 1163),
    ("monuments", "facile", "En quelle année Notre-Dame de Paris a-t-elle brûlé ?", 2019),
    ("geographie", "difficile", "En quelle année le canal de Suez a-t-il été inauguré ?", 1869),
    ("geographie", "difficile", "En quelle année le canal de Panama a-t-il ouvert ?", 1914),
    ("film", "moyen", "En quelle année les frères Lumière ont-ils fait leur première projection publique ?", 1895),
    ("film", "difficile", "En quelle année est sorti Blanche-Neige, le premier long métrage de Disney ?", 1937),
    ("film", "moyen", "En quelle année est sorti le dessin animé Le Roi lion ?", 1994),
    ("film", "moyen", "En quelle année est sorti Toy Story ?", 1995),
    ("film", "moyen", "En quelle année est sorti le premier film Harry Potter ?", 2001),
    ("film", "moyen", "En quelle année est sorti le film Avatar ?", 2009),
    ("film", "moyen", "En quelle année est sorti Jurassic Park ?", 1993),
    ("film", "moyen", "En quelle année est sorti Matrix ?", 1999),
    ("film", "difficile", "En quelle année la société Disney a-t-elle été fondée ?", 1923),
    ("culture_g", "moyen", "En quelle année le premier livre Harry Potter est-il paru ?", 1997),
    ("series", "moyen", "En quelle année la série Les Simpson a-t-elle commencé ?", 1989),
    ("series", "moyen", "En quelle année la série Friends a-t-elle commencé ?", 1994),
    ("series", "moyen", "En quelle année Breaking Bad a-t-elle commencé ?", 2008),
    ("series", "moyen", "En quelle année Game of Thrones a-t-elle commencé ?", 2011),
    ("anime", "moyen", "En quelle année le manga One Piece a-t-il commencé ?", 1997),
    ("anime", "difficile", "En quelle année le manga Dragon Ball a-t-il commencé ?", 1984),
    ("anime", "moyen", "En quelle année le manga Naruto a-t-il commencé ?", 1999),
    ("anime", "moyen", "En quelle année Akira Toriyama, le créateur de Dragon Ball, est-il mort ?", 2024),
    ("culture_g", "facile", "En quelle année YouTube a-t-il été créé ?", 2005),
    ("culture_g", "moyen", "En quelle année WhatsApp a-t-il été créé ?", 2009),
    ("culture_g", "moyen", "En quelle année Wikipédia a-t-elle été créée ?", 2001),
    ("culture_g", "moyen", "En quelle année Instagram a-t-il été créé ?", 2010),
    ("culture_g", "moyen", "En quelle année Twitter a-t-il été créé ?", 2006),
    ("culture_g", "facile", "En quelle année ChatGPT a-t-il été lancé ?", 2022),
    ("culture_g", "moyen", "En quelle année le premier iPad est-il sorti ?", 2010),
    ("culture_g", "difficile", "En quelle année Amazon a-t-il été fondé ?", 1994),
    ("culture_g", "difficile", "En quelle année Microsoft a-t-il été fondé ?", 1975),
    ("culture_g", "difficile", "En quelle année Apple a-t-il été fondé ?", 1976),
    ("culture_g", "difficile", "En quelle année le premier SMS a-t-il été envoyé ?", 1992),
    ("culture_g", "moyen", "En quelle année le Web a-t-il été inventé par Tim Berners-Lee ?", 1989),
    ("culture_g", "moyen", "En quelle année le Bitcoin a-t-il été créé ?", 2009),
    ("culture_g", "difficile", "En quelle année le Coca-Cola a-t-il été inventé ?", 1886),
    ("jeuxvideo", "moyen", "En quelle année la première PlayStation est-elle sortie ?", 1994),
    ("jeuxvideo", "moyen", "En quelle année Pac-Man est-il sorti ?", 1980),
    ("jeuxvideo", "difficile", "En quelle année Tetris a-t-il été créé ?", 1984),
    ("jeuxvideo", "moyen", "En quelle année les premiers jeux Pokémon sont-ils sortis au Japon ?", 1996),
    ("jeuxvideo", "moyen", "En quelle année GTA V est-il sorti ?", 2013),
    ("jeuxvideo", "facile", "En quelle année Fortnite est-il sorti ?", 2017),
    ("jeuxvideo", "moyen", "En quelle année la version complète de Minecraft est-elle sortie ?", 2011),
    ("football", "difficile", "En quelle année a eu lieu la première Coupe d'Afrique des nations ?", 1957),
    ("algerie", "moyen", "En quelle année a été créée l'équipe de football du FLN ?", 1958),
    ("algerie", "facile", "En quelle année l'Algérie a-t-elle gagné sa deuxième Coupe d'Afrique ?", 2019),
    ("algerie", "moyen", "En quelle année l'Algérie a-t-elle battu la RFA en Coupe du monde ?", 1982),
    ("algerie", "moyen", "En quelle année l'émir Abdelkader est-il né ?", 1808),
    ("algerie", "facile", "En quelle année la guerre d'indépendance algérienne a-t-elle commencé ?", 1954),
    ("algerie", "moyen", "En quelle année ont eu lieu les manifestations du 11 décembre à Alger ?", 1960),
    ("algerie", "moyen", "En quelle année ont eu lieu les massacres de Sétif, Guelma et Kherrata ?", 1945),
    ("algerie", "moyen", "En quelle année l'Algérie a-t-elle nationalisé ses hydrocarbures ?", 1971),
    ("algerie", "difficile", "En quelle année la Grande Poste d'Alger a-t-elle été construite ?", 1910),
    ("algerie", "difficile", "En quelle année la Sonatrach a-t-elle été créée ?", 1963),
    ("algerie", "difficile", "En quelle année Assia Djebar a-t-elle été élue à l'Académie française ?", 2005),
    ("algerie", "moyen", "En quelle année Albert Camus a-t-il reçu le prix Nobel ?", 1957),
    ("algerie", "difficile", "En quelle année Kateb Yacine a-t-il publié Nedjma ?", 1956),
    ("algerie", "difficile", "En quelle année Ibn Khaldoun est-il né ?", 1332),
    ("algerie", "difficile", "En quelle année le club de la JS Kabylie a-t-il été fondé ?", 1946),
    ("algerie", "difficile", "En quelle année le Mouloudia d'Alger a-t-il été fondé ?", 1921),
    ("algerie", "difficile", "En quelle année le chanteur Cheb Hasni est-il mort ?", 1994),
    ("culture_g", "difficile", "En quelle année la pénicilline a-t-elle été découverte ?", 1928),
    ("culture_g", "difficile", "En quelle année la structure de l'ADN a-t-elle été découverte ?", 1953),
    ("culture_g", "difficile", "En quelle année a eu lieu la première greffe du cœur ?", 1967),
    ("culture_g", "moyen", "En quelle année la brebis Dolly a-t-elle été clonée ?", 1996),
    ("culture_g", "moyen", "En quelle année le téléphone a-t-il été inventé par Graham Bell ?", 1876),
    ("culture_g", "difficile", "En quelle année Edison a-t-il présenté son ampoule électrique ?", 1879),
    ("culture_g", "difficile", "En quelle année a eu lieu la première démonstration de la télévision ?", 1926),
    ("espace", "moyen", "En quelle année Youri Gagarine est-il allé dans l'espace ?", 1961),
    ("espace", "difficile", "En quelle année le télescope Hubble a-t-il été lancé ?", 1990),
    ("physique", "difficile", "En quelle année Copernic a-t-il publié que la Terre tourne autour du Soleil ?", 1543),
    ("physique", "difficile", "En quelle année Newton a-t-il publié sa loi de la gravitation ?", 1687),
    ("physique", "difficile", "En quelle année Darwin a-t-il publié L'Origine des espèces ?", 1859),
    ("physique", "difficile", "En quelle année Einstein a-t-il publié la relativité restreinte ?", 1905),
    ("physique", "difficile", "En quelle année Becquerel a-t-il découvert la radioactivité ?", 1896),
    ("physique", "difficile", "En quelle année Marie Curie a-t-elle reçu son premier prix Nobel ?", 1903),
    ("histoire", "moyen", "En quelle année a eu lieu la catastrophe de Tchernobyl ?", 1986),
    ("musique", "facile", "En quelle année Michael Jackson est-il mort ?", 2009),
    ("musique", "moyen", "En quelle année l'album Thriller est-il sorti ?", 1982),
    ("musique", "difficile", "En quelle année les Beatles ont-ils sorti leur premier album ?", 1963),
    ("musique", "moyen", "En quelle année Elvis Presley est-il mort ?", 1977),
    ("musique", "moyen", "En quelle année Bob Marley est-il mort ?", 1981),
    ("musique", "difficile", "En quelle année Beethoven est-il né ?", 1770),
    ("histoire", "moyen", "En quelle année Léonard de Vinci est-il né ?", 1452),
    ("histoire", "difficile", "En quelle année Shakespeare est-il né ?", 1564),
    ("histoire", "moyen", "En quelle année Napoléon Bonaparte est-il né ?", 1769),
    ("histoire", "difficile", "En quelle année Victor Hugo est-il né ?", 1802),
    ("histoire", "moyen", "En quelle année Gandhi a-t-il été assassiné ?", 1948),
    ("histoire", "moyen", "En quelle année l'Inde est-elle devenue indépendante ?", 1947),
    ("histoire", "moyen", "En quelle année l'ONU a-t-elle été créée ?", 1945),
    ("histoire", "moyen", "En quelle année l'URSS a-t-elle disparu ?", 1991),
    ("histoire", "facile", "En quelle année ont eu lieu les attentats du 11 septembre ?", 2001),
    ("histoire", "difficile", "En quelle année a commencé la guerre de Sécession américaine ?", 1861),
    ("histoire", "moyen", "En quelle année les États-Unis ont-ils déclaré leur indépendance ?", 1776),
    ("histoire", "difficile", "En quelle année l'esclavage a-t-il été aboli aux États-Unis ?", 1865),
    ("histoire", "moyen", "En quelle année a eu lieu la bataille de Waterloo ?", 1815),
    ("histoire", "moyen", "En quelle année Napoléon a-t-il été sacré empereur ?", 1804),
    ("histoire", "moyen", "En quelle année a eu lieu la révolution russe ?", 1917),
    ("histoire", "moyen", "En quelle année a eu lieu le krach de Wall Street ?", 1929),
    ("histoire", "facile", "En quelle année la Seconde Guerre mondiale a-t-elle commencé ?", 1939),
    ("histoire", "moyen", "En quelle année le mur de Berlin a-t-il été construit ?", 1961),
    ("histoire", "moyen", "En quelle année Nelson Mandela est-il sorti de prison ?", 1990),
    ("histoire", "facile", "En quelle année Barack Obama a-t-il été élu président ?", 2008),
    ("histoire", "difficile", "En quelle année l'Empire romain d'Occident est-il tombé ?", 476),
    ("histoire", "difficile", "En quelle année a eu lieu l'Hégire, début du calendrier musulman ?", 622),
    ("histoire", "difficile", "En quelle année la ville de Bagdad a-t-elle été fondée ?", 762),
    ("histoire", "difficile", "En quelle année a eu lieu la bataille de Poitiers ?", 732),
    ("monuments", "difficile", "En quelle année la Grande Mosquée de Kairouan a-t-elle été fondée ?", 670),
    ("geographie", "moyen", "En quelle année les pièces et billets en euros sont-ils arrivés ?", 2002),
    ("geographie", "difficile", "En quelle année l'Organisation de l'unité africaine a-t-elle été créée ?", 1963),
    ("sport", "moyen", "En quelle année ont eu lieu les premiers Jeux olympiques modernes ?", 1896),
    ("sport", "difficile", "En quelle année a eu lieu le premier Tour de France ?", 1903),
    ("football", "difficile", "En quelle année le Brésil a-t-il gagné sa première Coupe du monde ?", 1958),
    ("football", "facile", "En quelle année la France a-t-elle gagné sa première Coupe du monde ?", 1998),
    ("football", "moyen", "En quelle année Maradona a-t-il marqué le but de la « main de Dieu » ?", 1986),
    ("sport", "moyen", "En quelle année le pilote Ayrton Senna est-il mort ?", 1994),
    ("sport", "moyen", "En quelle année Usain Bolt a-t-il couru le 100 m en 9\"58 ?", 2009),
    ("football", "moyen", "En quelle année Messi a-t-il gagné son premier Ballon d'or ?", 2009),
    ("nba", "difficile", "En quelle année la NBA (alors BAA) a-t-elle été créée ?", 1946),
    ("nba", "moyen", "En quelle année Michael Jordan a-t-il gagné son premier titre NBA ?", 1991),
    ("football", "moyen", "En quelle année Pelé est-il né ?", 1940),
    ("football", "difficile", "En quelle année le Real Madrid a-t-il été fondé ?", 1902),
    ("football", "difficile", "En quelle année le FC Barcelone a-t-il été fondé ?", 1899),
    ("football", "moyen", "En quelle année a eu lieu la première Coupe du monde en Afrique ?", 2010),
    ("football", "facile", "En quelle année a eu lieu la Coupe du monde au Qatar ?", 2022),
]:
    NOMBRES.append((cat, dif, qu, v, A, ""))

# --- Lot 2 : combien ? (precision relative)
R = "relatif"
for cat, dif, qu, v, u in [
    ("geographie", "moyen", "Quelle est la hauteur du mont Blanc (en mètres) ?", 4806, "m"),
    ("geographie", "moyen", "Quelle est la hauteur du Kilimandjaro (en mètres) ?", 5895, "m"),
    ("geographie", "moyen", "Quelle est la longueur de l'Amazone (en km) ?", 6400, "km"),
    ("geographie", "difficile", "Quelle est la longueur du Danube (en km) ?", 2850, "km"),
    ("geographie", "moyen", "Quelle est la superficie de la Russie (en millions de km²) ?", 17, "millions de km²"),
    ("geographie", "moyen", "Quelle est la superficie du Canada (en millions de km²) ?", 10, "millions de km²"),
    ("geographie", "difficile", "Quelle est la profondeur maximale du lac Baïkal (en mètres) ?", 1642, "m"),
    ("nature", "difficile", "Quelle est la hauteur des chutes Victoria (en mètres) ?", 108, "m"),
    ("nature", "moyen", "Quelle est la hauteur des chutes du Niagara (en mètres) ?", 51, "m"),
    ("geographie", "difficile", "Quelle est la longueur du canal de Suez (en km) ?", 193, "km"),
    ("geographie", "difficile", "Quelle est la superficie de la mer Méditerranée (en millions de km²) ?", 2.5, "millions de km²"),
    ("geographie", "moyen", "Quelle est la longueur de l'équateur (en km) ?", 40075, "km"),
    ("geographie", "difficile", "Quelle est la superficie du Vatican (en km²) ?", 0.44, "km²"),
    ("geographie", "difficile", "Quelle est la profondeur moyenne des océans (en mètres) ?", 3700, "m"),
    ("geographie", "moyen", "Quel pourcentage de la surface de la Terre est couvert d'eau ?", 71, "%"),
    ("geographie", "moyen", "Combien de pays le Nil traverse-t-il ?", 11, "pays"),
    ("geographie", "difficile", "Quelle est la largeur du Sahara d'est en ouest (en km) ?", 4800, "km"),
    ("algerie", "moyen", "Quelle distance sépare Alger et Oran par la route (en km) ?", 430, "km"),
    ("geographie", "moyen", "Combien de pays font partie de l'Union européenne ?", 27, "pays"),
    ("geographie", "moyen", "Combien de pays sont membres de la Ligue arabe ?", 22, "pays"),
    ("geographie", "moyen", "Combien de pays sont membres de l'Union africaine ?", 55, "pays"),
    ("geographie", "difficile", "Combien de cantons compte la Suisse ?", 26, "cantons"),
    ("langues", "difficile", "Combien de langues officielles reconnaît la Constitution de l'Inde ?", 22, "langues"),
    ("monuments", "difficile", "Quelle est la hauteur du Taj Mahal (en mètres) ?", 73, "m"),
    ("monuments", "moyen", "Quelle est la hauteur de la statue de la Liberté, socle compris (en mètres) ?", 93, "m"),
    ("monuments", "moyen", "Quelle est la hauteur de la statue du Christ Rédempteur à Rio, sans le socle (en mètres) ?", 30, "m"),
    ("monuments", "difficile", "Quelle est la hauteur de l'Empire State Building, antenne comprise (en mètres) ?", 443, "m"),
    ("monuments", "difficile", "Quelle est la hauteur de la tour de Big Ben (en mètres) ?", 96, "m"),
    ("algerie", "moyen", "Quelle est la hauteur du Maqam Echahid (en mètres) ?", 92, "m"),
    ("corps", "moyen", "Combien d'os compte une main humaine ?", 27, "os"),
    ("corps", "difficile", "Combien de muscles compte le corps humain, environ ?", 640, "muscles"),
    ("corps", "moyen", "Combien pèse un cerveau humain adulte (en kg) ?", 1.4, "kg"),
    ("corps", "difficile", "Quelle est la longueur de l'intestin grêle d'un adulte (en mètres) ?", 6.5, "m"),
    ("corps", "moyen", "Combien de vertèbres compte la colonne vertébrale ?", 33, "vertèbres"),
    ("corps", "facile", "Combien de semaines dure une grossesse humaine, environ ?", 40, "semaines"),
    ("corps", "moyen", "Quel pourcentage d'eau contient le corps humain adulte, environ ?", 60, "%"),
    ("physique", "difficile", "À combien de degrés Fahrenheit l'eau bout-elle ?", 212, "°F"),
    ("physique", "difficile", "Quelle est la température du zéro absolu (en °C) ?", -273, "°C"),
    ("physique", "moyen", "Combien d'éléments compte le tableau périodique ?", 118, "éléments"),
    ("espace", "difficile", "Quel est le diamètre de la Lune (en km) ?", 3474, "km"),
    ("espace", "difficile", "Quel est le diamètre de Jupiter (en km) ?", 139820, "km"),
    ("espace", "moyen", "À quelle vitesse tourne la Station spatiale internationale (en km/h) ?", 28000, "km/h"),
    ("espace", "moyen", "À quelle altitude vole la Station spatiale internationale (en km) ?", 400, "km"),
    ("espace", "difficile", "Quelle est la température au centre du Soleil (en millions de °C) ?", 15, "millions de °C"),
    ("espace", "moyen", "Combien de minutes la lumière du Soleil met-elle pour arriver sur Terre ?", 8.3, "minutes"),
    ("espace", "difficile", "À quelle vitesse la Terre tourne-t-elle autour du Soleil (en km par seconde) ?", 30, "km/s"),
    ("jeuxsociete", "moyen", "Combien de cartes compte un jeu de tarot ?", 78, "cartes"),
    ("instruments", "difficile", "Combien de cordes a une harpe de concert ?", 47, "cordes"),
    ("nba", "moyen", "Combien de minutes dure un match de NBA (temps de jeu) ?", 48, "minutes"),
    ("nba", "moyen", "À quelle hauteur se trouve un panier de basket (en mètres) ?", 3.05, "m"),
    ("sport", "difficile", "Quelle est la longueur d'un court de tennis (en mètres) ?", 23.77, "m"),
    ("football", "difficile", "Combien pèse un ballon de football (en grammes) ?", 430, "g"),
    ("football", "moyen", "À quelle distance du but se trouve le point de penalty (en mètres) ?", 11, "m"),
    ("football", "difficile", "Quelle est la hauteur d'une cage de football (en mètres) ?", 2.44, "m"),
    ("sport", "moyen", "Quel est le record du monde du 100 m (en secondes) ?", 9.58, "s"),
    ("sport", "difficile", "Quel est le record du monde du saut en hauteur (en mètres) ?", 2.45, "m"),
    ("voitures", "difficile", "Quel est le record de vitesse d'un TGV (en km/h) ?", 574.8, "km/h"),
    ("culture_g", "moyen", "À quelle vitesse vole un avion de ligne en croisière (en km/h) ?", 900, "km/h"),
    ("animaux", "moyen", "À quelle vitesse un faucon pèlerin pique-t-il (en km/h) ?", 390, "km/h"),
    ("animaux", "moyen", "Combien pèse un éléphant d'Afrique mâle (en tonnes) ?", 6, "tonnes"),
    ("animaux", "moyen", "Quelle taille peut atteindre une autruche (en mètres) ?", 2.5, "m"),
    ("animaux", "moyen", "Combien d'heures par jour un koala dort-il, environ ?", 20, "heures"),
    ("animaux", "difficile", "Combien de chromosomes a un chien ?", 78, "chromosomes"),
    ("animaux", "difficile", "Combien de fois par minute bat le cœur d'un colibri, au maximum ?", 1200, "battements/min"),
    ("animaux", "difficile", "Quelle envergure peut atteindre un albatros hurleur (en mètres) ?", 3.5, "m"),
    ("animaux", "moyen", "Quelle longueur mesure un requin-baleine adulte, en moyenne (en mètres) ?", 12, "m"),
    ("nature", "difficile", "Quelle est la hauteur de l'arbre le plus haut du monde (en mètres) ?", 116, "m"),
    ("nature", "difficile", "Quel âge a le plus vieil arbre connu, un pin de Californie (en années) ?", 4850, "ans"),
    ("geographie", "difficile", "Quelle profondeur a atteint le forage le plus profond du monde (en km) ?", 12.2, "km"),
]:
    NOMBRES.append((cat, dif, qu, v, R, u))


def fmt_nombre(v, unite):
    s = (f"{v:,.3f}".rstrip("0").rstrip(".") if v != int(v) else f"{int(v):,}")
    s = s.replace(",", " ").replace(".", ",")
    return (s + (" " + unite if unite else "")).strip()


for cat, dif, qu, v, mode, unite in NOMBRES:
    ajouter(type="nombre", categorie=cat, difficulte=dif, question="🎯 " + qu,
            reponse=fmt_nombre(v, unite) if mode != "annee" else str(v),
            extra={"valeur": v, "mode": mode, "unite": unite})

# ================================================================ CARTES
carte = json.load(open("pwa-carte.json", encoding="utf-8"))
nb_nommer = nb_cliquer = 0
for code, nom, cap, dif, al, alc in PAYS:
    c = pycountry.countries.get(alpha_2=code.upper())
    if not c or c.numeric not in carte:
        continue
    iso = c.numeric
    b = carte[iso]["b"]
    surface = (b[2] - b[0]) * (b[3] - b[1])
    ajouter(type="carte", categorie="geographie", difficulte=dif,
            question="🗺️ Quel est le pays en orange sur la carte ?", reponse=nom, alias=al,
            extra={"iso": iso, "mode": "nommer"})
    nb_nommer += 1
    if surface >= 30:                       # assez grand pour etre touche sur un telephone
        ajouter(type="carte", categorie="geographie", difficulte=dif,
                question=f"🗺️ Touche ce pays sur la carte : {nom}", reponse=nom, alias=al,
                extra={"iso": iso, "mode": "cliquer"})
        nb_cliquer += 1

for q in OUT:
    q.pop("cle_extra", None)
json.dump(OUT, open("lot_modes.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print(len(OUT), Counter(q.get("type", q["categorie"]) for q in OUT), "carte:", nb_nommer, nb_cliquer)
