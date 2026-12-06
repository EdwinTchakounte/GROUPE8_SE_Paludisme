"""Génère docs/BASE_DE_REGLES.md à partir de app/knowledge/regles.json (tableau pour le rapport).

Usage : python scripts/generer_doc_regles.py
"""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from app.expert.regles import BaseDeRegles, Premisse, charger_regles  # noqa: E402


def valeur(v) -> str:
    return {True: "oui", False: "non"}.get(v, str(v)) if isinstance(v, bool) else str(v)


def condition(p: Premisse) -> str:
    return f"{p.fait} {p.op} {valeur(p.valeur)}"


def premisses(r) -> str:
    morceaux = []
    if r.si:
        morceaux.append(" ET ".join(condition(p) for p in r.si))
    if r.si_un_parmi:
        morceaux.append("(" + " OU ".join(condition(p) for p in r.si_un_parmi) + ")")
    return " ET ".join(morceaux)


def generer(base: BaseDeRegles) -> str:
    lignes = [
        "# Base de règles de DiagPalu",
        "",
        "Document généré automatiquement par `scripts/generer_doc_regles.py` à partir de",
        "`app/knowledge/regles.json`. Ne pas modifier à la main.",
        "",
        f"**{len(base.regles)} règles**, réparties en {len({r.famille for r in base.regles})} familles. "
        "Les CF (facteurs de certitude) sont des estimations du groupe.",
        "Priorité : 20 = faits dérivés et lecture du CNN, 10 = gravité, 5 = urgence, 0 = autres "
        "(à priorité égale, l'ordre du fichier départage).",
        "",
        "## Orientations",
        "",
        "| Code | Orientation | Couleur |",
        "|---|---|---|",
    ]
    for code, o in base.orientations.items():
        lignes.append(f"| {code} | {o['libelle']} | {o['couleur']} |")

    familles = list(dict.fromkeys(r.famille for r in base.regles))
    for famille in familles:
        lignes += ["", f"## {famille}", "", "| Id | Description | SI | ALORS | CF | Prio. | Source |", "|---|---|---|---|---|---|---|"]
        for r in (r for r in base.regles if r.famille == famille):
            alors = f"{r.conclusion_fait} = {valeur(r.conclusion_valeur)}"
            lignes.append(f"| {r.id} | {r.description} | {premisses(r)} | {alors} | {r.cf:+.2f} | {r.priorite} | {r.source} |")

    lignes += ["", "## Vocabulaire des faits", "", "| Fait | Type | Saisi / dérivé | Question ou libellé |", "|---|---|---|---|"]
    for nom, d in base.faits_declares.items():
        nature = "dérivé" if base.est_derive(nom) else "saisi"
        lignes.append(f"| {nom} | {d.get('type', 'booleen')} | {nature} | {d.get('question') or d.get('libelle', '')} |")
    return "\n".join(lignes) + "\n"


if __name__ == "__main__":
    base = charger_regles(RACINE / "app" / "knowledge" / "regles.json")
    sortie = RACINE / "docs" / "BASE_DE_REGLES.md"
    sortie.write_text(generer(base), encoding="utf-8")
    print(f"{sortie.relative_to(RACINE)} généré ({len(base.regles)} règles).")
