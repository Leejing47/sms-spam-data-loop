# 成员一 × 成员三：反馈 CSV 复核流程（已确认）

> 确认日期：2026-12-22  
> 检查对象：成员三的 `work/loop` 分支，最新核对 commit `19a82ea`（包含 `3caccdb` 的修复；更早核对 `db459cc`）  
> 关联文档：`data/schema.md`、`data/snapshots/data_v001/test_lock.json`、`docs/handoff_member1.md`

## 1. 已确认的流程

1. 成员三在服务中收集反馈，使用 `python -m app.export_round --round R1`（后续 `R2`/`R3`；仅演示用 `demo`）导出待复核材料，**通过私聊/群文件发给成员一**；含短信原文的文件**不上传 GitHub**。服务不直接修改训练集，也不修改 `data_v001`。
2. 每次导出的本地材料包括：
   - 主 CSV：`pending_review_<round>.csv`（每条待复核候选一行，含冲突标记）；
   - 逐次反馈明细 CSV：`feedback_events_<round>.csv`（每次提交一行，含后续重复/冲突提交）；
   - 清单：`export_manifest_<round>.json`（批次号、时间窗口、行数、模型版本、commit、文件 SHA256 等）。
3. 成员一收到后按 `data/schema.md` 复核：
   - 从 `text` 重新计算 `sample_id`（`re.sub(r"\s+", " ", text).strip().casefold()` 的 UTF-8 SHA-256 前 16 位）；
   - 与 `data_v001` 的 train/val/test 做标准化文本去重；
   - 检查 `sample_id` 是否出现在 `data_v001/test_lock.json` 的 `test_sample_ids` 中；若出现，视为锁定测试集泄漏，**不能入库**；
   - 核对 `label_conflict`、`report_count` 与 `feedback_events` 明细；对有冲突的候选先人工判断标签，不能只取首条或多数票；
   - 核验 `corrected_label`：`missed_spam` 通常修正为 `1`，`false_alarm` 通常修正为 `0`，`other` 按人工填写的修正标签判断；不确定的样本拒绝或标记待补证；
   - 记录接受/拒绝/重复/冲突的决定、理由、核验人和时间；
   - 只有接受的样本才进入新数据版本 `data_vXXX` 的 **train/val**；`data_v001` 和锁定测试集保持不变；
   - 复核汇总（接受、拒绝、重复、冲突数量）回给成员三。
4. 反馈是候选样本，**不能直接写入训练集**。新版本必须单独生成 `manifest.json`、`test_lock.json`、标签分布图，并更新 `data/VERSION_LOG.md` 和 `data/manifest.csv`。

## 2. 当前导出包字段（`work/loop` commit `3caccdb`）

### 主 CSV `pending_review_<round>.csv`

```text
feedback_id,round,text,predicted_label,spam_probability,model_version,
feedback_type,corrected_label,submitted_at,last_submitted_at,dedup_hash,
status,report_count,priority,label_conflict,repeat_count,source_channel,service_version
```

### 逐次反馈明细 `feedback_events_<round>.csv`

```text
event_id,dedup_hash,feedback_type,corrected_label,predicted_label,
spam_probability,model_version,submitted_at
```

- 每次提交反馈都记录一行明细，包括重复提交和标签冲突的后续提交。
- 主 CSV 的 `feedback_type`/`corrected_label` 取自首条错误反馈（若首条为 `correct`，会替换为首条非 `correct` 事件）；`report_count` 是累计提交次数；`label_conflict=1` 表示同一 `dedup_hash` 下出现了不同 `(feedback_type, corrected_label)` 组合。
- `feedback_id` 当前等于 `dedup_hash`（完整 64 位）；`repeat_count` 与 `report_count` 当前同值；`source_channel` 当前为 `local_service`；`service_version` 是导出时的 git HEAD（在无 `.git` 的临时目录会写成 `unknown`，正式导出请在仓库根目录执行）。
- `feedback_type`：`correct` 预测正确、`missed_spam` 漏报垃圾、`false_alarm` 误报正常、`other` 其他错误。成员一按这些英文枚举处理。
- 待复核导出只包含 `status='pending_review'` 且存在非 `correct` 事件的候选；纯 `correct` 反馈不进入导出。

