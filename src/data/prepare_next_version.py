#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在已有数据版本上追加人工核验的新样本并继承锁定测试集，生成下一版快照（仅标准库）。"""
import argparse
import csv
import hashlib
import json
import random
import shutil
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from prepare_sms import normalize_for_id, parse_label, sha256

FIELDS = ["sample_id", "text", "label", "source", "split"]


def read_split(path):
    """读取快照 CSV 并返回统一字段的字符串行。"""
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or set(reader.fieldnames) != set(FIELDS):
            raise SystemExit("{} 表头不符合约定：{}".format(path, reader.fieldnames))
        rows = []
        for line_no, raw in enumerate(reader, start=2):
            if any(raw.get(field) is None for field in FIELDS):
                raise SystemExit("{} 第 {} 行列数不正确".format(path, line_no))
            rows.append({field: raw[field] for field in FIELDS})
        return rows


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def read_new_samples(path, default_source):
    """读取人工核验的新样本 CSV；至少需要 text、label 列，source 可省略。"""
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames or []
        if "text" not in fields or "label" not in fields:
            raise SystemExit("新样本 CSV 必须包含 text 和 label 列，当前表头：{}".format(fields))
        rows = []
        for line_no, raw in enumerate(reader, start=2):
            text = (raw.get("text") or "").strip()
            if not text:
                raise SystemExit("新样本 CSV 第 {} 行文本为空".format(line_no))
            try:
                label = parse_label(str(raw.get("label") or ""))
            except ValueError as e:
                raise SystemExit("新样本 CSV 第 {} 行：{}".format(line_no, e))
            source = (raw.get("source") or "").strip() or default_source
            rows.append({"line_no": line_no, "text": text, "label": label,
                         "source": source, "key": normalize_for_id(text)})
        return rows


