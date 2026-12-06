// Interface de DiagPalu : uniquement de l'affichage et des appels à l'API Python.
// Aucune règle médicale ne doit être écrite ici.

async function verifierServeur() {
  const etat = document.getElementById("etat-serveur");
  try {
    const reponse = await fetch("/api/sante");
    const donnees = await reponse.json();
    etat.textContent =
      `Moteur ${donnees.application} v${donnees.version} prêt. ` +
      `Base de règles : ${donnees.regles_disponibles ? "chargée" : "absente"}. ` +
      `Modèle CNN : ${donnees.modele_disponible ? "chargé" : "absent"}.`;
  } catch (erreur) {
    etat.textContent = "Impossible de joindre le moteur DiagPalu.";
  }
}

async function quitter() {
  const reponse = await fetch("/api/quitter", { method: "POST" });
  const donnees = await reponse.json();
  document.body.innerHTML = `<main><div class="carte"><p>${donnees.message}</p></div></main>`;
}

document.getElementById("btn-quitter").addEventListener("click", quitter);
verifierServeur();
