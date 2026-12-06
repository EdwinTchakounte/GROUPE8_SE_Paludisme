"""Serveur web local de DiagPalu (FastAPI).

Le serveur fait le lien entre l'interface (navigateur) et la logique Python :
le moteur expert et le classifieur d'images. Le JavaScript ne contient aucune
règle médicale : il appelle seulement les routes /api/... définies ici.

Routes :
  GET  /api/sante              état du serveur
  GET  /api/formulaire         questions du formulaire clinique (lues dans regles.json)
  POST /api/analyser-images    classification des cellules par le CNN
  POST /api/diagnostic         chaînage avant : orientation + explications
  GET  /api/buts               hypothèses proposées en mode chaînage arrière
  POST /api/chainage-arriere   chaînage arrière pas à pas (question suivante ou conclusion)
  POST /api/rapport            rapport patient au format texte
  POST /api/signe-de-vie       la page est toujours ouverte (arrêt automatique sinon)
  POST /api/quitter            arrêt du serveur
"""

import time
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import config
from app.expert.diagnostic import ResultatCNN, base_de_regles_par_defaut, diagnostiquer
from app.expert.explication import formater_trace, pourquoi
from app.expert.faits import BaseDeFaits
from app.expert.moteur import MoteurInference
from app.rapport import generer_rapport

application = FastAPI(title=config.NOM_APPLICATION, version=config.VERSION)

# Référence vers le serveur Uvicorn, renseignée par main.py,
# pour pouvoir l'arrêter depuis le bouton « Quitter » de l'interface.
application.state.serveur_uvicorn = None
# Instant du dernier signe de vie envoyé par la page (None tant que la page ne s'est pas manifestée).
application.state.dernier_signe_de_vie = None

# Disposition du formulaire (présentation uniquement : les questions viennent de regles.json).
SECTIONS = {
    "profil": ["age", "sexe", "enceinte", "zone_endemie"],
    "fievre": ["fievre_declaree", "temperature_mesuree", "temperature"],
    "symptomes": ["frissons", "sueurs", "cephalees", "courbatures", "nausees_vomissements", "diarrhee", "perte_appetit"],
    "gravite": ["troubles_conscience", "prostration", "convulsions_repetees", "detresse_respiratoire", "ictere",
                "urines_foncees", "saignements_anormaux", "paleur_intense", "vomissements_incoercibles", "etat_de_choc"],
}
# Hypothèses que l'on peut vérifier en chaînage arrière.
BUTS_ARRIERE = ["paludisme_grave_suspect", "suspicion_paludisme", "signe_gravite", "fievre_confirmee", "patient_vulnerable"]
TAILLE_MAX_IMAGE = 5 * 1024 * 1024  # 5 Mo par image


# ---------------------------------------------------------------------------
# Modèles de données échangés avec le navigateur
# ---------------------------------------------------------------------------

class DonneesCNN(BaseModel):
    parasitemie: float
    confiance: float
    nb_cellules: int = 0
    nb_parasitees: int = 0


class DemandeDiagnostic(BaseModel):
    reponses: dict[str, Any]
    cnn: DonneesCNN | None = None


class DemandeArriere(BaseModel):
    but: str
    reponses: dict[str, Any] = {}


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------

def nettoyer_reponses(reponses: dict[str, Any]) -> dict[str, Any]:
    """Ne garde que les faits saisissables déclarés, avec le bon type (sécurité et robustesse)."""
    base = base_de_regles_par_defaut()
    propres: dict[str, Any] = {}
    for nom, valeur in reponses.items():
        if nom not in base.faits_declares or base.est_derive(nom) or valeur is None or valeur == "":
            continue
        type_fait = base.type_du_fait(nom)
        if type_fait == "booleen":
            if not isinstance(valeur, bool):
                raise HTTPException(422, f"« {nom} » doit valoir oui ou non.")
        elif type_fait == "nombre":
            try:
                valeur = float(valeur)
            except (TypeError, ValueError):
                raise HTTPException(422, f"« {nom} » doit être un nombre.") from None
        else:
            valeur = str(valeur)
        propres[nom] = valeur
    return propres


def vers_resultat_cnn(cnn: DonneesCNN | None) -> ResultatCNN | None:
    if cnn is None:
        return None
    return ResultatCNN(cnn.parasitemie, cnn.confiance, cnn.nb_cellules, cnn.nb_parasitees)


