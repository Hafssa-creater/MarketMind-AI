# C-DE08 — Bilan individuel Customer Intelligence
Date : 17 décembre 2026 — Hafssa — branche customer

## Statut
Préparation individuelle : bilan établi, GO commun non accordé.
- C-DE01 diagnostic : validé précédemment (Windows, Python 3.11.9, GPU NVIDIA T1200 4 Go ; Colab T4 testé).
- C-DE02 environnement Python : validé précédemment ; nbclient 0.11.0 et nbformat 5.11.1 installés ensuite pour l'exécution en terminal, dépendances à harmoniser.
- C-DE03 infrastructure : partielle ; FastAPI testé, GitHub privé et branches opérationnelles. Frontend React/Vite/Tailwind bloqué par SSL npm lors des tentatives locales. Script setup.ps1 non finalisé.
- C-DE04 acquisition ESCI : validée, source officielle Apache-2.0 et NOTICE, tailles et SHA-256 vérifiés après transfert via Colab/Drive.
- C-DE05 EDA : validée (commit b173184, notebook exécuté).
- C-DE06 B1 : validée pour le périmètre et les contrôles réalisés (commit 1ac4c56, manifeste et notebook exécutés).
- C-DE07 A1 : partielle ; protocole (63b5300) et script (af65a05), test synthétique exécuté localement avec succès selon sortie PowerShell communiquée. Aucune collecte authentique confirmée.

## Résultats observés
ESCI : 2 621 288 exemples, 1 814 924 lignes produits. Périmètre US : 1 818 825 exemples, 1 215 854 lignes produits. Jointure référentielle 100 %, aucun doublon de paire, conflit de labels ou label invalide détecté. Descriptions produits US manquantes : 46,86 % ; titres renseignés.

B1 pilote : 2 035 paires, contrôles réussis.
B1 de travail : 30 010 paires, 18 006 train, 4 500 val, 7 504 test. Seed 42.
| Classe | Train | Val | Test |
|---|---:|---:|---:|
| E | 12149 | 2986 | 4896 |
| S | 3847 | 875 | 1674 |
| C | 317 | 148 | 164 |
| I | 1693 | 491 | 770 |

Trois paires train retirées pour éliminer le recouvrement de requêtes avec le test officiel. Aucun recouvrement de requêtes normalisées ni de query_id entre splits du corpus final. Produits communs : train/val 100, train/test 159, val/test 43. L'évaluation concerne des requêtes distinctes, non exclusivement des produits inconnus. Échantillonnage aléatoire par groupes entiers ; écart maximal de distribution des classes 2,82 points. 15 269 descriptions restent nulles.

B1 : data/processed/relevance_B1.parquet, 9 012 610 octets.
SHA-256 : 23bb8cc49650f08df64567f341a92e3b4647844031e1c6a3da138d6abd3b4e2a.
Source, règles et autres empreintes dans data/manifest.json. Les Parquet restent locaux.

A1 smoke : 10 requêtes synthétiques, zéro doublon, zéro recouvrement textuel normalisé avec le B1 de travail, 10 lignes exportées dans queries_A1_smoke.parquet. Ce fichier est strictement réservé au test technique et ne constitue ni une collecte réelle, ni une évaluation de pertinence. A1 réel doit être collecté, documenté et jugé sur le catalogue gelé.

## Reproduction
Depuis la racine, environnement .venv actif, données brutes ESCI disponibles :
- notebook notebooks/01_customer.ipynb, kernel marketmind-ai.
- Exécution terminal avec nbformat et nbclient si nécessaire (fermer le notebook dans VS Code avant synchronisation).
- Test A1 synthétique : python scripts/prepare_a1.py --smoke, avec fichier data/raw/a1/queries_smoke.txt.
- A1 authentique : après collecte volontaire réelle et catégorie confirmée, python scripts/prepare_a1.py --category "<catégorie confirmée>", avec data/raw/a1/queries.txt. Vérifier et documenter le nombre réel et la provenance, et compléter les contrôles A/B et les jugements avant évaluation.

