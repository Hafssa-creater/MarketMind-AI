# MarketMind AI · Espace vendeur
Marwa TOHANI et Hafssa BOUCHBOUK · ENSA Béni Mellal · 20 décembre 2026

## Démo du 20 décembre
Ouvrir MarketMind.html dans un navigateur moderne. Le fichier autonome reprend les résultats agrégés de FastAPI. Cette ancienne démonstration autonome ne nécessite aucune installation ni connexion. Pour la version finale, suivre le README principal.

## Application locale
Python 3.11 et Node 22.12+ ou 24. Depuis la racine du dossier décompressé, installer les dépendances dans un environnement virtuel actif.

```sh
python -m pip install -r requirements-seller.txt
python -m pytest -q tests/test_dashboard.py
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Dans un deuxième terminal, depuis la racine, lancer les commandes suivantes puis ouvrir l’adresse affichée par Vite.

```sh
cd frontend/seller
npm ci
npm run build
npm run dev
```

FastAPI lit catalog_A.parquet, product_insights.parquet et sentiment_A2_predictions.parquet dans data/processed. Relancer le serveur après un changement de données. Les exports privés sont inclus dans l’archive et exclus de GitHub. Le dossier reports/day2 contient les résultats enregistrés. Voir scripts/seller_day2/README.md pour refaire les expériences. Les données Datafiniti Amazon and Best Buy Electronics ont été nettoyées et agrégées sous CC BY-NC-SA 4.0. Provenance et empreintes dans data/manifest.json. Usage académique non commercial, conserver les crédits et la licence. Ne pas publier les données brutes.

## Routes de l’API
- GET /api/seller/dashboard accepte product_id, sentiment (positive, neutral, negative), start et end (dates ISO inclusives). Le navigateur filtre localement les groupes jour et sentiment. Les dates inconnues sont exclues dès qu’une borne est active.
- GET /api/products/{product_id}/insights fournit les agrégats complets de F08.
- GET /api/seller/products/{product_id}/suggestions produit des conseils sur toute la fiche. Deux avis distincts au minimum et un extrait contrôlé sont nécessaires. Un mot du titre doit également confirmer l’élément mis en avant pour F14. La polarité de la phrase peut différer de celle de l’avis entier.
- Pour la version commune, conserver backend/main.py de Customer puis y importer uniquement « from backend.seller.router import router as seller_router » et appeler « app.include_router(seller_router) ». Customer fournit déjà F08. Relancer les tests avec les données du même manifeste. À cette date, la branche commune n'avait pas été modifiée.

## Vérifications
Le 20 décembre, les trois tests passent en mode autonome et sur une copie de Customer a6237a7 avec les routes Seller. Catalogue, comparaison et 20 fiches F08 vérifiés. Les achats complémentaires sont indisponibles faute de données. La recherche et les recommandations sur favoris renvoient 503 sans les modèles locaux de Hafssa, dont tfidf_baseline.joblib. Une répétition commune reste nécessaire.
