// Interface de DiagPalu : uniquement de l'affichage et des appels à l'API Python.
// Aucune règle médicale ne doit être écrite ici : tout le raisonnement est fait par le moteur.
"use strict";

const etat = {
  cnn: null,          // résultat de l'analyse d'images envoyé au moteur (null = pas d'image)
  urlsMiniatures: [], // URLs temporaires des miniatures (libérées à chaque nouvelle analyse)
  arriere: null,      // session de chaînage arrière en cours
};

// Faits « oui » par défaut (la plupart des patients vus au Cameroun vivent en zone d'endémie).
const OUI_PAR_DEFAUT = new Set(["zone_endemie", "temperature_mesuree"]);
const $ = (id) => document.getElementById(id);

// ---------------------------------------------------------------------------
// Outils
// ---------------------------------------------------------------------------

async function appelerApi(url, options = {}) {
  const reponse = await fetch(url, options);
  if (!reponse.ok) {
    let message = `Erreur ${reponse.status}`;
    try { message = (await reponse.json()).detail || message; } catch (_) { /* réponse non JSON */ }
    throw new Error(message);
  }
  return reponse;
}

function postJson(url, donnees) {
  return appelerApi(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(donnees),
  });
}

function creer(balise, classe, texte) {
  const element = document.createElement(balise);
  if (classe) element.className = classe;
  if (texte !== undefined) element.textContent = texte; // textContent : pas d'injection HTML
  return element;
}

// Petit message temporaire en bas de l'écran (remplace les boîtes d'alerte du navigateur).
let minuterieNotification = null;
function notifier(message) {
  const zone = $("notification");
  zone.textContent = message;
  zone.hidden = false;
  clearTimeout(minuterieNotification);
  minuterieNotification = setTimeout(() => { zone.hidden = true; }, 4000);
}

// Typographie française : espace insécable avant « ? », « : », « ; » et « ! » (pas de signe seul en début de ligne).
const typo = (texte) => String(texte).replace(/ ([?:;!%])/g, "\u00A0$1");

function ouiNon(valeur) {
  if (valeur === true) return "oui";
  if (valeur === false) return "non";
  return String(valeur);
}

// ---------------------------------------------------------------------------
// Navigation entre les écrans
// ---------------------------------------------------------------------------

function afficher(ecran) {
  document.querySelectorAll(".ecran").forEach((s) => { s.hidden = s.id !== `ecran-${ecran}`; });
  const etapes = $("etapes");
  etapes.hidden = !["clinique", "frottis", "resultat"].includes(ecran);
  etapes.querySelectorAll("li").forEach((li) => li.classList.toggle("actif", li.dataset.ecran === ecran));
  window.scrollTo(0, 0);
}

document.querySelectorAll("[data-aller]").forEach((bouton) =>
  bouton.addEventListener("click", () => afficher(bouton.dataset.aller)));

// ---------------------------------------------------------------------------
// Accueil
// ---------------------------------------------------------------------------

async function verifierServeur() {
  try {
    const donnees = await (await appelerApi("/api/sante")).json();
    $("etat-serveur").classList.add("pret");
    $("etat-serveur").textContent =
      `Moteur ${donnees.application} v${donnees.version} prêt : ${donnees.nb_regles} règles chargées, ` +
      `modèle CNN ${donnees.modele_disponible ? "disponible" : "absent (analyse d'images indisponible)"}.`;
  } catch (erreur) {
    $("etat-serveur").classList.add("en-erreur");
    $("etat-serveur").textContent = `Impossible de joindre le moteur DiagPalu (${erreur.message}).`;
  }
}

// ---------------------------------------------------------------------------
// Écran clinique : formulaire construit à partir des questions de regles.json
// ---------------------------------------------------------------------------

function creerInterrupteur(fait) {
  const label = creer("label", "interrupteur");
  label.id = `ligne-${fait.nom}`;
  const case_ = document.createElement("input");
  case_.type = "checkbox";
  case_.id = fait.nom;
  case_.dataset.fait = fait.nom;
  case_.checked = OUI_PAR_DEFAUT.has(fait.nom);
  const ouiNonTexte = creer("span", "etat-oui-non", case_.checked ? "oui" : "non");
  case_.addEventListener("change", () => { ouiNonTexte.textContent = case_.checked ? "oui" : "non"; });
  label.append(case_, creer("span", "", typo(fait.question)), ouiNonTexte);
  return label;
}

