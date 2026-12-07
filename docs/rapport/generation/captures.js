const puppeteer = require(process.env.HOME + "/.nvm/versions/node/v24.14.0/lib/node_modules/@mermaid-js/mermaid-cli/node_modules/puppeteer");
const path = require("path");
const DEMO = process.argv[2], OUT = process.argv[3], URL = "http://127.0.0.1:8777/";
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

async function remplir(page, { age = 30, temperature = 36.8, oui = [] }) {
  await page.evaluate(({ age, temperature, oui }) => {
    document.getElementById("age").value = age;
    document.getElementById("temperature").value = temperature;
    for (const nom of oui) {
      const c = document.getElementById(nom);
      c.checked = true; c.dispatchEvent(new Event("change"));
    }
  }, { age, temperature, oui });
}

// L'en-tête reste collé en haut de l'écran : pour les captures d'éléments longs, on le laisse défiler.
const enTeteFixe = (page) => page.addStyleTag({ content: "header { position: static !important; }" });

async function scenario(page, nom, clinique, images, captures = {}) {
  await page.goto(URL, { waitUntil: "networkidle0" });
  await enTeteFixe(page);
  await page.click("#btn-nouveau"); await pause(300);
  await remplir(page, clinique);
  await pause(500); // laisse finir l'animation des interrupteurs
  if (captures.clinique) await page.screenshot({ path: `${OUT}/${captures.clinique}`, fullPage: true });
  if (captures.gravite) await (await page.$("#zone-gravite")).screenshot({ path: `${OUT}/${captures.gravite}` });
  await page.click('#formulaire button[type="submit"]'); await pause(400);
  if (images) {
    const fichiers = require("fs").readdirSync(path.join(DEMO, images)).filter((f) => f.endsWith(".png")).sort();
    await (await page.$("#fichiers")).uploadFile(...fichiers.map((f) => path.join(DEMO, images, f)));
    await page.waitForFunction(() => !document.getElementById("btn-resultat").disabled, { timeout: 20000 });
    await pause(300);
    if (captures.frottis) await page.screenshot({ path: `${OUT}/${captures.frottis}`, fullPage: true });
    await page.click("#btn-resultat");
  } else {
    await page.click("#btn-passer");
  }
  await page.waitForFunction(() => document.getElementById("orientation-code").textContent.trim() !== "", { timeout: 20000 });
  await pause(400);
  if (captures.resultat) await page.screenshot({ path: `${OUT}/${captures.resultat}` });
  if (captures.carte) await (await page.$("#carte-orientation")).screenshot({ path: `${OUT}/${captures.carte}` });
  if (captures.pourquoi) await (await page.$("#pourquoi")).screenshot({ path: `${OUT}/${captures.pourquoi}` });
  if (captures.trace) {
    await page.evaluate(() => document.querySelectorAll("#ecran-resultat details").forEach((d) => (d.open = true)));
    await pause(200);
    await (await page.$("#trace")).screenshot({ path: `${OUT}/${captures.trace}` });
  }
  console.log(nom, await page.$eval("#orientation-code", (e) => e.textContent), await page.$eval("#orientation-certitude", (e) => e.textContent));
}

(async () => {
  const navigateur = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: true, args: ["--no-sandbox"] });
  const page = await navigateur.newPage();
  await page.setViewport({ width: 1280, height: 860, deviceScaleFactor: 1.5 });

  await page.goto(URL, { waitUntil: "networkidle0" }); await pause(500);
  await page.screenshot({ path: `${OUT}/01_accueil.png` });

  await scenario(page, "C", { age: 3, temperature: 39.2, oui: ["fievre_declaree", "convulsions_repetees"] }, "scenario_C_grave",
    { clinique: "02_clinique.png", gravite: "03_gravite.png", frottis: "04_frottis.png", resultat: "05_resultat_C.png", carte: "08c_carte_C.png" });
  await scenario(page, "B", { temperature: 38.9, oui: ["fievre_declaree", "frissons", "cephalees"] }, "scenario_B_simple",
    { pourquoi: "06_pourquoi_B.png", trace: "07_trace_B.png", carte: "08b_carte_B.png" });
  await scenario(page, "A", {}, "scenario_A_sain", { carte: "08a_carte_A.png" });
  await scenario(page, "D", { temperature: 38.5, oui: ["fievre_declaree", "frissons"] }, null, { carte: "08d_carte_D.png" });

  // Chaînage arrière : hypothèse « paludisme grave suspecté »
  await page.goto(URL, { waitUntil: "networkidle0" });
  await enTeteFixe(page);
  await page.click("#btn-arriere"); await pause(300);
  await page.select("#but", "paludisme_grave_suspect");
  await page.click("#btn-demarrer");
  for (let i = 1; i <= 25; i++) {
    await pause(400);
    const fini = await page.$eval("#zone-conclusion", (e) => !e.hidden);
    if (fini) break;
    const question = await page.$eval("#texte-question", (e) => e.textContent);
    if (i === 4) await page.screenshot({ path: `${OUT}/09_arriere_question.png`, fullPage: true });
    const champValeur = await page.$eval("#reponse-valeur", (e) => !e.hidden);
    if (champValeur) {
      await page.$eval("#valeur-question", (e) => (e.value = "39"));
      await page.click('#reponse-valeur button[type="submit"]');
    } else {
      const oui = /convulsions/i.test(question);
      await page.click(`#reponse-booleen button[data-reponse="${oui}"]`);
    }
  }
  await pause(400);
  await (await page.$("#zone-conclusion")).screenshot({ path: `${OUT}/10_arriere_conclusion.png` });
  console.log("arrière :", await page.$eval("#texte-conclusion", (e) => e.textContent));
  await navigateur.close();
})().catch((e) => { console.error(e); process.exit(1); });
