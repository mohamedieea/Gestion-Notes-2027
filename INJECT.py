import os
import re
import shutil
from datetime import datetime

NEW_TP_PENALITES_JS = """(() => {
  'use strict';

  const DEFAULT_PIN = '2412';
  const $ = (id) => document.getElementById(id);
  const app = () => window.app;
  const context = () => ({
    cls: $('tp-classe')?.value || '',
    sem: 'S' + ($('tp-semestre')?.value || '1')
  });
  const list = () => {
    const c = context();
    return app()?.store?.getClassStudents(c.cls) || [];
  };
  const chosen = () => list().find((s) => s.matricule === $('tp-pen-eleve')?.value);
  const setStatus = (s) => {
    const el = $('tp-pen-status');
    if (el) el.textContent = s;
  };

  function getExpectedPin() {
    const fromConfig = app()?.appConfigService?.getConfig?.()?.password_tp;
    const fromInput = $('param-password')?.value;
    return String(fromConfig || fromInput || DEFAULT_PIN).trim() || DEFAULT_PIN;
  }

  function verifyPin(label) {
    const entered = window.prompt(`Mot de passe requis (${label}) :`);
    if (entered === null) return false;
    if (entered.trim() !== getExpectedPin()) {
      window.alert('Mot de passe incorrect.');
      setStatus('Confirmation refusée : mot de passe incorrect.');
      return false;
    }
    return true;
  }

  const ALLOWED_ADJUSTMENTS = new Set([
    -3, -2.5, -2.25, -2, -1.5, -1.25, -1, -0.75, -0.5,
    0,
    0.5, 0.75, 1, 1.25, 1.5, 2, 2.25, 2.5, 3
  ]);

  function getTargetMode() {
    return $('tp-pen-target')?.value || 'cc3_tp';
  }

  function getAdjustmentValue() {
    const sel = $('tp-pen-deduction');
    const customInput = $('tp-pen-custom-adj');
    if (!sel) return 0;
    if (sel.value === 'custom') {
      if (customInput) customInput.style.display = 'inline-block';
      const v = Number(customInput?.value);
      return Number.isFinite(v) ? v : NaN;
    }
    if (customInput) customInput.style.display = 'none';
    return Number(sel.value);
  }

  function readNoteValue(notes, target) {
    if (!notes) return '';
    if (target === 'cc1') return notes.cc1 ?? '';
    if (target === 'cc2') return notes.cc2 ?? '';
    if (target === 'cc3') return notes.cc3 ?? '';
    if (target === 'tp') return notes.tp ?? '';
    return notes.cc3 ?? notes.tp ?? '';
  }

  function writeNoteValue(notes, target, valStr) {
    if (target === 'cc1') {
      notes.cc1 = valStr;
    } else if (target === 'cc2') {
      notes.cc2 = valStr;
    } else if (target === 'cc3') {
      notes.cc3 = valStr;
    } else if (target === 'tp') {
      notes.tp = valStr;
    } else if (target === 'all') {
      notes.cc1 = valStr;
      notes.cc2 = valStr;
      notes.cc3 = valStr;
      notes.tp = valStr;
    } else {
      notes.cc3 = valStr;
      notes.tp = valStr;
    }
  }

  function updateFinal() {
    const baseRaw = ($('tp-pen-base')?.value ?? '').trim();
    const adj = getAdjustmentValue();
    const baseNum = Number(baseRaw);
    const validBase = baseRaw !== '' && Number.isFinite(baseNum) && baseNum >= 0 && baseNum <= 20;
    const selVal = $('tp-pen-deduction')?.value;
    const validAdj = Number.isFinite(adj) && (selVal === 'custom' || ALLOWED_ADJUSTMENTS.has(adj));
    if (!validBase || !validAdj) {
      if ($('tp-pen-final')) $('tp-pen-final').textContent = '—';
      return null;
    }
    const finalNote = Math.max(0, Math.min(20, Number((baseNum + adj).toFixed(2))));
    if ($('tp-pen-final')) $('tp-pen-final').textContent = finalNote.toFixed(2);
    return finalNote;
  }

  function loadStudent() {
    const s = chosen();
    const sem = context().sem;
    const target = getTargetMode();
    const details = s?.tp_penalites?.[sem];
    const existing = readNoteValue(s?.notes?.[sem], target);
    if ($('tp-pen-base')) $('tp-pen-base').value = details?.base ?? existing;
    const adj = details?.ajustement ?? details?.retrait;
    const sel = $('tp-pen-deduction');
    if (sel && adj !== undefined) {
      const numAdj = Number(adj);
      const signedAdj =
        numAdj > 0 && !String(adj).startsWith('-')
          ? numAdj
          : details?.retrait && numAdj > 0
          ? -numAdj
          : numAdj;
      const optExists = [...sel.options].some((o) => Number(o.value) === signedAdj);
      if (optExists) {
        sel.value = String(signedAdj);
        if ($('tp-pen-custom-adj')) $('tp-pen-custom-adj').style.display = 'none';
      } else {
        sel.value = 'custom';
        if ($('tp-pen-custom-adj')) {
          $('tp-pen-custom-adj').style.display = 'inline-block';
          $('tp-pen-custom-adj').value = String(signedAdj);
        }
      }
    }
    updateFinal();
    setStatus(s ? `Modification limitée à ${s.nom} (${target.toUpperCase()}).` : 'Aucun élève sélectionné.');
  }

  function refresh() {
    const sel = $('tp-pen-eleve');
    if (!sel) return;
    const old = sel.value;
    const students = list();
    sel.replaceChildren(...students.map((s) => new Option(`${s.nom} (${s.matricule})`, s.matricule)));
    if (students.some((s) => s.matricule === old)) sel.value = old;
    loadStudent();
  }

  async function save() {
    const s = chosen();
    const c = context();
    const finalNote = updateFinal();
    if (!s || finalNote === null) {
      setStatus('Sélectionnez un élève, une note initiale (0–20) et un ajustement valide.');
      return;
    }
    const base = Number($('tp-pen-base').value);
    const adj = getAdjustmentValue();
    const target = getTargetMode();
    const n = s.notes?.[c.sem];
    if (!n) {
      setStatus('Notes du semestre introuvables.');
      return;
    }

    const previous = {
      cc1: n.cc1,
      cc2: n.cc2,
      cc3: n.cc3,
      tp: n.tp,
      detail: s.tp_penalites?.[c.sem] ? JSON.parse(JSON.stringify(s.tp_penalites[c.sem])) : undefined
    };
    const oldVal = readNoteValue(n, target) || 'vide';
    const adjLabel = adj >= 0 ? `+${adj}` : `${adj}`;
    const isConfirmedBefore = Boolean(previous.detail?.confirmed);
    const promptTitle = isConfirmedBefore
      ? 'MODIFICATION APRÈS CONFIRMATION — Confirmer uniquement pour cet élève ?'
      : 'Confirmer uniquement pour cet élève ?';

    if (
      !confirm(
        `Élève : ${s.nom}\\n` +
          `Classe : ${c.cls} / ${c.sem}\\n` +
          `Cible : ${target.toUpperCase()}\\n` +
          `Ancienne note : ${oldVal}\\n` +
          `Note initiale : ${base}/20\\n` +
          `Ajustement : ${adjLabel}\\n` +
          `Nouvelle note : ${finalNote}/20\\n\\n` +
          promptTitle
      )
    ) {
      return;
    }

    const guardLabel = isConfirmedBefore
      ? 'Modifier note après confirmation'
      : 'Confirmer la note de cet élève';
    if (!verifyPin(guardLabel)) return;

    const btn = $('tp-pen-save');
    if (btn) btn.disabled = true;
    try {
      s.tp_penalites ??= {};
      const prevHistory = Array.isArray(previous.detail?.history) ? previous.detail.history : [];
      const entry = {
        date: new Date().toISOString(),
        target,
        ancienneNote: oldVal,
        base,
        ajustement: adj,
        finale: finalNote,
        postConfirmationEdit: isConfirmedBefore,
        pinVerified: true
      };
      s.tp_penalites[c.sem] = {
        base,
        ajustement: adj,
        retrait: adj < 0 ? Math.abs(adj) : 0,
        target,
        finale: finalNote,
        confirmed: true,
        history: [...prevHistory, entry]
      };
      writeNoteValue(n, target, String(finalNote));
      if (typeof app()?.store?.saveAndSync === 'function') await app().store.saveAndSync();
      else app()?.store?.save?.();
      app()?.refreshAllViews?.();
      setStatus(`Note enregistrée (${target.toUpperCase()}) pour ${s.nom} : ${finalNote}/20 (${adjLabel}) [PIN OK].`);
    } catch (e) {
      n.cc1 = previous.cc1;
      n.cc2 = previous.cc2;
      n.cc3 = previous.cc3;
      n.tp = previous.tp;
      if (previous.detail === undefined) delete s.tp_penalites?.[c.sem];
      else s.tp_penalites[c.sem] = previous.detail;
      setStatus('Échec de sauvegarde : ' + e.message);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    if (!$('tp-pen-eleve')) return;
    refresh();
    $('tp-classe')?.addEventListener('change', refresh);
    $('tp-semestre')?.addEventListener('change', refresh);
    $('tp-pen-eleve')?.addEventListener('change', loadStudent);
    $('tp-pen-target')?.addEventListener('change', loadStudent);
    $('tp-pen-base')?.addEventListener('input', updateFinal);
    $('tp-pen-deduction')?.addEventListener('change', updateFinal);
    $('tp-pen-custom-adj')?.addEventListener('input', updateFinal);
    $('tp-pen-save')?.addEventListener('click', save);
    document.querySelector('.nav-btn[data-tab="tp"]')?.addEventListener('click', refresh);
  });
})();
"""