def description_fait(nom: str) -> dict:
    base = base_de_regles_par_defaut()
    return {"nom": nom, "question": base.question(nom), "libelle": base.libelle(nom), "type": base.type_du_fait(nom)}


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@application.get("/api/sante")
def sante() -> dict:
    """Indique que le serveur fonctionne et quelles ressources sont disponibles."""
    return {
        "application": config.NOM_APPLICATION,
        "version": config.VERSION,
        "avertissement": config.AVERTISSEMENT,
        "regles_disponibles": config.CHEMIN_REGLES.exists(),
        "modele_disponible": config.CHEMIN_MODELE.exists(),
        "nb_regles": len(base_de_regles_par_defaut().regles) if config.CHEMIN_REGLES.exists() else 0,
    }


@application.get("/api/formulaire")
def formulaire() -> dict:
    """Questions du formulaire, regroupées par section."""
    return {section: [description_fait(n) for n in noms] for section, noms in SECTIONS.items()}


@application.post("/api/analyser-images")
async def analyser_images(images: list[UploadFile] = File(...)) -> dict:
    """Classe chaque cellule envoyée et calcule l'indice de parasitémie."""
    if not config.CHEMIN_MODELE.exists():
        raise HTTPException(503, "Le modèle CNN est absent : l'analyse d'images est indisponible.")
    from app.vision.classifieur import classifieur_par_defaut  # chargé à la première utilisation

    contenus, noms = [], []
    for image in images:
        donnees = await image.read()
        if len(donnees) > TAILLE_MAX_IMAGE:
            raise HTTPException(413, f"{image.filename} dépasse 5 Mo.")
        contenus.append(donnees)
        noms.append(image.filename or f"image_{len(noms) + 1}")
    try:
        analyse = classifieur_par_defaut().analyser(contenus, noms)
    except Exception as erreur:  # image illisible, format inconnu...
        raise HTTPException(422, f"Image illisible : {erreur}") from erreur

    return {
        "predictions": [
            {"nom": p.nom, "classe": p.classe, "p_parasitee": round(p.p_parasitee, 4), "confiance": round(p.confiance, 4)}
            for p in analyse.predictions
        ],
        "nb_cellules": analyse.nb_cellules,
        "nb_parasitees": analyse.nb_parasitees,
        "parasitemie": round(analyse.parasitemie, 1),
        "confiance": round(analyse.confiance_moyenne, 4),
    }


@application.post("/api/diagnostic")
def diagnostic(demande: DemandeDiagnostic) -> dict:
    """Chaînage avant sur les réponses et le résultat du CNN."""
    resultat = diagnostiquer(nettoyer_reponses(demande.reponses), vers_resultat_cnn(demande.cnn))
    resultat.pop("_resultat", None)
    return resultat


@application.get("/api/buts")
def buts() -> list[dict]:
    return [description_fait(n) for n in BUTS_ARRIERE]


@application.post("/api/chainage-arriere")
def chainage_arriere(demande: DemandeArriere) -> dict:
    """Une étape du chainage arrière : renvoie la prochaine question, ou la conclusion."""
    base = base_de_regles_par_defaut()
    if demande.but not in BUTS_ARRIERE:
        raise HTTPException(422, f"Hypothèse inconnue : {demande.but}")
    faits = BaseDeFaits.depuis_dictionnaire(nettoyer_reponses(demande.reponses))
    resultat = MoteurInference(base).chainage_arriere(demande.but, faits)

    reponse: dict[str, Any] = {"but": description_fait(demande.but), "termine": resultat.termine}
    if not resultat.termine:
        reponse["question"] = description_fait(resultat.question_en_attente)
        return reponse

    fait_but = resultat.faits.obtenir(demande.but)
    etabli = fait_but is not None and fait_but.cf > 0
    reponse.update({
        "etabli": etabli,
        "certitude": round(fait_but.cf * 100) if fait_but else 0,
        "pourquoi": pourquoi(resultat, demande.but) if fait_but else [],
        "trace": formater_trace(resultat),
    })
    return reponse


@application.post("/api/rapport", response_class=PlainTextResponse)
def rapport(demande: DemandeDiagnostic) -> PlainTextResponse:
    """Rapport patient téléchargeable (.txt)."""
    reponses = nettoyer_reponses(demande.reponses)
    resultat = diagnostiquer(reponses, vers_resultat_cnn(demande.cnn))
    texte = generer_rapport(base_de_regles_par_defaut(), reponses,
                            demande.cnn.model_dump() if demande.cnn else None, resultat, SECTIONS)
    return PlainTextResponse(texte, headers={"Content-Disposition": 'attachment; filename="rapport_diagpalu.txt"'})


@application.post("/api/signe-de-vie")
def signe_de_vie() -> dict:
    """La page appelle cette route régulièrement : tant qu'elle le fait, le serveur reste actif."""
    application.state.dernier_signe_de_vie = time.monotonic()
    return {"ok": True}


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
