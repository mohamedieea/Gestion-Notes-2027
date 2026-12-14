import shutil
from pathlib import Path

# Dossiers cibles : racine (.) et sous-dossier (www)
ROOT_DIRS = [Path("."), Path("www")]


def backup_file(path: Path):
    if path.exists():
        bak = path.with_suffix(path.suffix + ".bak_quiz")
        if not bak.exists():
            shutil.copy2(path, bak)
            print(f"📦 Sauvegarde : {bak}")


def update_scorm_js():
    candidates = [
        Path("www/systeme/javascript/scorm.js"),
        Path("systeme/javascript/scorm.js"),
    ]
    scorm_path = next((c for c in candidates if c.exists()), None)
    if not scorm_path:
        print("❌ scorm.js introuvable dans www/systeme/javascript/ ou systeme/javascript/")
        return

    backup_file(scorm_path)
    content = scorm_path.read_text(encoding="utf-8")

    bridge_code = """
// === PONT AUTOMATIQUE VERS PAGE ÉLÈVE (eleve.html) ===
var scoreDejaTransmis = false;
var _origSetScormScore = typeof SetScormScore === "function" ? SetScormScore : null;

function SetScormScore(score) {
  if (typeof score !== "undefined" && score !== null) {
    if (!scoreDejaTransmis && window.parent && window.parent !== window) {
      var noteSur20 = (typeof N_T !== "undefined" && N_T > 0)
        ? +((parseFloat(N_F) / parseFloat(N_T)) * 20).toFixed(2)
        : +((parseFloat(score) / 100) * 20).toFixed(2);
      noteSur20 = Math.max(0, Math.min(20, noteSur20));
      scoreDejaTransmis = true;
      window.parent.postMessage({ type: "QUIZ_RESULT", note: noteSur20 }, "*");
    }
  }
  if (_origSetScormScore) {
    return _origSetScormScore.apply(this, arguments);
  }
}
"""
    if "QUIZ_RESULT" not in content:
        content = content + "\n" + bridge_code
        scorm_path.write_text(content, encoding="utf-8")
        print(f"✅ Pont postMessage ajouté dans : {scorm_path}")
    else:
        print(f"ℹ️ Pont déjà présent dans : {scorm_path}")


