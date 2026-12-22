#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清洗短信二分类 CSV/TSV/JSONL，并生成可复现的数据集快照（仅用 Python 标准库）。"""
import argparse
import csv
import hashlib
import json
import random
import re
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


def write_json(path, data):
    """写入 UTF-8 JSON，固定 LF 换行，保证文件 SHA256 不随 Windows/Linux 检出而变化。"""
    path.write_bytes(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))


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


def iter_source_rows(src, text_col, label_col):
    """逐行产生 (行号, 原始文本值, 原始标签值)，支持 CSV/TSV 与 JSON Lines。"""
    if src.suffix.lower() in {".jsonl", ".ndjson"}:
        columns = None
        with src.open("r", encoding="utf-8-sig") as f:
            for line_no, line in enumerate(f, start=1):
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                except json.JSONDecodeError as e:
                    raise SystemExit("第 {} 行 JSON 解析失败：{}".format(line_no, e))
                if not isinstance(raw, dict):
                    raise SystemExit("第 {} 行不是 JSON 对象。".format(line_no))
                if columns is None:
                    columns = detect_columns(list(raw.keys()), text_col, label_col)
                yield line_no, raw.get(columns[0]), raw.get(columns[1])
        return

    with src.open("r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        if not reader.fieldnames:
            raise SystemExit("文件没有表头；请添加表头后重试。")
        text_col, label_col = detect_columns(reader.fieldnames, text_col, label_col)
        for line_no, raw in enumerate(reader, start=2):
            yield line_no, raw.get(text_col), raw.get(label_col)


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
    ap.add_argument("--input", required=True, help="源 CSV/TSV/JSONL 路径；JSONL 每行一个对象")
    ap.add_argument("--output", required=True, help="新数据版本目录，例如 data/snapshots/data_v001")
    ap.add_argument("--dataset-version", help="版本号；默认取输出目录名，复现到本地目录时可指定为 data_v001")
    ap.add_argument("--source-name", required=True)
    ap.add_argument("--source-url", required=True)
    ap.add_argument("--license", required=True, help="数据页面说明的许可/使用条款；不确定时注明待核实")
    ap.add_argument("--text-col")
    ap.add_argument("--label-col")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument(
        "--label-conflict", choices=("error", "drop"), default="error",
        help="同一规范化文本出现不同标签时：error 中止（默认），drop 丢弃该文本的全部行并在清单中记录",
    )
    args = ap.parse_args()

    src, outdir = Path(args.input), Path(args.output)
    dataset_version = args.dataset_version or outdir.name
    if not src.is_file():
        ap.error("输入文件不存在：{}".format(src))
    if outdir.exists() and any(outdir.iterdir()):
        ap.error("输出目录已存在且非空；为保护历史快照，请换一个新版本目录：{}".format(outdir))

    groups = {}
    empty_count = 0
    nonempty_rows = 0
    for line_no, raw_text, raw_label in iter_source_rows(src, args.text_col, args.label_col):
        text = ("" if raw_text is None else str(raw_text)).strip()
        if not text:
            empty_count += 1
            continue
        nonempty_rows += 1
        try:
            label = parse_label("" if raw_label is None else str(raw_label))
        except ValueError as e:
            raise SystemExit("第 {} 行：{}".format(line_no, e))
        key = normalize_for_id(text)
        item = groups.get(key)
        if item is None:
            groups[key] = {"text": text, "label": label, "labels": {label}, "rows": 1}
        else:
            item["rows"] += 1
            if label != item["label"]:
                item["labels"].add(label)
                if args.label_conflict == "error":
                    raise SystemExit(
                        "第 {} 行与前面完全重复的短信标签冲突（同一文本出现不同标签）；"
                        "请人工核验，或使用 --label-conflict drop 明确丢弃该文本的全部行。".format(line_no)
                    )

    conflict_keys = [key for key, item in groups.items() if len(item["labels"]) > 1]
    conflict_rows_removed = sum(groups[key]["rows"] for key in conflict_keys)
    for key in conflict_keys:
        del groups[key]
    duplicate_rows_removed = sum(item["rows"] - 1 for item in groups.values())

    clean = []
    for key, item in groups.items():
        sample_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
        clean.append({"sample_id": sample_id, "text": item["text"], "label": item["label"],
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
        "dataset_version": dataset_version,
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
    write_json(lock_path, test_lock)
    manifest = {
        "dataset_version": dataset_version,
        "source_name": args.source_name,
        "source_url": args.source_url,
        "license_or_terms": args.license,
        "input_file_sha256": sha256(src),
        "created_at_utc": created_at,
        "seed": args.seed,
        "split_ratio_target": {"train": 0.70, "val": 0.15, "test": 0.15},
        "rows_after_cleaning": len(clean),
        "rows_before_deduplication": nonempty_rows,
        "empty_rows_removed": empty_count,
        "duplicate_rows_removed": duplicate_rows_removed,
        "label_conflict_policy": args.label_conflict,
        "label_conflict_groups_removed": len(conflict_keys),
        "label_conflict_rows_removed": conflict_rows_removed,
        "class_counts_by_split": counts,
        "split_rows": {k: len(v) for k, v in split.items()},
        "locked_test_policy": policy,
        "cleaning_policy": "trim outer whitespace; remove empty and exact normalized duplicates; preserve URLs, digits, punctuation, emoji, and internal text.",
        "files_sha256": files_sha256,
        "test_lock_file": "test_lock.json",
        "test_lock_sha256": sha256(lock_path),
        "test_sample_ids_sha256": test_lock["test_sample_ids_sha256"]
    }
    write_json(outdir / "manifest.json", manifest)
    print("快照生成完成：{}".format(outdir))
    print("版本：{}；保留 {} 条；空文本 {} 条；重复 {} 条；标签冲突组 {} 个（共 {} 行）".format(
        dataset_version, len(clean), empty_count, duplicate_rows_removed,
        len(conflict_keys), conflict_rows_removed))
    print("切分：{}".format(manifest["split_rows"]))
    print("类别计数：{}".format(counts))
    print("请检查 manifest.json 和 test_lock.json 后将 test.csv 锁定为只评估数据。")


if __name__ == "__main__":
    main()
