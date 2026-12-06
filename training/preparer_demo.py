"""Prépare les images de démonstration à partir du jeu de TEST (jamais vu à l'entraînement).

Produit dans <sortie>/demo/ :
- cellules/saine/      : 100 images saines tirées au hasard dans le jeu de test
- cellules/parasitee/  : 100 images parasitées tirées au hasard dans le jeu de test
- scenario_A_sain/        : 10 saines
- scenario_B_simple/      : 8 saines + 2 parasitées
- scenario_C_grave/       : 4 saines + 6 parasitées
- scenario_D_clinique_seule/LISEZ-MOI.txt (pas d'image)
Chaque dossier de scénario contient attendu.json : la vérité et la probabilité donnée par le modèle ONNX
(sert aux tests de l'application pour vérifier que son prétraitement est identique).

Pour que la démo soit reproductible, les images des scénarios sont choisies parmi les images de test
que le CNN classe correctement (probabilité > 0,9 ou < 0,1). Ce choix est signalé dans le rapport :
les performances réelles sont celles de metrics.json, pas celles de la démo.

Utilisation : python training/preparer_demo.py --sortie training/outputs
"""

import argparse
import json
import random
import shutil
from pathlib import Path

GRAINE = 42
SCENARIOS = {
    "scenario_A_sain": (10, 0),
    "scenario_B_simple": (8, 2),
    "scenario_C_grave": (4, 6),
}


def preparer(sortie: Path, dossier_donnees: str | None, nb_par_classe: int = 100) -> None:
    decoupage = json.loads((sortie / "decoupage.json").read_text(encoding="utf-8"))
    dossier = Path(dossier_donnees or decoupage["dossier"])
    predictions = json.loads((sortie / "predictions_test.json").read_text(encoding="utf-8"))
    hasard = random.Random(GRAINE)

    demo = sortie / "demo"
    if demo.exists():
        shutil.rmtree(demo)

    def copier(chemin: str, destination: Path, nom: str | None = None) -> None:
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dossier / chemin, destination / (nom or Path(chemin).name))

    # 1. Échantillon aléatoire (représentatif, erreurs du CNN comprises)
    for etiquette, nom_classe in [(0, "saine"), (1, "parasitee")]:
        candidats = [p for p in predictions if p["verite"] == etiquette]
        for p in hasard.sample(candidats, nb_par_classe):
            copier(p["chemin"], demo / "cellules" / nom_classe)

    # 2. Scénarios : images bien classées, pour une démo reproductible
    saines_sures = [p for p in predictions if p["verite"] == 0 and p["p_parasitee"] < 0.1]
    parasitees_sures = [p for p in predictions if p["verite"] == 1 and p["p_parasitee"] > 0.9]
    hasard.shuffle(saines_sures)
    hasard.shuffle(parasitees_sures)
    for scenario, (nb_saines, nb_parasitees) in SCENARIOS.items():
        choix = [("saine", saines_sures.pop()) for _ in range(nb_saines)]
        choix += [("parasitee", parasitees_sures.pop()) for _ in range(nb_parasitees)]
        hasard.shuffle(choix)  # on mélange pour ne pas révéler la réponse par l'ordre des fichiers
        for i, (_, p) in enumerate(choix, start=1):
            copier(p["chemin"], demo / scenario, f"cellule_{i:02d}.png")
        (demo / scenario / "attendu.json").write_text(json.dumps(
            {"nb_saines": nb_saines, "nb_parasitees": nb_parasitees,
             "fichiers": {f"cellule_{i:02d}.png": {"classe": c, "p_parasitee": p["p_parasitee"]}
                          for i, (c, p) in enumerate(choix, start=1)}},
            indent=2, ensure_ascii=False), encoding="utf-8")

    dossier_d = demo / "scenario_D_clinique_seule"
    dossier_d.mkdir(parents=True)
    (dossier_d / "LISEZ-MOI.txt").write_text(
        "Scénario D : clinique seule. Aucune image : cliquer sur « Passer » à l'étape frottis.\n"
        "Saisir : fièvre 38,5 °C, frissons, zone d'endémie. Orientation attendue : O2.\n", encoding="utf-8")

    nb_fichiers = sum(1 for f in demo.rglob("*.png"))
    print(f"Démo préparée dans {demo} ({nb_fichiers} images)")


def main() -> None:
    parseur = argparse.ArgumentParser(description="Préparation des images de démonstration DiagPalu")
    parseur.add_argument("--sortie", default="training/outputs")
    parseur.add_argument("--data", default=None)
    args = parseur.parse_args()
    preparer(Path(args.sortie), args.data)


if __name__ == "__main__":
    main()
