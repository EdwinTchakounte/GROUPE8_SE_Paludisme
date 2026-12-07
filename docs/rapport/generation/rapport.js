// Génération du rapport DiagPalu (Groupe 8) au format Word.
// Usage : node rapport.js <racine_projet> <dossier_figures> <sortie.docx> [pages.json]
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, BorderStyle, HeadingLevel, Footer, PageNumber, PageBreak, LevelFormat, VerticalAlign,
  TabStopType, TabStopPosition, PageBorderDisplay, PageBorderOffsetFrom, PageBorderZOrder,
} = require("docx");

const [RACINE, FIG, SORTIE, PAGES] = process.argv.slice(2);
const pages = PAGES && fs.existsSync(PAGES) ? JSON.parse(fs.readFileSync(PAGES, "utf8")) : {};
const ENSEIGNANT = "M.\u00A0FOFIE Dylan";
const POLICE = "Times New Roman";
const BLEU = "1F3864", BLEU_CLAIR = "4472C4";
const LARGEUR = 9071; // 16 cm utiles (A4, marges 2,5 cm)
const LARGEUR_PX = 600;

// ---------------------------------------------------------------- outils
// Typographie française : espaces insécables pour éviter les coupures disgracieuses en fin de ligne
// (avant ; : ? ! », après «, entre un nombre et son unité, dans les milliers et les formules).
const NBSP = "\u00A0";
function typo(texte) {
  return texte
    .replace(/(\d) (?=\d{3}(?!\d))/g, `$1${NBSP}`)
    .replace(/(\d) (?=(%|°C|Mo|Go|Ko|ans|h)(?![\p{L}\d]))/gu, `$1${NBSP}`)
    .replace(/(\S) - (?=[\d(])/g, `$1${NBSP}-${NBSP}`)
    .replace(/ (?=[;:?!»])/g, NBSP)
    .replace(/« /g, `«${NBSP}`);
}
function runs(texte, base = {}) {
  texte = typo(texte);
  // **gras** et `code` dans le texte
  const morceaux = [];
  const re = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`)/g;
  let dernier = 0, m;
  while ((m = re.exec(texte))) {
    if (m.index > dernier) morceaux.push(new TextRun({ text: texte.slice(dernier, m.index), ...base }));
    const t = m[0];
    if (t.startsWith("**")) morceaux.push(new TextRun({ text: t.slice(2, -2), bold: true, ...base }));
    else if (t.startsWith("*")) morceaux.push(new TextRun({ text: t.slice(1, -1), italics: true, ...base }));
    else morceaux.push(new TextRun({ text: t.slice(1, -1), font: "Courier New", size: 20, ...base }));
    dernier = m.index + t.length;
  }
  if (dernier < texte.length) morceaux.push(new TextRun({ text: texte.slice(dernier), ...base }));
  return morceaux;
}
const P = (texte, opts = {}) => new Paragraph({ children: runs(texte), alignment: AlignmentType.JUSTIFIED, spacing: { after: 120, line: 276 }, ...opts });
const puce = (texte, niveau = 0) => new Paragraph({ children: runs(texte), numbering: { reference: "puces", level: niveau }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 60, line: 276 } });
let listeNum = 0;
const nouvelleListe = () => ++listeNum;
const num = (texte, liste) => new Paragraph({ children: runs(texte), numbering: { reference: "numeros", level: 0, instance: liste }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 60, line: 276 } });

const titres = []; // pour le sommaire
function H1(texte, sautDePage = true) {
  titres.push({ niveau: 1, texte });
  return new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: sautDePage, children: [new TextRun(texte)],
    border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: BLEU_CLAIR, space: 4 } } });
}
function H2(texte) { titres.push({ niveau: 2, texte }); return new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(texte)] }); }
const H3 = (texte) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(texte)] });

const bordure = { style: BorderStyle.SINGLE, size: 4, color: "A6A6A6" };
const bordures = { top: bordure, bottom: bordure, left: bordure, right: bordure };
let noTableau = 0, noFigure = 0;
function legende(texte) {
  return new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 200 },
    children: [new TextRun({ text: texte, italics: true, size: 20 })] });
}
function tableau(entetes, lignes, largeurs, titre) {
  const total = largeurs.reduce((a, b) => a + b, 0);
  const cellule = (texte, i, entete) => new TableCell({
    width: { size: largeurs[i], type: WidthType.DXA }, borders: bordures, verticalAlign: VerticalAlign.CENTER,
    shading: entete ? { fill: BLEU, type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: String(texte).split("\n").map((l) => new Paragraph({ children: runs(l, { size: 22, color: entete ? "FFFFFF" : undefined, bold: entete || undefined }) })),
  });
  const contenu = [new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: largeurs,
    rows: [new TableRow({ tableHeader: true, children: entetes.map((e, i) => cellule(e, i, true)) }),
      ...lignes.map((l) => new TableRow({ cantSplit: true, children: l.map((c, i) => cellule(c, i, false)) }))],
  })];
  if (titre) contenu.push(legende(`Tableau ${++noTableau} : ${titre}`));
  else contenu.push(new Paragraph({ spacing: { after: 120 }, children: [] }));
  return contenu;
}
function figure(fichier, titre, largeurPx = LARGEUR_PX) {
  const chemin = fichier.startsWith("/") ? fichier : path.join(FIG, fichier);
  const donnees = fs.readFileSync(chemin);
  const l = donnees.readUInt32BE(16), h = donnees.readUInt32BE(20); // dimensions PNG
  const largeur = Math.min(largeurPx, LARGEUR_PX);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120 },
      children: [new ImageRun({ type: "png", data: donnees, transformation: { width: largeur, height: Math.round(largeur * h / l) },
        altText: { title: titre, description: titre, name: path.basename(chemin) } })] }),
    legende(`Figure ${++noFigure} : ${titre}`),
  ];
}
function code(lignes) {
  return lignes.map((l, i) => new Paragraph({
    spacing: { after: 0, line: 240 }, shading: { fill: "F2F2F2", type: ShadingType.CLEAR, color: "auto" },
    border: i === 0 ? { top: bordure } : i === lignes.length - 1 ? { bottom: bordure } : undefined,
    children: [new TextRun({ text: l.length ? l : " ", font: "Courier New", size: 17 })],
  })).concat([new Paragraph({ spacing: { after: 120 }, children: [] })]);
}

// ---------------------------------------------------------------- couverture
function sansBordure() { const n = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }; return { top: n, bottom: n, left: n, right: n }; }
function ligneCentree(texte, opts = {}) {
  return new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 0 }, children: [new TextRun({ text: texte, bold: true, size: 18, ...opts })] });
}
function bandeau(texte, taille = 28, largeur = LARGEUR, espace = 200) {
  return new Table({
    width: { size: largeur, type: WidthType.DXA }, columnWidths: [largeur], alignment: AlignmentType.CENTER,
    rows: [new TableRow({ children: [new TableCell({
      width: { size: largeur, type: WidthType.DXA }, shading: { fill: BLEU_CLAIR, type: ShadingType.CLEAR, color: "auto" },
      borders: { top: { style: BorderStyle.SINGLE, size: 12, color: BLEU }, bottom: { style: BorderStyle.SINGLE, size: 12, color: BLEU },
        left: { style: BorderStyle.SINGLE, size: 12, color: BLEU }, right: { style: BorderStyle.SINGLE, size: 12, color: BLEU } },
      margins: { top: espace, bottom: espace, left: 200, right: 200 },
      children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: texte, bold: true, size: taille })] })],
    })] })],
  });
}
function couverture() {
  const logo = (f, w) => {
    const d = fs.readFileSync(path.join(RACINE, "docs/rapport/logos", f));
    const dims = { "logo_universite_douala.jpg": [139, 183], "logo_enspd.jpg": [306, 165] }[f];
    return new Paragraph({ alignment: AlignmentType.CENTER, children: [new ImageRun({ type: "jpg", data: d,
      transformation: { width: w, height: Math.round(w * dims[1] / dims[0]) }, altText: { title: f, description: f, name: f } })] });
  };
  const col = (enfants, w) => new TableCell({ width: { size: w, type: WidthType.DXA }, borders: sansBordure(), verticalAlign: VerticalAlign.CENTER, children: enfants });
  const fr = ["REPUBLIQUE DU CAMEROUN", "UNIVERSITE DE DOUALA", "*********", "ECOLE NATIONALE SUPERIEURE", "POLYTECHNIQUE DE DOUALA", "**********"];
  const en = ["REPUBLIC OF CAMEROON", "UNIVERSITY OF DOUALA", "*********", "NATIONAL HIGHER POLYTECHNIC", "SCHOOL OF DOUALA", "*********"];
  const entete = new Table({
    width: { size: LARGEUR, type: WidthType.DXA }, columnWidths: [1500, 3035, 3036, 1500],
    rows: [new TableRow({ children: [
      col([logo("logo_universite_douala.jpg", 70)], 1500), col(fr.map((t) => ligneCentree(t)), 3035),
      col(en.map((t) => ligneCentree(t)), 3036), col([logo("logo_enspd.jpg", 95)], 1500)] })],
  });
  const membres = [["TCHAMBA TCHAKOUNTE Edwin", "24G01867"], ["SONHAFOUO MANFOUO Jeannia", "24G01808"], ["KAMENI PADJI Darcel Andrea", "24G01764"]];
  const cell = (t, w, entete) => new TableCell({ width: { size: w, type: WidthType.DXA }, borders: bordures,
    shading: entete ? { fill: BLEU, type: ShadingType.CLEAR, color: "auto" } : undefined, margins: { top: 80, bottom: 80, left: 120, right: 120 },
    children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: t, bold: true, size: 24, color: entete ? "FFFFFF" : undefined })] })] });
  const tableMembres = new Table({ width: { size: 7000, type: WidthType.DXA }, columnWidths: [4600, 2400], alignment: AlignmentType.CENTER,
    rows: [new TableRow({ children: [cell("Noms et Prénoms", 4600, true), cell("Matricules", 2400, true)] }),
      ...membres.map(([n, m]) => new TableRow({ children: [cell(n, 4600), cell(m, 2400)] }))] });
  const vide = (apres = 240) => new Paragraph({ spacing: { after: apres }, children: [] });
  return [
    entete, vide(480),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ text: `EC : Intelligence Artificielle et Systèmes Experts, ${ENSEIGNANT}`, bold: true, size: 26 })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 480 }, children: [new TextRun({ text: "GLO 5 ALTERNANCE    GROUPE 8", bold: true, size: 26 })] }),
    bandeau("SYSTÈME EXPERT D'AIDE AU DIAGNOSTIC DU PALUDISME (DiagPalu)", 30, LARGEUR, 360), vide(240),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 360 }, children: [new TextRun({ text: "Rapport de projet", italics: true, size: 26 })] }),
    new Paragraph({ spacing: { after: 160 }, children: [new TextRun({ text: "Rédigé par :", bold: true, underline: {}, size: 26 })] }),
    tableMembres, vide(1600),
    bandeau("Année académique 2026-2027", 24, 5000, 100),
  ];
}

// ---------------------------------------------------------------- sommaire
function sommaire() {
  const lignes = [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
    children: [new TextRun({ text: "SOMMAIRE", bold: true, size: 32, color: BLEU })] })];
  for (const t of titres) {
    const page = pages[t.texte] ?? "";
    lignes.push(new Paragraph({
      tabStops: [{ type: TabStopType.RIGHT, position: LARGEUR, leader: "dot" }],
      indent: { left: t.niveau === 1 ? 0 : 400 }, spacing: { after: t.niveau === 1 ? 20 : 0, before: t.niveau === 1 ? 70 : 0, line: 252 },
      children: [new TextRun({ text: t.texte, bold: t.niveau === 1, size: t.niveau === 1 ? 23 : 21 }), new TextRun({ text: `\t${page}`, size: 21 })],
    }));
  }
  return lignes;
}

// ---------------------------------------------------------------- annexe A : règles
function tableRegles() {
  const base = JSON.parse(fs.readFileSync(path.join(RACINE, "app/knowledge/regles.json"), "utf8"));
  const val = (v) => (v === true ? "oui" : v === false ? "non" : String(v));
  const prem = (p) => `${p.fait} ${p.op} ${Array.isArray(p.valeur) ? p.valeur.join(", ") : val(p.valeur)}`;
  const lignes = base.regles.map((r) => {
    let si = (r.si || []).map(prem).join(" ET ");
    if (r.si_un_parmi && r.si_un_parmi.length) si += (si ? " ET " : "") + "(" + r.si_un_parmi.map(prem).join(" OU ") + ")";
    return [r.id, `${r.description}\nSI ${si}`, `${r.alors.fait} = ${val(r.alors.valeur)}`, (r.cf > 0 ? "+" : "") + r.cf.toFixed(2).replace(".", ",")];
  });
  return tableau(["N°", "Règle et prémisses", "Conclusion", "CF"], lignes, [600, 4821, 2800, 850], "Base de règles complète de DiagPalu");
}

// ================================================================ CONTENU
const corps = [];
const ajouter = (...x) => x.flat().forEach((e) => corps.push(e));

// ----- Résumé
ajouter(H1("Résumé"),
  P("Le paludisme reste la première cause de consultation dans les formations sanitaires du Cameroun. Son diagnostic repose sur l'examen clinique et sur la confirmation biologique par test de diagnostic rapide ou par microscopie, une technique qui demande un personnel formé, souvent rare en zone rurale. Ce projet présente **DiagPalu**, un système expert hybride d'aide au diagnostic du paludisme réalisé dans le cadre de l'EC Intelligence Artificielle et Systèmes Experts."),
  P("DiagPalu associe trois composants. Un **système expert à base de règles**, écrit par le groupe, raisonne sur les signes cliniques en chaînage avant et en chaînage arrière, gère l'incertitude par les facteurs de certitude du système MYCIN et explique chacune de ses conclusions. Un **réseau de neurones convolutif** (CNN), entraîné sur 27 558 images de cellules sanguines, reconnaît les cellules parasitées avec une exactitude de 96,2 % sur des images jamais vues. Enfin, une **fusion par règles** transforme le résultat du CNN en faits que le moteur combine avec la clinique pour proposer une orientation parmi quatre (de « paludisme peu probable » à « paludisme grave, urgence »)."),
  P("L'application est livrée sous la forme d'un exécutable Windows qui fonctionne sans installation et hors ligne : un double-clic ouvre l'interface dans le navigateur. Quatre scénarios de démonstration et 98 tests automatiques valident le fonctionnement. DiagPalu reste un outil pédagogique : il oriente, il ne prescrit pas, et ne remplace ni un professionnel de santé ni un examen de laboratoire."),
  P("**Mots-clés :** système expert, chaînage avant, chaînage arrière, facteurs de certitude, réseau de neurones convolutif, paludisme, aide au diagnostic."),
  H2("Abstract"),
  P("Malaria remains the leading cause of medical consultation in Cameroon, and its confirmation often depends on microscopy, which requires scarce trained staff. This project presents DiagPalu, a hybrid expert system for malaria diagnosis support. A rule-based expert system written by the group reasons on clinical signs with forward and backward chaining, handles uncertainty with MYCIN certainty factors and explains every conclusion. A convolutional neural network trained on 27,558 blood cell images detects parasitized cells with 96.2 % accuracy on unseen images. Rule-based fusion turns the network output into facts combined with clinical data to suggest one of four orientations. The application runs offline as a Windows executable that needs no installation. It is an educational decision support tool, not a medical device."),
);

// ----- Introduction
ajouter(H1("Introduction générale"),
  P("Selon l'Organisation mondiale de la santé (OMS), le paludisme touche chaque année plus de deux cents millions de personnes dans le monde, et la région africaine concentre l'essentiel des cas et des décès, en particulier chez les enfants de moins de cinq ans. Le Cameroun fait partie des pays les plus touchés ; le paludisme y est la première cause de consultation et d'hospitalisation."),
  P("Une prise en charge efficace repose sur un diagnostic rapide et fiable. L'OMS recommande de confirmer tout cas suspect par un test parasitologique avant de traiter, et de reconnaître sans délai les signes de gravité qui imposent une référence en urgence. Dans de nombreux centres de santé, ces deux étapes se heurtent au manque de personnel qualifié : la lecture d'un frottis sanguin au microscope demande une formation et une expérience que tous les agents de santé n'ont pas."),
  P("C'est dans ce contexte que s'inscrit notre projet. La problématique est la suivante : **comment assister un agent de santé dans le diagnostic du paludisme en combinant le raisonnement explicable d'un système expert et la capacité d'un réseau de neurones à analyser des images de cellules sanguines ?**"),
  P("Nos objectifs étaient de :"),
  puce("construire une base de connaissances cliniques fondée sur les recommandations de l'OMS ;"),
  puce("écrire notre propre moteur d'inférence (chaînage avant, chaînage arrière, facteurs de certitude, explications) ;"),
  puce("entraîner un CNN capable de distinguer une cellule saine d'une cellule parasitée ;"),
  puce("fusionner les deux sources d'information pour proposer une orientation justifiée ;"),
  puce("livrer une application qui fonctionne sur un autre ordinateur, sans installation et hors ligne."),
  P("Le rapport présente d'abord les notions de base sur le paludisme, les systèmes experts et les réseaux de neurones (partie 1), puis l'analyse et la conception de l'application (partie 2). Les parties 3, 4 et 5 décrivent le système expert, le module de vision et leur fusion. La partie 6 présente la réalisation et les tests, la partie 7 les limites et perspectives, et la partie 8 la répartition du travail au sein du groupe."),
);

// ----- 1. Contexte
ajouter(H1("1. Contexte et notions de base"),
  H2("1.1 Le paludisme"),
  P("Le paludisme est une maladie parasitaire due à un protozoaire du genre *Plasmodium*, transmis à l'homme par la piqûre d'un moustique, l'anophèle femelle. En Afrique subsaharienne, l'espèce *Plasmodium falciparum* est la plus fréquente et la plus dangereuse. Après la piqûre, le parasite se multiplie dans le foie, puis envahit les globules rouges, où il se reproduit avant de les détruire."),
  P("Le signe cardinal est la **fièvre**, définie par l'OMS comme une température axillaire d'au moins 37,5 °C. Elle s'accompagne souvent de frissons, de sueurs, de céphalées, de courbatures, de troubles digestifs et d'une perte d'appétit. Ces signes ne sont pas spécifiques : en zone d'endémie, toute fièvre doit faire suspecter un paludisme, mais seule la confirmation biologique permet de l'affirmer."),
  P("Le **paludisme grave** est une urgence médicale. L'OMS en donne des critères cliniques et biologiques, dont DiagPalu retient les suivants :"),
  ...tableau(["Domaine", "Signes de gravité retenus"], [
    ["Neurologique", "troubles de la conscience ou coma, prostration, convulsions répétées"],
    ["Respiratoire et circulatoire", "détresse respiratoire, état de choc (extrémités froides, pouls faible)"],
    ["Hépatique et rénal", "ictère (jaunisse), urines très foncées ou très peu abondantes"],
    ["Hématologique", "saignements anormaux, pâleur intense (anémie sévère)"],
    ["Digestif", "incapacité de boire ou de manger à cause des vomissements"],
    ["Biologique", "hyperparasitémie (forte proportion de globules rouges parasités)"],
  ], [2600, 6471], "Signes de gravité du paludisme retenus dans DiagPalu (d'après l'OMS)"),
  P("Les enfants de moins de cinq ans et les femmes enceintes sont les plus vulnérables. Le diagnostic biologique repose sur le **test de diagnostic rapide** (TDR), qui détecte des antigènes du parasite, et sur la **microscopie** : le frottis mince et la goutte épaisse, colorés au Giemsa, permettent de voir les parasites dans les globules rouges et d'estimer la parasitémie. C'est cette dernière tâche, longue et exigeante, que notre CNN cherche à assister."),
  H2("1.2 Les systèmes experts"),
  P("Un système expert est un programme qui reproduit le raisonnement d'un expert humain dans un domaine précis. Il se compose de :"),
  puce("une **base de faits**, qui contient ce que l'on sait du cas étudié (ici, le patient) ;"),
  puce("une **base de règles**, qui contient la connaissance de l'expert sous la forme « SI conditions ALORS conclusion » ;"),
  puce("un **moteur d'inférence**, qui applique les règles aux faits pour en déduire de nouveaux faits ;"),
  puce("un **module d'explication**, qui justifie les conclusions ;"),
  puce("une **interface** avec l'utilisateur."),
  P("La force de cette architecture est la séparation entre la connaissance et le raisonnement : on peut enrichir ou corriger les règles sans modifier le moteur. Le moteur peut raisonner en **chaînage avant** (des faits vers les conclusions) ou en **chaînage arrière** (d'une hypothèse vers les faits qui permettraient de la prouver)."),
  P("Le système MYCIN, développé à l'université Stanford dans les années 1970 pour le diagnostic des infections bactériennes, est l'un des premiers systèmes experts médicaux. Il a introduit les **facteurs de certitude**, un moyen simple de raisonner avec des connaissances imprécises, que nous avons repris dans DiagPalu."),
  H2("1.3 Les réseaux de neurones convolutifs"),
  P("Un réseau de neurones convolutif (CNN) est un modèle d'apprentissage profond conçu pour les images. Ses couches de **convolution** appliquent de petits filtres qui détectent des motifs locaux (bords, taches, textures) ; la **normalisation par lots** stabilise l'apprentissage ; la fonction d'activation **ReLU** introduit la non-linéarité ; le **sous-échantillonnage** (max pooling) réduit la taille de l'image tout en conservant l'information utile. Les couches **denses** finales combinent ces caractéristiques pour produire une décision."),
  P("Les filtres ne sont pas programmés à la main : ils sont appris à partir d'exemples étiquetés, en minimisant l'erreur de classification. Pour notre problème, le réseau apprend à reconnaître les formes violettes caractéristiques du parasite coloré à l'intérieur d'une cellule."),
  H2("1.4 Pourquoi une approche hybride"),
  P("Les deux approches ont des qualités complémentaires. Le système expert raisonne sur la clinique et **explique** chacune de ses conclusions, ce qui est indispensable en médecine ; mais il ne sait pas lire une image. Le CNN analyse les images avec une très bonne précision, mais il fonctionne comme une « boîte noire » qui ne justifie pas sa décision."),
  P("DiagPalu les associe sans confondre leurs rôles : le CNN ne décide pas, il **produit des faits** (l'indice de parasitémie et la confiance de l'analyse). Le moteur d'inférence combine ces faits avec les signes cliniques à l'aide de règles explicites. La décision finale reste ainsi entièrement explicable, depuis les réponses de l'utilisateur et les résultats du CNN jusqu'à l'orientation proposée."),
);

// ----- 2. Analyse et conception
ajouter(H1("2. Analyse et conception"),
  H2("2.1 Besoins"),
  P("Les **besoins fonctionnels** sont les suivants :"),
  puce("saisir le profil du patient, la fièvre, les symptômes et les signes de gravité ;"),
  puce("charger des images de cellules sanguines et obtenir leur classification ainsi que l'indice de parasitémie ;"),
  puce("obtenir une orientation (O1 à O4) accompagnée d'un degré de certitude ;"),
  puce("comprendre la décision : réponse à la question « pourquoi ? » et trace des règles déclenchées ;"),
  puce("vérifier une hypothèse en chaînage arrière, le système posant les questions une à une ;"),
  puce("exporter un rapport patient."),
  P("Les **besoins non fonctionnels** découlent de la consigne : l'application doit fonctionner sur la machine de l'enseignant **sans installation compliquée**, **hors ligne**, avec un code original que chaque membre peut expliquer. Pour des raisons éthiques, elle ne donne **aucune posologie** (elle oriente, elle ne prescrit pas) et affiche en permanence un avertissement rappelant qu'il s'agit d'un outil pédagogique."),
  ...tableau(["Code", "Orientation proposée", "Couleur"], [
    ["O1", "Paludisme peu probable : rechercher une autre cause de la fièvre", "vert"],
    ["O2", "Suspicion de paludisme : confirmer par TDR ou microscopie", "jaune"],
    ["O3", "Paludisme simple probable : traitement selon le protocole national, suivi", "orange"],
    ["O4", "Paludisme grave probable : URGENCE, référer immédiatement vers un centre de prise en charge", "rouge"],
  ], [900, 6771, 1400], "Les quatre orientations de DiagPalu"),
  H2("2.2 Architecture générale"),
  P("DiagPalu est une **application web locale**. L'exécutable démarre un petit serveur web sur l'ordinateur lui-même (adresse 127.0.0.1, port 8765), puis ouvre le navigateur sur l'interface. Le serveur n'est pas accessible depuis le réseau. La figure 1 présente l'architecture."),
  ...figure("00_architecture.png", "Architecture de DiagPalu", 400),
  P("Une consultation se déroule ainsi :"),
  (() => { const l = nouvelleListe(); return [
    num("l'utilisateur lance `DiagPalu.exe` : le serveur démarre et le navigateur s'ouvre ;", l),
    num("il remplit l'examen clinique ; les questions affichées sont lues dans la base de règles ;", l),
    num("il charge des images de cellules : le serveur les transmet au module de vision, qui classe chaque cellule ;", l),
    num("le moteur d'inférence raisonne en chaînage avant sur les faits cliniques et ceux du CNN ;", l),
    num("le résultat s'affiche : orientation en couleur, certitude, explication, rapport exportable.", l),
  ]; })(),
  P("Le code est organisé en modules indépendants, ce qui a permis à chaque membre du groupe de travailler sur sa partie :"),
  ...tableau(["Dossier ou fichier", "Rôle"], [
    ["`app/expert/`", "base de faits, chargement des règles, facteurs de certitude, moteur, explications"],
    ["`app/knowledge/regles.json`", "base de connaissances (vocabulaire, orientations, 31 règles)"],
    ["`app/vision/`", "classifieur de cellules (modèle ONNX)"],
    ["`app/serveur.py`, `app/main.py`", "serveur web (API) et lanceur"],
    ["`app/web/`", "interface : HTML, CSS, JavaScript"],
    ["`training/`", "entraînement, évaluation, notebook Kaggle"],
    ["`tests/`", "98 tests automatiques"],
    ["`build/`", "construction de l'exécutable et préparation de la clé USB"],
  ], [3300, 5771], "Organisation du code source"),
  H2("2.3 Choix techniques"),
  ...tableau(["Choix", "Justification"], [
    ["Application web locale (FastAPI et HTML)", "interface moderne et identique sous Windows et Linux ; serveur limité à 127.0.0.1, rien n'est exposé sur le réseau"],
    ["Moteur d'inférence écrit par le groupe", "exigence d'originalité ; chaque mécanisme est maîtrisé et explicable"],
    ["Règles dans un fichier JSON", "connaissance séparée du code, lisible, validée au chargement"],
    ["PyTorch pour l'entraînement, ONNX pour l'application", "onnxruntime pèse environ 35 Mo contre plus de 1 Go pour PyTorch : l'exécutable reste léger"],
    ["Entraînement sur Kaggle", "jeu de données de 708 Mo, impossible à télécharger rapidement avec notre connexion"],
    ["PyInstaller en mode dossier", "exécutable autonome, sans installation de Python ; démarrage plus rapide qu'un fichier unique"],
    ["GitHub Actions", "construction de l'exécutable Windows depuis Linux ; tests et test de démarrage automatiques à chaque modification"],
  ], [3300, 5771], "Choix techniques et justifications"),
);

// ----- 3. Système expert
ajouter(H1("3. Le système expert"),
  H2("3.1 La base de faits"),
  P("Un **fait** est décrit par un nom, une valeur, un facteur de certitude et son origine : saisi par l'utilisateur, fourni par le CNN ou déduit par une règle. La base de faits garde aussi la liste des règles qui ont établi chaque fait, ce qui sert aux explications."),
  P("Le vocabulaire est déclaré dans la section `faits` de `regles.json` : 39 faits, chacun avec son type (booléen, nombre ou texte), la question à poser et un libellé. **24** sont saisis par l'utilisateur, **2** sont fournis par le CNN (`images_analysees` et `parasitemie`) et **13** sont déduits par les règles, par exemple `fievre_confirmee` ou `orientation`. Par sécurité, le serveur refuse qu'un fait déduit soit imposé par l'interface."),
  H2("3.2 La base de règles"),
  P("La base contient **31 règles** réparties en six familles. Chaque règle comporte un identifiant, une description lisible, des prémisses (`si` : toutes doivent être vraies ; `si_un_parmi` : au moins une doit être vraie), une conclusion, un facteur de certitude, une priorité et la source qui la justifie. Voici par exemple la règle R06 :"),
  ...code([
    '{ "id": "R06", "famille": "Suspicion clinique", "priorite": 0,',
    '  "description": "Une fièvre avec frissons en zone d\'endémie évoque fortement un paludisme",',
    '  "si": [ {"fait": "fievre_confirmee", "op": "==", "valeur": true},',
    '          {"fait": "frissons",         "op": "==", "valeur": true},',
    '          {"fait": "zone_endemie",     "op": "==", "valeur": true} ],',
    '  "alors": {"fait": "suspicion_paludisme", "valeur": true}, "cf": 0.6,',
    '  "source": "OMS, Lignes directrices pour le paludisme (tableau clinique du paludisme simple)" }',
  ]),
  P("Au chargement, la base est **validée** : champs obligatoires, opérateurs autorisés, facteurs de certitude compris entre -1 et 1, identifiants uniques, faits déclarés et types compatibles. Une erreur dans le fichier est signalée clairement au lieu de produire un raisonnement faux."),
  ...tableau(["Famille", "Règles", "Rôle"], [
    ["Faits dérivés", "R01 à R05", "fièvre confirmée, absence de fièvre, patient vulnérable, aucun signe de gravité"],
    ["Suspicion clinique", "R06 à R10", "suspicion de paludisme ; R09 et R10 la diminuent (facteurs négatifs : hors zone d'endémie, pas de fièvre)"],
    ["Gravité", "R11 à R17", "signe de gravité, suspicion de paludisme grave"],
    ["Résultats du CNN", "R18 à R22", "analyse négative (moins de 10 %), positive (au moins 10 %), parasitémie élevée (au moins 50 %), paludisme confirmé"],
    ["Fusion et orientation", "R23 à R29", "orientations O1 à O4"],
    ["Vulnérabilité", "R30 et R31", "urgence pour un patient vulnérable, surveillance rapprochée"],
  ], [2300, 1400, 5371], "Les six familles de règles"),
  P("Sur les 31 règles, **23** s'appuient sur des documents de l'OMS (lignes directrices pour le paludisme, critères du paludisme grave) et de la PCIME ; **8** valeurs ou seuils sont des estimations du groupe, indiquées comme telles dans le fichier. La liste complète figure en annexe A."),
  H2("3.3 Les facteurs de certitude"),
  P("Un facteur de certitude (CF) est un nombre compris entre -1 (certainement faux) et +1 (certainement vrai) ; 0 signifie l'ignorance. DiagPalu applique les règles du modèle MYCIN :"),
  ...tableau(["Situation", "Calcul"], [
    ["Prémisses reliées par ET", "CF = minimum des CF des prémisses"],
    ["Prémisses reliées par OU", "CF = maximum des CF des prémisses"],
    ["Conclusion d'une règle", "CF(conclusion) = CF(règle) x CF(prémisses)"],
    ["Deux règles, deux CF positifs", "CF = CF1 + CF2 x (1 - CF1)"],
    ["Deux règles, deux CF négatifs", "CF = CF1 + CF2 x (1 + CF1)"],
    ["Deux règles, signes opposés", "CF = (CF1 + CF2) / (1 - min(|CF1|, |CF2|)) ; +1 et -1 se neutralisent"],
    ["Seuil d'activation", "une prémisse n'est utilisable que si son CF est d'au moins 0,2"],
  ], [3300, 5771], "Calcul des facteurs de certitude"),
  P("Les valeurs des CF traduisent la force de chaque connaissance. Les signes de gravité de l'OMS sont presque certains (0,8 à 0,9) ; les signes non spécifiques sont faibles (0,3) ; certains arguments diminuent la suspicion (hors zone d'endémie : -0,5 ; absence de fièvre : -0,6). La confirmation par les images (R21, 0,8) tient compte du rappel mesuré du CNN (95,4 %) et du caractère approché de l'indice de parasitémie."),
  H2("3.4 Le chaînage avant"),
  P("Le chaînage avant sert au diagnostic : il part des faits connus et déduit tout ce qu'il peut. Chaque cycle comporte quatre étapes :"),
  (() => { const l = nouvelleListe(); return [
    num("**Filtrage** : le moteur construit l'ensemble des règles applicables, dont toutes les prémisses sont vraies avec un CF d'au moins 0,2.", l),
    num("**Résolution des conflits** : il choisit la règle de plus forte priorité, puis la première dans le fichier. Les priorités sont 20 pour les faits dérivés et la lecture du CNN, 10 pour la gravité, 5 pour l'urgence et 0 pour les autres règles : les faits de base sont ainsi établis avant les orientations.", l),
    num("**Déclenchement** : la conclusion est ajoutée à la base de faits, ou son CF est combiné avec la valeur existante.", l),
    num("**Réfraction** : une règle déclenchée ne l'est plus jamais. Le cycle recommence jusqu'à ce qu'aucune règle ne soit applicable.", l),
  ]; })(),
  P("L'orientation retenue est celle qui obtient le plus fort CF. Le code de cette boucle est donné en annexe C."),
  H2("3.5 Le chaînage arrière"),
  P("Le chaînage arrière sert à vérifier une hypothèse, par exemple « le patient a-t-il un paludisme grave ? ». Pour prouver un fait, le moteur cherche les règles qui le concluent, puis tente de prouver leurs prémisses, récursivement. Lorsqu'une prémisse porte sur un fait saisissable encore inconnu, il **pose la question** à l'utilisateur, puis reprend le raisonnement avec la réponse."),
  P("Deux principes guident l'exploration. À l'intérieur d'une règle, le moteur s'arrête dès que le résultat est joué : premier « OU » vrai ou premier « ET » faux. En revanche, il consulte toutes les règles qui concluent le même fait, afin de **cumuler les preuves** comme le faisait MYCIN. Il ne pose jamais de question sans rapport avec l'hypothèse."),
  P("Sur l'hypothèse « paludisme grave suspecté », le moteur interroge les dix signes de gravité (règles R11 à R14), puis la température, et conclut que l'hypothèse est établie avec une certitude de 72 %. Il ne demande ni l'âge, ni les frissons, ni les céphalées, qui ne servent pas à cette preuve. Les écrans correspondants sont présentés dans la partie 6.1."),
  H2("3.6 Le module d'explication"),
  P("Le module d'explication répond à trois besoins :"),
  puce("la **trace** : la liste numérotée des règles déclenchées, avec les prémisses utilisées et l'apport de chaque règle au CF ;"),
  puce("la question **« comment ? »** : pour un fait donné, les règles qui l'ont établi ;"),
  puce("la question **« pourquoi ? »** : l'arbre complet de justification de la conclusion, jusqu'aux faits saisis par l'utilisateur ou fournis par le CNN."),
  P("Le tableau suivant déroule le calcul pour le scénario B : un adulte fébrile à 38,9 °C, avec frissons et céphalées, dont 2 cellules sur 10 sont parasitées. La confiance moyenne du CNN sur ces 10 cellules est de 0,989."),
  ...tableau(["Étape", "Règle déclenchée", "Calcul", "CF"], [
    ["1", "R01 fièvre confirmée", "1,0 x min(1 ; 1)", "1,00"],
    ["2", "R05 aucun signe de gravité", "1,0 x 1", "1,00"],
    ["3", "R19 analyse positive (20 % >= 10 %)", "0,9 x min(1 ; 0,989)", "0,890"],
    ["4", "R06 suspicion (fièvre, frissons, zone d'endémie)", "0,6 x 1", "0,600"],
    ["5", "R07 suspicion (fièvre, zone d'endémie)", "0,6 + 0,4 x (1 - 0,6)", "0,760"],
    ["6", "R08 suspicion (céphalées)", "0,76 + 0,3 x (1 - 0,76)", "0,832"],
    ["7", "R21 paludisme confirmé", "0,8 x 0,890", "0,712"],
    ["8", "R22 confirmation concordante", "0,712 + 0,5 x min(0,890 ; 0,832) x (1 - 0,712)", "0,832"],
    ["9", "R25 paludisme simple : **O3**", "0,9 x min(0,832 ; 1)", "**0,75**"],
  ], [700, 3200, 4271, 900], "Calcul détaillé des facteurs de certitude (scénario B)"),
  P("Les étapes 4 à 6 montrent la combinaison de trois règles qui concluent le même fait : chacune renforce la suspicion sans jamais dépasser 1. L'interface présente le même raisonnement sous la forme de l'arbre « pourquoi ? » et de la trace (partie 6.1)."),
);

// ----- 4. CNN
ajouter(H1("4. Le module de vision (CNN)"),
  H2("4.1 Le jeu de données"),
  P("Nous avons utilisé le jeu de données public *Malaria Cell Images* publié par les National Institutes of Health (NIH) des États-Unis (Rajaraman et al., 2018) et disponible sur Kaggle. Il contient **27 558 images** de cellules isolées, extraites de frottis minces colorés au Giemsa : 13 779 cellules parasitées et 13 779 cellules saines. Les deux classes sont équilibrées."),
  P("Les images ont été réparties de façon stratifiée (même proportion de chaque classe), avec une graine aléatoire fixée à 42 pour rendre l'expérience reproductible :"),
  ...tableau(["Ensemble", "Images", "Part", "Usage"], [
    ["Apprentissage", "22 046", "80 %", "ajuster les poids du réseau"],
    ["Validation", "2 756", "10 %", "choisir le meilleur modèle, régler le taux d'apprentissage"],
    ["Test", "2 756", "10 %", "mesurer les performances finales sur des images jamais vues"],
  ], [2000, 1400, 1100, 4571], "Découpage du jeu de données"),
  H2("4.2 Prétraitement, architecture et entraînement"),
  P("Chaque image est redimensionnée en 64 x 64 pixels en couleurs (rouge, vert, bleu), puis normalisée par la formule (x / 255 - 0,5) / 0,5, qui ramène les valeurs entre -1 et 1. Pendant l'apprentissage, les images sont **augmentées** au hasard (retournements, rotations de 90°, variations de luminosité) pour que le réseau ne dépende pas de l'orientation ni de l'éclairage."),
  ...tableau(["Couche", "Détail", "Taille de sortie"], [
    ["Entrée", "image couleur normalisée", "3 x 64 x 64"],
    ["Bloc 1", "convolution 3x3 (32 filtres), BatchNorm, ReLU, MaxPool", "32 x 32 x 32"],
    ["Bloc 2", "convolution 3x3 (64 filtres), BatchNorm, ReLU, MaxPool", "64 x 16 x 16"],
    ["Bloc 3", "convolution 3x3 (128 filtres), BatchNorm, ReLU, MaxPool", "128 x 8 x 8"],
    ["Bloc 4", "convolution 3x3 (128 filtres), BatchNorm, ReLU, MaxPool", "128 x 4 x 4"],
    ["Classifieur", "aplatissement, dense 128, ReLU, Dropout 0,5", "128"],
    ["Sortie", "dense 2, softmax", "2 (saine, parasitée)"],
  ], [1800, 4971, 2300], "Architecture du CNN (environ 504 000 paramètres)"),
  P("Le réseau a été entraîné avec la perte d'entropie croisée et l'optimiseur Adam (taux d'apprentissage initial 0,001, lots de 128 images). Le taux est divisé par deux lorsque la perte de validation stagne, et un **arrêt anticipé** (patience de 3 époques) évite le surapprentissage ; le modèle conservé est celui qui a la plus faible perte de validation. L'entraînement a duré 15 époques sur Kaggle."),
  ...figure(path.join(RACINE, "training/outputs/courbes_apprentissage.png"), "Courbes d'apprentissage (exactitude et perte par époque)"),
  P("L'exactitude de validation passe de 95,3 % après la première époque à 96,4 % à la fin ; la meilleure perte de validation (0,098) est atteinte à l'époque 14. Les courbes d'apprentissage et de validation restent proches : le modèle ne fait pas de surapprentissage marqué."),
  H2("4.3 Résultats sur le jeu de test"),
  P("Les performances ont été mesurées sur les **2 756 images de test**, que le réseau n'a jamais vues pendant l'entraînement. La classe « positive » est la cellule parasitée."),
  ...tableau(["Métrique", "Valeur", "Signification"], [
    ["Exactitude", "96,2 %", "proportion de cellules correctement classées"],
    ["Précision", "97,1 %", "parmi les cellules déclarées parasitées, proportion qui l'est réellement"],
    ["Rappel (sensibilité)", "95,4 %", "parmi les cellules parasitées, proportion détectée"],
    ["Spécificité", "97,1 %", "parmi les cellules saines, proportion reconnue saine"],
    ["Score F1", "96,2 %", "moyenne harmonique de la précision et du rappel"],
  ], [2400, 1300, 5371], "Performances du CNN sur le jeu de test"),
  ...figure(path.join(RACINE, "training/outputs/matrice_confusion.png"), "Matrice de confusion sur le jeu de test", 380),
  P("Sur 1 378 cellules saines, 1 338 sont bien classées et 40 sont prises à tort pour des cellules parasitées. Sur 1 378 cellules parasitées, 1 314 sont détectées et **64 sont manquées**. En médecine, ces faux négatifs sont plus graves que les faux positifs. C'est l'une des raisons pour lesquelles DiagPalu ne conclut jamais sur les images seules : la clinique, en particulier les signes de gravité, reste prioritaire. Ces résultats sont du même ordre que ceux publiés sur ce jeu de données."),
  H2("4.4 Export et intégration dans l'application"),
  P("Le modèle entraîné est exporté au format ONNX, un format standard d'échange de réseaux de neurones, avec la fonction softmax intégrée : il reçoit un lot d'images (entrée `image`) et renvoie directement les probabilités des deux classes (sortie `probabilites`). Nous avons vérifié que les sorties du modèle ONNX et du modèle PyTorch d'origine sont identiques, l'écart maximal entre leurs probabilités étant de l'ordre de 0,000005."),
  P("Un petit fichier de description (`malaria_cnn.json`) accompagne le modèle : il indique la taille des images, la normalisation et l'ordre des classes. L'application le relit pour appliquer exactement le même prétraitement qu'à l'entraînement. Le modèle ne pèse que 2 Mo et l'application n'a besoin que de la bibliothèque onnxruntime."),
);

// ----- 5. Fusion
ajouter(H1("5. La fusion et les orientations"),
  P("Pour un lot de N images de cellules, le module de vision calcule deux grandeurs :"),
  puce("l'**indice de parasitémie** = 100 x (nombre de cellules parasitées) / N ;"),
  puce("la **confiance moyenne** = moyenne, sur les N cellules, de la probabilité de la classe prédite."),
  P("Ces résultats deviennent deux faits de la base : `images_analysees = oui` avec un CF de 1, et `parasitemie` égale à l'indice, avec un CF égal à la confiance moyenne. Une analyse dont le CNN est peu sûr apporte donc moins de certitude au raisonnement. Le CNN n'impose aucune décision : il apporte des faits, que les règles interprètent."),
  ...figure("04_frottis.png", "Analyse des images du scénario C : 6 cellules parasitées sur 10, indice de 60 %"),
  P("Les règles R18 à R22 interprètent ces faits : l'analyse est négative en dessous de 10 %, positive à partir de 10 %, et la parasitémie est jugée élevée à partir de 50 %. Les règles R23 à R31 fusionnent ensuite ces conclusions avec la clinique. Trois principes guident cette fusion :"),
  puce("**la gravité clinique prime** : un signe de gravité conduit à l'orientation O4 même si les images sont négatives (R24) ;"),
  puce("**la concordance renforce** : une analyse positive associée à une suspicion clinique augmente la certitude du diagnostic (R22) ;"),
  puce("**l'absence d'images n'empêche pas de conclure** : sur la clinique seule, le système propose O2 (confirmer par TDR ou microscopie)."),
  P("Il faut souligner une limite. Le jeu de données contient des cellules **déjà isolées**, et non des photographies de frottis entiers. L'indice de parasitémie calculé sur une dizaine de cellules est donc une **approximation pédagogique** de la parasitémie réelle, qui se mesure sur des centaines de globules rouges. C'est pourquoi nous avons fixé le seuil de parasitémie élevée à 50 %, alors que l'OMS parle d'hyperparasitémie au-delà de 10 % de globules rouges parasités sur un frottis réel."),
);

// ----- 6. Réalisation et tests
ajouter(H1("6. Réalisation et tests"),
  H2("6.1 L'interface"),
  P("L'interface s'ouvre dans le navigateur et guide l'utilisateur en trois étapes numérotées, rappelées en haut de l'écran : examen clinique, images de cellules, résultat. Nous avons choisi un style sobre et institutionnel, proche des logiciels hospitaliers : bandeau bleu nuit, surfaces blanches, angles peu arrondis, couleurs franches réservées aux informations importantes (gravité, orientation). Un agent de santé doit s'y retrouver sans formation. L'accueil présente les trois composants de DiagPalu et leurs chiffres clés, et indique si le moteur et le modèle sont prêts. Un bandeau rappelle en permanence que l'outil est pédagogique et ne fournit aucune posologie. Le bouton « Quitter » arrête l'application."),
  ...figure("01_accueil.png", "Écran d'accueil de DiagPalu", 520),
  P("Le formulaire clinique est généré automatiquement à partir des questions de la base de règles : ajouter une question ne demande pas de modifier l'interface. Chaque question est une case à cocher, avec la mention « oui » ou « non » rappelée en bout de ligne. Les signes de gravité sont regroupés dans une section marquée d'un filet rouge ; ils valent « non » par défaut et l'utilisateur active ceux qu'il observe. À l'étape suivante, les images de cellules sont choisies sur l'ordinateur ou simplement glissées-déposées ; chaque cellule s'affiche avec sa classe et la confiance du réseau (figure 4)."),
  ...figure("03_gravite.png", "Section des signes de gravité (scénario C : convulsions répétées)", 480),
  ...figure("05_resultat_C.png", "Résultat du scénario C : orientation O4, certitude de 99 %", 520),
  P("Le résultat présente l'orientation en couleur, la certitude sous forme de barre, la synthèse de l'analyse d'images et la liste des règles déclenchées. Trois sections dépliables détaillent le raisonnement : « Pourquoi cette conclusion ? », la trace complète et l'origine de chaque fait. Le bouton « Exporter le rapport » produit un fichier texte reprenant l'ensemble."),
  ...figure("06_pourquoi_B.png", "Explication « pourquoi ? » du scénario B", 480),
  ...figure("07_trace_B.png", "Trace des règles déclenchées pour le scénario B", 480),
  P("Le mode **chaînage arrière** est accessible depuis l'accueil. L'utilisateur choisit une hypothèse ; le moteur pose alors les questions nécessaires, une à la fois, et affiche l'historique des réponses, puis la conclusion avec son explication."),
  ...figure("09_arriere_question.png", "Chaînage arrière : question en cours et historique des réponses", 480),
  ...figure("10_arriere_conclusion.png", "Chaînage arrière : hypothèse établie avec une certitude de 72 %", 480),
  H2("6.2 Les tests automatiques"),
  P("Le projet comprend **98 tests automatiques** (bibliothèque pytest), exécutés à chaque modification du code sur GitHub Actions. Ils vérifient chaque composant séparément, puis l'application de bout en bout :"),
  ...tableau(["Fichier de tests", "Ce qui est vérifié"], [
    ["`test_certitude.py`", "formules MYCIN : conjonction, disjonction, combinaisons, bornes"],
    ["`test_regles.py`", "chargement et validation de la base, détection des erreurs"],
    ["`test_moteur.py`", "filtrage, priorités, réfraction, chaînage arrière, explications"],
    ["`test_scenarios.py`", "scénarios cliniques, cohérence de la documentation des règles"],
    ["`test_vision.py`", "prétraitement et prédictions du modèle ONNX sur les images de démonstration"],
    ["`test_api.py`", "routes du serveur, refus des données invalides, scénarios A à D de bout en bout"],
    ["`test_squelette.py`", "structure du projet et chemins des ressources"],
    ["`test_lanceur.py`", "choix du port, réutilisation immédiate après un arrêt, arrêt automatique"],
  ], [2800, 6271], "Les tests automatiques"),
  H2("6.3 Les scénarios de démonstration"),
  P("Quatre scénarios, fournis avec l'application, couvrent les quatre orientations. Les certitudes indiquées sont celles affichées par l'application, avec la confiance réelle du CNN (99,3 %, 98,9 % et 99,1 % pour A, B et C)."),
  ...tableau(["Scénario", "Saisie clinique", "Images", "Résultat"], [
    ["A : patient sain", "adulte, 36,8 °C, aucun symptôme", "10 saines (0 %)", "**O1**, 63 %"],
    ["B : paludisme simple", "adulte, 38,9 °C, frissons, céphalées", "2 parasitées sur 10 (20 %)", "**O3**, 75 %"],
    ["C : paludisme grave", "enfant de 3 ans, 39,2 °C, convulsions répétées", "6 parasitées sur 10 (60 %)", "**O4**, 99 %"],
    ["D : clinique seule", "adulte, 38,5 °C, frissons", "aucune", "**O2**, 73 %"],
  ], [2000, 3271, 2300, 1500], "Résultats des quatre scénarios"),
  ...figure("08a_carte_A.png", "Résultat du scénario A", 430),
  ...figure("08b_carte_B.png", "Résultat du scénario B", 430),
  ...figure("08d_carte_D.png", "Résultat du scénario D", 430),
  P("Par souci d'honnêteté, précisons que les images des scénarios ont été choisies parmi celles que le CNN classe correctement, afin que la démonstration soit reproductible. Sur 200 images tirées au hasard du jeu de test et fournies dans le dossier de données, 189 sont correctement classées (94,5 %)."),
  H2("6.4 Construction de l'exécutable et livraison"),
  P("L'application est empaquetée avec PyInstaller en un dossier `DiagPalu` contenant `DiagPalu.exe` et ses dépendances (dossier `_internal`). L'exécutable embarque l'interpréteur Python, la base de règles, le modèle ONNX et l'interface ; il ne contient aucune bibliothèque d'entraînement, ce qui est vérifié automatiquement. Il pèse 115 Mo sous Windows (48 Mo compressé)."),
  P("Le développement s'est fait sous Linux. L'exécutable Windows est construit par **GitHub Actions** sur une machine Windows, à chaque modification du code. Le processus enchaîne : exécution des tests, construction pour Windows et pour Linux, puis **test de démarrage** de l'exécutable (le serveur répond, les 31 règles et le modèle sont chargés, une image est classée, l'arrêt est propre). Une version Linux est livrée en complément."),
  P("Pour la démonstration, plusieurs précautions ont été prises : l'adresse http://127.0.0.1:8765 est indiquée dans le fichier LISEZ-MOI au cas où le navigateur ne s'ouvrirait pas seul ; l'application s'arrête d'elle-même trois minutes après la fermeture de la page, ou dix minutes après son lancement si aucune page ne s'est ouverte ; un journal d'erreurs est écrit dans le dossier temporaire de Windows. L'exécutable a été testé sur un autre ordinateur, sous Windows 10, sans Python installé."),
);

// ----- 7. Limites
ajouter(H1("7. Limites et perspectives"),
  H2("7.1 Limites"),
  puce("**Pas de validation clinique** : DiagPalu est un outil pédagogique ; ses facteurs de certitude sont des estimations du groupe, qui n'ont pas été validées par des médecins."),
  puce("**Cellules déjà isolées** : l'application n'analyse pas une photographie de frottis entier ; l'indice de parasitémie n'est qu'une approximation."),
  puce("**Pas de distinction des espèces** : le CNN ne reconnaît ni l'espèce de *Plasmodium* ni le stade du parasite."),
  puce("**Données d'origine étrangère** : les images proviennent d'un hôpital du Bangladesh ; la coloration des laboratoires camerounais peut être différente et dégrader les performances."),
  puce("**Exécutable non signé** : Windows affiche un avertissement (SmartScreen) au premier lancement."),
  H2("7.2 Perspectives"),
  puce("détecter et découper automatiquement les globules rouges sur une photographie de frottis entier, pour mesurer une vraie parasitémie ;"),
  puce("faire valider les règles et les facteurs de certitude par des médecins et par le Programme National de Lutte contre le Paludisme ;"),
  puce("réentraîner et évaluer le modèle sur des images de laboratoires camerounais ;"),
  puce("proposer une version mobile hors ligne pour les centres de santé ;"),
  puce("conserver un historique des consultations et produire des statistiques épidémiologiques."),
);

// ----- 8. Répartition
ajouter(H1("8. Répartition des tâches"),
  P("Chaque membre du groupe a eu la responsabilité d'un module, tout en participant aux tâches transversales. Chacun présente son module dans la vidéo jointe au rapport."),
  ...tableau(["Membre", "Module principal", "Autres contributions"], [
    ["**SONHAFOUO MANFOUO Jeannia**\n24G01808", "Système expert : base de faits, base de règles, moteur d'inférence (chaînage avant et arrière), facteurs de certitude, module d'explication", "rédaction des 31 règles cliniques et recherche des sources OMS ; tests du moteur et des règles"],
    ["**TCHAMBA TCHAKOUNTE Edwin**\n24G01867", "Module de vision : préparation des données, entraînement du CNN sur Kaggle, évaluation, export ONNX, classifieur intégré", "règles de fusion entre CNN et clinique (avec Jeannia) ; dépôt GitHub, intégration continue et construction des exécutables ; coordination du groupe"],
    ["**KAMENI PADJI Darcel Andrea**\n24G01764", "Interface et application : serveur local (API), interface web, mode chaînage arrière, rapport patient", "scénarios de démonstration et tests de l'API ; fichier LISEZ-MOI ; préparation et test de la clé USB"],
  ], [2700, 3400, 2971], "Répartition des tâches au sein du groupe"),
  P("Les tâches communes ont été la validation des orientations O1 à O4, la rédaction de l'introduction, des limites et de la conclusion avec une relecture croisée du rapport, et l'enregistrement de la vidéo, dans laquelle chacun présente son module. Les points de jonction entre les modules (le passage des résultats du CNN au moteur, l'appel du moteur par le serveur, le traitement des images envoyées par l'interface) ont été conçus et testés à deux."),
);

// ----- Conclusion
ajouter(H1("Conclusion générale"),
  P("Ce projet nous a permis de réaliser un système expert complet d'aide au diagnostic du paludisme et de le coupler à un réseau de neurones. Le moteur d'inférence, écrit entièrement par le groupe, met en œuvre le chaînage avant et le chaînage arrière, gère l'incertitude par les facteurs de certitude de MYCIN et justifie chacune de ses conclusions. La base de 31 règles s'appuie sur les recommandations de l'OMS. Le CNN atteint une exactitude de 96,2 % sur des images jamais vues, et la fusion par règles conserve le caractère explicable de la décision finale."),
  P("Au-delà de la technique, ce travail nous a montré l'intérêt de combiner les deux grandes familles de l'intelligence artificielle : l'approche symbolique, qui raisonne et explique, et l'approche connexionniste, qui apprend à partir de données. Il nous a aussi appris à livrer un logiciel réellement utilisable : un exécutable qui fonctionne sans installation ni connexion, testé automatiquement à chaque modification."),
  P("DiagPalu reste un prototype pédagogique. Sa validation par des professionnels de santé, l'analyse de frottis entiers et l'utilisation de données locales seraient les prochaines étapes pour en faire un véritable outil d'aide au diagnostic dans les centres de santé du Cameroun."),
);

// ----- Annexes
ajouter(H1("Annexe A : Base de règles complète"),
  P("Les prémisses utilisent les noms des faits de `regles.json`. « ET » relie des conditions qui doivent toutes être vraies ; « OU » des conditions dont au moins une doit être vraie. La source de chaque règle figure dans le fichier `regles.json` et dans `docs/BASE_DE_REGLES.md`."),
  ...tableRegles(),
);
ajouter(H1("Annexe B : Manuel d'utilisation"),
  H2("Lancement sous Windows"),
  (() => { const l = nouvelleListe(); return [
    num("Copier le dossier `3_Programme_et_Donnees/Executable_Windows/DiagPalu` sur l'ordinateur.", l),
    num("Double-cliquer sur `DiagPalu.exe` (le dossier `_internal` doit rester à côté).", l),
    num("Si Windows affiche « Windows a protégé votre ordinateur », cliquer sur « Informations complémentaires », puis sur « Exécuter quand même ».", l),
    num("L'application s'ouvre dans le navigateur. Sinon, saisir l'adresse http://127.0.0.1:8765.", l),
    num("Pour fermer, cliquer sur « Quitter DiagPalu ».", l),
  ]; })(),
  H2("Déroulement d'une consultation"),
  (() => { const l = nouvelleListe(); return [
    num("Cliquer sur « Nouveau patient ».", l),
    num("Renseigner l'âge, le sexe, la fièvre, les symptômes et les éventuels signes de gravité, puis cliquer sur « Suivant ».", l),
    num("Choisir ou glisser-déposer des images de cellules (dossier `Donnees_test`), ou cliquer sur « Passer (sans images) ».", l),
    num("Cliquer sur « Voir le résultat », consulter l'explication et, si besoin, exporter le rapport.", l),
  ]; })(),
  P("Les valeurs à saisir pour les quatre scénarios de démonstration sont rappelées dans le fichier `LISEZ-MOI.txt` à la racine de la clé USB."),
);
ajouter(H1("Annexe C : Extraits de code commentés"),
  H2("Combinaison des facteurs de certitude (app/expert/certitude.py)"),
  ...code(fs.readFileSync(path.join(RACINE, "app/expert/certitude.py"), "utf8").split("\n").slice(36, 52)),
  H2("Boucle du chaînage avant (app/expert/moteur.py)"),
  ...code(fs.readFileSync(path.join(RACINE, "app/expert/moteur.py"), "utf8").split("\n").slice(134, 159)),
);

// ----- Sources
ajouter(H1("Sources"),
  ...[
    "Organisation mondiale de la santé, *Lignes directrices de l'OMS sur le paludisme*, Genève, dernière version en ligne.",
    "World Health Organization, « Severe malaria », *Tropical Medicine and International Health*, vol. 19, suppl. 1, 2014.",
    "Organisation mondiale de la santé, *Rapport sur le paludisme dans le monde*, Genève, dernière édition.",
    "OMS et UNICEF, *Prise en charge intégrée des maladies de l'enfant (PCIME)*.",
    "Programme National de Lutte contre le Paludisme (PNLP), Ministère de la Santé publique du Cameroun, directives nationales de prise en charge du paludisme.",
    "S. Rajaraman et al., « Pre-trained convolutional neural networks as feature extractors toward improved malaria parasite detection in thin blood smear images », *PeerJ*, 6:e4568, 2018.",
    "E. H. Shortliffe et B. G. Buchanan, « A model of inexact reasoning in medicine », *Mathematical Biosciences*, vol. 23, 1975.",
    "S. Russell et P. Norvig, *Intelligence artificielle : une approche moderne*, Pearson.",
    "Documentations officielles de FastAPI, PyTorch, ONNX Runtime et PyInstaller.",
  ].map((s, i) => P(`[${i + 1}] ${s.replace(/\*/g, "")}`)),
);

// ================================================================ DOCUMENT
const pied = new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [
  new TextRun({ text: "Page ", size: 18 }), new TextRun({ children: [PageNumber.CURRENT], size: 18 }),
  new TextRun({ text: " sur ", size: 18 }), new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 18 })] })] });
const marges = { top: 1417, bottom: 1417, left: 1417, right: 1417 };
const bordurePage = { style: BorderStyle.DOUBLE, size: 18, color: BLEU, space: 24 };

const doc = new Document({
  creator: "Groupe 8", lastModifiedBy: "Groupe 8", title: "DiagPalu : système expert d'aide au diagnostic du paludisme",
  styles: {
    default: { document: { run: { font: POLICE, size: 24 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: POLICE, size: 28, bold: true, color: BLEU }, paragraph: { spacing: { before: 240, after: 200 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: POLICE, size: 26, bold: true, color: BLEU }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: POLICE, size: 24, bold: true, color: BLEU }, paragraph: { spacing: { before: 160, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: "puces", levels: [{ level: 0, format: LevelFormat.BULLET, text: "▪", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 567, hanging: 284 } } } },
      { level: 1, format: LevelFormat.BULLET, text: "◦", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1134, hanging: 284 } } } }] },
    { reference: "numeros", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 567, hanging: 340 } } } }] },
  ] },
  sections: [
    { properties: { page: { margin: marges, borders: { pageBorderTop: bordurePage, pageBorderBottom: bordurePage, pageBorderLeft: bordurePage, pageBorderRight: bordurePage,
        pageBorders: { display: PageBorderDisplay.ALL_PAGES, offsetFrom: PageBorderOffsetFrom.PAGE, zOrder: PageBorderZOrder.FRONT } } } },
      children: couverture() },
    { properties: { page: { margin: marges } }, footers: { default: pied }, children: [...sommaire(), ...corps] },
  ],
});
// Le sommaire dépend de la liste des titres : on le construit après le corps (titres déjà collectés).
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(SORTIE, b); fs.writeFileSync(SORTIE + ".titres.json", JSON.stringify(titres.map((t) => t.texte))); console.log("ok", SORTIE); });
