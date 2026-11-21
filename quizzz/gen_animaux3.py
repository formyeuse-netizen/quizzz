# -*- coding: utf-8 -*-
"""Lot "animaux" n°3 (novembre 2026) : images verifiees + questions texte.
    py gen_animaux3.py   puis   py charger.py lot_animaux3.json
"""
import json, random, urllib.parse
from candidats_img_animaux import C as CANDIDATS

random.seed(2111)
OUT = []
A = "animaux"


def q(dif, question, reponse, *alias):
    OUT.append({"categorie": A, "difficulte": dif, "question": question,
                "reponse": reponse, "alias": list(alias)})


def citez(dif, question, groupes):
    gs = [[g] if isinstance(g, str) else list(g) for g in groupes]
    ex = ", ".join(g[0] for g in gs[:6]) + ("…" if len(gs) > 6 else "")
    OUT.append({"type": "citez", "question": question, "categorie": A, "difficulte": dif,
                "reponse": f"{ex} ({len(gs)} réponses possibles)", "alias": [],
                "extra": {"groupes": gs}})


def duel(dif, question, bonne, mauvaise):
    b = [bonne] if isinstance(bonne, str) else list(bonne)
    m = [mauvaise] if isinstance(mauvaise, str) else list(mauvaise)
    opts = [b, m]
    random.shuffle(opts)
    OUT.append({"type": "duel", "question": question, "categorie": A, "difficulte": dif,
                "reponse": b[0], "alias": b[1:], "extra": {"options": opts, "bonne": opts.index(b)}})


# ------------------------------------------------------------- IMAGES
choix = json.load(open("choix_images_animaux.json", encoding="utf-8"))
for i, (rep, al, dif, en) in enumerate(CANDIDATS):
    f = choix.get(str(i))
    if not f:
        continue
    url = ("https://commons.wikimedia.org/wiki/Special:FilePath/"
           + urllib.parse.quote(f, safe="") + "?width=500")
    OUT.append({"categorie": A, "difficulte": dif, "question": "Quel est cet animal ?",
                "reponse": rep, "alias": al, "url_image": url, "sujet_image": rep})

# ------------------------------------------------------------- LES PETITS
for animal, petit, al, dif in [
    ("de la vache", "le veau", ["veau"], "facile"), ("de la jument", "le poulain", ["poulain", "pouliche"], "facile"),
    ("de la chèvre", "le chevreau", ["chevreau", "cabri"], "moyen"), ("de la brebis", "l'agneau", ["agneau"], "facile"),
    ("du lapin", "le lapereau", ["lapereau"], "moyen"), ("de la biche", "le faon", ["faon"], "moyen"),
    ("du lion", "le lionceau", ["lionceau"], "facile"), ("de la grenouille", "le têtard", ["tetard"], "moyen"),
    ("du kangourou", "le joey", ["joey"], "difficile"), ("de l'éléphant", "l'éléphanteau", ["elephanteau"], "moyen"),
    ("de l'aigle", "l'aiglon", ["aiglon"], "moyen"), ("du loup", "le louveteau", ["louveteau"], "moyen"),
    ("du sanglier", "le marcassin", ["marcassin"], "moyen"), ("de l'âne", "l'ânon", ["anon"], "difficile"),
    ("du chameau", "le chamelon", ["chamelon"], "difficile"), ("de l'oie", "l'oison", ["oison"], "difficile"),
    ("du canard", "le caneton", ["caneton"], "moyen"), ("de la baleine", "le baleineau", ["baleineau"], "moyen"),
]:
    q(dif, f"Comment s'appelle le petit {animal} ?", petit, *al)

# ------------------------------------------------------------- LES FEMELLES
for male, femelle, al, dif in [
    ("du cheval", "la jument", ["jument"], "facile"), ("du cerf", "la biche", ["biche"], "facile"),
    ("du sanglier", "la laie", ["laie"], "difficile"), ("du lièvre", "la hase", ["hase"], "difficile"),
    ("du mouton (bélier)", "la brebis", ["brebis"], "facile"), ("du canard", "la cane", ["cane"], "moyen"),
]:
    q(dif, f"Comment s'appelle la femelle {male} ?", femelle, *al)

