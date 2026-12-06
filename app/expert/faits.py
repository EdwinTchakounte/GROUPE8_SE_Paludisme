"""Base de faits du système expert.

Un fait est une information sur le patient, par exemple :
  fievre = True (CF 1.0, saisi par l'utilisateur)
  suspicion_paludisme = True (CF 0.72, établi par les règles R03 et R05)

Chaque fait garde la trace de son origine pour pouvoir répondre à la question
« Comment ce fait a-t-il été établi ? ».
"""

from dataclasses import dataclass, field
from typing import Any

from app.expert.certitude import combiner

# Origines possibles d'un fait qui ne vient pas d'une règle
ORIGINE_UTILISATEUR = "utilisateur"
ORIGINE_CNN = "cnn"


@dataclass
class Fait:
    """Un fait : un nom, une valeur, un facteur de certitude et ses origines."""

    nom: str
    valeur: Any
    cf: float = 1.0
    # Liste des origines : "utilisateur", "cnn" ou identifiants de règles ("R03", ...)
    origines: list[str] = field(default_factory=list)


class BaseDeFaits:
    """Mémoire de travail du moteur : l'ensemble des faits connus sur le patient."""

    def __init__(self) -> None:
        self._faits: dict[str, Fait] = {}

    def ajouter(self, nom: str, valeur: Any, cf: float = 1.0, origine: str = ORIGINE_UTILISATEUR) -> Fait:
        """Ajoute un fait, ou le met à jour s'il existe déjà.

        - Même valeur : les CF sont combinés (formule MYCIN), l'origine est ajoutée.
        - Valeur différente : on garde celle qui a le CF le plus élevé.
        """
        existant = self._faits.get(nom)
        if existant is None:
            fait = Fait(nom, valeur, cf, [origine])
            self._faits[nom] = fait
            return fait

        if existant.valeur == valeur:
            existant.cf = combiner(existant.cf, cf)
            existant.origines.append(origine)
        elif cf > existant.cf:
            self._faits[nom] = Fait(nom, valeur, cf, [origine])
        return self._faits[nom]

    def obtenir(self, nom: str) -> Fait | None:
        """Renvoie le fait de ce nom, ou None s'il est inconnu."""
        return self._faits.get(nom)

    def contient(self, nom: str) -> bool:
        return nom in self._faits

    def valeur(self, nom: str, defaut: Any = None) -> Any:
        fait = self._faits.get(nom)
        return defaut if fait is None else fait.valeur

    def cf(self, nom: str) -> float:
        """CF du fait, 0 s'il est inconnu (on ne sait rien)."""
        fait = self._faits.get(nom)
        return 0.0 if fait is None else fait.cf

    def tous(self) -> list[Fait]:
        """Tous les faits, dans l'ordre où ils ont été ajoutés."""
        return list(self._faits.values())

    def __len__(self) -> int:
        return len(self._faits)

    @classmethod
    def depuis_dictionnaire(cls, donnees: dict[str, Any], origine: str = ORIGINE_UTILISATEUR) -> "BaseDeFaits":
        """Crée une base à partir de réponses simples, par exemple {"fievre": True, "age": 3}.
        Ces faits sont certains (CF = 1)."""
        base = cls()
        for nom, valeur in donnees.items():
            base.ajouter(nom, valeur, 1.0, origine)
        return base
