#!/usr/bin/env python3
"""Corrige la synchronisation des postes TP sur une copie du projet.
Usage: python corriger_postes_supabase.py "C:\\chemin\\vers\\projet"
"""
import argparse
import re
import shutil
from pathlib import Path
from datetime import datetime

DATA_METHOD = r'''
  // Sauvegarde explicite, avec confirmation Supabase (ne change pas save()).
  async saveAndSync() {
    if (!window.SupabaseDB || typeof window.SupabaseDB.setParametre !== "function") {
      throw new Error("Connexion Supabase indisponible.");
    }
    const snapshot = JSON.stringify(this.state);
    await window.SupabaseDB.setParametre(
      "etat_gestion_notes", snapshot, "État complet de l'application Gestion Notes"
    );
    localStorage.setItem(STORAGE_KEY, snapshot);
    return true;
  }
'''

MAJ_FUNCTION = r'''async function saveMajPostes(app) {
    const cls = document.getElementById("maj-postes-classe")?.value;
    if (!cls || !app?.store) return;
    const students = app.store.getClassStudents(cls);
    const before = students.map(s => ({s, poste:s.poste, seat:s.seat}));
    const rows = [...document.querySelectorAll("#maj-postes-grid tbody tr")];
    const selected = new Map();
    const occupied = new Set();
    const btn = document.getElementById("btn-maj-postes-save");
    try {
      if (btn) { btn.disabled = true; btn.textContent = "Synchronisation Supabase..."; }
      for (const tr of rows) {
        const mat = tr.dataset.mat;
        if (!mat || selected.has(mat)) throw new Error("Code Massar absent ou dupliqué.");
        const a = getRowAssignment(tr);
        if (a) {
          const key = a.poste + "-" + a.seat;
          if (occupied.has(key)) throw new Error("Place attribuée deux fois : " + key);
          occupied.add(key);
        }
        selected.set(mat, a);
      }
      for (const stu of students) {
        if (!selected.has(stu.matricule)) continue;
        const a = selected.get(stu.matricule);
        stu.poste = a ? a.poste : "";
        stu.seat = a ? a.seat : 1;
      }
      await app.store.saveAndSync();
      if (typeof app.setTpDirty === "function") app.setTpDirty(false);
      const tp = document.getElementById("tp-classe");
      if (tp) tp.value = cls;
      app.refreshAllViews();
      app.showToast?.("Postes de " + cls + " confirmés sur Supabase.");
    } catch (err) {
      before.forEach(({s,poste,seat}) => {s.poste=poste;s.seat=seat;});
      console.error(err);
      alert("Sauvegarde Supabase échouée : " + err.message);
    } finally {
      if (btn) {btn.disabled=false;btn.textContent="💾 Enregistrer & Actualiser";}
    }
  }

  '''

