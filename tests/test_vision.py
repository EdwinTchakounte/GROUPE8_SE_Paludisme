"""Tests du module vision (onnxruntime) et de son couplage avec le moteur expert."""

import json
from pathlib import Path

import pytest

from app import config
from app.expert.diagnostic import diagnostiquer
from app.vision.classifieur import AnalyseFrottis, PredictionCellule
from tests.test_scenarios import patient

DEMO = Path(__file__).resolve().parent.parent / "data" / "demo"
modele_present = pytest.mark.skipif(
    not (config.CHEMIN_MODELE.exists() and config.CHEMIN_META_MODELE.exists() and DEMO.joinpath("scenario_A_sain").exists()),
    reason="modèle ONNX ou images de démo absents (étape 3 non terminée)",
)


# --- Calculs sans modèle -----------------------------------------------------

def test_indice_de_parasitemie():
    analyse = AnalyseFrottis([PredictionCellule("a", 0.9), PredictionCellule("b", 0.2),
                              PredictionCellule("c", 0.6), PredictionCellule("d", 0.05)])
    assert analyse.nb_parasitees == 2
    assert analyse.parasitemie == pytest.approx(50.0)
    assert analyse.confiance_moyenne == pytest.approx((0.9 + 0.8 + 0.6 + 0.95) / 4)


def test_aucune_image_aucun_fait():
    assert AnalyseFrottis().vers_faits() is None


# --- Tests avec le vrai modèle ----------------------------------------------

@pytest.fixture(scope="module")
def classifieur():
    from app.vision.classifieur import ClassifieurCellules
    return ClassifieurCellules()


def images_du_scenario(nom: str) -> tuple[list[Path], dict]:
    dossier = DEMO / nom
    return sorted(dossier.glob("*.png")), json.loads((dossier / "attendu.json").read_text(encoding="utf-8"))


@modele_present
@pytest.mark.parametrize("scenario", ["scenario_A_sain", "scenario_B_simple", "scenario_C_grave"])
def test_meme_resultat_qu_a_l_entrainement(classifieur, scenario):
    """Le prétraitement de l'application et le modèle ONNX donnent les mêmes probabilités
    que celles calculées sur Kaggle lors de l'évaluation (ONNX ou PyTorch)."""
    images, attendu = images_du_scenario(scenario)
    for prediction in classifieur.predire_lot(images):
        reference = attendu["fichiers"][prediction.nom]
        assert prediction.classe == reference["classe"]
        assert prediction.p_parasitee == pytest.approx(reference["p_parasitee"], abs=1e-3)


@modele_present
def test_entree_en_octets(classifieur):
    """Les images envoyées par le navigateur arrivent sous forme d'octets."""
    images, _ = images_du_scenario("scenario_C_grave")
    par_chemin = classifieur.predire(images[0])
    par_octets = classifieur.predire(images[0].read_bytes(), nom=images[0].name)
    assert par_octets.p_parasitee == pytest.approx(par_chemin.p_parasitee, abs=1e-6)


@modele_present
@pytest.mark.parametrize("scenario, clinique, attendue", [
    ("scenario_A_sain", {}, "O1"),
    ("scenario_B_simple", {"fievre_declaree": True, "temperature": 38.9, "frissons": True, "cephalees": True}, "O3"),
    ("scenario_C_grave", {"age": 3, "fievre_declaree": True, "temperature": 39.2, "convulsions_repetees": True}, "O4"),
])
def test_chaine_complete_images_et_clinique(classifieur, scenario, clinique, attendue):
    """Images -> CNN -> faits -> moteur -> orientation."""
    images, _ = images_du_scenario(scenario)
    analyse = classifieur.analyser(images)
    resultat = diagnostiquer(patient(**clinique), analyse.vers_faits())
    assert resultat["orientation"]["code"] == attendue
