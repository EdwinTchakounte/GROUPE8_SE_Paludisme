"""Moteur d'inférence de DiagPalu, écrit par le Groupe 8 (sans librairie de système expert).

Deux modes de raisonnement :

1. Chaînage avant (mode par défaut, guidé par les données)
   On part des faits connus et on déclenche les règles jusqu'à saturation :
     tant qu'il existe des règles applicables :
         - ensemble de conflits = règles non encore déclenchées dont les prémisses sont vraies
         - résolution du conflit : priorité la plus haute, puis ordre dans le fichier
         - on déclenche UNE règle : sa conclusion est ajoutée à la base de faits
   Chaque règle ne se déclenche qu'une fois (principe de réfraction).

2. Chaînage arrière (mode démonstration, guidé par le but)
   On part d'une hypothèse (ex. « paludisme_grave_suspect = vrai ») et on remonte les règles
   qui peuvent la conclure. Pour chaque prémisse inconnue :
     - si une règle peut l'établir, on l'établit récursivement (sous-but) ;
     - sinon, on pose la question à l'utilisateur.
   Si la réponse n'est pas encore disponible, le moteur s'arrête et renvoie la question à poser.
"""

from dataclasses import dataclass, field
from typing import Any, Callable

from app.expert.certitude import cf_conclusion, cf_conjonction, cf_disjonction
from app.expert.faits import ORIGINE_UTILISATEUR, BaseDeFaits
from app.expert.regles import BaseDeRegles, Regle

# Fonction fournie par l'interface : reçoit le nom d'un fait et renvoie sa valeur,
# ou None si la réponse n'est pas encore connue.
FonctionQuestion = Callable[[str], Any]


@dataclass
class EtapeTrace:
    """Une ligne de la trace : une règle déclenchée, avec ce qu'elle a utilisé et produit."""

    numero: int
    regle_id: str
    description: str
    faits_utilises: list[tuple[str, Any, float]]  # (nom, valeur, CF)
    conclusion: tuple[str, Any]                    # (nom, valeur)
    cf_apporte: float                              # CF apporté par cette règle seule
    cf_resultant: float                            # CF du fait après combinaison


@dataclass
class ResultatInference:
    """Résultat d'un raisonnement : la base de faits finale et la trace des règles déclenchées."""

    faits: BaseDeFaits
    trace: list[EtapeTrace] = field(default_factory=list)
    but: str | None = None
    question_en_attente: str | None = None  # chaînage arrière : fait à demander à l'utilisateur

    @property
    def termine(self) -> bool:
        return self.question_en_attente is None

    def cf(self, nom_fait: str) -> float:
        return self.faits.cf(nom_fait)


class _QuestionEnAttente(Exception):
    """Interruption interne du chaînage arrière quand il manque une réponse."""

    def __init__(self, nom_fait: str) -> None:
        super().__init__(nom_fait)
        self.nom_fait = nom_fait


