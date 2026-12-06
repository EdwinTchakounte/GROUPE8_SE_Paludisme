"""Module vision : classification de cellules sanguines par le CNN exporté en ONNX.

Uniquement onnxruntime + Pillow + NumPy (pas de PyTorch dans l'application livrée).

Rôle dans le système hybride : le CNN ne décide pas, il FOURNIT DES FAITS au moteur expert.
  10 images -> 2 parasitées -> indice de parasitémie = 20 %, confiance moyenne = 0,95
  -> faits « images_analysees = oui » et « parasitemie = 20 » (CF = 0,95)
Ce sont ensuite les règles (R18 à R22) qui interprètent ces faits.
"""

import io
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Union

import numpy as np
import onnxruntime as ort
from PIL import Image

from app import config
from app.expert.diagnostic import ResultatCNN

SourceImage = Union[str, Path, bytes, Image.Image]
SEUIL_PARASITEE = 0.5  # au-delà, la cellule est classée parasitée


@dataclass
class PredictionCellule:
    """Résultat du CNN pour une cellule."""

    nom: str
    p_parasitee: float

    @property
    def classe(self) -> str:
        return "parasitee" if self.p_parasitee >= SEUIL_PARASITEE else "saine"

    @property
    def confiance(self) -> float:
        """Probabilité de la classe retenue (0,5 = le réseau hésite, 1 = il est sûr)."""
        return max(self.p_parasitee, 1 - self.p_parasitee)


@dataclass
class AnalyseFrottis:
    """Synthèse de l'analyse d'un ensemble de cellules."""

    predictions: list[PredictionCellule] = field(default_factory=list)

    @property
    def nb_cellules(self) -> int:
        return len(self.predictions)

    @property
    def nb_parasitees(self) -> int:
        return sum(p.classe == "parasitee" for p in self.predictions)

    @property
    def parasitemie(self) -> float:
        """Indice de parasitémie (%) : proportion de cellules classées parasitées.
        Approximation pédagogique : les images sont des cellules déjà isolées, pas un frottis entier."""
        return 100.0 * self.nb_parasitees / self.nb_cellules if self.nb_cellules else 0.0

    @property
    def confiance_moyenne(self) -> float:
        if not self.predictions:
            return 0.0
        return float(np.mean([p.confiance for p in self.predictions]))

    def vers_faits(self) -> ResultatCNN | None:
        """Convertit l'analyse en données pour le moteur (None si aucune image)."""
        if not self.predictions:
            return None
        return ResultatCNN(self.parasitemie, self.confiance_moyenne, self.nb_cellules, self.nb_parasitees)


class ClassifieurCellules:
    """Charge le modèle ONNX une fois, puis classe des images de cellules."""

    def __init__(self, chemin_modele: Path = config.CHEMIN_MODELE, chemin_meta: Path = config.CHEMIN_META_MODELE):
        self.meta = json.loads(Path(chemin_meta).read_text(encoding="utf-8"))
        self.session = ort.InferenceSession(str(chemin_modele), providers=["CPUExecutionProvider"])
        self.taille = int(self.meta["taille_image"])

    def pretraiter(self, image: Image.Image) -> np.ndarray:
        """Prétraitement IDENTIQUE à l'entraînement (training/train.py) :
        RGB, 64x64 bilinéaire, pixels ramenés dans [-1, 1], canaux en premier."""
        image = image.convert("RGB").resize((self.taille, self.taille), Image.BILINEAR)
        tableau = np.asarray(image, dtype=np.float32) / 255.0
        tableau = (tableau - self.meta["moyenne"]) / self.meta["ecart_type"]
        return tableau.transpose(2, 0, 1)

    @staticmethod
    def ouvrir(source: SourceImage) -> Image.Image:
        """Accepte un chemin, des octets (fichier envoyé par le navigateur) ou une image PIL."""
        if isinstance(source, Image.Image):
            return source
        if isinstance(source, bytes):
            return Image.open(io.BytesIO(source))
        return Image.open(source)

    def predire_lot(self, sources: list[SourceImage], noms: list[str] | None = None) -> list[PredictionCellule]:
        """Classe plusieurs images en un seul passage dans le réseau."""
        if not sources:
            return []
        noms = noms or [Path(s).name if isinstance(s, (str, Path)) else f"image_{i + 1}" for i, s in enumerate(sources)]
        lot = []
        for source in sources:
            with self.ouvrir(source) as image:
                lot.append(self.pretraiter(image))
        probabilites = self.session.run(None, {self.meta["entree"]: np.stack(lot)})[0]
        indice_parasitee = self.meta["classes"].index("parasitee")
        return [PredictionCellule(nom, float(p[indice_parasitee])) for nom, p in zip(noms, probabilites)]

    def predire(self, source: SourceImage, nom: str | None = None) -> PredictionCellule:
        return self.predire_lot([source], [nom] if nom else None)[0]

    def analyser(self, sources: list[SourceImage], noms: list[str] | None = None) -> AnalyseFrottis:
        """Classe toutes les images et calcule l'indice de parasitémie."""
        return AnalyseFrottis(self.predire_lot(sources, noms))


_classifieur: ClassifieurCellules | None = None


def classifieur_par_defaut() -> ClassifieurCellules:
    """Classifieur partagé par l'application (le modèle n'est chargé qu'une fois)."""
    global _classifieur
    if _classifieur is None:
        _classifieur = ClassifieurCellules()
    return _classifieur
