# 成员一给其他成员的接口交接

## 交付文件位置（分支 `work/member1`）

仓库：https://github.com/Leejing47/sms-spam-data-loop
分支：`work/member1`

| 文件 | 用途 | 当前状态 |
|---|---|---|
| `data/README.md` | 数据工作说明、目录、脚本用法和版本规则 | 已交付 |
| `data/schema.md` | 样本字段、切分规则、`manifest.json` 与 `test_lock.json` 字段说明 | 已交付 |
| `data/source_record.md` | 数据来源、许可与隐私核查记录 | 已交付；已选定公开数据源 |
| `data/manifest_template.csv` | 数据版本清单模板 | 已交付 |
| `data/manifest.csv` | 首版数据清单（一行汇总） | 已交付 |
| `data/VERSION_LOG.md` | 数据版本总表与锁定测试集记录 | 已交付 |
| `src/data/prepare_sms.py` | 首版生成：清洗、去重、分层切分、清单及锁定记录脚本 | 已交付；已用临时样例和真实数据验证 |
| `src/data/prepare_next_version.py` | 增量版本：继承锁定测试集、追加人工核验新样本（只进 train/val） | 已交付；2026-12-22 合成样例验证通过 |
| `docs/handoff_member1.md` | 本交接文件 | 已交付 |
| `docs/feedback_review_flow.md` | 成员一与成员三确认的反馈 CSV 复核流程、字段差异和待修项 | 已交付（2026-12-22） |
| `data/snapshots/data_v001/manifest.json` | `data_v001` 版本清单：来源、统计、哈希 | 已交付 |
| `data/snapshots/data_v001/test_lock.json` | 锁定测试集 ID 列表、ID 哈希、test.csv 哈希 | 已交付 |
| `data/snapshots/data_v001/label_distribution.png` | 标签分布图（聚合统计） | 已交付 |
| `data/snapshots/data_v001/README.md` | 快照说明、下载地址、复现命令、期望哈希 | 已交付 |
| `data/snapshots/data_v001/{train,val,test,sample_manifest}.csv` | 文本快照 | **只在本机保存，不在 GitHub**（含真实短信，`data/.gitignore` 已排除） |
| `data/raw/spam_message_lr.jsonl` | 原始公开数据文件 | **只在本机保存，不在 GitHub** |

## 当前数据（`data_v001`）

- 数据来源：`intelli-zen/spam_detect` 的 `spam_message_lr` 中文子集；Hugging Face 数据卡声明 **Apache-2.0**；上游 `x-hacker/SpamMessagesLR` 未见 LICENSE，详见 `data/source_record.md`。
- 原始 10,973 行；移除空文本 44、重复行 3,164、标签冲突组 1 个（5 行）；清洗后 **7,760** 条（正常 3,220 / 垃圾 4,540）。
- 切分：train **5,432**（2,254/3,178）、val **1,164**（483/681）、test **1,164**（483/681，已锁定）。
- 测试集 `test.csv` SHA256：`31ba750f1ce85e813a8fc79ff49a5c2959157de91ec30e8d882b6fb97293ee34`。
- 测试集 `sample_id` 排序列表 SHA256：`7fc36baa6c5823fbc3eec0ae3a9269afecf580cc79c90bfc29c6724a3bd26064`。

**重要：GitHub 仓库只有清单、哈希、测试集 ID 和聚合图，没有短信文本。** 成员二/三如需数据，请通过私聊向成员一索取本机 `data/snapshots/data_v001/` 下的 CSV，或按 `data/snapshots/data_v001/README.md` 从公开来源重新生成；不要把原始数据或文本 CSV 提交到公开仓库。

## 给成员二：模型与实验负责人

样本 CSV 字段约定为 `sample_id,text,label,source,split`；标签是整数 `0=正常`、`1=垃圾`。请读取 `data/snapshots/data_v001/train.csv` 训练、`val.csv` 选配置；`test.csv` 仅在模型冻结后做报告评估。请把 `dataset_version`、训练配置、代码提交号写入每轮账本，并勿用 test 选样或调参。遇到新列需求请先提出，不要自行改字段含义。