NEW_HTML_PANEL = """<div id="tp-penalty-panel" style="margin:12px 0;padding:15px;background:#eff6ff;border:1px solid #93c5fd;border-radius:9px">
  <h3 style="margin:0 0 9px">Notes individuelles et retraits de points</h3>
  <div style="display:flex;gap:12px;flex-wrap:wrap;align-items:end">
    <label>Élève<br><select id="tp-pen-eleve" style="min-width:240px;padding:7px"></select></label>
    <label>Note initiale /20<br><input id="tp-pen-base" type="number" min="0" max="20" step="0.25" style="width:90px;padding:7px"></label>
    <label>Cible note<br><select id="tp-pen-target" style="padding:7px">
      <option value="cc3_tp">CC3 + TP (défaut)</option>
      <option value="cc1">CC1</option>
      <option value="cc2">CC2</option>
      <option value="cc3">CC3</option>
      <option value="tp">TP</option>
      <option value="all">Toutes les notes (CC1, CC2, CC3, TP)</option>
    </select></label>
    <label>Ajustement (retrait / bonus)<br><select id="tp-pen-deduction" style="padding:7px">
      <option value="0">0 point</option>
      <option value="-0.5">-0.5 point</option>
      <option value="-0.75">-0.75 point</option>
      <option value="-1">-1 point</option>
      <option value="-1.25">-1.25 points</option>
      <option value="-1.5">-1.5 points</option>
      <option value="-2">-2 points</option>
      <option value="-2.25">-2.25 points</option>
      <option value="-2.5">-2.5 points</option>
      <option value="-3">-3 points</option>
      <option value="0.5">+0.5 point</option>
      <option value="0.75">+0.75 point</option>
      <option value="1">+1 point</option>
      <option value="1.25">+1.25 points</option>
      <option value="1.5">+1.5 points</option>
      <option value="2">+2 points</option>
      <option value="2.25">+2.25 points</option>
      <option value="2.5">+2.5 points</option>
      <option value="3">+3 points</option>
      <option value="custom">Personnalisé...</option>
    </select><input id="tp-pen-custom-adj" type="number" step="0.25" placeholder="+/- val" style="width:82px;padding:7px;margin-left:6px;display:none"></label>
    <strong>Note finale : <span id="tp-pen-final">—</span>/20</strong>
    <button type="button" id="tp-pen-save" data-pin-guard="1" style="padding:9px 15px;background:#166534;color:white;border:0;border-radius:6px">🔒 Confirmer la note de cet élève</button>
  </div>
  <p id="tp-pen-status" role="status" style="margin:7px 0 0"></p>
  <small>Chaque élève possède sa propre note et son propre retrait. Aucune autre note n’est modifiée.</small>
</div>"""

