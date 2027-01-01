#!/usr/bin/env python3
"""Corrige l'erreur 404 des quiz (chemin « www/www/... »).

Placez ce script à la racine du projet (à côté du dossier www), puis :
    python corriger_quiz.py
Les originaux sont copiés dans un dossier de sauvegarde à côté du projet.
Le script peut être relancé sans risque.
"""
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

PROJET = Path(__file__).resolve().parent
FICHIERS = ["www/eleve.html", "www/index.html", "www/js/app.js", "www/js/qm-quiz-multi.js"]

# 'www/qcm-...', 'www/systeme/...' et 'www/jeux.html' écrits dans le code
LITTERAL = re.compile(r"""(["'`])www/(?=qcm-|systeme/|jeux\.html)""")

# expression JavaScript qui nettoie un lien déjà enregistré (Supabase, navigateur)
NETTOYER = r".replace(/^(\.?\/)?(www\/)+/i, '')"

# (fichier, texte d'origine, texte corrigé)
REMPLACEMENTS = [
    ("www/eleve.html",
     'const url = (lien || "").trim();\n      if (url && url !== "index.html"',
     'const url = (lien || "").trim()' + NETTOYER + ';\n      if (url && url !== "index.html"'),
    ("www/js/qm-quiz-multi.js",
     "const val = String(rawUrl || '').trim();",
     "const val = String(rawUrl || '').trim()" + NETTOYER + ";"),
    ("www/js/qm-quiz-multi.js",
     "url: p.lien, module:",
     "url: p.lien" + NETTOYER + ", module:"),
    ("www/js/qm-quiz-multi.js",
     r"const lien = el('qm-chemin').value.trim().replace(/^\/+/, '');",
     r"const lien = el('qm-chemin').value.trim().replace(/^\/+/, '')" + NETTOYER + ";"),
    ("www/js/qm-quiz-multi.js",
     r"!/^www\/[^:?#]+\.html$/i.test(lien)",
     r"!/^[^:?#]+\.html$/i.test(lien)"),
    ("www/js/qm-quiz-multi.js", "chemin du type www/dossier/quiz.html", "chemin du type dossier/quiz.html"),
    ("www/js/qm-quiz-multi.js", 'placeholder="www/dossier/quiz.html"', 'placeholder="dossier/quiz.html"'),
    ("www/index.html", "Ex: www/systeme/", "Ex: systeme/"),
]


def main():
    manquants = [f for f in FICHIERS if not (PROJET / f).is_file()]
    if manquants:
        print("Erreur : placez le script à la racine du projet. Introuvable :", ", ".join(manquants))
        return 1

    resultats = {}
    for nom in FICHIERS:
        brut = (PROJET / nom).read_bytes().decode("utf-8")
        crlf = "\r\n" in brut
        texte = brut.replace("\r\n", "\n")
        for fichier, avant, apres in REMPLACEMENTS:
            if fichier != nom or apres in texte:
                continue
            if avant in texte:
                texte = texte.replace(avant, apres)
            else:
                print(f"Attention : passage non trouvé dans {nom} : {avant[:50]!r}")
        texte = LITTERAL.sub(r"\1", texte)
        if crlf:
            texte = texte.replace("\n", "\r\n")
        if texte != brut:
            resultats[nom] = texte

    if not resultats:
        print("Rien à modifier : le projet est déjà corrigé.")
        return 0

    sauvegarde = PROJET.parent / f"{PROJET.name}_avant_correction_{datetime.now():%Y%m%d_%H%M%S}"
    for nom, texte in resultats.items():
        copie = sauvegarde / nom
        copie.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJET / nom, copie)
        (PROJET / nom).write_bytes(texte.encode("utf-8"))
        print("Corrigé :", nom)
    print("Sauvegarde :", sauvegarde)
    return 0


if __name__ == "__main__":
    sys.exit(main())
