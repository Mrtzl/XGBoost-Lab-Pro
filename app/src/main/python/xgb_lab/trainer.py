import json
import os
import time
import uuid
from datetime import datetime, timezone

import numpy as np

from . import metrics as metrics_module
from . import xgb_native
from .data import build_feature_row


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def default_params(task, n_classes=2, class_counts=None):
    params = {
        "tree_method": "hist",
        "nthread": 2,
        "max_depth": 6,
        "eta": 0.1,
        "subsample": 0.9,
        "colsample_bytree": 0.9,
        "min_child_weight": 1.0,
        "gamma": 0.0,
        "reg_alpha": 0.0,
        "reg_lambda": 1.0,
        "seed": 42,
    }
    if task == "regression":
        params["objective"] = "reg:squarederror"
        params["eval_metric"] = "rmse"
    else:
        if n_classes == 2:
            params["objective"] = "binary:logistic"
            params["eval_metric"] = "logloss"
            if class_counts:
                negative = float(class_counts.get("0", 0))
                positive = float(class_counts.get("1", 0))
                if positive > 0:
                    params["scale_pos_weight"] = max(1.0, negative / positive)
        else:
            params["objective"] = "multi:softprob"
            params["eval_metric"] = "mlogloss"
            params["num_class"] = int(n_classes)
    return params


def _metric_name(task):
    return "rmse" if task == "regression" else "logloss"


def train_model(
    dataset,
    params=None,
    num_boost_round=300,
    early_stopping_rounds=40,
    progress=None,
):
    task = dataset["task"]
    params = dict(params or default_params(task, len(dataset.get("classes") or []), dataset.get("class_counts")))
    if task == "classification":
        n_classes = len(dataset.get("classes") or [])
        if n_classes > 2:
            params["objective"] = "multi:softprob"
            params["num_class"] = int(n_classes)
            params["eval_metric"] = "mlogloss"
        else:
            params["objective"] = "binary:logistic"
            params["eval_metric"] = "logloss"

    dtrain = xgb_native.DMatrix(dataset["X_train"])
    dtrain.set_label(dataset["y_train"])
    dval = xgb_native.DMatrix(dataset["X_val"])
    dval.set_label(dataset["y_val"])
    evals = [(dtrain, "train"), (dval, "val")]

    booster = xgb_native.Booster([dtrain])
    booster.set_params(params)
    best_score = float("inf")
    best_iteration = 0
    history = []
    stale = 0
    metric = _metric_name(task)
    start = time.time()
    for iteration in range(int(num_boost_round)):
        booster.update(dtrain, iteration)
        message = booster.eval(iteration, evals)
        train_value = xgb_native.parse_eval_value(message, "train-")
        val_value = xgb_native.parse_eval_value(message, "val-")
        history.append(
            {
                "iteration": iteration,
                "train": train_value,
                "val": val_value,
            }
        )
        score = val_value if val_value is not None else train_value
        if score is not None and score < best_score - 1e-9:
            best_score = float(score)
            best_iteration = iteration
            stale = 0
        else:
            stale += 1
        if progress is not None and (iteration % 10 == 0 or iteration == int(num_boost_round) - 1):
            try:
                progress(
                    {
                        "iteration": iteration,
                        "total": int(num_boost_round),
                        "train": train_value,
                        "val": val_value,
                        "best": best_score if np.isfinite(best_score) else None,
                    }
                )
            except Exception:
                pass
        if early_stopping_rounds and stale >= int(early_stopping_rounds):
            break
    seconds = time.time() - start
    trees = best_iteration + 1
    return {
        "booster": booster,
        "dtrain": dtrain,
        "best_iteration": int(best_iteration),
        "best_score": float(best_score) if np.isfinite(best_score) else None,
        "trees": int(trees),
        "history": history,
        "train_seconds": float(seconds),
        "metric": metric,
        "params": params,
    }


def predict_booster(booster, X, task, trees=None):
    dmat = xgb_native.DMatrix(X)
    try:
        raw = booster.predict(dmat, 0 if trees is None else int(trees))
    finally:
        dmat.free()
    if task == "regression":
        return raw.astype(np.float64), None
    if raw.size == X.shape[0]:
        labels = (raw >= 0.5).astype(np.int64)
        return labels, raw.astype(np.float64)
    classes = raw.size // X.shape[0]
    if classes <= 0:
        raise xgb_native.XGBoostError("Siniflandirma ciktisi beklenmedik")
    matrix = raw.reshape((X.shape[0], classes))
    labels = np.argmax(matrix, axis=1).astype(np.int64)
    return labels, matrix.astype(np.float64)


def evaluate_booster(booster, X, y, task, classes=None, trees=None):
    labels, prob = predict_booster(booster, X, task, trees)
    if task == "regression":
        return metrics_module.regression_metrics(y, labels)
    y_prob = None
    if prob is not None and prob.ndim == 1:
        y_prob = prob
    return metrics_module.classification_metrics(y, labels, y_prob=y_prob, classes=classes)


