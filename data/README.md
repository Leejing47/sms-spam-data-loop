# 成员一：数据准备工作包

本目录是成员一的数据工作说明。项目主题为中文垃圾短信二分类：正常为 `0`，垃圾为 `1`。数据来源与许可记录见 [`source_record.md`](source_record.md)；首版 `data_v001` 已按该来源生成，统计和锁定记录见 [`VERSION_LOG.md`](VERSION_LOG.md) 与 `snapshots/data_v001/`。不能把示例或虚构数字写成实验结果。

## 仓库内文件位置

```text
data/
  README.md
  schema.md
  source_record.md      # 数据来源、许可与隐私核查记录
  manifest_template.csv # 数据版本清单模板
  manifest.csv          # 已生成的版本清单（首版一行）
  VERSION_LOG.md        # 数据版本与锁定测试集记录
  raw/                  # 原始下载文件（.gitignore，不提交）
  processed/            # 可复现清洗输出（.gitignore）
  local/                # 本地重建的数据快照（.gitignore）
  snapshots/data_v001/  # 首版：提交 manifest.json、test_lock.json、标签分布图、说明；
                        # 文本 CSV 只在本机保存，被 .gitignore 排除
src/data/prepare_sms.py          # 首版生成 / 从原始数据重建
src/data/prepare_next_version.py # 从已有版本追加人工核验的新样本，继承锁定测试集
docs/handoff_member1.md
docs/feedback_review_flow.md
```

只提交自己负责的文件；如果仓库已经有类似文件，先比较内容再合并，避免覆盖组员的工作。

> 哈希与换行：根目录 `.gitattributes` 固定 `data/snapshots/**/*.json` 使用 LF 换行，脚本也直接写 LF 字节。这样 `manifest.json` 中记录的 `test_lock_sha256` 与 Git 中 `test_lock.json` 的文件 SHA256 一致，不会因 Windows `core.autocrlf` 或 Linux 检出而变化。CSV 由 `csv` 模块写为固定 CRLF，哈希同样跨平台一致。

## 输入文件约定

输入至少有两列：短信文本和标签。支持 CSV/TSV（带表头）与 JSON Lines（`.jsonl`/`.ndjson`，每行一个对象）。脚本支持常见列名 `text`/`message`/`sms`/`内容`/`短信`/`短信内容` 与 `label`/`target`/`类别`/`标签`/`分类`/`is_spam`。如果列名不在其中，运行时用 `--text-col` 和 `--label-col` 明确指定。标签支持 `0/1`、`ham/spam`、`正常/垃圾` 等常见写法。

保留原始文件；清洗只去除空文本、首尾空白和完全重复文本。不会抹去网址、电话号码样式、数字、标点、表情或谐音，因为它们可能是模型识别线索。原始短信若含个人身份信息，不要上传到公开仓库。本项目的 `data_v001` 数据未声明脱敏，因此原始文件与生成的文本 CSV 只保存在本机。

如果同一规范化文本出现不同标签，脚本默认报错并中止；人工核实后可用 `--label-conflict drop` 丢弃该文本的全部行，脚本会把丢弃的组数和行数写入 `manifest.json`。

## 首版生成 / 从原始数据重建（`prepare_sms.py`）

> 注意：`prepare_sms.py` 会从输入的全部数据重新做 70%/15%/15% 切分，只用于生成首版 `data_v001` 或从原始数据复现。**闭环迭代（`data_v002` 及以后）不要用它**，否则测试集会变化；请用下面的 `prepare_next_version.py`。

在仓库根目录运行（Python 3.7 或更新版本，仅用标准库；已用 Python 3.7.8 验证）：

```powershell
python src/data/prepare_sms.py `
  --input data/raw/你的数据.csv `
  --output data/snapshots/data_v002 `
  --source-name 数据集名称 `
  --source-url "数据集下载页链接" `
  --license "页面注明的许可或使用条款" `
  --seed 42
```

若列名特殊，例如内容列叫 `短信内容`、标签列叫 `分类`，或需要处理标签冲突：

```powershell
python src/data/prepare_sms.py --input data/raw/你的数据.jsonl --output data/snapshots/data_v002 --source-name 数据集名称 --source-url "下载页链接" --license "许可说明" --text-col 短信内容 --label-col 分类 --seed 42 --label-conflict drop
```

脚本会生成 `train.csv`、`val.csv`、`test.csv`、`manifest.json`、`sample_manifest.csv` 和 `test_lock.json`。划分固定为 70%/15%/15%，按标签分层，并按标准化后的相同文本整体分组，避免重复短信跨集合泄漏。`test.csv` 是锁定测试集：后续不能用于训练、挑选样本或调参；可用它做最终评估。`test_lock.json` 固定记录测试集的 `sample_id` 列表、ID 列表哈希和 `test.csv` 文件哈希，`manifest.json` 同时记录 `test_lock.json` 的哈希；生成后不要修改 `test.csv` 或 `test_lock.json`。妥善保存首版快照，不要覆写。

