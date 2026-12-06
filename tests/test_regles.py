"""Tests du chargement et de la validation des règles."""

import json

import pytest

from app.expert.faits import BaseDeFaits
from app.expert.regles import ErreurBaseDeRegles, Premisse, charger_regles, construire_base


def regle(**modifs):
    """Une règle valide minimale, que chaque test peut modifier."""
    base = {
        "id": "R01",
        "description": "test",
        "si": [{"fait": "a", "op": "==", "valeur": True}],
        "alors": {"fait": "b", "valeur": True},
        "cf": 0.5,
        "source": "test",
    }
    base.update(modifs)
    return base


def test_regle_valide():
    base = construire_base({"regles": [regle()]})
    assert base.regles[0].id == "R01"
    assert base.est_derive("b") and not base.est_derive("a")


@pytest.mark.parametrize("champ", ["id", "description", "alors", "cf", "source"])
def test_champ_obligatoire_manquant(champ):
    brut = regle()
    del brut[champ]
    with pytest.raises(ErreurBaseDeRegles, match=champ):
        construire_base({"regles": [brut]})


def test_operateur_inconnu():
    with pytest.raises(ErreurBaseDeRegles, match="opérateur inconnu"):
        construire_base({"regles": [regle(si=[{"fait": "a", "op": "=~", "valeur": 1}])]})


def test_cf_hors_bornes():
    with pytest.raises(ErreurBaseDeRegles, match="CF"):
        construire_base({"regles": [regle(cf=1.5)]})


def test_regle_sans_premisse():
    with pytest.raises(ErreurBaseDeRegles, match="au moins une prémisse"):
        construire_base({"regles": [regle(si=[])]})


def test_identifiant_en_double():
    with pytest.raises(ErreurBaseDeRegles, match="double"):
        construire_base({"regles": [regle(), regle()]})


def test_fait_non_declare():
    donnees = {"faits": {"a": {"question": "A ?"}}, "regles": [regle()]}
    with pytest.raises(ErreurBaseDeRegles, match="« b » non déclaré"):
        construire_base(donnees)


def test_chargement_fichier(tmp_path):
    chemin = tmp_path / "regles.json"
    chemin.write_text(json.dumps({"regles": [regle()]}), encoding="utf-8")
    assert len(charger_regles(chemin).regles) == 1


def test_fichier_json_invalide(tmp_path):
    chemin = tmp_path / "regles.json"
    chemin.write_text("{ pas du json", encoding="utf-8")
    with pytest.raises(ErreurBaseDeRegles, match="JSON invalide"):
        charger_regles(chemin)


@pytest.mark.parametrize("op, valeur, attendu", [
    ("==", 38, True), ("!=", 38, False), (">", 37, True), (">=", 38, True),
    ("<", 38, False), ("<=", 38, True), ("in", [37, 38], True),
])
def test_operateurs(op, valeur, attendu):
    assert Premisse("t", op, valeur).comparer(38) is attendu


def test_premisse_fait_inconnu_ou_trop_incertain():
    faits = BaseDeFaits()
    assert Premisse("x", "==", True).evaluer(faits) is None
    faits.ajouter("x", True, cf=0.1)  # sous le seuil de 0.2
    assert Premisse("x", "==", True).evaluer(faits) is None


def test_comparaison_types_incompatibles_est_fausse():
    assert Premisse("t", ">", 37.5).comparer("abc") is False


def test_type_de_valeur_incoherent():
    donnees = {"faits": {"a": {"type": "nombre"}, "b": {}}, "regles": [regle()]}
    with pytest.raises(ErreurBaseDeRegles, match="type « nombre »"):
        construire_base(donnees)


def test_orientation_non_decrite():
    donnees = {
        "faits": {"a": {}, "orientation": {"type": "texte"}},
        "orientations": {"O1": {"libelle": "x"}},
        "regles": [regle(alors={"fait": "orientation", "valeur": "O9"})],
    }
    with pytest.raises(ErreurBaseDeRegles, match="O9"):
        construire_base(donnees)
