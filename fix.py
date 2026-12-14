from pathlib import Path


def patch_scorm():
    scorm_path = Path("www/systeme/javascript/scorm.js")
    if not scorm_path.exists():
        print("Fichier www/systeme/javascript/scorm.js introuvable.")
        return

    content = scorm_path.read_text(encoding="utf-8")
    idx = content.find("// === PONT MULTI-SORTIES")
    if idx != -1:
        content = content[:idx].rstrip()

    bridge = """

// === PONT MULTI-SORTIES VERS PAGE ÉLÈVE ===
(function () {
  var dejaEnvoye = false;

  function calculerNoteSur20(valExterne) {
    var total = (typeof window.N_T !== "undefined") ? parseFloat(window.N_T) : 0;
    var bonnes = (typeof window.N_F !== "undefined") ? parseFloat(window.N_F) : NaN;
    var ext = parseFloat(valExterne);

    if (total > 0 && !isNaN(bonnes)) {
      return Math.max(0, Math.min(20, +((bonnes / total) * 20).toFixed(2)));
    }
    if (!isNaN(ext)) {
      var sur20 = ext <= 20 ? ext : (ext / 100) * 20;
      return Math.max(0, Math.min(20, +sur20.toFixed(2)));
    }
    return 0;
  }

  window._transmettreScoreParent = function (val, origine) {
    if (dejaEnvoye || !window.parent || window.parent === window) return;
    var note = calculerNoteSur20(val);
    dejaEnvoye = true;
    console.log("[PONT SCORM] Note calculee :", note, "/ 20 depuis", origine, "| N_F:", window.N_F, "N_T:", window.N_T, "val:", val);
    window.parent.postMessage({ type: "QUIZ_RESULT", note: note }, "*");
  };

  function envelopperFonction(nom) {
    var fn = window[nom];
    if (typeof fn !== "function" || fn._estEnveloppee) return;
    var wrapper = function () {
      var res = fn.apply(this, arguments);
      try {
        window._transmettreScoreParent(arguments[0], nom);
      } catch (e) {
        console.error("[PONT SCORM] Erreur hook " + nom + ":", e);
      }
      return res;
    };
    wrapper._estEnveloppee = true;
    window[nom] = wrapper;
  }

  setTimeout(function () {
    ["SetScormScore", "SetScormComplete", "LMSFinish", "CommitData"].forEach(envelopperFonction);
  }, 500);
})();
"""
    scorm_path.write_text(content + bridge, encoding="utf-8")
    print("Mis a jour : www/systeme/javascript/scorm.js")


if __name__ == "__main__":
    patch_scorm()