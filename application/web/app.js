// Page web de l'application Prix Djibouti.
// Elle demande les donnees a l'API (meme adresse) et les affiche.

const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
  "août", "septembre", "octobre", "novembre", "décembre"];

// Titre et phrase d'accueil de chaque rubrique (bandeau vert en haut)
const TITRES = {
  prix: "Prix du mois prochain", commercant: "Espace commerçants",
  villes: "Comparer les villes", alertes: "Alertes de hausse", signaler: "Signaler un prix",
  admin: "Surveillance du modèle",
};
const SURTITRES = {
  prix: "Marchés de Djibouti", commercant: "Pour les boutiques", villes: "Six marchés du pays",
  alertes: "À surveiller", signaler: "Votre aide compte", admin: "Espace technique",
};
const ACCROCHES = {
  prix: "Choisissez votre ville et un produit : nous vous disons ce que le prix devrait faire le mois prochain, et s'il y a un risque de hausse.",
  commercant: "Savoir quand faire son stock et combien on gagne sur chaque sac, avant d'aller chez le grossiste.",
  villes: "Le même produit ne coûte pas le même prix partout. Voyez d'un coup d'oeil où il est le moins cher.",
  alertes: "Les produits dont le prix risque de monter de plus de 5 % le mois prochain, ville par ville.",
  signaler: "Vous avez acheté du riz, du sucre ou de l'huile aujourd'hui ? Partagez le prix en quelques secondes.",
  admin: "Qualité des données, erreurs du modèle trimestre par trimestre et trace du dernier entraînement.",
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
function icone(code) { return ""; }  // icones retirees (choix d'albert)
function codeDuNom(nom) {
  const p = listes.produits.find(x => x.nom === nom);
  return p ? p.code : "rice";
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

// Tuiles illustrees pour choisir le produit ; elles pilotent la liste cachee prix-produit
function afficherTuilesProduits() {
  const choix = document.getElementById("prix-produit").value;
  document.getElementById("choix-produits").innerHTML = listes.produits.map(p => `
    <button type="button" class="produit" role="radio" data-code="${p.code}" aria-checked="${p.code === choix}">
      ${icone(p.code)}<span>${echapper(p.nom)}</span></button>`).join("");
}

function choisirProduit(evenement) {
  const tuile = evenement.target.closest(".produit");
  if (!tuile) return;
  const liste = document.getElementById("prix-produit");
  liste.value = tuile.dataset.code;
  liste.dispatchEvent(new Event("change"));
}

function graphique(historique, unite, suite = []) {
  if (!historique.length) return '<p class="note">Pas d\'historique pour ce produit dans cette ville.</p>';
  const L = 520, H = 230, gauche = 44, droite = 14, haut = 16, bas = 30;
  const prix = historique.map(h => h.prix).concat(suite.map(m => m.prevision_rf));
  const n = historique.length + suite.length;
  let min = Math.min(...prix), max = Math.max(...prix);
  if (max - min < 10) { min -= 5; max += 5; }
  const ecart = max - min; min -= ecart * 0.1; max += ecart * 0.1;
  const x = i => gauche + i * (L - gauche - droite) / Math.max(n - 1, 1);
  const y = p => haut + (max - p) * (H - haut - bas) / (max - min);
  const points = historique.map((h, i) => `${x(i).toFixed(1)},${y(h.prix).toFixed(1)}`);
  const aire = `M${points[0]} L${points.join(" L")} L${x(historique.length - 1).toFixed(1)},${H - bas} L${gauche},${H - bas} Z`;
  const reperes = [0, 1, 2, 3].map(k => min + (max - min) * k / 3).map(v =>
    `<line x1="${gauche}" y1="${y(v)}" x2="${L - droite}" y2="${y(v)}" stroke="#ece2cf"/>
     <text x="${gauche - 8}" y="${y(v) + 4}" font-size="11" fill="#8a958d" text-anchor="end">${Math.round(v)}</text>`).join("");
  const etiquettes = historique.map((h, i) => (i % 2 === 0 || i === historique.length - 1)
    ? `<text x="${x(i)}" y="${H - 8}" font-size="11" fill="#5b685f" text-anchor="middle">${nomMoisCourt(h.mois)}</text>` : "").join("");
  const dernier = historique[historique.length - 1];
  const xd = x(historique.length - 1), yd = y(dernier.prix);
  const nh = historique.length;
  const pointsSuite = [`${xd.toFixed(1)},${yd.toFixed(1)}`].concat(
    suite.map((m, k) => `${x(nh + k).toFixed(1)},${y(m.prevision_rf).toFixed(1)}`));
  const etiquettesSuite = suite.map((m, k) => (k % 2 === 1 || k === suite.length - 1)
    ? `<text x="${x(nh + k)}" y="${H - 8}" font-size="11" fill="#a0611a" text-anchor="middle">${nomMoisCourt(m.mois)}</text>` : "").join("");
  const traitSuite = suite.length ? `
    <line x1="${xd}" y1="${haut}" x2="${xd}" y2="${H - bas}" stroke="#d9c9a8" stroke-dasharray="3 4"/>
    <text x="${xd + 6}" y="${H - bas - 6}" font-size="11" fill="#a0611a">prévu</text>
    <polyline points="${pointsSuite.join(" ")}" fill="none" stroke="#c9832b" stroke-width="2.5" stroke-dasharray="6 5" stroke-linecap="round"/>
    ${suite.map((m, k) => `<circle cx="${x(nh + k)}" cy="${y(m.prevision_rf)}" r="3.5" fill="#fff" stroke="#c9832b" stroke-width="2"/>`).join("")}` : "";
  const description = `Prix des 12 derniers mois, de ${nombre(historique[0].prix)} à ${nombre(dernier.prix)} FDJ par ${unite}`
    + (suite.length ? `, puis prévision jusqu'à ${nomMois(suite[suite.length - 1].mois)} : ${nombre(suite[suite.length - 1].prevision_rf)} FDJ` : "");
  return `<svg role="img" aria-label="${echapper(description)}" viewBox="0 0 ${L} ${H}" width="100%">
    <defs><linearGradient id="degrade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#17754a" stop-opacity=".22"/><stop offset="1" stop-color="#17754a" stop-opacity="0"/></linearGradient></defs>
    ${reperes}
    <path d="${aire}" fill="url(#degrade)"/>
    <polyline points="${points.join(" ")}" fill="none" stroke="#17754a" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
    ${traitSuite}
    <circle cx="${xd}" cy="${yd}" r="5.5" fill="#fff" stroke="#0e4a31" stroke-width="3"/>
    <rect x="${xd - 74}" y="${Math.max(yd - 34, 2)}" width="66" height="22" rx="6" fill="#0e4a31"/>
    <text x="${xd - 41}" y="${Math.max(yd - 34, 2) + 15}" font-size="12" font-weight="600" fill="#fff" text-anchor="middle">${nombre(dernier.prix)} FDJ</text>
    ${etiquettes}${etiquettesSuite}</svg>`;
}

function tableauMoisSuivants(d) {
  const suite = d.mois_suivants || [];
  if (suite.length < 2) return "";
  const lignes = suite.map(m => {
    const fiable = m.mois_estimes <= 1 ? ["bonne", "vert"] : m.mois_estimes <= 3 ? ["moyenne", "orange"] : ["faible", "gris"];
    return `<tr><td style="text-align:left">${nomMois(m.mois)}</td><td><strong>${nombre(m.prevision_rf)}</strong> FDJ</td>
      <td><span class="pastille ${fiable[1]}">${fiable[0]}</span></td></tr>`;
  }).join("");
  return `<div class="mois-suivants">
    <div class="carte-titre">Les prochains mois</div>
    <table class="tableau"><tr><th style="text-align:left">Mois</th><th>Prix prévu</th><th>Confiance</th></tr>${lignes}</table>
    <div class="petit-gris">Les relevés arrivent avec environ 3 mois de retard. Chaque mois est prévu à partir du mois d'avant : plus on s'éloigne, moins c'est sûr. Si rien ne change : ${nombre(d.prevision_naif)} FDJ.</div>
  </div>`;
}

async function afficherPrix() {
  const ville = document.getElementById("prix-ville").value;
  const produit = document.getElementById("prix-produit").value;
  const carte = document.getElementById("prix-carte");
  afficherTuilesProduits();
  try {
    const d = await api(`/prevision?marche=${encodeURIComponent(ville)}&produit=${produit}`);
    const unite = listes.produits.find(p => p.code === produit).unite;
    const tete = `<div class="resultat-tete">${icone(produit)}
      <div><strong>${echapper(d.nom_produit)} à ${echapper(ville)}</strong>
      <span class="petit-gris">Prix au ${echapper(unite)}, en francs Djibouti</span></div></div>`;
    if (d.prevision_rf === null) {
      carte.innerHTML = `${tete}<p class="intro">${echapper(d.message)}</p>`;
    } else {
      const eleve = d.proba_hausse >= 50;
      const variation = (d.prevision_rf / d.prix_actuel - 1) * 100;
      const tendance = Math.abs(variation) < 1 ? ["Stable", "vert"] : variation > 0
        ? [`En hausse de ${nombre(variation)} %`, "orange"] : [`En baisse de ${nombre(-variation)} %`, "vert"];
      carte.innerHTML = `${tete}
        <div class="comparaison">
          <div class="bloc-prix"><div class="nom">Dernier relevé, ${nomMois(d.dernier_mois)}</div>
            <div class="valeur">${nombre(d.prix_actuel)} <small>FDJ</small></div></div>
          <span class="fleche" aria-hidden="true">&rarr;</span>
          <div class="bloc-prix prevu"><div class="nom">Prévu pour ${nomMois(d.mois_prevu)}</div>
            <div class="valeur">${nombre(d.prevision_rf)} <small>FDJ</small></div></div>
        </div>
        <div class="resultat-pied"><span class="pastille ${tendance[1]}">${tendance[0]}</span>
          <span class="petit-gris">Si rien ne change : ${nombre(d.prevision_naif)} FDJ</span></div>
        ${d.en_chaine ? `<div class="note-chaine">Prévision en chaîne : pas de relevé depuis ${nomMois(d.dernier_mois)}, le modèle a estimé ${d.mois_estimes} mois de suite. Moins fiable.</div>` : ""}
        <div class="jauge ${eleve ? "eleve" : ""}">
          <div class="jauge-haut"><span>Risque de hausse de plus de 5 %</span><strong>${d.proba_hausse} %</strong></div>
          <div class="jauge-fond"><div class="jauge-niveau" style="width:${Math.min(d.proba_hausse, 100)}%"></div><span class="jauge-seuil" title="seuil d'alerte 50 %"></span></div>
          <div class="jauge-bas">${eleve ? "Alerte : le prix pourrait monter. À surveiller de près." : "Pas d'alerte ce mois-ci : le prix devrait rester calme."}</div>
        </div>
        ${tableauMoisSuivants(d)}`;
    }
    document.getElementById("prix-graphique").innerHTML = graphique(d.historique, unite, d.mois_suivants || []);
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
      if (d.prevision_rf === null) return [p, "Pas de relevé récent", "gris"];
      if (d.en_chaine) return [p, `Estimé, relevé de ${nomMois(d.dernier_mois)} (${d.proba_hausse} %)`, "gris"];
      return d.proba_hausse >= 50
        ? [p, `Acheter avant la hausse (${d.proba_hausse} %)`, "orange"]
        : [p, `Pas d'urgence (${d.proba_hausse} %)`, "vert"];
    } catch (e) { return [p, "Indisponible", "gris"]; }
  }));
  zone.innerHTML = lignes.map(([p, texte, couleur]) =>
    `<div class="conseil">${icone(p.code)}<span class="nom">${echapper(p.nom)}</span>
      <span class="pastille ${couleur}">${echapper(texte)}</span></div>`).join("");
}