## Réserves et prochaine décision commune
- Vérifier Seller : environnement, droits Reviews 2023, catalogue pilote A (schéma et empreinte identiques sur les deux PC), B2/A2 et audit de séparation. Au moment du bilan, data/manifest.json et notebooks/02_seller.ipynb non retrouvés sur la branche seller via GitHub ; cela ne prouve pas l'absence de travaux locaux.
- Confirmer catégorie, audit indépendant A/B, plan de collecte A1 (10 pilote, 50 cible), qrels et gel avant inférence.
- Initialiser et tester le frontend commun sans désactiver TLS ; confirmer ELMo isolé et couverture académique avec le professeur.
- Harmoniser les dépendances et le setup, vérifier les éventuelles modifications locales sauvegardées dans un stash avant intégration.
- Publier le bilan commun GO/NO-GO dans la discussion 00. Aucun entraînement NLP ni fonctionnalité F01–F08 ne sont déclarés réalisés à ce stade.

## Complément — C2 à C4 (17 décembre 2026)
Résultats des sorties PowerShell communiquées par Hafssa, sans réexécution des tests.

| Bloc | Fichiers / commits | Résultat |
|---|---|---|
| C2 | backend/customer/text.py (348e1e0, e1e3b06) | Normalisation, stopwords, stemming et lemmatisation WordNet/POS testés ; négation et chiffres conservés dans l'exemple B1. |
| C2 | scripts/train_customer_baselines.py (e005073, da8d4e0) | Empreinte et splits B1 vérifiés ; test TF-IDF synthétique : 9 termes, 3 paires, matrice (3, 27), mots inconnus et rechargement OK. LR/SVM/RF préparés mais non entraînés. |
| C3 | backend/customer/router.py, backend/main.py, frontend/src/customer/CustomerPage.jsx (e5e54ac), scripts/check_customer_api.py (616494d) | Swagger disponible et 7/7 tests HTTP du squelette réussis (200, 422, 503 attendus). Catalogue et recherche non raccordés, frontend non compilé. |
| C4 | scripts/check_customer_embeddings.py (4ac5f9b) | FastText (32,), Doc2Vec (32,), SBERT (2,384), DistilBERT (1,14,768) ; tests techniques réussis. CUDA détecté ; inférence préentraînée effectuée sur CPU. |

Gensim : 0,04 s sur exemples artificiels. SBERT : chargement et encodage 3,55 s ; DistilBERT : 209,91 s, téléchargement inclus. Ces durées ne sont pas des mesures comparables de performance sur B1. Avertissements HF Hub (requêtes non authentifiées, cache Windows sans symlinks, poids de tête MLM non utilisés lors du chargement de l'encodeur) non bloquants pour ce test.

Le GO commun reste non confirmé. Les tests techniques ne démontrent ni les performances ESCI ni l'achèvement de F01–F08. Priorité après GO : exécuter la baseline C2 sur B1, documenter les métriques et erreurs dans le notebook 01, puis réaliser les expériences C4 sur des splits comparables. Aucun nouveau script de vérification nécessaire à ce stade.

## Adaptation de la coordination — 17 décembre 2026
À la demande de Hafssa, poursuivre Customer Intelligence de manière autonome : la collègue travaille désormais dans un autre projet. Conserver les contrats V2 et la possibilité d'une intégration ultérieure.

Décision de préparation individuelle : CUSTOMER-B1-LOCAL-20261217 (GO limité aux expérimentations B1). Cette décision ne constitue ni un GO commun, ni une validation du professeur. Elle adapte le séquencement V2 pour ne pas bloquer B1 en l'absence d'artefacts Seller. Justification : B1 réel et empreinte vérifiés, séparation des groupes de requêtes, prétraitement et TF-IDF testés, bibliothèques disponibles. Aucun corpus A utilisé pour ajuster les modèles. Sélection sur validation ; résultats de test à conserver sans réglage ultérieur.

Hafssa préparera un catalogue pilote et des avis réels Reviews 2023 si les conditions d'utilisation académique sont confirmées, avec schémas V2, audit A/B et requêtes A1 authentiques avant évaluation indépendante. Pour F08, une synthèse extractive/statistique autonome sur les avis réels est envisagée si les artefacts Seller restent indisponibles ; elle ne sera pas présentée comme sortie d'un classifieur Seller. Les exigences académiques collectives, ELMo et la répartition du travail restent à confirmer auprès du professeur. Aucun résultat ni fonctionnalité supplémentaire n'est déclaré acquis.

Prochaine action : lancer C2 avec python scripts/train_customer_baselines.py --train --go-ref CUSTOMER-B1-LOCAL-20261217 ; consigner les métriques réellement obtenues.