### 清单 `export_manifest_<round>.json`

已验证包含：`batch_id`、`round`、`exported_at`、`time_window_start`/`time_window_end`、`row_count`、`csv_file`/`csv_sha256`、`events_file`/`events_sha256`/`events_row_count`、`label_conflict_rows`、`commit`/`service_commit`/`service_version`、`model_version`/`model_versions`/`active_model_versions`/`model_dataset_versions`、`feedback_type_counts`、`dedup_rule`、`filter`、`locked_test_samples_in_export`、`derived_from_locked_test`、`source`、`notes`。

- 同一轮再次运行导出会报错并拒绝覆盖已有文件；归档后再导出下一批次或下一轮。
- `locked_test_samples_in_export` 与 `derived_from_locked_test` 在正常导出中应为 `false`；成员一仍会用 `text` 重算 `sample_id` 后独立比对 `test_lock.json`。
- `model_dataset_versions` 对 `demo-v1` 会显示 `unknown`，因为演示规则没有训练数据版本；正式模型应在模型注册信息中提供 `dataset_version`。

## 3. 2026-12-22 最新核对结果（`19a82ea`，含 `3caccdb` 修复）

成员三在 `3caccdb` 中修改了 `app/service.py`，新增 `app/export_round.py`，更新了 `feedback/README.md`；随后在 `19a82ea` 修复了下方提到的优先级问题。成员一用合成短信在 Python 3.7.8 下重新运行了预测、反馈、重复计数和导出，核对结果如下：

| 核对项 | 结果 |
|---|---|
| `normalize` 与成员一 `normalize_for_id` 对齐 | **通过**：同为 `re.sub(r"\s+", " ", text).strip().casefold()`；`dedup_hash` 为完整 64 位，`dedup_hash[:16]` 与 `sample_id` 一致（成员一仍按 `text` 重算） |
| 每次提交都保存事件明细 | **通过**：`feedback_events` 表记录每次提交；同一文本的 3 次提交在主 CSV 中 `report_count=3`，明细 CSV 有 3 条对应事件 |
| 冲突标记 | **通过**：合成用例先报 `correct`，再报 `missed_spam`（修正 1），主 CSV 显示 `label_conflict=1`，明细 CSV 保留两次不同类型/标签 |
| 主 CSV 新字段 | **通过**：包含 `last_submitted_at`、`label_conflict`、`round`、`feedback_id` 等 |
| 批次清单 | **通过**：`batch_id`、时间窗口、行数、事件数、模型版本、文件 SHA256 均存在；主 CSV 与明细 CSV 的 SHA256 与清单一致；同一轮重复导出被拒绝 |
| 锁定测试集排除 | **通过**：用一条真实的 `data_v001/test.csv` 样本提交反馈后，导出主 CSV 不含它；正常合成样本仍正常导出 |
| Python 3.7.8 兼容 | **通过（demo + export_round）**：`is_relative_to` 已改成兼容写法；`joblib` 正式模型路径尚未实测，接入前需确认 `joblib`/`scikit-learn` 与运行服务的 Python 在同一环境 |

**小问题已在 `19a82ea` 修复并验证：** `3caccdb` 中若某文本第一次反馈是 `correct`、后来才被改报为错误，主 CSV 的 `priority` 原本保留首次 `correct` 的 1；`19a82ea` 在回填首条错误反馈后重新计算优先级，并按 `(-priority, submitted_at)` 排序。成员一用合成用例验证：先 `correct` 再 `missed_spam`（修正 1）得到 `priority=3`、`label_conflict=1`、`report_count=2`，通过。