HTML_BLOCK = r'''<!-- ROOM_LAYOUT_IO_PIN_START -->
<script>
(function () {
  "use strict";
  const MAX_POSTES = 22;
  const pin = () => String(document.getElementById("param-password")?.value || "2412").trim();
  function authorize(action) {
    const entered = prompt("Mot de passe requis (" + action + ") :");
    return entered !== null && (entered.trim() === pin() || (alert("Mot de passe incorrect."), false));
  }
  const normalize = x => String(x || "").trim().toUpperCase();
  const className = c => String(c || "").trim();
  function appStore() {
    if (!window.app?.store?.state?.students || typeof window.app.store.saveAndSync !== "function") {
      throw new Error("DataStore / saveAndSync indisponible.");
    }
    return window.app;
  }
  function selectedClass() {
    return document.getElementById("maj-postes-classe")?.value || "";
  }
  function parseSeat(item) {
    const raw = normalize(item.poste);
    if (!raw) return {poste:"",seat:1};
    const match = raw.match(/^P?(\d{1,2})(?:[-_/]?(G|D|H|B))?$/);
    if (!match) throw new Error("Poste invalide : " + raw);
    const n = Number(match[1]);
    if (n < 1 || n > MAX_POSTES) throw new Error("Poste hors limites : " + raw);
    const suffix = match[2];
    const explicit = item.seat === undefined || item.seat === null || item.seat === "" ? null : Number(item.seat);
    if (explicit !== null && ![1,2].includes(explicit)) throw new Error("Place invalide : " + item.seat);
    const side = suffix ? (["D","B"].includes(suffix) ? 2 : 1) : null;
    if (side !== null && explicit !== null && side !== explicit) throw new Error("Poste/seat contradictoires : " + raw);
    return {poste:"P"+n, seat:explicit || side || 1};
  }
  function getAssignments(entry) {
    if (Array.isArray(entry.assignments)) return entry.assignments;
    if (entry.postes && typeof entry.postes === "object") {
      return Object.entries(entry.postes).map(([num,poste]) => ({num:Number(num),poste}));
    }
    throw new Error("Aucune affectation (assignments/postes) dans le JSON.");
  }
  function applyToCopy(students, entry) {
    const byMassar = new Map();
    const byNum = new Map();
    students.forEach((s,i) => {
      const massar=normalize(s.matricule || s.codeMassar || s.massar);
      const num=Number(s.numero || s.num || i+1);
      if (massar) {
        if (byMassar.has(massar)) throw new Error("Code Massar dupliqué : " + massar);
        byMassar.set(massar,s);
      }
      if (byNum.has(num)) throw new Error("N° dupliqué : " + num);
      byNum.set(num,s);
    });
    const occupied = new Map();
    let count=0;
    for (const item of getAssignments(entry)) {
      const massar=normalize(item.matricule || item.codeMassar || item.massar);
      const stu=massar ? byMassar.get(massar) : byNum.get(Number(item.num || item.numero));
      if (!stu) throw new Error("Élève introuvable : " + (massar || item.num));
      const {poste,seat}=parseSeat(item);
      const key=poste ? poste+"-"+seat : "";
      if (key && occupied.has(key)) throw new Error("Place occupée deux fois : " + key);
      if (key) occupied.set(key,true);
      stu.poste=poste;stu.seat=seat;count++;
    }
    return count;
  }
  async function importJSON(file) {
    const app=appStore();
    const parsed=JSON.parse(await file.text());
    const entries=Array.isArray(parsed.classes) ? parsed.classes : [parsed];
    const original=app.store.state.students;
    const copy=structuredClone(original);
    const names=Object.keys(copy);
    let count=0;
    for (const entry of entries) {
      const name=className(entry.classe || entry.name || entry.nom || entry.code);
      if (!name || !names.includes(name)) throw new Error("Classe introuvable : " + name);
      if (!Array.isArray(copy[name])) throw new Error("Liste élèves absente : " + name);
      count+=applyToCopy(copy[name],entry);
    }
    if (!count) throw new Error("Aucune affectation à importer.");
    if (!confirm(count+" affectation(s) validée(s). Enregistrer sur Supabase ?")) return;
    const previous=app.store.state.students;
    app.store.state.students=copy;
    try {
      await app.store.saveAndSync();
    } catch (err) {
      app.store.state.students=previous;
      throw err;
    }
    app.refreshAllViews();
    app.renderMajPostesGrid?.();
    alert(count+" affectation(s) enregistrée(s) sur Supabase.");
  }
  function exportJSON() {
    const app=appStore();
    const selected=selectedClass();
    const all=confirm("Exporter toutes les classes ?\nOK : toutes / Annuler : classe sélectionnée");
    if (!all && !selected) throw new Error("Aucune classe sélectionnée.");
    const names=all ? Object.keys(app.store.state.students) : [selected];
    const entries=names.map(name => ({
      classe:name,
      assignments:(app.store.getClassStudents(name)||[]).map((s,i) => ({
        num:Number(s.numero || s.num || i+1), matricule:s.matricule,
        poste:s.poste || "", seat:Number(s.seat)===2 ? 2 : 1
      }))
    }));
    const payload=all ? {classes:entries} : entries[0];
    const blob=new Blob([JSON.stringify(payload,null,2)],{type:"application/json"});
    const url=URL.createObjectURL(blob);
    const a=document.createElement("a");a.href=url;
    a.download=all ? "postes_toutes_classes.json" : "postes_"+selected+".json";
    document.body.appendChild(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  function install() {
    const save=document.getElementById("btn-maj-postes-save");
    if (!save || document.getElementById("btn-import-postes-json")) return false;
    const parent=save.parentElement;
    const input=document.createElement("input");input.type="file";input.accept=".json,application/json";input.hidden=true;
    const imp=document.createElement("button");imp.type="button";imp.id="btn-import-postes-json";
    imp.className="btn-outline";imp.textContent="🔒 Importer Postes (.json)";
    const exp=document.createElement("button");exp.type="button";exp.id="btn-export-postes-json";
    exp.className="btn-outline";exp.textContent="🔒 Exporter Postes (.json)";
    imp.addEventListener("click",()=>{if(authorize("Importer postes")){input.value="";input.click();}});
    input.addEventListener("change",async()=>{
      const file=input.files?.[0];if(!file)return;
      imp.disabled=true;
      try {await importJSON(file);} catch(e){console.error(e);alert("Importation annulée : "+e.message);}
      finally {imp.disabled=false;}
    });
    exp.addEventListener("click",()=>{if(!authorize("Exporter postes"))return;try{exportJSON();}catch(e){alert(e.message);}});
    parent.append(input,imp,exp);
    return true;
  }
  document.addEventListener("DOMContentLoaded",()=>{
    if(install())return;
    let attempts=0;
    const timer=setInterval(()=>{if(install() || ++attempts>=60)clearInterval(timer);},100);
  });
})();
</script>
<!-- ROOM_LAYOUT_IO_PIN_END -->'''

