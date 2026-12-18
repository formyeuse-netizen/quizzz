# -*- coding: utf-8 -*-
"""Rend toutes les reponses acceptables en anglais.

- pays et capitales : noms anglais (pycountry + liste manuelle)
- noms communs, personnes francisees, langues... : traductions_en.py
- nombres : ecrits en anglais ("seven")
- questions "Citez..." : chaque groupe de reponses recoit ses equivalents anglais

Utilisation :
    python anglais.py           -> apercu (n'ecrit rien)
    python anglais.py --apply   -> met a jour questions.db (relancable sans doublons)
charger.py appelle aussi enrichir() pour que les futurs lots soient bilingues."""
import json
import sqlite3
import sys

from matching import normaliser as N
from pays_data import PAYS
from traductions_en import TRADUCTIONS

# Categories ou les reponses sont des noms propres (joueurs, films, marques...) :
# on n'y applique que les pays, pas le dictionnaire des noms communs.
NOMS_PROPRES = {"football", "nba", "film", "series", "anime", "musique",
                "voitures", "logos", "jeuxvideo"}

# Noms anglais usuels quand pycountry donne une forme officielle peu naturelle.
PAYS_EN_MANUEL = {
    "bo": ["Bolivia"], "cd": ["DR Congo", "DRC", "Democratic Republic of the Congo", "Congo"],
    "cg": ["Republic of the Congo", "Congo", "Congo-Brazzaville"],
    "ci": ["Ivory Coast", "Cote d'Ivoire"], "cv": ["Cape Verde", "Cabo Verde"],
    "cz": ["Czech Republic", "Czechia"], "fm": ["Micronesia"], "gb": ["United Kingdom", "UK", "Great Britain", "Britain"],
    "ir": ["Iran"], "kp": ["North Korea"], "kr": ["South Korea", "Korea"],
    "la": ["Laos"], "md": ["Moldova"], "mk": ["North Macedonia", "Macedonia"],
    "ps": ["Palestine"], "ru": ["Russia"], "sy": ["Syria"], "sz": ["Eswatini", "Swaziland"],
    "tl": ["East Timor", "Timor-Leste"], "tr": ["Turkey", "Turkiye"], "tw": ["Taiwan"],
    "tz": ["Tanzania"], "us": ["United States", "USA", "US", "America", "United States of America"],
    "va": ["Vatican", "Vatican City", "Holy See"], "ve": ["Venezuela"], "vn": ["Vietnam", "Viet Nam"],
    "bn": ["Brunei"], "xk": ["Kosovo"], "mm": ["Myanmar", "Burma"], "nl": ["Netherlands", "Holland"],
    "ae": ["United Arab Emirates", "UAE"], "ba": ["Bosnia and Herzegovina", "Bosnia"],
    "st": ["Sao Tome and Principe"], "kn": ["Saint Kitts and Nevis"],
    "vc": ["Saint Vincent and the Grenadines"], "cf": ["Central African Republic", "CAR"],
    "gm": ["Gambia", "The Gambia"], "bs": ["Bahamas", "The Bahamas"], "ph": ["Philippines"],
    "sa": ["Saudi Arabia"], "za": ["South Africa"], "nz": ["New Zealand"], "ss": ["South Sudan"],
}
CAPITALES_EN_MANUEL = {
    "koweit": ["Kuwait City"], "djibouti": ["Djibouti City"], "port-louis": ["Port Louis"],
    "luxembourg": ["Luxembourg City"], "monaco": ["Monaco"], "singapour": ["Singapore"],
    "vatican": ["Vatican City"], "andorre-la-vieille": ["Andorra la Vella"],
    "saint-marin": ["San Marino"], "la valette": ["Valletta"], "port-vila": ["Port Vila"],
    "saint-domingue": ["Santo Domingo"], "saint-georges": ["St. George's"],
    "mexico": ["Mexico City"], "guatemala": ["Guatemala City"], "panama": ["Panama City"],
    "koweït": ["Kuwait City"], "le caire": ["Cairo"], "alger": ["Algiers"], "tunis": ["Tunis"],
}


def _carte_pays():
    """norm(nom francais d'un pays ou d'une capitale) -> noms anglais."""
    try:
        import pycountry
    except ImportError:
        pycountry = None
    pays, capitales, francais = {}, {}, set()
    for code, nom, cap, _dif, al, alc in PAYS:
        en = list(PAYS_EN_MANUEL.get(code, []))
        if pycountry:
            c = pycountry.countries.get(alpha_2=code.upper())
            if c:
                for attr in ("common_name", "name"):
                    v = getattr(c, attr, None)
                    if v and "," not in v and "(" not in v:
                        en.append(v)
        en_n = {N(e) for e in en}
        francais.add(N(nom))
        francais.update(N(a) for a in al if N(a) not in en_n)
        en += [a for a in al if a.isascii()]
        for forme in [nom] + al:
            pays.setdefault(N(forme), [])
            pays[N(forme)] += [e for e in en if e not in pays[N(forme)]]
        cen = [a for a in alc if a.isascii()] + CAPITALES_EN_MANUEL.get(cap.lower(), [])
        for forme in [cap]:
            capitales.setdefault(N(forme), [])
            capitales[N(forme)] += [e for e in cen if e not in capitales[N(forme)]]
    return pays, capitales, francais


