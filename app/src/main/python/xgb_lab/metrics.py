import numpy as np


def regression_metrics(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=np.float64).reshape(-1)
    y_pred = np.asarray(y_pred, dtype=np.float64).reshape(-1)
    if y_true.size != y_pred.size or y_true.size == 0:
        raise ValueError("Gercek ve tahmin dizileri uyusmuyor")
    error = y_true - y_pred
    rmse = float(np.sqrt(np.mean(error * error)))
    mae = float(np.mean(np.abs(error)))
    ss_res = float(np.sum(error * error))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = None if ss_tot == 0 else float(1.0 - ss_res / ss_tot)
    mask = np.abs(y_true) > 1e-12
    mape = None
    if np.any(mask):
        mape = float(np.mean(np.abs(error[mask] / y_true[mask])) * 100.0)
    return {
        "rmse": rmse,
        "mae": mae,
        "r2": r2,
        "mape": mape,
        "n": int(y_true.size),
        "mean_actual": float(np.mean(y_true)),
        "mean_predicted": float(np.mean(y_pred)),
    }


def _auc_binary(y_true, y_score):
    y_true = np.asarray(y_true).reshape(-1)
    y_score = np.asarray(y_score, dtype=np.float64).reshape(-1)
    positives = int(np.sum(y_true == 1))
    negatives = int(np.sum(y_true == 0))
    if positives == 0 or negatives == 0:
        return None
    order = np.argsort(y_score, kind="mergesort")
    sorted_scores = y_score[order]
    ranks = np.empty(len(y_score), dtype=np.float64)
    i = 0
    while i < len(sorted_scores):
        j = i
        while j + 1 < len(sorted_scores) and sorted_scores[j + 1] == sorted_scores[i]:
            j += 1
        average_rank = (i + j + 2) / 2.0
        ranks[order[i : j + 1]] = average_rank
        i = j + 1
    rank_sum = float(np.sum(ranks[y_true == 1]))
    return float((rank_sum - positives * (positives + 1) / 2.0) / (positives * negatives))


def classification_metrics(y_true, y_pred, y_prob=None, classes=None):
    y_true = np.asarray(y_true, dtype=np.int64).reshape(-1)
    y_pred = np.asarray(y_pred, dtype=np.int64).reshape(-1)
    if y_true.size != y_pred.size or y_true.size == 0:
        raise ValueError("Gercek ve tahmin dizileri uyusmuyor")
    if classes is None:
        labels = sorted(set(y_true.tolist()) | set(y_pred.tolist()))
    else:
        labels = list(range(len(classes)))
    label_to_pos = {label: i for i, label in enumerate(labels)}
    size = len(labels)
    matrix = np.zeros((size, size), dtype=np.int64)
    for actual, predicted in zip(y_true.tolist(), y_pred.tolist()):
        if actual in label_to_pos and predicted in label_to_pos:
            matrix[label_to_pos[actual], label_to_pos[predicted]] += 1
    total = int(matrix.sum())
    correct = int(np.trace(matrix))
    accuracy = float(correct / total) if total else 0.0
    per_class = []
    for i, label in enumerate(labels):
        tp = int(matrix[i, i])
        fp = int(matrix[:, i].sum() - tp)
        fn = int(matrix[i, :].sum() - tp)
        support = int(matrix[i, :].sum())
        precision = float(tp / (tp + fp)) if (tp + fp) else 0.0
        recall = float(tp / (tp + fn)) if (tp + fn) else 0.0
        f1 = float(2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        per_class.append(
            {
                "label": str(classes[label]) if classes else str(label),
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "support": support,
            }
        )
    macro_precision = float(np.mean([row["precision"] for row in per_class])) if per_class else 0.0
    macro_recall = float(np.mean([row["recall"] for row in per_class])) if per_class else 0.0
    macro_f1 = float(np.mean([row["f1"] for row in per_class])) if per_class else 0.0
    weights = np.asarray([row["support"] for row in per_class], dtype=np.float64)
    if weights.sum() > 0:
        weighted_precision = float(np.sum(weights * np.asarray([row["precision"] for row in per_class])) / weights.sum())
        weighted_recall = float(np.sum(weights * np.asarray([row["recall"] for row in per_class])) / weights.sum())
        weighted_f1 = float(np.sum(weights * np.asarray([row["f1"] for row in per_class])) / weights.sum())
    else:
        weighted_precision = weighted_recall = weighted_f1 = 0.0
    auc = None
    if y_prob is not None and len(labels) == 2:
        auc = _auc_binary(y_true, y_prob)
    return {
        "accuracy": accuracy,
        "precision_macro": macro_precision,
        "recall_macro": macro_recall,
        "f1_macro": macro_f1,
        "precision_weighted": weighted_precision,
        "recall_weighted": weighted_recall,
        "f1_weighted": weighted_f1,
        "auc": auc,
        "n": total,
        "confusion_matrix": matrix.tolist(),
        "labels": [str(classes[label]) if classes else str(label) for label in labels],
        "per_class": per_class,
    }
