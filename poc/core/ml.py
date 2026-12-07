"""Détection d'anomalies : IsolationForest (scikit-learn) + rapport P/R/F1.

Deux signaux, deux rôles :
  * les règles (`services.detect`) **décident** — seuil 20 %, z-score 3, explicables ;
  * le modèle **corrobore** — il donne un score continu, utile quand un
    chantier dérive lentement sans franchir aucun seuil.

Le modèle est entraîné sans étiquettes sur un jeu synthétique, puis évalué
contre des étiquettes que l'entraînement n'a jamais vues. C'est ce qui rend
les métriques honnêtes : l'IsolationForest ne connaît pas `y`.
"""
import statistics
from functools import lru_cache

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from .models import Reading

FEATURE_NAMES = ["lag_pct", "abs_z", "slope", "volatility", "spend_ratio", "n_readings"]
CONTAMINATION = 0.35


def progress_values(project) -> list[float]:
    return list(
        project.readings.filter(metric_type=Reading.Metric.PROGRESS)
        .order_by("timestamp")
        .values_list("value", flat=True)
    )


def features(project) -> list[float]:
    """Vecteur de 6 nombres décrivant le comportement d'un chantier."""
    values = progress_values(project)
    progress = float(values[-1]) if values else 0.0
    disbursed = float(project.disbursed_pct or 0.0)
    lag = max(0.0, disbursed - progress)

    slope = 0.0
    volatility = 0.0
    z = 0.0
    if len(values) >= 3:
        deltas = [values[i] - values[i - 1] for i in range(1, len(values))]
        slope = statistics.fmean(deltas)
        volatility = statistics.pstdev(deltas) if len(deltas) > 1 else 0.0
        if len(deltas) >= 5:
            history, latest = deltas[:-1], deltas[-1]
            std = statistics.pstdev(history) or 1e-6
            z = (latest - statistics.fmean(history)) / std

    spend_ratio = (disbursed / progress) if progress > 0 else 9.99
    return [
        round(lag, 3),
        round(abs(z), 3),
        round(slope, 3),
        round(volatility, 3),
        round(min(spend_ratio, 9.99), 3),
        float(len(values)),
    ]


def synthetic_dataset(n: int = 300, seed: int = 42):
    """Jeu synthétique : 35 % de chantiers anormaux, recouvrement volontaire."""
    rng = np.random.default_rng(seed)
    rows, labels = [], []
    for _ in range(n):
        anomaly = rng.random() < CONTAMINATION
        if anomaly:
            row = [
                float(rng.uniform(21, 45)),
                float(abs(rng.normal(2.6, 1.2))),
                float(rng.uniform(-1.0, 1.5)),
                float(rng.uniform(1.5, 6.0)),
                float(rng.uniform(2.0, 8.0)),
                float(rng.integers(8, 20)),
            ]
        else:
            row = [
                float(rng.uniform(0, 9)),
                float(abs(rng.normal(0.6, 0.5))),
                float(rng.uniform(2.0, 8.0)),
                float(rng.uniform(0.2, 1.8)),
                float(rng.uniform(0.15, 0.7)),
                float(rng.integers(10, 20)),
            ]
        rows.append(row)
        labels.append(1 if anomaly else 0)
    return np.asarray(rows, dtype=float), np.asarray(labels, dtype=int)


@lru_cache(maxsize=1)
def model() -> IsolationForest:
    """Entraîné une seule fois, sans étiquettes (non supervisé)."""
    matrix, _ = synthetic_dataset()
    return IsolationForest(
        n_estimators=200,
        contamination=CONTAMINATION,
        random_state=42,
        n_jobs=1,
    ).fit(matrix)


def score(project) -> float:
    """Score d'anomalie : plus grand = plus suspect."""
    return float(round(-model().score_samples([features(project)])[0], 4))


def is_anomalous(project) -> bool:
    return bool(model().predict([features(project)])[0] == -1)


def evaluate() -> dict:
    """Métriques sur un échantillon tenu à l'écart (seed 7).

    Le modèle est ajusté sans étiquettes sur `seed=42`; l'évaluation utilise
    `seed=7`, donc ni les lignes ni les étiquettes de test n'ont servi au fit.
    """
    matrix, labels = synthetic_dataset(seed=7)
    predicted = (model().predict(matrix) == -1).astype(int)

    precision, recall, f1, support = precision_recall_fscore_support(
        labels, predicted, labels=[1, 0], zero_division=0
    )
    macro_f1 = float(np.mean(f1))
    cm = confusion_matrix(labels, predicted, labels=[0, 1])

    return {
        "n_samples": int(len(labels)),
        "n_anomalies": int(labels.sum()),
        "contamination": CONTAMINATION,
        "confusion_matrix": {
            "labels": ["normal", "anomalie"],
            "rows_true_columns_pred": cm.tolist(),
        },
        "per_class": {
            "anomalie": {
                "precision": round(float(precision[0]), 4),
                "recall": round(float(recall[0]), 4),
                "f1": round(float(f1[0]), 4),
                "support": int(support[0]),
            },
            "normal": {
                "precision": round(float(precision[1]), 4),
                "recall": round(float(recall[1]), 4),
                "f1": round(float(f1[1]), 4),
                "support": int(support[1]),
            },
        },
        "macro_f1": round(macro_f1, 4),
        "features": FEATURE_NAMES,
    }
