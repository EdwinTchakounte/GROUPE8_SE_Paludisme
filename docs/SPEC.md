# Spécification fonctionnelle : DiagPalu

## 1. Objectif

Aider un agent de santé à orienter la prise en charge d'un patient suspect de paludisme
en combinant les signes cliniques et l'analyse d'images de cellules sanguines.

Sorties possibles (orientations) :

| Code | Orientation |
|---|---|
| O1 | Paludisme peu probable : rechercher une autre cause de la fièvre |
| O2 | Suspicion de paludisme : confirmer par TDR ou microscopie |
| O3 | Paludisme simple probable : traitement selon le protocole national, suivi |
| O4 | Paludisme grave probable : URGENCE, référer immédiatement vers un centre de prise en charge |

Chaque résultat affiche : l'orientation, un facteur de certitude (0 à 100 %), les règles déclenchées
et un avertissement « outil pédagogique d'aide à la décision ».

## 2. Entrées

### 2.1 Profil du patient
- Âge (années), sexe
- Femme enceinte (oui / non)
- Zone d'endémie ou séjour récent en zone d'endémie (oui / non)

### 2.2 Symptômes (oui / non)
- Fièvre ou antécédent de fièvre (48 dernières heures), température mesurée (°C)
- Frissons, sueurs
- Céphalées
- Courbatures, fatigue
- Nausées, vomissements
- Diarrhée
- Perte d'appétit

### 2.3 Signes de gravité (critères inspirés des recommandations OMS, à vérifier et sourcer dans le rapport)
- Troubles de la conscience ou coma
- Prostration (incapacité à s'asseoir, se tenir debout ou marcher sans aide)
- Convulsions répétées
- Détresse respiratoire
- Ictère (jaunisse)
- Urines foncées ou très peu d'urines
- Saignements anormaux
- Pâleur intense (anémie sévère)
- Vomissements incoercibles (impossibilité de boire ou de manger)
- État de choc (extrémités froides, pouls faible)

### 2.4 Images de frottis
- Une ou plusieurs images de **cellules isolées** (format du dataset NIH).
- Le CNN donne pour chaque cellule : `parasitée` / `saine` + probabilité.
- **Indice de parasitémie** = proportion de cellules classées parasitées parmi les cellules analysées.
  Le rapport doit préciser que c'est une approximation pédagogique (le dataset contient des cellules
  déjà segmentées, pas des frottis entiers).
- L'étape image est **facultative** : le système doit pouvoir conclure avec la clinique seule
  (certitude plus faible), et l'expliquer.

## 3. Base de connaissances

### 3.1 Format d'une règle (`app/knowledge/regles.json`)

```json
{
  "id": "R03",
  "description": "Une fièvre avec frissons en zone d'endémie évoque un paludisme",
  "si": [
    {"fait": "fievre", "op": "==", "valeur": true},
    {"fait": "frissons", "op": "==", "valeur": true},
    {"fait": "zone_endemie", "op": "==", "valeur": true}
  ],
  "alors": {"fait": "suspicion_paludisme", "valeur": true},
  "cf": 0.6,
  "source": "OMS, Lignes directrices pour le traitement du paludisme"
}
```

Opérateurs à supporter : `==`, `!=`, `>`, `>=`, `<`, `<=`, `in`.

Le fichier contient deux sections : `faits` (vocabulaire : chaque fait avec sa `question` et son `type`
parmi `booleen`, `nombre`, `texte`) et `regles`. Champ facultatif `priorite` (entier, défaut 0) :
les règles de plus forte priorité sont déclenchées en premier (ex. règles de gravité).
Une prémisse n'est satisfaite que si son fait a un CF >= 0,2 (seuil MYCIN).
Une règle peut aussi avoir `"si_un_parmi"` (disjonction) en plus de `"si"` (conjonction).

### 3.2 Familles de règles (environ 20 à 30 règles au total)
1. **Faits dérivés** : `fievre_confirmee` (température >= 37,5 °C ou fièvre déclarée),
   `patient_vulnerable` (âge < 5 ans ou grossesse).
