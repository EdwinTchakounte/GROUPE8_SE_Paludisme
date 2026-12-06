"""Génère training/kaggle_train.ipynb à partir des scripts d'entraînement.

Le notebook recopie train.py, evaluate.py et preparer_demo.py (cellules %%writefile) :
une seule source de vérité, le notebook est toujours identique aux scripts du dépôt.

Usage : python scripts/generer_notebook_kaggle.py
"""

import json
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
TRAINING = RACINE / "training"


def cellule_code(source: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": source.splitlines(keepends=True)}


def cellule_texte(source: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": source.splitlines(keepends=True)}


def generer() -> dict:
    cellules = [
        cellule_texte(
            "# DiagPalu : entraînement du CNN (Groupe 8)\n\n"
            "1. Ajouter le dataset **iarunava/cell-images-for-detecting-malaria** (Add Input).\n"
            "2. Accélérateur : **GPU** (Settings > Accelerator).\n"
            "3. Run All. Télécharger ensuite `diagpalu_sorties.zip` (onglet Output).\n"),
        cellule_code("!pip install -q onnx onnxruntime 2>/dev/null || echo 'Pas d internet : vérification ONNX faite plus tard'\n"
                     "!nvidia-smi -L || echo 'Pas de GPU : entraînement sur CPU (plus lent)'"),
    ]
    for nom in ["train.py", "evaluate.py", "preparer_demo.py"]:
        cellules.append(cellule_code(f"%%writefile {nom}\n" + (TRAINING / nom).read_text(encoding="utf-8")))
    cellules += [
        cellule_code("!python train.py --data /kaggle/input --sortie /kaggle/working/sorties --epochs 15 --img 64"),
        cellule_code("!python evaluate.py --sortie /kaggle/working/sorties"),
        cellule_code("!python preparer_demo.py --sortie /kaggle/working/sorties"),
        cellule_code("!cd /kaggle/working && rm -f diagpalu_sorties.zip && "
                     "zip -qr diagpalu_sorties.zip sorties -x 'sorties/malaria_cnn.pth' && ls -lh diagpalu_sorties.zip"),
    ]
    return {
        "cells": cellules,
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}},
        "nbformat": 4, "nbformat_minor": 5,
    }


if __name__ == "__main__":
    chemin = TRAINING / "kaggle_train.ipynb"
    chemin.write_text(json.dumps(generer(), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{chemin.relative_to(RACINE)} généré")
