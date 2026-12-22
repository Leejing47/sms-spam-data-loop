# 数据版本记录

本文件是数据版本的索引和锁定测试集的人工可读记录。机器可读的完整信息以每个快照目录中的 `manifest.json` 和 `test_lock.json` 为准。

## 版本规则

- 每个版本使用独立目录 `data/snapshots/data_vNNN/`，生成后不覆写。
- 首个版本 `data_v001` 已在确认数据来源、许可和隐私风险后生成。
- 新增反馈或样本时新建 `data_v002`，保留旧版本及其锁定测试集；默认新样本只进入 train/val 候选，不得混入旧测试集。
- 若必须更换测试集，应另建全新测试集版本并写明原因，不能把旧测试集样本用于训练或调参。
- `test.csv` 只用于最终评估；`test_lock.json` 记录测试集 ID 与哈希，`manifest.json` 记录其哈希。
- 由于原始短信含个人信息，`data/raw/` 和快照中的文本 CSV 只在本地保存；GitHub 只提交清单、哈希、测试集 ID 列表和聚合统计图。

## 版本总表

| 版本 | 生成时间（UTC） | 数据来源 / 许可 | 清洗后样本（正常/垃圾） | train/val/test | test.csv SHA256 | test_lock SHA256 | 状态/变更说明 |
|---|---|---|---|---|---|---|---|
| `data_v001` | 2026-12-21T14:55:28.223121+00:00 | `intelli-zen/spam_detect:spam_message_lr`；Apache-2.0（Hugging Face 数据卡；上游未见 LICENSE） | 7,760（3,220 / 4,540） | 5,432 / 1,164 / 1,164 | `31ba750f1ce85e813a8fc79ff49a5c2959157de91ec30e8d882b6fb97293ee34` | `6855c51d1d4ad1faabf3a03444591399e240aa14ab1194abb6404aaf3a9d202a` | 首个版本；原始文件 SHA256 `ade19775…93ef863`；移除空文本 44、重复行 3,164、标签冲突组 1 个（5 行）；测试集已锁定 |

清洗过程明细见 `data/snapshots/data_v001/manifest.json`；来源与许可记录见 `data/source_record.md`；复现步骤见 `data/snapshots/data_v001/README.md`。

## 锁定测试集记录（`data_v001`）

| 字段 | 值 |
|---|---|
| 锁定版本 | `data_v001` |
| 锁定记录文件 | `data/snapshots/data_v001/test_lock.json` |
| 测试集文件 | `data/snapshots/data_v001/test.csv`（本机保存，Git 忽略） |
| 测试集样本数 | 1,164（正常 483 / 垃圾 681） |
| 测试集 `sample_id` 排序列表 SHA256 | `7fc36baa6c5823fbc3eec0ae3a9269afecf580cc79c90bfc29c6724a3bd26064` |
| `test.csv` SHA256 | `31ba750f1ce85e813a8fc79ff49a5c2959157de91ec30e8d882b6fb97293ee34` |
| `test_lock.json` SHA256 | `6855c51d1d4ad1faabf3a03444591399e240aa14ab1194abb6404aaf3a9d202a` |
| 锁定时间（UTC） | 2026-12-21T14:55:28.223121+00:00 |
| 规则 | 测试集不参与训练、调参、主动选样、随机补样或人工选样；仅用于最终报告评估 |
| 变更记录 | 初始锁定；2026-12-22 仅统一 JSON 换行（不改 `test.csv`、测试集 ID/哈希） |

> 复现时生成的 `locked_at_utc` 会不同，因此新生成的 `test_lock.json` 文件哈希会不同；应核对其中的 `test_csv_sha256`、`test_sample_ids_sha256` 和 `test_sample_ids` 列表，以及 `manifest.json` 中除时间字段外的各项统计与哈希。

## 元数据修正记录（2026-12-22）

- 快照 JSON 的换行统一为 LF，并在根目录 `.gitattributes` 固定 `data/snapshots/**/*.json text eol=lf`，避免 Windows `core.autocrlf` 把文件转成 CRLF 导致 `test_lock.json` 文件 SHA256 不一致。
- 修正前记录的 `test_lock.json` SHA256 `09c8e94c…` 是 Windows 工作区 CRLF 文件的哈希；Git 中 LF 内容（也就是跨平台可复现的标准内容）的实际 SHA256 为 `6855c51d…`（完整值见上表）。
- 本次仅改元数据换行和 `manifest.json` 的 `test_lock_sha256` 字段：`test_lock.json` 的内容、`test.csv`、测试集 `sample_id` 列表和 `test_sample_ids_sha256` 均未变化。后续 `prepare_sms.py` / `prepare_next_version.py` 生成 JSON 时也固定输出 LF。
