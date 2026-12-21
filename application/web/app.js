// Page web de l'application Prix Djibouti.
// Elle demande les donnees a l'API (meme adresse) et les affiche.

const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
  "août", "septembre", "octobre", "novembre", "décembre"];
const TITRES = {
  prix: "Prix du mois prochain", commercant: "Espace commerçant",
  villes: "Comparer les villes", alertes: "Alertes", signaler: "Signaler un prix",
  admin: "Surveillance du modèle",
};
let listes = null;

function nombre(x) { return Number(x).toLocaleString("fr-FR", { maximumFractionDigits: 1 }); }
function nomMois(aaaamm) {
  const [a, m] = aaaamm.split("-");
  return MOIS[Number(m) - 1] + " " + a;
}
function nomMoisCourt(aaaamm) { return MOIS[Number(aaaamm.split("-")[1]) - 1].slice(0, 3); }
function echapper(t) {
  return String(t).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function api(chemin, options) {
  const r = await fetch(chemin, options);
  const donnees = await r.json();
  if (!r.ok) {
    let detail = donnees.detail;
    if (Array.isArray(detail)) detail = "Valeur invalide : vérifiez les champs.";
    throw new Error(detail || "Erreur");
  }
  return donnees;
}

function remplir(select, valeurs, defaut) {
  select.innerHTML = valeurs.map(v =>
    `<option value="${echapper(v.code)}"${v.code === defaut ? " selected" : ""}>${echapper(v.nom)}</option>`).join("");
}

// ---------- Ecran 1 : prevision ----------

function graphique(historique, unite) {
  if (!historique.length) return '<p class="note">Pas d\'historique.</p>';
  const L = 320, H = 150, marge = 30;
  const prix = historique.map(h => h.prix);
  let min = Math.min(...prix), max = Math.max(...prix);
  if (max - min < 10) { min -= 5; max += 5; }
  const x = i => marge + i * (L - marge - 10) / Math.max(historique.length - 1, 1);
  const y = p => 15 + (max - p) * (H - 45) / (max - min);
  const points = historique.map((h, i) => `${x(i).toFixed(1)},${y(h.prix).toFixed(1)}`).join(" ");
  const etiquettes = historique.map((h, i) => (i % 2 === 0 || i === historique.length - 1)
    ? `<text x="${x(i)}" y="${H - 5}" font-size="10" fill="#55646f" text-anchor="middle">${nomMoisCourt(h.mois)}</text>` : "").join("");
  const dernier = historique[historique.length - 1];
  const description = `Prix des 12 derniers mois, de ${nombre(prix[0])} à ${nombre(dernier.prix)} FDJ par ${unite}`;
  return `<svg role="img" aria-label="${echapper(description)}" viewBox="0 0 ${L} ${H}" width="100%">
    <text x="0" y="${y(max) + 4}" font-size="10" fill="#55646f">${nombre(max)}</text>
    <text x="0" y="${y(min) + 4}" font-size="10" fill="#55646f">${nombre(min)}</text>
    <line x1="${marge}" y1="${y(max)}" x2="${L - 10}" y2="${y(max)}" stroke="#e3e8ec"/>
    <line x1="${marge}" y1="${y(min)}" x2="${L - 10}" y2="${y(min)}" stroke="#e3e8ec"/>
    <polyline points="${points}" fill="none" stroke="#17754a" stroke-width="2.5"/>
    <circle cx="${x(historique.length - 1)}" cy="${y(dernier.prix)}" r="4" fill="#17754a"/>
    ${etiquettes}</svg>`;
}

async function afficherPrix() {
  const ville = document.getElementById("prix-ville").value;
  const produit = document.getElementById("prix-produit").value;
  const carte = document.getElementById("prix-carte");
  try {
    const d = await api(`/prevision?marche=${encodeURIComponent(ville)}&produit=${produit}`);
    const unite = listes.produits.find(p => p.code === produit).unite;
    if (d.prevision_rf === null) {
      carte.innerHTML = `<div class="carte-titre">${echapper(d.nom_produit)} à ${echapper(ville)}</div>
        <p class="intro">${echapper(d.message)}</p>`;
    } else {
      const eleve = d.proba_hausse >= 50;
      const variation = (d.prevision_rf / d.prix_actuel - 1) * 100;
      const tendance = Math.abs(variation) < 1 ? ["Stable", "vert"] : variation > 0 ? ["En hausse", "orange"] : ["En baisse", "vert"];
      carte.innerHTML = `
        <div class="ligne"><span class="petit-gris">Prix actuel (${nomMois(d.dernier_mois)})</span><strong>${nombre(d.prix_actuel)} FDJ / ${unite}</strong></div>
        <div class="ligne"><span class="petit-gris">Prévu pour ${nomMois(d.mois_prevu)}</span><span class="pastille ${tendance[1]}">${tendance[0]}</span></div>
        <div class="grand-prix">${nombre(d.prevision_rf)} FDJ</div>
        <div class="petit-gris">Si rien ne change : ${nombre(d.prevision_naif)} FDJ</div>
        ${d.en_chaine ? `<div class="note-chaine">Prévision en chaîne : pas de relevé depuis ${nomMois(d.dernier_mois)}, le modèle a estimé ${d.mois_estimes} mois de suite. Moins fiable.</div>` : ""}
        <div class="boite-risque ${eleve ? "eleve" : "faible"}">
          Risque de hausse de plus de 5 % : <strong>${d.proba_hausse} %</strong><br>
          ${eleve ? "Alerte : à surveiller." : "Pas d'alerte ce mois-ci."}
        </div>`;
    }
    document.getElementById("prix-graphique").innerHTML = graphique(d.historique, unite);
  } catch (e) {
    carte.innerHTML = `<div class="message-erreur">${echapper(e.message)}</div>`;
  }
}

// ---------- Ecran 2 : commercant ----------

async function afficherConseils() {
  const ville = document.getElementById("com-ville").value;
  const zone = document.getElementById("com-conseils");
  const lignes = await Promise.all(listes.produits.map(async p => {
    try {
      const d = await api(`/prevision?marche=${encodeURIComponent(ville)}&produit=${p.code}`);
      if (d.prevision_rf === null) return [p.nom, "Pas de relevé récent", "gris"];
      if (d.en_chaine) return [p.nom, `Estimé, relevé de ${nomMois(d.dernier_mois)} (${d.proba_hausse} %)`, "gris"];
      return d.proba_hausse >= 50
        ? [p.nom, `Acheter avant la hausse (${d.proba_hausse} %)`, "orange"]
        : [p.nom, `Pas d'urgence (${d.proba_hausse} %)`, "vert"];
    } catch (e) { return [p.nom, "Indisponible", "gris"]; }
  }));
  zone.innerHTML = lignes.map(([nom, texte, couleur]) =>
    `<div class="ligne"><span>${echapper(nom)}</span><span class="pastille ${couleur}">${echapper(texte)}</span></div>`).join("");
}

async function calculerMarge() {
  const achat = document.getElementById("marge-achat").value;
  const poids = document.getElementById("marge-poids").value;
  const vente = document.getElementById("marge-vente").value;
  const zone = document.getElementById("marge-resultat");
  try {
    const d = await api(`/marge?prix_achat_sac=${achat}&poids_sac_kg=${poids}&prix_vente_kg=${vente}`);
    const couleur = d.marge_kg < 0 ? "#9b2c12" : "#0f5434";
    zone.innerHTML = `
      <div><div class="nom">Achat au kg</div><div class="valeur">${nombre(d.achat_kg)}</div></div>
      <div><div class="nom">Marge au kg</div><div class="valeur" style="color:${couleur}">${nombre(d.marge_kg)} FDJ</div></div>
      <div><div class="nom">Marge sur l'achat</div><div class="valeur" style="color:${couleur}">${nombre(d.taux_sur_achat)} %</div></div>
      <div style="grid-column: 1 / -1" class="nom">Sur un sac : ${nombre(d.marge_par_sac)} FDJ de marge, soit ${nombre(d.marge_pourcent)} % du prix de vente</div>`;
  } catch (e) {
    zone.innerHTML = `<div style="grid-column: 1 / -1" class="nom">Entrez des nombres plus grands que 0.</div>`;
  }
}

// ---------- Ecran 3 : comparer ----------

async function afficherVilles() {
  const produit = document.getElementById("villes-produit").value;
  const carte = document.getElementById("villes-carte");
  try {
    const d = await api(`/comparer?produit=${produit}`);
    const max = Math.max(...d.marches.map(m => m.prix));
    const barres = d.marches.map(m => `
      <div class="barre-ligne"${m.marche === "Djibouti" ? ' style="font-weight:700"' : ""}>
        <span class="barre-nom">${echapper(m.marche)}</span>
        <div class="barre-fond"><div class="barre${m.marche === "Djibouti" ? " moi" : ""}" style="width:${(m.prix / max * 100).toFixed(0)}%"></div></div>
        <span class="barre-prix">${nombre(m.prix)} FDJ</span>
      </div>`).join("");
    carte.innerHTML = `<div class="carte-titre">${echapper(d.nom_produit)} : prix en ${nomMois(d.mois)}</div>${barres}
      <p class="note">Moyenne nationale : ${nombre(d.moyenne_nationale)} FDJ.</p>`;
  } catch (e) {
    carte.innerHTML = `<div class="message-erreur">${echapper(e.message)}</div>`;
  }
}

// ---------- Ecran 4 : alertes ----------

async function afficherAlertes() {
  const zone = document.getElementById("alertes-liste");
  try {
    const d = await api("/alertes");
    const cartes = d.alertes.length ? d.alertes.map(a => `
      <div class="alerte-carte">
        <div><div style="font-size:15px;font-weight:600">${echapper(a.produit)} à ${echapper(a.marche)}</div>
        <div class="petit-gris">Risque de hausse de plus de 5 %</div></div>
        <span class="pastille rouge">${a.proba_hausse} %</span>
      </div>`).join("") : '<div class="message-ok">Aucune alerte ce mois-ci.</div>';
    zone.innerHTML = `<p class="intro">Prévisions pour ${nomMois(d.mois_prevu)} : ${d.nb_alertes} alerte(s) sur ${d.nb_previsions}.</p>
      <div class="ecran" style="gap:8px">${cartes}</div>
      <p class="note">Attention : environ 1 alerte sur 4 se confirme. Une alerte invite à surveiller, elle n'annonce pas une hausse certaine.</p>`;
  } catch (e) {
    zone.innerHTML = `<div class="message-erreur">${echapper(e.message)}</div>`;
  }
}

// ---------- Ecran 5 : signaler ----------

async function envoyerSignalement(evenement) {
  evenement.preventDefault();
  const message = document.getElementById("sig-message");
  const corps = {
    marche: document.getElementById("sig-ville").value,
    produit: document.getElementById("sig-produit").value,
    prix: Number(document.getElementById("sig-prix").value),
    date: document.getElementById("sig-date").value,
    quartier: document.getElementById("sig-quartier").value || null,
  };
  try {
    const d = await api("/signaler", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corps),
    });
    message.innerHTML = `<div class="message-ok">${echapper(d.message)}</div>`;
    document.getElementById("sig-prix").value = "";
  } catch (e) {
    message.innerHTML = `<div class="message-erreur">${echapper(e.message)}</div>`;
  }
}

