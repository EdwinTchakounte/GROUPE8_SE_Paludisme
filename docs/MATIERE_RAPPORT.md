# Matière pour le rapport DiagPalu

Ce document rassemble le fond technique du rapport, avec les chiffres réels du projet.
Il sert de base à la rédaction du rapport Word (mise en forme : `docs/rapport/GABARIT_RAPPORT.md`).
Tous les chiffres ci-dessous proviennent de `training/outputs/` et des tests automatiques.

## Plan retenu

1. Contexte et notions de base
2. Analyse et conception
3. Le système expert
4. Le module de vision (CNN)
5. La fusion et les orientations
6. Réalisation et tests
7. Limites et perspectives
8. Répartition des tâches

Pages d'ouverture : couverture, sommaire, liste des figures et tableaux, résumé.
Puis introduction générale, conclusion générale, annexes (A : les 31 règles, B : manuel d'utilisation,
C : extraits de code), sources.

---

## Répartition des tâches

Chaque membre est responsable d'un module et le présente dans la vidéo et à l'oral.
Les tâches transversales sont réparties pour que chacun touche aux trois volets (code, rapport, livraison).

| Membre | Module principal | Tâches associées | Sections du rapport |
|---|---|---|---|
| **SONHAFOUO MANFOUO Jeannia** (24G01808) | **Système expert** : base de faits, base de règles, moteur d'inférence (chaînage avant et arrière), facteurs de certitude, module d'explication | Rédaction des 31 règles cliniques et recherche des sources OMS ; tests unitaires du moteur et des règles | 1.1, 1.2, 3, annexe A |
| **TCHAMBA TCHAKOUNTE Edwin** (24G01867) | **Module de vision** : préparation du jeu de données, entraînement du CNN sur Kaggle, évaluation, export ONNX, classifieur intégré à l'application | Règles de fusion CNN et clinique (avec Jeannia) ; dépôt GitHub, intégration continue et construction des exécutables ; coordination du groupe | 1.3, 1.4, 2.3, 4, 5, annexe C |
| **KAMENI PADJI Darcel Andrea** (24G01764) | **Interface et application** : serveur local FastAPI (API), interface web (formulaire, analyse d'images, résultat, mode chaînage arrière), rapport patient exporté | Scénarios de démonstration A à D et tests de l'API ; LISEZ-MOI et manuel d'utilisation ; préparation et test de la clé USB | 2.1, 2.2, 6, annexe B |

Tâches communes : introduction, limites et perspectives, conclusion (relecture croisée),
vidéo (chaque membre présente son module), validation des orientations O1 à O4 (les trois).

Points d'articulation à savoir expliquer ensemble :
- Jeannia et Edwin : comment le résultat du CNN devient des faits pour le moteur (section 5).
- Jeannia et Darcel : comment le serveur appelle le moteur et renvoie l'explication à l'interface.
- Edwin et Darcel : comment les images envoyées par l'interface sont classées par le modèle ONNX.

---

## 1. Contexte et notions de base

### 1.1 Le paludisme
- Maladie parasitaire due à *Plasmodium* (surtout *P. falciparum* en Afrique), transmise par la piqûre
  de l'anophèle femelle.
- Signe cardinal : la fièvre (température axillaire d'au moins 37,5 °C), souvent avec frissons, sueurs,
  céphalées, courbatures, troubles digestifs.
- Paludisme grave (OMS) : troubles de la conscience, prostration, convulsions répétées, détresse respiratoire,
  ictère, urines foncées, saignements anormaux, anémie sévère, vomissements incoercibles, état de choc,
  hyperparasitémie. C'est une urgence.
- Groupes vulnérables : enfants de moins de 5 ans, femmes enceintes.
- Diagnostic : confirmation parasitologique avant traitement (stratégie OMS « Tester, Traiter, Suivre ») par
  TDR ou microscopie (frottis mince, goutte épaisse). La microscopie demande un personnel formé, souvent
  rare dans les zones rurales : c'est la motivation d'une aide automatisée.
- Chiffres du Cameroun à citer depuis le dernier *Rapport sur le paludisme dans le monde* (OMS) et le PNLP.

### 1.2 Les systèmes experts
- Composants : base de faits (ce que l'on sait du patient), base de règles (connaissance de l'expert,
  sous forme SI ... ALORS ...), moteur d'inférence (raisonne), module d'explication, interface.
- Séparation connaissance / raisonnement : les règles sont dans un fichier JSON, le moteur ne contient
  aucune règle médicale. On peut modifier la connaissance sans toucher au code.
- MYCIN (Shortliffe et Buchanan, années 1970) : premier système expert médical, introduit les
  facteurs de certitude, repris dans DiagPalu.

### 1.3 Les réseaux de neurones convolutifs
- Couches de convolution qui apprennent des filtres (bords, textures, formes), normalisation, activation ReLU,
  sous-échantillonnage (max pooling), puis couches denses de classification.
- Adaptés aux images : ici, reconnaître la présence du parasite dans une cellule colorée.

### 1.4 Pourquoi une approche hybride
- Le système expert raisonne sur la clinique et **explique** sa décision, mais ne sait pas lire une image.
- Le CNN lit les images avec une bonne précision, mais c'est une « boîte noire ».
- DiagPalu les combine : le CNN produit des **faits** (parasitémie, confiance), le moteur les fusionne avec
  la clinique par des règles explicites. La décision finale reste explicable de bout en bout.

---

## 2. Analyse et conception

### 2.1 Besoins
Fonctionnels :
- saisir le profil du patient, la fièvre, les symptômes et les signes de gravité ;
- charger des images de cellules et obtenir leur classification et l'indice de parasitémie ;
- obtenir une orientation (O1 à O4) avec un degré de certitude ;
- comprendre la décision : « pourquoi ? », trace des règles déclenchées ;
- vérifier une hypothèse en chaînage arrière (questions posées une à une) ;
- exporter un rapport patient.

Non fonctionnels (issus de la consigne) :
- fonctionner sur la machine de l'enseignant **sans installation** (double-clic sur un exécutable) ;
- fonctionner **hors ligne** ;
- code original et explicable ; aucune posologie (orientation, pas prescription) ;
- avertissement visible : outil pédagogique, ne remplace pas un professionnel de santé.

### 2.2 Architecture générale

```mermaid
flowchart LR
    U[Utilisateur] --> N[Navigateur<br/>HTML, CSS, JavaScript]
    N -- requêtes /api --> S[Serveur local FastAPI<br/>127.0.0.1:8765]
    subgraph DiagPalu.exe
        S --> V[Module vision<br/>onnxruntime]
        V --> M1[(malaria_cnn.onnx)]
        V -- parasitémie, confiance --> F[Base de faits]
        S -- réponses cliniques --> F
        F --> E[Moteur d'inférence<br/>chaînage avant / arrière]
        R[(regles.json<br/>31 règles)] --> E
        E --> X[Module d'explication]
    end
    X -- orientation, certitude, pourquoi, trace --> N
```

Déroulement d'une consultation :
1. double-clic sur `DiagPalu.exe` : le serveur démarre sur 127.0.0.1 et le navigateur s'ouvre ;
2. examen clinique (formulaire généré à partir des questions de `regles.json`) ;
3. frottis : les images sont envoyées au serveur, le CNN classe chaque cellule ;
4. diagnostic : chaînage avant sur les faits cliniques et ceux du CNN ;
5. résultat : carte colorée, certitude, explication, export du rapport.

Organisation du code (environ 2 400 lignes Python, HTML, CSS, JavaScript) :

| Dossier | Rôle |
|---|---|
| `app/expert/` | faits, règles, certitude, moteur, explication, diagnostic |
| `app/knowledge/regles.json` | base de connaissances |
| `app/vision/` | classifieur ONNX |
| `app/serveur.py`, `app/main.py` | API et lanceur |
| `app/web/` | interface |
| `training/` | entraînement, évaluation, notebook Kaggle |
| `tests/` | 98 tests automatiques |
| `build/` | packaging et préparation de la clé |

### 2.3 Choix techniques
| Choix | Justification |
|---|---|
| Application web locale (FastAPI + HTML) | Interface moderne, identique sous Windows et Linux ; serveur limité à 127.0.0.1, donc rien n'est exposé sur le réseau |
| Moteur écrit par le groupe | Exigence d'originalité ; chaque mécanisme est explicable à l'oral |
| Règles en JSON | Connaissance séparée du code, lisible et validée au chargement |
| PyTorch pour l'entraînement, ONNX pour l'application | onnxruntime pèse environ 35 Mo contre plus de 1 Go pour PyTorch : exécutable léger |
| Entraînement sur Kaggle | Jeu de données de 708 Mo, connexion locale trop lente |
| PyInstaller `--onedir` | Exécutable sans installation de Python ; démarrage plus rapide que `--onefile` |
| GitHub Actions | Construction du `.exe` Windows depuis Linux, tests et test de démarrage automatiques à chaque modification |

---

## 3. Le système expert

### 3.1 La base de faits
- Un fait = nom, valeur, facteur de certitude (CF), origine (utilisateur, CNN ou règle).
- 39 faits déclarés dans `regles.json` (section `faits`) : type (booléen, nombre, texte), question posée,
  libellé. 24 sont saisis par l'utilisateur, 2 sont fournis par le CNN (`images_analysees`, `parasitemie`)
  et 13 sont dérivés par les règles (exemple : `fievre_confirmee`).
- Les faits dérivés ne peuvent pas être imposés par l'interface (le serveur les refuse).

### 3.2 La base de règles
- 31 règles, 6 familles. Format : identifiant, description, prémisses (`si` : toutes vraies,
  `si_un_parmi` : au moins une vraie), conclusion, CF, priorité, source.
- Validation au chargement : champs obligatoires, opérateurs autorisés, CF entre -1 et 1, identifiants uniques,
  faits déclarés, types compatibles.

| Famille | Règles | Rôle |
|---|---|---|
| Faits dérivés | R01 à R05 | fièvre confirmée, absence de fièvre, patient vulnérable, aucun signe de gravité |
| Suspicion clinique | R06 à R10 | suspicion de paludisme (CF positifs) ; R09 et R10 la diminuent (CF négatifs : hors zone d'endémie, pas de fièvre) |
| Gravité | R11 à R17 | signe de gravité, suspicion de paludisme grave |
| Résultats du CNN | R18 à R22 | analyse négative (< 10 %), positive (>= 10 %), parasitémie élevée (>= 50 %), paludisme confirmé |
| Fusion et orientation | R23 à R29 | orientation O1 à O4 |
| Vulnérabilité | R30, R31 | O4 pour un patient vulnérable avec suspicion grave, surveillance rapprochée |

Orientations :

| Code | Orientation | Couleur |
|---|---|---|
| O1 | Paludisme peu probable : rechercher une autre cause de la fièvre | vert |
| O2 | Suspicion de paludisme : confirmer par TDR ou microscopie | jaune |
| O3 | Paludisme simple probable : traitement selon le protocole national, suivi | orange |
| O4 | Paludisme grave probable : URGENCE, référer immédiatement | rouge |

Sources : 23 règles s'appuient sur les documents OMS (lignes directrices pour le paludisme ;
*Severe malaria*, Trop Med Int Health 2014) et la PCIME ; 8 valeurs ou seuils sont des
estimations du groupe, signalées comme telles dans le fichier. Liste complète : annexe A
(`docs/BASE_DE_REGLES.md`). **À faire par le groupe : vérifier chaque référence et ajouter le PNLP Cameroun.**

### 3.3 Les facteurs de certitude
- CF entre -1 (certainement faux) et +1 (certainement vrai). Seuil d'activation : une prémisse n'est
  utilisable que si son CF est d'au moins 0,2.
- Prémisses ET : minimum des CF. Prémisses OU : maximum.
- Conclusion : CF(conclusion) = CF(règle) x CF(prémisses).
- Plusieurs règles pour la même conclusion (combinaison MYCIN) :
  - deux CF positifs : CF = CF1 + CF2 x (1 - CF1) ;
  - deux CF négatifs : CF = CF1 + CF2 x (1 + CF1) ;
  - signes opposés : CF = (CF1 + CF2) / (1 - min(|CF1|, |CF2|)) ; +1 et -1 se neutralisent (0).
- Justification des valeurs : signes de gravité OMS proches de la certitude (0,8 à 0,9), signes non
  spécifiques faibles (0,3), arguments négatifs (hors zone d'endémie -0,5, pas de fièvre -0,6),
  R21 (0,8) reflète le rappel du CNN (95,4 %) et la nature pédagogique de l'indice.
  **À discuter et valider par le groupe.**

### 3.4 Le chaînage avant
Utilisé pour le diagnostic (des faits vers la conclusion). Cycle :
1. **Filtrage** : on cherche les règles dont toutes les prémisses sont vraies avec un CF d'au moins 0,2.
2. **Résolution des conflits** : on choisit la règle de plus forte priorité, puis la première dans le fichier.
   Priorités : 20 pour les faits dérivés et la lecture du CNN, 10 pour la gravité, 5 pour l'urgence, 0 sinon.
   Ainsi les faits de base sont établis avant les orientations.
3. **Déclenchement** : la conclusion est ajoutée ou son CF est combiné.
4. **Réfraction** : une règle déclenchée ne l'est plus jamais ; on recommence jusqu'à ce qu'aucune règle
   ne soit applicable.
L'orientation retenue est celle de plus fort CF.

### 3.5 Le chaînage arrière
Utilisé pour vérifier une hypothèse (du but vers les faits).
- Pour prouver un fait, le moteur cherche les règles qui le concluent, puis tente de prouver leurs prémisses,
  récursivement.
- Si une prémisse est un fait saisissable encore inconnu, il **pose la question** à l'utilisateur
  (une à la fois, dans l'interface) puis reprend.
- À l'intérieur d'une règle, il s'arrête dès que la règle est jouée (premier OU vrai, premier ET faux).
- Il consulte toutes les règles qui concluent le but pour **cumuler les preuves** (combinaison des CF), comme
  MYCIN. Il ne pose jamais de question sans rapport avec le but.

Exemple vérifié : hypothèse « paludisme grave suspecté ». Le moteur pose les 10 questions de gravité
(R11 à R14), la température, puis conclut « établie à 72 % » ; il ne demande jamais l'âge, les frissons
ni les céphalées.

### 3.6 Le module d'explication
- **Trace** : la liste numérotée des règles déclenchées, avec les prémisses utilisées et l'apport de chacune.
- **Comment ?** : pour un fait, les règles qui l'ont établi.
- **Pourquoi ?** : l'arbre complet de justification, jusqu'aux faits saisis par l'utilisateur ou fournis
  par le CNN.

Exemple déroulé (scénario B : adulte fébrile à 38,9 °C, frissons, céphalées, 2 cellules parasitées sur 10) :

| Étape | Règle | Calcul | CF obtenu |
|---|---|---|---|
| 1 | R01 fièvre confirmée | 1,0 x min(1, 1) | 1,00 |
| 2 | R05 aucun signe de gravité | 1,0 x 1 | 1,00 |
| 3 | R19 analyse positive (20 % >= 10 %) | 0,9 x min(1 ; 0,989) | 0,890 |
| 4 | R06 suspicion (fièvre + frissons + endémie) | 0,6 x 1 | 0,60 |
| 5 | R07 suspicion (fièvre + endémie) | 0,6 + 0,4 x (1 - 0,6) | 0,76 |
| 6 | R08 suspicion (céphalées) | 0,76 + 0,3 x (1 - 0,76) | 0,832 |
| 7 | R21 paludisme confirmé | 0,8 x 0,890 | 0,712 |
| 8 | R22 confirmation concordante | 0,712 + (0,5 x min(0,890 ; 0,832)) x (1 - 0,712) | 0,832 |
| 9 | R25 paludisme simple : **O3** | 0,9 x min(0,832 ; 1) | **0,75** |

Le CF de 0,989 sur la parasitémie est la confiance moyenne mesurée par le CNN sur les 10 cellules du scénario B.

---

## 4. Le module de vision (CNN)

### 4.1 Le jeu de données
- *Malaria Cell Images Dataset* (NIH, Rajaraman et al., 2018), disponible sur Kaggle :
  27 558 images de cellules isolées issues de frottis minces colorés au Giemsa,
  13 779 parasitées et 13 779 saines (classes équilibrées).
- Découpage stratifié, graine 42 : 22 046 images d'apprentissage (80 %), 2 756 de validation (10 %),
  2 756 de test (10 %).

### 4.2 Prétraitement, architecture, entraînement
- Redimensionnement en 64 x 64 pixels, couleurs RVB, normalisation (x / 255 - 0,5) / 0,5.
- Augmentation pendant l'apprentissage : retournements, rotations de 90°, variation de luminosité.
- Architecture : 4 blocs Convolution 3x3, BatchNorm, ReLU, MaxPool (32, 64, 128, 128 filtres ;
  64 -> 32 -> 16 -> 8 -> 4 pixels), puis Dense 128, ReLU, Dropout 0,5, sortie 2 classes.
  Environ 504 000 paramètres (modèle ONNX de 2 Mo).
- Perte d'entropie croisée, optimiseur Adam (taux 0,001), réduction du taux sur plateau (facteur 0,5),
  arrêt anticipé (patience 3), lots de 128. Le meilleur modèle selon la perte de validation est conservé.
- Entraîné sur Kaggle (processeur, sans GPU), 15 époques.

Historique (tirer la figure de `training/outputs/courbes_apprentissage.png`) :

| Époque | Exactitude apprentissage | Exactitude validation | Perte validation |
|---|---|---|---|
| 1 | 88,2 % | 95,3 % | 0,135 |
| 5 | 95,9 % | 95,7 % | 0,128 |
| 10 | 96,2 % | 96,5 % | 0,108 |
| 14 | 96,4 % | 96,4 % | 0,098 (meilleure) |
| 15 | 96,6 % | 96,4 % | 0,101 |

Les courbes d'apprentissage et de validation restent proches : pas de surapprentissage marqué.

### 4.3 Résultats sur le jeu de test (2 756 images jamais vues)

| Métrique | Valeur |
|---|---|
| Exactitude (accuracy) | 96,2 % |
| Précision (parasitée) | 97,1 % |
| Rappel / sensibilité | 95,4 % |
| Spécificité | 97,1 % |
| F1 | 96,2 % |

Matrice de confusion (figure `training/outputs/matrice_confusion.png`) :

| | Prédit sain | Prédit parasité |
|---|---|---|
| **Réellement sain** | 1 338 | 40 |
| **Réellement parasité** | 64 | 1 314 |

Interprétation : 64 faux négatifs (cellules parasitées manquées) sont plus graves en médecine que
40 faux positifs ; c'est pourquoi le système ne conclut jamais sur l'image seule et garde la clinique
(signes de gravité) prioritaire. Les résultats sont du même ordre que ceux publiés sur ce jeu de données.

### 4.4 Export ONNX
- Le modèle est exporté avec le softmax intégré : entrée `image` (lot x 3 x 64 x 64), sortie `probabilites`.
- Vérification : écart maximal entre PyTorch et ONNX de l'ordre de 5 x 10^-6.
- Un fichier `malaria_cnn.json` décrit le prétraitement (taille, normalisation, classes), relu par
  l'application pour garantir le même traitement qu'à l'entraînement.

---

## 5. La fusion et les orientations

- Pour un lot de N cellules, le classifieur calcule :
  - l'indice de parasitémie = 100 x (cellules parasitées) / N ;
  - la confiance moyenne = moyenne, sur les cellules, de la probabilité de la classe prédite.
- Ces résultats deviennent deux **faits** de la base : `images_analysees = oui` (CF 1) et
  `parasitemie = indice` avec CF = confiance moyenne. Le CNN n'impose aucune décision : il apporte des faits.
- Les règles R18 à R22 interprètent ces faits (seuil de 10 % pour la positivité, de 50 % pour une
  parasitémie élevée), puis R23 à R31 fusionnent avec la clinique.
- La gravité clinique prime : un signe de gravité donne O4 même si les images sont négatives (R24).
- Sans images, le système fonctionne sur la clinique seule (O2 : confirmer par TDR ou microscopie).

Limite à dire clairement : le jeu de données contient des cellules déjà isolées, pas des frottis entiers ;
l'« indice de parasitémie » sur 10 cellules est une **approximation pédagogique**, d'où le seuil adapté de 50 %
(l'OMS parle d'hyperparasitémie au-delà de 10 % de globules rouges parasités sur un frottis réel).

---

## 6. Réalisation et tests

### 6.1 L'interface
Écrans : accueil, examen clinique, frottis, résultat, mode chaînage arrière ; bouton Quitter ;
avertissement permanent. Le formulaire est généré depuis les questions de `regles.json`.
Les signes de gravité sont dans une section rouge et valent « non » par défaut.

### 6.2 Les tests automatiques
98 tests (pytest), exécutés à chaque modification sur GitHub Actions :

| Fichier | Ce qui est vérifié |
|---|---|
| `test_certitude.py` | formules MYCIN (ET, OU, combinaisons, bornes) |
| `test_regles.py` | chargement et validation de la base (erreurs détectées) |
| `test_moteur.py` | filtrage, priorité, réfraction, chaînage arrière, explications |
| `test_scenarios.py` | scénarios cliniques, cohérence de la documentation des règles |
| `test_vision.py` | prétraitement, prédictions du modèle ONNX sur les images de démonstration |
| `test_api.py` | routes de l'API, refus des données invalides, scénarios A à D de bout en bout |
| `test_squelette.py` | structure du projet et chemins des ressources |
| `test_lanceur.py` | choix du port, réutilisation immédiate après un arrêt, arrêt automatique |

### 6.3 Les scénarios de démonstration

| Scénario | Saisie | Images | Résultat | Règles déclenchées |
|---|---|---|---|---|
| A, patient sain | adulte, 36,8 °C, aucun symptôme | 10 saines (0 %) | **O1, 63 %** | R02, R05, R18, R10, R28 |
| B, paludisme simple | 38,9 °C, frissons, céphalées | 2 parasitées sur 10 (20 %) | **O3, 75 %** | R01, R05, R19, R06, R07, R08, R21, R22, R25 |
| C, paludisme grave | enfant de 3 ans, 39,2 °C, convulsions | 6 parasitées sur 10 (60 %) | **O4, 99 %** | R01, R04, R19, R20, R11, R15, R16, R17, R23, R24, R07, R21, R22, R30, R31 |
| D, clinique seule | 38,5 °C, frissons | aucune | **O2, 73 %** | R01, R05, R06, R07, R26, R27 |

Les certitudes ci-dessus sont celles affichées par l'application, avec la confiance réelle du CNN
(99,3 %, 98,9 % et 99,1 % pour A, B et C). Les tests automatiques utilisent une confiance fixée à 95 %,
ce qui donne 60 % et 73 % pour A et B.

Honnêteté sur les images : les images des scénarios ont été choisies parmi celles que le CNN classe
correctement. Sur 200 images tirées au hasard du jeu de test, 189 sont correctement classées (94,5 %).

### 6.4 Packaging et livraison
- PyInstaller `--onedir` : dossier `DiagPalu/` avec `DiagPalu.exe` et `_internal/` ; sans console ;
  aucune bibliothèque d'entraînement embarquée (vérifié automatiquement).
- Taille : 115 Mo sous Windows (48 Mo compressé), environ 160 Mo sous Linux.
- GitHub Actions : tests, construction Windows et Linux, puis **test de démarrage** de l'exécutable
  (l'API répond, les 31 règles et le modèle sont chargés, une image est classée, l'arrêt est propre).
- Le lanceur utilise l'adresse http://127.0.0.1:8765 (ou un autre port libre), s'arrête par le bouton
  Quitter, seul 3 minutes après la fermeture de la page ou 10 minutes après le lancement si aucune page ne s'ouvre, et écrit un journal dans `%TEMP%\diagpalu.log`.
- Test sur un autre PC Windows sans Python : **à faire avant le 9 décembre, noter la version de Windows.**

---

## 7. Limites et perspectives

Limites :
- pas de validation clinique : outil pédagogique, CF estimés par le groupe ;
- cellules déjà isolées : l'application n'analyse pas un frottis entier, l'indice de parasitémie est approché ;
- le CNN ne distingue pas les espèces de *Plasmodium* ni les stades ;
- jeu de données d'origine étrangère (Bangladesh) : la coloration des laboratoires locaux peut différer ;
- exécutable non signé (avertissement SmartScreen).

Perspectives :
- segmentation automatique des globules rouges sur une photo de frottis entier (détection d'objets) ;
- validation des règles et des CF avec des médecins et le PNLP Cameroun ;
- données locales pour réentraîner et évaluer le modèle ;
- version mobile hors ligne pour les centres de santé ;
- historique des patients et statistiques épidémiologiques.

---

## Captures d'écran à prendre (pour le rapport)

Prendre les captures dans l'exécutable (fenêtre du navigateur maximisée, zoom 100 %).

| N° | Écran | Section |
|---|---|---|
| 1 | Accueil avec l'avertissement | 6.1 |
| 2 | Examen clinique, profil et fièvre (scénario C) | 6.1 |
| 3 | Signes de gravité, convulsions cochées (scénario C) | 6.1 |
| 4 | Frottis : miniatures colorées et synthèse (scénario C, 6 sur 10) | 5 et 6.1 |
| 5 | Résultat O4 rouge avec certitude 99 % | 6.3 |
| 6 | Résultat déplié : « Pourquoi ? » (scénario B) | 3.6 |
| 7 | Résultat déplié : trace des règles (scénario B) | 3.6 |
| 8 | Résultats O1 (A), O3 (B), O2 (D), côte à côte | 6.3 |
| 9 | Chaînage arrière : une question en cours avec l'historique | 3.5 |
| 10 | Chaînage arrière : conclusion « établie à 72 % » avec le pourquoi | 3.5 |
| 11 | Rapport patient exporté (.txt) ouvert dans le Bloc-notes | 6.1 |
| 12 | GitHub Actions : construction réussie (tests, Windows, Linux) | 6.4 |
| 13 | Dossier `DiagPalu/` sous Windows et SmartScreen | 6.4 |

Figures déjà disponibles : `training/outputs/courbes_apprentissage.png`, `training/outputs/matrice_confusion.png`.

---

## Sources à citer (à vérifier par le groupe)

- OMS, *Lignes directrices de l'OMS sur le paludisme* (version la plus récente).
- OMS, *Severe malaria*, Tropical Medicine and International Health, 2014, vol. 19, suppl. 1.
- OMS, *Rapport sur le paludisme dans le monde* (dernière édition).
- OMS et UNICEF, *Prise en charge intégrée des maladies de l'enfant (PCIME)*.
- Programme National de Lutte contre le Paludisme (PNLP), Cameroun : directives nationales.
- Rajaraman S. et al., « Pre-trained convolutional neural networks as feature extractors toward improved
  malaria parasite detection in thin blood smear images », PeerJ, 2018.
- Shortliffe E. H., Buchanan B. G., « A model of inexact reasoning in medicine », Mathematical Biosciences, 1975.
- Russell S., Norvig P., *Intelligence artificielle : une approche moderne*.
- Documentations FastAPI, PyTorch, ONNX Runtime, PyInstaller.