复现同一版本到本地新目录时，用 `--dataset-version data_v001` 指定版本号（默认取输出目录名）。`data_v001` 的精确复现命令、下载地址和期望哈希见 `data/snapshots/data_v001/README.md`。

## 数据版本怎么增加（`prepare_next_version.py`）

收到线上反馈或补充样本后，先人工复核、去重并确认标签，把**接受的新样本**写入本机 `approved_new_samples.csv`（至少含 `text,label,source` 列；建议带上 `candidate_id,round,strategy,reviewer,reviewed_at` 作为本机审计记录），再基于当前版本生成新快照：

```powershell
python src/data/prepare_next_version.py `
  --base-snapshot data/snapshots/data_v001 `
  --samples data/local/approved_new_samples.csv `
  --output data/snapshots/data_v002_active `
  --dataset-version data_v002_active `
  --new-val-ratio 0.2 `
  --seed 42 `
  --label-conflict error
```

脚本行为：

- 校验基础版本 `test.csv` 的 SHA256 与 `manifest.json` / `test_lock.json` 一致；
- **逐字节复制**基础版本的 `test.csv`，测试集 ID、哈希和组织方式完全不变；
- 保留基础版本的 train/val 原行，新样本只进入 train/val（不会进入 test）；
- 新样本按标签分层、固定 seed 分配到 train/val，`--new-val-ratio` 默认 0.2（0 表示全部进 train）；规则需先和成员二确认，每轮固定；
- 与基础版本 train/val/test 做标准化去重：和 train/val 同标签重复跳过；与 test 重复直接报错拒绝；新样本内部或与旧 train/val 标签冲突默认报错，人工确认后可用 `--label-conflict drop` 跳过冲突的新样本并记录；
- 新版本 `manifest.json` 额外记录 `base_dataset_version`、`added_samples`、`added_by_split`、`added_class_counts`、`added_by_source`、`new_duplicate_rows_skipped`、`new_label_conflict_*_skipped`、`test_set_changed: false`、`inherited_test_lock_from` 等；
- 新版本 `test_lock.json` 记录 `inherited_from`、原始锁定时间，以及与原版本相同的 `test_csv_sha256`、`test_sample_ids_sha256`、`test_sample_ids`；
- 拒绝写入已存在且非空的输出目录，保护历史快照。

> 新样本进入 train/val 的具体比例、A/B 版本命名和人工核验预算仍需在 R1 前与成员二确认；脚本参数可调，但确认后每轮固定。`--samples` 中不要放未核验的模型预测标签。生成后还要手动更新 `data/VERSION_LOG.md`、`data/manifest.csv` 和标签分布图，并只把元数据/聚合图提交到 GitHub。

**验证状态（2026-12-22）**：用基础 `data_v001` + 8 条合成新样本（含 1 条与旧 train 同标签重复、1 条新样本内部重复）在 Python 3.7.8 测试通过：新增 8 条，跳过 2 条重复，train/val = 5,438/1,166，test 保持 1,164 且逐字节一致；与旧基础数据标签冲突默认报错、`drop` 后跳过并记录；与 test 重复一律报错；已存在输出目录拒绝覆盖。合成样本未提交、不代表真实反馈。

## 成员一当前交付物

- 数据来源与许可记录：`data/source_record.md`。
- 原始数据文件本机位置与 SHA256：见 `data/source_record.md`；原文件为 `data/raw/spam_message_lr.jsonl`，不提交。
- `data_v001` 清单与统计：`data/manifest.csv`、`data/snapshots/data_v001/manifest.json`、`data/snapshots/data_v001/label_distribution.png`。
- 版本与锁定测试集记录：`data/VERSION_LOG.md`、`data/snapshots/data_v001/test_lock.json`。
- 给成员二、三、四的交接文件：`docs/handoff_member1.md`，其中列有实际交付文件位置和复现方法。

## 脚本验证状态

2026-12-21 已完成两类验证：

- 临时合成样例冒烟测试：空文本移除、重复去重、标签冲突的报错/整组丢弃、70%/15%/15% 分层切分、三个 split 的 `sample_id` 无交集、`test_lock.json` 与 `manifest.json` 的哈希一致性。
- `data_v001` 实际运行：输入 10,973 行；移除空文本 44 行、重复行 3,164 行、标签冲突组 1 个（5 行）；清洗后 7,760 条；切分 5,432/1,164/1,164；测试集已锁定。

临时样例只用于冒烟测试，未提交，也不作为任何实验结果。

2026-12-22 又完成了 `prepare_next_version.py` 的继承测试（见上文“数据版本怎么增加”）；同时核对了成员三 `work/loop` 的 `3caccdb` 并确认反馈 CSV 复核流程（见 `docs/feedback_review_flow.md`）。
