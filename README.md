# MarketMind AI

**Marwa TOHANI · Hafssa BOUCHBOUK**  
ENSA Béni Mellal · IAC S3 · NLP & Text Mining

MarketMind AI aide les clients à comparer des produits électroniques et les vendeurs à comprendre les avis. Le catalogue de démonstration regroupe **20 produits et 3 045 avis**.

[![Voir la démonstration de MarketMind AI, espaces client et vendeur](docs/demo/apercu.jpg)](docs/demo/MarketMind-AI.mp4?raw=true)

**[Voir ou télécharger la vidéo · 48 s · Full HD avec musique](docs/demo/MarketMind-AI.mp4?raw=true)**

- **Espace client** — consulter le catalogue, enregistrer des favoris, comparer des produits et explorer les avis.
- **Espace vendeur** — filtrer les avis par produit, période et sentiment, exporter la sélection en CSV et examiner les thèmes récurrents. Dans la vidéo, le filtre négatif isole 9 des 475 avis de l’enceinte Sony SRS-XB30.

## Lancer la plateforme

Prérequis pour Windows avec PowerShell, macOS ou Linux — Git, Python 3.11, Node.js 22.12+ ou 24 et npm. Les deux espaces utilisent la même API FastAPI et le même projet React dans `frontend/`.

### 1. Récupérer la branche principale

```bash
git clone --branch main https://github.com/Hafssa-creater/MarketMind-AI.git
cd MarketMind-AI
```

Si vous avez déjà une copie locale, sauvegardez vos modifications puis exécutez `git switch main` et `git pull --ff-only origin main`.

### 2. Placer les fichiers privés

**Le clonage seul ne fournit ni les données ni les modèles.** Demandez la livraison privée au binôme et conservez les noms ci-dessous. Ne publiez pas ces fichiers dans Git.

| Dossier | Fichiers à placer |
| --- | --- |
| `data/processed/` | `catalog_A.parquet`, `reviews_A.parquet`, `sentiment_B2.parquet` |
| `data/processed/` | `sentiment_A2_predictions.parquet`, `product_insights.parquet`, `aspect_evidence.parquet` de la même livraison Seller |
| `models/customer/` | `tfidf_baseline.joblib` et les dossiers complets `sbert_encoder/` et `distilbert_esci/` pour la recherche et les recommandations |

