"""Tests unitaires sur objets artificiels, jamais utilisés comme données du projet."""
import json
import unittest
import pandas as pd
from backend.common.seller_delivery import validate_pair, validate_sources


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.proof = dict(review_id="test-r", aspect="Son", polarity="positive", excerpt="test")
        self.info = pd.DataFrame([dict(
            product_id="test-p", review_count=1,
            sentiment_counts=json.dumps({"positive": 1, "neutral": 0, "negative": 0}),
            keywords="[]", evidence=json.dumps([self.proof]),
            positive_aspects=json.dumps([dict(aspect="Son", review_count=1,total=1, proportion=1.0)]),
            negative_aspects="[]")])
        self.evidence = pd.DataFrame([dict(product_id="test-p", **self.proof)])
        self.cat = pd.DataFrame([dict(product_id="test-p", rating_number=1)])
        self.reviews = pd.DataFrame([dict(product_id="test-p", review_id="test-r",timestamp="2017-01-01")])
        self.pred = self.reviews.assign(sentiment="positive")

    def test_pair_valid(self):
        self.assertEqual(validate_pair(self.info,self.evidence)["selected_excerpts"],1)
        validate_sources(self.info,self.evidence,self.cat,self.reviews,self.pred)

    def test_wrong_excerpt(self):
        self.evidence.loc[0,"excerpt"]="different"
        with self.assertRaisesRegex(ValueError,"Extrait absent"):
            validate_pair(self.info,self.evidence)

    def test_wrong_count(self):
        self.info.loc[0,"positive_aspects"]="[]"
        with self.assertRaisesRegex(ValueError,"compteurs d'aspects"):
            validate_pair(self.info,self.evidence)

    def test_duplicate_evidence(self):
        dup = pd.concat([self.evidence,self.evidence],ignore_index=True)
        with self.assertRaisesRegex(ValueError,"dupliquées"):
            validate_pair(self.info,dup)

    def test_wrong_review_id(self):
        self.pred.loc[0,"review_id"]="another"
        with self.assertRaisesRegex(ValueError,"prédictions ne correspondent"):
            validate_sources(self.info,self.evidence,self.cat,self.reviews,self.pred)

    def test_wrong_sentiment(self):
        self.pred.loc[0,"sentiment"]="negative"
        with self.assertRaisesRegex(ValueError,"Sentiments par produit"):
            validate_sources(self.info,self.evidence,self.cat,self.reviews,self.pred)

    def test_wrong_date(self):
        self.pred.loc[0,"timestamp"]="2017-01-03"
        with self.assertRaisesRegex(ValueError,"Dates des prédictions"):
            validate_sources(self.info,self.evidence,self.cat,self.reviews,self.pred)

class A1JudgmentTests(unittest.TestCase):
    def setUp(self):
        from scripts.evaluate_a1 import check_judgments
        self.check = check_judgments
        self.ref = pd.DataFrame([dict(query_id="test-q",query="test query",product_id="test-p",title="test title")])
        self.labels = self.ref.assign(label="E")

    def test_complete_judgments(self):
        self.assertEqual(len(self.check(self.ref,self.labels)),1)

    def test_unannotated_rejected(self):
        with self.assertRaisesRegex(ValueError,"incomplets"):
            self.check(self.ref,self.labels.assign(label=""))

    def test_changed_text_rejected(self):
        with self.assertRaisesRegex(ValueError,"modifiés"):
            self.check(self.ref,self.labels.assign(query="other"))

    def test_missing_pair_rejected(self):
        with self.assertRaisesRegex(ValueError,"Toutes les paires"):
            self.check(self.ref,self.labels.iloc[:0])

if __name__ == "__main__":
    unittest.main()