PAYS_EN, CAPITALES_EN, PAYS_FR = _carte_pays()

TRAD_N = {}
for fr, ens in TRADUCTIONS.items():
    TRAD_N.setdefault(N(fr), [])
    TRAD_N[N(fr)] += [e for e in ens if e not in TRAD_N[N(fr)]]

_UNITES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
           "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
           "seventeen", "eighteen", "nineteen"]
_DIZAINES = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def nombre_en(n):
    if n < 20:
        return _UNITES[n]
    if n < 100:
        d, u = divmod(n, 10)
        return _DIZAINES[d] + ("-" + _UNITES[u] if u else "")
    if n < 1000:
        c, r = divmod(n, 100)
        return _UNITES[c] + " hundred" + (" " + nombre_en(r) if r else "")
    if n == 1000:
        return "one thousand"
    return None


# Cluedo : les suspects ont un autre nom en anglais.
CLUEDO = {"moutarde": ["Mustard", "Colonel Mustard"], "rose": ["Scarlett", "Miss Scarlett", "Scarlet"],
          "olive": ["Green", "Reverend Green", "Mr Green"], "pervenche": ["Peacock", "Mrs Peacock"],
          "violet": ["Plum", "Professor Plum"], "leblanc": ["White", "Mrs White"]}


def traductions(formes, categorie, capitale_ok=True):
    """Liste des equivalents anglais pour un ensemble de formes francaises."""
    out = []
    for i, f in enumerate(formes):
        n = N(f)
        if not n:
            continue
        geo = []
        if i == 0 or n in PAYS_FR:
            geo += PAYS_EN.get(n, [])
        if capitale_ok and i == 0:
            geo += CAPITALES_EN.get(n, [])
        out += geo
        if i == 0 and not geo and categorie not in NOMS_PROPRES:
            out += TRAD_N.get(n, [])
        if i == 0 and n.isdigit() and len(n) <= 4:
            mot = nombre_en(int(n))
            if mot:
                out.append(mot)
                if " hundred " in mot:
                    out.append(mot.replace(" hundred ", " hundred and "))
    return out


def _fusion(liste, ajouts, reponse=None):
    vus = {N(x) for x in liste}
    if reponse:
        vus.add(N(reponse))
    nouv = list(liste)
    for a in ajouts:
        if a and N(a) and N(a) not in vus:
            nouv.append(a)
            vus.add(N(a))
    return nouv


def enrichir(reponse, alias, categorie, qtype, extra, question=""):
    """Renvoie (alias, extra) completes avec l'anglais."""
    alias = list(alias or [])
    if qtype in ("duel", "chrono", "nombre"):
        return alias, extra  # boutons / ordre / nombre : rien a taper en toutes lettres
    if qtype == "citez" and isinstance(extra, dict) and extra.get("groupes"):
        cluedo = "cluedo" in question.lower()
        groupes = []
        for g in extra["groupes"]:
            aj = traductions(g, categorie)
            if cluedo:
                aj = CLUEDO.get(N(g[0]), []) + aj
            groupes.append(_fusion(g, aj))
        extra = dict(extra, groupes=groupes)
        return alias, extra
    ajouts = traductions([reponse] + alias, categorie)
    return _fusion(alias, ajouts, reponse), extra


def appliquer(base="questions.db", ecrire=False):
    conn = sqlite3.connect(base)
    lignes = conn.execute("SELECT id, question, reponse, alias, categorie, type, extra FROM questions").fetchall()
    modif, exemples = 0, []
    par_cat = {}
    for qid, question, rep, al_txt, cat, qtype, ex_txt in lignes:
        al = json.loads(al_txt or "[]")
        ex = json.loads(ex_txt) if ex_txt else {}
        nal, nex = enrichir(rep, al, cat, qtype or "normal", ex, question)
        if nal != al or nex != ex:
            modif += 1
            par_cat[cat] = par_cat.get(cat, 0) + 1
            if len(exemples) < 40 and nal != al:
                exemples.append(f"{rep} -> +{nal[len(al):]}")
            if ecrire:
                conn.execute("UPDATE questions SET alias=?, extra=? WHERE id=?",
                             (json.dumps(nal, ensure_ascii=False),
                              json.dumps(nex, ensure_ascii=False) if ex_txt else ex_txt, qid))
    if ecrire:
        conn.commit()
    conn.close()
    return modif, par_cat, exemples


if __name__ == "__main__":
    ecrire = "--apply" in sys.argv
    modif, par_cat, ex = appliquer(ecrire=ecrire)
    print("APPLIQUE" if ecrire else "APERCU (rien ecrit)", "-", modif, "questions enrichies")
    print(par_cat)
    for e in ex:
        print("  ", e)
