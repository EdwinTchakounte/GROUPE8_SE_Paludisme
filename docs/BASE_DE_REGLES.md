# Base de règles de DiagPalu

Document généré automatiquement par `scripts/generer_doc_regles.py` à partir de
`app/knowledge/regles.json`. Ne pas modifier à la main.

**31 règles**, réparties en 6 familles. Les CF (facteurs de certitude) sont des estimations du groupe.
Priorité : 20 = faits dérivés et lecture du CNN, 10 = gravité, 5 = urgence, 0 = autres (à priorité égale, l'ordre du fichier départage).

## Orientations

| Code | Orientation | Couleur |
|---|---|---|
| O1 | Paludisme peu probable : rechercher une autre cause de la fièvre | vert |
| O2 | Suspicion de paludisme : confirmer par TDR ou microscopie | jaune |
| O3 | Paludisme simple probable : traitement selon le protocole national, suivi | orange |
| O4 | Paludisme grave probable : URGENCE, référer immédiatement vers un centre de prise en charge | rouge |

## Faits dérivés

| Id | Description | SI | ALORS | CF | Prio. | Source |
|---|---|---|---|---|---|---|
| R01 | Une température d'au moins 37,5 °C ou une fièvre déclarée dans les 48 h confirme la fièvre | (temperature >= 37.5 OU fievre_declaree == oui) | fievre_confirmee = oui | +1.00 | 20 | OMS, Lignes directrices pour le paludisme (définition de la fièvre : température axillaire >= 37,5 °C) |
| R02 | Une température mesurée inférieure à 37,5 °C sans fièvre déclarée indique l'absence de fièvre | temperature < 37.5 ET fievre_declaree == non | absence_fievre = oui | +1.00 | 20 | OMS, Lignes directrices pour le paludisme |
| R03 | Sans température mesurée, l'absence de fièvre déclarée indique probablement l'absence de fièvre | temperature_mesuree == non ET fievre_declaree == non | absence_fievre = oui | +0.80 | 20 | Estimation du groupe (déclaration moins fiable qu'une mesure) |
| R04 | Un enfant de moins de 5 ans ou une femme enceinte est un patient vulnérable | (age < 5 OU enceinte == oui) | patient_vulnerable = oui | +1.00 | 20 | OMS, Rapport sur le paludisme dans le monde (groupes les plus à risque) |
| R05 | Si aucun des dix signes de gravité n'est présent, il n'y a aucun signe de gravité | troubles_conscience == non ET prostration == non ET convulsions_repetees == non ET detresse_respiratoire == non ET ictere == non ET urines_foncees == non ET saignements_anormaux == non ET paleur_intense == non ET vomissements_incoercibles == non ET etat_de_choc == non | aucun_signe_gravite = oui | +1.00 | 20 | OMS, Severe malaria (Trop Med Int Health, 2014, suppl. 1) : liste des critères de gravité |

## Suspicion clinique

| Id | Description | SI | ALORS | CF | Prio. | Source |
|---|---|---|---|---|---|---|
| R06 | Une fièvre avec frissons en zone d'endémie évoque fortement un paludisme | fievre_confirmee == oui ET frissons == oui ET zone_endemie == oui | suspicion_paludisme = oui | +0.60 | 0 | OMS, Lignes directrices pour le paludisme (tableau clinique du paludisme simple) |
| R07 | Toute fièvre en zone d'endémie doit faire suspecter un paludisme | fievre_confirmee == oui ET zone_endemie == oui | suspicion_paludisme = oui | +0.40 | 0 | OMS, Lignes directrices pour le paludisme (tout cas fébrile en zone d'endémie est suspect) |
| R08 | Une fièvre accompagnée de signes non spécifiques (sueurs, céphalées, courbatures, troubles digestifs, perte d'appétit) renforce la suspicion | fievre_confirmee == oui ET (sueurs == oui OU cephalees == oui OU courbatures == oui OU nausees_vomissements == oui OU diarrhee == oui OU perte_appetit == oui) | suspicion_paludisme = oui | +0.30 | 0 | OMS, Lignes directrices pour le paludisme (symptômes non spécifiques) |
| R09 | L'absence de séjour en zone d'endémie rend le paludisme moins probable | zone_endemie == non | suspicion_paludisme = oui | -0.50 | 0 | Estimation du groupe (exposition au risque) |
| R10 | L'absence de fièvre rend le paludisme peu probable | absence_fievre == oui | suspicion_paludisme = oui | -0.60 | 0 | Estimation du groupe (la fièvre est le signe cardinal du paludisme) |

## Gravité

| Id | Description | SI | ALORS | CF | Prio. | Source |
|---|---|---|---|---|---|---|
| R11 | Un trouble neurologique (troubles de la conscience, prostration, convulsions répétées) est un signe de gravité | (troubles_conscience == oui OU prostration == oui OU convulsions_repetees == oui) | signe_gravite = oui | +0.90 | 10 | OMS, Severe malaria (Trop Med Int Health, 2014, suppl. 1) |
| R12 | Une détresse respiratoire ou un état de choc est un signe de gravité | (detresse_respiratoire == oui OU etat_de_choc == oui) | signe_gravite = oui | +0.90 | 10 | OMS, Severe malaria (Trop Med Int Health, 2014, suppl. 1) |
| R13 | Un ictère, des urines foncées ou rares, ou des saignements anormaux sont des signes de gravité | (ictere == oui OU urines_foncees == oui OU saignements_anormaux == oui) | signe_gravite = oui | +0.80 | 10 | OMS, Severe malaria (Trop Med Int Health, 2014, suppl. 1) |
| R14 | Une pâleur intense ou des vomissements incoercibles sont des signes de gravité | (paleur_intense == oui OU vomissements_incoercibles == oui) | signe_gravite = oui | +0.70 | 10 | OMS, Severe malaria (Trop Med Int Health, 2014, suppl. 1) ; PCIME (signes de danger chez l'enfant) |
| R15 | Un signe de gravité chez un patient fébrile fait suspecter un paludisme grave | signe_gravite == oui ET fievre_confirmee == oui | paludisme_grave_suspect = oui | +0.80 | 10 | OMS, Lignes directrices pour le paludisme (définition du paludisme grave) |
| R16 | Un signe de gravité avec des parasites détectés fait suspecter fortement un paludisme grave | signe_gravite == oui ET frottis_positif == oui | paludisme_grave_suspect = oui | +0.90 | 10 | OMS, Lignes directrices pour le paludisme (définition du paludisme grave) |
| R17 | Un indice de parasitémie élevé chez un patient fébrile est un argument de gravité | parasitemie_elevee == oui ET fievre_confirmee == oui | paludisme_grave_suspect = oui | +0.50 | 10 | OMS, Severe malaria 2014 (hyperparasitémie) ; seuil adapté à l'indice pédagogique (voir rapport) |

## Résultats du CNN

| Id | Description | SI | ALORS | CF | Prio. | Source |
|---|---|---|---|---|---|---|
| R18 | Un indice de parasitémie inférieur à 10 % rend l'analyse des images négative | images_analysees == oui ET parasitemie < 10 | frottis_negatif = oui | +0.90 | 20 | Estimation du groupe (tolérance d'une erreur du CNN sur 10 cellules) |
| R19 | Un indice de parasitémie d'au moins 10 % rend l'analyse des images positive | images_analysees == oui ET parasitemie >= 10 | frottis_positif = oui | +0.90 | 20 | Estimation du groupe (rappel du CNN mesuré sur le jeu de test) |
| R20 | Un indice de parasitémie d'au moins 50 % est considéré comme élevé | images_analysees == oui ET parasitemie >= 50 | parasitemie_elevee = oui | +0.80 | 20 | Estimation du groupe : seuil adapté à l'indice pédagogique (cellules déjà isolées, voir rapport) |
| R21 | Une analyse des images positive confirme le paludisme | frottis_positif == oui | paludisme_confirme = oui | +0.80 | 0 | OMS, Lignes directrices pour le paludisme (confirmation parasitologique avant traitement) |
| R22 | Une analyse positive concordante avec la suspicion clinique renforce la confirmation | frottis_positif == oui ET suspicion_paludisme == oui | paludisme_confirme = oui | +0.50 | 0 | Estimation du groupe (concordance clinique et biologique) |

## Fusion et orientation

| Id | Description | SI | ALORS | CF | Prio. | Source |
|---|---|---|---|---|---|---|
| R23 | Une suspicion de paludisme grave impose une référence en urgence | paludisme_grave_suspect == oui | orientation = O4 | +0.95 | 5 | OMS, Lignes directrices pour le paludisme (prise en charge du paludisme grave) |
| R24 | Un signe de gravité impose une référence en urgence, même sans fièvre ni confirmation | signe_gravite == oui | orientation = O4 | +0.60 | 5 | PCIME (OMS/UNICEF) : tout signe de danger impose une référence urgente |
| R25 | Un paludisme confirmé sans signe de gravité est un paludisme simple | paludisme_confirme == oui ET aucun_signe_gravite == oui | orientation = O3 | +0.90 | 0 | OMS, Lignes directrices pour le paludisme (paludisme simple) |
| R26 | Une suspicion clinique sans analyse d'images doit être confirmée par un test | suspicion_paludisme == oui ET images_analysees == non ET aucun_signe_gravite == oui | orientation = O2 | +0.80 | 0 | OMS, Lignes directrices pour le paludisme (tester avant de traiter) |
| R27 | Toute fièvre sans analyse d'images justifie un test de confirmation | fievre_confirmee == oui ET images_analysees == non ET aucun_signe_gravite == oui | orientation = O2 | +0.30 | 0 | OMS, stratégie T3 (Tester, Traiter, Suivre) |
| R28 | Une analyse des images négative sans signe de gravité oriente vers une autre cause | frottis_negatif == oui ET aucun_signe_gravite == oui | orientation = O1 | +0.70 | 0 | OMS, Lignes directrices pour le paludisme (résultat négatif : rechercher une autre cause) |
| R29 | Sans fièvre, sans signe de gravité et sans analyse d'images, le paludisme est peu probable | absence_fievre == oui ET images_analysees == non ET aucun_signe_gravite == oui | orientation = O1 | +0.60 | 0 | Estimation du groupe |

## Vulnérabilité

| Id | Description | SI | ALORS | CF | Prio. | Source |
|---|---|---|---|---|---|---|
| R30 | Chez un patient vulnérable, une suspicion de paludisme grave renforce l'urgence | patient_vulnerable == oui ET paludisme_grave_suspect == oui | orientation = O4 | +0.80 | 0 | OMS, Lignes directrices pour le paludisme (enfants de moins de 5 ans et femmes enceintes) |
| R31 | Un patient vulnérable atteint de paludisme doit bénéficier d'une surveillance rapprochée | patient_vulnerable == oui ET paludisme_confirme == oui | surveillance_rapprochee = oui | +0.90 | 0 | OMS, Lignes directrices pour le paludisme (enfants de moins de 5 ans et femmes enceintes) |

## Vocabulaire des faits

| Fait | Type | Saisi / dérivé | Question ou libellé |
|---|---|---|---|
| age | nombre | saisi | Quel est l'âge du patient (en années) ? |
| sexe | texte | saisi | Quel est le sexe du patient (F ou M) ? |
| enceinte | booleen | saisi | La patiente est-elle enceinte ? |
| zone_endemie | booleen | saisi | Le patient vit-il en zone d'endémie ou y a-t-il séjourné récemment ? |
| fievre_declaree | booleen | saisi | Le patient a-t-il eu de la fièvre dans les 48 dernières heures ? |
| temperature_mesuree | booleen | saisi | La température a-t-elle été mesurée ? |
| temperature | nombre | saisi | Quelle est la température mesurée (en °C) ? |
| frissons | booleen | saisi | Le patient a-t-il des frissons ? |
| sueurs | booleen | saisi | Le patient a-t-il des sueurs ? |
| cephalees | booleen | saisi | Le patient a-t-il des maux de tête (céphalées) ? |
| courbatures | booleen | saisi | Le patient a-t-il des courbatures ou une fatigue inhabituelle ? |
| nausees_vomissements | booleen | saisi | Le patient a-t-il des nausées ou des vomissements ? |
| diarrhee | booleen | saisi | Le patient a-t-il de la diarrhée ? |
| perte_appetit | booleen | saisi | Le patient a-t-il perdu l'appétit ? |
| troubles_conscience | booleen | saisi | Le patient présente-t-il des troubles de la conscience ou un coma ? |
| prostration | booleen | saisi | Le patient est-il prostré (incapable de s'asseoir, se tenir debout ou marcher sans aide) ? |
| convulsions_repetees | booleen | saisi | Le patient a-t-il eu des convulsions répétées ? |
| detresse_respiratoire | booleen | saisi | Le patient présente-t-il une détresse respiratoire ? |
| ictere | booleen | saisi | Le patient a-t-il un ictère (jaunisse) ? |
| urines_foncees | booleen | saisi | Les urines sont-elles très foncées ou très peu abondantes ? |
| saignements_anormaux | booleen | saisi | Le patient présente-t-il des saignements anormaux ? |
| paleur_intense | booleen | saisi | Le patient présente-t-il une pâleur intense (anémie sévère) ? |
| vomissements_incoercibles | booleen | saisi | Le patient est-il incapable de boire ou de manger à cause des vomissements ? |
| etat_de_choc | booleen | saisi | Le patient est-il en état de choc (extrémités froides, pouls faible) ? |
| images_analysees | booleen | saisi | Des images de cellules sanguines ont-elles été analysées ? |
| parasitemie | nombre | saisi | Quel est l'indice de parasitémie donné par le CNN (en %) ? |
| fievre_confirmee | booleen | dérivé | Fièvre confirmée |
| absence_fievre | booleen | dérivé | Absence de fièvre |
| patient_vulnerable | booleen | dérivé | Patient vulnérable (moins de 5 ans ou grossesse) |
| aucun_signe_gravite | booleen | dérivé | Aucun signe de gravité |
| suspicion_paludisme | booleen | dérivé | Suspicion clinique de paludisme |
| signe_gravite | booleen | dérivé | Présence d'un signe de gravité |
| paludisme_grave_suspect | booleen | dérivé | Paludisme grave suspecté |
| frottis_negatif | booleen | dérivé | Analyse des images négative |
| frottis_positif | booleen | dérivé | Analyse des images positive |
| parasitemie_elevee | booleen | dérivé | Indice de parasitémie élevé |
| paludisme_confirme | booleen | dérivé | Paludisme confirmé par l'analyse des images |
| surveillance_rapprochee | booleen | dérivé | Surveillance rapprochée recommandée |
| orientation | texte | dérivé | Orientation proposée |
