"""Entraînement du CNN de DiagPalu (PyTorch) et export ONNX.

Utilisation :
    python training/train.py --data data/raw/cell_images --epochs 15 --img 64
    (sur Kaggle : --data /kaggle/input --sortie /kaggle/working/sorties)

Étapes :
1. Recherche du dossier contenant Parasitized/ et Uninfected/.
2. Découpage stratifié 80 / 10 / 10 avec une graine fixe (reproductible).
3. Chargement des images en mémoire, redimensionnées en 64x64.
4. Entraînement d'un petit CNN (4 blocs Conv-BN-ReLU-MaxPool + Dense + Dropout),
   augmentations légères, early stopping sur la perte de validation.
5. Export ONNX (softmax inclus) + vérification ONNX vs PyTorch.

Ce script n'est jamais embarqué dans l'application : seule la sortie .onnx l'est.
"""

import argparse
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from sklearn.model_selection import train_test_split
from torch import nn

GRAINE = 42
CLASSES = ["saine", "parasitee"]           # indice 0 = saine, 1 = parasitée
DOSSIERS = {"Uninfected": 0, "Parasitized": 1}
MOYENNE, ECART_TYPE = 0.5, 0.5              # normalisation : (pixel/255 - 0.5) / 0.5, dans [-1, 1]


# ---------------------------------------------------------------------------
# Données
# ---------------------------------------------------------------------------

def trouver_dossier_donnees(racine: Path) -> Path:
    """Trouve le premier dossier qui contient à la fois Parasitized/ et Uninfected/."""
    for candidat in sorted(racine.rglob("Parasitized")):
        if (candidat.parent / "Uninfected").is_dir():
            return candidat.parent
    raise FileNotFoundError(f"Aucun dossier Parasitized/ + Uninfected/ trouvé sous {racine}")


def lister_images(dossier: Path) -> tuple[list[str], list[int]]:
    """Liste les chemins (relatifs au dossier) et les étiquettes des images PNG."""
    chemins, etiquettes = [], []
    for nom_dossier, etiquette in DOSSIERS.items():
        for fichier in sorted((dossier / nom_dossier).glob("*.png")):
            chemins.append(f"{nom_dossier}/{fichier.name}")
            etiquettes.append(etiquette)
    return chemins, etiquettes


def decouper(chemins: list[str], etiquettes: list[int]) -> dict[str, list]:
    """Découpage stratifié 80 / 10 / 10 (même proportion de classes dans chaque partie)."""
    x_app, x_reste, y_app, y_reste = train_test_split(
        chemins, etiquettes, test_size=0.2, stratify=etiquettes, random_state=GRAINE)
    x_val, x_test, y_val, y_test = train_test_split(
        x_reste, y_reste, test_size=0.5, stratify=y_reste, random_state=GRAINE)
    return {"apprentissage": list(zip(x_app, y_app)),
            "validation": list(zip(x_val, y_val)),
            "test": list(zip(x_test, y_test))}


def pretraiter(image: Image.Image, taille: int) -> np.ndarray:
    """Prétraitement IDENTIQUE à celui de l'application (app/vision/classifieur.py) :
    RGB, redimensionnement bilinéaire, valeurs dans [-1, 1], format canaux d'abord (3, H, W)."""
    image = image.convert("RGB").resize((taille, taille), Image.BILINEAR)
    tableau = np.asarray(image, dtype=np.float32) / 255.0
    tableau = (tableau - MOYENNE) / ECART_TYPE
    return tableau.transpose(2, 0, 1)


