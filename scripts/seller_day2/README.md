# MarketMind AI · Expériences Seller du jour 2

TOHANI Marwa et Hafssa Bouchbouk · ENSA Béni Mellal, NLP & Text Mining

Ce dossier reproduit le protocole CPU du 20 décembre 2026. Le notebook principal notebooks/02_seller.ipynb présente les mesures. Le prototype Kaggle antérieur a un budget GPU et des options différents.

## Entrées

Préparer une seule copie de catalog_A.parquet, reviews_A.parquet, sentiment_B2.parquet et annotation_complete.csv dans data/processed. La vérification du CSV brut DatafinitiElectronicsProductData.csv est facultative. Les empreintes sont contrôlées et les partitions Customer conservées. La graine est 42. Les 150 lectures servent à l’audit du train, sans remplacement des étiquettes. Le dossier de calcul reste privé et distinct des entrées.

## Reproduction sous Linux

Depuis la racine, installer Python 3.11 avec scripts/seller_day2/requirements.txt et Python 3.9 séparément avec requirements-elmo.txt. Le lanceur télécharge les poids depuis Hugging Face, NLPL et Gensim et contrôle leurs empreintes. Prévoir plusieurs Go libres et un accès Internet. Avec uv installé, les commandes sont les suivantes.

```sh
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r scripts/seller_day2/requirements.txt --torch-backend cpu
uv venv --python 3.9 .elmo
uv pip install --python .elmo/bin/python -r requirements-elmo.txt
.venv/bin/python scripts/seller_day2/run.py validation --input data/processed --work models/j2 --elmo .elmo/bin/python
```

Examiner models/j2/out/comparison.csv et selection.json. Les paramètres sont fixés avant tout calcul sur le test. Pour reproduire le test et l’application du modèle choisi, utiliser une seule fois la commande suivante.

```sh
.venv/bin/python scripts/seller_day2/run.py final --input data/processed --work models/j2 --elmo .elmo/bin/python
```

Les prédictions du test sont mises en cache par finaliste. Ne jamais réutiliser ce répertoire pour une nouvelle sélection. Le dossier de travail contient des objets sérialisés locaux et ne doit pas recevoir de fichiers non fiables. Pour recalculer les aspects à partir des prédictions existantes, remplacer final par insights. Pour F08, copier uniquement product_insights.parquet vers data/processed avec le catalogue et les avis A d’origine. Ne pas remplacer le manifeste du binôme.

## Lecture du protocole

- classic.py entraîne les modèles lexicaux, statiques, Doc2Vec et les réseaux séquentiels. weighted.py effectue les essais pondérés supplémentaires. GloVe vient de glove-wiki-gigaword-100. Word2Vec et FastText utilisent 100 dimensions et huit époques. Doc2Vec utilise quinze époques. La couverture est mesurée sur les tokens de validation.
- encode.py utilise google-bert/bert-base-uncased et sentence-transformers/all-MiniLM-L6-v2. BERT utilise les états finaux hors remplissage et tokens spéciaux. SBERT utilise la moyenne masquée puis la normalisation L2. La limite est de 128 tokens. elmo_run.py utilise NLPL 193 en environnement isolé, avec moyenne des couches et des mots hors remplissage, au plus 96 mots.
- tiny_run.py ajuste prajjwal1/bert-tiny, un BERT à deux couches et 128 dimensions. Le nom interne TinyBERT_FT désigne strictement ce checkpoint. AdamW à 0,00005, lots de 32, quatre époques, perte pondérée par fréquence inverse. Les RNN, LSTM et GRU utilisent les mêmes vecteurs Word2Vec gelés et des séquences de 96 mots, 48 unités, Adam à 0,003, huit époques maximum et une patience de deux.
- compare.py regroupe les régressions logistiques. Le même budget est appliqué à chaque représentation, C=1 et 1 000 itérations maximum, sans et avec pondération. decide.py sélectionne par macro-F1 de validation, puis durée de prédiction. Le meilleur candidat de chaque famille passe au test. score.py applique le gagnant de validation au texte seul.
- Les durées sont indicatives. Les tâches ont partagé le CPU. Les temps des encodeurs figés excluent le chargement des poids. Les variantes pondérées réutilisent le coût d’encodage. Les pics RSS mesurent le processus et peuvent inclure les expériences antérieures. Pour les réseaux et les vecteurs locaux, la graine ne garantit pas une égalité numérique sur toutes les plateformes.
- insights.py utilise une heuristique par proposition et un vocabulaire d’aspects. Les effectifs portent sur des avis distincts par produit, aspect et polarité. Une phrase peut éclairer plusieurs aspects. Les proportions ne s’additionnent donc pas. Afficher les extraits après revue et conserver la mention d’une estimation automatique.

Les fichiers d’avis Datafiniti sont réservés au travail privé du binôme. Source [Amazon and Best Buy Electronics](https://www.kaggle.com/datasets/datafiniti/amazon-and-best-buy-electronics), licence [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) indiquée dans le manifeste. Les mesures agrégées et le code sont séparés des données.