# ------------------------------------------------------------- LES CRIS
for animal, verbe, al, dif in [
    ("l'éléphant", "il barrit", ["barrit", "barrir", "barrissement"], "moyen"),
    ("le cheval", "il hennit", ["hennit", "hennir", "hennissement"], "facile"),
    ("le cerf", "il brame", ["brame", "bramer", "bramement"], "moyen"),
    ("le corbeau", "il croasse", ["croasse", "croasser", "croassement"], "moyen"),
    ("la grenouille", "elle coasse", ["coasse", "coasser", "coassement"], "moyen"),
    ("l'âne", "il brait", ["brait", "braire", "braiment"], "difficile"),
    ("le mouton", "il bêle", ["bele", "beler", "belement"], "facile"),
    ("la chouette", "elle hulule", ["hulule", "huler", "hululer", "hululement", "ulule"], "moyen"),
    ("le pigeon", "il roucoule", ["roucoule", "roucouler", "roucoulement"], "moyen"),
    ("le lion", "il rugit", ["rugit", "rugir", "rugissement"], "facile"),
    ("le serpent", "il siffle", ["siffle", "siffler", "sifflement"], "facile"),
    ("la vache", "elle meugle", ["meugle", "meugler", "mugit", "mugir", "beugle", "meuglement"], "facile"),
]:
    q(dif, f"Que fait {animal} quand il crie ? (le verbe)", verbe, *al)

# ------------------------------------------------------------- GROUPES ET VOCABULAIRE
q("facile", "Comment appelle-t-on un groupe de loups ?", "une meute", "meute")
q("facile", "Comment appelle-t-on un groupe de poissons qui nagent ensemble ?", "un banc", "banc")
q("moyen", "Comment appelle-t-on un groupe d'abeilles qui quitte la ruche ?", "un essaim", "essaim")
q("facile", "Comment appelle-t-on un animal qui mange de tout ?", "omnivore")
q("moyen", "Comment appelle-t-on un animal qui se nourrit d'insectes ?", "insectivore")
q("moyen", "Comment appelle-t-on un animal sans colonne vertébrale ?", "un invertébré", "invertebre")
q("moyen", "Comment appelle-t-on les mammifères qui portent leurs petits dans une poche ?", "les marsupiaux", "marsupial", "marsupiaux")
q("moyen", "Quelle science étudie les oiseaux ?", "l'ornithologie", "ornithologie")
q("difficile", "Quelle science étudie les insectes ?", "l'entomologie", "entomologie")
q("moyen", "Comment s'appelle l'enveloppe où la chenille se transforme en papillon ?", "la chrysalide", "chrysalide", "cocon")
q("facile", "Comment appelle-t-on un animal actif surtout la nuit ?", "nocturne")

