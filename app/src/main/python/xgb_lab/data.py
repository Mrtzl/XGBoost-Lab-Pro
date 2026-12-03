import csv
import os
from collections import Counter

import numpy as np

MISSING_CATEGORY = "__eksik__"
OTHER_CATEGORY = "__diger__"


def _detect_delimiter(sample):
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except Exception:
        counts = {d: sample.count(d) for d in [",", ";", "\t", "|"]}
        return max(counts, key=counts.get) if max(counts.values()) > 0 else ","


def _read_rows(path, max_rows=None):
    if not os.path.exists(path):
        raise FileNotFoundError("CSV dosyasi bulunamadi")
    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as handle:
        sample = handle.read(65536)
        handle.seek(0)
        delimiter = _detect_delimiter(sample)
        reader = csv.reader(handle, delimiter=delimiter)
        rows = []
        truncated = False
        for index, row in enumerate(reader):
            if max_rows is not None and index > max_rows:
                truncated = True
                break
            rows.append(row)
    return rows, delimiter, truncated


def _normalize_header(header):
    names = []
    used = {}
    for index, raw in enumerate(header):
        name = str(raw).strip()
        if not name:
            name = "kolon_%d" % (index + 1)
        base = name
        count = used.get(base, 0)
        if count:
            name = "%s_%d" % (base, count + 1)
        used[base] = count + 1
        names.append(name)
    return names


def _clean_rows(rows, width):
    cleaned = []
    for row in rows:
        if not row or all(str(cell).strip() == "" for cell in row):
            continue
        if len(row) < width:
            row = list(row) + [""] * (width - len(row))
        elif len(row) > width:
            row = list(row[:width])
        cleaned.append(row)
    return cleaned


def _parse_float(value, decimal_comma=False):
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    if decimal_comma:
        text = text.replace(" ", "")
        if "," in text and "." not in text:
            text = text.replace(",", ".")
        elif "," in text and "." in text:
            text = text.replace(".", "").replace(",", ".")
    try:
        result = float(text)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(result):
        return None
    return result


def _infer_type(values, decimal_comma):
    non_empty = 0
    numeric = 0
    for value in values:
        if str(value).strip() == "":
            continue
        non_empty += 1
        if _parse_float(value, decimal_comma) is not None:
            numeric += 1
    if non_empty == 0:
        return "bos"
    if numeric / float(non_empty) >= 0.9:
        return "sayisal"
    return "kategorik"


def _column_stats(values, decimal_comma):
    non_empty = 0
    missing = 0
    numeric = 0
    unique = set()
    for value in values:
        text = str(value).strip()
        if text == "":
            missing += 1
            continue
        non_empty += 1
        unique.add(text)
        if _parse_float(value, decimal_comma) is not None:
            numeric += 1
    kind = "bos"
    if non_empty:
        kind = "sayisal" if numeric / float(non_empty) >= 0.9 else "kategorik"
    return {
        "type": kind,
        "missing": missing,
        "non_empty": non_empty,
        "unique": len(unique),
    }


def inspect_csv(path, max_rows=200000):
    rows, delimiter, truncated = _read_rows(path, max_rows)
    if not rows:
        raise ValueError("CSV dosyasi bos")
    header = _normalize_header(rows[0])
    data = _clean_rows(rows[1:], len(header))
    decimal_comma = delimiter == ";"
    columns = []
    for index, name in enumerate(header):
        values = [row[index] for row in data]
        stats = _column_stats(values, decimal_comma)
        columns.append(
            {
                "name": name,
                "type": stats["type"],
                "missing": stats["missing"],
                "unique": stats["unique"],
            }
        )
    preview = []
    for row in data[:8]:
        preview.append({header[i]: row[i] for i in range(len(header))})
    warnings = []
    if truncated:
        warnings.append("Dosya %d satirdan sonra kesildi." % max_rows)
    return {
        "path": path,
        "name": os.path.basename(path),
        "delimiter": delimiter,
        "row_count": len(data),
        "column_count": len(header),
        "columns": columns,
        "preview": preview,
        "suggested_target": header[-1],
        "warnings": warnings,
    }


