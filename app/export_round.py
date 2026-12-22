"""Export a private review CSV and its audit manifest for a specified round."""
import argparse
import csv
import hashlib
import json
import subprocess
import uuid
from collections import Counter
from datetime import datetime, timezone

from . import service


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--round", required=True, choices=["demo", "R1", "R2", "R3"])
    args = parser.parse_args()
    rows = service.pending_rows()
    fields = ["feedback_id", "round", *service.EXPORT_FIELDS, "repeat_count", "source_channel", "service_version"]
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=service.ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = "unknown"
    output = service.STATE / f"pending_review_{args.round}.csv"
    events_output = service.STATE / f"feedback_events_{args.round}.csv"
    manifest_path = service.STATE / f"export_manifest_{args.round}.json"
    if output.exists() or events_output.exists() or manifest_path.exists():
        parser.error("该轮导出文件已存在；请先归档，不覆盖已有快照")
    service.STATE.mkdir(parents=True, exist_ok=True)
    batch_id = str(uuid.uuid4())
    exported_at = datetime.now(timezone.utc).isoformat()
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "feedback_id": row["dedup_hash"], "round": args.round,
                             "repeat_count": row["report_count"], "source_channel": "local_service",
                             "service_version": revision})
    events = service.pending_events([row["dedup_hash"] for row in rows])
    with events_output.open("w", encoding="utf-8-sig", newline="") as handle:
        event_fields = ["event_id", "dedup_hash", "feedback_type", "corrected_label", "predicted_label", "spam_probability", "model_version", "submitted_at"]
        writer = csv.DictWriter(handle, fieldnames=event_fields)
        writer.writeheader()
        writer.writerows(events)
    model_versions = sorted({event["model_version"] for event in events})
    first_times = [event["submitted_at"] for event in events]
    last_times = [row["last_submitted_at"] for row in rows]
    manifest = {
        "batch_id": batch_id,
        "round": args.round,
        "exported_at": exported_at,
        "time_window_start": min(first_times) if first_times else None,
        "time_window_end": max(last_times) if last_times else None,
        "row_count": len(rows),
        "csv_file": output.name,
        "csv_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "events_file": events_output.name,
        "events_row_count": len(events),
        "events_sha256": hashlib.sha256(events_output.read_bytes()).hexdigest(),
        "label_conflict_rows": sum(row["label_conflict"] for row in rows),
        "commit": revision,
        "service_commit": revision,
        "service_version": revision,
        "model_version": model_versions[0] if len(model_versions) == 1 else model_versions,
        "active_model_versions": [service.registry()["active"]],
        "model_versions": model_versions,
        "model_dataset_versions": {v: service.registry()["models"].get(v, {}).get("dataset_version", "unknown") for v in model_versions},
        "dedup_rule": "SHA256(UTF-8(re.sub(r'\\s+', ' ', text).strip().casefold()))",
        "filter": "status=pending_review; feedback_type!=correct; exclude data_v001/test_lock.json sample_ids",
        "locked_test_samples_in_export": False,
        "derived_from_locked_test": False,
        "source": "local service feedback; records with demo-v1 are demonstration candidates only",
        "notes": "Pending candidates only; same dedup_hash may appear in exports for another round. Review text and event details before labeling. Demo-v1 is not a trained model.",
        "feedback_type_counts": dict(Counter(row["feedback_type"] for row in rows)),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{output} ({len(rows)} rows)\n{events_output} ({len(events)} events)\n{manifest_path}")


if __name__ == "__main__":
    main()