async function construireFormulaire() {
  const sections = await (await appelerApi("/api/formulaire")).json();
  const zones = { profil: "zone-profil", fievre: "zone-fievre", symptomes: "zone-symptomes", gravite: "zone-gravite" };
  for (const [section, idZone] of Object.entries(zones)) {
    for (const fait of sections[section]) {
      if (fait.type === "booleen") $(idZone).append(creerInterrupteur(fait));
    }
  }
  $("sexe").addEventListener("change", majChampsConditionnels);
  $("temperature_mesuree").addEventListener("change", majChampsConditionnels);
  majChampsConditionnels();
}

function majChampsConditionnels() {
  // La question « enceinte » n'a de sens que pour une patiente.
  const estFemme = $("sexe").value === "F";
  $("ligne-enceinte").hidden = !estFemme;
  if (!estFemme) $("enceinte").checked = false;
  $("champ-temperature").hidden = !$("temperature_mesuree").checked;
}

function collecterReponses() {
  const reponses = {};
  document.querySelectorAll("#formulaire input[data-fait]").forEach((c) => { reponses[c.dataset.fait] = c.checked; });

  const age = $("age").valueAsNumber;
  if (Number.isNaN(age) || age < 0 || age > 120) throw new Error("Veuillez indiquer un âge valide (0 à 120 ans).");
  reponses.age = age;
  reponses.sexe = $("sexe").value;

  if (reponses.temperature_mesuree) {
    const temperature = $("temperature").valueAsNumber;
    if (Number.isNaN(temperature) || temperature < 30 || temperature > 45) {
      throw new Error("Veuillez indiquer la température mesurée (entre 30 et 45 °C) ou décocher « température mesurée ».");
    }
    reponses.temperature = temperature;
  }
  return reponses;
}

$("formulaire").addEventListener("submit", (evenement) => {
  evenement.preventDefault();
  try {
    collecterReponses();
    $("erreur-clinique").textContent = "";
    afficher("frottis");
  } catch (erreur) {
    $("erreur-clinique").textContent = erreur.message;
  }
});

// ---------------------------------------------------------------------------
// Écran frottis : envoi des images au CNN
// ---------------------------------------------------------------------------

async function analyserImages(listeFichiers) {
  const fichiers = Array.from(listeFichiers).filter((f) => /\.(png|jpe?g)$/i.test(f.name));
  if (fichiers.length === 0) {
    $("etat-analyse").textContent = "Aucune image PNG ou JPEG trouvée.";
    return;
  }
  $("etat-analyse").textContent = `Analyse de ${fichiers.length} image(s) par le CNN...`;
  $("btn-resultat").disabled = true;

  const formulaire = new FormData();
  fichiers.forEach((f) => formulaire.append("images", f, f.name));
  try {
    const analyse = await (await appelerApi("/api/analyser-images", { method: "POST", body: formulaire })).json();
    etat.cnn = {
      parasitemie: analyse.parasitemie, confiance: analyse.confiance,
      nb_cellules: analyse.nb_cellules, nb_parasitees: analyse.nb_parasitees,
    };
    afficherAnalyse(analyse, fichiers);
    $("etat-analyse").textContent = "Analyse terminée.";
    $("btn-resultat").disabled = false;
  } catch (erreur) {
    $("etat-analyse").textContent = `Échec de l'analyse : ${erreur.message}`;
  }
}

function afficherAnalyse(analyse, fichiers) {
  etat.urlsMiniatures.forEach((url) => URL.revokeObjectURL(url));
  etat.urlsMiniatures = [];
  const zone = $("miniatures");
  zone.replaceChildren();
  analyse.predictions.forEach((p, i) => {
    const url = URL.createObjectURL(fichiers[i]);
    etat.urlsMiniatures.push(url);
    const carte = creer("figure", `miniature ${p.classe}`);
    carte.style.margin = "0";
    const image = document.createElement("img");
    image.src = url;
    image.alt = p.nom;
    const etiquette = p.classe === "parasitee" ? "Parasitée" : "Saine";
    carte.append(
      image,
      creer("span", "etiquette", typo(`${etiquette} ${Math.round(p.confiance * 100)} %`)),
      creer("span", "nom", p.nom),
    );
    carte.title = `${p.nom} : probabilité parasitée = ${(p.p_parasitee * 100).toFixed(1)} %`;
    zone.append(carte);
  });

  const synthese = $("synthese-frottis");
  synthese.replaceChildren();
  const bloc = (titre, valeur) => { const d = creer("div"); d.append(creer("strong", "", valeur), creer("span", "", titre)); return d; };
  synthese.append(
    bloc("cellules analysées", analyse.nb_cellules),
    bloc("cellules parasitées", analyse.nb_parasitees),
    bloc("indice de parasitémie", `${analyse.parasitemie} %`),
    bloc("confiance moyenne du CNN", `${Math.round(analyse.confiance * 100)} %`),
  );
  synthese.hidden = false;
}