def _split_indices(y, task, test_size, val_size, seed):
    rng = np.random.default_rng(int(seed))
    n = len(y)
    train = []
    val = []
    test = []
    if task == "classification":
        for label in np.unique(y):
            idx = np.where(y == label)[0]
            rng.shuffle(idx)
            count = len(idx)
            if count >= 5:
                n_test = max(1, int(round(count * test_size)))
                n_val = max(1, int(round(count * val_size)))
                if n_test + n_val >= count:
                    n_test = 1
                    n_val = 1 if count > 2 else 0
            elif count >= 3:
                n_test = 1
                n_val = 0
            else:
                n_test = 0
                n_val = 0
            test.extend(idx[:n_test].tolist())
            val.extend(idx[n_test : n_test + n_val].tolist())
            train.extend(idx[n_test + n_val :].tolist())
    else:
        idx = np.arange(n)
        rng.shuffle(idx)
        n_test = max(1, int(round(n * test_size))) if n >= 5 else 1
        n_val = max(1, int(round(n * val_size))) if n >= 8 else 0
        if n_test + n_val >= n:
            n_test = 1
            n_val = 0
        test = idx[:n_test].tolist()
        val = idx[n_test : n_test + n_val].tolist()
        train = idx[n_test + n_val :].tolist()
    if not train:
        raise ValueError("Egitim seti bos. Daha fazla satir gerekli.")
    if not test:
        test = [train.pop()]
    if not val:
        val = list(test)
    rng.shuffle(train)
    rng.shuffle(val)
    rng.shuffle(test)
    return np.array(train, dtype=np.int64), np.array(val, dtype=np.int64), np.array(test, dtype=np.int64)