def split_new_rows(rows, val_ratio, seed):
    """只对新样本做标签分层的确定性 train/val 分配；不触碰 test。"""
    by_label = defaultdict(list)
    for row in rows:
        by_label[row["label"]].append(row)
    rng = random.Random(seed)
    out = {"train": [], "val": []}
    for label in sorted(by_label):
        group = by_label[label]
        rng.shuffle(group)
        n = len(group)
        n_val = int(n * val_ratio + 0.5) if n > 1 else 0
        n_val = min(n_val, n - 1) if n > 1 else 0
        for index, row in enumerate(group):
            out["val" if index < n_val else "train"].append(row)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-snapshot", required=True, help="已有快照目录，例如 data/snapshots/data_v001（需含本地 CSV）")
    ap.add_argument("--samples", required=True, help="人工核验的新样本 CSV，至少含 text、label 列；建议含 source")
    ap.add_argument("--output", required=True, help="新版本快照目录，例如 data/snapshots/data_v002_active")
    ap.add_argument("--dataset-version", help="新版本号；默认取输出目录名")
    ap.add_argument("--default-source", default="approved_new_samples", help="新样本没有 source 列/为空时使用")
    ap.add_argument("--new-val-ratio", type=float, default=0.2, help="新样本进入 val 的比例（按标签分层；默认 0.2；0 表示全部进入 train）")
    ap.add_argument("--seed", type=int, default=42, help="新样本 train/val 分配的随机种子")
    ap.add_argument("--label-conflict", choices=("error", "drop"), default="error",
                    help="新样本内部或与旧 train/val 标签冲突时：error 中止（默认），drop 跳过冲突的新样本并记录")
    ap.add_argument("--source-name", help="新版本 source_name；默认沿用基础版本")
    ap.add_argument("--source-url", help="新版本 source_url；默认沿用基础版本")
    ap.add_argument("--license", help="新版本许可说明；默认沿用基础版本")
    args = ap.parse_args()

    if not (0.0 <= args.new_val_ratio < 1.0):
        ap.error("--new-val-ratio 必须在 [0, 1) 之间")

    base = Path(args.base_snapshot)
    samples_path = Path(args.samples)
    outdir = Path(args.output)
    dataset_version = args.dataset_version or outdir.name

    for name in ("manifest.json", "test_lock.json", "train.csv", "val.csv", "test.csv"):
        if not (base / name).is_file():
            raise SystemExit("基础快照缺少本地文件：{}".format(base / name))
    if not samples_path.is_file():
        raise SystemExit("新样本文件不存在：{}".format(samples_path))
    if outdir.exists() and any(outdir.iterdir()):
        raise SystemExit("输出目录已存在且非空；为保护历史版本，请换一个新目录：{}".format(outdir))
    if outdir.resolve() == base.resolve():
        raise SystemExit("输出目录不能与基础快照目录相同。")

    base_manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    base_lock = json.loads((base / "test_lock.json").read_text(encoding="utf-8"))
    base_version = base_manifest["dataset_version"]
    if base_lock.get("dataset_version") != base_version:
        raise SystemExit("基础版本的 manifest.json 与 test_lock.json 的 dataset_version 不一致。")
    if dataset_version == base_version:
        raise SystemExit("新版本号不能与基础版本相同：{}".format(dataset_version))

    # 1) 校验基础快照的锁定测试集
    expected_test_sha = base_manifest["files_sha256"]["test.csv"]
    actual_test_sha = sha256(base / "test.csv")
    if actual_test_sha != expected_test_sha or actual_test_sha != base_lock.get("test_csv_sha256"):
        raise SystemExit("基础版本 test.csv 的 SHA256 与 manifest/test_lock 不一致；拒绝继续。")
    base_rows = {name: read_split(base / (name + ".csv")) for name in ("train", "val", "test")}
    base_test_ids = sorted(row["sample_id"] for row in base_rows["test"])
    if base_test_ids != base_lock.get("test_sample_ids"):
        raise SystemExit("基础版本 test.csv 的 sample_id 列表与 test_lock.json 不一致。")
    if len(base_rows["test"]) != base_lock.get("test_rows"):
        raise SystemExit("基础版本 test.csv 行数与 test_lock.json 不一致。")

    # 2) 给基础样本建立标准化键索引，确认旧快照内部无重复
    base_key_label = {}
    test_keys = set()
    for split_name in ("train", "val", "test"):
        for row in base_rows[split_name]:
            if row["split"] != split_name:
                raise SystemExit("基础版本 {} 中存在 split 字段不等于 {} 的行。".format(split_name + ".csv", split_name))
            key = normalize_for_id(row["text"])
            expected_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
            if row["sample_id"] != expected_id:
                raise SystemExit("基础版本 sample_id 与标准化文本不一致：{}".format(row["sample_id"]))
            if key in base_key_label:
                raise SystemExit("基础版本内部存在重复的标准化文本：{}".format(row["sample_id"]))
            base_key_label[key] = row["label"]
            if split_name == "test":
                test_keys.add(key)

    # 3) 读取并按标准化文本聚合新样本（同文本同标签去重，不同标签冲突）
    new_input = read_new_samples(samples_path, args.default_source)
    if not new_input:
        raise SystemExit("新样本 CSV 没有数据行。")
    groups = {}
    for row in new_input:
        group = groups.setdefault(row["key"], {"text": row["text"], "source": row["source"], "rows": [], "labels": set()})
        group["rows"].append(row)
        group["labels"].add(row["label"])

    duplicate_rows_skipped = 0
    conflict_groups_skipped = 0
    conflict_rows_skipped = 0
    accepted = []
    for key, group in groups.items():
        if len(group["labels"]) > 1:
            if args.label_conflict == "error":
                lines = ", ".join(str(r["line_no"]) for r in group["rows"])
                raise SystemExit("新样本内部同一标准化文本出现不同标签（行：{}）；请人工核验或使用 --label-conflict drop。".format(lines))
            conflict_groups_skipped += 1
            conflict_rows_skipped += len(group["rows"])
            continue
        label = next(iter(group["labels"]))
        if key in test_keys:
            raise SystemExit("新样本与锁定测试集重复（sample_id={}）；禁止进入任何训练/验证数据。".format(
                hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]))
        if key in base_key_label:
            old_label = base_key_label[key]
            if old_label == str(label):
                duplicate_rows_skipped += len(group["rows"])
                continue
            if args.label_conflict == "error":
                lines = ", ".join(str(r["line_no"]) for r in group["rows"])
                raise SystemExit("新样本与基础数据标签冲突（行：{}，sample_id={}）；请人工核验或使用 --label-conflict drop。".format(
                    lines, hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]))
            conflict_groups_skipped += 1
            conflict_rows_skipped += len(group["rows"])
            continue
        duplicate_rows_skipped += len(group["rows"]) - 1
        accepted.append({"text": group["text"], "label": label, "source": group["source"], "key": key})

    if not accepted:
        raise SystemExit("没有可加入的新样本（可能全部重复/冲突）；不生成新版本。")

    added_by_split = split_new_rows(accepted, args.new_val_ratio, args.seed)
    added_records = []
    added_split_rows = Counter()
    added_class_counts = Counter()
    added_by_source = Counter()
    for split_name in ("train", "val"):
        for item in added_by_split[split_name]:
            sample_id = hashlib.sha256(item["key"].encode("utf-8")).hexdigest()[:16]
            added_records.append({"sample_id": sample_id, "text": item["text"], "label": str(item["label"]),
                                  "source": item["source"], "split": split_name})
            added_split_rows[split_name] += 1
            added_class_counts[str(item["label"])] += 1
            added_by_source[item["source"]] += 1

    # 4) 生成新版本文件；test.csv 逐字节复制基础版本
    new_rows = {
        "train": base_rows["train"] + [r for r in added_records if r["split"] == "train"],
        "val": base_rows["val"] + [r for r in added_records if r["split"] == "val"],
        "test": base_rows["test"],
    }
    outdir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(base / "test.csv", outdir / "test.csv")
    if sha256(outdir / "test.csv") != actual_test_sha:
        raise SystemExit("复制后的 test.csv 哈希与基础版本不一致；终止生成。")
    write_csv(outdir / "train.csv", new_rows["train"])
    write_csv(outdir / "val.csv", new_rows["val"])
    write_csv(outdir / "sample_manifest.csv", new_rows["train"] + new_rows["val"] + new_rows["test"])

    counts = {name: dict(Counter(str(r["label"]) for r in rows)) for name, rows in new_rows.items()}
    split_rows = {name: len(rows) for name, rows in new_rows.items()}
    created_at = datetime.now(timezone.utc).isoformat()
    files_sha256 = {name + ".csv": sha256(outdir / (name + ".csv")) for name in ("train", "val", "test")}
    policy = base_manifest.get("locked_test_policy") or base_lock.get(
        "policy", "test.csv is reserved for final evaluation only; do not train, tune, or select candidates with it.")
    test_ids = sorted(base_test_ids)
    test_ids_payload = "\n".join(test_ids) + ("\n" if test_ids else "")
    test_ids_sha = hashlib.sha256(test_ids_payload.encode("utf-8")).hexdigest()
    if test_ids_sha != base_manifest.get("test_sample_ids_sha256") or files_sha256["test.csv"] != base_lock.get("test_csv_sha256"):
        raise SystemExit("继承后的测试集哈希与基础版本不一致；终止生成。")

    test_lock = {
        "dataset_version": dataset_version,
        "inherited_from": base_version,
        "originally_locked_at_utc": base_lock.get("locked_at_utc"),
        "locked_at_utc": created_at,
        "test_split_file": "test.csv",
        "test_rows": split_rows["test"],
        "test_class_counts": counts["test"],
        "test_csv_sha256": files_sha256["test.csv"],
        "test_sample_ids_sha256": test_ids_sha,
        "test_sample_ids": test_ids,
        "policy": policy,
    }
    lock_path = outdir / "test_lock.json"
    lock_path.write_text(json.dumps(test_lock, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = {
        "dataset_version": dataset_version,
        "base_dataset_version": base_version,
        "source_name": args.source_name or base_manifest.get("source_name"),
        "source_url": args.source_url or base_manifest.get("source_url"),
        "license_or_terms": args.license or base_manifest.get("license_or_terms"),
        "base_input_file_sha256": base_manifest.get("input_file_sha256"),
        "created_at_utc": created_at,
        "seed": base_manifest.get("seed", 42),
        "split_ratio_target": base_manifest.get("split_ratio_target"),
        "new_sample_split": {
            "seed": args.seed,
            "val_ratio_target": args.new_val_ratio,
            "method": "label-stratified shuffle of accepted new samples; base train/val kept; new samples only enter train/val",
        },
        "rows_after_cleaning": sum(split_rows.values()),
        "class_counts_by_split": counts,
        "split_rows": split_rows,
        "locked_test_policy": policy,
        "cleaning_policy": base_manifest.get("cleaning_policy"),
        "files_sha256": files_sha256,
        "test_lock_file": "test_lock.json",
        "test_lock_sha256": sha256(lock_path),
        "test_sample_ids_sha256": test_ids_sha,
        "base_manifest_sha256": sha256(base / "manifest.json"),
        "base_test_lock_sha256": sha256(base / "test_lock.json"),
        "base_split_rows": {name: len(rows) for name, rows in base_rows.items()},
        "base_class_counts_by_split": base_manifest.get("class_counts_by_split"),
        "test_set_changed": False,
        "inherited_test_lock_from": base_version,
        "approved_samples_file": samples_path.name,
        "approved_samples_sha256": sha256(samples_path),
        "new_input_rows": len(new_input),
        "added_samples": len(added_records),
        "added_split_rows": dict(added_split_rows),
        "added_class_counts": dict(added_class_counts),
        "added_by_source": dict(sorted(added_by_source.items())),
        "new_duplicate_rows_skipped": duplicate_rows_skipped,
        "new_label_conflict_policy": args.label_conflict,
        "new_label_conflict_groups_skipped": conflict_groups_skipped,
        "new_label_conflict_rows_skipped": conflict_rows_skipped,
    }
    (outdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print("新版本快照生成完成：{}".format(outdir))
    print("版本：{}（基础版本 {}）".format(dataset_version, base_version))
    print("新增样本：{} / 输入 {}（同一标签重复跳过 {}，标签冲突跳过 {} 组 / {} 行）".format(
        len(added_records), len(new_input), duplicate_rows_skipped, conflict_groups_skipped, conflict_rows_skipped))
    print("新增来源：{}".format(dict(sorted(added_by_source.items()))))
    print("切分：{}".format(split_rows))
    print("类别计数：{}".format(counts))
    print("test.csv 未变：SHA256 {}；继承自 {}".format(files_sha256["test.csv"], base_version))
    print("请检查 manifest.json 和 test_lock.json，并更新 data/VERSION_LOG.md 和 data/manifest.csv。")


if __name__ == "__main__":
    main()
