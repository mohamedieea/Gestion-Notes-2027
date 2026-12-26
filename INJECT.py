#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
INJECT_V2.py
============
- Nettoie les anciens ponts QUIZ_BRIDGE_V1/V2 dans qcm-word et qcm-excel
- Injecte le pont QUIZ_BRIDGE_V2 robuste (gère les fractions multi-lignes)
- Ne modifie JAMAIS le quiz systeme (sauf retrait d'un ancien V1 résiduel)

Usage:
    python INJECT_V2.py --dry-run
    python INJECT_V2.py --backup
"""

from __future__ import annotations
import argparse, re, shutil, sys
from pathlib import Path

MARQUEUR_V2 = "<!-- QUIZ_BRIDGE_V2 -->"

PONT_V2 = r"""<!-- QUIZ_BRIDGE_V2 -->
<script>
(function () {
  "use strict";

  let dernierEnvoi = "";
  let interaction = false;
  let dernierTexteVu = "";

  function devinerQuizKey() {
    const p = window.location.pathname.replace(/\\/g, "/");
    const m = p.match(/qcm-(word|excel)\/(\d+)\//i);
    if (m) return m[1].toLowerCase() + "-" + m[2];
    return "";
  }

  function envoyerNote(note, maxScore) {
    let n = parseFloat(String(note).replace(",", "."));
    if (isNaN(n)) return;

    let max = parseFloat(String(maxScore !== undefined ? maxScore : 20).replace(",", "."));
    if (isNaN(max) || max <= 0) max = 20;

    // Ramène toujours sur 20
    n = (n / max) * 20;
    n = Math.max(0, Math.min(20, +n.toFixed(2)));

    const key = devinerQuizKey();
    const signature = key + "|" + n;
    if (signature === dernierEnvoi) return;
    dernierEnvoi = signature;

    if (window.parent && window.parent !== window) {
      window.parent.postMessage({
        type: "QUIZ_RESULT",
        quizKey: key,
        quizUrl: window.location.href,
        note: n,
        maxScore: 20
      }, "*");
      console.log("[QUIZ_BRIDGE_V2] Note envoyée :", n, "/ 20 (quiz=", key, ")");
    }
  }

  /**
   * Extrait la note même si l'affichage est :
   *   Votre note:
   *       1
   *     -----
   *      20
   * ou bien "Votre note: 1 / 20".
   */
  function extraireNote() {
    if (!document.body) return;
    const txt = document.body.innerText || "";
    if (!txt) return;

    // On ne traite que si la mention "Votre note" ou "Bilan" est présente
    const idx = txt.search(/Votre\s+note/i);
    if (idx !== -1) {
      // On regarde les 150 caractères qui suivent "Votre note"
      const extrait = txt.slice(idx, idx + 150);

      // Méthode 1 : deux nombres consécutifs (numérateur puis dénominateur)
      const nombres = extrait.match(/\d+(?:[.,]\d+)?/g);
      if (nombres && nombres.length >= 2) {
        envoyerNote(nombres[0], nombres[1]);
        return;
      }
      if (nombres && nombres.length === 1) {
        envoyerNote(nombres[0], 20);
        return;
      }
    }

    // Fallback : "X / Y" classique
    let m = txt.match(/Votre\s+note\s*:?\s*(\d+(?:[.,]\d+)?)\s*\/\s*(\d+(?:[.,]\d+)?)/i);
    if (m) { envoyerNote(m[1], m[2]); return; }

    m = txt.match(/(?:Bilan|Score|Résultat|Resultat)\s*:?\s*(\d+(?:[.,]\d+)?)\s*\/\s*(\d+(?:[.,]\d+)?)/i);
    if (m) { envoyerNote(m[1], m[2]); return; }
  }

  // On n'autorise la lecture qu'après une action de l'élève
  // (évite d'envoyer 0/20 au chargement de la page).
  ["click", "keydown", "change", "input"].forEach(function (ev) {
    document.addEventListener(ev, function () {
      interaction = true;
    }, true);
  });

  const observer = new MutationObserver(function () {
    if (!interaction) return;
    const txt = document.body ? (document.body.innerText || "") : "";
    if (txt === dernierTexteVu) return;
    dernierTexteVu = txt;
    extraireNote();
  });

  function demarrer() {
    if (document.body) {
      observer.observe(document.body, {
        childList: true,
        subtree: true,
        characterData: true
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", demarrer);
  } else {
    demarrer();
  }

  // Interception de fonctions globales éventuelles
  ["afficherResultat", "calculerScore", "afficherBilan", "showResult", "showScore"]
    .forEach(function (fn) {
      if (typeof window[fn] === "function") {
        const orig = window[fn];
        window[fn] = function () {
          const r = orig.apply(this, arguments);
          setTimeout(extraireNote, 200);
          return r;
        };
      }
    });
})();
</script>
"""

# Supprime tout bloc QUIZ_BRIDGE_V1 ou V2 déjà présent
BLOC_ANCIEN_RE = re.compile(
    r"<!--\s*QUIZ_BRIDGE_V[12]\s*-->.*?</\s*script\s*>\s*",
    re.DOTALL | re.IGNORECASE,
)

BODY_CLOSE_RE = re.compile(r"</\s*body\s*>", re.IGNORECASE)
HTML_CLOSE_RE = re.compile(r"</\s*html\s*>", re.IGNORECASE)

# Cibles : uniquement word et excel
CIBLES_RE = re.compile(r"(?:^|/)(?:qcm-word|qcm-excel)/.*\.html?$", re.IGNORECASE)
SYSTEME_RE = re.compile(r"(?:^|/)systeme/.*\.html?$", re.IGNORECASE)


def lire(chemin: Path):
    raw = chemin.read_bytes()
    bom = ""
    if raw.startswith(b"\xef\xbb\xbf"):
        bom = "\ufeff"
        raw = raw[3:]
    try:
        return bom, raw.decode("utf-8")
    except UnicodeDecodeError:
        return bom, raw.decode("latin-1", errors="replace")


def ecrire(chemin: Path, bom: str, contenu: str, backup: bool):
    if backup:
        shutil.copy2(chemin, chemin.with_suffix(chemin.suffix + ".bak"))
    chemin.write_bytes((bom + contenu).encode("utf-8"))


def traiter(chemin: Path, dry_run: bool, backup: bool) -> str:
    bom, contenu = lire(chemin)
    p = chemin.as_posix()

    # 1) Nettoyage d'un ancien pont
    nettoye = BLOC_ANCIEN_RE.sub("", contenu)
    avait_ancien = nettoye != contenu

    # 2) Ne jamais injecter dans systeme : on se contente de nettoyer si besoin
    if SYSTEME_RE.search(p):
        if avait_ancien:
            if not dry_run:
                ecrire(chemin, bom, nettoye, backup)
            return f"CLEAN {chemin} : ancien pont retiré (systeme préservé)"
        return f"SKIP  {chemin} : systeme non modifié"

    # 3) Hors cible word/excel : ignorer
    if not CIBLES_RE.search(p):
        return f"IGN   {chemin}"

    # 4) Injection du pont V2
    if BODY_CLOSE_RE.search(nettoye):
        nouveau = BODY_CLOSE_RE.sub(lambda _m: PONT_V2 + "\n</body>", nettoye, count=1)
    elif HTML_CLOSE_RE.search(nettoye):
        nouveau = HTML_CLOSE_RE.sub(lambda _m: PONT_V2 + "\n</html>", nettoye, count=1)
    else:
        nouveau = nettoye + "\n" + PONT_V2

    if dry_run:
        return f"DRY   {chemin} : pont V2 simulé"

    ecrire(chemin, bom, nouveau, backup)
    return f"OK    {chemin} : pont V2 injecté"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--backup", action="store_true")
    args = ap.parse_args(argv)

    racine = Path(args.root).resolve()
    print(f"🔍 Racine : {racine}")
    print("-" * 70)

    for chemin in sorted(racine.rglob("*.html")):
        if any(x in chemin.parts for x in (".git", "node_modules")):
            continue
        print(traiter(chemin, args.dry_run, args.backup))

    print("-" * 70)


if __name__ == "__main__":
    main()