2. **Suspicion clinique** : combinaisons de symptômes, avec CF différents.
3. **Gravité** : un seul signe de gravité suffit pour conclure `paludisme_grave_suspect`.
4. **Résultats du CNN** : selon l'indice de parasitémie (ex. 0 %, faible, élevé > 10 %).
5. **Fusion et orientation** : conclusions O1 à O4.
6. **Vulnérabilité** : renforcement de l'orientation pour enfants de moins de 5 ans et femmes enceintes.

Les valeurs de CF sont des estimations du groupe, à justifier dans le rapport.

### 3.3 Facteurs de certitude (modèle MYCIN)
- CF d'une conclusion par une règle = CF(règle) x min(CF des prémisses)
- Combinaison de deux CF positifs pour la même conclusion : `CF = CF1 + CF2 x (1 - CF1)`
- Combinaison d'un positif et d'un négatif : `CF = (CF1 + CF2) / (1 - min(|CF1|, |CF2|))`
- Deux négatifs : `CF = CF1 + CF2 x (1 + CF1)`
- La sortie du CNN entre comme un fait avec un CF égal à sa probabilité (ramenée sur l'échelle choisie).

## 4. Moteur d'inférence

- **Chaînage avant** (mode par défaut) : saturation de la base de faits jusqu'à ce qu'aucune règle
  nouvelle ne se déclenche. Résolution des conflits : priorité aux règles de gravité, puis ordre des règles.
- **Chaînage arrière** (mode démonstration) : vérifier une hypothèse donnée (ex. « paludisme grave ? »)
  en remontant les règles, et poser à l'utilisateur les questions manquantes.
- **Trace** : liste ordonnée des règles déclenchées avec les faits utilisés et le CF obtenu.
- **Explication** :
  - « Pourquoi cette conclusion ? » : chaîne des règles qui y mènent.
  - « Comment ce fait a-t-il été établi ? » : règle ou saisie utilisateur à l'origine du fait.

## 5. Module CNN

- Entrée : image RGB redimensionnée en 64x64 (ou 96x96), normalisée.
- Architecture : petit CNN (3 ou 4 blocs Conv-BN-ReLU-MaxPool, puis Dense + Dropout) ou MobileNetV2 réduit.
- Découpage du dataset : 80 % entraînement, 10 % validation, 10 % test, stratifié et avec une graine fixe.
- Métriques à produire : accuracy, précision, **rappel** (sensibilité, prioritaire en médical),
  F1, matrice de confusion, courbes d'apprentissage. Objectif : accuracy >= 95 % sur le test.
- Export : `malaria_cnn.onnx` + vérification que les sorties ONNX correspondent au modèle d'origine.

## 6. Interface

Application web locale : le lanceur démarre un serveur FastAPI sur 127.0.0.1 et ouvre le navigateur.
Interface en HTML/CSS/JS natif, fonctionnant hors ligne. Un bouton « Quitter » arrête le serveur.

1. **Accueil** : titre, avertissement, bouton « Nouveau patient », bouton « Mode chaînage arrière ».
2. **Écran clinique** : formulaire profil, symptômes, signes de gravité.
3. **Écran frottis** : charger des images (fichiers ou dossier), afficher les miniatures avec
   le label et la probabilité, l'indice de parasitémie ; bouton « Passer » si pas d'images.
4. **Écran résultat** : orientation en couleur (vert, jaune, orange, rouge), CF, explication déroulable,
   bouton « Exporter le rapport patient (.txt) ».

## 7. Scénarios de test (démo et vidéo)

| Scénario | Clinique | Images | Orientation attendue |
|---|---|---|---|
| A : Sain | pas de fièvre, aucun symptôme | 10 cellules saines | O1 |
| B : Simple | fièvre 38,9 °C, frissons, céphalées, zone d'endémie | 8 saines + 2 parasitées | O3 |
| C : Grave | enfant de 3 ans, fièvre, convulsions répétées | 6 parasitées + 4 saines | O4 |
| D : Clinique seule | fièvre, frissons, zone d'endémie, pas d'images | aucune | O2 |

Ces scénarios doivent exister sous forme de tests pytest **et** de jeux d'images dans `data/demo/`.