def update_index_html(base_dir: Path):
    p = base_dir / "index.html"
    if not p.exists():
        return
    backup_file(p)
    html = p.read_text(encoding="utf-8")

    # 1. Bouton Espace Élève sur l'écran d'accueil
    auth_target = '<p id="pwd-error" style="color:#f87171; margin:0;"></p>'
    auth_addon = """<p id="pwd-error" style="color:#f87171; margin:0;"></p>
    <div style="margin-top:14px; padding-top:12px; border-top:1px solid #374151; text-align:center;">
      <a href="eleve.html" style="display:inline-block; padding:9px 18px; border-radius:6px; background:#10b981; color:#fff; text-decoration:none; font-weight:bold;">
        🎓 Espace Élève (Auto-évaluation / Quiz)
      </a>
    </div>"""
    if "eleve.html" not in html and auth_target in html:
        html = html.replace(auth_target, auth_addon, 1)

    # 2. Onglet dans la barre latérale
    nav_target = '<button class="nav-btn" data-tab="params">'
    nav_addon = """<button class="nav-btn" data-tab="quiz-admin">
          <span class="nav-icon">🎯</span>
          <span>Auto-évaluation (Quiz)</span>
        </button>
        <button class="nav-btn" data-tab="params">"""
    if 'data-tab="quiz-admin"' not in html and nav_target in html:
        html = html.replace(nav_target, nav_addon, 1)

    # 3. Panneau de configuration Quiz Professeur
    section_target = "</section>\n    </main>"
    quiz_section = """</section>

      <!-- 8. GESTION AUTO-ÉVALUATION / QUIZ (PROF) -->
      <section id="tab-quiz-admin" class="tab-panel">
        <header class="view-header">
          <h2>🎯 Gestion de l'Auto-évaluation &amp; Quiz Élèves</h2>
          <p class="view-subtitle">Activer/masquer l'évaluation, planifier les dates/heures et choisir la colonne cible des notes (moyenne de 3 essais).</p>
        </header>

        <div class="card">
          <form id="form-quiz-admin" class="ctk-form" style="display:grid; grid-template-columns:repeat(auto-fit, minmax(240px, 1fr)); gap:14px;">
            <div class="form-row">
              <label for="qa-active">État de l'évaluation :</label>
              <select id="qa-active" class="ctk-select">
                <option value="true">🟢 Activée (Visible aux élèves)</option>
                <option value="false">🔴 Masquée (Fermée)</option>
              </select>
            </div>

            <div class="form-row">
              <label for="qa-titre">Titre de l'évaluation :</label>
              <input type="text" id="qa-titre" class="ctk-input" value="Auto-évaluation Informatique (TC)" required />
            </div>

            <div class="form-row">
              <label for="qa-semestre">Semestre cible :</label>
              <select id="qa-semestre" class="ctk-select">
                <option value="S1">Semestre 1 (S1)</option>
                <option value="S2">Semestre 2 (S2)</option>
              </select>
            </div>

            <div class="form-row">
              <label for="qa-colonne">Colonne cible des notes :</label>
              <select id="qa-colonne" class="ctk-select">
                <option value="activite">Activité (0.25)</option>
                <option value="cc1">C1 (Contrôle 1)</option>
                <option value="cc2">C2 (Contrôle 2)</option>
                <option value="cahier">Cahier</option>
                <option value="cc3">C3 (TP1)</option>
                <option value="cc4">C4 (TP2)</option>
              </select>
            </div>

            <div class="form-row">
              <label for="qa-date-debut">Date &amp; Heure d'ouverture :</label>
              <input type="datetime-local" id="qa-date-debut" class="ctk-input" />
            </div>

            <div class="form-row">
              <label for="qa-date-fin">Date &amp; Heure de fermeture :</label>
              <input type="datetime-local" id="qa-date-fin" class="ctk-input" />
            </div>

            <div class="form-row">
              <label for="qa-max-essais">Nombre maximum d'essais :</label>
              <input type="number" id="qa-max-essais" class="ctk-input" min="1" max="5" value="3" />
            </div>

            <div class="form-row">
              <label for="qa-lien-quiz">Lien ou fichier du Quiz :</label>
              <input type="text" id="qa-lien-quiz" class="ctk-input" value="systeme/index.html" placeholder="systeme/index.html" />
            </div>

            <div style="grid-column: 1 / -1; display:flex; gap:10px; align-items:center; margin-top:8px;">
              <button type="submit" class="btn-primary">💾 Enregistrer et synchroniser (Cloud + Local)</button>
              <a href="eleve.html" target="_blank" class="btn-outline" style="text-decoration:none;">👁️ Aperçu page Élève</a>
            </div>
          </form>
        </div>
      </section>
    </main>"""
    if 'id="tab-quiz-admin"' not in html and section_target in html:
        html = html.replace(section_target, quiz_section, 1)

    # Corriger éventuellement index_2.html -> index.html s'il existe déjà
    html = html.replace("systeme/index_2.html", "systeme/index.html")
    p.write_text(html, encoding="utf-8")
    print(f"✅ Mis à jour : {p}")


def update_data_js(base_dir: Path):
    p = base_dir / "js" / "data.js"
    if not p.exists():
        return
    backup_file(p)
    content = p.read_text(encoding="utf-8")

    if "quiz_config" not in content:
        content = content.replace(
            "cahier_journal: parsed.cahier_journal || []",
            "cahier_journal: parsed.cahier_journal || [],\n          quiz_config: parsed.quiz_config || {}"
        )
        content = content.replace(
            "cahier_journal: [],",
            "cahier_journal: [],\n      quiz_config: {},"
        )
        content = content.replace(
            "massar_meta: cloudState.massar_meta || {}",
            "massar_meta: cloudState.massar_meta || {},\n            quiz_config: cloudState.quiz_config || {}"
        )
        p.write_text(content, encoding="utf-8")
        print(f"✅ Mis à jour : {p}")