// ---------- Ecran 6 : surveillance ----------

function graphiqueTrimestres(t, seuil) {
  const L = 320, H = 150, marge = 26;
  const max = Math.max(seuil, ...t.map(v => Math.max(v.mae_naif, v.mae_rf))) * 1.1;
  const x = i => marge + i * (L - marge - 10) / (t.length - 1);
  const y = v => 10 + (max - v) * (H - 35) / max;
  const ligne = cle => t.map((v, i) => `${x(i).toFixed(1)},${y(v[cle]).toFixed(1)}`).join(" ");
  return `<svg role="img" aria-label="Erreur par trimestre de ${t[0].trimestre} à ${t[t.length - 1].trimestre}, naïf et Random Forest, avec le seuil d'alerte" viewBox="0 0 ${L} ${H}" width="100%">
    <line x1="${marge}" y1="${y(seuil)}" x2="${L - 10}" y2="${y(seuil)}" stroke="#c0392b" stroke-dasharray="5 4"/>
    <text x="${marge + 2}" y="${y(seuil) - 4}" font-size="10" fill="#9b2c12">seuil d'alerte</text>
    <polyline points="${ligne("mae_naif")}" fill="none" stroke="#17754a" stroke-width="2.5"/>
    <polyline points="${ligne("mae_rf")}" fill="none" stroke="#e07a1f" stroke-width="2.5"/>
    <text x="${marge}" y="${H - 5}" font-size="10" fill="#55646f">${t[0].trimestre}</text>
    <text x="${L - 10}" y="${H - 5}" font-size="10" fill="#55646f" text-anchor="end">${t[t.length - 1].trimestre}</text>
  </svg>`;
}

