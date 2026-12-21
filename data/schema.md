# 短信数据字段与划分契约

## 样本表字段

| 字段 | 类型 | 规则 | 用途 |
|---|---|---|---|
| `sample_id` | 字符串 | 由清洗脚本按标准化文本计算 SHA-256 前 16 位 | 去重、追溯；不包含手机号等直接身份字段 |
| `text` | 字符串 | 原文去掉首尾空白；不得做会改变语义的替换 | 模型输入 |
| `label` | 整数 | `0` 正常，`1` 垃圾 | 监督标签 |
| `source` | 字符串 | 数据集/来源名称 | 来源构成审计 |
| `split` | 字符串 | `train`、`val` 或 `test` | 训练与评估隔离 |

## 划分规则

- 固定随机种子 `42`，按类别分层切分 70%/15%/15%。
- 标准化后完全相同的短信必须留在同一 split，避免重复样本泄漏。
- 测试集清单和哈希随数据版本冻结；测试集只用于最终报告指标。
- 主动选样/随机补样只从候选池选，不可从测试集选。
- 数据版本必须写入来源、许可、生成时间、样本总数、类别分布、切分数量、清洗/去重规则和文件哈希。

## 清洗原则

只去空文本、首尾空白和完全重复项。不要删除 URL、号码、数字、标点、大小写、表情或特殊字符；它们可能是垃圾短信的重要特征。若另做规范化实验，应保留原始列并把处理方法记录到配置中。

同一规范化文本出现不同标签时，脚本默认报错并中止（`--label-conflict error`）。人工无法判定时可用 `--label-conflict drop` 丢弃该文本的全部行，并在 `manifest.json` 中记录丢弃的组数和行数；不得在未记录的情况下静默修改标签。

## 数据版本清单字段（`manifest.json`）

每个 `data/snapshots/data_vNNN/` 目录内的 `manifest.json` 记录：

| 字段 | 含义 |
|---|---|
| `dataset_version` | 版本号，默认取快照目录名（如 `data_v001`）；可用 `--dataset-version` 指定，便于在本地新目录复现同一版本 |
| `source_name`、`source_url`、`license_or_terms` | 数据集名称、下载页、许可或使用条款 |
| `input_file_sha256` | 输入原始文件 SHA-256 |
| `created_at_utc` | 生成时间（UTC，ISO 8601） |
| `seed` | 切分随机种子（当前固定为 42） |
| `split_ratio_target` | 目标切分比例（70%/15%/15%） |
| `rows_after_cleaning` | 去除空文本、完全重复和标签冲突组后的样本数 |
| `rows_before_deduplication` | 去重前的非空行数（已排除空文本） |
| `empty_rows_removed`、`duplicate_rows_removed` | 空文本数；完全重复行数（标签冲突组已先整组移除，不计入此数） |
| `label_conflict_policy` | 标签冲突处理方式：`error` 或 `drop` |
| `label_conflict_groups_removed`、`label_conflict_rows_removed` | 被整组丢弃的标签冲突文本组数及其总行数 |
| `class_counts_by_split` | 各 split 中标签 `0`/`1` 的样本数 |
| `split_rows` | 各 split 的样本数 |
| `files_sha256` | `train.csv`、`val.csv`、`test.csv` 的文件 SHA-256 |
| `test_lock_file`、`test_lock_sha256` | 锁定记录文件名及其文件 SHA-256 |
| `test_sample_ids_sha256` | 测试集 `sample_id` 列表哈希（见下） |
| `cleaning_policy`、`locked_test_policy` | 清洗与锁定测试集策略说明 |

## 锁定测试集记录字段（`test_lock.json`）

| 字段 | 含义 |
|---|---|
| `dataset_version` | 对应的数据版本 |
| `locked_at_utc` | 锁定记录生成时间（UTC） |
| `test_split_file` | 测试集文件名，固定为 `test.csv` |
| `test_rows`、`test_class_counts` | 测试集样本数及各类别数量 |
| `test_csv_sha256` | `test.csv` 文件 SHA-256，与 `manifest.json` 中一致 |
| `test_sample_ids` | 测试集全部 `sample_id`，按字典序排序 |
| `test_sample_ids_sha256` | 将排序后的 `sample_id` 每行一个、UTF-8 编码、末尾加换行后计算 SHA-256 |
| `policy` | 锁定测试集的使用规则 |

测试集 ID 和哈希用于确认“测试集没有被替换或混入训练集”；若需新增样本，按 `README.md` 的版本规则新建 `data_v002`，不要改写 `data_v001` 的锁定记录。

