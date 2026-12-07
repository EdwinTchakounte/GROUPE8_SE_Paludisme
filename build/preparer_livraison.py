"""Construit l'arborescence de la clé USB : livraison/GROUPE8_SE_Paludisme/

Utilisation (depuis la racine du projet) :
    python build/preparer_livraison.py
    python build/preparer_livraison.py --windows chemin/DiagPalu --linux chemin/DiagPalu

Par défaut :
- exécutable Windows : build/artefacts/windows (artefact « DiagPalu-Windows » de GitHub Actions) ;
- exécutable Linux   : build/dist/DiagPalu (construit par build/build.sh).
Le code source copié est celui suivi par git : aucun fichier local ou temporaire n'est livré.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DESTINATION = RACINE / "livraison" / "GROUPE8_SE_Paludisme"
LISEZ_MOI = RACINE / "build" / "LISEZ-MOI.txt"
# Jeu de données complet (NIH), copié s'il a été téléchargé dans data/raw/ (ignoré par git)
JEU_COMPLET = RACINE / "data" / "raw" / "cell_images.zip"
# Dossiers et fichiers du dépôt recopiés dans Code_source/
CODE_SOURCE = ("app/", "training/", "tests/", "build/", "scripts/", "docs/", ".github/", "data/demo/",
               "requirements.txt", "requirements-dev.txt", "requirements-train.txt", "README.md", ".gitignore",
               "pytest.ini")


def fichiers_suivis() -> list[str]:
    """Liste des fichiers versionnés par git (chemins relatifs, séparateur /)."""
    sortie = subprocess.run(["git", "ls-files"], cwd=RACINE, capture_output=True, text=True, check=True)
    return [ligne for ligne in sortie.stdout.splitlines() if ligne]


def copier_dossier(source: Path, cible: Path, nom: str) -> None:
    if not source.is_dir():
        print(f"  ATTENTION : {nom} introuvable ({source}), dossier laissé vide")
        cible.mkdir(parents=True, exist_ok=True)
        return
    shutil.copytree(source, cible, dirs_exist_ok=True)
    print(f"  {nom} : {taille(cible)}")


def taille(dossier: Path) -> str:
    octets = sum(f.stat().st_size for f in dossier.rglob("*") if f.is_file())
    return f"{octets / 1_048_576:.1f} Mo"


def verifier_executable(dossier: Path, nom_exe: str) -> None:
    """Vérifie que l'exécutable et ses ressources essentielles sont présents."""
    attendus = [nom_exe, "_internal/app/knowledge/regles.json", "_internal/app/models/malaria_cnn.onnx",
                "_internal/app/web/index.html"]
    manquants = [a for a in attendus if not (dossier / a).exists()]
    if manquants:
        sys.exit(f"Exécutable incomplet dans {dossier} : {', '.join(manquants)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--windows", type=Path, default=RACINE / "build" / "artefacts" / "windows")
    parser.add_argument("--linux", type=Path, default=RACINE / "build" / "dist" / "DiagPalu")
    args = parser.parse_args()

    if DESTINATION.exists():
        shutil.rmtree(DESTINATION)
    programme = DESTINATION / "3_Programme_et_Donnees"
    for dossier in ("1_Rapport", "2_Video", "3_Programme_et_Donnees"):
        (DESTINATION / dossier).mkdir(parents=True)
    print(f"Préparation de {DESTINATION}")

    # Exécutables
    for nom, source, exe in (("Executable_Windows", args.windows, "DiagPalu.exe"),
                             ("Executable_Linux", args.linux, "DiagPalu")):
        if source.is_dir():
            verifier_executable(source, exe)
        copier_dossier(source, programme / nom / "DiagPalu", nom)
    exe_linux = programme / "Executable_Linux" / "DiagPalu" / "DiagPalu"
    if exe_linux.exists():
        exe_linux.chmod(0o755)

    # Données de test, code source, résultats d'entraînement
    copier_dossier(RACINE / "data" / "demo", programme / "Donnees_test", "Donnees_test")
    code = programme / "Code_source"
    for chemin in fichiers_suivis():
        if chemin.startswith(CODE_SOURCE) or chemin in CODE_SOURCE:
            cible = code / chemin
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(RACINE / chemin, cible)
    print(f"  Code_source : {taille(code)}")
    copier_dossier(RACINE / "training" / "outputs", programme / "Entrainement", "Entrainement")
    if JEU_COMPLET.exists():
        jeu = programme / "Jeu_de_donnees"
        jeu.mkdir(parents=True, exist_ok=True)
        shutil.copy2(JEU_COMPLET, jeu / JEU_COMPLET.name)
        (jeu / "LISEZ-MOI.txt").write_text(
            "Jeu de données complet utilisé pour entraîner et évaluer le CNN.\r\n"
            "Source : NIH, National Library of Medicine (Malaria Datasets, cell_images.zip),\r\n"
            "identique au jeu Kaggle iarunava/cell-images-for-detecting-malaria.\r\n"
            "Contenu : 27 558 images de cellules, 13 779 Parasitized et 13 779 Uninfected.\r\n"
            "Le découpage apprentissage / validation / test utilisé est dans\r\n"
            "Entrainement/decoupage.json (22 046 / 2 756 / 2 756, graine 42).\r\n"
            "Réentraîner : décompresser dans data/raw/ puis\r\n"
            "python training/train.py --data data/raw/cell_images\r\n",
            encoding="utf-8-sig", newline="")
        print(f"  Jeu_de_donnees : {taille(jeu)}")
    else:
        print("  Jeu_de_donnees : absent (data/raw/cell_images.zip non téléchargé), ignoré")

    shutil.copy2(LISEZ_MOI, DESTINATION / "LISEZ-MOI.txt")
    # Rapport : copié s'il a été généré (docs/rapport/), sinon un rappel est laissé
    rapports = [RACINE / "docs" / "rapport" / f"Rapport_DiagPalu_Groupe8.{ext}" for ext in ("docx", "pdf")]
    if all(r.exists() for r in rapports):
        for r in rapports:
            shutil.copy2(r, DESTINATION / "1_Rapport" / r.name)
        print("  1_Rapport : rapport Word et PDF copiés")
    else:
        (DESTINATION / "1_Rapport" / "A_COMPLETER.txt").write_text(
            "Placer ici le rapport au format Word (.docx) et PDF.\n", encoding="utf-8")
    (DESTINATION / "2_Video" / "A_COMPLETER.txt").write_text(
        "Placer ici la vidéo de présentation du groupe.\n", encoding="utf-8")
    print(f"Terminé : {taille(DESTINATION)} au total")


if __name__ == "__main__":
    main()
