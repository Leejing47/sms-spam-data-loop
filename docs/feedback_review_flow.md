# 成员一 × 成员三：反馈 CSV 复核流程（已确认）

> 确认日期：2026-12-22  
> 检查对象：成员三的 `work/loop` 分支（commit `db459cc`）  
> 关联文档：`data/schema.md`、`data/snapshots/data_v001/test_lock.json`、`docs/handoff_member1.md`

## 1. 已确认的流程

1. 成员三在服务中收集反馈，导出**待复核 CSV**，通过私聊/群文件发给成员一；含短信原文的 CSV **不上传 GitHub**。服务不直接修改训练集，也不修改 `data_v001`。
2. 成员一收到后按 `data/schema.md` 复核：
   - 从 `text` 重新计算 `sample_id`（`re.sub(r"\s+", " ", text).strip().casefold()` 的 UTF-8 SHA-256 前 16 位）；
   - 与 `data_v001` 的 train/val/test 做标准化文本去重；
   - 检查 `sample_id` 是否出现在 `data_v001/test_lock.json` 的 `test_sample_ids` 中；若出现，视为锁定测试集泄漏，**不能入库**；
   - 核验 `corrected_label`：`missed_spam` 通常修正为 `1`，`false_alarm` 通常修正为 `0`，`other` 按人工填写的修正标签判断；不确定的样本拒绝或标记待补证；
   - 记录接受/拒绝/重复/冲突的决定、理由、核验人和时间；
   - 只有接受的样本才进入新数据版本 `data_vXXX` 的 **train/val**；`data_v001` 和锁定测试集保持不变；
   - 复核汇总（接受、拒绝、重复、冲突数量）回给成员三。
3. 反馈是候选样本，**不能直接写入训练集**。新版本必须单独生成 `manifest.json`、`test_lock.json`、标签分布图，并更新 `data/VERSION_LOG.md` 和 `data/manifest.csv`。

## 2. 当前接受的导出字段

成员三当前导出的字段（`work/loop` commit `db459cc`）：

```text
text,predicted_label,spam_probability,model_version,feedback_type,corrected_label,submitted_at,dedup_hash,status,report_count,priority
```

- `feedback_type`：`correct` 预测正确、`missed_spam` 漏报垃圾、`false_alarm` 误报正常、`other` 其他错误。成员一按这些英文枚举处理。
- 当前 `pending_rows()` 只导出 `status='pending_review'` 且 `feedback_type!='correct'` 的记录，按 `priority DESC, submitted_at ASC` 排序。`correct` 反馈不进入待复核导出，可以接受。
- `report_count` 是重复上报次数；`priority` 是成员三计算的服务优先级；成员一复核时会保留这些字段作为参考。
- 成员一复核日志中同时记录 `dedup_hash`（服务内唯一键）与 `sample_id`（数据主键），两者不是同一个值。

## 3. 需要成员三配合修正/补充的接口问题

### 3.1 `dedup_hash` 和 `sample_id` 的规则不同（需知悉）

- 成员三当前：`unicodedata.normalize("NFKC", text).strip()` 后取 UTF-8 SHA-256 十六进制**完整 64 位**。
- 成员一：`re.sub(r"\s+", " ", text).strip().casefold()` 后取 UTF-8 SHA-256 **前 16 位**，字段名 `sample_id`。
- 已用合成文本验证：同一文本的 `dedup_hash` 与 `sample_id` 不相等。
- 处理方式：**导出必须保留 `text`**；成员一用 `text` 按自己的规则重算 `sample_id`。不要把 `dedup_hash` 填入 `sample_id` 字段，也不要把两者互相比较来判断是否与测试集重合。建议后续统一 normalizer，或在导出中额外提供按成员一规则计算的 `sample_id`。

### 3.2 重复反馈的标签冲突目前看不到（建议修）

当前 `app/service.py` 的 `submit()` 在 `dedup_hash` 已存在时只做两件事：`report_count = report_count + 1`、更新 `last_submitted_at`；不会保存后续提交的 `feedback_type` 或 `corrected_label`。因此如果同一文本第二次提交了不同标签，导出 CSV 仍只显示第一条的类型/修正标签，成员一无法在复核时看到冲突。

需要成员三至少做到以下一种：

- 在记录中增加冲突信息（例如 `conflict_flag`、`conflict_labels`、`conflict_count`），并在导出中带上；
- 或者把每次重复反馈的标签明细另存到可导出的明细表/字段；
- 或者在重复且标签不一致时明确拒绝/标记为冲突状态，并更新 `feedback/README.md` 的说明，使实现与说明一致。

同时建议导出增加 `last_submitted_at`（数据库里已有，只是没导出），方便判断重复反馈时间。非冲突的重复上报继续增加 `report_count` 即可。

### 3.3 每次导出附一份批次说明

请成员三每次导出时附一份 JSON/Markdown 说明（可私聊发送，或放在不提交的本地目录）：

