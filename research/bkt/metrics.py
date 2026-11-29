"""Binary probability metrics with explicit tie handling and undefined AUC."""
import math
import random
from collections import defaultdict


def metrics(targets: list[int], predictions: list[float]) -> dict:
    if not targets or len(targets) != len(predictions):
        raise ValueError("Nonempty, aligned inputs required")
    if any(y not in (0, 1) for y in targets) or any(not math.isfinite(p) or not 0 <= p <= 1 for p in predictions):
        raise ValueError("Invalid binary labels/probabilities")
    n, positive = len(targets), sum(targets)
    bins = [{"n": 0, "sum_p": 0.0, "sum_y": 0} for _ in range(10)]
    log_loss, brier = 0.0, 0.0
    for y, p in zip(targets, predictions):
        clipped = min(1 - 1e-12, max(1e-12, p))
        log_loss -= math.log(clipped if y else 1 - clipped)
        brier += (p - y) ** 2
        bucket = bins[min(9, int(p * 10))]
        bucket["n"] += 1
        bucket["sum_p"] += p
        bucket["sum_y"] += y
    auc = None
    if 0 < positive < n:
        ordered = sorted(zip(predictions, targets))
        i, positive_rank = 0, 0.0
        while i < n:
            j = i + 1
            while j < n and ordered[j][0] == ordered[i][0]:
                j += 1
            positive_rank += ((i + 1 + j) / 2) * sum(y for _, y in ordered[i:j])
            i = j
        auc = (positive_rank - positive * (positive + 1) / 2) / (positive * (n - positive))
    calibration = [{"lower": i / 10, "upper": (i + 1) / 10, "n": b["n"],
                    "mean_prediction": b["sum_p"] / b["n"] if b["n"] else None,
                    "observed_rate": b["sum_y"] / b["n"] if b["n"] else None}
                   for i, b in enumerate(bins)]
    ece = sum(abs(b["sum_p"] - b["sum_y"]) for b in bins) / n
    return {"observations": n, "positive": positive, "log_loss": log_loss / n,
            "brier": brier / n, "auc": auc, "ece_10_equal_width": ece, "calibration": calibration}


def _percentile(sorted_values: list[float], probability: float) -> float:
    if not sorted_values:
        raise ValueError("Cannot compute a percentile without valid bootstrap samples")
    position = (len(sorted_values) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    weight = position - lower
    return sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight


def student_cluster_bootstrap_ci(
    rows: list[dict],
    prediction_names: list[str],
    *,
    replicates: int = 1000,
    seed: int = 20261130,
) -> dict:
    """Percentile 95% CIs using student IDs as the resampling unit.

    All observations for a sampled student travel together. The same sampled
    clusters are used for each model, making the intervals paired. Student IDs
    are used in memory only and are never included in the returned result.
    """
    if replicates < 2:
        raise ValueError("At least two bootstrap replicates are required")
    if not rows or not prediction_names:
        raise ValueError("Rows and prediction model names are required")

    by_student = defaultdict(list)
    for row in rows:
        if not row.get("student_id"):
            raise ValueError("Every bootstrap row needs a student_id cluster")
        by_student[row["student_id"]].append(row)
    students = sorted(by_student)
    if len(students) < 2:
        return {
            "method": "student_id cluster bootstrap with replacement; percentile interval",
            "confidence_level": 0.95,
            "resampling_unit": "student_id",
            "seed": seed,
            "replicates": replicates,
            "students": len(students),
            "status": "insufficient_clusters",
            "models": {
                name: {metric: {"lower": None, "upper": None, "valid_replicates": 0}
                       for metric in ("log_loss", "auc", "brier")}
                for name in prediction_names
            },
        }

    rng = random.Random(seed)
    metric_values = {
        name: {metric: [] for metric in ("log_loss", "auc", "brier")}
        for name in prediction_names
    }
    for _ in range(replicates):
        sampled_students = [rng.choice(students) for _ in students]
        sampled_rows = [row for student in sampled_students for row in by_student[student]]
        targets = [row["correct"] for row in sampled_rows]
        for name in prediction_names:
            values = metrics(targets, [row[name] for row in sampled_rows])
            for metric_name in metric_values[name]:
                value = values[metric_name]
                if value is not None and math.isfinite(value):
                    metric_values[name][metric_name].append(value)

    models = {}
    for name, values_by_metric in metric_values.items():
        models[name] = {}
        for metric_name, values in values_by_metric.items():
            values.sort()
            models[name][metric_name] = {
                "lower": _percentile(values, 0.025) if values else None,
                "upper": _percentile(values, 0.975) if values else None,
                "valid_replicates": len(values),
            }
    return {
        "method": "student_id cluster bootstrap with replacement; percentile interval",
        "confidence_level": 0.95,
        "resampling_unit": "student_id",
        "seed": seed,
        "replicates": replicates,
        "students": len(students),
        "models": models,
    }