function reinitialiserFrottis() {
  etat.cnn = null;
  etat.urlsMiniatures.forEach((url) => URL.revokeObjectURL(url));
  etat.urlsMiniatures = [];
  $("miniatures").replaceChildren();
  $("synthese-frottis").hidden = true;
  $("etat-analyse").textContent = "";
  $("btn-resultat").disabled = true;
  $("fichiers").value = "";
  $("dossier").value = "";
}

$("fichiers").addEventListener("change", (e) => analyserImages(e.target.files));
$("dossier").addEventListener("change", (e) => analyserImages(e.target.files));
// Glisser-déposer des images sur la zone prévue
const zoneDepot = $("zone-depot");
["dragenter", "dragover"].forEach((type) => zoneDepot.addEventListener(type, (e) => {
  e.preventDefault();
  zoneDepot.classList.add("survol");
}));
["dragleave", "drop"].forEach((type) => zoneDepot.addEventListener(type, () => zoneDepot.classList.remove("survol")));
zoneDepot.addEventListener("drop", (e) => {
  e.preventDefault();
  analyserImages(e.dataTransfer.files);
});
$("btn-passer").addEventListener("click", () => { reinitialiserFrottis(); lancerDiagnostic(); });
$("btn-resultat").addEventListener("click", lancerDiagnostic);

// ---------------------------------------------------------------------------
// Écran résultat : chaînage avant
// ---------------------------------------------------------------------------

async function lancerDiagnostic() {
  try {
    const resultat = await (await postJson("/api/diagnostic", { reponses: collecterReponses(), cnn: etat.cnn })).json();
    afficherResultat(resultat);
    afficher("resultat");
  } catch (erreur) {
    $("etat-analyse").textContent = `Erreur : ${erreur.message}`;
  }
}

function afficherResultat(resultat) {
  const o = resultat.orientation;
  $("carte-orientation").className = `carte orientation couleur-${o.couleur}`;
  $("orientation-code").textContent = o.code || "?";
  $("orientation-libelle").textContent = o.libelle;
  $("orientation-certitude").textContent = `${o.certitude} %`;
  $("barre-certitude").style.width = `${o.certitude}%`;

  $("resume-images").textContent = etat.cnn
    ? `Analyse d'images : ${etat.cnn.nb_parasitees} cellule(s) parasitée(s) sur ${etat.cnn.nb_cellules}, ` +
      `indice de parasitémie ${etat.cnn.parasitemie} %.`
    : "Aucune image analysée : conclusion établie sur la clinique seule (certitude plus faible).";
  $("regles-declenchees").textContent = resultat.regles_declenchees.join(", ") || "aucune";
  $("pourquoi").textContent = resultat.pourquoi.join("\n") || "Aucune orientation n'a pu être établie.";
  $("trace").textContent = resultat.trace.join("\n\n") || "Aucune règle déclenchée.";

  const corps = $("table-faits");
  corps.replaceChildren();
  resultat.faits.forEach((f) => {
    const ligne = creer("tr");
    ligne.append(
      creer("td", "", f.libelle),
      creer("td", "", ouiNon(f.valeur)),
      creer("td", "", `${f.certitude} %`),
      creer("td", "", f.comment.slice(1).map((l) => l.replace(/^\s*-\s*/, "")).join(" ; ")),
    );
    corps.append(ligne);
  });
}

$("btn-exporter").addEventListener("click", async () => {
  try {
    const reponse = await postJson("/api/rapport", { reponses: collecterReponses(), cnn: etat.cnn });
    const lien = document.createElement("a");
    lien.href = URL.createObjectURL(await reponse.blob());
    lien.download = `rapport_diagpalu_${new Date().toISOString().slice(0, 16).replace(/[:T]/g, "-")}.txt`;
    lien.click();
    setTimeout(() => URL.revokeObjectURL(lien.href), 1000);
    notifier("Rapport patient exporté dans le dossier des téléchargements.");
  } catch (erreur) {
    notifier(`Export impossible : ${erreur.message}`);
  }
});

