import json
import os
import sqlite3

_DB_PATH = None

_COLUMNS = [
    "id",
    "created_at",
    "name",
    "task",
    "target",
    "n_features",
    "n_train",
    "n_val",
    "n_test",
    "params",
    "metrics",
    "feature_importance",
    "model_path",
    "classes",
    "feature_names",
    "input_schema",
    "best_iteration",
    "train_seconds",
    "optimized",
    "trials",
    "notes",
]

_JSON_COLUMNS = {
    "params",
    "metrics",
    "feature_importance",
    "classes",
    "feature_names",
    "input_schema",
    "trials",
}


def init_db(path):
    global _DB_PATH
    _DB_PATH = path
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS experiments (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                name TEXT,
                task TEXT,
                target TEXT,
                n_features INTEGER,
                n_train INTEGER,
                n_val INTEGER,
                n_test INTEGER,
                params TEXT,
                metrics TEXT,
                feature_importance TEXT,
                model_path TEXT,
                classes TEXT,
                feature_names TEXT,
                input_schema TEXT,
                best_iteration INTEGER,
                train_seconds REAL,
                optimized INTEGER DEFAULT 0,
                trials TEXT,
                notes TEXT
            )
            """
        )
        existing = {row[1] for row in connection.execute("PRAGMA table_info(experiments)")}
        for column in _COLUMNS:
            if column not in existing:
                if column in ("n_features", "n_train", "n_val", "n_test", "best_iteration", "optimized"):
                    connection.execute("ALTER TABLE experiments ADD COLUMN %s INTEGER" % column)
                elif column == "train_seconds":
                    connection.execute("ALTER TABLE experiments ADD COLUMN train_seconds REAL")
                else:
                    connection.execute("ALTER TABLE experiments ADD COLUMN %s TEXT" % column)
        connection.commit()


def _connect():
    if _DB_PATH is None:
        raise RuntimeError("Veritabani yolu ayarlanmadi")
    connection = sqlite3.connect(_DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def _encode(value):
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False)
    return value


def _decode_row(row):
    if row is None:
        return None
    result = dict(row)
    for column in _JSON_COLUMNS:
        raw = result.get(column)
        if raw in (None, ""):
            result[column] = None
            continue
        try:
            result[column] = json.loads(raw)
        except Exception:
            result[column] = raw
    return result


def save_experiment(record):
    values = []
    for column in _COLUMNS:
        value = record.get(column)
        if column in _JSON_COLUMNS:
            value = _encode(value)
        values.append(value)
    placeholders = ",".join(["?"] * len(_COLUMNS))
    assignments = ",".join(["%s=excluded.%s" % (column, column) for column in _COLUMNS])
    sql = "INSERT INTO experiments (%s) VALUES (%s) ON CONFLICT(id) DO UPDATE SET %s" % (
        ",".join(_COLUMNS),
        placeholders,
        assignments,
    )
    with _connect() as connection:
        connection.execute(sql, values)
        connection.commit()
    return record.get("id")


def list_experiments(limit=100):
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM experiments ORDER BY created_at DESC LIMIT ?", (int(limit),)
        ).fetchall()
    return [_decode_row(row) for row in rows]


def get_experiment(experiment_id):
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM experiments WHERE id = ?", (str(experiment_id),)
        ).fetchone()
    return _decode_row(row)


def delete_experiment(experiment_id):
    with _connect() as connection:
        row = connection.execute(
            "SELECT model_path FROM experiments WHERE id = ?", (str(experiment_id),)
        ).fetchone()
        connection.execute("DELETE FROM experiments WHERE id = ?", (str(experiment_id),))
        connection.commit()
    if row and row["model_path"]:
        try:
            if os.path.exists(row["model_path"]):
                os.remove(row["model_path"])
        except OSError:
            pass
    return True


def count_experiments():
    with _connect() as connection:
        row = connection.execute("SELECT COUNT(*) AS total FROM experiments").fetchone()
    return int(row["total"]) if row else 0
