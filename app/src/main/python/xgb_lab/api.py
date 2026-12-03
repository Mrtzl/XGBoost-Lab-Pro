import json
import os
import shutil
import sqlite3
import sys
import threading
import time
import traceback
from datetime import datetime, timezone

import numpy as np

from . import data as data_module
from . import store
from . import trainer
from . import xgb_native

APP_VERSION = "1.0.0"

_state = {
    "configured": False,
    "files_dir": None,
    "cache_dir": None,
    "native_lib_dir": None,
    "models_dir": None,
    "db_path": None,
    "load_error": None,
}

_train_lock = threading.Lock()


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sanitize(value):
    if isinstance(value, dict):
        return {str(key): _sanitize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    return value


def _require_configured():
    if not _state["configured"]:
        raise RuntimeError("Uygulama yapilandirilmadi")
    if _state["load_error"]:
        raise RuntimeError("XGBoost yuklenemedi: " + str(_state["load_error"]))


def configure(args):
    if isinstance(args, str):
        args = json.loads(args or "{}")
    if not isinstance(args, dict):
        raise ValueError("Argumanlar JSON nesnesi olmali")
    files_dir = args.get("files_dir")
    if not files_dir:
        raise ValueError("files_dir gerekli")
    native_lib_dir = args.get("native_lib_dir") or ""
    cache_dir = args.get("cache_dir") or os.path.join(files_dir, "cache")
    models_dir = os.path.join(files_dir, "models")
    db_path = os.path.join(files_dir, "xgboost_lab.db")
    os.makedirs(models_dir, exist_ok=True)
    os.makedirs(cache_dir, exist_ok=True)
    _state.update(
        {
            "configured": True,
            "files_dir": files_dir,
            "cache_dir": cache_dir,
            "native_lib_dir": native_lib_dir,
            "models_dir": models_dir,
            "db_path": db_path,
            "load_error": None,
        }
    )
    store.init_db(db_path)
    lib_path = os.path.join(native_lib_dir, "libxgboost.so") if native_lib_dir else ""
    try:
        if not lib_path or not os.path.exists(lib_path):
            raise FileNotFoundError("libxgboost.so bulunamadi: " + str(lib_path))
        xgb_native.load_library(lib_path)
    except Exception as exc:
        _state["load_error"] = str(exc)
    return {
        "configured": True,
        "files_dir": files_dir,
        "models_dir": models_dir,
        "db_path": db_path,
        "native_lib_dir": native_lib_dir,
        "xgboost": xgb_native.version() if not _state["load_error"] else None,
        "load_error": _state["load_error"],
    }


def app_info(args=None):
    return {
        "app": "XGBoost Lab Pro",
        "version": APP_VERSION,
        "python": "%d.%d.%d" % (sys.version_info[0], sys.version_info[1], sys.version_info[2]),
        "numpy": np.__version__,
        "xgboost": xgb_native.version() if not _state["load_error"] else None,
        "load_error": _state["load_error"],
        "experiments": store.count_experiments() if _state["configured"] else 0,
        "files_dir": _state["files_dir"],
        "models_dir": _state["models_dir"],
    }


def self_test(args=None):
    _require_configured()
    checks = []
    checks.append({"name": "XGBoost kutuphanesi", "ok": True, "detail": xgb_native.version()})
    checks.append({"name": "NumPy", "ok": True, "detail": np.__version__})
    checks.append({"name": "SQLite", "ok": True, "detail": sqlite3.sqlite_version})
    try:
        import optuna

        checks.append({"name": "Optuna", "ok": True, "detail": optuna.__version__})
    except Exception as exc:
        checks.append({"name": "Optuna", "ok": False, "detail": str(exc)})
    rng = np.random.default_rng(7)
    x = rng.normal(size=(60, 4)).astype(np.float32)
    y = (x[:, 0] * 2.0 + x[:, 1] - 0.5 * x[:, 2]).astype(np.float32)
    dataset = {
        "task": "regression",
        "X_train": x[:40],
        "y_train": y[:40],
        "X_val": x[40:50],
        "y_val": y[40:50],
        "X_test": x[50:],
        "y_test": y[50:],
        "classes": [],
        "class_counts": {},
        "feature_names": ["a", "b", "c", "d"],
        "input_schema": [
            {"name": "a", "type": "numeric"},
            {"name": "b", "type": "numeric"},
            {"name": "c", "type": "numeric"},
            {"name": "d", "type": "numeric"},
        ],
        "target": "hedef",
        "n_rows": 60,
        "n_features": 4,
    }
    try:
        result = trainer.train_model(dataset, num_boost_round=8, early_stopping_rounds=0)
        preds, _ = trainer.predict_booster(result["booster"], dataset["X_test"], "regression", result["trees"])
        error = float(np.mean(np.abs(preds - dataset["y_test"])))
        checks.append(
            {
                "name": "Egitim ve tahmin",
                "ok": True,
                "detail": "8 agac, ortalama mutlak hata %.4f" % error,
            }
        )
        result["booster"].free()
    except Exception as exc:
        checks.append({"name": "Egitim ve tahmin", "ok": False, "detail": str(exc)})
    return {"checks": checks, "ok": all(item["ok"] for item in checks)}


def inspect_csv(args):
    path = args.get("path")
    if not path:
        raise ValueError("path gerekli")
    return data_module.inspect_csv(path, max_rows=int(args.get("max_rows", 200000)))


def dataset_summary(args):
    path = args.get("path")
    if not path:
        raise ValueError("path gerekli")
    return data_module.inspect_csv(path, max_rows=int(args.get("max_rows", 200000)))


def _downsample(history, limit=120):
    if not history:
        return []
    step = max(1, int(len(history) / float(limit)))
    sampled = history[::step]
    if sampled[-1] is not history[-1]:
        sampled.append(history[-1])
    return sampled


def train(args):
    _require_configured()
    if not _train_lock.acquire(blocking=False):
        raise RuntimeError("Zaten bir egitim calisiyor")
    try:
        path = args.get("path")
        target = args.get("target")
        if not path or not target:
            raise ValueError("path ve target gerekli")
        dataset = data_module.load_csv(
            path,
            target,
            task=args.get("task"),
            test_size=float(args.get("test_size", 0.2)),
            val_size=float(args.get("val_size", 0.15)),
            seed=int(args.get("seed", 42)),
            max_rows=int(args.get("max_rows", 50000)),
            max_features=int(args.get("max_features", 300)),
            max_categories=int(args.get("max_categories", 20)),
        )
        optimize_flag = bool(args.get("optimize", False))
        params = dict(args.get("params") or {})
        base = trainer.default_params(dataset["task"], len(dataset["classes"]), dataset["class_counts"])
        base.update({str(k): v for k, v in params.items()})
        n_trials = max(1, min(200, int(args.get("n_trials", 20))))
        timeout = args.get("timeout")
        timeout = None if timeout in (None, "", 0) else float(timeout)
        num_boost_round = max(1, min(2000, int(args.get("num_boost_round", 300))))
        early_stopping = max(0, min(500, int(args.get("early_stopping_rounds", 40))))
        opt_result = None
        if optimize_flag:
            opt_result = trainer.optimize(
                dataset,
                n_trials=n_trials,
                timeout=timeout,
                seed=int(args.get("seed", 42)),
                num_boost_round=max(num_boost_round, 200),
                early_stopping_rounds=early_stopping,
            )
            base = dict(opt_result["best_params"])
        result = trainer.train_model(
            dataset,
            params=base,
            num_boost_round=num_boost_round,
            early_stopping_rounds=early_stopping,
        )
        booster = result["booster"]
        test_metrics = trainer.evaluate_booster(
            booster,
            dataset["X_test"],
            dataset["y_test"],
            dataset["task"],
            dataset["classes"],
            result["trees"],
        )
        importance = booster.feature_importance()[:30]
        experiment_id = trainer.new_experiment_id()
        notes = str(args.get("notes") or "")
        bundle_path, raw_path, bundle = trainer.export_bundle(
            booster,
            dataset,
            result["params"],
            test_metrics,
            _state["models_dir"],
            experiment_id,
            result["best_iteration"],
            result["trees"],
            result["train_seconds"],
            optimized=optimize_flag,
            trials=(opt_result or {}).get("trials"),
            notes=notes,
        )
        name = str(args.get("name") or "").strip()
        if not name:
            name = "%s - %s" % (dataset["task"], os.path.basename(path))
        record = {
            "id": experiment_id,
            "created_at": _now(),
            "name": name,
            "task": dataset["task"],
            "target": dataset["target"],
            "n_features": dataset["n_features"],
            "n_train": dataset["n_train"],
            "n_val": dataset["n_val"],
            "n_test": dataset["n_test"],
            "params": result["params"],
            "metrics": test_metrics,
            "feature_importance": importance,
            "model_path": bundle_path,
            "classes": dataset["classes"],
            "feature_names": dataset["feature_names"],
            "input_schema": dataset["input_schema"],
            "best_iteration": result["best_iteration"],
            "train_seconds": result["train_seconds"],
            "optimized": 1 if optimize_flag else 0,
            "trials": (opt_result or {}).get("trials"),
            "notes": notes,
        }
        store.save_experiment(record)
        response = dict(record)
        response["optimized"] = optimize_flag
        response["raw_model_path"] = raw_path
        response["bundle_size"] = os.path.getsize(bundle_path)
        response["history"] = _downsample(result["history"])
        response["dataset"] = {
            "n_rows": dataset["n_rows"],
            "n_features": dataset["n_features"],
            "n_train": dataset["n_train"],
            "n_val": dataset["n_val"],
            "n_test": dataset["n_test"],
            "class_counts": dataset["class_counts"],
            "warnings": dataset["warnings"],
        }
        response["optimization"] = (
            {
                "best_value": opt_result["best_value"],
                "best_trial": opt_result["best_trial"],
                "n_completed": opt_result["n_completed"],
                "best_params": opt_result["best_params"],
            }
            if opt_result
            else None
        )
        return _sanitize(response)
    finally:
        _train_lock.release()


def list_experiments(args):
    _require_configured()
    limit = max(1, min(500, int(args.get("limit", 100))))
    return store.list_experiments(limit)


def get_experiment(args):
    _require_configured()
    experiment_id = args.get("id")
    if not experiment_id:
        raise ValueError("id gerekli")
    record = store.get_experiment(experiment_id)
    if record is None:
        raise ValueError("Deney bulunamadi")
    return record


def delete_experiment(args):
    _require_configured()
    experiment_id = args.get("id")
    if not experiment_id:
        raise ValueError("id gerekli")
    store.delete_experiment(experiment_id)
    return {"deleted": experiment_id}


def predict(args):
    _require_configured()
    experiment_id = args.get("id")
    if not experiment_id:
        raise ValueError("id gerekli")
    record = store.get_experiment(experiment_id)
    if record is None:
        raise ValueError("Deney bulunamadi")
    booster, bundle = trainer.load_bundle(record["model_path"])
    try:
        trees = int(bundle.get("trees") or 0)
        if args.get("rows") is not None:
            rows = args["rows"]
            if not isinstance(rows, list) or not rows:
                raise ValueError("rows bos olamaz")
            matrix = np.vstack(
                [data_module.build_feature_row(bundle["input_schema"], bundle["feature_names"], row) for row in rows]
            )
            labels, prob = trainer.predict_booster(booster, matrix, bundle["task"], trees or None)
            results = []
            classes = bundle.get("classes") or []
            for index in range(len(rows)):
                if bundle["task"] == "regression":
                    results.append({"prediction": float(labels[index]), "probability": None, "label": None})
                else:
                    label_index = int(labels[index])
                    probability = None
                    if prob is not None:
                        probability = (
                            float(prob[index])
                            if prob.ndim == 1
                            else float(prob[index, label_index])
                        )
                    results.append(
                        {
                            "prediction": classes[label_index] if label_index < len(classes) else str(label_index),
                            "probability": probability,
                            "label": classes[label_index] if label_index < len(classes) else str(label_index),
                        }
                    )
            return {"results": results}
        values = args.get("values") or {}
        return trainer.predict_values(bundle, booster, values, trees or None)
    finally:
        booster.free()


def load_model_info(args):
    _require_configured()
    path = args.get("path")
    if not path:
        raise ValueError("path gerekli")
    booster, bundle = trainer.load_bundle(path)
    try:
        info = {key: value for key, value in bundle.items() if key != "model_json"}
        info["num_feature"] = booster.num_feature()
        info["path"] = path
        info["size"] = os.path.getsize(path)
        return info
    finally:
        booster.free()


def import_model(args):
    _require_configured()
    path = args.get("path")
    if not path:
        raise ValueError("path gerekli")
    booster, bundle = trainer.load_bundle(path)
    booster.free()
    experiment_id = trainer.new_experiment_id()
    destination = os.path.join(_state["models_dir"], experiment_id + ".xgblab")
    shutil.copyfile(path, destination)
    name = str(args.get("name") or "").strip()
    if not name:
        name = "Ice aktarilan model - " + os.path.basename(path)
    record = {
        "id": experiment_id,
        "created_at": _now(),
        "name": name,
        "task": bundle.get("task"),
        "target": bundle.get("target"),
        "n_features": bundle.get("n_features"),
        "n_train": bundle.get("n_rows"),
        "n_val": 0,
        "n_test": 0,
        "params": bundle.get("params"),
        "metrics": bundle.get("metrics"),
        "feature_importance": [],
        "model_path": destination,
        "classes": bundle.get("classes"),
        "feature_names": bundle.get("feature_names"),
        "input_schema": bundle.get("input_schema"),
        "best_iteration": bundle.get("best_iteration"),
        "train_seconds": bundle.get("train_seconds"),
        "optimized": 1 if bundle.get("optimized") else 0,
        "trials": bundle.get("trials"),
        "notes": "Ice aktarildi: " + os.path.basename(path),
    }
    store.save_experiment(record)
    return record


_METHODS = {
    "configure": configure,
    "app_info": app_info,
    "self_test": self_test,
    "inspect_csv": inspect_csv,
    "dataset_summary": dataset_summary,
    "train": train,
    "list_experiments": list_experiments,
    "get_experiment": get_experiment,
    "delete_experiment": delete_experiment,
    "predict": predict,
    "load_model_info": load_model_info,
    "import_model": import_model,
}


def invoke(method, args_json):
    started = time.time()
    try:
        if method not in _METHODS:
            raise ValueError("Bilinmeyen islem: " + str(method))
        args = {}
        if args_json:
            args = json.loads(args_json)
            if not isinstance(args, dict):
                raise ValueError("Argumanlar JSON nesnesi olmali")
        result = _METHODS[method](args)
        return json.dumps(
            {"ok": True, "data": _sanitize(result), "elapsed": round(time.time() - started, 3)},
            ensure_ascii=False,
        )
    except Exception as exc:
        return json.dumps(
            {
                "ok": False,
                "error": str(exc),
                "trace": traceback.format_exc(),
                "elapsed": round(time.time() - started, 3),
            },
            ensure_ascii=False,
        )
