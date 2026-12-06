"""Point d'entrée de DiagPalu.

Lancement : python -m app.main (ou double-clic sur DiagPalu.exe).
1. On choisit le port 8765 (ou un autre port libre s'il est déjà pris).
2. On démarre le serveur web (Uvicorn + FastAPI).
3. Dès que le serveur est prêt, on ouvre le navigateur par défaut sur l'application.
4. Le serveur s'arrête avec le bouton « Quitter », ou seul si la page reste fermée 3 minutes.
"""

import os
import socket
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from app import config
from app.serveur import application


def corriger_sorties_standard() -> None:
    """Un exécutable PyInstaller sans console n'a pas de sys.stdout / sys.stderr.
    Uvicorn écrit ses journaux dessus : on les redirige vers un fichier journal
    (dossier temporaire de l'utilisateur), utile pour comprendre un éventuel problème."""
    if sys.stdout is None or sys.stderr is None:
        journal = open(Path(tempfile.gettempdir()) / "diagpalu.log", "a", encoding="utf-8")
        sys.stdout = sys.stdout or journal
        sys.stderr = sys.stderr or journal


def port_disponible(port: int) -> bool:
    """Vrai si le port est libre sur 127.0.0.1."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((config.HOTE, port))
            return True
        except OSError:
            return False


def trouver_port_libre() -> int:
    """Port 8765 en priorité (adresse connue de l'utilisateur), sinon un port libre quelconque.
    La variable DIAGPALU_PORT permet d'imposer un port (tests automatiques)."""
    if os.environ.get("DIAGPALU_PORT"):
        return int(os.environ["DIAGPALU_PORT"])
    if port_disponible(config.PORT_PREFERE):
        return config.PORT_PREFERE
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((config.HOTE, 0))
        return sock.getsockname()[1]


def surveiller_inactivite(serveur: uvicorn.Server) -> None:
    """Arrête le serveur si la page ne donne plus signe de vie (onglet fermé sans « Quitter »)."""
    while not serveur.should_exit:
        time.sleep(5)
        dernier = application.state.dernier_signe_de_vie
        if dernier is not None and time.monotonic() - dernier > config.DELAI_INACTIVITE_S:
            print("Page fermée depuis plus de 3 minutes : arrêt de DiagPalu")
            serveur.should_exit = True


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
    # DIAGPALU_SANS_NAVIGATEUR=1 : utilisé par les tests automatiques de l'exécutable
    if not os.environ.get("DIAGPALU_SANS_NAVIGATEUR"):
        threading.Thread(target=ouvrir_navigateur_quand_pret, args=(serveur, adresse), daemon=True).start()
    threading.Thread(target=surveiller_inactivite, args=(serveur,), daemon=True).start()
    serveur.run()  # bloque jusqu'au clic sur « Quitter », à l'arrêt automatique ou à Ctrl+C


if __name__ == "__main__":
    lancer()