def update_app_js(base_dir: Path):
    p = base_dir / "js" / "app.js"
    if not p.exists():
        return
    backup_file(p)
    content = p.read_text(encoding="utf-8")

    target_reset = 'document.getElementById("btn-reset-demo").addEventListener("click", () => {'
    quiz_bind = """// ==================== 8. GESTION AUTO-ÉVALUATION (PROF) ====================
    const formQuizAdmin = document.getElementById("form-quiz-admin");
    if (formQuizAdmin) {
      formQuizAdmin.addEventListener("submit", (e) => {
        e.preventDefault();
        this.store.state.quiz_config = {
          active: document.getElementById("qa-active").value === "true",
          titre: document.getElementById("qa-titre").value.trim() || "Auto-évaluation Informatique",
          semestre: document.getElementById("qa-semestre").value,
          colonne: document.getElementById("qa-colonne").value,
          date_debut: document.getElementById("qa-date-debut").value,
          date_fin: document.getElementById("qa-date-fin").value,
          max_essais: parseInt(document.getElementById("qa-max-essais").value, 10) || 3,
          lien_quiz: document.getElementById("qa-lien-quiz").value.trim() || "systeme/index.html"
        };
        this.store.save();
        this.showToast("✅ Paramètres de l'auto-évaluation enregistrés et synchronisés.");
      });
    }

    """ + target_reset

    if "form-quiz-admin" not in content and target_reset in content:
        content = content.replace(target_reset, quiz_bind, 1)

    target_refresh = "this.renderParamsForm();"
    if "this.renderQuizAdminForm();" not in content and target_refresh in content:
        content = content.replace(target_refresh, "this.renderParamsForm();\n    this.renderQuizAdminForm();", 1)

    method_code = """
  renderQuizAdminForm() {
    const qc = this.store.state.quiz_config || {
      active: false,
      titre: "Auto-évaluation Informatique (TC)",
      semestre: "S1",
      colonne: "activite",
      date_debut: "",
      date_fin: "",
      max_essais: 3,
      lien_quiz: "systeme/index.html"
    };
    const elActive = document.getElementById("qa-active");
    if (!elActive) return;
    elActive.value = String(!!qc.active);
    document.getElementById("qa-titre").value = qc.titre || "";
    document.getElementById("qa-semestre").value = qc.semestre || "S1";
    document.getElementById("qa-colonne").value = qc.colonne || "activite";
    document.getElementById("qa-date-debut").value = qc.date_debut || "";
    document.getElementById("qa-date-fin").value = qc.date_fin || "";
    document.getElementById("qa-max-essais").value = qc.max_essais || 3;
    document.getElementById("qa-lien-quiz").value = (qc.lien_quiz || "systeme/index.html").replace("index_2.html", "index.html");
  }
"""
    target_class_end = 'document.addEventListener("DOMContentLoaded", () => {'
    if "renderQuizAdminForm()" not in content and target_class_end in content:
        idx = content.find(target_class_end)
        last_brace = content.rfind("}", 0, idx)
        if last_brace != -1:
            content = content[:last_brace] + method_code + "\n}\n\n" + content[idx:]

    content = content.replace("systeme/index_2.html", "systeme/index.html")
    p.write_text(content, encoding="utf-8")
    print(f"✅ Mis à jour : {p}")