| 字段 | 含义 |
|---|---|
| `batch_id` | 批次号，例如 `feedback_R1_20261222_01` |
| `exported_at` | 导出时间（ISO 8601，带时区） |
| `time_window_start` / `time_window_end` | 反馈时间窗口 |
| `row_count` | CSV 数据行数（不含表头） |
| `active_model_version(s)` | 导出时服务使用的模型版本；包含 `demo-v1` 时需注明 |
| `service_commit` | 服务代码 commit，例如 `db459cc` |
| `csv_sha256` | 导出的 CSV 文件 SHA-256 |
| `round` | 对应轮次/批次（R1/R2/R3 或 demo） |
| `derived_from_locked_test` | 是否包含来自锁定测试集的数据，应为 `false` |
| `notes` | 筛选条件、已知问题等 |

`status` 目前一直是 `pending_review`，同一行会在多次导出中重复出现；成员一以 `batch_id` + `dedup_hash` 作为批次内唯一键并保留首次导出的记录，成员三也请在批次说明中注明是否为重复导出。

### 3.4 `demo-v1` 不能当作正式模型结果

- 当前服务默认 `demo-v1` 是关键词规则（概率只有 0.8/0.2 两档），只是演示规则，**不是正式训练模型**，也不是成员二的 R0 基线。
- `demo-v1` 阶段产生的反馈只能作为演示/待复核候选，不得当作真实模型实验结果、主动选样概率或报告指标。若其中包含真实用户短信，同样按真实短信保护，不提交公开仓库。
- 成员二提供正式模型后，服务应使用 `model_version` 为真实版本；此前由成员三按模型切换流程接入并验证切换/回滚。

### 3.5 Python 版本和运行环境（接入 joblib 前处理）

- `app/service.py` 使用了 `Path.is_relative_to`（当前代码第 73、141 行附近），该 API 需要 Python 3.9+。
- 本机 `python --version` 当前是 3.7.8；2026-12-22 我用 3.7.8 运行 `demo-v1` 路径正常，但接入 `joblib` 正式模型时执行到 `is_relative_to` 会报 `AttributeError`。
- 建议：升级到 Python 3.9+，或改成兼容 3.7 的 `try: relative_to(...) except ValueError` 判断；同时确认 `joblib` 和成员二训练 Pipeline 的 `scikit-learn` 版本在运行服务的同一个环境里。

## 4. 成员一收到批次后的复核步骤（SOP）

- [ ] 收件检查：`batch_id`、导出时间、`row_count` 与 CSV 行数一致；按批次说明核对 CSV 的 SHA256；确认字段完整、`feedback_type` 属于约定枚举、`model_version` 非空；
- [ ] 对每条记录用 `text` 重算 `sample_id`；检查是否与 `test_lock.json` 的 `test_sample_ids` 重合；
- [ ] 计算标准化文本，与 train/val/test 已有样本比较：完全重复 -> 标 `duplicate`；已有标签不同 -> 标 `conflict`；测试集重合 -> 标 `test_leak`；
- [ ] 核验 `corrected_label` 与反馈类型是否一致；必要时人工复核，仍然不确定的标 `reject`/待补证；
- [ ] 写入本机复核日志（不要提交含短信原文的日志到 GitHub）；
- [ ] 把接受样本汇总为 `approved_new_samples.csv`（含人工核验标签），其余列入拒绝/重复/冲突清单；
- [ ] 用下一版版本生成脚本生成新版本，只允许新样本进入 train/val，锁定测试集不变；
- [ ] 更新 `data/VERSION_LOG.md`、`data/manifest.csv`、新版本的 `manifest.json` / `test_lock.json` / 标签分布图；
- [ ] 把复核汇总回给成员三，把新版本清单和本地 CSV 位置通知成员二，并告知成员四更新报告数据。

本机复核日志建议字段（不提交公开仓库）：

```text
batch_id,dedup_hash,sample_id,feedback_type,corrected_label,predicted_label,
spam_probability,model_version,submitted_at,report_count,priority,
decision,reason,reviewer,reviewed_at,is_test_overlap,is_duplicate,label_conflict,notes
```

## 5. 成员二正式模型交付要求（供成员三和成员一核对）

成员三已将以下要求发给成员二；成员一在数据版本侧确认：

- sklearn Pipeline 的 joblib 文件，支持 `predict_proba([text])`；`classes_` 含整数 `1`，标签约定 `0=正常`、`1=垃圾`；
- `model_version`、模型文件 SHA256；
- 用 `data_v001` 的 `test.csv`（`dataset_version=data_v001`）做锁定测试集最终评估的记录，以及**是否达到切换门槛**的结论；
- 训练使用 `data_v001` 的 train/val，不能使用 test 训练、调参或选样；评估记录需能追溯到 `data_v001` 的测试集哈希；
- 训练配置、代码 commit、模型哈希和实验结果账本按成员二/成员四约定保存。

## 6. 状态记录

- 2026-12-22：成员三提交 `work/loop`（`db459cc`）；成员一检查代码并用合成输入运行了预测、反馈、重复计数、导出；确认上述复核流程。
- 待成员三处理：3.2 标签冲突记录、3.3 批次说明、3.5 Python 版本/环境；3.1 成员一已可在复核时用 `text` 重算 `sample_id`。
- 待成员二：正式模型、版本、SHA256、锁定测试集评估记录和是否达标结论。
