# 成员 3：本地反馈与模型文件

在仓库根目录运行 `python -m app.service`，访问 http://127.0.0.1:8000 。默认仅监听本机，使用 Python 标准库即可演示预测、反馈、队列和 CSV 导出。`demo-v1` 是关键词演示规则，不能作为真实模型或实验结果。

接口：`POST /api/predict` 输入 `{"text":"..."}`；`POST /api/feedback` 输入 `text,feedback_type,corrected_label`。反馈类型为 `correct`、`missed_spam`、`false_alarm`、`other`。`GET /api/feedback/pending` 查看队列；`GET /api/feedback/export` 导出待复核 CSV。服务会重新预测，拒绝矛盾的反馈类型。相同规范化文本 SHA256 只保留首条，之后增加 `report_count`；若多次反馈标签互相冲突，请成员一在复核时判断，不能直接训练。

本地 `feedback.sqlite3` 和 `models.json` 被忽略，不应提交短信原文。将导出的 CSV 私下交成员一核验，确认后由成员一建立新数据版本。

给成员一交接时，在仓库根目录运行 `python -m app.export_round --round R1`（后续轮次改为 R2/R3）。程序会在本地 `feedback/` 生成 `pending_review_R1.csv`、`feedback_events_R1.csv` 和 `export_manifest_R1.json`。清单记录 batch_id、导出时间、行数、模型版本、commit、文件 SHA256。主表保留首条反馈及 `last_submitted_at`，`label_conflict=1` 表示后续反馈有不同类型或修正标签；明细表记录每一次提交，供成员一人工判断。导出按 `data_v001/test_lock.json` 排除锁定测试集 ID。同一轮不会覆盖已有导出。两个 CSV 都可能含短信原文，只私聊交成员一，不提交 GitHub；演示规则产生的反馈仅用于流程展示，不应冒充真实用户反馈。当前哈希实现已与成员一脚本中的规范化规则对齐，但成员一仍应以 text 重算 sample_id，不能直接相信 dedup_hash。

模型接入：按新分工，由成员一训练并私下提供可信的 sklearn Pipeline `joblib` 文件，支持 `predict_proba([text])` 且 `classes_` 含整数 1；将文件放到仓库根目录 `models/`。在本地 `feedback/models.json` 的 `models` 加入版本，例如：

```json
"model_v001": {"kind":"joblib", "file":"model_v001.joblib", "sha256":"模型文件SHA256", "dataset_version":"data_v001", "approved":true, "test_evidence":"work/member1:results/model_v001/manifest.json"}
```

`approved` 和 `test_evidence` 必须来自成员一实际完成的锁定测试集评估及达标结论，不能自行填写假记录。`POST /api/models/switch` 输入 `{"version":"model_v001"}`；`POST /api/models/rollback` 输入 `{}`。切换会核对模型文件 SHA256。模型文件不提交 Git。

成员一已交付 `model_v001`：`work/member1` 提交 `564a175` 的 `results/model_v001/manifest.json` 和 `acceptance.json`（`decision=pass`）。模型文件 SHA256 为 `60ee3954d6371ec74aea5f5790557ed2fa13e74ca4fe77bad7b9d36f7dd15141`。成员三已用合成短信验证加载、预测、切换、回滚与 API，实测值及计时口径见 [接入验证记录](../app/MODEL_V001_INTEGRATION.md)。成员四负责独立复核指标并更新报告。

仅做演示时使用 `python -m app.export_round --round demo`；按目前“只看最终模型效果”的阶段安排，R1/R2/R3 对照实验暂不开展。将来若开展反馈轮次且产生真实待复核反馈，再使用对应 `--round` 导出。导出清单另含反馈时间窗口、当前模型版本和服务 commit。同一条待复核反馈可能出现在不同轮次的导出中，成员一应按批次号与 `dedup_hash` 核对。

模型路径检查兼容 Python 3.7；正式模型接入在本机 Python 3.10.11 隔离环境验证。训练环境是 Python 3.10.22，scikit-learn、joblib、numpy、scipy、threadpoolctl 的版本均已对齐。启动服务时须使用同一隔离环境的 Python；本机命令为 `& 'feedback\.venv\Scripts\python.exe' -m app.service`。本机普通 `python` 命令当前指向不可用的 WindowsApps 别名。

在其他电脑复现时，先私下获取模型文件，核对 manifest 和文件哈希，再在**运行服务的同一个 Python 环境**安装 manifest 指定版本的依赖。运行 `python -m app.model_smoke --manifest <成员一的manifest路径> --model models/model_v001.joblib`，脚本会核对版本、SHA256、`classes_`、合成短信预测，并报告预热后单条 `predict_proba` 的时延。脚本不读取真实短信。确认成员一的验收结论后，才在本地 `models.json` 登记并切换。