def _suggest_params(trial, task):
    params = {
        "max_depth": trial.suggest_int("max_depth", 3, 10),
        "eta": trial.suggest_float("eta", 0.01, 0.3, log=True),
        "subsample": trial.suggest_float("subsample", 0.6, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
        "min_child_weight": trial.suggest_float("min_child_weight", 1.0, 10.0),
        "gamma": trial.suggest_float("gamma", 0.0, 5.0),
        "reg_alpha": trial.suggest_float("reg_alpha", 0.0, 5.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 0.1, 10.0, log=True),
    }
    return params


def optimize(
    dataset,
    n_trials=20,
    timeout=None,
    seed=42,
    num_boost_round=400,
    early_stopping_rounds=40,
    progress=None,
):
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    task = dataset["task"]
    base = default_params(task, len(dataset.get("classes") or []), dataset.get("class_counts"))
    trials = []

    def objective(trial):
        params = dict(base)
        params.update(_suggest_params(trial, task))
        result = train_model(
            dataset,
            params=params,
            num_boost_round=num_boost_round,
            early_stopping_rounds=early_stopping_rounds,
        )
        score = result["best_score"]
        if score is None:
            score = float("inf")
        trial.set_user_attr("trees", result["trees"])
        trial.set_user_attr("train_seconds", result["train_seconds"])
        trial.set_user_attr("params", result["params"])
        trials.append(
            {
                "number": trial.number,
                "value": None if not np.isfinite(score) else float(score),
                "params": dict(trial.params),
                "trees": result["trees"],
            }
        )
        if progress is not None:
            try:
                progress(
                    {
                        "trial": trial.number + 1,
                        "total": int(n_trials),
                        "value": None if not np.isfinite(score) else float(score),
                        "best": None,
                    }
                )
            except Exception:
                pass
        return score

    study = optuna.create_study(
        direction="minimize",
        sampler=optuna.samplers.TPESampler(seed=int(seed)),
    )
    study.optimize(objective, n_trials=int(n_trials), timeout=timeout, catch=(Exception,))
    completed = [t for t in study.trials if t.state == optuna.trial.TrialState.COMPLETE]
    if not completed:
        raise RuntimeError("Optuna denemeleri tamamlanamadi")
    best = study.best_trial
    best_params = dict(base)
    best_params.update(best.params)
    return {
        "best_params": best_params,
        "best_value": float(best.value),
        "best_trial": int(best.number),
        "trials": trials,
        "n_completed": len(completed),
    }


def export_bundle(
    booster,
    dataset,
    params,
    metrics,
    model_dir,
    experiment_id,
    best_iteration,
    trees,
    train_seconds,
    optimized=False,
    trials=None,
    notes=None,
):
    os.makedirs(model_dir, exist_ok=True)
    raw_path = os.path.join(model_dir, experiment_id + ".xgb.json")
    booster.save(raw_path)
    with open(raw_path, "r", encoding="utf-8") as handle:
        model_json = handle.read()
    bundle = {
        "format": "xgblab-1",
        "app": "XGBoost Lab Pro",
        "created_at": _now(),
        "xgboost_version": xgb_native.version(),
        "task": dataset["task"],
        "target": dataset["target"],
        "feature_names": dataset["feature_names"],
        "input_schema": dataset["input_schema"],
        "classes": dataset["classes"],
        "params": params,
        "metrics": metrics,
        "best_iteration": int(best_iteration),
        "trees": int(trees),
        "train_seconds": float(train_seconds),
        "n_rows": dataset["n_rows"],
        "n_features": dataset["n_features"],
        "optimized": bool(optimized),
        "trials": trials or [],
        "notes": notes or "",
        "model_json": model_json,
    }
    bundle_path = os.path.join(model_dir, experiment_id + ".xgblab")
    with open(bundle_path, "w", encoding="utf-8") as handle:
        json.dump(bundle, handle, ensure_ascii=False)
    return bundle_path, raw_path, bundle


def load_bundle(path):
    if not os.path.exists(path):
        raise FileNotFoundError("Model dosyasi bulunamadi")
    with open(path, "r", encoding="utf-8") as handle:
        bundle = json.load(handle)
    if bundle.get("format") != "xgblab-1":
        raise ValueError("Desteklenmeyen model formati")
    model_json = bundle.get("model_json")
    if not model_json:
        raise ValueError("Model icerigi eksik")
    booster = xgb_native.Booster()
    booster.load_buffer(model_json.encode("utf-8"))
    return booster, bundle


def predict_values(bundle, booster, values, trees=None):
    row = build_feature_row(bundle["input_schema"], bundle["feature_names"], values)
    labels, prob = predict_booster(booster, row, bundle["task"], trees)
    if bundle["task"] == "regression":
        return {"prediction": float(labels[0]), "probability": None, "label": None}
    label_index = int(labels[0])
    classes = bundle.get("classes") or []
    label = classes[label_index] if 0 <= label_index < len(classes) else str(label_index)
    probability = None
    if prob is not None:
        if prob.ndim == 1:
            probability = float(prob[0])
        else:
            probability = float(prob[0, label_index])
    return {"prediction": label, "probability": probability, "label": label}


def new_experiment_id():
    return "exp_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
