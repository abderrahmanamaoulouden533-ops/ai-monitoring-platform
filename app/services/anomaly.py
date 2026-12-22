"""Data-driven anomaly detection combining z-score and Isolation Forest.

Threshold-based alerting (app.services.alerts) remains the primary mechanism.
This module adds an *explanatory* anomaly signal on top:
  - z-score glissant : explique *à quel point* une métrique dévie de sa baseline
  - déviation relative : gère le cas d'une baseline constante (std == 0)
  - Isolation Forest : détecte les points hors-distribution

Les alertes utilisent type="anomaly" pour ne pas collisionner avec les alertes
type="threshold" qui portent sur la même métrique.
"""
from __future__ import annotations

import logging
import statistics
from typing import Sequence

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy.orm import Session

from app.db.models import Alert, MetricSample
from app.services.alerts import (
    auto_close_resolved_alert,
    create_or_update_open_alert,
)

logger = logging.getLogger(__name__)

# --- Paramètres ajustables --------------------------------------------------
MIN_BASELINE = 5
Z_SCORE_WARN = 3.0
Z_SCORE_HIGH = 5.0
REL_DEV_WARN = 0.5          # +50% de la baseline constante
REL_DEV_HIGH = 1.0          # +100%
IFOREST_CONTAMINATION = 0.05
MIN_SAMPLES_FOR_IFOREST = 30
BASELINE_WINDOW = 60

ANOMALY_METRICS = ("latency_avg_ms", "latency_p95_ms", "error_rate")


def _compute_z(
    values: Sequence[float], current: float
) -> tuple[float | None, float | None, float | None]:
    """Retourne (z_score, mean, std) ou (None, None, None) si historique insuffisant.

    Note : si std == 0, z_score est None (non défini) mais mean et std sont retournés.
    """
    if len(values) < MIN_BASELINE:
        return None, None, None
    mean = statistics.mean(values)
    std = statistics.pstdev(values)
    if std == 0:
        return None, mean, std
    return (current - mean) / std, mean, std


def detect_anomaly(
    metric_name: str,
    current_value: float,
    history_values: Sequence[float],
) -> dict | None:
    """Retourne un dict d'anomalie si détectée, sinon None.

    Trois routes possibles :
      1a. z-score standard (baseline avec variance)
      1b. déviation relative (baseline constante, std == 0)
      2.  Isolation Forest (historique >= 30, détecte le hors-distribution)
    """
    if current_value is None or not history_values:
        return None

    z, mean, std = _compute_z(history_values, current_value)

    # Route 1a — z-score standard (baseline avec variance)
    if z is not None and abs(z) >= Z_SCORE_WARN:
        severity = "high" if abs(z) >= Z_SCORE_HIGH else "warning"
        direction = "au-dessus" if z > 0 else "en-dessous"
        explanation = (
            f"Anomalie {metric_name} : {current_value:.4f} est {abs(z):.1f} "
            f"ecarts-types {direction} de la baseline "
            f"({mean:.4f} +/- {std:.4f}, n={len(history_values)})."
        )
        return {
            "metric_name": metric_name,
            "observed_value": current_value,
            "baseline_mean": mean,
            "baseline_std": std,
            "z_score": z,
            "anomaly_score": None,
            "severity": severity,
            "explanation": explanation,
        }

    # Route 1b — baseline constante (std == 0) : déviation relative
    if std == 0 and mean is not None and mean != 0:
        deviation = abs(current_value - mean) / abs(mean)
        if deviation >= REL_DEV_WARN:
            severity = "high" if deviation >= REL_DEV_HIGH else "warning"
            direction = "au-dessus" if current_value > mean else "en-dessous"
            explanation = (
                f"Anomalie {metric_name} : {current_value:.4f} est "
                f"{deviation * 100:.0f}% {direction} de la baseline "
                f"constante ({mean:.4f}, n={len(history_values)})."
            )
            return {
                "metric_name": metric_name,
                "observed_value": current_value,
                "baseline_mean": mean,
                "baseline_std": 0.0,
                "z_score": None,
                "anomaly_score": float(deviation),
                "severity": severity,
                "explanation": explanation,
            }

    # Route 2 — Isolation Forest (hors-distribution)
    if len(history_values) >= MIN_SAMPLES_FOR_IFOREST:
        X = np.array(history_values, dtype=float).reshape(-1, 1)
        model = IsolationForest(
            contamination=IFOREST_CONTAMINATION,
            random_state=42,
            n_estimators=100,
        )
        model.fit(X)
        pred = model.predict([[current_value]])[0]
        score = float(-model.score_samples([[current_value]])[0])
        if pred == -1:
            explanation = (
                f"Anomalie {metric_name} (Isolation Forest) : "
                f"{current_value:.4f} est hors-distribution "
                f"(score={score:.3f}, n={len(history_values)})."
            )
            return {
                "metric_name": metric_name,
                "observed_value": current_value,
                "baseline_mean": mean,
                "baseline_std": std,
                "z_score": z,
                "anomaly_score": score,
                "severity": "warning",
                "explanation": explanation,
            }

    return None


def _history_for(
    db: Session,
    service_id: int,
    metric_name: str,
    sample: MetricSample,
) -> list[float]:
    """Retourne jusqu'à BASELINE_WINDOW valeurs historiques (hors échantillon courant)."""
    query = db.query(MetricSample).filter(MetricSample.service_id == service_id)
    if getattr(sample, "id", None) is not None:
        query = query.filter(MetricSample.id < sample.id)
    else:
        query = query.filter(MetricSample.created_at < sample.created_at)
    rows = query.order_by(MetricSample.id.desc()).limit(BASELINE_WINDOW).all()
    return [
        getattr(r, metric_name)
        for r in rows
        if getattr(r, metric_name, None) is not None
    ]


def evaluate_anomaly_metric(
    db: Session,
    *,
    service_id: int,
    service_name: str,
    metric_name: str,
    observed_value: float,
    history: Sequence[float],
) -> Alert | None:
    anomaly = detect_anomaly(metric_name, observed_value, history)

    if anomaly is None:
        return auto_close_resolved_alert(
            db,
            service_id=service_id,
            metric_name=metric_name,
            alert_type="anomaly",
            reason=f"{metric_name} is back to normal distribution",
        )

    return create_or_update_open_alert(
        db,
        service_id=service_id,
        alert_type="anomaly",
        metric_name=metric_name,
        severity=anomaly["severity"],
        message=anomaly["explanation"],
        observed_value=anomaly["observed_value"],
        threshold_value=anomaly["baseline_mean"],
    )


def evaluate_service_anomalies(
    db: Session,
    *,
    service_id: int,
    service_name: str,
    sample: MetricSample,
) -> None:
    """Détection d'anomalies data-driven pour latence et taux d'erreur.

    Skip si le service est down (l'alerte de disponibilité couvre déjà ce cas).
    """
    if sample.status == "down" or sample.availability < 1.0:
        return

    for metric_name in ANOMALY_METRICS:
        current = getattr(sample, metric_name, None)
        if current is None:
            continue
        history = _history_for(db, service_id, metric_name, sample)
        evaluate_anomaly_metric(
            db,
            service_id=service_id,
            service_name=service_name,
            metric_name=metric_name,
            observed_value=current,
            history=history,
        )