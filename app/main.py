"""Point d'entrée de DiagPalu.

Lancement : python -m app.main (ou double-clic sur DiagPalu.exe).
1. On choisit un port libre sur la machine locale.
2. On démarre le serveur web (Uvicorn + FastAPI).
3. Dès que le serveur est prêt, on ouvre le navigateur par défaut sur l'application.
"""

import os
import socket
import sys
import threading
import time
import webbrowser

import uvicorn

from app import config
from app.serveur import application


def corriger_sorties_standard() -> None:
    """Un exécutable PyInstaller sans console n'a pas de sys.stdout / sys.stderr.
    Uvicorn écrit ses journaux dessus : on les redirige vers un fichier vide."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")


def trouver_port_libre() -> int:
    """Demande au système un port TCP libre sur 127.0.0.1."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((config.HOTE, 0))
        return sock.getsockname()[1]


def ouvrir_navigateur_quand_pret(serveur: uvicorn.Server, adresse: str) -> None:
    """Attend que le serveur soit démarré (10 s maximum) puis ouvre le navigateur."""
    for _ in range(100):
        if serveur.started:
            webbrowser.open(adresse)
            return
        time.sleep(0.1)


def lancer() -> None:
    """Démarre le serveur local et ouvre l'interface dans le navigateur."""
    corriger_sorties_standard()
    port = trouver_port_libre()
    adresse = f"http://{config.HOTE}:{port}/"

    configuration = uvicorn.Config(application, host=config.HOTE, port=port, log_level="warning")
    serveur = uvicorn.Server(configuration)
    application.state.serveur_uvicorn = serveur

    print(f"{config.NOM_APPLICATION} démarre sur {adresse}")
    threading.Thread(target=ouvrir_navigateur_quand_pret, args=(serveur, adresse), daemon=True).start()
    serveur.run()  # bloque jusqu'au clic sur « Quitter » (ou Ctrl+C)


if __name__ == "__main__":
    lancer()
