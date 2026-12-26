# -*- coding: utf-8 -*-
"""
CLEAN_ELEVE.py
Retire QUIZ_BRIDGE_V2 (et V1) des fichiers eleve.html
pour ne PAS interférer avec le portail élève.
"""
from pathlib import Path
import re

ROOT = Path(r"C:\Users\mohamed\Documents\GitHub\Gestion-Notes-2027")

BLOC_RE = re.compile(
    r"<!--\s*QUIZ_BRIDGE_V[12]\s*-->.*?</\s*script\s*>\s*",
    re.DOTALL | re.IGNORECASE,
)

# On nettoie UNIQUEMENT eleve.html (racine + www/)
CIBLES = [
    ROOT / "eleve.html",
    ROOT / "www" / "eleve.html",
]

for f in CIBLES:
    if not f.exists():
        print(f"⚠️  Absent : {f}")
        continue
    raw = f.read_bytes()
    bom = b""
    if raw.startswith(b"\xef\xbb\xbf"):
        bom = b"\xef\xbb\xbf"
        raw = raw[3:]
    contenu = raw.decode("utf-8", errors="replace")

    if "QUIZ_BRIDGE_V" not in contenu:
        print(f"✔️  Déjà propre : {f.name}")
        continue

    nouveau = BLOC_RE.sub("", contenu)
    f.write_bytes(bom + nouveau.encode("utf-8"))
    print(f"🧽 Nettoyé     : {f}")