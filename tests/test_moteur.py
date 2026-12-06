"""Tests du moteur d'inférence (chaînage avant et arrière) et des explications.

On utilise une petite base de règles de test, indépendante de la vraie base clinique.
"""

import pytest

from app.expert.explication import comment, formater_trace, pourquoi
from app.expert.faits import BaseDeFaits
from app.expert.moteur import MoteurInference
from app.expert.regles import construire_base

BASE_TEST = {
    "faits": {
        "temperature": {"question": "Température (°C) ?", "type": "nombre"},
        "fievre_declaree": {"question": "Fièvre déclarée ?"},
        "frissons": {"question": "Frissons ?"},
        "zone_endemie": {"question": "Zone d'endémie ?"},
        "convulsions": {"question": "Convulsions ?"},
        "age": {"question": "Âge ?", "type": "nombre"},
        "fievre_confirmee": {},
        "suspicion": {},
        "grave": {},
        "vulnerable": {},
    },
    "regles": [
        {"id": "T1", "description": "Température élevée ou fièvre déclarée",
         "si_un_parmi": [{"fait": "temperature", "op": ">=", "valeur": 37.5},
                         {"fait": "fievre_declaree", "op": "==", "valeur": True}],
         "alors": {"fait": "fievre_confirmee", "valeur": True}, "cf": 1.0, "source": "test"},
        {"id": "T2", "description": "Fièvre et frissons en zone d'endémie",
         "si": [{"fait": "fievre_confirmee", "op": "==", "valeur": True},
                {"fait": "frissons", "op": "==", "valeur": True},
                {"fait": "zone_endemie", "op": "==", "valeur": True}],
         "alors": {"fait": "suspicion", "valeur": True}, "cf": 0.6, "source": "test"},
        {"id": "T3", "description": "Fièvre en zone d'endémie",
         "si": [{"fait": "fievre_confirmee", "op": "==", "valeur": True},
                {"fait": "zone_endemie", "op": "==", "valeur": True}],
         "alors": {"fait": "suspicion", "valeur": True}, "cf": 0.5, "source": "test"},
        {"id": "T4", "description": "Hors zone d'endémie, la suspicion baisse",
         "si": [{"fait": "zone_endemie", "op": "==", "valeur": False}],
         "alors": {"fait": "suspicion", "valeur": True}, "cf": -0.4, "source": "test"},
        {"id": "T5", "description": "Convulsions : signe de gravité", "priorite": 10,
         "si": [{"fait": "convulsions", "op": "==", "valeur": True}],
         "alors": {"fait": "grave", "valeur": True}, "cf": 0.9, "source": "test"},
        {"id": "T6", "description": "Enfant de moins de 5 ans",
         "si": [{"fait": "age", "op": "<", "valeur": 5}],
         "alors": {"fait": "vulnerable", "valeur": True}, "cf": 1.0, "source": "test"},
    ],
}


@pytest.fixture
def moteur() -> MoteurInference:
    return MoteurInference(construire_base(BASE_TEST))


# ----------------------------------------------------------------------
# Chaînage avant
# ----------------------------------------------------------------------

def test_chainage_avant_enchaine_les_regles(moteur):
    faits = BaseDeFaits.depuis_dictionnaire(
        {"temperature": 38.9, "frissons": True, "zone_endemie": True})
    resultat = moteur.chainage_avant(faits)

    ids = [e.regle_id for e in resultat.trace]
    assert ids == ["T1", "T2", "T3"]          # T1 d'abord : T2 et T3 en dépendent
    # T2 apporte 0.6, T3 apporte 0.5 : 0.6 + 0.5 x 0.4 = 0.8
    assert resultat.cf("suspicion") == pytest.approx(0.8)


def test_disjonction_un_seul_suffit(moteur):
    faits = BaseDeFaits.depuis_dictionnaire({"fievre_declaree": True})
    resultat = moteur.chainage_avant(faits)
    assert resultat.faits.valeur("fievre_confirmee") is True


def test_aucune_regle_applicable(moteur):
    resultat = moteur.chainage_avant(BaseDeFaits.depuis_dictionnaire({"temperature": 36.8}))
    assert resultat.trace == []
    assert resultat.cf("suspicion") == 0.0


def test_cf_negatif_diminue_la_suspicion(moteur):
    faits = BaseDeFaits.depuis_dictionnaire({"temperature": 39, "zone_endemie": False})
    resultat = moteur.chainage_avant(faits)
    assert resultat.cf("suspicion") == pytest.approx(-0.4)


