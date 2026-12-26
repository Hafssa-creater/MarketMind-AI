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

## Validation et limites

Le [bilan du 26 décembre 2026](reports/FINAL_VERSION.md) consigne les 15 tests et les 68 contrôles HTTP réussis sur le poste disposant de tous les modèles. Ces contrôles techniques ne mesurent pas la pertinence sur de nouvelles requêtes A1. La suggestion de produits complémentaires (F06) reste désactivée faute de preuves suffisantes de coachat. Les prix manquants restent signalés.

### Procédure facultative de validation complète pour le binôme

Le bilan des contrôles et les limites sont consignés dans [reports/FINAL_VERSION.md](reports/FINAL_VERSION.md).
Le ZIP final Seller est un artefact privé : ne pas le publier. Il est enregistré sous le nom
`MarketMind_Seller_Aspects_Final.zip`. Les anciennes empreintes de `reports/day2/audit.json` restent
historiques ; les deux nouveaux Parquet sont identifiés dans `reports/day2/final_delivery.json`.

Depuis la racine, avec l’environnement complet des notebooks, les données B1, les modèles privés et le noyau Jupyter marketmind-ai et les serveurs arrêtés :

```powershell
git pull --ff-only origin main
python -u scripts/finalize_project.py
```

Cette commande installe les deux exports ensemble après vérification des empreintes et rapprochement
avec les avis et prédictions A2, sauvegarde les anciennes versions, exécute les tests, compile React
et exécute une copie privée de notebook 03 (noyau marketmind-ai). Le ZIP est recherché à la racine
ou dans Downloads ; sinon utiliser `--seller-zip "chemin_du_zip"`. Aucun téléchargement des corpus,
réentraînement ou modification de l'audit historique. Le bilan local est
`data/processed/final_validation.json`. Il ne vaut pas validation de la pertinence A1, du cross-selling positif
ou du parcours navigateur.

### Tests (depuis la racine, le serveur actif pour les tests HTTP)
```powershell
python -u scripts/check_customer_api.py
python -m pytest -q tests/test_dashboard.py
```
Le port HTTP de test est configurable par MARKETMIND_API_URL (8001 par défaut). Le script de validation finale contrôle les empreintes B1/A/B2 et des exports Seller finals, la pagination, les quatre méthodes de recherche, les recommandations, les comparaisons à 2–3 produits, l'état F06 et les insights des 20 produits. Les tests du dashboard requièrent les exports locaux Seller. Les checks HTTP ne mesurent pas la qualité de pertinence sur A1 et ne remplacent pas le parcours interactif des favoris et des autres écrans.

### Évaluation indépendante A1 (facultative pour le lancement, requise pour les métriques A1)
Lorsque de vraies requêtes de volontaires ont été collectées dans `data/raw/a1/queries.txt` (sans données personnelles) :
```powershell
python scripts/prepare_a1.py --category Electronics
python scripts/evaluate_a1.py --prepare
```
Une personne indépendante renseigne les labels E/S/C/I de toutes les paires dans
`data/raw/a1/qrels.csv`, sans voir les prédictions. Ensuite, avec la référence réelle d'annotation :
```powershell
$ref = Read-Host "Reference reelle de l'annotation independante"
python scripts/evaluate_a1.py --evaluate --annotation-ref "$ref"
```
Le fichier privé `data/processed/a1_evaluation.json` contient les mesures calculées sur A1,
sans réglage des modèles ni invention de jugements. En l'absence de ce corpus, ne pas les déclarer.

### Photos du catalogue dans l'interface
Le corpus A historisé ne fournit aucune image dans `image_url` (20 valeurs manquantes sur 20). Le frontend indique clairement cette absence avec un pictogramme lié au type de produit, sans le présenter comme une photo. Si une image correctement identifiée et autorisée est disponible, la placer dans `frontend/public/product-images/` et renseigner `frontend/public/product-images.json` avec une entrée par identifiant exact du catalogue :
```json
{
  "<product_id existant>": {
    "src": "/product-images/<nom-fichier>.webp",
    "source": "<URL de provenance ou crédit du propriétaire>",
    "license": "<licence ou autorisation de réutilisation>"
  }
}
```
Cet exemple est un gabarit, pas une donnée réelle. L'enregistrement doit correspondre au modèle exact du produit ; les champs source et licence servent à documenter une vérification humaine. Ne pas ajouter d'images non autorisées ou des photos générées présentées comme des produits réels. Les visuels applicatifs restent séparés du Parquet gelé et de ses empreintes. Les liens cassés reviennent automatiquement au pictogramme.

#### Références d'images d'origine
Le CSV brut contient `imageURLs`. Pour associer les références originales aux identifiants **et titres** du corpus A sans changer ses empreintes :
```powershell
python scripts/prepare_product_image_links.py
```
L'export `frontend/public/product-image-links.json` est local et ignoré par Git. Le script n'effectue aucune requête réseau et ne télécharge aucune photo. Sur localhost, les cartes affichent directement les références d'images d'origine provenant des CDN marchands identifiés. Le navigateur utilise HTTPS, sans copier les photographies dans le dépôt ; l'aperçu externe est crédité et limité à 12 essais par produit. En cas de liens indisponibles, un pictogramme et le lien source restent disponibles. Cet aperçu local ne garantit ni la correspondance visuelle, ni la disponibilité, ni la licence des images. La licence des données tabulaires ne constitue pas en elle-même une confirmation des droits des photos référencées.
Lorsque les droits d'affichage sont établis, `product-images.json` peut aussi documenter une URL **HTTPS** originale appartenant aux références du produit, avec son crédit et sa licence/autorisation, ou une image locale autorisée comme ci-dessus. Hors localhost, seules les entrées documentées sont intégrées dans les cartes. Les références externes non documentées ne constituent pas des photos autorisées pour publication. Ne pas publier les exports ou des images externes sans vérifier les conditions applicables.

#### Vérification visuelle locale
Une URL valide peut montrer un accessoire plutôt que le produit. Les références visibles non contrôlées portent la mention « À vérifier ». Les trois cas observés (titre `Alpine` trop générique avec marque source Glengery, et casque `Bowers & Wilkins P7 Wired Over Ear Headphones` dont une référence montre un câble, et sac `Flipside 300 Backpack (Black)` avec image d’attente) sont masqués par défaut en attente de vérification. Dans la fiche produit, choisir **Vérifier / choisir la photo**, parcourir les références, puis retenir une photo du modèle exact ou masquer la photo. Le choix est enregistré dans le stockage local du navigateur, par identifiant, titre et URL : il s'applique aussi aux cartes et aux fiches de recherche, sans changer le corpus. Un choix indisponible ne revient jamais à une référence non vérifiée. Ce contrôle ne constitue pas une autorisation de réutilisation et reste limité à localhost.