def main():
    index_path = "index.html"
    js_dir = "js"
    js_path = os.path.join(js_dir, "tp-penalites.js")

    if not os.path.exists(index_path):
        print("❌ Erreur : 'index.html' introuvable dans le dossier courant.")
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = f"backup_patch_{timestamp}"
    os.makedirs(backup_dir, exist_ok=True)
    shutil.copy2(index_path, os.path.join(backup_dir, "index.html"))
    if os.path.exists(js_path):
        shutil.copy2(js_path, os.path.join(backup_dir, "tp-penalites.js"))
    print(f"📦 Sauvegarde créée dans : {backup_dir}/")

    os.makedirs(js_dir, exist_ok=True)
    with open(js_path, "w", encoding="utf-8") as f:
        f.write(NEW_TP_PENALITES_JS.strip() + "\n")
    print(f"✅ Fichier mis à jour : {js_path}")

    with open(index_path, "r", encoding="utf-8") as f:
        html = f.read()

    pattern = re.compile(
        r'<div\s+id=["\']tp-penalty-panel["\'][^>]*>.*?Aucune autre note n[’\']est modifiée\.</small>\s*</div>',
        re.DOTALL
    )
    if not pattern.search(html):
        print("⚠️ Bloc '#tp-penalty-panel' introuvable dans index.html.")
        return

    new_html = pattern.sub(NEW_HTML_PANEL, html, count=1)
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(new_html)
    print(f"✅ Fichier mis à jour : {index_path}")
    print("🎉 Confirmation sécurisée par PIN (2412 / Paramètres) intégrée.")

if __name__ == "__main__":
    main()