def test_priorite_resout_le_conflit(moteur):
    """T5 (priorité 10) passe avant T1 et T6 même si elle est plus loin dans le fichier."""
    faits = BaseDeFaits.depuis_dictionnaire({"convulsions": True, "temperature": 39, "age": 3})
    resultat = moteur.chainage_avant(faits)
    assert resultat.trace[0].regle_id == "T5"
    assert [e.regle_id for e in resultat.trace[1:]] == ["T1", "T6"]


def test_refraction_chaque_regle_une_seule_fois(moteur):
    faits = BaseDeFaits.depuis_dictionnaire({"temperature": 39, "frissons": True, "zone_endemie": True})
    ids = [e.regle_id for e in moteur.chainage_avant(faits).trace]
    assert len(ids) == len(set(ids))


def test_cf_des_premisses_se_propage():
    """Une prémisse incertaine (CF 0.5) affaiblit la conclusion : 0.8 x 0.5 = 0.4."""
    base = construire_base({"regles": [
        {"id": "X", "description": "x", "si": [{"fait": "parasites_vus", "op": "==", "valeur": True}],
         "alors": {"fait": "confirme", "valeur": True}, "cf": 0.8, "source": "test"}]})
    faits = BaseDeFaits()
    faits.ajouter("parasites_vus", True, cf=0.5, origine="cnn")
    resultat = MoteurInference(base).chainage_avant(faits)
    assert resultat.cf("confirme") == pytest.approx(0.4)


# ----------------------------------------------------------------------
# Chaînage arrière
# ----------------------------------------------------------------------

def test_chainage_arriere_pose_les_questions(moteur):
    reponses = {"temperature": 39, "frissons": True, "zone_endemie": True}
    questions_posees = []

    def demander(nom):
        questions_posees.append(nom)
        return reponses.get(nom)

    resultat = moteur.chainage_arriere("suspicion", BaseDeFaits(), demander)
    assert resultat.termine
    assert resultat.cf("suspicion") == pytest.approx(0.8)
    assert questions_posees == ["temperature", "frissons", "zone_endemie"]


def test_chainage_arriere_sans_question_inutile(moteur):
    """Si la fièvre est absente, inutile de demander les frissons ni la zone d'endémie (pour T2/T3)."""
    questions_posees = []

    def demander(nom):
        questions_posees.append(nom)
        return {"temperature": 36.5, "fievre_declaree": False, "zone_endemie": True}.get(nom)

    resultat = moteur.chainage_arriere("suspicion", BaseDeFaits(), demander)
    assert resultat.termine
    assert "frissons" not in questions_posees
    assert resultat.cf("suspicion") == 0.0


def test_chainage_arriere_interactif_question_en_attente(moteur):
    """Sans réponse disponible, le moteur s'arrête et indique la question à poser."""
    faits = BaseDeFaits.depuis_dictionnaire({"temperature": 39})
    resultat = moteur.chainage_arriere("suspicion", faits)
    assert not resultat.termine
    assert resultat.question_en_attente == "frissons"
    assert moteur.base_regles.question("frissons") == "Frissons ?"

    # L'interface pose la question, ajoute la réponse et relance depuis les réponses connues.
    faits = BaseDeFaits.depuis_dictionnaire({"temperature": 39, "frissons": True})
    resultat = moteur.chainage_arriere("suspicion", faits)
    assert resultat.question_en_attente == "zone_endemie"


def test_chainage_arriere_but_non_etabli(moteur):
    resultat = moteur.chainage_arriere("grave", BaseDeFaits(), lambda nom: False)
    assert resultat.termine
    assert resultat.faits.obtenir("grave") is None


# ----------------------------------------------------------------------
# Explications
# ----------------------------------------------------------------------

def test_explications(moteur):
    faits = BaseDeFaits.depuis_dictionnaire({"temperature": 38.9, "frissons": True, "zone_endemie": True})
    resultat = moteur.chainage_avant(faits)

    trace = formater_trace(resultat)
    assert len(trace) == 3 and trace[0].startswith("1. T1")

    reponse_comment = "\n".join(comment(resultat, "suspicion"))
    assert "T2" in reponse_comment and "T3" in reponse_comment

    assert "saisie de l'utilisateur" in "\n".join(comment(resultat, "frissons"))

    reponse_pourquoi = "\n".join(pourquoi(resultat, "suspicion"))
    assert "[T2]" in reponse_pourquoi and "[T1]" in reponse_pourquoi
    assert "temperature = 38.9 (100 %) : saisi par l'utilisateur" in reponse_pourquoi
