"""Small local HTTP service for the SMS feedback loop. Run: python -m app.service"""
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
STATE = Path(os.environ.get("SMS_LOOP_STATE", ROOT / "feedback"))
MODELS = Path(os.environ.get("SMS_LOOP_MODELS", ROOT / "models"))
LOCK = threading.RLock()
EXPORT_FIELDS = ["text", "predicted_label", "spam_probability", "model_version", "feedback_type", "corrected_label", "submitted_at", "last_submitted_at", "dedup_hash", "status", "report_count", "priority", "label_conflict"]


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def normalize(text):
    # Identical to src/data/prepare_sms.py:normalize_for_id.
    return re.sub(r"\s+", " ", text).strip().casefold()


def digest(text):
    return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()


def db():
    STATE.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(STATE / "feedback.sqlite3")
    connection.row_factory = sqlite3.Row
    connection.execute("""CREATE TABLE IF NOT EXISTS feedback (
        dedup_hash TEXT PRIMARY KEY, text TEXT NOT NULL, predicted_label INTEGER NOT NULL,
        spam_probability REAL NOT NULL, model_version TEXT NOT NULL,
        feedback_type TEXT NOT NULL, corrected_label INTEGER,
        submitted_at TEXT NOT NULL, last_submitted_at TEXT NOT NULL,
        status TEXT NOT NULL, report_count INTEGER NOT NULL, priority INTEGER NOT NULL)""")
    connection.execute("""CREATE TABLE IF NOT EXISTS feedback_events (
        event_id INTEGER PRIMARY KEY AUTOINCREMENT, dedup_hash TEXT NOT NULL,
        feedback_type TEXT NOT NULL, corrected_label INTEGER,
        predicted_label INTEGER NOT NULL, spam_probability REAL NOT NULL,
        model_version TEXT NOT NULL, submitted_at TEXT NOT NULL)""")
    return connection


def registry():
    STATE.mkdir(parents=True, exist_ok=True)
    path = STATE / "models.json"
    if not path.exists():
        path.write_text(json.dumps({"active": "demo-v1", "models": {"demo-v1": {"kind": "demo", "approved": False}}}, ensure_ascii=False, indent=2), encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))


def save_registry(record):
    path = STATE / "models.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def model_predict(text):
    with LOCK:
        record = registry()
        version = record["active"]
        meta = record["models"][version]
    if meta["kind"] == "demo":
        terms = ("中奖", "返现", "贷款", "点击链接", "免费领取", "优惠券")
        probability = 0.8 if any(word in text for word in terms) else 0.2
    elif meta["kind"] == "joblib":
        import joblib  # optional, required only for a trained model
        model_path = (MODELS / meta["file"]).resolve()
        if not within_models(model_path):
            raise ValueError("模型路径必须在 models/ 内")
        if hashlib.sha256(model_path.read_bytes()).hexdigest() != meta["sha256"]:
            raise ValueError("模型文件哈希不匹配")
        model = joblib.load(model_path)  # only trusted team artifacts
        classes = list(model.classes_)
        probability = float(model.predict_proba([text])[0][classes.index(1)])
    else:
        raise ValueError("未知模型类型")
    return {"label": int(probability >= 0.5), "spam_probability": probability, "model_version": version, "demo": meta["kind"] == "demo"}


