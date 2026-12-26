# MarketMind AI V2

Mini-projet NLP & Text Mining — ENSA Béni Mellal, cycle ingénieur IAC, S3.
Hafssa Bouchbouk (Customer) · Marwa Tohani (Seller).

## Objectif
Prototype académique de commerce intelligent : recherche hybride et classification ESCI, favoris, recommandation, comparaison, analyse des avis et aide à la décision vendeur.

## Version finale intégrée — livraison Seller du 26 décembre 2026

Le bilan des contrôles et les limites sont consignés dans [reports/FINAL_VERSION.md](reports/FINAL_VERSION.md).
Le ZIP final Seller est un artefact privé : ne pas le publier. Il est enregistré sous le nom
`MarketMind_Seller_Aspects_Final.zip`. Les anciennes empreintes de `reports/day2/audit.json` restent
historiques ; les deux nouveaux Parquet sont identifiés dans `reports/day2/final_delivery.json`.

Depuis la racine, avec le venv existant et les serveurs arrêtés :

```powershell
git pull --ff-only origin integration
python -u scripts/finalize_project.py
```

Cette commande installe les deux exports ensemble après vérification des empreintes et rapprochement
avec les avis et prédictions A2, sauvegarde les anciennes versions, exécute les tests, compile React
et exécute une copie privée de notebook 03 (noyau marketmind-ai). Le ZIP est recherché à la racine
ou dans Downloads ; sinon utiliser `--seller-zip "chemin_du_zip"`. Aucun téléchargement des corpus,
réentraînement ou modification de l'audit historique. Le bilan local est
`data/processed/final_validation.json`. Il ne vaut pas validation de la pertinence A1, du cross-selling positif
ou du parcours navigateur.

## Application commune

La branche `integration` réunit les deux historiques. Elle conserve les fichiers standalone Seller comme référence ; **l'application commune se lance depuis `frontend/`**, pas depuis `frontend/seller/`. Un même serveur FastAPI et les mêmes données servent les deux espaces. La route F08 est enregistrée une seule fois.

### Données locales (ne pas publier les données brutes)
Les fichiers Parquet historiques Datafiniti (CC BY-NC-SA 4.0, [source](https://www.kaggle.com/datasets/datafiniti/amazon-and-best-buy-electronics), données adaptées) et les modèles restent locaux. Conserver le manifeste et les crédits.

- `data/processed/catalog_A.parquet`, `reviews_A.parquet`, `sentiment_B2.parquet` : données communes.
- `data/processed/product_insights.parquet`, `aspect_evidence.parquet`, `sentiment_A2_predictions.parquet` : exports privés Seller issus de la même préparation. Ils sont requis pour F08 et le dashboard final ; ne pas les fabriquer. Si aucun export de synthèse ou prédiction Seller n’est présent, seule la synthèse descriptive Customer est disponible, explicitement signalée.
- `models/customer/tfidf_baseline.joblib`, `sbert_encoder/`, `distilbert_esci/` : artefacts Customer pour recherche/recommandations. Réutiliser les modèles entraînés.

### Lancement sous Windows
Depuis la racine, environnement Python existant activé (Python 3.11 ; dépendances déjà préparées par les deux membres). Ne pas réinstaller tous les modèles. Node.js 22.12+ / 24 recommandé.

Terminal 1 :
```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
```

Terminal 2 :
```powershell
cd frontend
npm ci
npm run build
npm run dev
```

Ouvrir http://127.0.0.1:5173/ : navigation Client / Vendeur. OpenAPI : http://127.0.0.1:8001/docs.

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

## État et limites
- F01–F05 et F07 sont implémentées. F08 est raccordée au chargeur Seller ; les sorties locales communiquées par Hafssa sur l'intégration (14/14 checks HTTP historiques, 4/4 tests dashboard) confirment `source=seller` avec les exports privés. Le parcours interactif complet et la nouvelle validation étendue restent à exécuter.
- F06 : état indisponible transparent (pas de preuve de co-achat et classe C insuffisamment fiable). Aucune relation de complémentarité inventée.
- A1 authentique, jugements indépendants, métriques sur A1 et validation complète de bout en bout restent à terminer. Les compilations frontend des révisions d'intégration précédentes ont réussi et les captures locales montrent les deux espaces. Le notebook 03 contient les parcours Customer et Seller ; la copie exécutée est produite localement par le script final.
- Les prix, images et descriptions absents du catalogue ne sont pas inventés.
- Les branches `customer` et `seller` restent intactes ; intégrer dans `main` seulement après tests et revue commune.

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
