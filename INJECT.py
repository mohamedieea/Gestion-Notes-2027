import argparse
import re
from pathlib import Path

SCORM_MARKER_START = "/* ELEVE_SCORM_BRIDGE_V4_START */"
SCORM_MARKER_END = "/* ELEVE_SCORM_BRIDGE_V4_END */"

# Blocs précédents à supprimer proprement des fichiers HTML et JS
OLD_HTML_BLOCKS = [
    (r"<!--\s*QUIZ_PARENT_BRIDGE_START\s*-->", r"<!--\s*QUIZ_PARENT_BRIDGE_END\s*-->"),
    (r"<!--\s*QUIZ_BRIDGE_START\s*-->", r"<!--\s*QUIZ_BRIDGE_END\s*-->"),
    (r"<!--\s*ELEVE_BRIDGE_START\s*-->", r"<!--\s*ELEVE_BRIDGE_END\s*-->"),
    (r"<!--\s*ELEVE_BRIDGE_v3_START\s*-->", r"<!--\s*ELEVE_BRIDGE_v3_END\s*-->"),
]

OLD_JS_BLOCKS = [
    (r"/\*\s*QUIZ_SCORM_BRIDGE_START\s*\*/", r"/\*\s*QUIZ_SCORM_BRIDGE_END\s*\*/"),
    (r"/\*\s*ELEVE_BRIDGE_START\s*\*/", r"/\*\s*ELEVE_BRIDGE_END\s*\*/"),
    (r"/\*\s*ELEVE_BRIDGE_v3_START\s*\*/", r"/\*\s*ELEVE_BRIDGE_v3_END\s*\*/"),
    (r"/\*\s*ELEVE_SCORM_BRIDGE_V4_START\s*\*/", r"/\*\s*ELEVE_SCORM_BRIDGE_V4_END\s*\*/"),
]

SCORM_BRIDGE_TEMPLATE = """
/* ELEVE_SCORM_BRIDGE_V4_START */
(function () {
  if (typeof window === "undefined" || window.__eleveScormBridgeV4) return;
  window.__eleveScormBridgeV4 = true;

  var FIXED_QUIZ_KEY = "__QUIZ_KEY__";
  var lastSentSig = "";
  var lastSentAt = 0;

  function resolveQuizKey() {
    if (FIXED_QUIZ_KEY && FIXED_QUIZ_KEY !== "auto") return FIXED_QUIZ_KEY;
    var p = ((window.location && window.location.pathname) || "").replace(/\\\\/g, "/").toLowerCase();
    var m = p.match(/qcm-(word|excel)\\/(\\d+)\\//);
    if (m) return m[1] + "-" + m[2];
    if (p.indexOf("/systeme/") !== -1) return "systeme";
    return "systeme";
  }

  function sendScoreToEleve(rawScore, isScale100, source) {
    var val = parseFloat(String(rawScore).replace(",", "."));
    if (isNaN(val)) return;

    var note20 = isScale100 ? (val / 100) * 20 : val;
    note20 = Math.max(0, Math.min(20, Math.round(note20 * 100) / 100));

    var key = resolveQuizKey();
    var sig = key + "|" + note20;
    var now = Date.now();
    if (sig === lastSentSig && (now - lastSentAt) < 3000) return;
    lastSentSig = sig;
    lastSentAt = now;

    var payload = {
      type: "QUIZ_RESULT",
      quizKey: key,
      quizId: key,
      quizUrl: window.location ? window.location.href : "",
      note: note20,
      score: note20,
      maxScore: 20,
      source: source || "scorm_v4"
    };

    try {
      if (window.parent && window.parent !== window) {
        window.parent.postMessage(payload, "*");
      }
      if (window.opener && !window.opener.closed) {
        window.opener.postMessage(payload, "*");
      }
      console.log("[ELEVE_BRIDGE_V4] Note transmise :", note20, "/ 20 | quizKey =", key);
    } catch (err) {
      console.warn("[ELEVE_BRIDGE_V4] Erreur postMessage :", err);
    }
  }

  window.envoyerNoteEleve = function (note20) {
    sendScoreToEleve(note20, false, "manuel");
  };

  // 1) Hook direct sur SetScormScore (appelé par Ludiscape sur la page bilan)
  var origSetScormScore = window.SetScormScore;
  window.SetScormScore = function (score) {
    var res = typeof origSetScormScore === "function"
      ? origSetScormScore.apply(this, arguments)
      : undefined;
    sendScoreToEleve(score, true, "SetScormScore");
    return res;
  };

  // 2) Hook de sécurité sur SetScormComplete
  var origSetScormComplete = window.SetScormComplete;
  window.SetScormComplete = function () {
    var res = typeof origSetScormComplete === "function"
      ? origSetScormComplete.apply(this, arguments)
      : undefined;
    if (typeof window.scormProcessScore !== "undefined" && window.scormProcessScore !== null) {
      sendScoreToEleve(window.scormProcessScore, true, "SetScormComplete");
    }
    return res;
  };

  // 3) Filet de sécurité DOM si un quiz n'a pas de bloc <type>note</type>
  function scanBilanDom() {
    if (!document.body) return;
    var txt = (document.body.innerText || "").replace(/\\s+/g, " ");
    var m = txt.match(/Votre\\s+note\\s*:?\\s*(\\d+(?:[.,]\\d+)?)\\s*\\/\\s*(\\d+(?:[.,]\\d+)?)/i);
    if (m) {
      var n = parseFloat(m[1].replace(",", "."));
      var max = parseFloat(m[2].replace(",", ".")) || 20;
      if (!isNaN(n) && max > 0) {
        sendScoreToEleve((n / max) * 20, false, "dom_bilan");
      }
    }
  }

  window.addEventListener("DOMContentLoaded", function () {
    if (!document.body) return;
    var obs = new MutationObserver(scanBilanDom);
    obs.observe(document.body, { childList: true, subtree: true, characterData: true });
  });
})();
/* ELEVE_SCORM_BRIDGE_V4_END */
""".strip()


