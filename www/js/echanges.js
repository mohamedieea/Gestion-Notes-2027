/* Réclamations, devoirs à rendre et devoirs publiés */
(function () {
  const EXT = /\.(jpe?g|pptx|docx)$/i, MAX = 10 * 1024 * 1024;
  const el = (tag, props = {}, ...enfants) => { const e = Object.assign(document.createElement(tag), props); e.append(...enfants); return e; };
  const carte = (...x) => el("div", { style: "border:1px solid #cbd5e1;border-radius:10px;padding:10px;margin:8px 0;background:#fff;color:#0f172a" }, ...x);
  const bouton = (texte, action) => el("button", { type: "button", textContent: texte, style: "margin:4px;padding:8px 12px", onclick: async (ev) => {
    const b = ev.currentTarget; b.disabled = true;
    try { await action(); } catch (e) { alert("Erreur : " + e.message); } finally { b.disabled = false; }
  } });
  const sb = () => window.supabaseClient;
  const ok = async (p) => { const { data, error } = await p; if (error) throw error; return data; };
  const envoyer = async (bucket, f) => {
    if (!f || !EXT.test(f.name) || f.size > MAX) throw new Error("Fichier jpg, pptx ou docx de 10 Mo maximum.");
    const chemin = `${Date.now()}-${crypto.randomUUID()}.${f.name.split(".").pop().toLowerCase()}`;
    await ok(sb().storage.from(bucket).upload(chemin, f));
    return chemin;
  };
  const choixFichier = () => el("input", { type: "file", accept: ".jpg,.jpeg,.pptx,.docx" });

  // ---------- élève ----------
  function eleve(barre) {
    const zone = el("div"); barre.after(zone);
    let matricule = "";
    async function afficher() {
      const d = await ok(sb().rpc("eleve_echanges", { p_matricule: matricule }));
      const msg = el("textarea", { maxLength: 500, rows: 3, placeholder: "Votre réclamation", style: "width:100%" });
      zone.replaceChildren(
        el("h3", { textContent: "📚 Devoirs à la maison" }),
        ...d.devoirs.map((x) => {
          const f = choixFichier();
          return carte(el("b", { textContent: x.titre }), el("div", { textContent: x.consigne + (x.limite ? ` (avant le ${x.limite})` : "") }),
            x.chemin ? el("a", { textContent: "Télécharger le sujet", target: "_blank", href: sb().storage.from("sujets").getPublicUrl(x.chemin).data.publicUrl }) : "",
            el("div", {}, f, bouton("Envoyer mon travail", async () => {
              const chemin = await envoyer("rendus", f.files[0]);
              await ok(sb().rpc("eleve_rendre", { p_matricule: matricule, p_devoir: x.id, p_chemin: chemin, p_fichier: f.files[0].name }));
              f.value = ""; alert("Travail envoyé ✔");
            })));
        }),
        el("h3", { textContent: "✉️ Réclamations" }),
        carte(msg, bouton("Envoyer", async () => {
          if (!msg.value.trim()) return;
          await ok(sb().rpc("eleve_reclamer", { p_matricule: matricule, p_message: msg.value }));
          await afficher();
        })),
        ...d.reclamations.map((r) => carte(el("div", { textContent: r.message }), el("b", { textContent: r.reponse ? "Réponse : " + r.reponse : "En attente" }))));
    }
    new MutationObserver(() => {
      const m = (typeof currentStudent !== "undefined" && currentStudent?.matricule) || "";
      if (m === matricule) return;
      matricule = m; zone.replaceChildren();
      if (m) afficher().catch((e) => { zone.textContent = "Espace devoirs indisponible : " + e.message; });
    }).observe(barre, { childList: true });
  }

  // ---------- professeur ----------
  function professeur() {
    const btn = el("button", { type: "button", textContent: "📬 Réclamations & devoirs", style: "position:fixed;right:14px;bottom:124px;z-index:998;background:#0369a1;color:#fff;border:0;border-radius:24px;padding:12px 18px" });
    document.body.append(btn);
    btn.onclick = () => {
      const boite = el("div", { style: "max-width:760px;margin:auto;background:#f8fafc;color:#0f172a;padding:14px;min-height:100%" });
      const fond = el("div", { style: "position:fixed;inset:0;z-index:9999;background:#0008;overflow:auto" }, boite);
      document.body.append(fond);
      const afficher = async () => {
        const [recl, rendus, devoirs] = await Promise.all(["reclamations", "rendus", "devoirs"].map((t) => ok(sb().from(t).select("*").order("cree", { ascending: false }))));
        const titre = el("input", { placeholder: "Titre du devoir" }), consigne = el("textarea", { placeholder: "Consigne", style: "width:100%" });
        const limite = el("input", { type: "date" }), f = choixFichier();
        const classes = Object.keys(window.app.store.state.students || {}).map((c) => el("input", { type: "checkbox", value: c }));
        const effacer = async (table, x, bucket) => {
          if (bucket && x.chemin) await ok(sb().storage.from(bucket).remove([x.chemin]));
          await ok(sb().from(table).delete().eq("id", x.id)); await afficher();
        };
        boite.replaceChildren(bouton("Fermer", async () => fond.remove()), bouton("Actualiser", afficher),
          el("h3", { textContent: `Réclamations (${recl.filter((r) => !r.reponse).length} en attente)` }),
          ...recl.map((r) => {
            const rep = el("input", { value: r.reponse || "", placeholder: "Votre réponse", style: "width:60%" });
            return carte(el("b", { textContent: `${r.classe} — ${r.nom}` }), el("div", { textContent: r.message }), rep,
              bouton("Répondre", async () => { await ok(sb().from("reclamations").update({ reponse: rep.value.trim() || null }).eq("id", r.id)); await afficher(); }),
              bouton("Supprimer", async () => { if (confirm("Supprimer cette réclamation ?")) await effacer("reclamations", r); }));
          }),
          el("h3", { textContent: `Travaux reçus (${rendus.length})` }),
          ...rendus.map((x) => carte(el("b", { textContent: `${x.classe} — ${x.nom}` }),
            el("div", { textContent: `${devoirs.find((d) => d.id === x.devoir_id)?.titre || "Devoir retiré"} : ${x.fichier}` }),
            bouton("⬇ Télécharger puis supprimer", async () => {
              const blob = await ok(sb().storage.from("rendus").download(x.chemin));
              const a = el("a", { href: URL.createObjectURL(blob), download: `${x.classe}_${x.nom}_${x.fichier}` }); a.click();
              setTimeout(() => { if (confirm("Vérifiez que le fichier est bien enregistré. Le supprimer de la base ?")) effacer("rendus", x, "rendus").catch((e) => alert(e.message)); }, 1500);
            }))),
          el("h3", { textContent: "Publier un devoir" }),
          carte(titre, consigne, el("div", {}, "Date limite : ", limite), f,
            el("div", {}, ...classes.map((c) => el("label", { style: "margin-right:12px" }, c, " " + c.value))),
            bouton("Publier", async () => {
              const choisies = classes.filter((c) => c.checked).map((c) => c.value);
              if (!titre.value.trim() || !choisies.length) throw new Error("Titre et au moins une classe.");
              const chemin = f.files[0] ? await envoyer("sujets", f.files[0]) : null;
              await ok(sb().from("devoirs").insert({ titre: titre.value.trim(), consigne: consigne.value, classes: choisies, limite: limite.value || null, chemin }));
              await afficher();
            })),
          ...devoirs.map((d) => carte(el("b", { textContent: d.titre }), ` — ${d.classes.join(", ")}`,
            bouton("Retirer", async () => { if (confirm("Retirer ce devoir ?")) await effacer("devoirs", d, "sujets"); }))));
      };
      afficher().catch((e) => { boite.replaceChildren(bouton("Fermer", async () => fond.remove()), el("p", { textContent: "Erreur : " + e.message + " (avez-vous exécuté echanges.sql ?)" })); });
    };
  }

  const barre = document.getElementById("st-notes-bar");
  if (barre) eleve(barre); else professeur();
})();
