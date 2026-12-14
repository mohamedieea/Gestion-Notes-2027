import shutil
from pathlib import Path


def backup(path: Path):
    if path.exists():
        bak = path.with_suffix(path.suffix + ".bak_corr")
        if not bak.exists():
            shutil.copy2(path, bak)
            print(f"Sauvegarde : {bak}")


def patch_scorm_js():
    candidates = [
        Path("www/systeme/javascript/scorm.js"),
        Path("systeme/javascript/scorm.js"),
    ]
    scorm_path = next((p for p in candidates if p.exists()), None)
    if not scorm_path:
        print("scorm.js introuvable.")
        return

    backup(scorm_path)
    content = scorm_path.read_text(encoding="utf-8")

    # Nettoyer d'anciens blocs injectes si presents
    for marker in [
        "// === PONT AUTOMATIQUE VERS PAGE ÉLÈVE ===",
        "// === PONT AUTOMATIQUE VERS PAGE ÉLÈVE (eleve.html) ===",
    ]:
        idx = content.find(marker)
        if idx != -1:
            content = content[:idx].rstrip()

    # Eviter de doubler l'appel dans SetScormScore
    hook_call = 'if (typeof _envoyerNoteEleve === "function") _envoyerNoteEleve(score, "score");'
    if hook_call not in content and "function SetScormScore(score) {" in content:
        content = content.replace(
            "function SetScormScore(score) {",
            f"function SetScormScore(score) {{\n  {hook_call}",
            1,
        )

    bridge = """

// === PONT AUTOMATIQUE VERS PAGE ÉLÈVE ===
var _dernierScoreEnvoye = null;
var _horodatageEnvoi = 0;

function _envoyerNoteEleve(score, origine) {
  if (!window.parent || window.parent === window) return;

  var totalQ = (typeof N_T !== "undefined") ? parseFloat(N_T) : 0;
  var bonnes = (typeof N_F !== "undefined") ? parseFloat(N_F) : NaN;
  var scoreNum = parseFloat(score);

  // Ignorer uniquement un appel initial vide avant toute question
  if (origine === "score" && isNaN(scoreNum) && totalQ <= 0) return;

  var noteSur20 = 0;
  if (totalQ > 0 && !isNaN(bonnes)) {
    noteSur20 = +((bonnes / totalQ) * 20).toFixed(2);
  } else if (!isNaN(scoreNum)) {
    noteSur20 = scoreNum <= 20 ? +scoreNum.toFixed(2) : +((scoreNum / 100) * 20).toFixed(2);
  }

  noteSur20 = Math.max(0, Math.min(20, noteSur20));

  // Eviter les doublons identiques dans les 2 secondes
  var maintenant = Date.now();
  if (_dernierScoreEnvoye === noteSur20 && (maintenant - _horodatageEnvoi) < 2000) {
    return;
  }

  _dernierScoreEnvoye = noteSur20;
  _horodatageEnvoi = maintenant;
  console.log("[PONT SCORM] Envoi QUIZ_RESULT :", noteSur20, "/ 20 (origine:", origine, ")");
  window.parent.postMessage({ type: "QUIZ_RESULT", note: noteSur20 }, "*");
}

(function () {
  var _origComplete = typeof window.SetScormComplete === "function" ? window.SetScormComplete : null;
  window.SetScormComplete = function () {
    var res = _origComplete ? _origComplete.apply(this, arguments) : undefined;
    _envoyerNoteEleve(typeof N_F !== "undefined" ? N_F : 0, "complete");
    return res;
  };
})();
"""
    scorm_path.write_text(content + bridge, encoding="utf-8")
    print(f"Mis a jour : {scorm_path}")


def patch_eleve_html(path: Path):
    if not path.exists():
        return
    backup(path)
    html = path.read_text(encoding="utf-8")

    # Corriger le lien par defaut si necessaire
    html = html.replace('return "systeme/index.html";', 'return "www/systeme/index.html";')
    html = html.replace('url === "index.html" || url === "index_2.html" || url === "systeme/index_2.html"',
                        'url === "index.html" || url === "index_2.html" || url === "systeme/index_2.html" || url === "systeme/index.html"')

    start_tag = 'window.addEventListener("message",'
    end_tag = 'document.getElementById("massar-input").addEventListener("keydown"'
    s_idx = html.find(start_tag)
    e_idx = html.find(end_tag)

    listener_code = """window.addEventListener("message", async (event) => {
      if (!event.data || event.data.type !== "QUIZ_RESULT") return;
      console.log("[ELEVE] Resultat recu :", event.data);

      if (!appState) {
        appState = { students: {}, quiz_config: { semestre: "S1", colonne: "activite", max_essais: 3 } };
      }

      let eleve = currentStudent;
      if (eleve && eleve.matricule && appState.students) {
        const mat = String(eleve.matricule).trim().toUpperCase();
        for (const list of Object.values(appState.students)) {
          if (!Array.isArray(list)) continue;
          const match = list.find(s => String(s.matricule || "").trim().toUpperCase() === mat);
          if (match) {
            eleve = match;
            currentStudent = match;
            break;
          }
        }
      }

      if (!eleve) {
        console.warn("[ELEVE] Aucun eleve actif pour enregistrer le resultat.");
        return;
      }

      const noteObtenue = Math.max(0, Math.min(20, parseFloat(event.data.note) || 0));
      const qc = appState.quiz_config || {};
      const maxEssais = parseInt(qc.max_essais, 10) || 3;

      if (!Array.isArray(eleve.quiz_essais)) eleve.quiz_essais = [];
      if (eleve.quiz_essais.length < maxEssais) {
        eleve.quiz_essais.push(noteObtenue);
      }

      const moyenne = +(
        eleve.quiz_essais.reduce((acc, v) => acc + (parseFloat(v) || 0), 0) /
        eleve.quiz_essais.length
      ).toFixed(2);

      const sem = qc.semestre || "S1";
      const col = qc.colonne || "activite";
      if (!eleve.notes || typeof eleve.notes !== "object") eleve.notes = { S1: {}, S2: {} };
      if (!eleve.notes[sem] || typeof eleve.notes[sem] !== "object") eleve.notes[sem] = {};
      eleve.notes[sem][col] = moyenne;
      if (col === "cc3") eleve.notes[sem].tp = moyenne;

      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(appState));
      } catch (err) {
        console.error("[ELEVE] Erreur localStorage :", err);
      }

      const frame = document.getElementById("quiz-frame");
      const container = document.getElementById("quiz-container");
      if (frame) frame.src = "about:blank";
      if (container) container.style.display = "none";
      afficherInterfaceEleve();

      try {
        await sauvegarderBaseDonnees();
      } catch (err) {
        console.error("[ELEVE] Erreur Supabase :", err);
      }
    });

    """

    if s_idx != -1 and e_idx != -1:
        html = html[:s_idx] + listener_code + html[e_idx:]

    path.write_text(html, encoding="utf-8")
    print(f"Mis a jour : {path}")


if __name__ == "__main__":
    patch_scorm_js()
    for rel in ["eleve.html", "www/eleve.html"]:
        patch_eleve_html(Path(rel))
    print("Correction terminee.")