def submit(payload):
    text = payload.get("text")
    if not isinstance(text, str) or not normalize(text) or len(text) > 2000:
        raise ValueError("短信文本须为 1 到 2000 字")
    feedback_type = payload.get("feedback_type")
    if feedback_type not in ("correct", "missed_spam", "false_alarm", "other"):
        raise ValueError("反馈类型无效")
    corrected = payload.get("corrected_label")
    if corrected is not None and (type(corrected) is not int or corrected not in (0, 1)):
        raise ValueError("修正标签须为 0 或 1")
    prediction = model_predict(text)
    if feedback_type == "missed_spam" and (prediction["label"] != 0 or corrected != 1):
        raise ValueError("漏报垃圾须对应预测正常、修正为垃圾")
    if feedback_type == "false_alarm" and (prediction["label"] != 1 or corrected != 0):
        raise ValueError("误报正常须对应预测垃圾、修正为正常")
    if feedback_type == "other" and corrected is None:
        raise ValueError("其他错误请填写修正标签")
    if feedback_type == "correct" and corrected is not None and corrected != prediction["label"]:
        raise ValueError("正确反馈的修正标签与预测不一致")
    key = digest(text)
    priority = 3 if feedback_type == "missed_spam" else 2 if feedback_type != "correct" and abs(prediction["spam_probability"] - 0.5) >= 0.4 else 1
    now = utcnow()
    with LOCK, db() as connection:
        existing = connection.execute("SELECT report_count FROM feedback WHERE dedup_hash=?", (key,)).fetchone()
        connection.execute("INSERT INTO feedback_events (dedup_hash,feedback_type,corrected_label,predicted_label,spam_probability,model_version,submitted_at) VALUES (?,?,?,?,?,?,?)", (key, feedback_type, corrected, prediction["label"], prediction["spam_probability"], prediction["model_version"], now))
        if existing:
            connection.execute("UPDATE feedback SET report_count=report_count+1, last_submitted_at=? WHERE dedup_hash=?", (now, key))
            return {"dedup_hash": key, "report_count": existing["report_count"] + 1, "duplicate": True}
        connection.execute("INSERT INTO feedback VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (key, text.strip(), prediction["label"], prediction["spam_probability"], prediction["model_version"], feedback_type, corrected, now, now, "pending_review", 1, priority))
    return {"dedup_hash": key, "report_count": 1, "duplicate": False}


def pending_rows():
    locked = locked_test_ids()
    with db() as connection:
        rows = [dict(row) for row in connection.execute("""SELECT * FROM feedback AS f WHERE status='pending_review'
            AND EXISTS (SELECT 1 FROM feedback_events AS e WHERE e.dedup_hash=f.dedup_hash AND e.feedback_type!='correct')
            ORDER BY priority DESC, submitted_at ASC""") if row["dedup_hash"][:16] not in locked]
        for row in rows:
            if row["feedback_type"] == "correct":
                first_error = connection.execute("SELECT * FROM feedback_events WHERE dedup_hash=? AND feedback_type!='correct' ORDER BY event_id LIMIT 1", (row["dedup_hash"],)).fetchone()
                for field in ("feedback_type", "corrected_label", "predicted_label", "spam_probability", "model_version", "submitted_at"):
                    row[field] = first_error[field]
                row["priority"] = 3 if row["feedback_type"] == "missed_spam" else 2 if abs(row["spam_probability"] - 0.5) >= 0.4 else 1
            variants = connection.execute("SELECT DISTINCT feedback_type, corrected_label FROM feedback_events WHERE dedup_hash=?", (row["dedup_hash"],)).fetchall()
            row["label_conflict"] = int(len(variants) > 1)
        return sorted(rows, key=lambda row: (-row["priority"], row["submitted_at"]))


def pending_events(hashes):
    with db() as connection:
        return [dict(event) for key in hashes for event in connection.execute("SELECT * FROM feedback_events WHERE dedup_hash=? ORDER BY event_id", (key,))]


def within_models(path):
    try:
        return os.path.commonpath([str(MODELS.resolve()), str(path.resolve())]) == str(MODELS.resolve())
    except ValueError:
        return False


def locked_test_ids():
    path = ROOT / "data" / "snapshots" / "data_v001" / "test_lock.json"
    return set(json.loads(path.read_text(encoding="utf-8"))["test_sample_ids"])


def export_csv():
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=EXPORT_FIELDS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(pending_rows())
    return '\ufeff' + out.getvalue()


def switch_model(version, rollback=False):
    with LOCK:
        record = registry()
        if version not in record["models"]:
            raise ValueError("模型版本不存在")
        meta = record["models"][version]
        if not rollback and (not meta.get("approved") or not meta.get("test_evidence")):
            raise ValueError("该版本尚无锁定测试集验收记录")
        if rollback and version != "demo-v1" and (not meta.get("approved") or not meta.get("test_evidence")):
            raise ValueError("回滚目标尚无锁定测试集验收记录")
        if meta["kind"] == "joblib":
            path = (MODELS / meta["file"]).resolve()
            if not within_models(path) or hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
                raise ValueError("模型文件不存在或哈希不符")
        previous = record["active"]
        record["active"] = version
        record.setdefault("history", []).append({"from": previous, "to": version, "at": utcnow()})
        save_registry(record)
        return {"active": version, "previous": previous}


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, content_type="application/json; charset=utf-8"):
        body = content.encode("utf-8") if isinstance(content, str) else json.dumps(content, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = urlparse(self.path).path
        if route == "/":
            self.respond(200, (Path(__file__).parent / "index.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif route == "/api/models":
            self.respond(200, registry())
        elif route == "/api/feedback/pending":
            self.respond(200, pending_rows())
        elif route == "/api/feedback/export":
            self.respond(200, export_csv(), "text/csv; charset=utf-8")
        else:
            self.respond(404, {"error": "未找到"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 10000:
                raise ValueError("请求过大")
            payload = json.loads(self.rfile.read(length))
            route = urlparse(self.path).path
            if route == "/api/predict":
                value = payload.get("text")
                if not isinstance(value, str) or not normalize(value) or len(value) > 2000:
                    raise ValueError("短信文本须为 1 到 2000 字")
                result = model_predict(value)
            elif route == "/api/feedback":
                result = submit(payload)
            elif route == "/api/models/switch":
                result = switch_model(payload.get("version"))
            elif route == "/api/models/rollback":
                history = registry().get("history", [])
                if not history:
                    raise ValueError("没有可回滚版本")
                result = switch_model(history[-1]["from"], rollback=True)
            else:
                self.respond(404, {"error": "未找到"})
                return
            self.respond(200, result)
        except (ValueError, KeyError, IndexError) as exc:
            self.respond(400, {"error": str(exc)})
        except Exception as exc:
            self.respond(500, {"error": str(exc)})


if __name__ == "__main__":
    host = os.environ.get("SMS_LOOP_HOST", "127.0.0.1")
    port = int(os.environ.get("SMS_LOOP_PORT", "8000"))
    print(f"SMS loop: http://{host}:{port}")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
