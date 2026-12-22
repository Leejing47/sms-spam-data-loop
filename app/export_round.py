"""Export a private review CSV and its audit manifest for a specified round."""
import argparse
import csv
import hashlib
import json
import subprocess
from collections import Counter
from datetime import datetime, timezone

from . import service


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--round", required=True, choices=["R1", "R2", "R3"])
    args = parser.parse_args()
    rows = service.pending_rows()
    fields = ["feedback_id", "round", *service.EXPORT_FIELDS, "repeat_count", "source_channel", "service_version"]
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=service.ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = "unknown"
    output = service.STATE / f"pending_review_{args.round}.csv"
    manifest_path = service.STATE / f"export_manifest_{args.round}.json"
    if output.exists() or manifest_path.exists():
        parser.error("该轮导出文件已存在；请先归档，不覆盖已有快照")
    service.STATE.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "feedback_id": row["dedup_hash"], "round": args.round,
                             "repeat_count": row["report_count"], "source_channel": "local_service",
                             "service_version": revision})
    model_versions = sorted({row["model_version"] for row in rows})
    manifest = {
        "round": args.round,
        "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "row_count": len(rows),
        "csv_file": output.name,
        "csv_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "service_version": revision,
        "model_versions": model_versions,
        "model_dataset_versions": {v: service.registry()["models"].get(v, {}).get("dataset_version", "unknown") for v in model_versions},
        "dedup_rule": "SHA256(UTF-8(re.sub(r'\\s+', ' ', text).strip().casefold()))",
        "filter": "status=pending_review; feedback_type!=correct; exclude data_v001/test_lock.json sample_ids",
        "locked_test_samples_in_export": False,
        "source": "local service feedback; demo-v1 records are synthetic demonstration only",
        "feedback_type_counts": dict(Counter(row["feedback_type"] for row in rows)),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{output} ({len(rows)} rows)\n{manifest_path}")


if __name__ == "__main__":
    main()