- 字段与切分规则：`data/schema.md`
- 数据版本、来源与文件哈希：`data/snapshots/data_v001/manifest.json`
- 锁定测试集 ID/哈希：`data/snapshots/data_v001/test_lock.json`
- 数据获取/复现：`data/snapshots/data_v001/README.md`，或直接向成员一索取本机快照 CSV。
- 训练前请核对原始文件和重建结果中的输入 SHA256、切分数量、类别计数以及 `test.csv` 哈希与清单一致。

## 给成员三：服务与反馈负责人

预测 API 输入使用 `text`；反馈导出至少包含 `text,predicted_label,spam_probability,model_version,feedback_type,corrected_label,submitted_at,dedup_hash,status`。反馈是候选样本，不直接进入训练集；请导出待复核 CSV 给成员一。不要记录真实个人短信或敏感号码到公开仓库。

- 已核对 `work/loop` 最新 commit `3caccdb`（含此前 `db459cc`）；成员一用合成短信重新验证了预测、重复计数、标签冲突记录、主/明细 CSV + manifest 导出和锁定测试集排除，均通过。
- 已确认的复核流程、当前导出包字段、验证结果和仅剩的 `priority` 刷新建议，见 `docs/feedback_review_flow.md`。
- 当前只有合成数据验证，没有真实待复核反馈批次；`demo-v1` 只是演示规则，不能当作正式模型实验结果或报告指标。正式模型接入要求见 `docs/feedback_review_flow.md` 第 5 节。

## 给成员四：报告与答辩负责人

数据报告请引用 `data/snapshots/data_v001/manifest.json` 中的版本、来源、许可、切分统计及文件哈希；测试集锁定情况引用 `data/snapshots/data_v001/test_lock.json`。实验样本量和类别数只能从实际快照中读取，不要使用示例或虚构数字。测试集锁定后用于最终评估，不能参与训练、主动选样或调参。请标注数据集下载日期与真实来源链接。

当前可引用的说明文件：

- 数据来源、许可、隐私核查与风险：`data/source_record.md`
- 字段与划分规范：`data/schema.md`
- 数据版本索引：`data/VERSION_LOG.md`
- 数据工作说明：`data/README.md`
- 复现命令与期望哈希：`data/snapshots/data_v001/README.md`
- 标签分布图：`data/snapshots/data_v001/label_distribution.png`

报告中的数据章节已经可以使用以下真实统计：清洗后 7,760 条，正常 3,220 / 垃圾 4,540；train/val/test = 5,432/1,164/1,164；测试集 1,164 条已锁定（SHA256 见上）。同时请在报告中说明：原始数据含真实短信文本，文本数据未提交到公开仓库；许可依据为 Hugging Face 数据卡的 Apache-2.0，上游仓库未找到 LICENSE。

## 当前状态

`data_v001` 已生成并完成清单、统计、标签分布图和锁定测试集记录；`prepare_sms.py` 已用临时样例和真实数据运行验证。原始数据与快照文本 CSV 仅在本机保存，GitHub 上只保留审计元数据和聚合图。

2026-12-22：新增 `src/data/prepare_next_version.py`，用于从已有版本生成下一版：继承锁定测试集（`test.csv` 逐字节不变）、保留基础 train/val、只把人工核验的新样本加入 train/val，并记录 `base_dataset_version`、新增样本来源/数量等字段；已用合成样例验证通过（尚未用真实反馈生成新版本，`data_v001` 仍为唯一正式版本）。

2026-12-22：成员三的演示服务已推送到 `work/loop`；最新核对提交为 `3caccdb`，反馈冲突记录、主/明细 CSV、批次清单、哈希规范对齐和锁定测试集排除均已验证通过（见 `docs/feedback_review_flow.md`）。目前只有合成数据验证，尚无真实反馈批次；服务仍使用 `demo-v1` 演示规则，正式模型、版本、SHA256 和锁定测试集评估记录仍待成员二提供。