async function calculerMarge() {
  const achat = document.getElementById("marge-achat").value;
  const poids = document.getElementById("marge-poids").value;
  const vente = document.getElementById("marge-vente").value;
  const zone = document.getElementById("marge-resultat");
  try {
    const d = await api(`/marge?prix_achat_sac=${achat}&poids_sac_kg=${poids}&prix_vente_kg=${vente}`);
    const classe = d.marge_kg < 0 ? "valeur negatif" : "valeur";
    zone.innerHTML = `
      <div><div class="nom">Achat au kg</div><div class="valeur">${nombre(d.achat_kg)}</div></div>
      <div><div class="nom">Marge au kg</div><div class="${classe}">${nombre(d.marge_kg)}</div></div>
      <div><div class="nom">Marge sur l'achat</div><div class="${classe}">${nombre(d.taux_sur_achat)} %</div></div>
      <div class="phrase">Sur un sac, vous gagnez ${nombre(d.marge_par_sac)} FDJ, soit ${nombre(d.marge_pourcent)} % du prix de vente.</div>`;
  } catch (e) {
    zone.innerHTML = `<div class="phrase">Entrez des nombres plus grands que 0.</div>`;
  }
}

// ---------- Ecran 3 : comparer ----------

async function afficherVilles() {
  const produit = document.getElementById("villes-produit").value;
  const carte = document.getElementById("villes-carte");
  try {
    const d = await api(`/comparer?produit=${produit}`);
    const prix = d.marches.map(m => m.prix);
    const max = Math.max(...prix), min = Math.min(...prix);
    const tries = [...d.marches].sort((a, b) => a.prix - b.prix);
    const premier = tries[0].marche;
    // Largeur : 35 % pour le moins cher, 100 % pour le plus cher (les ecarts se voient mieux)
    const largeur = p => max === min ? 100 : 35 + 65 * (p - min) / (max - min);
    const barres = tries.map(m => {
      const classe = m.prix === min ? " moins-cher" : m.prix === max ? " plus-cher" : "";
      return `<div class="barre-ligne">
        <span>${echapper(m.marche)}${m.marche === premier && max > min ? '<span class="moins">le moins cher</span>' : ""}</span>
        <div class="barre-fond"><div class="barre${classe}" style="width:${largeur(m.prix).toFixed(0)}%"></div></div>
        <span class="barre-prix">${nombre(m.prix)} FDJ</span>
      </div>`;
    }).join("");
    carte.innerHTML = `<p class="intro">${echapper(d.nom_produit)}, relevés de ${nomMois(d.mois)}. Écart entre la ville la moins chère et la plus chère : <strong>${nombre(max - min)} FDJ</strong>.</p>
      <div class="barres">${barres}</div>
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
    const cartes = d.alertes.length ? `<div class="liste-alertes">${d.alertes.map(a => `
      <div class="alerte-carte">${icone(codeDuNom(a.produit))}
        <div class="corps"><strong>${echapper(a.produit)}</strong><span class="petit-gris">${echapper(a.marche)}</span></div>
        <div class="alerte-proba">${a.proba_hausse} %</div>
      </div>`).join("")}</div>` : '<div class="message-ok">Aucune alerte ce mois-ci. Les prix devraient rester calmes.</div>';
    zone.innerHTML = `<div class="carte">
        <div class="alertes-tete"><h2 class="carte-titre">Prévisions pour ${nomMois(d.mois_prevu)}</h2>
          <span class="pastille ${d.nb_alertes ? "orange" : "vert"}">${d.nb_alertes} alerte(s) sur ${d.nb_previsions} prévisions</span></div>
        <p class="note">Le pourcentage est le risque que le prix monte de plus de 5 %. Environ une alerte sur trois se confirme (29 % sur le test) : une alerte invite à surveiller, elle n'annonce pas une hausse certaine.</p>
      </div>
      <div style="margin-top:20px">${cartes}</div>`;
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
    const sy = await api("/systeme");
    const dv = await api("/derive");
    const jd = (await api("/decisions")).decisions;
    const coulDerive = {STABLE: "vert", "A SURVEILLER": "orange", DERIVE: "rouge", "TROP PEU": "orange"};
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
        <div class="carte-titre">Santé du système en production
          <span class="pastille ${sy.etat === "OK" ? "vert" : sy.etat === "LENT" ? "orange" : "rouge"}">${sy.etat === "OK" ? "OK" : sy.etat === "LENT" ? "lent" : "alerte"}</span></div>
        <table class="tableau">
          <tr><td>En service depuis</td><td style="text-align:left">${nombre(sy.en_service_depuis_min)} min (démarré le ${echapper(sy.demarre_le)})</td></tr>
          <tr><td>Requêtes reçues</td><td style="text-align:left">${sy.requetes}</td></tr>
          <tr><td>Temps de réponse moyen</td><td style="text-align:left">${sy.temps_moyen_ms === null ? "-" : nombre(sy.temps_moyen_ms) + " ms"}</td></tr>
          <tr><td>Temps de réponse (95 % des requêtes)</td><td style="text-align:left">${sy.temps_p95_ms === null ? "-" : nombre(sy.temps_p95_ms) + " ms"} (seuil ${sy.seuil_lent_ms} ms)</td></tr>
          <tr><td>Erreurs serveur (5xx)</td><td style="text-align:left">${sy.erreurs_serveur} (${nombre(sy.taux_erreurs_serveur_pct)} %)</td></tr>
          <tr><td>Erreurs de saisie (4xx)</td><td style="text-align:left">${sy.erreurs_client}</td></tr>
        </table>
        <table class="tableau"><tr><th>Heure</th><th>Adresse</th><th>Code</th><th>Durée</th></tr>
          ${sy.dernieres_requetes.map(r => `<tr><td>${echapper(r.heure)}</td><td style="text-align:left">${echapper(r.chemin)}</td><td>${r.code}</td><td>${nombre(r.duree_ms)} ms</td></tr>`).join("")}</table>
        <div class="petit-gris">Vérification automatique du site toutes les 30 minutes par GitHub Actions (route /sante).</div>
      </div>
      <div class="carte">
        <div class="carte-titre">Dérive des données (KS et PSI)
          <span class="pastille ${dv.nb_alertes ? "rouge" : "vert"}">${dv.nb_alertes ? dv.nb_alertes + " alerte(s)" : "stable"}</span></div>
        <div class="petit-gris">Référence : ${echapper(dv.reference)}. Règle : ${echapper(dv.regle)} (alpha corrigé ${dv.alpha_bonferroni}).</div>
        <table class="tableau"><tr><th>Variable</th>${dv.variables[0].fenetres.map(f => `<th>${echapper(f.fenetre)}</th>`).join("")}</tr>
          ${dv.variables.map(v => `<tr><td style="text-align:left">${echapper(v.nom)}</td>${v.fenetres.map(f =>
            `<td><span class="pastille ${coulDerive[f.statut]}">${f.psi === undefined ? "-" : "PSI " + nombre(f.psi)}</span></td>`).join("")}</tr>`).join("")}</table>
        <p class="intro">${echapper(dv.conclusion)}</p>
      </div>
      <div class="carte">
        <div class="carte-titre">Journal des décisions de promotion</div>
        <table class="tableau"><tr><th>Date (UTC)</th><th>Décision</th><th>Raison</th><th>Commit</th></tr>
          ${jd.map(j => `<tr><td>${echapper(j.date_utc.replace("T", " ").slice(0, 16))}</td>
            <td><span class="pastille ${j.decision === "ACCEPTE" ? "vert" : "rouge"}">${j.decision === "ACCEPTE" ? "acceptée" : "refusée"}</span></td>
            <td style="text-align:left">${echapper(j.raison)}</td><td><code>${echapper(j.commit)}</code></td></tr>`).join("")}</table>
        <div class="petit-gris">Un nouveau modèle remplace l'ancien seulement si : contrat de données accepté, RMSE du RF inférieur au naïf, AUC d'au moins 0,65, et pas plus de 2 % d'erreur en plus que la version en service.</div>
      </div>
      ${d.par_horizon && d.par_horizon.length ? `<div class="carte">
        <div class="carte-titre">Erreur selon l'horizon (test 2023-2026)</div>
        <table class="tableau"><tr><th>Horizon</th><th>Naïf</th><th>Random Forest</th></tr>
          ${d.par_horizon.map(h => `<tr><td>${h.horizon} mois</td><td>${nombre(h.mae_naif)}</td><td>${nombre(h.mae_rf)}</td></tr>`).join("")}</table>
        <div class="petit-gris">MAE en FDJ. Plus on prévoit loin, plus l'erreur grandit, pour les deux méthodes.</div>
      </div>` : ""}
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
  document.querySelectorAll(".nav a").forEach(a => {
    a.classList.toggle("actif", a.dataset.ecran === ecran);
    if (a.dataset.ecran === ecran) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  document.getElementById("titre").textContent = TITRES[ecran];
  document.getElementById("surtitre").textContent = SURTITRES[ecran];
  document.getElementById("accroche").textContent = ACCROCHES[ecran];
  const bandeau = document.getElementById("bandeau");
  bandeau.classList.toggle("admin", ecran === "admin");
  bandeau.classList.toggle("compact", ecran !== "prix");
  AFFICHAGES[ecran]();
}

async function compterAlertes() {
  try {
    const d = await api("/alertes");
    const pastille = document.getElementById("nb-alertes");
    pastille.textContent = d.nb_alertes;
    pastille.hidden = d.nb_alertes === 0;
  } catch (e) { /* le compteur reste cache */ }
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
  document.getElementById("choix-produits").addEventListener("click", choisirProduit);
  document.getElementById("com-ville").addEventListener("change", afficherConseils);
  for (const id of ["marge-achat", "marge-poids", "marge-vente"])
    document.getElementById(id).addEventListener("input", calculerMarge);
  document.getElementById("villes-produit").addEventListener("change", afficherVilles);
  document.getElementById("form-signaler").addEventListener("submit", envoyerSignalement);
  window.addEventListener("hashchange", () => { montrer(); window.scrollTo(0, 0); });
  montrer();
  compterAlertes();
}

demarrer().catch(e => {
  document.querySelector("main").innerHTML = `<div class="message-erreur">L'application ne répond pas : ${echapper(e.message)}. Lancer d'abord python lancer_pipeline.py puis uvicorn.</div>`;
});