def write_eleve_html(base_dir: Path):
    if not base_dir.exists():
        return
    p = base_dir / "eleve.html"
    backup_file(p)

    eleve_html = """<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Espace Élève — Lycée Ibn Al-Yassamine</title>
  <link rel="icon" href="data:," />
  <script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>
  <script>
    (function () {
      const SUPABASE_URL = "https://jvmvzmexysifivrlmqfm.supabase.co";
      const SUPABASE_KEY = "sb_publishable_dSf-6hXaFtJXB6eOC6EUsQ_uHxbYnB6";
      if (window.supabase && typeof window.supabase.createClient === "function") {
        const client = window.supabase.createClient(SUPABASE_URL, SUPABASE_KEY, {
          auth: { persistSession: false, autoRefreshToken: false }
        });
        window.supabaseClient = client;
        window.supabaseAuthClient = client;
      }
    })();
  </script>
  <script src="js/supabase-client.js"></script>
  <style>
    * { box-sizing: border-box; font-family: 'Segoe UI', sans-serif; }
    body { margin: 0; background: #0f172a; color: #1e293b; min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 16px; }
    .box { background: #fff; width: 100%; max-width: 900px; border-radius: 12px; padding: 24px; box-shadow: 0 12px 30px rgba(0,0,0,0.35); }
    .header { background: #1e3a8a; color: #fff; padding: 14px 18px; border-radius: 8px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; }
    .header h2 { margin: 0; font-size: 1.15rem; }
    .btn { padding: 10px 18px; border: none; border-radius: 6px; font-weight: bold; cursor: pointer; font-size: 0.95rem; }
    .btn-blue { background: #2563eb; color: #fff; }
    .btn-green { background: #16a34a; color: #fff; }
    .btn-red { background: #ef4444; color: #fff; }
    .input-field { width: 100%; padding: 11px 12px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 1rem; margin-top: 6px; }
    .alert { padding: 12px 15px; border-radius: 8px; margin: 14px 0; font-weight: 600; }
    .alert-warn { background: #fef3c7; color: #92400e; border: 1px solid #f59e0b; }
    .alert-ok { background: #dcfce7; color: #166534; border: 1px solid #22c55e; }
    .notes-bar { display: grid; grid-template-columns: repeat(auto-fit, minmax(105px, 1fr)); gap: 8px; margin: 14px 0; }
    .note-pill { background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px; text-align: center; }
    .note-pill small { display: block; color: #64748b; font-weight: bold; }
    .note-pill strong { font-size: 1.15rem; color: #0f172a; }
    iframe { width: 100%; height: 620px; border: 1px solid #cbd5e1; border-radius: 8px; margin-top: 12px; }
  </style>
</head>
<body>
  <div class="box">
    <div id="login-view" style="max-width:400px; margin:auto; text-align:center;">
      <h2 style="color:#1e3a8a; margin-top:0;">🎓 Espace Élève — Informatique</h2>
      <p style="color:#64748b; font-size:0.9rem;">Lycée Ibn Al-Yassamine | Année 2026/2027</p>
      <div style="text-align:left; margin:16px 0;">
        <label style="font-weight:600;">Code Massar (Mot de passe) :</label>
        <input type="text" id="massar-input" class="input-field" placeholder="Ex: C171058699" autocomplete="off" />
      </div>
      <button class="btn btn-blue" style="width:100%;" onclick="seConnecterEleve()">Entrer</button>
      <p id="login-status" style="color:#dc2626; font-weight:600; margin-top:12px;"></p>
      <div style="margin-top:16px;">
        <a href="index.html" style="color:#64748b; font-size:0.85rem; text-decoration:none;">← Accès Enseignant</a>
      </div>
    </div>

    <div id="student-view" style="display:none;">
      <div class="header">
        <div>
          <h2 id="st-fullname">Élève</h2>
          <small id="st-meta" style="color:#dbeafe;"></small>
        </div>
        <button class="btn btn-red" onclick="location.reload()">Quitter</button>
      </div>

      <div class="notes-bar" id="st-notes-bar"></div>
      <div id="eval-status-zone"></div>

      <div id="quiz-container" style="display:none;">
        <iframe id="quiz-frame" src=""></iframe>
      </div>
    </div>
  </div>

  <script>
    const STORAGE_KEY = "gestion_notes_ibn_alyassamine_v8";
    let appState = null;
    let currentClass = "";
    let currentStudent = null;

    async function chargerBaseDonnees() {
      if (window.SupabaseDB && typeof window.SupabaseDB.fetchParametres === "function") {
        try {
          const params = await window.SupabaseDB.fetchParametres();
          if (params && params.etat_gestion_notes) {
            appState = JSON.parse(params.etat_gestion_notes);
            localStorage.setItem(STORAGE_KEY, JSON.stringify(appState));
            return;
          }
        } catch (e) {
          console.warn("Lecture Cloud indisponible, utilisation du cache local :", e);
        }
      }
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) appState = JSON.parse(raw);
    }

    async function sauvegarderBaseDonnees() {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(appState));
      if (window.SupabaseDB && typeof window.SupabaseDB.setParametre === "function") {
        try {
          await window.SupabaseDB.setParametre(
            "etat_gestion_notes",
            JSON.stringify(appState),
            "État complet de l'application Gestion Notes"
          );
        } catch (e) {
          console.error("Erreur sync Supabase :", e);
        }
      }
    }

    async function seConnecterEleve() {
      const status = document.getElementById("login-status");
      const code = document.getElementById("massar-input").value.trim().toUpperCase();
      if (!code) {
        status.textContent = "Veuillez saisir votre Code Massar.";
        return;
      }

      status.style.color = "#2563eb";
      status.textContent = "Vérification en cours...";
      await chargerBaseDonnees();

      if (!appState || !appState.students) {
        status.style.color = "#dc2626";
        status.textContent = "Base de données des classes introuvable.";
        return;
      }

      for (const [cls, list] of Object.entries(appState.students)) {
        if (!Array.isArray(list)) continue;
        const found = list.find((s) => (s.matricule || "").trim().toUpperCase() === code);
        if (found) {
          currentClass = cls;
          currentStudent = found;
          afficherInterfaceEleve();
          return;
        }
      }

      status.style.color = "#dc2626";
      status.textContent = "Code Massar introuvable.";
    }

    function normaliserLienQuiz(lien) {
      let url = (lien || "").trim();
      if (!url || url === "index.html" || url === "index_2.html" || url === "systeme/index_2.html") {
        return "systeme/index.html";
      }
      return url;
    }

    function afficherInterfaceEleve() {
      document.getElementById("login-view").style.display = "none";
      document.getElementById("student-view").style.display = "block";

      const qc = appState.quiz_config || { active: false, semestre: "S1", colonne: "activite", max_essais: 3 };
      const sem = qc.semestre || "S1";
      const notes = (currentStudent.notes && currentStudent.notes[sem]) || {};

      document.getElementById("st-fullname").textContent = `👋 ${currentStudent.nom}`;
      document.getElementById("st-meta").textContent = `Classe : ${currentClass} | Code Massar : ${currentStudent.matricule} | Semestre : ${sem}`;

      const cols = [
        { k: "cc1", l: "C1" }, { k: "cc2", l: "C2" }, { k: "activite", l: "Activité" },
        { k: "cahier", l: "Cahier" }, { k: "cc3", l: "C3 (TP1)" }, { k: "cc4", l: "C4 (TP2)" }
      ];
      document.getElementById("st-notes-bar").innerHTML = cols.map(c => `
        <div class="note-pill"><small>${c.l}</small><strong>${notes[c.k] !== "" && notes[c.k] !== undefined ? notes[c.k] : "-"}</strong></div>
      `).join("");

      const zone = document.getElementById("eval-status-zone");
      const now = new Date();
      const debut = qc.date_debut ? new Date(qc.date_debut) : null;
      const fin = qc.date_fin ? new Date(qc.date_fin) : null;

      if (!qc.active) {
        zone.innerHTML = `<div class="alert alert-warn">⏸️ Aucune auto-évaluation n'est activée par le professeur actuellement.</div>`;
        return;
      }
      if (debut && now < debut) {
        zone.innerHTML = `<div class="alert alert-warn">⏳ L'évaluation « ${qc.titre} » ouvrira le ${debut.toLocaleString("fr-FR")}.</div>`;
        return;
      }
      if (fin && now > fin) {
        zone.innerHTML = `<div class="alert alert-warn">🔒 L'évaluation « ${qc.titre} » est terminée depuis le ${fin.toLocaleString("fr-FR")}.</div>`;
        return;
      }

      if (!currentStudent.quiz_essais) currentStudent.quiz_essais = [];
      const maxEssais = qc.max_essais || 3;
      const essaisFaits = currentStudent.quiz_essais.length;
      const moyenneActuelle = essaisFaits > 0
        ? (currentStudent.quiz_essais.reduce((a, b) => a + b, 0) / essaisFaits).toFixed(2)
        : "-";

      if (essaisFaits >= maxEssais) {
        zone.innerHTML = `<div class="alert alert-ok">✅ Vous avez terminé vos ${maxEssais} essais (${currentStudent.quiz_essais.join(" ; ")}). Note moyenne enregistrée : <strong>${moyenneActuelle} / 20</strong>.</div>`;
        return;
      }

      const lienFinal = normaliserLienQuiz(qc.lien_quiz);
      zone.innerHTML = `
        <div class="alert alert-ok" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
          <div>
            🎯 <strong>${qc.titre}</strong><br/>
            <small>Essais utilisés : ${essaisFaits} / ${maxEssais} | Moyenne actuelle : ${moyenneActuelle}/20</small>
          </div>
          <button class="btn btn-green" onclick="demarrerEvaluation('${lienFinal}')">
            Démarrer l'essai N°${essaisFaits + 1}
          </button>
        </div>
      `;
    }

    function demarrerEvaluation(urlQuiz) {
      const container = document.getElementById("quiz-container");
      const frame = document.getElementById("quiz-frame");
      frame.src = urlQuiz;
      container.style.display = "block";
    }

    window.addEventListener("message", async (event) => {
      if (!event.data || event.data.type !== "QUIZ_RESULT" || !currentStudent) return;
      const noteObtenue = Math.max(0, Math.min(20, parseFloat(event.data.note) || 0));
      const qc = appState.quiz_config || {};
      const maxEssais = qc.max_essais || 3;

      if (!currentStudent.quiz_essais) currentStudent.quiz_essais = [];
      if (currentStudent.quiz_essais.length >= maxEssais) return;

      currentStudent.quiz_essais.push(noteObtenue);
      const moyenne = +(currentStudent.quiz_essais.reduce((a, b) => a + b, 0) / currentStudent.quiz_essais.length).toFixed(2);

      const sem = qc.semestre || "S1";
      const col = qc.colonne || "activite";
      if (!currentStudent.notes) currentStudent.notes = { S1: {}, S2: {} };
      if (!currentStudent.notes[sem]) currentStudent.notes[sem] = {};
      currentStudent.notes[sem][col] = moyenne;
      if (col === "cc3") currentStudent.notes[sem].tp = moyenne;

      await sauvegarderBaseDonnees();
      document.getElementById("quiz-container").style.display = "none";
      afficherInterfaceEleve();
    });

    document.getElementById("massar-input").addEventListener("keydown", function(e) {
      if (e.key === "Enter") { e.preventDefault(); seConnecterEleve(); }
    });
  </script>
</body>
</html>
"""
    p.write_text(eleve_html, encoding="utf-8")
    print(f"✅ Écrit : {p}")


if __name__ == "__main__":
    print("=== Intégration automatique dans racine (.) et (www/) ===")
    update_scorm_js()
    for d in ROOT_DIRS:
        if d.exists():
            update_index_html(d)
            update_data_js(d)
            update_app_js(d)
            write_eleve_html(d)
    print("\n🎉 Terminé ! Pensez à pousser les changements sur GitHub Desktop (Commit + Push).")