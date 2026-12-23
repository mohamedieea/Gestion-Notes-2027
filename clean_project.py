import json
import re
from pathlib import Path

# ==============================================================================
# CONFIGURATION : Dépôt officiel Gestion-Notes-2027
# ==============================================================================
GITHUB_USER = "mohamedieea"
TARGET_REPO_NAME = "Gestion-Notes-2027"
OLD_REPO_NAMES = ["Gestion_Notes_Web", "Gestion-Notes-2026", "Gestion-Notes-2028", "Gestion_Notes_2028"]
# ==============================================================================

PROJECT_DIR = Path(__file__).resolve().parent
TARGET_BASE_URL = f"https://{GITHUB_USER}.github.io/{TARGET_REPO_NAME}/"


def check_local_assets(html_path: Path):
    """Vérifie que tous les fichiers CSS/JS locaux référencés existent bien."""
    content = html_path.read_text(encoding="utf-8")
    refs = re.findall(r'(?:src|href)=["\']([^"\']+)["\']', content)
    missing = []
    for ref in refs:
        if ref.startswith(("http://", "https://", "data:", "#", "mailto:", "javascript:")):
            continue
        clean_ref = ref.split("?")[0].split("#")[0]
        target = (html_path.parent / clean_ref).resolve()
        if not target.exists():
            missing.append(ref)
    return missing


def detect_quiz_path() -> str:
    """Détecte l'emplacement réel du fichier index du quiz dans le projet."""
    candidates = [
        "www/systeme/index.html",
        "systeme/index.html",
        "quiz/index.html",
        "www/quiz/index.html",
    ]
    for rel in candidates:
        if (PROJECT_DIR / rel).is_file():
            return rel
    for p in PROJECT_DIR.rglob("index.html"):
        if p.parent != PROJECT_DIR and ".git" not in p.parts and "node_modules" not in p.parts:
            return p.relative_to(PROJECT_DIR).as_posix()
    return "www/systeme/index.html"


def normalize_repo_urls(text: str) -> str:
    for old_name in OLD_REPO_NAMES:
        text = text.replace(old_name, TARGET_REPO_NAME)
    return text


def fix_capacitor_config():
    cap_file = PROJECT_DIR / "capacitor.config.json"
    if not cap_file.is_file():
        print("[ATTENTION] capacitor.config.json introuvable.")
        return

    data = json.loads(cap_file.read_text(encoding="utf-8"))
    old_url = data.get("server", {}).get("url", "")
    if "server" not in data:
        data["server"] = {}
    data["server"]["url"] = TARGET_BASE_URL

    cap_file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[CORRIGÉ] capacitor.config.json : '{old_url}' -> '{TARGET_BASE_URL}'")


def fix_html_links(quiz_path: str):
    idx_file = PROJECT_DIR / "index.html"
    if idx_file.is_file():
        html = idx_file.read_text(encoding="utf-8")
        html_new = re.sub(
            r'(id="qa-lien-quiz"[^>]*value=")[^"]*(")',
            rf'\g<1>{quiz_path}\g<2>',
            html,
        )
        html_new = normalize_repo_urls(html_new)

        if html_new != html:
            idx_file.write_text(html_new, encoding="utf-8")
            print(f"[CORRIGÉ] index.html : lien quiz -> '{quiz_path}' et URLs -> '{TARGET_REPO_NAME}'.")
        else:
            print("[OK]      index.html : liens déjà conformes.")

    elv_file = PROJECT_DIR / "eleve.html"
    if elv_file.is_file():
        html = elv_file.read_text(encoding="utf-8")
        html_new = re.sub(
            r'return\s+["\'](?:www/)?systeme/index(?:_2)?\.html["\'];',
            f'return "{quiz_path}";',
            html,
        )
        html_new = normalize_repo_urls(html_new)

        if html_new != html:
            elv_file.write_text(html_new, encoding="utf-8")
            print(f"[CORRIGÉ] eleve.html : fallback quiz -> '{quiz_path}' et URLs -> '{TARGET_REPO_NAME}'.")
        else:
            print("[OK]      eleve.html : liens déjà conformes.")


def fix_workflows():
    wf_dir = PROJECT_DIR / ".github" / "workflows"
    if not wf_dir.is_dir():
        return
    for yml in wf_dir.glob("*.y*ml"):
        content = yml.read_text(encoding="utf-8")
        updated = normalize_repo_urls(content)
        if updated != content:
            yml.write_text(updated, encoding="utf-8")
            print(f"[CORRIGÉ] Workflow GitHub : {yml.relative_to(PROJECT_DIR)}")


def main():
    print("=" * 70)
    print(f"CONFIGURATION SUR LE DÉPÔT : {TARGET_BASE_URL}")
    print("=" * 70)

    fix_capacitor_config()
    quiz_path = detect_quiz_path()
    print(f"[INFO]    Emplacement détecté pour le Quiz : {quiz_path}")
    fix_html_links(quiz_path)
    fix_workflows()

    print("-" * 70)
    print("VÉRIFICATION DES RESSOURCES LOCALES :")
    for page in ("index.html", "eleve.html"):
        p = PROJECT_DIR / page
        if p.is_file():
            missing = check_local_assets(p)
            if missing:
                print(f"[ERREUR]  {page} référence des fichiers introuvables : {missing}")
            else:
                print(f"[OK]      {page} : toutes les ressources locales existent.")
    print("=" * 70)


if __name__ == "__main__":
    main()