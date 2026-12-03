import ctypes
import json
import os
from collections import defaultdict

import numpy as np

_lib = None
_lib_path = None


class XGBoostError(RuntimeError):
    pass


def _check(code):
    if code != 0:
        msg = "XGBoost error"
        if _lib is not None:
            try:
                raw = _lib.XGBGetLastError()
                if raw:
                    msg = raw.decode("utf-8", "replace")
            except Exception:
                pass
        raise XGBoostError(msg)


def load_library(path):
    global _lib, _lib_path
    if _lib is not None:
        return _lib
    if not os.path.exists(path):
        raise XGBoostError("libxgboost.so bulunamadi: " + path)
    lib = ctypes.CDLL(path)
    c_void_p = ctypes.c_void_p
    c_char_p = ctypes.c_char_p
    c_int = ctypes.c_int
    c_uint = ctypes.c_uint
    c_uint64 = ctypes.c_uint64
    c_float = ctypes.c_float

    lib.XGBGetLastError.argtypes = []
    lib.XGBGetLastError.restype = c_char_p

    lib.XGBoosterCreate.argtypes = [ctypes.POINTER(c_void_p), c_uint64, ctypes.POINTER(c_void_p)]
    lib.XGBoosterCreate.restype = c_int
    lib.XGBoosterFree.argtypes = [c_void_p]
    lib.XGBoosterFree.restype = c_int
    lib.XGBoosterSetParam.argtypes = [c_void_p, c_char_p, c_char_p]
    lib.XGBoosterSetParam.restype = c_int
    lib.XGBoosterUpdateOneIter.argtypes = [c_void_p, c_int, c_void_p]
    lib.XGBoosterUpdateOneIter.restype = c_int
    lib.XGBoosterEvalOneIter.argtypes = [
        c_void_p,
        c_int,
        ctypes.POINTER(c_void_p),
        ctypes.POINTER(c_char_p),
        c_uint64,
        ctypes.POINTER(c_char_p),
    ]
    lib.XGBoosterEvalOneIter.restype = c_int
    lib.XGBoosterPredict.argtypes = [
        c_void_p,
        c_void_p,
        c_int,
        c_uint,
        c_int,
        ctypes.POINTER(c_uint64),
        ctypes.POINTER(ctypes.POINTER(c_float)),
    ]
    lib.XGBoosterPredict.restype = c_int
    lib.XGBoosterSaveModel.argtypes = [c_void_p, c_char_p]
    lib.XGBoosterSaveModel.restype = c_int
    lib.XGBoosterLoadModel.argtypes = [c_void_p, c_char_p]
    lib.XGBoosterLoadModel.restype = c_int
    lib.XGBoosterLoadModelFromBuffer.argtypes = [c_void_p, c_char_p, c_uint64]
    lib.XGBoosterLoadModelFromBuffer.restype = c_int
    lib.XGBoosterGetNumFeature.argtypes = [c_void_p, ctypes.POINTER(c_uint64)]
    lib.XGBoosterGetNumFeature.restype = c_int
    lib.XGBoosterDumpModelEx.argtypes = [
        c_void_p,
        c_char_p,
        c_int,
        c_char_p,
        ctypes.POINTER(c_uint64),
        ctypes.POINTER(ctypes.POINTER(c_char_p)),
    ]
    lib.XGBoosterDumpModelEx.restype = c_int

    lib.XGDMatrixCreateFromMat.argtypes = [
        ctypes.POINTER(c_float),
        c_uint64,
        c_uint64,
        c_float,
        ctypes.POINTER(c_void_p),
    ]
    lib.XGDMatrixCreateFromMat.restype = c_int
    lib.XGDMatrixFree.argtypes = [c_void_p]
    lib.XGDMatrixFree.restype = c_int
    lib.XGDMatrixSetFloatInfo.argtypes = [c_void_p, c_char_p, ctypes.POINTER(c_float), c_uint64]
    lib.XGDMatrixSetFloatInfo.restype = c_int

    if hasattr(lib, "XGBoostVersion"):
        lib.XGBoostVersion.argtypes = [
            ctypes.POINTER(c_int),
            ctypes.POINTER(c_int),
            ctypes.POINTER(c_int),
        ]
        lib.XGBoostVersion.restype = None

    _lib = lib
    _lib_path = path
    return lib


def version():
    if _lib is None:
        return "yuklenmedi"
    if not hasattr(_lib, "XGBoostVersion"):
        return "bilinmiyor"
    major = ctypes.c_int()
    minor = ctypes.c_int()
    patch = ctypes.c_int()
    _lib.XGBoostVersion(ctypes.byref(major), ctypes.byref(minor), ctypes.byref(patch))
    return "%d.%d.%d" % (major.value, minor.value, patch.value)


class DMatrix:
    def __init__(self, data, missing=np.nan):
        if _lib is None:
            raise XGBoostError("XGBoost kutuphanesi yuklenmedi")
        arr = np.ascontiguousarray(data, dtype=np.float32)
        if arr.ndim != 2:
            raise XGBoostError("DMatrix verisi 2 boyutlu olmali")
        self.nrow, self.ncol = arr.shape
        self._data = arr
        handle = ctypes.c_void_p()
        _check(
            _lib.XGDMatrixCreateFromMat(
                arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                self.nrow,
                self.ncol,
                ctypes.c_float(missing),
                ctypes.byref(handle),
            )
        )
        self.handle = handle
        self._freed = False

    def set_label(self, labels):
        arr = np.ascontiguousarray(labels, dtype=np.float32).reshape(-1)
        if arr.size != self.nrow:
            raise XGBoostError("Etiket sayisi satir sayisiyla uyusmuyor")
        _check(
            _lib.XGDMatrixSetFloatInfo(
                self.handle,
                b"label",
                arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                arr.size,
            )
        )

    def set_weight(self, weights):
        arr = np.ascontiguousarray(weights, dtype=np.float32).reshape(-1)
        if arr.size != self.nrow:
            raise XGBoostError("Agirlik sayisi satir sayisiyla uyusmuyor")
        _check(
            _lib.XGDMatrixSetFloatInfo(
                self.handle,
                b"weight",
                arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                arr.size,
            )
        )

    def free(self):
        if not self._freed:
            _lib.XGDMatrixFree(self.handle)
            self._freed = True

    def __del__(self):
        try:
            self.free()
        except Exception:
            pass