def infer_quiz_key(quiz_root: Path, www_dir: Path) -> str:
    rel = quiz_root.relative_to(www_dir).as_posix().lower()
    m = re.search(r"qcm-(word|excel)/(\d+)", rel)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    if rel == "systeme" or rel.startswith("systeme/"):
        return "systeme"
    return rel.replace("/", "-")


def clean_html(content: str) -> str:
    updated = content
    for start_pat, end_pat in OLD_HTML_BLOCKS:
        updated = re.sub(start_pat + r".*?" + end_pat + r"\s*", "", updated, flags=re.DOTALL)
    # Supprime aussi l'ancien bloc QUIZ_BRIDGE_V2 sans balise de fin
    updated = re.sub(
        r"<!--\s*QUIZ_BRIDGE_V2\s*-->\s*<script>.*?</script>\s*",
        "",
        updated,
        flags=re.DOTALL,
    )
    return updated


def patch_scorm_js(content: str, quiz_key: str) -> str:
    updated = content
    for start_pat, end_pat in OLD_JS_BLOCKS:
        updated = re.sub(start_pat + r".*?" + end_pat + r"\s*", "", updated, flags=re.DOTALL)
    bridge = SCORM_BRIDGE_TEMPLATE.replace("__QUIZ_KEY__", quiz_key)
    return updated.rstrip() + "\n\n" + bridge + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Nettoie et corrige tous les quiz Ludiscape dans www.")
    parser.add_argument("www_dir", nargs="?", default="www", help="Chemin vers le dossier www")
    parser.add_argument("--dry-run", action="store_true", help="Simuler sans modifier les fichiers")
    args = parser.parse_args()

    www = Path(args.www_dir).resolve()
    if not www.exists():
        print(f"Erreur : dossier introuvable -> {www}")
        return

    # Supprime les éventuels fichiers .bak qui encombrent le dépôt
    bak_files = list(www.rglob("*.bak*"))
    for bf in bak_files:
        if not args.dry_run:
            bf.unlink()
    if bak_files:
        print(f"[CLEAN] {len(bak_files)} fichier(s) .bak supprimé(s).")

    html_cleaned = 0
    for html_file in sorted(www.rglob("*.html")):
        if html_file.name == "test.html":
            continue
        src = html_file.read_text(encoding="utf-8", errors="replace")
        dst = clean_html(src)
        if dst != src:
            if not args.dry_run:
                html_file.write_text(dst, encoding="utf-8")
            html_cleaned += 1
            print(f"[HTML NETTOYÉ] {html_file.relative_to(www)}")

    scorm_patched = 0
    for scorm_file in sorted(www.rglob("scorm.js")):
        # Remonte de javascript/scorm.js vers le dossier racine du quiz
        quiz_dir = scorm_file.parent.parent
        qkey = infer_quiz_key(quiz_dir, www)
        src = scorm_file.read_text(encoding="utf-8", errors="replace")
        dst = patch_scorm_js(src, qkey)
        if dst != src:
            if not args.dry_run:
                scorm_file.write_text(dst, encoding="utf-8")
            scorm_patched += 1
            print(f"[SCORM CORRIGÉ] {scorm_file.relative_to(www)} -> quizKey='{qkey}'")

    print(
        f"\nTerminé ({'simulation' if args.dry_run else 'appliqué'}) : "
        f"{html_cleaned} HTML nettoyé(s), {scorm_patched} scorm.js mis à jour."
    )


if __name__ == "__main__":
    main()