"""Configuration générale de DiagPalu.

Ce module centralise les constantes et la fonction resource_path(), qui permet
de retrouver les fichiers de l'application aussi bien en développement
(python -m app.main) qu'une fois empaquetée par PyInstaller (DiagPalu.exe).
"""

import sys
from pathlib import Path

NOM_APPLICATION = "DiagPalu"
VERSION = "0.1.0"
GROUPE = "Groupe 8"
AVERTISSEMENT = (
    "Outil pédagogique d'aide à la décision. "
    "Ne remplace pas l'avis d'un professionnel de santé ni un examen de laboratoire."
)

# Le serveur n'écoute que sur la machine locale : rien n'est exposé sur le réseau.
HOTE = "127.0.0.1"
# Adresse utilisée en priorité (indiquée dans le LISEZ-MOI si le navigateur ne s'ouvre pas seul).
PORT_PREFERE = 8765
# Sans signe de vie de la page pendant ce délai (onglet fermé), le serveur s'arrête seul.
# 3 minutes : les navigateurs ralentissent les onglets en arrière-plan à un signe par minute.
DELAI_INACTIVITE_S = 180
# Si aucune page ne s'est connectée au bout de ce délai après le lancement, le serveur s'arrête.
# 10 minutes : le temps de lire le LISEZ-MOI et de saisir l'adresse à la main.
DELAI_SANS_PAGE_S = 600


def dossier_racine() -> Path:
    """Renvoie le dossier qui contient le paquet `app`.

    - Mode PyInstaller : les fichiers sont extraits dans sys._MEIPASS.
    - Mode développement : c'est le dossier parent de `app/`.
    """
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def resource_path(chemin_relatif: str) -> Path:
    """Construit le chemin absolu d'une ressource à partir d'un chemin relatif
    à la racine du projet, par exemple resource_path("app/knowledge/regles.json").
    """
    return dossier_racine() / chemin_relatif


# Chemins des ressources utilisées par l'application
CHEMIN_REGLES = resource_path("app/knowledge/regles.json")
CHEMIN_MODELE = resource_path("app/models/malaria_cnn.onnx")
CHEMIN_META_MODELE = resource_path("app/models/malaria_cnn.json")  # prétraitement et classes
CHEMIN_WEB = resource_path("app/web")

# Paramètres du CNN (doivent être identiques à ceux de l'entraînement)
TAILLE_IMAGE = 64