class MoteurInference:
    """Applique une base de règles à une base de faits."""

    def __init__(self, base_regles: BaseDeRegles) -> None:
        self.base_regles = base_regles

    # ------------------------------------------------------------------
    # Briques communes aux deux modes
    # ------------------------------------------------------------------

    @staticmethod
    def evaluer_premisses(regle: Regle, faits: BaseDeFaits) -> float | None:
        """Renvoie le CF des prémisses de la règle si elles sont satisfaites, sinon None.

        - « si »          : TOUTES les prémisses doivent être vraies (ET, on prend le minimum)
        - « si_un_parmi » : AU MOINS UNE prémisse doit être vraie (OU, on prend le maximum)
        """
        cfs_et = [p.evaluer(faits) for p in regle.si]
        if any(cf is None for cf in cfs_et):
            return None

        cfs_ou = [cf for cf in (p.evaluer(faits) for p in regle.si_un_parmi) if cf is not None]
        if regle.si_un_parmi and not cfs_ou:
            return None

        parties = []
        if cfs_et:
            parties.append(cf_conjonction(cfs_et))
        if cfs_ou:
            parties.append(cf_disjonction(cfs_ou))
        return cf_conjonction(parties)

    @staticmethod
    def _cle_priorite(regle: Regle) -> tuple[int, int]:
        """Ordre de résolution des conflits : priorité décroissante, puis rang dans le fichier."""
        return (-regle.priorite, regle.rang)

    def _declencher(self, regle: Regle, cf_premisses: float, faits: BaseDeFaits, trace: list[EtapeTrace]) -> None:
        """Déclenche une règle : ajoute sa conclusion à la base de faits et l'enregistre dans la trace."""
        cf_apporte = cf_conclusion(regle.cf, cf_premisses)
        # Faits réellement utilisés : toutes les prémisses du ET, et seulement celles du OU qui sont vraies
        # (inutile d'expliquer « coma = non » quand c'est « convulsions = oui » qui a déclenché la règle).
        noms = [p.fait for p in regle.si] + [p.fait for p in regle.si_un_parmi if p.evaluer(faits) is not None]
        faits_utilises = []
        for nom in dict.fromkeys(noms):  # sans doublon, ordre conservé
            fait = faits.obtenir(nom)
            if fait is not None:
                faits_utilises.append((nom, fait.valeur, fait.cf))

        fait_conclu = faits.ajouter(regle.conclusion_fait, regle.conclusion_valeur, cf_apporte, regle.id)
        trace.append(EtapeTrace(
            numero=len(trace) + 1,
            regle_id=regle.id,
            description=regle.description,
            faits_utilises=faits_utilises,
            conclusion=(regle.conclusion_fait, regle.conclusion_valeur),
            cf_apporte=cf_apporte,
            cf_resultant=fait_conclu.cf,
        ))

    # ------------------------------------------------------------------
    # Chaînage avant
    # ------------------------------------------------------------------

    def chainage_avant(self, faits: BaseDeFaits) -> ResultatInference:
        """Sature la base de faits : déclenche les règles tant que c'est possible."""
        trace: list[EtapeTrace] = []
        deja_declenchees: set[str] = set()

        while True:
            # 1. Filtrage : construire l'ensemble de conflits
            conflits = []
            for regle in self.base_regles.regles:
                if regle.id in deja_declenchees:
                    continue
                cf_premisses = self.evaluer_premisses(regle, faits)
                if cf_premisses is not None:
                    conflits.append((regle, cf_premisses))

            # 2. Plus aucune règle applicable : la base est saturée
            if not conflits:
                break

            # 3. Résolution du conflit puis déclenchement d'une seule règle
            regle, cf_premisses = min(conflits, key=lambda c: self._cle_priorite(c[0]))
            self._declencher(regle, cf_premisses, faits, trace)
            deja_declenchees.add(regle.id)

        return ResultatInference(faits, trace)

    # ------------------------------------------------------------------
    # Chaînage arrière
    # ------------------------------------------------------------------

    def chainage_arriere(
        self,
        but: str,
        faits: BaseDeFaits,
        demander: FonctionQuestion | None = None,
    ) -> ResultatInference:
        """Cherche à établir le fait `but` en remontant les règles.

        `demander(nom_fait)` est appelée pour chaque fait non dérivable encore inconnu.
        Si elle renvoie None (réponse pas encore connue), le raisonnement s'arrête et
        le résultat contient `question_en_attente` : l'interface pose la question puis relance.
        """
        demander = demander or (lambda nom: None)
        trace: list[EtapeTrace] = []
        deja_declenchees: set[str] = set()
        etablis: set[str] = set()   # sous-buts déjà traités
        en_cours: set[str] = set()  # sous-buts en cours (protection contre les cycles)

        def etablir(nom_fait: str) -> None:
            """Essaie d'établir un fait : par les règles s'il est dérivé, sinon en le demandant."""
            if nom_fait in etablis or nom_fait in en_cours:
                return
            regles = sorted(self.base_regles.regles_concluant(nom_fait), key=self._cle_priorite)

            if not regles:
                # Fait de base : on le demande à l'utilisateur s'il est inconnu.
                if not faits.contient(nom_fait):
                    reponse = demander(nom_fait)
                    if reponse is None:
                        raise _QuestionEnAttente(nom_fait)
                    faits.ajouter(nom_fait, reponse, 1.0, ORIGINE_UTILISATEUR)
                etablis.add(nom_fait)
                return

            en_cours.add(nom_fait)
            for regle in regles:
                if regle.id not in deja_declenchees and preuves_regle(regle):
                    cf_premisses = self.evaluer_premisses(regle, faits)
                    if cf_premisses is not None:
                        self._declencher(regle, cf_premisses, faits, trace)
                        deja_declenchees.add(regle.id)
            en_cours.discard(nom_fait)
            etablis.add(nom_fait)

        def preuves_regle(regle: Regle) -> bool:
            """Établit les prémisses d'une règle une par une, en s'arrêtant dès que c'est perdu
            (on ne pose pas de question inutile)."""
            for premisse in regle.si:
                etablir(premisse.fait)
                if premisse.evaluer(faits) is None:
                    return False
            if regle.si_un_parmi:
                for premisse in regle.si_un_parmi:
                    etablir(premisse.fait)
                    if premisse.evaluer(faits) is not None:
                        return True
                return False
            return True

        resultat = ResultatInference(faits, trace, but=but)
        try:
            etablir(but)
        except _QuestionEnAttente as attente:
            resultat.question_en_attente = attente.nom_fait
        return resultat