**当前状态：** 成员三只做了合成数据验证，**目前没有真实待复核反馈批次**；等产生真实反馈后，按 `--round R1`（或实际轮次）导出并私聊发送。成员一这边接口核对已完成，没有遗留待修项；正式模型切换仍在等成员二提供模型文件、版本号、SHA256、`data_v001` 锁定测试集评估记录和是否达标结论。

## 4. 成员一收到批次后的复核步骤（SOP）

- [ ] 收件检查：`batch_id`、导出时间、`row_count` 与 CSV 行数一致；按清单核对主 CSV 与明细 CSV 的 SHA256；确认字段完整、`feedback_type` 属于约定枚举、`model_version` 非空；
- [ ] 对主 CSV 每条记录用 `text` 重算 `sample_id`；检查是否与 `test_lock.json` 的 `test_sample_ids` 重合；
- [ ] 计算标准化文本，与 train/val/test 已有样本比较：完全重复 -> 标 `duplicate`；已有标签不同 -> 标 `conflict`；测试集重合 -> 标 `test_leak`；
- [ ] 对 `label_conflict=1` 的行查看明细 CSV，人工判断最终标签；必要时再向成员三核对服务反馈；
- [ ] 核验 `corrected_label` 与反馈类型是否一致；不确定的标 `reject`/待补证；
- [ ] 写入本机复核日志（不要提交含短信原文的日志到 GitHub）；
- [ ] 把接受样本汇总为 `approved_new_samples.csv`（含人工核验标签），其余列入拒绝/重复/冲突清单；
- [ ] 用版本继承脚本生成新版本，只允许新样本进入 train/val，锁定测试集不变；
- [ ] 更新 `data/VERSION_LOG.md`、`data/manifest.csv`、新版本的 `manifest.json` / `test_lock.json` / 标签分布图；
- [ ] 把复核汇总回给成员三，把新版本清单和本地 CSV 位置通知成员二，并告知成员四更新报告数据。

本机复核日志建议字段（不提交公开仓库）：

```text
batch_id,feedback_id,dedup_hash,sample_id,event_count,feedback_type,corrected_label,
predicted_label,spam_probability,model_version,submitted_at,last_submitted_at,report_count,
priority,label_conflict,decision,reason,reviewer,reviewed_at,is_test_overlap,is_duplicate,notes
```

## 5. 成员二正式模型交付要求（供成员三和成员一核对）

- sklearn Pipeline 的 joblib 文件，支持 `predict_proba([text])`；`classes_` 含整数 `1`，标签约定 `0=正常`、`1=垃圾`；
- `model_version`、模型文件 SHA256；
- 用 `data_v001` 的 `test.csv`（`dataset_version=data_v001`）做锁定测试集最终评估的记录，以及**是否达到切换门槛**的结论；
- 训练使用 `data_v001` 的 train/val，不能使用 test 训练、调参或选样；评估记录需能追溯到 `data_v001` 的测试集哈希；
- 训练配置、代码 commit、模型哈希和实验结果账本按成员二/成员四约定保存。

## 6. 状态记录

- 2026-12-22 第一次核对：`work/loop` `db459cc`，预测/反馈/重复计数/导出可用；提出哈希规则、标签冲突、批次说明、Python 版本等问题。
- 2026-12-22 第二次核对：`work/loop` `3caccdb`，上述问题均已处理并通过合成用例 + 真实 test 样本排除检查；仅剩 `priority` 刷新这一小项建议和正式模型/真实反馈等待项。
- 2026-12-22 第三次核对：`work/loop` `19a82ea`，确认 `correct` 后改报错误时 `priority` 已刷新为 3 并按优先级排序；成员一接口核对完成，无遗留待修项。
- 待成员三：产生真实待复核反馈后再导出 `R1`/`R2`/`R3` 材料并私聊发送；当前无真实批次。
- 待成员二：正式模型、版本、SHA256、锁定测试集评估记录和是否达标结论。
