from pathlib import Path
import re

URL = "https://jvmvzmexysifivrlmqfm.supabase.co"
KEY = "sb_publishable_dSf-6hXaFtJXB6eOC6EUsQ_uHxbYnB6"

fichier = Path("eleve.html")

if not fichier.exists():
    raise FileNotFoundError("Fichier eleve.html introuvable")

contenu = fichier.read_text(encoding="utf-8")

nouveau, n_url = re.subn(
    r'const SUPABASE_URL\s*=\s*"[^"]*";',
    f'const SUPABASE_URL = "{URL}";',
    contenu,
    count=1
)

nouveau, n_key = re.subn(
    r'const SUPABASE_KEY\s*=\s*"[^"]*";',
    f'const SUPABASE_KEY = "{KEY}";',
    nouveau,
    count=1
)

if n_url != 1 or n_key != 1:
    raise RuntimeError("Configuration Supabase introuvable")

sauvegarde = fichier.with_suffix(".html.bak")
sauvegarde.write_text(contenu, encoding="utf-8")

fichier.write_text(nouveau, encoding="utf-8")

print("✅ Clé Supabase injectée avec succès")
print("✅ Sauvegarde créée :", sauvegarde)
print("✅ Fichier corrigé :", fichier)