Sans les modèles Customer, le catalogue, les favoris, la comparaison et le tableau de bord fonctionnent avec les six fichiers Parquet. Seuls les modèles de provenance vérifiée doivent être chargés. Les données adaptées proviennent de [Datafiniti](https://www.kaggle.com/datasets/datafiniti/amazon-and-best-buy-electronics) sous licence CC BY-NC-SA 4.0 selon le [manifeste](data/manifest.json).

### 3. Démarrer l’API dans le premier terminal

Depuis la racine sous Windows PowerShell, sans activation du venv

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-app.txt
.\.venv\Scripts\python.exe -m nltk.downloader wordnet averaged_perceptron_tagger_eng
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
```

Sous macOS ou Linux

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-app.txt
.venv/bin/python -m nltk.downloader wordnet averaged_perceptron_tagger_eng
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
```

Vérifiez que [le serveur répond](http://127.0.0.1:8001/api/health) avec `status` égal à `ok`. Ce contrôle confirme le démarrage du serveur. Les données et modèles sont chargés à la demande.

### 4. Démarrer React dans un deuxième terminal

Ouvrez un autre terminal à la racine du dépôt. Laissez le premier ouvert.

```bash
cd frontend
npm ci
npm run dev
```

Ouvrez [l’espace client](http://127.0.0.1:5173/customer), [l’espace vendeur](http://127.0.0.1:5173/seller) ou [la documentation API](http://127.0.0.1:8001/docs). Vite relaie les appels `/api` vers le port 8001.

Pour les lancements suivants, seules les commandes Uvicorn et `npm run dev` sont nécessaires si les dépendances sont inchangées. Utilisez `Ctrl+C` dans chaque terminal pour arrêter les serveurs.

### Si une page ne se charge pas

- **Port déjà utilisé** — arrêtez le serveur précédent sur 5173 ou 8001.
- **Données indisponibles** — contrôlez les six fichiers, leurs versions et les messages du terminal FastAPI. Le ZIP Seller final ne contient que deux des six fichiers.
- **Recherche indisponible** — contrôlez les trois artefacts Customer et les ressources NLTK. Le chargement des modèles est local.

## Tests et résultats

Le [bilan final](reports/FINAL_VERSION.md) contient les résultats des tests du 26 décembre 2026 : 15 tests Python et 68 contrôles HTTP réussis.

Avec le serveur actif, lancer depuis la racine :

```powershell
python -u scripts/check_customer_api.py
python -m pytest -q tests/test_dashboard.py
```

Le script HTTP utilise le port 8001 par défaut (`MARKETMIND_API_URL` pour le modifier). Il vérifie les données, le catalogue, les quatre méthodes de recherche, les recommandations, les comparaisons et les 20 fiches produits. Les tests du dashboard nécessitent les fichiers Seller.

### Validation complète (avec les données et modèles privés)

Arrêter les serveurs, activer l'environnement Python des notebooks et placer `MarketMind_Seller_Aspects_Final.zip` à la racine ou dans Downloads. Prévoir aussi les données B1, les modèles privés et le noyau Jupyter `marketmind-ai`.

```powershell
git pull --ff-only origin main
python -u scripts/finalize_project.py
```

Si le ZIP est ailleurs, utiliser `--seller-zip "chemin_du_zip"`. Le script vérifie les empreintes des fichiers, sauvegarde les anciens exports, installe les deux Parquet Seller, lance les tests, compile React et exécute le notebook d'application. Il ne réentraîne aucun modèle. Les résultats sont enregistrés dans `data/processed/final_validation.json` et `data/processed/03_application_final.ipynb`. Les deux fichiers et le ZIP restent privés. Les empreintes finales sont dans `reports/day2/final_delivery.json` ; `reports/day2/audit.json` documente l'ancienne version.

Les tests techniques ne mesurent pas la pertinence des recherches sur A1. Le parcours dans le navigateur reste à vérifier et les produits complémentaires (F06) sont indisponibles faute de données fiables.

## Évaluation sur de nouvelles requêtes (A1)

Pour mesurer la pertinence du moteur sur le catalogue réel, recueillir des recherches de volontaires dans `data/raw/a1/queries.txt`, sans données personnelles.

```powershell
python scripts/prepare_a1.py --category Electronics
python scripts/evaluate_a1.py --prepare
```

Une personne indépendante attribue les classes E/S/C/I dans `data/raw/a1/qrels.csv` sans consulter les prédictions. Ensuite :

```powershell
$ref = Read-Host "Reference reelle de l'annotation independante"
python scripts/evaluate_a1.py --evaluate --annotation-ref "$ref"
```

Les mesures sont enregistrées dans `data/processed/a1_evaluation.json`. Cette évaluation n'a pas été réalisée sur un A1 annoté ; les scores du rapport concernent B1.

## Images des produits

Le catalogue ne contient pas d'image dans la colonne `image_url`. Les produits sans photo sont représentés par un pictogramme. Pour ajouter une photo locale correspondant au produit et dont l'utilisation est autorisée, la placer dans `frontend/public/product-images/` :

```json
{
  "<product_id existant>": {
    "src": "/product-images/<nom-fichier>.webp",
    "source": "<URL de provenance ou crédit du propriétaire>",
    "license": "<licence ou autorisation de réutilisation>"
  }
}
```

Ajouter cette entrée à `frontend/public/product-images.json`. Une URL HTTPS d'origine autorisée peut également être utilisée. Les images restent séparées du Parquet et une image indisponible est remplacée par un pictogramme.

### Photos référencées dans Datafiniti

Le CSV contient une colonne `imageURLs`. Pour retrouver les liens associés aux identifiants et titres des produits :

```powershell
python scripts/prepare_product_image_links.py
```

Le fichier `frontend/public/product-image-links.json` reste local et ignoré par Git. Le script ne télécharge aucune image. Sur localhost, les cartes peuvent afficher les liens HTTPS des photos avec leur source (12 essais maximum par produit). Hors localhost, seules les images documentées dans `product-images.json` sont utilisées. La licence du dataset ne garantit pas les droits sur les photos des marchands. Vérifier les droits avant publication.

### Choisir une photo

Les références non contrôlées portent la mention « À vérifier ». Les produits Alpine (titre ambigu), Bowers & Wilkins P7 (câble affiché) et Flipside 300 Backpack (image d'attente) sont masqués par défaut. Dans la fiche, ouvrir **Vérifier / choisir la photo** pour choisir la référence correcte ou la masquer. Le choix est conservé dans le navigateur et ne modifie pas le catalogue. Si le lien choisi devient indisponible, le pictogramme est affiché.
