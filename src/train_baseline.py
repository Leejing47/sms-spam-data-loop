#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Train and select the final SMS spam model model_v001 on data_v001.

Rules enforced by this script:
- train.csv is used to fit each candidate Pipeline;
- val.csv is used ONLY to compare the three small pre-declared candidates;
- test.csv is never opened here. It is read only by src/evaluate.py after
  this script has finished and the selected configuration is frozen.

Run (from the repository root, Python 3.10.22 + scikit-learn 1.5.2):
    python src/train_baseline.py
"""
import csv
import hashlib
import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import scipy
import sklearn
import threadpoolctl
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "snapshots" / "data_v001"
TRAIN_PATH = DATA_DIR / "train.csv"
VAL_PATH = DATA_DIR / "val.csv"
DATA_MANIFEST_PATH = DATA_DIR / "manifest.json"
MODEL_PATH = ROOT / "models" / "model_v001.joblib"
CONFIG_PATH = ROOT / "configs" / "model_v001.json"
RESULTS_DIR = ROOT / "results" / "model_v001"

MODEL_VERSION = "model_v001"
DATASET_VERSION = "data_v001"
SEED = 42
THRESHOLD = 0.5


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")


def environment_info():
    return {
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "scikit_learn": sklearn.__version__,
        "joblib": joblib.__version__,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "threadpoolctl": threadpoolctl.__version__,
        "platform": platform.platform(),
    }


def load_split(path):
    """Read a data_v001 split CSV and return its text and integer labels."""
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"sample_id", "text", "label", "source", "split"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise SystemExit("Unexpected CSV columns in {}: {}".format(path, reader.fieldnames))
        texts, labels, sample_ids = [], [], []
        for row in reader:
            texts.append(row["text"])
            labels.append(int(row["label"]))
            sample_ids.append(row["sample_id"])
    labels = np.asarray(labels, dtype=np.int64)
    if not set(np.unique(labels)).issubset({0, 1}):
        raise SystemExit("Labels must be 0/1 in {}".format(path))
    return texts, labels, sample_ids


def binary_metrics(y_true, y_pred):
    """Compute the required binary metrics for positive class 1 = spam."""
    y_true = np.asarray(y_true, dtype=np.int64)
    y_pred = np.asarray(y_pred, dtype=np.int64)
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    total = tp + tn + fp + fn
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    f1 = (2 * tp) / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
    fpr = fp / (fp + tn) if (fp + tn) else None
    return {
        "accuracy": round((tp + tn) / total, 6) if total else None,
        "spam_precision": round(precision, 6) if precision is not None else None,
        "spam_recall": round(recall, 6) if recall is not None else None,
        "spam_f1": round(f1, 6) if f1 is not None else None,
        "normal_fpr": round(fpr, 6) if fpr is not None else None,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
    }


def candidate_configs():
    """The three pre-declared small candidate configurations.

    Only these three configurations are compared on val; no test data is read.
    """
    base_features = {
        "analyzer": "char",
        "min_df": 2,
        "sublinear_tf": True,
        "max_features": 80000,
        "lowercase": True,
    }
    base_clf = {
        "solver": "liblinear",
        "max_iter": 1000,
        "random_state": SEED,
    }
    return [
        {
            "config_id": "char_2_4_c4",
            "description": "字符 2-4 gram + LogisticRegression(C=4.0, class_weight=None)",
            "features": dict(base_features, ngram_range=(2, 4)),
            "classifier": dict(base_clf, C=4.0, class_weight=None),
        },
        {
            "config_id": "char_1_3_c4",
            "description": "字符 1-3 gram + LogisticRegression(C=4.0, class_weight=None)",
            "features": dict(base_features, ngram_range=(1, 3)),
            "classifier": dict(base_clf, C=4.0, class_weight=None),
        },
        {
            "config_id": "char_2_4_c4_balanced",
            "description": "字符 2-4 gram + LogisticRegression(C=4.0, class_weight=balanced)",
            "features": dict(base_features, ngram_range=(2, 4)),
            "classifier": dict(base_clf, C=4.0, class_weight="balanced"),
        },
    ]


def build_pipeline(candidate):
    features = candidate["features"]
    clf = candidate["classifier"]
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            analyzer=features["analyzer"],
            ngram_range=tuple(features["ngram_range"]),
            min_df=features["min_df"],
            sublinear_tf=features["sublinear_tf"],
            max_features=features["max_features"],
            lowercase=features["lowercase"],
        )),
        ("logreg", LogisticRegression(
            C=clf["C"],
            class_weight=clf["class_weight"],
            solver=clf["solver"],
            max_iter=clf["max_iter"],
            random_state=clf["random_state"],
        )),
    ])


def positive_probabilities(pipeline, texts):
    """Return P(label=1) from predict_proba for every text, using classes_."""
    classes = [int(c) for c in pipeline.classes_]
    if 1 not in classes:
        raise SystemExit("Model classes_ does not include label 1: {}".format(classes))
    return pipeline.predict_proba(texts)[:, classes.index(1)]


def main():
    if not TRAIN_PATH.is_file() or not VAL_PATH.is_file() or not DATA_MANIFEST_PATH.is_file():
        raise SystemExit("Required data_v001 local CSV files not found under {}".format(DATA_DIR))
    data_manifest = json.loads(DATA_MANIFEST_PATH.read_text(encoding="utf-8"))
    expected_hashes = data_manifest["files_sha256"]
    for name, path in (("train.csv", TRAIN_PATH), ("val.csv", VAL_PATH)):
        actual = sha256_file(path)
        if actual != expected_hashes[name]:
            raise SystemExit("{} SHA256 mismatch: {} != {}".format(name, actual, expected_hashes[name]))
    # IMPORTANT: test.csv is intentionally not opened or read by this script.

    train_texts, train_labels, train_ids = load_split(TRAIN_PATH)
    val_texts, val_labels, val_ids = load_split(VAL_PATH)
    print("Loaded data_v001: train={} val={} (test not read)".format(len(train_texts), len(val_texts)))

    candidates = candidate_configs()
    records = []
    pipelines = {}
    for candidate in candidates:
        start = time.perf_counter()
        pipeline = build_pipeline(candidate)
        pipeline.fit(train_texts, train_labels)
        fit_seconds = time.perf_counter() - start
        val_prob = positive_probabilities(pipeline, val_texts)
        val_pred = (val_prob >= THRESHOLD).astype(np.int64)
        metrics = binary_metrics(val_labels, val_pred)
        record = {
            "config_id": candidate["config_id"],
            "description": candidate["description"],
            "ngram_range": "{}-{}".format(*candidate["features"]["ngram_range"]),
            "min_df": candidate["features"]["min_df"],
            "sublinear_tf": candidate["features"]["sublinear_tf"],
            "max_features": candidate["features"]["max_features"],
            "C": candidate["classifier"]["C"],
            "class_weight": candidate["classifier"]["class_weight"],
            "solver": candidate["classifier"]["solver"],
            "max_iter": candidate["classifier"]["max_iter"],
            "accuracy": metrics["accuracy"],
            "spam_precision": metrics["spam_precision"],
            "spam_recall": metrics["spam_recall"],
            "spam_f1": metrics["spam_f1"],
            "normal_fpr": metrics["normal_fpr"],
            "tn": metrics["tn"],
            "fp": metrics["fp"],
            "fn": metrics["fn"],
            "tp": metrics["tp"],
            "n_features": int(len(pipeline.named_steps["tfidf"].vocabulary_)),
            "fit_seconds": round(fit_seconds, 3),
        }
        records.append(record)
        pipelines[candidate["config_id"]] = pipeline
        print("VAL {}: f1={} recall={} precision={} fpr={} accuracy={} features={} fit_s={}".format(
            candidate["config_id"], metrics["spam_f1"], metrics["spam_recall"],
            metrics["spam_precision"], metrics["normal_fpr"], metrics["accuracy"],
            record["n_features"], record["fit_seconds"]))

    # Select by validation spam_f1; ties: higher spam_recall, lower normal_fpr, then declared order.
    def selection_key(record):
        f1 = record["spam_f1"] if record["spam_f1"] is not None else -1.0
        recall = record["spam_recall"] if record["spam_recall"] is not None else -1.0
        fpr = record["normal_fpr"] if record["normal_fpr"] is not None else 2.0
        return (f1, recall, -fpr)

    best_record = max(records, key=selection_key)
    best_candidate = next(c for c in candidates if c["config_id"] == best_record["config_id"])
    best_pipeline = pipelines[best_candidate["config_id"]]
    print("Selected by val spam_f1: {}".format(best_record["config_id"]))

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Save the complete sklearn Pipeline (TF-IDF vectorizer + LogisticRegression).
    joblib.dump(best_pipeline, MODEL_PATH, compress=3)
    trained_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    model_sha256 = sha256_file(MODEL_PATH)
    model_size = MODEL_PATH.stat().st_size

    # Write the small val comparison table (no text, only configuration/metrics).
    comparison_path = RESULTS_DIR / "val_config_comparison.csv"
    comparison_fields = [
        "config_id", "description", "ngram_range", "min_df", "sublinear_tf",
        "max_features", "C", "class_weight", "solver", "max_iter",
        "accuracy", "spam_precision", "spam_recall", "spam_f1", "normal_fpr",
        "tn", "fp", "fn", "tp", "n_features", "fit_seconds", "selected",
    ]
    for record in records:
        record["class_weight"] = "None" if record["class_weight"] is None else str(record["class_weight"])
        record["selected"] = record["config_id"] == best_record["config_id"]
    with open(comparison_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=comparison_fields)
        writer.writeheader()
        for record in records:
            writer.writerow({field: record[field] for field in comparison_fields})

    env = environment_info()
    candidate_list = []
    for candidate in candidates:
        candidate_list.append({
            "config_id": candidate["config_id"],
            "description": candidate["description"],
            "features": {k: (list(v) if isinstance(v, tuple) else v) for k, v in candidate["features"].items()},
            "classifier": candidate["classifier"],
        })

    config = {
        "model_version": MODEL_VERSION,
        "dataset_version": DATASET_VERSION,
        "seed": SEED,
        "threshold": THRESHOLD,
        "positive_label": 1,
        "negative_label": 0,
        "pipeline_type": "sklearn.pipeline.Pipeline",
        "features": dict(best_candidate["features"], ngram_range=list(best_candidate["features"]["ngram_range"]), type="TfidfVectorizer"),
        "classifier": dict(best_candidate["classifier"], type="LogisticRegression"),
        "selected_config_id": best_candidate["config_id"],
        "candidates_evaluated": candidate_list,
        "selection": {
            "data": "data/snapshots/data_v001/val.csv",
            "metric": "spam_f1",
            "tie_breakers": ["spam_recall", "lower normal_fpr", "declaration order"],
            "comparison_file": "results/model_v001/val_config_comparison.csv",
        },
        "data": {
            "train": {"path": "data/snapshots/data_v001/train.csv", "rows": len(train_texts), "sha256": expected_hashes["train.csv"]},
            "val": {"path": "data/snapshots/data_v001/val.csv", "rows": len(val_texts), "sha256": expected_hashes["val.csv"]},
            "test": {"path": "data/snapshots/data_v001/test.csv", "rows": data_manifest["split_rows"]["test"], "sha256": expected_hashes["test.csv"], "usage": "locked test set; only src/evaluate.py after code and config freeze"},
        },
        "environment": env,
    }
    write_json(CONFIG_PATH, config)

    training_summary = {
        "model_version": MODEL_VERSION,
        "dataset_version": DATASET_VERSION,
        "trained_at_utc": trained_at,
        "selected_config_id": best_candidate["config_id"],
        "model_file": "model_v001.joblib",
        "model_path_local": "models/model_v001.joblib",
        "model_sha256": model_sha256,
        "model_size_bytes": model_size,
        "seed": SEED,
        "threshold": THRESHOLD,
        "config_path": "configs/model_v001.json",
        "config_sha256": sha256_file(CONFIG_PATH),
        "val_metrics": {
            "accuracy": best_record["accuracy"],
            "spam_precision": best_record["spam_precision"],
            "spam_recall": best_record["spam_recall"],
            "spam_f1": best_record["spam_f1"],
            "normal_fpr": best_record["normal_fpr"],
            "tn": best_record["tn"],
            "fp": best_record["fp"],
            "fn": best_record["fn"],
            "tp": best_record["tp"],
        },
        "selection_rule": "highest val spam_f1; tie-break higher spam_recall, lower normal_fpr, declaration order",
        "val_config_comparison": "results/model_v001/val_config_comparison.csv",
        "n_features": best_record["n_features"],
        "environment": env,
    }
    write_json(RESULTS_DIR / "training_summary.json", training_summary)
    print("Saved model: {} ({} bytes)".format(MODEL_PATH, model_size))
    print("model_sha256: {}".format(model_sha256))
    print("config: {}".format(CONFIG_PATH))
    print("results: {}".format(RESULTS_DIR))
    print("Next step: review/freeze the config, commit code+config, then run src/evaluate.py once.")


if __name__ == "__main__":
    main()
