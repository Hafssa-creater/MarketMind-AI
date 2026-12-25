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


## Audit de clôture Customer et intégration — 25 décembre 2026
Périmètre audité : commit `d669c2c` de la branche integration, guides V2, cahier des charges original, rapports déposés et exécutions PowerShell/captures transmises par Hafssa. Il s'agit d'une revue documentaire et de code, pas d'une réexécution des entraînements ni d'une inspection directe des fichiers privés de son PC.

### Fonctionnalités
| ID | État et preuve |
|---|---|
| F01 | Catalogue SQLite à partir du Parquet contrôlé, 20 produits historiques ; API et affichage observés, pagination et filtre dans le code. |
| F02 | BM25, TF-IDF, SBERT et RRF hybride implémentés. Hybride choisi sur validation B1 : nDCG@10 0,9038 ; test B1 0,8893 et Recall@10 0,6188 sur 397 requêtes. Pas encore de mesure A1 sur le catalogue Datafiniti. |
| F03 | DistilBERT sélectionné par macro-F1 validation (0,4177) ; test indépendant par requêtes B1 : accuracy 0,6623 et macro-F1 0,4143. F1 classe C = 0. Le modèle renvoie labels/prédictions, pas des jugements humains. |
| F04 | Ajout/retrait et stockage localStorage implémentés ; captures montrent deux favoris. Rechargement et suppression à tester en parcours complet. |
| F05 | Profil moyen de vecteurs SBERT des favoris, cosinus, exclusion des favoris, état vide ; API déjà testée. Qualité de recommandations non évaluée par des jugements utilisateur. |
| F06 | Non réalisé positivement : aucune preuve de co-achat dans les 20 fiches et rappel/F1 C insuffisants. L'API et la fiche indiquent l'indisponibilité ; pas de compléments inventés. |
| F07 | Comparaison 2–3 fiches, notes et caractéristiques ; prix non renseigné. API testée sur deux produits et cas invalide. |
| F08 | Intégration des insights Seller confirmée par les sorties HTTP transmises et tests dashboard 4/4 ; contrôle des 20 fiches partagé. |

### Exigences académiques
- B1 : 30 010 paires, 18 006 train / 4 500 validation / 7 504 test ; requêtes séparées, certains produits partagés. A : 20 produits et 3 045 avis ; B2 : 4 035 avis avant exclusion Seller de deux recouvrements lexicaux supplémentaires (3 210 / 381 / 442 après exclusion). Les rapports Customer portent tous le SHA-256 B1 du manifeste. L'empreinte catalogue de l'audit Seller correspond au manifeste.
- Les neuf représentations (BoW, TF-IDF, Word2Vec, GloVe, FastText, BERT, Doc2Vec, SBERT, ELMo) figurent dans les résultats chiffrés Seller, avec dimensions ; Customer documente cinq représentations. Les huit familles/modèles visés par le plan sont couverts collectivement (NB, LR, SVM, RF, RNN, LSTM, GRU, Transformer). Le professeur n'impose pas toutes les combinaisons ; la répartition en deux tâches reste à justifier.
- DistilBERT est le meilleur des sept essais Customer selon macro-F1 validation ; les matrices et analyses d'erreurs figurent dans le notebook 01. Seller sélectionne BERT figé + LR sur validation ; test B2 : accuracy 0,8891, macro-F1 0,5733, rappel neutre 0,1429. TF-IDF pondéré obtient 0,5753 sur test, sans changement post-test de sélection.
- Les notebooks 01, 02 et 03 contiennent respectivement 27/27, 14/14 et 3/3 cellules de code avec compteur et aucune sortie d'erreur enregistrée. Ce constat ne démontre pas une exécution intégrale à neuf.
- Corpus A1 réel : absent du manifeste à cette révision. Seul le smoke test de 10 requêtes synthétiques est documenté. Aucun fichier de jugements, export de prédictions A1 ni métrique A1 indépendant confirmé. Le notebook 03 concerne surtout l'application Seller ; ajouter la partie Customer.
- Le dépôt ne contient pas de rapport académique final ni de présentation orale finale visibles ; les livrables peuvent exister ailleurs, à confirmer. Sources brutes, corpus et modèles doivent rester en stockage autorisé ; le recours à Datafiniti et le faible volume de A doivent être justifiés. Les photos externes sont des références locales, droits et modèle exact non vérifiés. La catégorie « Alpine » demeure ambiguë.

### Validation locale restante
Le vérificateur HTTP existant est étendu pour contrôler les empreintes locales, quatre méthodes de recherche, pagination/filtres, recommandations, comparaisons, les 20 états F06 et les 20 fiches F08 avec les totaux Seller. Compilation Python et essai isolé avec réponses fictives réussis ; ces contrôles ne remplacent pas l'exécution sur le vrai service. Depuis la racine, avec Uvicorn sur le port 8001 : `python -u scripts/check_customer_api.py`, puis `python -m pytest -q tests/test_dashboard.py`. Compléter le parcours React (favoris, recherche, comparaison, recommandations, fiche et navigation), puis constituer A1 authentique avec jugements indépendants, sauvegarder prédictions et métriques sans réajustement du modèle, et finaliser les livrables. F06 doit rester déclarée indisponible si aucune preuve n'est obtenue.
