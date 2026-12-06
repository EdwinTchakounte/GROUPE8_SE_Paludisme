"""Évaluation du modèle ONNX sur le jeu de test (celui défini par train.py).

On évalue le fichier .onnx avec onnxruntime : c'est exactement le modèle livré.
Si onnxruntime est absent (Kaggle sans Internet), on évalue le modèle PyTorch équivalent
(malaria_cnn.pth) ; la conformité ONNX est alors vérifiée en local par les tests de l'application.

Produit dans le dossier de sortie :
- metrics.json               : accuracy, précision, rappel, F1, spécificité, matrice de confusion
- matrice_confusion.png
- courbes_apprentissage.png  : pertes et accuracy (apprentissage / validation) par époque
- predictions_test.json      : probabilité « parasitée » de chaque image de test (sert à la démo)

Utilisation : python training/evaluate.py --sortie training/outputs
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # pas d'affichage : on écrit des fichiers PNG
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score  # noqa: E402


def charger_modele(sortie: Path) -> tuple[object, dict, str]:
    """Renvoie une fonction de prédiction (lot -> probabilités), les métadonnées et le moteur utilisé."""
    meta = json.loads((sortie / "malaria_cnn.json").read_text(encoding="utf-8"))
    try:
        import onnxruntime as ort
        session = ort.InferenceSession(str(sortie / "malaria_cnn.onnx"), providers=["CPUExecutionProvider"])
        return (lambda lot: session.run(None, {meta["entree"]: lot})[0]), meta, "onnxruntime"
    except ImportError:
        import torch
        from train import CNNPaludisme, ModeleAvecSoftmax
        modele = CNNPaludisme(meta["taille_image"])
        modele.load_state_dict(torch.load(sortie / "malaria_cnn.pth", map_location="cpu"))
        modele = ModeleAvecSoftmax(modele).eval()

        def predire_torch(lot: np.ndarray) -> np.ndarray:
            with torch.no_grad():
                return modele(torch.from_numpy(lot)).numpy()
        return predire_torch, meta, "pytorch"


def pretraiter(chemin: Path, meta: dict) -> np.ndarray:
    """Même prétraitement que train.py et que l'application."""
    taille = meta["taille_image"]
    with Image.open(chemin) as image:
        image = image.convert("RGB").resize((taille, taille), Image.BILINEAR)
        tableau = np.asarray(image, dtype=np.float32) / 255.0
    return ((tableau - meta["moyenne"]) / meta["ecart_type"]).transpose(2, 0, 1)


def predire(modele, meta, dossier: Path, chemins: list[str], taille_lot: int = 256) -> np.ndarray:
    """Probabilité « parasitée » pour chaque image."""
    probabilites = []
    for i in range(0, len(chemins), taille_lot):
        lot = np.stack([pretraiter(dossier / c, meta) for c in chemins[i:i + taille_lot]])
        probabilites.append(modele(lot)[:, 1])
    return np.concatenate(probabilites)


def tracer_matrice(matrice: np.ndarray, chemin: Path) -> None:
    fig, ax = plt.subplots(figsize=(4.5, 4))
    ax.imshow(matrice, cmap="Blues")
    noms = ["Saine", "Parasitée"]
    ax.set_xticks([0, 1], noms)
    ax.set_yticks([0, 1], noms)
    ax.set_xlabel("Prédiction du CNN")
    ax.set_ylabel("Vérité (étiquette)")
    for i in range(2):
        for j in range(2):
            couleur = "white" if matrice[i, j] > matrice.max() / 2 else "black"
            ax.text(j, i, str(matrice[i, j]), ha="center", va="center", color=couleur, fontsize=13)
    ax.set_title("Matrice de confusion (jeu de test)")
    fig.tight_layout()
    fig.savefig(chemin, dpi=150)
    plt.close(fig)


def tracer_courbes(historique: list[dict], chemin: Path) -> None:
    epoques = [h["epoque"] for h in historique]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
    ax1.plot(epoques, [h["perte_app"] for h in historique], "o-", label="Apprentissage")
    ax1.plot(epoques, [h["perte_val"] for h in historique], "o-", label="Validation")
    ax1.set_title("Perte (entropie croisée)")
    ax2.plot(epoques, [h["acc_app"] for h in historique], "o-", label="Apprentissage")
    ax2.plot(epoques, [h["acc_val"] for h in historique], "o-", label="Validation")
    ax2.set_title("Accuracy")
    for ax in (ax1, ax2):
        ax.set_xlabel("Époque")
        ax.grid(alpha=0.3)
        ax.legend()
    fig.tight_layout()
    fig.savefig(chemin, dpi=150)
    plt.close(fig)


def evaluer(sortie: Path, dossier_donnees: str | None) -> dict:
    decoupage = json.loads((sortie / "decoupage.json").read_text(encoding="utf-8"))
    dossier = Path(dossier_donnees or decoupage["dossier"])
    modele, meta, moteur = charger_modele(sortie)
    print(f"Évaluation avec {moteur}")

    chemins = [c for c, _ in decoupage["test"]]
    verites = np.array([e for _, e in decoupage["test"]])
    probabilites = predire(modele, meta, dossier, chemins)
    predictions = (probabilites >= 0.5).astype(int)

    matrice = confusion_matrix(verites, predictions, labels=[0, 1])
    vn, fp, fn, vp = matrice.ravel()
    metriques = {
        "nb_images_test": int(len(verites)),
        "accuracy": round(float(accuracy_score(verites, predictions)), 4),
        "precision": round(float(precision_score(verites, predictions)), 4),
        "rappel": round(float(recall_score(verites, predictions)), 4),
        "f1": round(float(f1_score(verites, predictions)), 4),
        "specificite": round(float(vn / (vn + fp)), 4),
        "matrice_confusion": {"vrais_negatifs": int(vn), "faux_positifs": int(fp),
                              "faux_negatifs": int(fn), "vrais_positifs": int(vp)},
        "classe_positive": "parasitee",
        "seuil": 0.5,
        "evalue_avec": moteur,
    }
    historique_chemin = sortie / "historique.json"
    if historique_chemin.exists():
        historique = json.loads(historique_chemin.read_text(encoding="utf-8"))
        metriques["nb_epoques"] = len(historique)
        tracer_courbes(historique, sortie / "courbes_apprentissage.png")

    (sortie / "metrics.json").write_text(json.dumps(metriques, indent=2, ensure_ascii=False), encoding="utf-8")
    (sortie / "predictions_test.json").write_text(json.dumps(
        [{"chemin": c, "verite": int(v), "p_parasitee": round(float(p), 5)}
         for c, v, p in zip(chemins, verites, probabilites)]), encoding="utf-8")
    tracer_matrice(matrice, sortie / "matrice_confusion.png")
    print(json.dumps(metriques, indent=2, ensure_ascii=False))
    return metriques


def main() -> None:
    parseur = argparse.ArgumentParser(description="Évaluation du modèle ONNX DiagPalu")
    parseur.add_argument("--sortie", default="training/outputs")
    parseur.add_argument("--data", default=None, help="dossier du dataset (par défaut : celui de decoupage.json)")
    args = parseur.parse_args()
    evaluer(Path(args.sortie), args.data)


if __name__ == "__main__":
    main()
