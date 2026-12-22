#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Evaluate the frozen model_v001 on data_v001 val and the locked test set.

This script is the ONLY place that reads data/snapshots/data_v001/test.csv.
Run it with default arguments once after src/train_baseline.py finished and the
selected configuration was frozen/committed. It writes:
  results/model_v001/manifest.json
  results/model_v001/val_predictions.csv
  results/model_v001/test_predictions.csv

Run (from repository root, Python 3.10.22 + scikit-learn 1.5.2):
    python src/evaluate.py
For a val-only dry-run without touching test:
    python src/evaluate.py --splits val --output-dir <temporary dir>
"""
import argparse
import csv
import hashlib
import json
import os
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import scipy
import sklearn
import threadpoolctl

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "configs" / "model_v001.json"
DEFAULT_SUMMARY = ROOT / "results" / "model_v001" / "training_summary.json"
DEFAULT_MODEL = ROOT / "models" / "model_v001.joblib"
DEFAULT_OUTPUT_DIR = ROOT / "results" / "model_v001"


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


def hardware_info():
    parts = []
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
                if cpu:
                    parts.append(cpu)
        except Exception:
            pass
    if not parts:
        parts.append(platform.processor() or platform.machine())
    parts.append("{} logical CPUs".format(os.cpu_count()))
    parts.append(platform.platform())
    return "; ".join(parts)


def git_output(args):
    try:
        return subprocess.check_output(["git"] + args, cwd=str(ROOT), stderr=subprocess.DEVNULL, text=True, timeout=15).strip()
    except Exception:
        return None


def load_split(path):
    """Read a data_v001 split CSV; return sample_ids, texts, integer labels."""
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"sample_id", "text", "label", "source", "split"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise SystemExit("Unexpected CSV columns in {}: {}".format(path, reader.fieldnames))
        sample_ids, texts, labels = [], [], []
        for row in reader:
            sample_ids.append(row["sample_id"])
            texts.append(row["text"])
            labels.append(int(row["label"]))
    return sample_ids, texts, np.asarray(labels, dtype=np.int64)


def binary_metrics(y_true, y_pred):
    """Binary metrics with positive class 1 = spam (same definitions as training)."""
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
        "n": int(total),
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


def write_predictions(path, sample_ids, y_true, y_pred, probabilities):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["sample_id", "y_true", "y_pred", "spam_probability"])
        for sid, yt, yp, prob in zip(sample_ids, y_true, y_pred, probabilities):
            writer.writerow([sid, int(yt), int(yp), "{:.8f}".format(float(prob))])


def measure_latency(pipeline, positive_index, val_texts, warmup=30, timed=300):
    """Single-text Pipeline.predict_proba([text]) timing after warm-up."""
    warm_texts = val_texts[:min(warmup, len(val_texts))]
    for text in warm_texts:
        pipeline.predict_proba([text])
    timing_texts = val_texts[:min(timed, len(val_texts))]
    elapsed_ms = []
    for text in timing_texts:
        t0 = time.perf_counter()
        pipeline.predict_proba([text])[:, positive_index]
        elapsed_ms.append((time.perf_counter() - t0) * 1000.0)
    values = np.asarray(elapsed_ms, dtype=float)
    return {
        "hardware": hardware_info(),
        "batch_size": 1,
        "scope": "pure model inference: sklearn Pipeline.predict_proba([text]) on one validation text per call; excludes HTTP/service/file loading",
        "warmup_calls": int(len(warm_texts)),
        "timed_calls": int(len(timing_texts)),
        "median_ms": round(float(np.median(values)), 4),
        "mean_ms": round(float(np.mean(values)), 4),
        "p95_ms": round(float(np.percentile(values, 95)), 4),
        "min_ms": round(float(np.min(values)), 4),
        "max_ms": round(float(np.max(values)), 4),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--splits", nargs="+", choices=("val", "test"), default=["val", "test"])
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--summary", default=str(DEFAULT_SUMMARY))
    parser.add_argument("--model", default=str(DEFAULT_MODEL))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    config_path = Path(args.config)
    summary_path = Path(args.summary)
    model_path = Path(args.model)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    config = json.loads(config_path.read_text(encoding="utf-8"))
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if config["model_version"] != "model_v001" or config["dataset_version"] != "data_v001":
        raise SystemExit("Unexpected version in config; expected model_v001/data_v001.")
    if summary["model_version"] != config["model_version"]:
        raise SystemExit("training_summary.model_version does not match config.")
    if not model_path.is_file():
        raise SystemExit("Model file not found: {}".format(model_path))

    model_sha256 = sha256_file(model_path)
    if model_sha256 != summary["model_sha256"]:
        raise SystemExit("Model SHA256 mismatch: {} != {}".format(model_sha256, summary["model_sha256"]))
    if sha256_file(config_path) != summary["config_sha256"]:
        raise SystemExit("Config SHA256 mismatch: config was modified after training.")

    pipeline = joblib.load(model_path)
    if not hasattr(pipeline, "predict_proba") or not hasattr(pipeline, "classes_"):
        raise SystemExit("Loaded object is not a classifier Pipeline with predict_proba/classes_.")
    classes = [int(c) for c in pipeline.classes_]
    if 1 not in classes or set(classes) != {0, 1}:
        raise SystemExit("Unexpected classes_: {} (expected binary 0/1)".format(classes))
    positive_index = classes.index(1)
    threshold = float(config["threshold"])
    print("Loaded model_v001: sha256={} classes={} threshold={}".format(model_sha256, classes, threshold))

    metrics_by_split = {}
    predictions_by_split = {}
    for split in args.splits:
        meta = config["data"][split]
        data_path = ROOT / meta["path"]
        if not data_path.is_file():
            raise SystemExit("Data file not found: {}".format(data_path))
        actual_sha = sha256_file(data_path)
        if actual_sha != meta["sha256"]:
            raise SystemExit("{} SHA256 mismatch: {} != {}".format(split, actual_sha, meta["sha256"]))
        sample_ids, texts, y_true = load_split(data_path)
        probabilities = pipeline.predict_proba(texts)[:, positive_index]
        y_pred = (probabilities >= threshold).astype(np.int64)
        metrics = binary_metrics(y_true, y_pred)
        pred_name = "{}_predictions.csv".format(split)
        write_predictions(output_dir / pred_name, sample_ids, y_true, y_pred, probabilities)
        metrics_by_split[split] = metrics
        predictions_by_split[split] = "results/model_v001/" + pred_name if output_dir.resolve() == DEFAULT_OUTPUT_DIR.resolve() else str(output_dir / pred_name)
        print("{} metrics: {}".format(split.upper(), json.dumps(metrics, ensure_ascii=False)))

    # Latency is always measured on validation texts only (never test texts).
    _, val_texts, _ = load_split(ROOT / config["data"]["val"]["path"])
    latency = measure_latency(pipeline, positive_index, val_texts)
    print("Latency (val texts, single-text calls): median={} ms mean={} ms p95={} ms".format(
        latency["median_ms"], latency["mean_ms"], latency["p95_ms"]))

    commit = git_output(["rev-parse", "HEAD"]) or "unknown"
    porcelain = git_output(["status", "--porcelain", "--untracked-files=no"])
    dirty = bool(porcelain) if porcelain is not None else None
    evaluated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    env_now = environment_info()
    recorded_env = summary.get("environment", {})
    for key in ("python", "scikit_learn", "joblib"):
        if recorded_env.get(key) != env_now.get(key):
            print("WARNING: environment changed since training: {} {} -> {}".format(key, recorded_env.get(key), env_now.get(key)))

    manifest = {
        "model_version": config["model_version"],
        "dataset_version": config["dataset_version"],
        "model_file": summary["model_file"],
        "model_path_local": summary["model_path_local"],
        "model_sha256": model_sha256,
        "model_size_bytes": model_path.stat().st_size,
        "config_path": "configs/model_v001.json",
        "config_sha256": sha256_file(config_path),
        "training_summary_path": "results/model_v001/training_summary.json",
        "training_summary_sha256": sha256_file(summary_path),
        "code_commit": commit,
        "git_tracked_changes_at_evaluation_start": dirty,
        "seed": config["seed"],
        "threshold": threshold,
        "positive_label": 1,
        "negative_label": 0,
        "trained_at": summary["trained_at_utc"],
        "evaluated_at": evaluated_at,
        "selected_config_id": config["selected_config_id"],
        "algorithm": "TF-IDF character n-grams + LogisticRegression (single sklearn Pipeline)",
        "val_metrics": metrics_by_split.get("val"),
        "test_metrics": metrics_by_split.get("test"),
        "latency": latency,
        "environment": env_now,
        "evaluation": {
            "evaluated_splits": list(args.splits),
            "prediction_files": predictions_by_split,
            "test_evaluated": "test" in args.splits,
            "test_used_for_training": False,
            "test_used_for_selection": False,
            "test_used_for_tuning": False,
            "test_policy": "locked test set; evaluated once by src/evaluate.py after model and config were frozen",
        },
        "evidence": {
            "val_config_comparison": "results/model_v001/val_config_comparison.csv",
            "training_summary": "results/model_v001/training_summary.json",
            "config": "configs/model_v001.json",
        },
    }
    if "test" not in args.splits:
        manifest["evaluation"]["note"] = "val-only dry-run; test has NOT been read or evaluated"
    write_json(output_dir / "manifest.json", manifest)
    print("Wrote manifest: {}".format(output_dir / "manifest.json"))


if __name__ == "__main__":
    main()
