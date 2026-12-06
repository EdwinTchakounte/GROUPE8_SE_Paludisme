"""Chargement et validation de la base de règles (fichier JSON).

Format du fichier :
{
  "faits": {
    "fievre": {"question": "Le patient a-t-il de la fièvre ?", "type": "booleen"},
    ...
  },
  "regles": [
    {
      "id": "R03",
      "description": "Une fièvre avec frissons en zone d'endémie évoque un paludisme",
      "si": [{"fait": "fievre", "op": "==", "valeur": true}, ...],
      "si_un_parmi": [...],            (facultatif : au moins une prémisse vraie)
      "alors": {"fait": "suspicion_paludisme", "valeur": true},
      "cf": 0.6,
      "priorite": 0,                   (facultatif : plus grand = déclenchée en premier)
      "source": "OMS, ..."
    }
  ]
}

Toute la connaissance médicale est dans ce fichier : le moteur ne fait que l'appliquer.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.expert.faits import BaseDeFaits, Fait
from app.expert.certitude import SEUIL_ACTIVATION

OPERATEURS = ("==", "!=", ">", ">=", "<", "<=", "in")
TYPES_DE_FAITS = ("booleen", "nombre", "texte")


class ErreurBaseDeRegles(ValueError):
    """Levée quand le fichier de règles est mal formé (message explicite en français)."""


@dataclass
class Premisse:
    """Une condition élémentaire : <fait> <op> <valeur>, par exemple temperature >= 37.5."""

    fait: str
    op: str
    valeur: Any

    def comparer(self, valeur_du_fait: Any) -> bool:
        """Applique l'opérateur à la valeur connue du fait."""
        try:
            if self.op == "==":
                return valeur_du_fait == self.valeur
            if self.op == "!=":
                return valeur_du_fait != self.valeur
            if self.op == ">":
                return valeur_du_fait > self.valeur
            if self.op == ">=":
                return valeur_du_fait >= self.valeur
            if self.op == "<":
                return valeur_du_fait < self.valeur
            if self.op == "<=":
                return valeur_du_fait <= self.valeur
            if self.op == "in":
                return valeur_du_fait in self.valeur
        except TypeError:
            # Comparaison impossible (ex. texte > nombre) : la prémisse est fausse.
            return False
        return False

    def evaluer(self, faits: BaseDeFaits) -> float | None:
        """Renvoie le CF de la prémisse si elle est satisfaite, sinon None.

        Une prémisse est satisfaite si le fait est connu, si la comparaison est vraie
        et si le fait est suffisamment certain (CF >= seuil d'activation).
        """
        fait: Fait | None = faits.obtenir(self.fait)
        if fait is None or fait.cf < SEUIL_ACTIVATION:
            return None
        return fait.cf if self.comparer(fait.valeur) else None

    def __str__(self) -> str:
        return f"{self.fait} {self.op} {json.dumps(self.valeur, ensure_ascii=False)}"


@dataclass
class Regle:
    """Une règle de production : SI prémisses ALORS conclusion (avec un CF)."""

    id: str
    description: str
    si: list[Premisse]
    si_un_parmi: list[Premisse]
    conclusion_fait: str
    conclusion_valeur: Any
    cf: float
    source: str
    priorite: int = 0
    rang: int = 0  # position dans le fichier, sert à départager les conflits
    famille: str = ""

    def faits_utilises(self) -> list[str]:
        return [p.fait for p in self.si + self.si_un_parmi]


@dataclass
class BaseDeRegles:
    """L'ensemble des règles et le vocabulaire des faits connus."""

    regles: list[Regle]
    faits_declares: dict[str, dict] = field(default_factory=dict)
    orientations: dict[str, dict] = field(default_factory=dict)

    def regles_concluant(self, nom_fait: str) -> list[Regle]:
        """Règles dont la conclusion porte sur ce fait (utile au chaînage arrière)."""
        return [r for r in self.regles if r.conclusion_fait == nom_fait]

    def est_derive(self, nom_fait: str) -> bool:
        """Un fait dérivé est conclu par au moins une règle : on ne le demande pas à l'utilisateur."""
        return any(r.conclusion_fait == nom_fait for r in self.regles)

    def question(self, nom_fait: str) -> str:
        """Texte de la question à poser à l'utilisateur pour ce fait."""
        return self.faits_declares.get(nom_fait, {}).get("question", f"Valeur de « {nom_fait} » ?")

    def libelle(self, nom_fait: str) -> str:
        """Nom lisible d'un fait (libellé, sinon question, sinon nom technique)."""
        declaration = self.faits_declares.get(nom_fait, {})
        return declaration.get("libelle") or declaration.get("question") or nom_fait

    def type_du_fait(self, nom_fait: str) -> str:
        return self.faits_declares.get(nom_fait, {}).get("type", "booleen")

    def obtenir(self, identifiant: str) -> Regle | None:
        return next((r for r in self.regles if r.id == identifiant), None)


# ---------------------------------------------------------------------------
# Validation et construction
# ---------------------------------------------------------------------------

def _lire_premisses(brut: Any, id_regle: str, cle: str) -> list[Premisse]:
    """Vérifie et convertit une liste de prémisses JSON."""
    if brut is None:
        return []
    if not isinstance(brut, list):
        raise ErreurBaseDeRegles(f"{id_regle} : « {cle} » doit être une liste.")
    premisses = []
    for i, p in enumerate(brut, start=1):
        if not isinstance(p, dict) or not {"fait", "op", "valeur"} <= p.keys():
            raise ErreurBaseDeRegles(f"{id_regle} : la prémisse {i} de « {cle} » doit avoir fait, op et valeur.")
        if p["op"] not in OPERATEURS:
            raise ErreurBaseDeRegles(f"{id_regle} : opérateur inconnu « {p['op']} » (autorisés : {', '.join(OPERATEURS)}).")
        if p["op"] == "in" and not isinstance(p["valeur"], list):
            raise ErreurBaseDeRegles(f"{id_regle} : l'opérateur « in » attend une liste de valeurs.")
        premisses.append(Premisse(p["fait"], p["op"], p["valeur"]))
    return premisses


