"""Service de diagnostic : relie les réponses du formulaire, le résultat du CNN et le moteur.

Il ne contient aucune règle médicale : il prépare la base de faits, lance le chaînage avant
et met en forme le résultat (orientation, certitude, trace, explications).
"""

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from app import config
from app.expert.explication import comment, formater_trace, pourquoi
from app.expert.faits import ORIGINE_CNN, BaseDeFaits
from app.expert.moteur import MoteurInference, ResultatInference
from app.expert.regles import BaseDeRegles, charger_regles

FAIT_ORIENTATION = "orientation"


@dataclass
class ResultatCNN:
    """Ce que le module vision transmet au moteur."""

    parasitemie: float         # indice de parasitémie, en % (0 à 100)
    confiance: float           # confiance moyenne du CNN (0 à 1), utilisée comme CF du fait
    nb_cellules: int = 0
    nb_parasitees: int = 0


@lru_cache(maxsize=1)
def base_de_regles_par_defaut() -> BaseDeRegles:
    """Charge (une seule fois) la base de règles livrée avec l'application."""
    return charger_regles(config.CHEMIN_REGLES)


def preparer_faits(reponses: dict[str, Any], cnn: ResultatCNN | None) -> BaseDeFaits:
    """Construit la base de faits initiale.

    - Les réponses du formulaire sont certaines (CF = 1, origine « utilisateur »).
    - Le résultat du CNN entre avec un CF égal à la confiance du réseau (origine « cnn »).
    """
    faits = BaseDeFaits.depuis_dictionnaire({k: v for k, v in reponses.items() if v is not None})
    faits.ajouter("images_analysees", cnn is not None, 1.0, ORIGINE_CNN)
    if cnn is not None:
        faits.ajouter("parasitemie", round(cnn.parasitemie, 1), cnn.confiance, ORIGINE_CNN)
    return faits


def diagnostiquer(
    reponses: dict[str, Any],
    cnn: ResultatCNN | None = None,
    base: BaseDeRegles | None = None,
) -> dict:
    """Lance le raisonnement complet et renvoie un résultat prêt à afficher (ou à tester)."""
    base = base or base_de_regles_par_defaut()
    resultat: ResultatInference = MoteurInference(base).chainage_avant(preparer_faits(reponses, cnn))

    fait_orientation = resultat.faits.obtenir(FAIT_ORIENTATION)
    if fait_orientation is not None and fait_orientation.cf > 0:
        code = fait_orientation.valeur
        orientation = {
            "code": code,
            "libelle": base.orientations.get(code, {}).get("libelle", code),
            "couleur": base.orientations.get(code, {}).get("couleur", "gris"),
            "certitude": round(fait_orientation.cf * 100),
        }
    else:
        orientation = {
            "code": None,
            "libelle": "Données insuffisantes pour proposer une orientation : compléter l'examen clinique",
            "couleur": "gris",
            "certitude": 0,
        }

    return {
        "orientation": orientation,
        "regles_declenchees": [e.regle_id for e in resultat.trace],
        "trace": formater_trace(resultat),
        "pourquoi": pourquoi(resultat, FAIT_ORIENTATION) if fait_orientation else [],
        "faits": [
            {
                "nom": f.nom,
                "libelle": base.libelle(f.nom),
                "valeur": f.valeur,
                "certitude": round(f.cf * 100),
                "origines": f.origines,
                "comment": comment(resultat, f.nom),
            }
            for f in resultat.faits.tous()
        ],
        "avertissement": config.AVERTISSEMENT,
        "_resultat": resultat,  # objet brut, utile aux tests (retiré avant l'envoi par l'API)
    }