def load_csv(
    path,
    target,
    task=None,
    test_size=0.2,
    val_size=0.15,
    seed=42,
    max_rows=50000,
    max_features=300,
    max_categories=20,
):
    rows, delimiter, truncated = _read_rows(path, max_rows)
    if len(rows) < 2:
        raise ValueError("CSV en az bir baslik ve bir veri satiri icermeli")
    header = _normalize_header(rows[0])
    if target not in header:
        raise ValueError("Hedef kolon bulunamadi: " + str(target))
    data = _clean_rows(rows[1:], len(header))
    if len(data) < 5:
        raise ValueError("En az 5 veri satiri gerekli")
    target_index = header.index(target)
    decimal_comma = delimiter == ";"
    types = []
    for index in range(len(header)):
        values = [row[index] for row in data]
        types.append(_infer_type(values, decimal_comma))
    if task not in ("regression", "classification"):
        task = "regression" if types[target_index] == "sayisal" else "classification"

    kept_rows = []
    target_values = []
    for row in data:
        raw = row[target_index]
        if task == "regression":
            value = _parse_float(raw, decimal_comma)
            if value is None:
                continue
            target_values.append(value)
        else:
            text = str(raw).strip()
            if text == "":
                continue
            target_values.append(text)
        kept_rows.append(row)
    if len(kept_rows) < 5:
        raise ValueError("Hedef degeri gecerli yeterli satir yok")

    warnings = []
    if truncated:
        warnings.append("Dosya %d satirdan sonra kesildi." % max_rows)

    if task == "regression":
        y = np.asarray(target_values, dtype=np.float32)
        classes = []
    else:
        classes = sorted(set(target_values))
        if len(classes) < 2:
            raise ValueError("Siniflandirma icin en az 2 sinif gerekli")
        mapping = {name: i for i, name in enumerate(classes)}
        y = np.asarray([mapping[v] for v in target_values], dtype=np.int32)

    feature_specs = []
    feature_names = []
    columns_data = []
    for index, name in enumerate(header):
        if index == target_index:
            continue
        values = [row[index] for row in kept_rows]
        kind = types[index]
        if kind == "bos":
            continue
        if kind == "sayisal":
            parsed = np.asarray(
                [np.nan if _parse_float(v, decimal_comma) is None else _parse_float(v, decimal_comma) for v in values],
                dtype=np.float32,
            )
            if np.all(np.isnan(parsed)):
                continue
            feature_specs.append({"name": name, "type": "numeric"})
            feature_names.append(name)
            columns_data.append(parsed)
        else:
            texts = []
            for value in values:
                text = str(value).strip()
                texts.append(MISSING_CATEGORY if text == "" else text)
            counts = Counter(texts)
            selected = [
                value
                for value, count in counts.most_common(max_categories + 1)
                if value not in (MISSING_CATEGORY, OTHER_CATEGORY) and count >= 2
            ][:max_categories]
            if not selected:
                continue
            has_missing = MISSING_CATEGORY in counts
            has_other = any(
                value not in selected and value != MISSING_CATEGORY for value in counts
            )
            categories = list(selected)
            feature_specs.append({"name": name, "type": "categorical", "categories": categories})
            for category in categories:
                feature_names.append("%s=%s" % (name, category))
                columns_data.append(
                    np.asarray([1.0 if text == category else 0.0 for text in texts], dtype=np.float32)
                )
            if has_missing:
                feature_names.append("%s=%s" % (name, MISSING_CATEGORY))
                columns_data.append(
                    np.asarray([1.0 if text == MISSING_CATEGORY else 0.0 for text in texts], dtype=np.float32)
                )
            if has_other:
                feature_names.append("%s=%s" % (name, OTHER_CATEGORY))
                columns_data.append(
                    np.asarray(
                        [1.0 if text not in selected and text != MISSING_CATEGORY else 0.0 for text in texts],
                        dtype=np.float32,
                    )
                )
    if not columns_data:
        raise ValueError("Kullanilabilir ozellik kolonu bulunamadi")
    if len(feature_names) > max_features:
        warnings.append(
            "Ozellik sayisi %d ile sinirlandi (toplam %d)." % (max_features, len(feature_names))
        )
        feature_names = feature_names[:max_features]
        columns_data = columns_data[:max_features]
        kept_specs = []
        for spec in feature_specs:
            if spec["type"] == "numeric":
                if spec["name"] in feature_names:
                    kept_specs.append(spec)
            else:
                prefix = spec["name"] + "="
                if any(name.startswith(prefix) for name in feature_names):
                    kept_specs.append(spec)
        feature_specs = kept_specs

    X = np.empty((len(kept_rows), len(columns_data)), dtype=np.float32)
    for index, column in enumerate(columns_data):
        X[:, index] = column

    train_idx, val_idx, test_idx = _split_indices(y, task, test_size, val_size, seed)
    result = {
        "X_train": X[train_idx],
        "y_train": y[train_idx],
        "X_val": X[val_idx],
        "y_val": y[val_idx],
        "X_test": X[test_idx],
        "y_test": y[test_idx],
        "feature_names": feature_names,
        "input_schema": feature_specs,
        "task": task,
        "classes": classes,
        "target": target,
        "n_rows": int(len(kept_rows)),
        "n_features": int(X.shape[1]),
        "n_train": int(len(train_idx)),
        "n_val": int(len(val_idx)),
        "n_test": int(len(test_idx)),
        "class_counts": {str(k): int(v) for k, v in Counter(y.tolist()).items()},
        "delimiter": delimiter,
        "warnings": warnings,
    }
    return result


def build_feature_row(input_schema, feature_names, values):
    index = {name: i for i, name in enumerate(feature_names)}
    row = np.full((1, len(feature_names)), np.nan, dtype=np.float32)
    for spec in input_schema:
        name = spec["name"]
        raw = values.get(name, "")
        if spec["type"] == "numeric":
            parsed = _parse_float(raw)
            if name in index:
                row[0, index[name]] = np.nan if parsed is None else parsed
        else:
            text = str(raw).strip()
            if text == "":
                text = MISSING_CATEGORY
            key = "%s=%s" % (name, text)
            if key in index:
                row[0, index[key]] = 1.0
            elif "%s=%s" % (name, OTHER_CATEGORY) in index:
                row[0, index["%s=%s" % (name, OTHER_CATEGORY)]] = 1.0
    return row