def charger_en_memoire(dossier: Path, paires: list, taille: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Charge toutes les images d'une partie en mémoire (en parallèle pour aller vite)."""
    def lire(chemin: str) -> np.ndarray:
        with Image.open(dossier / chemin) as image:
            return pretraiter(image, taille)

    with ThreadPoolExecutor(max_workers=8) as executeur:
        tableaux = list(executeur.map(lire, [c for c, _ in paires]))
    x = torch.from_numpy(np.stack(tableaux))
    y = torch.tensor([e for _, e in paires], dtype=torch.long)
    return x, y


def augmenter(lot: torch.Tensor) -> torch.Tensor:
    """Augmentations légères : retournements et rotations de 90°, variation de luminosité.
    Une cellule n'a pas d'orientation privilégiée, ces transformations ne changent pas son étiquette."""
    if random.random() < 0.5:
        lot = torch.flip(lot, dims=[3])
    if random.random() < 0.5:
        lot = torch.flip(lot, dims=[2])
    lot = torch.rot90(lot, k=random.randint(0, 3), dims=[2, 3])
    luminosite = 1 + (torch.rand(lot.size(0), 1, 1, 1, device=lot.device) - 0.5) * 0.2
    return ((lot + 1) * luminosite - 1).clamp(-1, 1)


# ---------------------------------------------------------------------------
# Modèle
# ---------------------------------------------------------------------------

def bloc(entree: int, sortie: int) -> nn.Sequential:
    """Un bloc Conv-BN-ReLU-MaxPool : divise la taille de l'image par 2."""
    return nn.Sequential(
        nn.Conv2d(entree, sortie, kernel_size=3, padding=1, bias=False),
        nn.BatchNorm2d(sortie),
        nn.ReLU(inplace=True),
        nn.MaxPool2d(2),
    )


class CNNPaludisme(nn.Module):
    """Petit CNN : 64x64 -> 32 -> 16 -> 8 -> 4, puis classifieur dense."""

    def __init__(self, taille: int = 64) -> None:
        super().__init__()
        self.extracteur = nn.Sequential(bloc(3, 32), bloc(32, 64), bloc(64, 128), bloc(128, 128))
        cote = taille // 16
        self.classifieur = nn.Sequential(
            nn.Flatten(),
            nn.Linear(128 * cote * cote, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(0.5),
            nn.Linear(128, len(CLASSES)),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.classifieur(self.extracteur(x))  # logits (avant softmax)


class ModeleAvecSoftmax(nn.Module):
    """Version exportée : renvoie directement des probabilités (plus simple pour l'application)."""

    def __init__(self, modele: nn.Module) -> None:
        super().__init__()
        self.modele = modele

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.softmax(self.modele(x), dim=1)


# ---------------------------------------------------------------------------
# Entraînement
# ---------------------------------------------------------------------------

def evaluer_perte(modele, x, y, critere, appareil, taille_lot=512) -> tuple[float, float]:
    """Perte et accuracy moyennes sur un jeu de données (sans apprentissage)."""
    modele.eval()
    perte_totale, bons = 0.0, 0
    with torch.no_grad():
        for i in range(0, len(x), taille_lot):
            xb, yb = x[i:i + taille_lot].to(appareil), y[i:i + taille_lot].to(appareil)
            sorties = modele(xb)
            perte_totale += critere(sorties, yb).item() * len(xb)
            bons += (sorties.argmax(1) == yb).sum().item()
    return perte_totale / len(x), bons / len(x)


def entrainer(args) -> None:
    random.seed(GRAINE)
    np.random.seed(GRAINE)
    torch.manual_seed(GRAINE)
    appareil = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    sortie = Path(args.sortie)
    sortie.mkdir(parents=True, exist_ok=True)

    dossier = trouver_dossier_donnees(Path(args.data))
    chemins, etiquettes = lister_images(dossier)
    if args.limite:
        # Mode test rapide : sous-échantillon équilibré
        chemins, _, etiquettes, _ = train_test_split(
            chemins, etiquettes, train_size=args.limite, stratify=etiquettes, random_state=GRAINE)
    parties = decouper(chemins, etiquettes)
    print(f"Données : {dossier} ({len(chemins)} images) sur {appareil}")
    print({k: len(v) for k, v in parties.items()})

    # Le découpage est sauvegardé : evaluate.py et la démo utilisent exactement le même jeu de test.
    (sortie / "decoupage.json").write_text(json.dumps(
        {"dossier": str(dossier), "graine": GRAINE, **parties}, ensure_ascii=False), encoding="utf-8")

    debut = time.time()
    x_app, y_app = charger_en_memoire(dossier, parties["apprentissage"], args.img)
    x_val, y_val = charger_en_memoire(dossier, parties["validation"], args.img)
    print(f"Images chargées en {time.time() - debut:.0f} s")

    modele = CNNPaludisme(args.img).to(appareil)
    critere = nn.CrossEntropyLoss()
    optimiseur = torch.optim.Adam(modele.parameters(), lr=args.lr)
    planificateur = torch.optim.lr_scheduler.ReduceLROnPlateau(optimiseur, factor=0.5, patience=1)

    historique = []
    meilleure_perte, epoques_sans_progres = float("inf"), 0
    for epoque in range(1, args.epochs + 1):
        modele.train()
        ordre = torch.randperm(len(x_app))
        perte_totale, bons = 0.0, 0
        for i in range(0, len(x_app), args.batch):
            indices = ordre[i:i + args.batch]
            xb = augmenter(x_app[indices].to(appareil))
            yb = y_app[indices].to(appareil)
            optimiseur.zero_grad()
            sorties = modele(xb)
            perte = critere(sorties, yb)
            perte.backward()
            optimiseur.step()
            perte_totale += perte.item() * len(xb)
            bons += (sorties.argmax(1) == yb).sum().item()

        perte_val, acc_val = evaluer_perte(modele, x_val, y_val, critere, appareil)
        planificateur.step(perte_val)
        ligne = {"epoque": epoque, "perte_app": perte_totale / len(x_app), "acc_app": bons / len(x_app),
                 "perte_val": perte_val, "acc_val": acc_val}
        historique.append(ligne)
        print(f"Époque {epoque:2d} | perte {ligne['perte_app']:.4f} acc {ligne['acc_app']:.4f} "
              f"| val perte {perte_val:.4f} acc {acc_val:.4f}")

        # Early stopping : on garde le meilleur modèle selon la perte de validation
        if perte_val < meilleure_perte - 1e-4:
            meilleure_perte, epoques_sans_progres = perte_val, 0
            torch.save(modele.state_dict(), sortie / "malaria_cnn.pth")
        else:
            epoques_sans_progres += 1
            if epoques_sans_progres >= args.patience:
                print(f"Arrêt anticipé : pas de progrès depuis {args.patience} époques")
                break

    (sortie / "historique.json").write_text(json.dumps(historique, indent=2), encoding="utf-8")
    modele.load_state_dict(torch.load(sortie / "malaria_cnn.pth", map_location=appareil))
    try:
        exporter_onnx(modele.cpu(), args.img, sortie, x_val[:64])
    except Exception as erreur:  # l'export pourra être refait à partir de malaria_cnn.pth
        print(f"ATTENTION : export ONNX impossible ici ({erreur}). Le fichier malaria_cnn.pth est conservé.")


# ---------------------------------------------------------------------------
# Export ONNX
# ---------------------------------------------------------------------------

def exporter_onnx(modele: nn.Module, taille: int, sortie: Path, exemples: torch.Tensor) -> None:
    """Exporte le modèle (avec softmax) en ONNX et vérifie que les sorties sont identiques."""
    modele_export = ModeleAvecSoftmax(modele).eval()
    chemin = sortie / "malaria_cnn.onnx"
    # Métadonnées lues par l'application pour reproduire exactement le prétraitement
    (sortie / "malaria_cnn.json").write_text(json.dumps({
        "classes": CLASSES, "taille_image": taille, "moyenne": MOYENNE, "ecart_type": ECART_TYPE,
        "entree": "image", "sortie": "probabilites", "graine": GRAINE,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    options = dict(
        input_names=["image"], output_names=["probabilites"],
        dynamic_axes={"image": {0: "lot"}, "probabilites": {0: "lot"}}, opset_version=17,
    )
    try:  # PyTorch >= 2.5 : on force l'exporteur classique
        torch.onnx.export(modele_export, torch.zeros(1, 3, taille, taille), str(chemin), dynamo=False, **options)
    except TypeError:  # versions plus anciennes : pas de paramètre « dynamo »
        torch.onnx.export(modele_export, torch.zeros(1, 3, taille, taille), str(chemin), **options)
    with torch.no_grad():
        attendu = modele_export(exemples).numpy()
    try:
        import onnxruntime as ort
        session = ort.InferenceSession(str(chemin), providers=["CPUExecutionProvider"])
        obtenu = session.run(None, {"image": exemples.numpy()})[0]
        ecart = float(np.abs(obtenu - attendu).max())
        print(f"Vérification ONNX vs PyTorch : écart maximal = {ecart:.2e}")
        assert ecart < 1e-4, "Les sorties ONNX diffèrent du modèle PyTorch"
    except ImportError:
        print("onnxruntime absent : la vérification sera faite par evaluate.py / les tests")
    print(f"Modèle exporté : {chemin} ({chemin.stat().st_size / 1024:.0f} Ko)")


def main() -> None:
    parseur = argparse.ArgumentParser(description="Entraînement du CNN DiagPalu")
    parseur.add_argument("--data", default="data/raw/cell_images", help="dossier du dataset (recherche récursive)")
    parseur.add_argument("--sortie", default="training/outputs", help="dossier de sortie")
    parseur.add_argument("--epochs", type=int, default=15)
    parseur.add_argument("--img", type=int, default=64)
    parseur.add_argument("--batch", type=int, default=128)
    parseur.add_argument("--lr", type=float, default=1e-3)
    parseur.add_argument("--patience", type=int, default=3)
    parseur.add_argument("--limite", type=int, default=0, help="nombre d'images pour un test rapide (0 = toutes)")
    entrainer(parseur.parse_args())


if __name__ == "__main__":
    main()
