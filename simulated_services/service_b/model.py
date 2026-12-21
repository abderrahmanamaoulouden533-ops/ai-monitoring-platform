"""Small embedded text classifier (spam/ham) for simulated service B."""
from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

TRAINING_DATA: list[tuple[str, str]] = [
    ("Gagnez un smartphone gratuitement en cliquant ici", "spam"),
    ("Felicitation vous avez gagne un prix, contactez-nous", "spam"),
    ("Offre exclusive aujourd'hui seulement", "spam"),
    ("Achetez maintenant et obtenez 90% de reduction", "spam"),
    ("Cliquez sur ce lien pour reinitialiser votre mot de passe", "spam"),
    ("Compte suspendu, verifiez vos informations immediatement", "spam"),
    ("Promotion flash, stock limite", "spam"),
    ("Argent facile, investissement garanti", "spam"),
    ("Your package has been delivered successfully", "ham"),
    ("Bonjour, pouvez-vous confirmer la reunion de demain ?", "ham"),
    ("Merci pour votre commande, voici votre facture", "ham"),
    ("Rappel : rendez-vous medical a 14h30", "ham"),
    ("Voici le compte rendu de la reunion technique", "ham"),
    ("Votre mot de passe a ete modifie avec succes", "ham"),
    ("Confirmation de votre inscription a la formation", "ham"),
    ("Le colis sera livre demain matin", "ham"),
    ("Can we schedule a quick call tomorrow?", "ham"),
    ("Please find the attached report for review", "ham"),
    ("Vous avez recu un message de votre collegue", "ham"),
    ("Votre abonnement mensuel est actif", "ham"),
]


class SpamClassifier:
    model_name = "tfidf-logistic-regression"
    model_version = "1.0.0"

    def __init__(self) -> None:
        texts = [text for text, _ in TRAINING_DATA]
        labels = [label for _, label in TRAINING_DATA]
        self._pipeline = Pipeline(
            steps=[
                ("tfidf", TfidfVectorizer(lowercase=True, ngram_range=(1, 2))),
                ("classifier", LogisticRegression(max_iter=200)),
            ]
        )
        self._pipeline.fit(texts, labels)

    def predict(self, text: str) -> tuple[str, float]:
        probabilities = self._pipeline.predict_proba([text])[0]
        classes = list(self._pipeline.classes_)
        best_index = int(probabilities.argmax())
        label = str(classes[best_index])
        confidence = float(probabilities[best_index])
        return label, confidence
