# -*- mode: python ; coding: utf-8 -*-
# Spécification PyInstaller de DiagPalu (mode --onedir : un dossier DiagPalu/ avec l'exécutable).
# Construction : pyinstaller build/diagpalu.spec --distpath build/dist --workpath build/work --noconfirm

import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

RACINE = Path(SPECPATH).parent  # dossier du projet (le .spec est dans build/)

# Fichiers non Python embarqués : (source, dossier de destination dans l'exécutable).
# Ils sont retrouvés à l'exécution par config.resource_path() via sys._MEIPASS.
donnees = [
    (str(RACINE / "app" / "knowledge" / "regles.json"), "app/knowledge"),
    (str(RACINE / "app" / "models" / "malaria_cnn.onnx"), "app/models"),
    (str(RACINE / "app" / "models" / "malaria_cnn.json"), "app/models"),
    (str(RACINE / "app" / "web"), "app/web"),
]

analyse = Analysis(
    [str(RACINE / "app" / "main.py")],
    pathex=[str(RACINE)],
    datas=donnees,
    # Uvicorn charge certains modules dynamiquement : on les déclare explicitement.
    hiddenimports=collect_submodules("uvicorn") + ["app.serveur", "app.vision.classifieur", "multipart"],
    # Garantie : aucune bibliothèque d'entraînement ou inutile n'est embarquée.
    excludes=["torch", "torchvision", "tensorflow", "keras", "matplotlib", "sklearn", "scipy",
              "pandas", "tkinter", "IPython", "jupyter", "notebook", "pytest", "onnx"],
    noarchive=False,
)
pyz = PYZ(analyse.pure)

executable = EXE(
    pyz,
    analyse.scripts,
    [],
    exclude_binaries=True,
    name="DiagPalu",
    console=False,  # pas de fenêtre noire : l'interface s'ouvre dans le navigateur
    icon=str(RACINE / "build" / "diagpalu.ico"),
    upx=False,
)
dossier = COLLECT(executable, analyse.binaries, analyse.datas, name="DiagPalu", upx=False)