function nouveauPatient() {
  $("formulaire").reset();
  document.querySelectorAll("#formulaire input[data-fait]").forEach((c) => {
    c.checked = OUI_PAR_DEFAUT.has(c.dataset.fait);
    c.dispatchEvent(new Event("change"));
  });
  majChampsConditionnels();
  $("erreur-clinique").textContent = "";
  reinitialiserFrottis();
  afficher("clinique");
}

$("btn-nouveau").addEventListener("click", nouveauPatient);
$("btn-nouveau-2").addEventListener("click", nouveauPatient);

// ---------------------------------------------------------------------------
// Mode chaînage arrière
// ---------------------------------------------------------------------------

async function chargerButs() {
  const buts = await (await appelerApi("/api/buts")).json();
  $("but").replaceChildren(...buts.map((b) => { const o = creer("option", "", b.libelle); o.value = b.nom; return o; }));
}

async function etapeArriere() {
  const s = etat.arriere;
  const resultat = await (await postJson("/api/chainage-arriere", { but: s.but, reponses: s.reponses })).json();
  if (!resultat.termine) {
    s.question = resultat.question;
    $("compteur-questions").textContent = `Question ${s.historique.length + 1}`;
    $("texte-question").textContent = typo(resultat.question.question);
    const booleen = resultat.question.type === "booleen";
    $("reponse-booleen").hidden = !booleen;
    $("reponse-valeur").hidden = booleen;
    if (!booleen) {
      const champ = $("valeur-question");
      champ.value = "";
      champ.type = resultat.question.type === "nombre" ? "number" : "text";
      champ.step = "any";
      champ.focus();
    }
    $("zone-question").hidden = false;
    return;
  }
  $("zone-question").hidden = true;
  const titre = $("texte-conclusion");
  titre.className = resultat.etabli ? "etabli" : "non-etabli";
  titre.textContent = resultat.etabli
    ? `Hypothèse établie : « ${resultat.but.libelle} » avec une certitude de ${resultat.certitude} %.`
    : `Hypothèse non établie : « ${resultat.but.libelle} » ne peut pas être prouvée avec ces réponses.`;
  $("pourquoi-arriere").textContent = resultat.pourquoi.join("\n") || "Aucune règle n'a permis de conclure.";
  $("trace-arriere").textContent = resultat.trace.join("\n\n") || "Aucune règle déclenchée.";
  $("zone-conclusion").hidden = false;
}

function repondre(valeur) {
  const s = etat.arriere;
  s.reponses[s.question.nom] = valeur;
  s.historique.push(`${s.question.question} ${ouiNon(valeur)}`);
  $("historique").replaceChildren(...s.historique.map((h) => creer("li", "", h)));
  $("zone-historique").hidden = false;
  etapeArriere().catch((e) => notifier(e.message));
}

$("btn-arriere").addEventListener("click", () => afficher("arriere"));
$("btn-demarrer").addEventListener("click", () => {
  etat.arriere = { but: $("but").value, reponses: {}, historique: [], question: null };
  ["zone-conclusion", "zone-historique"].forEach((id) => { $(id).hidden = true; });
  $("historique").replaceChildren();
  etapeArriere().catch((e) => notifier(e.message));
});
document.querySelectorAll("[data-reponse]").forEach((b) =>
  b.addEventListener("click", () => repondre(b.dataset.reponse === "true")));
$("reponse-valeur").addEventListener("submit", (e) => {
  e.preventDefault();
  const champ = $("valeur-question");
  repondre(champ.type === "number" ? Number(champ.value) : champ.value.trim());
});

// ---------------------------------------------------------------------------
// Quitter
// ---------------------------------------------------------------------------

$("btn-quitter").addEventListener("click", async () => {
  try {
    const donnees = await (await appelerApi("/api/quitter", { method: "POST" })).json();
    document.querySelector("main").replaceChildren(creer("div", "carte", donnees.message));
  } catch (_) {
    document.querySelector("main").replaceChildren(creer("div", "carte", "DiagPalu est arrêté."));
  }
});

// Signe de vie : tant que la page est ouverte, le serveur reste actif (arrêt automatique sinon).
function signeDeVie() { fetch("/api/signe-de-vie", { method: "POST" }).catch(() => {}); }
setInterval(signeDeVie, 20000);

// Démarrage
signeDeVie();
verifierServeur();
construireFormulaire().catch((e) => { $("etat-serveur").textContent = `Erreur de chargement : ${e.message}`; });
chargerButs().catch(() => {});
