"""Tests du lanceur : choix du port et arrêt automatique."""

import socket
import threading
import time
import types

from app import config, main
from app.serveur import application


def test_port_occupe_detecte():
    """Un port sur lequel un programme écoute n'est pas proposé."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as serveur:
        serveur.bind((config.HOTE, 0))
        serveur.listen()
        assert not main.port_disponible(serveur.getsockname()[1])


def test_port_juste_libere_reutilisable():
    """Après l'arrêt de DiagPalu, le port 8765 doit pouvoir être repris tout de suite (TIME_WAIT)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as serveur:
        serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        serveur.bind((config.HOTE, 0))
        port = serveur.getsockname()[1]
        serveur.listen()
        client = socket.create_connection((config.HOTE, port))
        connexion, _ = serveur.accept()
        connexion.close()  # le serveur ferme en premier : son côté passe en TIME_WAIT
        client.close()
    assert main.port_disponible(port)


def _surveiller(monkeypatch, dernier_signe):
    monkeypatch.setattr(config, "DELAI_INACTIVITE_S", 0.1)
    monkeypatch.setattr(config, "DELAI_SANS_PAGE_S", 0.1)
    vraie_pause = time.sleep
    monkeypatch.setattr(main.time, "sleep", lambda _s: vraie_pause(0.05))
    application.state.dernier_signe_de_vie = dernier_signe
    faux = types.SimpleNamespace(should_exit=False)
    fil = threading.Thread(target=main.surveiller_inactivite, args=(faux,))
    fil.start()
    fil.join(3)
    application.state.dernier_signe_de_vie = None
    return faux.should_exit


def test_arret_si_page_fermee(monkeypatch):
    assert _surveiller(monkeypatch, time.monotonic())


def test_arret_si_aucune_page(monkeypatch):
    assert _surveiller(monkeypatch, None)
