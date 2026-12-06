"""Tests de l'API web (ce que fait l'interface), y compris les scénarios A à D de bout en bout."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.serveur import application
from tests.test_scenarios import patient

client = TestClient(application)
DEMO = Path(__file__).resolve().parent.parent / "data" / "demo"


def envoyer_images(scenario: str) -> dict:
    fichiers = [("images", (f.name, f.read_bytes(), "image/png")) for f in sorted((DEMO / scenario).glob("*.png"))]
    reponse = client.post("/api/analyser-images", files=fichiers)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def cnn_depuis(analyse: dict) -> dict:
    return {k: analyse[k] for k in ("parasitemie", "confiance", "nb_cellules", "nb_parasitees")}


def test_formulaire_vient_de_la_base_de_regles():
    sections = client.get("/api/formulaire").json()
    assert {"profil", "fievre", "symptomes", "gravite"} <= sections.keys()
    assert len(sections["gravite"]) == 10
    assert all(f["question"].endswith("?") for f in sections["symptomes"])


def test_analyse_images_scenario_b():
    analyse = envoyer_images("scenario_B_simple")
    assert analyse["nb_cellules"] == 10
    assert analyse["nb_parasitees"] == 2
    assert analyse["parasitemie"] == 20.0


@pytest.mark.parametrize("scenario, clinique, attendue", [
    ("scenario_A_sain", {}, "O1"),
    ("scenario_B_simple", {"fievre_declaree": True, "temperature": 38.9, "frissons": True, "cephalees": True}, "O3"),
    ("scenario_C_grave", {"age": 3, "fievre_declaree": True, "temperature": 39.2, "convulsions_repetees": True}, "O4"),
    (None, {"fievre_declaree": True, "temperature": 38.5, "frissons": True}, "O2"),
])
def test_scenarios_de_bout_en_bout(scenario, clinique, attendue):
    cnn = cnn_depuis(envoyer_images(scenario)) if scenario else None
    resultat = client.post("/api/diagnostic", json={"reponses": patient(**clinique), "cnn": cnn}).json()
    assert resultat["orientation"]["code"] == attendue
    assert resultat["pourquoi"] and resultat["trace"]
    assert "_resultat" not in resultat


def test_reponse_mal_typee_refusee():
    reponse = client.post("/api/diagnostic", json={"reponses": patient(fievre_declaree="peut-être")})
    assert reponse.status_code == 422


def test_faits_inconnus_ou_derives_ignores():
    """Le navigateur ne peut pas imposer un fait dérivé (ex. orientation) ni un fait inconnu."""
    reponses = patient(orientation="O4", paludisme_grave_suspect=True, champ_bidon=1)
    resultat = client.post("/api/diagnostic", json={"reponses": reponses}).json()
    assert resultat["orientation"]["code"] == "O1"


def test_image_illisible():
    reponse = client.post("/api/analyser-images", files=[("images", ("faux.png", b"pas une image", "image/png"))])
    assert reponse.status_code == 422


def test_chainage_arriere_pas_a_pas():
    but = "paludisme_grave_suspect"
    reponses: dict = {}
    questions = []
    valeurs = {"troubles_conscience": False, "prostration": False, "convulsions_repetees": True,
               "temperature": 39.0, "fievre_declaree": True}
    for _ in range(20):
        etape = client.post("/api/chainage-arriere", json={"but": but, "reponses": reponses}).json()
        if etape["termine"]:
            break
        nom = etape["question"]["nom"]
        questions.append(nom)
        reponses[nom] = valeurs.get(nom, False)
    assert etape["termine"] and etape["etabli"]
    assert etape["certitude"] >= 60
    # Dans R11 (un parmi : conscience, prostration, convulsions), le moteur s'arrête aux convulsions.
    assert questions[:3] == ["troubles_conscience", "prostration", "convulsions_repetees"]
    # Il consulte ensuite les autres règles qui concluent signe_gravite (R12 à R14) pour cumuler les CF,
    # mais ne pose jamais de question sans rapport avec le but (symptômes non spécifiques, profil).
    assert not {"frissons", "cephalees", "sueurs", "age", "sexe"} & set(questions)


def test_chainage_arriere_but_inconnu():
    assert client.post("/api/chainage-arriere", json={"but": "orientation"}).status_code == 422


def test_rapport_texte():
    reponse = client.post("/api/rapport", json={
        "reponses": patient(fievre_declaree=True, temperature=38.5, frissons=True), "cnn": None})
    assert reponse.status_code == 200
    assert "attachment" in reponse.headers["content-disposition"]
    texte = reponse.text
    assert "O2" in texte and "AVERTISSEMENT" in texte and "Aucune image analysée" in texte
    assert "\u2014" not in texte  # pas de tiret cadratin (convention du projet)


def test_page_et_ressources_statiques():
    page = client.get("/").text
    assert "Outil pédagogique d'aide à la décision" in page
    assert client.get("/js/app.js").status_code == 200
    assert client.get("/css/style.css").status_code == 200
    assert "http" not in page.replace("http-equiv", "")  # aucune ressource externe (hors ligne)


def test_signe_de_vie():
    application.state.dernier_signe_de_vie = None
    assert client.post("/api/signe-de-vie").json() == {"ok": True}
    assert application.state.dernier_signe_de_vie is not None
