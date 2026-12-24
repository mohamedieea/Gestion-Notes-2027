from __future__ import annotations

import argparse
import re
import shutil
from datetime import datetime
from pathlib import Path

EXPECTED_LINKS: dict[str, str] = {
    "systeme": "www/systeme/index.html",
    "word-1": "www/qcm-word/1/qcm1.html",
    "word-2": "www/qcm-word/2/qcm2.html",
    "word-3": "www/qcm-word/3/qcm3.html",
    "word-4": "www/qcm-word/4/qcm4.html",
    "word-5": "www/qcm-word/5/qcm5.html",
    "excel-1": "www/qcm-excel/1/qcm1.html",
    "excel-2": "www/qcm-excel/2/qcm2.html",
    "excel-3": "www/qcm-excel/3/qcm3.html",
    "excel-4": "www/qcm-excel/4/qcm4.html",
    "excel-5": "www/qcm-excel/5/qcm5.html",
}


def backup_file(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = path.with_suffix(path.suffix + f".{stamp}.bak")
    shutil.copy2(path, bak)
    return bak


def patch_js_catalog(js_path: Path, dry_run: bool = False) -> tuple[bool, int]:
    original = js_path.read_text(encoding="utf-8")
    updated = original
    changes = 0

    # 1. Remplace les chemins explicites .../qcm-(word|excel)/N/index.html -> qcmN.html
    pattern_dir_index = re.compile(
        r"(www/qcm-(word|excel)/([1-5])/)index\.html",
        flags=re.IGNORECASE,
    )
    updated, n1 = pattern_dir_index.sub(r"\1qcm\3.html", updated)
    changes += n1

    # 2. Dans les objets/entrées associées à word-N ou excel-N, remplace systeme/index.html
    for key, target in EXPECTED_LINKS.items():
        if key == "systeme":
            continue
        escaped = re.escape(key)
        pattern_entry = re.compile(
            rf'(["\']?{escaped}["\']?\s*:\s*\{{[^}}]*?(?:lien_quiz|qa-lien-quiz|lien|url)["\']?\s*:\s*["\'])([^"\']+)(["\'])',
            flags=re.IGNORECASE,
        )

        def repl_entry(match: re.Match[str]) -> str:
            nonlocal changes
            current_url = match.group(2)
            if "systeme/index.html" in current_url or re.search(r"/index\.html$", current_url, re.I):
                changes += 1
                return f"{match.group(1)}{target}{match.group(3)}"
            return match.group(0)

        updated = pattern_entry.sub(repl_entry, updated)

    changed = updated != original
    if changed and not dry_run:
        backup_file(js_path)
        js_path.write_text(updated, encoding="utf-8")

    return changed, changes


def patch_html_links(html_path: Path, dry_run: bool = False) -> tuple[bool, int]:
    original = html_path.read_text(encoding="utf-8")
    updated = original
    changes = 0

    pattern_dir_index = re.compile(
        r"(www/qcm-(word|excel)/([1-5])/)index\.html",
        flags=re.IGNORECASE,
    )
    updated, n = pattern_dir_index.sub(r"\1qcm\3.html", updated)
    changes += n

    changed = updated != original
    if changed and not dry_run:
        backup_file(html_path)
        html_path.write_text(updated, encoding="utf-8")

    return changed, changes


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Met à jour les liens qcm1.html..qcm5.html dans js/qm-quiz-multi.js (et optionnellement index.html / eleve.html)."
    )
    parser.add_argument(
        "--project-dir",
        type=Path,
        default=Path("."),
        help="Dossier racine du projet (par défaut : dossier courant)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simule les modifications sans écrire sur le disque",
    )
    args = parser.parse_args()

    root = args.project_dir.resolve()
    js_file = root / "js" / "qm-quiz-multi.js"

    if not js_file.exists():
        raise SystemExit(f"Fichier introuvable : {js_file}")

    js_changed, js_count = patch_js_catalog(js_file, dry_run=args.dry_run)
    print(f"[JS] {js_file.name} : modifié={js_changed}, remplacements={js_count}")

    for name in ("index.html", "eleve.html"):
        html_file = root / name
        if html_file.exists():
            h_changed, h_count = patch_html_links(html_file, dry_run=args.dry_run)
            print(f"[HTML] {name} : modifié={h_changed}, remplacements={h_count}")


if __name__ == "__main__":
    main()