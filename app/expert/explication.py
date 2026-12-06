"""Module d'explication : rendre le raisonnement du moteur compréhensible.

Trois services :
- formater_trace()  : la liste ordonnée des règles déclenchées ;
- comment(fait)     : « Comment ce fait a-t-il été établi ? » (saisie, CNN ou règles) ;
- pourquoi(fait)    : « Pourquoi cette conclusion ? » : la chaîne complète des règles qui y mènent,
                      en remontant jusqu'aux faits saisis par l'utilisateur.
"""

from typing import Any

from app.expert.faits import ORIGINE_CNN, ORIGINE_UTILISATEUR
from app.expert.moteur import EtapeTrace, ResultatInference


def pourcentage(cf: float) -> str:
    """Affiche un CF sous forme de pourcentage lisible, ex. 0.72 -> « 72 % »."""
    return f"{round(cf * 100)} %"


def _valeur_lisible(valeur: Any) -> str:
    if valeur is True:
        return "oui"
    if valeur is False:
        return "non"
    return str(valeur)


def formater_etape(etape: EtapeTrace) -> str:
    """Une ligne de trace, ex. « 3. R05 : ... => suspicion_paludisme = oui (CF 54 %) »."""
    nom, valeur = etape.conclusion
    utilises = ", ".join(f"{n} = {_valeur_lisible(v)} ({pourcentage(c)})" for n, v, c in etape.faits_utilises)
    return (
        f"{etape.numero}. {etape.regle_id} : {etape.description}\n"
        f"   si {utilises}\n"
        f"   alors {nom} = {_valeur_lisible(valeur)} "
        f"(apport {pourcentage(etape.cf_apporte)}, total {pourcentage(etape.cf_resultant)})"
    )


def formater_trace(resultat: ResultatInference) -> list[str]:
    """Toute la trace, une entrée par règle déclenchée."""
    return [formater_etape(e) for e in resultat.trace]


def comment(resultat: ResultatInference, nom_fait: str) -> list[str]:
    """Explique l'origine d'un fait (réponse à « Comment ? »)."""
    fait = resultat.faits.obtenir(nom_fait)
    if fait is None:
        return [f"Le fait « {nom_fait} » n'a pas pu être établi."]

    lignes = [f"{nom_fait} = {_valeur_lisible(fait.valeur)} avec une certitude de {pourcentage(fait.cf)}, établi par :"]
    for origine in fait.origines:
        if origine == ORIGINE_UTILISATEUR:
            lignes.append("  - la saisie de l'utilisateur")
        elif origine == ORIGINE_CNN:
            lignes.append("  - l'analyse des images par le réseau de neurones (CNN)")
        else:
            etape = next((e for e in resultat.trace if e.regle_id == origine), None)
            if etape is not None:
                lignes.append(f"  - la règle {origine} : {etape.description} (apport {pourcentage(etape.cf_apporte)})")
    return lignes


def pourquoi(resultat: ResultatInference, nom_fait: str) -> list[str]:
    """Explique une conclusion en remontant la chaîne des règles (réponse à « Pourquoi ? »)."""
    lignes: list[str] = []
    deja_expliques: set[str] = set()

    def expliquer(nom: str, niveau: int) -> None:
        retrait = "  " * niveau
        fait = resultat.faits.obtenir(nom)
        if fait is None:
            lignes.append(f"{retrait}{nom} : inconnu")
            return
        entete = f"{retrait}{nom} = {_valeur_lisible(fait.valeur)} ({pourcentage(fait.cf)})"

        etapes = [e for e in resultat.trace if e.regle_id in fait.origines]
        if not etapes:
            source = "saisi par l'utilisateur" if ORIGINE_UTILISATEUR in fait.origines else "fourni par le CNN"
            lignes.append(f"{entete} : {source}")
            return
        if nom in deja_expliques:
            lignes.append(f"{entete} : déjà expliqué plus haut")
            return
        deja_expliques.add(nom)

        lignes.append(f"{entete} car :")
        for etape in etapes:
            lignes.append(f"{retrait}  [{etape.regle_id}] {etape.description}")
            for nom_utilise, _, _ in etape.faits_utilises:
                expliquer(nom_utilise, niveau + 2)

    expliquer(nom_fait, 0)
    return lignes
