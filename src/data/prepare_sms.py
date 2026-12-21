#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清洗短信二分类 CSV，并生成可复现的数据集快照（仅用 Python 标准库）。"""
import argparse
import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

TEXT_ALIASES = ("text", "message", "sms", "内容", "短信", "短信内容")
LABEL_ALIASES = ("label", "target", "类别", "标签", "分类", "is_spam")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_for_id(text):
    # 仅用于完全重复检测和稳定 ID，不改模型实际收到的短信文本。
    return re.sub(r"\s+", " ", text).strip().casefold()


def parse_label(value):
    v = value.strip().casefold()
    if v in {"0", "ham", "normal", "正常", "非垃圾", "非垃圾短信"}:
        return 0
    if v in {"1", "spam", "junk", "垃圾", "垃圾短信"}:
        return 1
    raise ValueError("无法识别标签 {!r}，请先将标签映射为 0（正常）或 1（垃圾）".format(value))


def detect_columns(headers, text_col, label_col):
    lookup = {h.strip().casefold(): h for h in headers}
    def choose(requested, aliases, kind):
        if requested:
            if requested not in headers:
                raise ValueError("指定的{}列 {!r} 不在表头 {} 中".format(kind, requested, headers))
            return requested
        for alias in aliases:
            if alias.casefold() in lookup:
                return lookup[alias.casefold()]
        raise ValueError("找不到{}列，请用命令参数显式指定。当前表头：{}".format(kind, headers))
    return choose(text_col, TEXT_ALIASES, "文本"), choose(label_col, LABEL_ALIASES, "标签")


def split_groups(rows, seed):
    """按标签分层，将相同规范化文本作为一个组后确定性切分。"""
    by_label = defaultdict(list)
    for row in rows:
        by_label[row["label"]].append(row)
    rng = random.Random(seed)
    out = {"train": [], "val": [], "test": []}
    for label, group in sorted(by_label.items()):
        rng.shuffle(group)
        n = len(group)
        n_train = int(n * 0.70)
        n_val = int(n * 0.15)
        # 留下测试集；小类别少于 3 条时无法保证三个 split 都含该类。
        if n >= 3:
            n_train = max(1, min(n - 2, n_train))
            n_val = max(1, min(n - n_train - 1, n_val))
        else:
            n_train = max(1, n_train)
            n_val = 0
        chunks = (group[:n_train], group[n_train:n_train + n_val], group[n_train + n_val:])
        for split, chunk in zip(("train", "val", "test"), chunks):
            for row in chunk:
                row["split"] = split
                out[split].append(row)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, help="源 CSV/TSV 路径")
    ap.add_argument("--output", required=True, help="新数据版本目录，例如 data/snapshots/data_v001")
    ap.add_argument("--source-name", required=True)
    ap.add_argument("--source-url", required=True)
    ap.add_argument("--license", required=True, help="数据页面说明的许可/使用条款；不确定时注明待核实")
    ap.add_argument("--text-col")
    ap.add_argument("--label-col")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    src, outdir = Path(args.input), Path(args.output)
    if not src.is_file():
        ap.error("输入文件不存在：{}".format(src))
    if outdir.exists() and any(outdir.iterdir()):
        ap.error("输出目录已存在且非空；为保护历史快照，请换一个新版本目录：{}".format(outdir))

    with src.open("r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        if not reader.fieldnames:
            ap.error("文件没有表头；请添加表头后重试")
        text_col, label_col = detect_columns(reader.fieldnames, args.text_col, args.label_col)
        clean, empty_count, duplicate_count = [], 0, 0
        seen = {}
        for line_no, raw in enumerate(reader, start=2):
            text = (raw.get(text_col) or "").strip()
            if not text:
                empty_count += 1
                continue
            try:
                label = parse_label(raw.get(label_col) or "")
            except ValueError as e:
                raise SystemExit("第 {} 行：{}".format(line_no, e))
            key = normalize_for_id(text)
            if key in seen:
                if seen[key] != label:
                    raise SystemExit("第 {} 行与前面完全重复的短信标签冲突；请人工核验后再运行。".format(line_no))
                duplicate_count += 1
                continue
            seen[key] = label
            sample_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
            clean.append({"sample_id": sample_id, "text": text, "label": label,
                          "source": args.source_name, "split": ""})

    if len(clean) < 10:
        raise SystemExit("去重后只有 {} 条样本；请检查输入或取得更多数据，暂不生成正式数据快照。".format(len(clean)))
    if len({r["label"] for r in clean}) < 2:
        raise SystemExit("清洗后只有一个类别，二分类数据必须同时包含 0 和 1。")
    split = split_groups(clean, args.seed)
    outdir.mkdir(parents=True, exist_ok=True)
    fields = ["sample_id", "text", "label", "source", "split"]
    for name, records in split.items():
        path = outdir / (name + ".csv")
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(records)
    all_rows = [r for name in ("train", "val", "test") for r in split[name]]
    with (outdir / "sample_manifest.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_rows)
    counts = {name: dict(Counter(str(r["label"]) for r in records)) for name, records in split.items()}
    created_at = datetime.now(timezone.utc).isoformat()
    files_sha256 = {name + ".csv": sha256(outdir / (name + ".csv")) for name in split}
    policy = "test.csv is reserved for final evaluation only; do not train, tune, or select candidates with it."
    test_ids = sorted(r["sample_id"] for r in split["test"])
    test_ids_payload = "\n".join(test_ids) + ("\n" if test_ids else "")
    test_lock = {
        "dataset_version": outdir.name,
        "locked_at_utc": created_at,
        "test_split_file": "test.csv",
        "test_rows": len(split["test"]),
        "test_class_counts": counts["test"],
        "test_csv_sha256": files_sha256["test.csv"],
        "test_sample_ids_sha256": hashlib.sha256(test_ids_payload.encode("utf-8")).hexdigest(),
        "test_sample_ids": test_ids,
        "policy": policy,
    }
    lock_path = outdir / "test_lock.json"
    lock_path.write_text(json.dumps(test_lock, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {
        "dataset_version": outdir.name,
        "source_name": args.source_name,
        "source_url": args.source_url,
        "license_or_terms": args.license,
        "input_file_sha256": sha256(src),
        "created_at_utc": created_at,
        "seed": args.seed,
        "split_ratio_target": {"train": 0.70, "val": 0.15, "test": 0.15},
        "rows_after_cleaning": len(clean),
        "rows_before_deduplication": len(clean) + duplicate_count,
        "empty_rows_removed": empty_count,
        "duplicate_rows_removed": duplicate_count,
        "class_counts_by_split": counts,
        "split_rows": {k: len(v) for k, v in split.items()},
        "locked_test_policy": policy,
        "cleaning_policy": "trim outer whitespace; remove empty and exact normalized duplicates; preserve URLs, digits, punctuation, emoji, and internal text.",
        "files_sha256": files_sha256,
        "test_lock_file": "test_lock.json",
        "test_lock_sha256": sha256(lock_path),
        "test_sample_ids_sha256": test_lock["test_sample_ids_sha256"]
    }
    (outdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("快照生成完成：{}".format(outdir))
    print("保留 {} 条；空行 {} 条；重复 {} 条".format(len(clean), empty_count, duplicate_count))
    print("切分：{}".format(manifest["split_rows"]))
    print("类别计数：{}".format(counts))
    print("请检查 manifest.json 和 test_lock.json 后将 test.csv 锁定为只评估数据。")


if __name__ == "__main__":
    main()
