"""Tests de l'étape 0 : configuration et squelette du serveur web."""

from fastapi.testclient import TestClient

from app import config
from app.serveur import application

client = TestClient(application)


def test_resource_path_relatif_a_la_racine():
    chemin = config.resource_path("app/config.py")
    assert chemin.is_absolute()
    assert chemin.exists()


def test_dossier_web_present():
    assert (config.CHEMIN_WEB / "index.html").exists()


def test_api_sante():
    reponse = client.get("/api/sante")
    assert reponse.status_code == 200
    assert reponse.json()["application"] == "DiagPalu"


def test_page_accueil_servie():
    reponse = client.get("/")
    assert reponse.status_code == 200
    assert "Outil pédagogique d'aide à la décision" in reponse.text


def test_quitter_sans_serveur_ne_plante_pas():
    reponse = client.post("/api/quitter")
    assert reponse.status_code == 200
