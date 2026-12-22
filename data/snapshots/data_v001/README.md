# data_v001 快照说明

首版数据版本：`data_v001`。数据来源为公开中文短信数据集 `intelli-zen/spam_detect` 的 `spam_message_lr` 子集，数据卡声明许可为 Apache-2.0。详细来源、许可和脱敏核查见 `data/source_record.md`。

## Git 中保存的内容

| 文件 | 内容 |
|---|---|
| `manifest.json` | 版本清单：来源、许可、清洗统计、切分数量、类别计数、CSV 哈希、锁定文件哈希 |
| `test_lock.json` | 锁定测试集的 `sample_id` 列表及其 SHA-256、`test.csv` 哈希、锁定时间与规则 |
| `label_distribution.png` | 总体类别分布与各 split 类别样本数（仅聚合统计） |
| `README.md` | 本说明 |

## 本机保存、但未提交到 GitHub 的文件

由于原始数据是真实短信文本，包含手机号、银行尾号、验证码等个人信息特征，按课程数据安全要求，以下文件只保存在本机：

- `data/raw/spam_message_lr.jsonl`（原始下载文件）
- `data/snapshots/data_v001/train.csv`（5,432 条）
- `data/snapshots/data_v001/val.csv`（1,164 条）
- `data/snapshots/data_v001/test.csv`（1,164 条，已锁定）
- `data/snapshots/data_v001/sample_manifest.csv`（全部 7,760 条）

这些文件已被 `data/.gitignore` 排除。成员二需要训练数据时，可以按下方步骤从公开来源重建；也可以私下向成员一索取本机文件，不要提交到公开仓库。

## 关键统计（与 `manifest.json` 一致）

| 项目 | 值 |
|---|---|
| 原始 JSONL 行数 | 10,973（正常 3,983 / 垃圾 6,990） |
| 空文本移除 | 44 |
| 非空行 | 10,929 |
| 完全重复行移除（去冲突组后） | 3,164 |
| 标签冲突组 | 1 个，共 5 行，按 `--label-conflict drop` 整组丢弃 |
| 清洗后样本 | 7,760（正常 3,220 / 垃圾 4,540） |
| train / val / test | 5,432 / 1,164 / 1,164 |
| 各 split 类别 (0/1) | train 2,254/3,178；val 483/681；test 483/681 |
| 切分种子 | 42（按标签分层，70%/15%/15%） |

> 数据卡自带的 `split` 字段是随机生成的，未用于本项目；本项目用脚本重新确定性切分，以便他人复现。

## 复现方法

1. 下载固定版本（revision `27bb1fd9ffe94caa0625426a22a1e863fa72ef23`）的原始文件到 `data/raw/spam_message_lr.jsonl`：

   https://huggingface.co/datasets/intelli-zen/spam_detect/resolve/27bb1fd9ffe94caa0625426a22a1e863fa72ef23/data/spam_message_lr.jsonl

2. 校验原始文件 SHA-256（应为 `ade197753c9d391530c019dc1ccf39add26fea13c9119fa13f9600d4d93ef863`）：

   ```powershell
   Get-FileHash data\raw\spam_message_lr.jsonl -Algorithm SHA256
   ```

3. 在仓库根目录运行（输出到本地新目录，避免覆盖已提交的元数据）：

   ```powershell
   python src/data/prepare_sms.py --input data/raw/spam_message_lr.jsonl --output data/local/data_v001 --dataset-version data_v001 --source-name "intelli-zen/spam_detect:spam_message_lr" --source-url "https://huggingface.co/datasets/intelli-zen/spam_detect" --license "Apache-2.0 (Hugging Face dataset card; revision 27bb1fd9ffe94caa0625426a22a1e863fa72ef23; upstream x-hacker/SpamMessagesLR has no LICENSE file found)" --seed 42 --label-conflict drop
   ```

4. 核对重建结果中的 `input_file_sha256`、`rows_after_cleaning`、`split_rows`、`class_counts_by_split`、`files_sha256`、`test_sample_ids_sha256` 与本目录 `manifest.json` 一致，测试集 `sample_id` 列表与本目录 `test_lock.json` 一致。

   说明：`created_at_utc`、`locked_at_utc` 是生成时间，`test_lock_sha256` 因此不会与首版记录相同；应核对的是内容哈希和各项统计。

## 期望哈希

| 文件/对象 | SHA-256 |
|---|---|
| 原始输入文件 | `ade197753c9d391530c019dc1ccf39add26fea13c9119fa13f9600d4d93ef863` |
| `train.csv` | `f445f7872f7efc25e9f130d2eb3a73be310749453ee28f0300a2eec3eba831ca` |
| `val.csv` | `53e74d165454278641988d5444190ccb2b3d1e55536d70d15c2e8856c0027c03` |
| `test.csv` | `31ba750f1ce85e813a8fc79ff49a5c2959157de91ec30e8d882b6fb97293ee34` |
| 测试集 `sample_id` 排序列表 | `7fc36baa6c5823fbc3eec0ae3a9269afecf580cc79c90bfc29c6724a3bd26064` |
| 首版 `test_lock.json` 文件本身 | `6855c51d1d4ad1faabf3a03444591399e240aa14ab1194abb6404aaf3a9d202a` |

> 快照 JSON 使用 LF 换行（根目录 `.gitattributes` 固定）。2026-12-22 的元数据修正只统一了 JSON 换行：修正前 Windows 工作区 CRLF 文件的 `test_lock.json` SHA256 为 `09c8e94c…`，Git 中 LF 文件的实际 SHA256 为 `6855c51d…`（见上表）；`test.csv`、测试集 `sample_id` 列表和 `test_sample_ids_sha256` 均未改变。

## 锁定规则

- `test.csv` 仅用于模型冻结后的最终评估；不得用于训练、调参、主动选样、随机补样或人工挑选。
- 不得修改本版本的 `test.csv`、`manifest.json` 中的哈希或 `test_lock.json`。
- 新增反馈或补充样本时新建 `data_v002`，保留本版本及其锁定测试集。