def replace_function(text, signature, replacement):
    start=text.find(signature)
    if start<0: raise ValueError('Fonction introuvable : '+signature)
    opening=text.find('{',start+len(signature))
    if opening<0: raise ValueError('Accolade introuvable : '+signature)
    depth=0; quote=None; escape=False; line_comment=False; block_comment=False
    i=opening
    while i<len(text):
        ch=text[i]; nxt=text[i+1] if i+1<len(text) else ''
        if line_comment:
            if ch=='\n':line_comment=False
        elif block_comment:
            if ch=='*' and nxt=='/':block_comment=False;i+=1
        elif quote:
            if escape:escape=False
            elif ch=='\\':escape=True
            elif ch==quote:quote=None
        elif ch=='/' and nxt=='/':line_comment=True;i+=1
        elif ch=='/' and nxt=='*':block_comment=True;i+=1
        elif ch in ('"',"'",'`'):quote=ch
        elif ch=='{':depth+=1
        elif ch=='}':
            depth-=1
            if depth==0:return text[:start]+replacement.rstrip()+text[i+1:]
        i+=1
    raise ValueError('Fin de fonction introuvable : '+signature)

def main():
    ap=argparse.ArgumentParser(description='Corrige import JSON et sauvegarde Supabase des postes TP')
    ap.add_argument('projet', nargs='?', type=Path, help='Dossier contenant index.html et js/')
    args=ap.parse_args()
    if args.projet is None:
        try:
            import tkinter as tk
            from tkinter import filedialog
            gui=tk.Tk()
            gui.withdraw()
            selected=filedialog.askdirectory(title='Selectionnez le dossier du projet (index.html et js)')
            gui.destroy()
        except Exception as exc:
            raise SystemExit('Selection impossible : '+str(exc)+'\nUtilisez : python corriger_postes_supabase.py CHEMIN_DU_PROJET')
        if not selected:
            raise SystemExit('Operation annulee : aucun dossier selectionne.')
        root=Path(selected).resolve()
    else:
        root=args.projet.resolve()
    data=root/'js'/'data.js'; maj=root/'js'/'maj-postes.js'; index=root/'index.html'
    for f in (data,maj,index):
        if not f.is_file():raise SystemExit('Fichier introuvable : '+str(f))
    d=data.read_text(encoding='utf-8-sig');m=maj.read_text(encoding='utf-8-sig');h=index.read_text(encoding='utf-8-sig')
    if 'async saveAndSync()' not in d:
        marker='  reset() {'
        if marker not in d:raise SystemExit('Méthode reset() introuvable dans data.js')
        d=d.replace(marker,DATA_METHOD+'\n'+marker,1)
    m=replace_function(m,'function saveMajPostes(app)',MAJ_FUNCTION)
    begin='<!-- ROOM_LAYOUT_IO_PIN_START -->';end='<!-- ROOM_LAYOUT_IO_PIN_END -->'
    if begin not in h or end not in h:raise SystemExit('Bloc ROOM_LAYOUT_IO_PIN introuvable dans index.html')
    start=h.index(begin);stop=h.index(end,start)+len(end)
    h=h[:start]+HTML_BLOCK+h[stop:]
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    backups=[]
    for f in (data,maj,index):
        backup=f.with_name(f.name+'.bak_'+stamp)
        shutil.copy2(f,backup);backups.append(backup)
    for f,content in ((data,d),(maj,m),(index,h)):
        f.write_text(content,encoding='utf-8')
        print('Corrigé :',f)
    print('Sauvegardes :',*[str(x) for x in backups],sep='\n  ')
    print('Terminé. Testez sur une copie du projet, avec une session Supabase autorisée.')

if __name__=='__main__':main()

