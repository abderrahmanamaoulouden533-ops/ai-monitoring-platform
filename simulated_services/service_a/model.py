"""Small embedded scikit-learn model used by simulated service A."""
from __future__ import annotations

from sklearn.datasets import load_iris
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

CLASS_NAMES = ["setosa", "versicolor", "virginica"]


class IrisModel:
    model_name = "iris-logistic-regression"
    model_version = "1.0.0"

    def __init__(self) -> None:
        dataset = load_iris()
        self._pipeline = Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                ("classifier", LogisticRegression(max_iter=200)),
            ]
        )
        self._pipeline.fit(dataset.data, dataset.target)

    def predict(self, features: list[float]) -> tuple[int, str, float]:
        probabilities = self._pipeline.predict_proba([features])[0]
        predicted_class = int(probabilities.argmax())
        confidence = float(probabilities[predicted_class])
        return predicted_class, CLASS_NAMES[predicted_class], confidence