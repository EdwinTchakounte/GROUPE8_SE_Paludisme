"""Serveur web local de DiagPalu (FastAPI).

Le serveur fait le lien entre l'interface (navigateur) et la logique Python :
le moteur expert et le classifieur d'images. Le JavaScript ne contient aucune
règle médicale : il appelle seulement les routes /api/... définies ici.
"""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import config

application = FastAPI(title=config.NOM_APPLICATION, version=config.VERSION)

# Référence vers le serveur Uvicorn, renseignée par main.py,
# pour pouvoir l'arrêter depuis le bouton « Quitter » de l'interface.
application.state.serveur_uvicorn = None


@application.get("/api/sante")
def sante() -> dict:
    """Indique que le serveur fonctionne et quelles ressources sont disponibles."""
    return {
        "application": config.NOM_APPLICATION,
        "version": config.VERSION,
        "avertissement": config.AVERTISSEMENT,
        "regles_disponibles": config.CHEMIN_REGLES.exists(),
        "modele_disponible": config.CHEMIN_MODELE.exists(),
    }


@application.post("/api/quitter")
def quitter() -> dict:
    """Demande l'arrêt propre du serveur (l'exécutable n'a pas de console)."""
    serveur = application.state.serveur_uvicorn
    if serveur is not None:
        serveur.should_exit = True
    return {"message": "DiagPalu va s'arrêter. Vous pouvez fermer cet onglet."}


# Les fichiers de l'interface (index.html, css, js) sont servis à la racine « / ».
# Ce montage doit être déclaré après les routes /api pour ne pas les masquer.
application.mount("/", StaticFiles(directory=config.CHEMIN_WEB, html=True), name="web")