async function afficherAdmin() {
  const zone = document.getElementById("admin-contenu");
  try {
    const d = await api("/surveillance");
    const q = await api("/qualite");
    const m = await api("/manifeste");
    const couleurs = {OK: "vert", ECHEC: "rouge", AVERTISSEMENT: "orange"};
    const regles = q.regles.map(r => `<tr><td>${echapper(r.dimension)}</td><td style="text-align:left">${echapper(r.regle)}
      ${r.statut !== "OK" ? `<div class="petit-gris">${echapper(r.detail)}</div>` : ""}</td>
      <td><span class="pastille ${couleurs[r.statut]}">${r.statut === "AVERTISSEMENT" ? "attention" : r.statut === "OK" ? "OK" : "échec"}</span></td></tr>`).join("");
    const sautsBrut = q.changements_unite_dans_le_brut.map(s =>
      `${echapper((listes.produits.find(x => x.code === s.produit) || {nom: s.produit}).nom)} ${nomMois(s.mois)} (${s.marches_concernes}/${s.marches_releves} marchés)`).join(", ");
    const lignes = d.par_trimestre.map(t => `<tr><td>${t.trimestre}</td><td>${nombre(t.mae_naif)}</td>
      <td>${nombre(t.mae_rf)}</td><td>${t.meilleur === "RF" ? "RF" : "naïf"}${t.alerte ? ' <span class="pastille rouge">alerte</span>' : ""}</td></tr>`).join("");
    zone.innerHTML = `
      <div class="deux-colonnes">
        <div class="carte"><div class="petit-gris">Modèle principal</div><strong>${echapper(d.modele_principal)}</strong>
          <div class="petit-gris">Référence : naïf</div></div>
        <div class="carte" style="background:#fff3e6"><div class="petit-gris" style="color:#6b3608">Dernières données</div>
          <strong style="color:#6b3608">${nomMois(d.dernieres_donnees)}</strong>
          <div class="petit-gris" style="color:#6b3608">${d.retard_mois} mois de retard</div></div>
      </div>
      <div class="carte">
        <div class="carte-titre">Résultats sur le test 2023-2026</div>
        <table class="tableau"><tr><th>Modèle</th><th>MAE</th><th>RMSE</th></tr>
          <tr><td>Naïf</td><td>${nombre(d.test.naif.mae)}</td><td>${nombre(d.test.naif.rmse)}</td></tr>
          <tr><td>Random Forest</td><td>${nombre(d.test.random_forest.mae)}</td><td>${nombre(d.test.random_forest.rmse)}</td></tr></table>
        <div class="petit-gris">Alerte de hausse : AUC ${nombre(d.test.alerte_auc)}</div>
      </div>
      <div class="carte">
        <div class="carte-titre">Erreur par trimestre (MAE, FDJ)</div>
        ${graphiqueTrimestres(d.par_trimestre, d.seuil_alerte_mae)}
        <div class="legende"><span style="color:#0f5434">Naïf</span><span style="color:#a5520b">Random Forest</span></div>
        <p class="intro">${echapper(d.conseil)}</p>
        <table class="tableau"><tr><th>Trimestre</th><th>Naïf</th><th>RF</th><th>Meilleur</th></tr>${lignes}</table>
      </div>
      <div class="carte">
        <div class="carte-titre">Dernier entraînement</div>
        <table class="tableau">
          <tr><td>Run</td><td style="text-align:left">${echapper(m.identite.run_id)}</td></tr>
          <tr><td>Date</td><td style="text-align:left">${echapper(m.identite.date)}</td></tr>
          <tr><td>Données</td><td style="text-align:left">${echapper(m.identite.fichier_donnees)}</td></tr>
          <tr><td>SHA-256</td><td style="text-align:left"><code>${echapper(m.identite.sha256_donnees.slice(0, 16))}…</code></td></tr>
          <tr><td>Graine</td><td style="text-align:left">${m.protocole.graine}</td></tr>
          <tr><td>Python</td><td style="text-align:left">${echapper(m.environnement.python)}</td></tr>
          <tr><td>scikit-learn</td><td style="text-align:left">${echapper(m.environnement.bibliotheques["scikit-learn"])}</td></tr>
        </table>
        <div class="petit-gris">Manifeste complet : modeles/manifeste.json</div>
      </div>
      <div class="carte">
        <div class="carte-titre">Contrat de données : ${q.resultat === "ACCEPTE" ? "accepté" : "refusé"}</div>
        <div class="petit-gris">${q.lignes_controlees} prix contrôlés, ${q.nb_ok} règles OK, ${q.nb_avertissements} avertissement(s), ${q.nb_echecs} échec(s)</div>
        <table class="tableau"><tr><th>Dimension</th><th>Règle</th><th>Statut</th></tr>${regles}</table>
        ${sautsBrut ? `<p class="note">Changements d'unité trouvés dans le fichier brut, corrigés au nettoyage : ${sautsBrut}.</p>` : ""}
      </div>
      <div class="carte">
        <div class="carte-titre">Mise à jour mensuelle</div>
        <p class="note">Quand la Banque mondiale publie de nouveaux relevés : remplacer le fichier dans donnees, puis lancer <code>python lancer_pipeline.py</code>. Le nettoyage, les contrôles, l'entraînement et les prévisions sont refaits automatiquement.</p>
      </div>`;
  } catch (e) {
    zone.innerHTML = `<div class="message-erreur">${echapper(e.message)}</div>`;
  }
}

// ---------- Navigation entre les ecrans ----------

const AFFICHAGES = {
  prix: afficherPrix, commercant: () => { afficherConseils(); calculerMarge(); },
  villes: afficherVilles, alertes: afficherAlertes, signaler: () => {}, admin: afficherAdmin,
};

function montrer() {
  const nom = (location.hash || "#prix").slice(1);
  const ecran = AFFICHAGES[nom] ? nom : "prix";
  document.querySelectorAll(".ecran").forEach(s => { s.hidden = s.id !== "ecran-" + ecran; });
  document.querySelectorAll(".menu a").forEach(a => {
    a.classList.toggle("actif", a.dataset.ecran === ecran);
    if (a.dataset.ecran === ecran) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  document.getElementById("titre").textContent = TITRES[ecran];
  document.querySelector(".entete").classList.toggle("admin", ecran === "admin");
  AFFICHAGES[ecran]();
}

async function demarrer() {
  listes = await api("/listes");
  const villes = listes.marches.map(m => ({ code: m, nom: m }));
  const produits = listes.produits.map(p => ({ code: p.code, nom: p.nom + " (" + p.unite + ")" }));
  for (const id of ["prix-ville", "com-ville", "sig-ville"]) remplir(document.getElementById(id), villes, "Djibouti");
  for (const id of ["prix-produit", "villes-produit", "sig-produit"]) remplir(document.getElementById(id), produits, "sugar");
  remplir(document.getElementById("villes-produit"), produits.filter(p => p.code !== "oil"), "sugar");
  document.getElementById("sig-date").value = new Date().toISOString().slice(0, 10);

  document.getElementById("prix-ville").addEventListener("change", afficherPrix);
  document.getElementById("prix-produit").addEventListener("change", afficherPrix);
  document.getElementById("com-ville").addEventListener("change", afficherConseils);
  for (const id of ["marge-achat", "marge-poids", "marge-vente"])
    document.getElementById(id).addEventListener("input", calculerMarge);
  document.getElementById("villes-produit").addEventListener("change", afficherVilles);
  document.getElementById("form-signaler").addEventListener("submit", envoyerSignalement);
  window.addEventListener("hashchange", montrer);
  montrer();
}

demarrer().catch(e => {
  document.querySelector("main").innerHTML = `<div class="message-erreur">L'application ne répond pas : ${echapper(e.message)}. Lancer d'abord python lancer_pipeline.py puis uvicorn.</div>`;
});
