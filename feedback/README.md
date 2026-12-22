# 成员 3：本地反馈与模型文件

在仓库根目录运行 `python -m app.service`，访问 http://127.0.0.1:8000 。默认仅监听本机，使用 Python 标准库即可演示预测、反馈、队列和 CSV 导出。`demo-v1` 是关键词演示规则，不能作为真实模型或实验结果。

接口：`POST /api/predict` 输入 `{"text":"..."}`；`POST /api/feedback` 输入 `text,feedback_type,corrected_label`。反馈类型为 `correct`、`missed_spam`、`false_alarm`、`other`。`GET /api/feedback/pending` 查看队列；`GET /api/feedback/export` 导出待复核 CSV。服务会重新预测，拒绝矛盾的反馈类型。相同规范化文本 SHA256 只保留首条，之后增加 `report_count`；若多次反馈标签互相冲突，请成员一在复核时判断，不能直接训练。

本地 `feedback.sqlite3` 和 `models.json` 被忽略，不应提交短信原文。将导出的 CSV 私下交成员一核验，确认后由成员一建立新数据版本。

给成员一交接时，在仓库根目录运行 `python -m app.export_round --round R1`（后续轮次改为 R2/R3）。程序会在本地 `feedback/` 生成 `pending_review_R1.csv` 和 `export_manifest_R1.json`，写入行数、SHA256、导出时间、服务提交号、模型版本、去重规则，并按 `data_v001/test_lock.json` 排除锁定测试集 ID。同一轮不会覆盖已有导出。CSV 含短信原文，不提交 GitHub；演示规则产生的反馈仅用于流程展示，不应冒充真实用户反馈。成员一的 `sample_id` 与本服务的 `dedup_hash` 前 16 位使用相同规范化规则。

模型接入：成员二提供可信的 sklearn Pipeline `joblib` 文件，支持 `predict_proba([text])` 且 `classes_` 含整数 1；将文件放到仓库根目录 `models/`。在本地 `feedback/models.json` 的 `models` 加入版本，例如：

```json
"model_v001": {"kind":"joblib", "file":"model_v001.joblib", "sha256":"模型文件SHA256", "dataset_version":"data_v001", "approved":true, "test_evidence":"成员二锁定测试集评估记录路径或编号"}
```

`approved` 和 `test_evidence` 必须来自成员二确认的锁定测试集门槛验收，不能自行填写假记录。`POST /api/models/switch` 输入 `{"version":"model_v001"}`；`POST /api/models/rollback` 输入 `{}`。切换会核对模型文件 SHA256。模型文件本身不得提交，除非成员二确认其数据与许可允许公开。

当前依赖成员二提供模型、版本、SHA256、锁定测试集评估记录和达标结论；成员一需要复核导出 CSV。网页可先用合成短信演示流程。