# ------------------------------------------------------------- RECORDS ET CURIOSITES
q("facile", "Quel est l'animal le plus haut du monde ?", "la girafe", "girafe")
q("facile", "Quel est le plus grand oiseau du monde ?", "l'autruche", "autruche")
q("moyen", "Quel est le plus petit oiseau du monde ?", "le colibri d'Hélène", "colibri", "oiseau-mouche", "oiseau mouche", "colibri d helene")
q("moyen", "Quel est le plus grand félin du monde ?", "le tigre", "tigre", "tigre de siberie")
q("moyen", "Quel est le plus grand reptile du monde ?", "le crocodile marin", "crocodile", "crocodile marin")
q("difficile", "Quel est le plus long serpent du monde ?", "le python réticulé", "python", "python reticule")
q("moyen", "Quel est le plus grand poisson du monde ?", "le requin-baleine", "requin baleine")
q("facile", "Quel est le plus grand primate du monde ?", "le gorille", "gorille")
q("facile", "Quel est le seul mammifère capable de voler vraiment ?", "la chauve-souris", "chauve souris")
q("moyen", "Citez un mammifère qui pond des œufs (il n'y en a que deux sortes)", "l'ornithorynque", "ornithorynque", "echidne", "échidné")
q("facile", "Quel animal est l'emblème national de l'Algérie ?", "le fennec", "fennec")
q("facile", "Combien de pattes a un insecte ?", "6", "six")
q("moyen", "Combien de cœurs a une pieuvre ?", "3", "trois")
q("facile", "Combien de bras a une pieuvre ?", "8", "huit")
q("moyen", "Combien de bosses a un chameau de Bactriane ?", "2", "deux")
q("moyen", "Combien de poches (compartiments) a l'estomac d'une vache ?", "4", "quatre")
q("difficile", "Quel animal a la plus longue gestation (environ 22 mois) ?", "l'éléphant", "elephant")
q("moyen", "Quel est le seul oiseau capable de voler en arrière ?", "le colibri", "colibri", "oiseau-mouche")
q("facile", "Quel reptile est célèbre pour changer de couleur ?", "le caméléon", "cameleon")
q("difficile", "De quelle couleur est la peau de l'ours polaire, sous sa fourrure ?", "noire", "noir")
q("difficile", "De quelle couleur est le sang de la pieuvre ?", "bleu", "bleue")
q("moyen", "Pourquoi les flamants sont-ils roses ? À cause de leur…", "alimentation", "nourriture", "crevettes", "algues")
q("facile", "De quelle plante le panda géant se nourrit-il presque uniquement ?", "le bambou", "bambou")
q("moyen", "De quelles feuilles le koala se nourrit-il ?", "l'eucalyptus", "eucalyptus")
q("moyen", "Quel est le plus gros rongeur du monde ?", "le capybara", "capybara", "cabiai")
q("moyen", "Quel animal est le logo du WWF ?", "le panda géant", "panda")
q("moyen", "Quelle chenille produit la soie ?", "le ver à soie", "ver a soie", "bombyx")
q("moyen", "Quel mammifère marin porte une longue défense torsadée ?", "le narval", "narval")
q("moyen", "Quel singe est le plus proche cousin de l'homme ? (un seul suffit)", "le chimpanzé", "chimpanze", "bonobo")
q("moyen", "Sur quelle île vivait le dodo, aujourd'hui disparu ?", "l'île Maurice", "maurice", "ile maurice")
q("difficile", "Quel félin ne peut pas rentrer complètement ses griffes ?", "le guépard", "guepard")
q("facile", "Quel oiseau pond les plus gros œufs ?", "l'autruche", "autruche")
q("moyen", "De quel pays l'axolotl est-il originaire ?", "le Mexique", "mexique")
q("moyen", "Quel singe vit dans les forêts de Kabylie et de Chréa ?", "le magot", "magot", "macaque de barbarie", "macaque")
q("difficile", "Quel grand félin, emblème de l'Atlas, a disparu d'Afrique du Nord au XXe siècle ?", "le lion de l'Atlas", "lion de l atlas", "lion de barbarie", "lion")
q("difficile", "Quel grand oiseau du désert, très chassé au Sahara, fait l'objet de programmes de protection ?", "l'outarde houbara", "outarde", "houbara")
q("moyen", "Quel petit rongeur du désert saute sur ses longues pattes arrière ?", "la gerboise", "gerboise")
q("moyen", "Quel serpent du Sahara a deux petites « cornes » au-dessus des yeux ?", "la vipère à cornes", "vipere a cornes", "ceraste", "vipere")
q("difficile", "Quel scorpion d'Afrique du Nord, à queue épaisse, est l'un des plus dangereux au monde ?", "l'androctone", "androctonus", "androctone", "scorpion jaune")
q("moyen", "Quel animal pique et meurt souvent après avoir piqué un humain ?", "l'abeille", "abeille")
q("moyen", "Quel oiseau ne vole pas et est le symbole de la Nouvelle-Zélande ?", "le kiwi", "kiwi")
citez("facile", "Citez un félin",
      ["lion", "tigre", "léopard", ["panthère", "panthere"], "jaguar", ["guépard", "guepard"], "puma", "lynx",
       "ocelot", "caracal", "serval", ["chat", "chat domestique"], ["panthère des neiges", "once"], ["chat des sables"],
       ["chat sauvage"], ["margay"]])
citez("moyen", "Citez un oiseau qui ne vole pas",
      ["autruche", ["émeu", "emeu"], "kiwi", ["manchot", "pingouin"], "nandou", "casoar", ["kakapo"], "dodo"])
citez("moyen", "Citez un marsupial",
      ["kangourou", "koala", "wombat", ["opossum", "sarigue"], ["diable de tasmanie"], "wallaby", "quokka",
       ["phalanger"], ["bandicoot"]])
citez("moyen", "Citez un mammifère marin",
      ["baleine", "dauphin", "orque", "phoque", "otarie", "morse", "lamantin", "dugong", "narval",
       ["béluga", "beluga"], "cachalot", "marsouin", ["loutre de mer"], ["éléphant de mer", "elephant de mer"]])
citez("facile", "Citez un animal de la savane africaine",
      ["lion", ["éléphant", "elephant"], "girafe", ["zèbre", "zebre"], "gnou", ["hippopotame"], ["rhinocéros", "rhinoceros"],
       ["guépard", "guepard"], ["léopard", "leopard"], ["hyène", "hyene"], "gazelle", "impala", ["phacochère", "phacochere"],
       "buffle", "autruche", ["lycaon"], ["babouin"], ["suricate"], ["chacal"], ["antilope"]])
duel("facile", "Lequel est un mammifère ?", "le dauphin", "le requin")
duel("facile", "La chauve-souris est…", "un mammifère", "un oiseau")
duel("moyen", "Lequel pond des œufs ?", "l'ornithorynque", "le koala")
duel("moyen", "Lequel est un insecte ?", "la fourmi", "l'araignée")
duel("difficile", "Lequel a le plus de cœurs ?", "la pieuvre", "la baleine bleue")

json.dump(OUT, open("lot_animaux3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print(len(OUT), Counter("image" if x.get("url_image") else x.get("type", "texte") for x in OUT))
