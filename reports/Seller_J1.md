# MarketMind AI • Journal Seller du 19 décembre 2026

Marwa TOHANI et Hafssa BOUCHBOUK · Branche seller

## Vérification de l'environnement

Python 3.11.18, Node 24.24.0, npm 11.21.3, CPU disponible, aucun GPU détecté dans l'environnement distant. Les cinq tests couvrent la route existante /api/health, le nettoyage, les exports Parquet, la séparation et les trois pipelines sur des exemples artificiels temporaires. Aucun score expérimental n'en est conservé. Compilation Vite réussie. Le tableau de bord affiche un état vide. Les cellules du notebook ont été testées dans IPython sans corpus et validées par nbformat. Le noyau Jupyter externe n'a pas démarré lors de cet essai.

## Choix des données au 19 décembre

[Amazon Reviews 2023](https://amazon-reviews-2023.github.io/) fournit les avis et métadonnées Electronics. Les deux URL ont répondu HTTP 200 aux requêtes HEAD. Les archives pèsent environ 6,47 et 1,31 Go. [Les diffuseurs](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/discussions/1) ne fixent pas de licence. Selon la fiche S1, attendre une base documentée pour la collecte, la conservation et la remise. Aucune archive utilisée. Ne pas exposer les avis dans une démo publique sans droits adaptés. Un corpus alternatif exige une coordination avec Hafssa avant de modifier les clés, la catégorie ou les sources.

## Reproduction depuis la racine

Dans un environnement Python 3.11 propre, exécuter les commandes suivantes.

```sh
python -m pip install -r requirements-seller.txt
python -m pytest -q tests/test_seller_j1.py
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Dans un deuxième terminal, depuis frontend/seller, exécuter `npm ci`, puis `npm run build` et `npm run dev`. Le proxy Vite relaie /api vers le port 8000.

### ELMo

Dans un environnement distinct Python 3.9.25, installer requirements-elmo.txt. Décompresser le [modèle anglais NLPL 193](https://vectors.nlpl.eu/repository/20/193.zip) dans models/english. SHA-256 de l'archive vérifiée localement `7c785a589c05d0f6b7cee2269e5d6d7f4b74cc9aacc5bcdddc6a85ccd405970f`. La lecture directe du ZIP est lente. Exécuter `python scripts/check_elmo.py models/english`. Résultat observé avec le dossier décompressé, un lot de 1 phrase × 2 mots × 1 024 valeurs finies. Cela vérifie la compatibilité, pas la performance sur B2.

## Procédure après confirmation des droits

1. Conserver les fichiers autorisés Electronics.jsonl.gz et meta_Electronics.jsonl.gz sous data/raw, hors Git. Vérifier le schéma pilote avec Hafssa. Les champs du catalogue sont provisoires. product_id reprend parent_asin. review_id dépend du produit et d'une empreinte du texte normalisé.
2. Exécuter `python scripts/seller_j1.py prepare --rights-ref "référence du document applicable"` en remplaçant la référence par le justificatif réel. Cette option ne constitue aucune autorisation. Les cibles pilotes sont 200 produits, 1 000 avis A2 et 2 000 B2. Le mode --full vise 3 000, 10 000 et 30 000 dans un espace propre. Vérifier les volumes obtenus avant tout entraînement.
3. Les exports restent sous data/processed/seller. Le manifeste local consigne les empreintes et les exclusions. La présélection des premières métadonnées, la lecture séquentielle et la langue détectée peuvent biaiser la couverture. Les doublons sont contrôlés par texte normalisé, sans détection sémantique des paraphrases. Vérifier les extraits manuellement avant de les communiquer, même après masquage automatique.
4. Comparer l'empreinte SHA-256 du pilote sur les deux PC. Vérifier les répartitions de classes et les partitions. Dans blind.json, lire chaque avis sans regarder ses étoiles. Marwa complète manual avec negative, neutral ou positive et mixed avec oui ou non. Pour un avis mixte, choisir la polarité dominante ou neutral si les opinions se compensent. Conserver le texte et l'identifiant.
5. Après validation des contrôles, exécuter `python scripts/seller_j1.py train --catalog-sha EMPREINTE_VERIFIEE`. Le script mesure l'accord, entraîne sur train et compare sur validation. Les modèles et metrics.csv restent dans le dossier privé. Le test indépendant et A2 sont réservés à la suite du projet. Réexécuter notebooks/02_seller.ipynb.

## Éléments pour le rapport

Le protocole sépare les produits avant la vectorisation afin de mesurer la généralisation à des produits inconnus. Les étoiles ne servent qu'à créer les classes de B2. Le prétraitement conserve les négations. Les premiers modèles comparent Naive Bayes sur les fréquences brutes et deux classificateurs linéaires sur TF-IDF. Le macro-F1 attribue un poids égal à chaque sentiment. Ces choix décrivent le protocole prévu. Les effectifs, exemples réels et résultats restent à renseigner.
