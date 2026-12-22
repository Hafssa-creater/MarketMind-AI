# MarketMind AI · Seller sur Kaggle

TOHANI Marwa et Hafssa Bouchbouk · ENSA Béni Mellal · NLP & Text Mining

Ces trois notebooks autonomes suivent les exports [Customer a6237a7](https://github.com/Hafssa-creater/MarketMind-AI/blob/a6237a7bf3bbe2c88259b80d11c73858dd6cfaa9/data/manifest.json). Ils utilisent Datafiniti à la place du scénario Amazon Reviews de scripts/seller_j1.py. Ne pas exécuter ce dernier pour ces fichiers. Ce sont des notebooks de travail. Le notebook académique devra reprendre les résultats réellement obtenus et leur interprétation.

## 1. Préparer une entrée privée

Télécharger chaque fichier .ipynb depuis la branche seller avec le bouton de téléchargement du fichier brut. Importer chaque notebook séparément dans Kaggle. Conserver les notebooks, les données et les sorties en privé. Ne joindre qu’un exemplaire de chaque fichier. Les noms des dossiers peuvent changer.

| Fichier attendu | Contenu indiqué dans le manifeste |
|---|---|
| catalog_A.parquet | 20 produits |
| reviews_A.parquet | 3 045 avis à analyser |
| sentiment_B2.parquet | 4 035 avis étiquetés avant contrôle supplémentaire |
| DatafinitiElectronicsProductData.csv | Source brute facultative pour exécuter les calculs, à conserver pour la traçabilité |

Le manifeste enregistre le fichier de [Datafiniti](https://www.kaggle.com/datasets/datafiniti/amazon-and-best-buy-electronics) sous [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Conserver l’attribution et documenter les transformations. Ne pas publier les avis bruts. L’échantillon réduit, les valeurs absentes du catalogue et le changement d’identifiants doivent apparaître dans le rapport.

## 2. Suivre cet ordre

1. **K01_Donnees.ipynb · CPU.** Joindre les Parquet et si disponible le CSV. Exécuter toutes les cellules. En cas d’empreinte différente, vérifier la version des fichiers avec Hafssa. Ne pas désactiver ce contrôle. K01 préserve les partitions train, val et test de Hafssa. Une collision après normalisation entraîne une exclusion de B2, tracée dans audit.json.
2. **Lecture humaine.** Télécharger annotation.csv. À l’import dans le tableur, choisir UTF-8, séparateur virgule et format texte pour les identifiants. Remplir uniquement manual avec negative, neutral ou positive, et mixed avec oui ou non. Ne consulter ni les étoiles ni les étiquettes. Enregistrer en CSV UTF-8 sous annotation_complete.csv. Exemple de règle pour un commentaire partagé entre deux opinions, choisir la dominante ou neutral en cas d’équilibre. Ne pas inventer de réponses pour débloquer le calcul.
3. **K02_Baselines.ipynb · CPU.** Joindre les mêmes Parquet et le CSV complété. Le notebook vérifie l’échantillon et compare quatre configurations. Conserver accord.csv, desaccords.json, validation.csv et les modèles. La macro-F1 est la moyenne des F1 des trois classes. Examiner la classe neutre même si l’accuracy globale semble élevée.
4. **K03_Modeles.ipynb · GPU conseillé, Internet activé.** Joindre les mêmes entrées que K02. Les quatre références sont recalculées sur le même matériel. ADVANCED=True demande les vecteurs externes et ELMo. FINE_TUNE=False laisse désactivé le fine-tuning optionnel. Pour le lancer, modifier ce réglage avant l’exécution sur GPU. Les représentations gelées et le fine-tuning constituent des expériences différentes.
5. **Décision.** Garder FINAL=False pour le premier passage. Examiner les échecs, les scores, la couverture et la durée. Si les neuf représentations n’ont pas abouti, corriger et reprendre avant le test. Un écart persistant doit être expliqué dans JUSTIFICATION. Figer le choix puis passer FINAL à True dans la dernière cellule seulement et exécuter cette cellule une fois. Ne pas utiliser le test pour régler un modèle. Les données A2 ne servent jamais à la sélection.

## 3. Conserver les preuves

Récupérer les sorties depuis /kaggle/working à chaque étape. Les noms validation.csv de K02 et K03 doivent rester dans deux dossiers distincts. K03 produit notamment selection.json, metrics.csv, les matrices de confusion, erreurs_test.json et sentiment_A2_predictions.parquet. Un avis sans texte exploitable reçoit une prédiction manquante. Examiner les erreurs de négation, d’ironie et d’opinions mixtes avant toute conclusion. Les prédictions A2 ne constituent pas des mesures de performance.

Les classificateurs denses .joblib exigent l’encodeur correspondant. Conserver les vecteurs, les poids et le code. Les modèles externes doivent être disponibles pour une nouvelle inférence. La démo peut utiliser les prédictions précalculées. Seuls les fichiers du binôme peuvent être considérés comme fiables pour le chargement de modèles sérialisés.

## Vérifications avant les données réelles

Les notebooks ont été vérifiés localement avec nbformat et des fichiers artificiels temporaires, empreintes de test injectées uniquement en mémoire. Un fichier altéré et une annotation incomplète ont été rejetés. Le parcours CPU a testé quatre configurations classiques, Word2Vec, FastText, Doc2Vec, RNN, LSTM et GRU jusqu’à la création des prédictions. Les interfaces BERT et SBERT ont été vérifiées avec un petit modèle local sans valeur scientifique. Le téléchargement des poids de production, GloVe, le fine-tuning GPU et l’environnement Kaggle restent à vérifier. Aucun score obtenu sur les exemples de test n'est livré.
