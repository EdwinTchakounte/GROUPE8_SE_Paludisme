"""Génération du rapport patient (.txt) exporté depuis l'écran résultat."""

from datetime import datetime
from typing import Any

from app import config
from app.expert.regles import BaseDeRegles

LIGNE = "=" * 72
SOUS_LIGNE = "-" * 72


def _oui_non(valeur: Any) -> str:
    return {True: "oui", False: "non"}.get(valeur, str(valeur)) if isinstance(valeur, bool) else str(valeur)


def generer_rapport(
    base: BaseDeRegles,
    reponses: dict[str, Any],
    cnn: dict | None,
    diagnostic: dict,
    sections: dict[str, list[str]],
) -> str:
    """Construit un rapport texte lisible, à partir des réponses et du résultat du moteur."""
    o = diagnostic["orientation"]
    lignes = [
        LIGNE,
        f"{config.NOM_APPLICATION} : rapport d'aide à la décision",
        f"Généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')} ({config.GROUPE}, ENSPD)",
        LIGNE,
        "",
        f"AVERTISSEMENT : {config.AVERTISSEMENT}",
        "",
        "ORIENTATION PROPOSÉE",
        SOUS_LIGNE,
        f"{o['code'] or '?'} : {o['libelle']}",
        f"Certitude : {o['certitude']} %",
        "",
        "PROFIL DU PATIENT",
        SOUS_LIGNE,
    ]
    for nom in sections["profil"] + sections["fievre"]:
        if nom in reponses and reponses[nom] is not None:
            lignes.append(f"  {base.question(nom)} {_oui_non(reponses[nom])}")

    presents = [base.question(n) for n in sections["symptomes"] if reponses.get(n) is True]
    lignes += ["", "SYMPTÔMES PRÉSENTS", SOUS_LIGNE]
    lignes += [f"  - {q}" for q in presents] or ["  Aucun"]

    gravite = [base.question(n) for n in sections["gravite"] if reponses.get(n) is True]
    lignes += ["", "SIGNES DE GRAVITÉ", SOUS_LIGNE]
    lignes += [f"  - {q}" for q in gravite] or ["  Aucun signe de gravité signalé"]

    lignes += ["", "ANALYSE DES IMAGES (CNN)", SOUS_LIGNE]
    if cnn:
        lignes += [
            f"  Cellules analysées : {cnn.get('nb_cellules', '?')}",
            f"  Cellules classées parasitées : {cnn.get('nb_parasitees', '?')}",
            f"  Indice de parasitémie : {cnn['parasitemie']:.1f} % (approximation pédagogique)",
            f"  Confiance moyenne du réseau : {round(cnn['confiance'] * 100)} %",
        ]
    else:
        lignes.append("  Aucune image analysée (conclusion sur la clinique seule, certitude plus faible)")

    lignes += ["", "POURQUOI CETTE CONCLUSION ?", SOUS_LIGNE]
    lignes += [f"  {ligne}" for ligne in diagnostic["pourquoi"]] or ["  Pas d'orientation établie."]
    lignes += ["", "TRACE DU RAISONNEMENT (règles déclenchées, dans l'ordre)", SOUS_LIGNE]
    for etape in diagnostic["trace"]:
        lignes += [f"  {ligne}" for ligne in etape.splitlines()]
    lignes += ["", LIGNE, "Ce document n'est pas une prescription. Aucune posologie n'est fournie.", LIGNE, ""]
    return "\n".join(lignes)