class Booster:
    def __init__(self, dmats=None):
        if _lib is None:
            raise XGBoostError("XGBoost kutuphanesi yuklenmedi")
        dmats = dmats or []
        handle = ctypes.c_void_p()
        if dmats:
            arr = (ctypes.c_void_p * len(dmats))(*[d.handle for d in dmats])
            _check(_lib.XGBoosterCreate(arr, len(dmats), ctypes.byref(handle)))
        else:
            _check(_lib.XGBoosterCreate(None, 0, ctypes.byref(handle)))
        self.handle = handle
        self._freed = False

    def set_param(self, name, value):
        _check(_lib.XGBoosterSetParam(self.handle, str(name).encode(), str(value).encode()))

    def set_params(self, params):
        for key, value in params.items():
            self.set_param(key, value)

    def update(self, dtrain, iteration):
        _check(_lib.XGBoosterUpdateOneIter(self.handle, int(iteration), dtrain.handle))

    def eval(self, iteration, evals):
        dmats = (ctypes.c_void_p * len(evals))(*[d.handle for d, _ in evals])
        names = (ctypes.c_char_p * len(evals))(*[str(n).encode() for _, n in evals])
        out = ctypes.c_char_p()
        _check(
            _lib.XGBoosterEvalOneIter(
                self.handle,
                int(iteration),
                dmats,
                names,
                len(evals),
                ctypes.byref(out),
            )
        )
        if not out.value:
            return ""
        return out.value.decode("utf-8", "replace")

    def predict(self, dmat, ntree_limit=0):
        out_len = ctypes.c_uint64()
        out_ptr = ctypes.POINTER(ctypes.c_float)()
        _check(
            _lib.XGBoosterPredict(
                self.handle,
                dmat.handle,
                0,
                int(ntree_limit),
                0,
                ctypes.byref(out_len),
                ctypes.byref(out_ptr),
            )
        )
        if out_len.value == 0:
            return np.zeros(0, dtype=np.float32)
        return np.ctypeslib.as_array(out_ptr, shape=(out_len.value,)).copy()

    def save(self, path):
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        _check(_lib.XGBoosterSaveModel(self.handle, path.encode()))

    def load(self, path):
        if not os.path.exists(path):
            raise XGBoostError("Model dosyasi bulunamadi: " + path)
        _check(_lib.XGBoosterLoadModel(self.handle, path.encode()))

    def load_buffer(self, data):
        if not data:
            raise XGBoostError("Model icerigi bos")
        _check(_lib.XGBoosterLoadModelFromBuffer(self.handle, data, len(data)))

    def num_feature(self):
        out = ctypes.c_uint64()
        _check(_lib.XGBoosterGetNumFeature(self.handle, ctypes.byref(out)))
        return int(out.value)

    def dump_json(self):
        out_len = ctypes.c_uint64()
        arr = ctypes.POINTER(ctypes.c_char_p)()
        _check(
            _lib.XGBoosterDumpModelEx(
                self.handle,
                b"",
                1,
                b"json",
                ctypes.byref(out_len),
                ctypes.byref(arr),
            )
        )
        trees = []
        for i in range(out_len.value):
            raw = arr[i]
            if raw:
                trees.append(raw.decode("utf-8", "replace"))
        return trees

    def feature_importance(self):
        gain = defaultdict(float)
        weight = defaultdict(int)
        cover = defaultdict(float)
        try:
            trees = self.dump_json()
        except Exception:
            return []
        for text in trees:
            try:
                tree = json.loads(text)
            except Exception:
                continue
            stack = [tree]
            while stack:
                node = stack.pop()
                if isinstance(node, list):
                    stack.extend(node)
                    continue
                if not isinstance(node, dict):
                    continue
                split = node.get("split")
                if split:
                    gain[split] += float(node.get("gain", 0.0) or 0.0)
                    cover[split] += float(node.get("cover", 0.0) or 0.0)
                    weight[split] += 1
                children = node.get("children")
                if isinstance(children, list):
                    stack.extend(children)
        rows = []
        for name, value in gain.items():
            rows.append(
                {
                    "feature": name,
                    "gain": float(value),
                    "weight": int(weight.get(name, 0)),
                    "cover": float(cover.get(name, 0.0)),
                }
            )
        rows.sort(key=lambda r: r["gain"], reverse=True)
        return rows

    def free(self):
        if not self._freed:
            _lib.XGBoosterFree(self.handle)
            self._freed = True

    def __del__(self):
        try:
            self.free()
        except Exception:
            pass


def parse_eval_value(message, prefix="val-"):
    if not message:
        return None
    for token in message.replace("\t", " ").split():
        if token.startswith(prefix) and ":" in token:
            try:
                return float(token.split(":", 1)[1])
            except ValueError:
                return None
    return None