def _lire_regle(brut: dict, rang: int) -> Regle:
    """Vérifie qu'une règle JSON est bien formée et la convertit en objet Regle."""
    id_regle = brut.get("id", f"règle n°{rang + 1}")
    for cle in ("id", "description", "alors", "cf", "source"):
        if cle not in brut:
            raise ErreurBaseDeRegles(f"{id_regle} : champ obligatoire « {cle} » manquant.")

    si = _lire_premisses(brut.get("si"), id_regle, "si")
    si_un_parmi = _lire_premisses(brut.get("si_un_parmi"), id_regle, "si_un_parmi")
    if not si and not si_un_parmi:
        raise ErreurBaseDeRegles(f"{id_regle} : une règle doit avoir au moins une prémisse (« si » ou « si_un_parmi »).")

    alors = brut["alors"]
    if not isinstance(alors, dict) or not {"fait", "valeur"} <= alors.keys():
        raise ErreurBaseDeRegles(f"{id_regle} : « alors » doit contenir fait et valeur.")

    cf = brut["cf"]
    if not isinstance(cf, (int, float)) or isinstance(cf, bool) or not -1 <= cf <= 1:
        raise ErreurBaseDeRegles(f"{id_regle} : le CF doit être un nombre entre -1 et 1.")

    return Regle(
        id=brut["id"],
        description=brut["description"],
        si=si,
        si_un_parmi=si_un_parmi,
        conclusion_fait=alors["fait"],
        conclusion_valeur=alors["valeur"],
        cf=float(cf),
        source=brut["source"],
        priorite=int(brut.get("priorite", 0)),
        rang=rang,
        famille=brut.get("famille", ""),
    )


def _valeur_compatible(valeur: Any, type_fait: str) -> bool:
    """Vérifie qu'une valeur de règle a le bon type pour le fait (ex. pas de « oui » pour un nombre)."""
    if type_fait == "booleen":
        return isinstance(valeur, bool)
    if type_fait == "nombre":
        return isinstance(valeur, (int, float)) and not isinstance(valeur, bool)
    return isinstance(valeur, str)


def construire_base(donnees: dict) -> BaseDeRegles:
    """Construit et valide une base de règles à partir du contenu JSON déjà lu."""
    if not isinstance(donnees, dict) or not isinstance(donnees.get("regles"), list):
        raise ErreurBaseDeRegles("Le fichier doit contenir une liste « regles ».")

    faits_declares = donnees.get("faits", {})
    for nom, description in faits_declares.items():
        if description.get("type", "booleen") not in TYPES_DE_FAITS:
            raise ErreurBaseDeRegles(f"Fait « {nom} » : type inconnu (autorisés : {', '.join(TYPES_DE_FAITS)}).")

    regles = [_lire_regle(brut, rang) for rang, brut in enumerate(donnees["regles"])]

    # Identifiants uniques
    vus: set[str] = set()
    for r in regles:
        if r.id in vus:
            raise ErreurBaseDeRegles(f"Identifiant de règle en double : {r.id}.")
        vus.add(r.id)

    # Si un vocabulaire est déclaré, chaque fait utilisé doit y figurer.
    if faits_declares:
        for r in regles:
            for nom in r.faits_utilises() + [r.conclusion_fait]:
                if nom not in faits_declares:
                    raise ErreurBaseDeRegles(f"{r.id} : fait « {nom} » non déclaré dans la section « faits ».")
            # Cohérence des types : valeur comparée et valeur conclue
            for p in r.si + r.si_un_parmi:
                type_fait = faits_declares[p.fait].get("type", "booleen")
                valeurs = p.valeur if p.op == "in" else [p.valeur]
                if not all(_valeur_compatible(v, type_fait) for v in valeurs):
                    raise ErreurBaseDeRegles(f"{r.id} : la valeur {p.valeur!r} ne correspond pas au type « {type_fait} » du fait « {p.fait} ».")
            type_conclusion = faits_declares[r.conclusion_fait].get("type", "booleen")
            if not _valeur_compatible(r.conclusion_valeur, type_conclusion):
                raise ErreurBaseDeRegles(f"{r.id} : la conclusion {r.conclusion_valeur!r} ne correspond pas au type du fait « {r.conclusion_fait} ».")

    # Les orientations conclues doivent être décrites dans la section « orientations ».
    orientations = donnees.get("orientations", {})
    if orientations:
        for r in regles:
            if r.conclusion_fait == "orientation" and r.conclusion_valeur not in orientations:
                raise ErreurBaseDeRegles(f"{r.id} : orientation « {r.conclusion_valeur} » non décrite dans « orientations ».")

    return BaseDeRegles(regles, faits_declares, orientations)


def charger_regles(chemin: Path) -> BaseDeRegles:
    """Lit le fichier JSON de règles et renvoie une base validée."""
    try:
        donnees = json.loads(Path(chemin).read_text(encoding="utf-8"))
    except json.JSONDecodeError as erreur:
        raise ErreurBaseDeRegles(f"JSON invalide dans {Path(chemin).name} : {erreur}") from erreur
    return construire_base(donnees)
