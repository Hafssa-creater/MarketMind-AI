"""Prétraitement lexical des requêtes et des produits."""
import html
import re
import unicodedata

from nltk import pos_tag
from nltk.stem import SnowballStemmer, WordNetLemmatizer
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS


# Conserver les négations et les mots qui expriment une contrainte produit
protected_words = {"no", "not", "nor", "never", "without", "with", "for",
                   "only", "except", "one", "two", "three"}
stop_words = ENGLISH_STOP_WORDS - protected_words
stemmer = SnowballStemmer("english")
lemmatizer = WordNetLemmatizer()


def normalize_text(text):
    """Nettoyer le texte sans supprimer les chiffres ni les références."""
    text = html.unescape(text)
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    return " ".join(text.split())


def tokenize_text(text):
    # Conserver les références comme usb-c, sm-a546b et 3.5
    return re.findall(r"[^\W_]+(?:[-./][^\W_]+)*", normalize_text(text))


def lemmatize_tokens(tokens):
    """Lemmatisation anglaise guidée par la catégorie grammaticale."""
    if not tokens:
        return []
    mapping = {"J": "a", "V": "v", "N": "n", "R": "r"}
    # Identifier la catégorie avant la suppression éventuelle des stopwords.
    tagged = pos_tag(tokens)
    return [
        lemmatizer.lemmatize(word, mapping.get(tag[0], "n"))
        if word.isalpha() and word not in protected_words else word
        for word, tag in tagged
    ]


def lexical_text(text, remove_stopwords=False, stem=False, lemmatize=False):
    # Comparer les variantes séparément ; ne pas cumuler les deux méthodes.
    if stem and lemmatize:
        raise ValueError("Choisir stemming ou lemmatisation, pas les deux.")
    tokens = tokenize_text(text)
    if lemmatize:
        tokens = lemmatize_tokens(tokens)
    if remove_stopwords:
        tokens = [word for word in tokens if word not in stop_words]
    if stem:
        tokens = [stemmer.stem(word) if word.isalpha() else word for word in tokens]
    return " ".join(tokens)
