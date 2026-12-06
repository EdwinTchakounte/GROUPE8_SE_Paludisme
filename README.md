# DiagPalu : système expert d'aide au diagnostic du paludisme

Projet du **Groupe 8**, cours Intelligence Artificielle et Systèmes Experts
(ENSPD, Université de Douala, GLO 5 Alternance).

- TCHAMBA TCHAKOUNTE Edwin (24G01867)
- SONHAFOUO MANFOUO Jeannia (24G01808)
- KAMENI PADJI Darcel Andrea (24G01764)

> Outil pédagogique d'aide à la décision. Ne remplace pas l'avis d'un professionnel de santé
> ni un examen de laboratoire.

## Principe

DiagPalu combine :
1. un **système expert à base de règles** (chaînage avant et arrière, facteurs de certitude MYCIN, explications) ;
2. un **CNN** exporté en ONNX qui classe des cellules sanguines (parasitée / saine) ;
3. une **fusion par règles** qui propose une orientation (O1 à O4).

L'application est un **serveur web local** (FastAPI) qui ouvre automatiquement le navigateur.
Elle fonctionne hors ligne, sous Windows et Linux.

## Lancer en développement

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
python -m app.main
pytest -q
```

## Documentation

- `docs/CONSIGNE.md` : consigne de l'enseignant
- `docs/SPEC.md` : spécification fonctionnelle

## Construire et livrer

```bash
bash build/build.sh                     # exécutable Linux (build/dist/DiagPalu)
python build/preparer_livraison.py      # arborescence de la clé USB (livraison/)
```

L'exécutable Windows est construit par GitHub Actions (artefact « DiagPalu-Windows »),
à placer dans `build/artefacts/windows/` avant de lancer `preparer_livraison.py`.
