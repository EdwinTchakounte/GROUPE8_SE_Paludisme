"""Scénarios A à D de docs/SPEC.md (section 7), sur la vraie base de règles clinique.

Le résultat du CNN est simulé par un indice de parasitémie fixé (confiance 0,95).
"""

import pytest

from app import config
from app.expert.diagnostic import ResultatCNN, diagnostiquer
from app.expert.regles import charger_regles

SIGNES_GRAVITE = [
    "troubles_conscience", "prostration", "convulsions_repetees", "detresse_respiratoire", "ictere",
    "urines_foncees", "saignements_anormaux", "paleur_intense", "vomissements_incoercibles", "etat_de_choc",
]
SYMPTOMES = ["frissons", "sueurs", "cephalees", "courbatures", "nausees_vomissements", "diarrhee", "perte_appetit"]


def patient(**reponses) -> dict:
    """Formulaire complet tel que l'interface l'enverra : tout est « non » par défaut."""
    base = {"age": 30, "sexe": "M", "enceinte": False, "zone_endemie": True,
            "fievre_declaree": False, "temperature_mesuree": True, "temperature": 36.8}
    base.update({s: False for s in SYMPTOMES + SIGNES_GRAVITE})
    base.update(reponses)
    return base


def cnn(nb_parasitees: int, nb_cellules: int = 10) -> ResultatCNN:
    return ResultatCNN(100 * nb_parasitees / nb_cellules, 0.95, nb_cellules, nb_parasitees)


def test_base_clinique_valide_et_taille():
    base = charger_regles(config.CHEMIN_REGLES)
    assert 20 <= len(base.regles) <= 32
    assert len({r.famille for r in base.regles}) == 6
    assert all(r.source for r in base.regles)


def test_scenario_A_sain():
    resultat = diagnostiquer(patient(), cnn(0))
    assert resultat["orientation"]["code"] == "O1"


def test_scenario_B_paludisme_simple():
    resultat = diagnostiquer(
        patient(fievre_declaree=True, temperature=38.9, frissons=True, cephalees=True), cnn(2))
    assert resultat["orientation"]["code"] == "O3"
    assert {"R06", "R19", "R21", "R25"} <= set(resultat["regles_declenchees"])


def test_scenario_C_paludisme_grave_enfant():
    resultat = diagnostiquer(
        patient(age=3, fievre_declaree=True, temperature=39.2, convulsions_repetees=True), cnn(6))
    assert resultat["orientation"]["code"] == "O4"
    assert resultat["orientation"]["certitude"] >= 90
    # Les règles de gravité (priorité 10) passent avant la suspicion clinique (priorité 0)
    ids = resultat["regles_declenchees"]
    assert ids.index("R11") < ids.index("R07")
    assert "R30" in ids  # renforcement chez l'enfant de moins de 5 ans


def test_scenario_D_clinique_seule():
    resultat = diagnostiquer(
        patient(fievre_declaree=True, temperature=38.5, frissons=True))
    assert resultat["orientation"]["code"] == "O2"


# --- Cas complémentaires (robustesse de la base) ---------------------------

def test_signe_de_gravite_sans_fievre_reste_une_urgence():
    assert diagnostiquer(patient(etat_de_choc=True))["orientation"]["code"] == "O4"


def test_frottis_negatif_avec_fievre_oriente_vers_autre_cause():
    resultat = diagnostiquer(patient(fievre_declaree=True, temperature=38.5), cnn(0))
    assert resultat["orientation"]["code"] == "O1"


def test_femme_enceinte_paludisme_simple_surveillance():
    resultat = diagnostiquer(
        patient(sexe="F", enceinte=True, fievre_declaree=True, temperature=38.2, frissons=True), cnn(3))
    assert resultat["orientation"]["code"] == "O3"
    assert "R31" in resultat["regles_declenchees"]


def test_absence_fievre_sans_images():
    resultat = diagnostiquer(patient(temperature_mesuree=False, temperature=None))
    assert resultat["orientation"]["code"] == "O1"


def test_explication_remonte_jusqu_aux_saisies():
    resultat = diagnostiquer(
        patient(fievre_declaree=True, temperature=38.9, frissons=True, cephalees=True), cnn(2))
    texte = "\n".join(resultat["pourquoi"])
    assert "[R25]" in texte and "[R21]" in texte and "[R19]" in texte
    assert "saisi par l'utilisateur" in texte and "fourni par le CNN" in texte


@pytest.mark.parametrize("nb", range(0, 11))
def test_toujours_une_orientation_avec_images(nb):
    """Quel que soit le résultat du CNN, un patient fébrile reçoit une orientation."""
    resultat = diagnostiquer(patient(fievre_declaree=True, temperature=38.5, frissons=True), cnn(nb))
    assert resultat["orientation"]["code"] in {"O1", "O3", "O4"}


def test_documentation_des_regles_a_jour():
    """docs/BASE_DE_REGLES.md doit être régénéré après toute modification de regles.json."""
    from scripts.generer_doc_regles import RACINE, generer
    attendu = generer(charger_regles(config.CHEMIN_REGLES))
    actuel = (RACINE / "docs" / "BASE_DE_REGLES.md").read_text(encoding="utf-8")
    assert actuel == attendu, "Lancer : python scripts/generer_doc_regles.py"
