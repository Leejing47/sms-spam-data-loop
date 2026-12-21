# 成员一给其他成员的接口交接

## 交付文件位置（分支 `work/member1`）

仓库：https://github.com/Leejing47/sms-spam-data-loop
分支：`work/member1`

| 文件 | 用途 | 当前状态 |
|---|---|---|
| `data/README.md` | 数据工作说明、目录、脚本用法和版本规则 | 已交付 |
| `data/schema.md` | 样本字段、切分规则、`manifest.json` 与 `test_lock.json` 字段说明 | 已交付 |
| `data/source_record.md` | 数据来源、许可与脱敏核查记录 | 模板已交付；数据来源待确认 |
| `data/manifest_template.csv` | 数据版本清单模板 | 已交付 |
| `data/VERSION_LOG.md` | 数据版本总表与锁定测试集记录 | 模板已交付；`data_v001` 待生成 |
| `src/data/prepare_sms.py` | 清洗、去重、分层切分、清单及锁定记录脚本 | 已交付；已用临时合成样例冒烟验证，未用真实数据验证 |
| `docs/handoff_member1.md` | 本交接文件 | 已交付 |
| `data/snapshots/data_v001/` | 首版数据快照（`train.csv`、`val.csv`、`test.csv`、`manifest.json`、`sample_manifest.csv`、`test_lock.json`） | **未生成**：需先确认数据来源与许可 |

> 截至 2026-12-21，数据来源尚未选定，`data_v001` 尚未生成。任何成员都不要引用尚未生成的样本量、类别分布、测试集哈希等数字作为实验或报告结果。

## 给成员二：模型与实验负责人

样本 CSV 字段约定为 `sample_id,text,label,source,split`；标签是整数 `0=正常`、`1=垃圾`。数据就绪后，读取 `data/snapshots/data_v001/train.csv` 训练、`val.csv` 选配置；`test.csv` 仅在模型冻结后做报告评估。请把 `dataset_version`、训练配置、代码提交号写入每轮账本，并勿用 test 选样或调参。遇到新列需求请先提出，不要自行改字段含义。

- 字段与切分规则：`data/schema.md`
- 数据版本、来源与文件哈希：`data/snapshots/data_v001/manifest.json`
- 锁定测试集 ID/哈希：`data/snapshots/data_v001/test_lock.json`
- 数据就绪前可以先按 `data/schema.md` 搭代码骨架，或自行构造**临时**小样例做接口测试；不要把临时样例或示例数字写成实验结果。

## 给成员三：服务与反馈负责人

预测 API 输入使用 `text`；反馈导出至少包含 `text,predicted_label,spam_probability,model_version,feedback_type,corrected_label,submitted_at,dedup_hash,status`。反馈是候选样本，不直接进入训练集；请导出待复核 CSV 给成员一。不要记录真实个人短信或敏感号码到公开仓库。

## 给成员四：报告与答辩负责人

数据报告请引用 `data/snapshots/data_v001/manifest.json` 中的版本、来源、许可、切分统计及文件哈希；测试集锁定情况引用 `data/snapshots/data_v001/test_lock.json`。实验样本量和类别数只能从实际快照中读取。测试集锁定后用于最终评估，不能参与训练、主动选样或调参。请标注数据集下载日期与真实来源链接。

当前可引用的说明文件：

- 数据来源与许可：`data/source_record.md`
- 字段与划分规范：`data/schema.md`
- 数据版本索引：`data/VERSION_LOG.md`
- 数据工作说明：`data/README.md`

数据尚未就绪时，报告中的数据章节请明确写“待成员一生成 `data_v001` 后补充”，不要使用示例或虚构数字。

## 当前状态

本交接包定义了格式、脚本、来源记录模板和版本/锁定记录模板；在成员一确认数据来源并取得数据前，不应声称已完成真实数据下载、清洗或版本统计。`prepare_sms.py` 只用临时合成样例做过冒烟验证，该样例未提交，也不构成数据快照或实验结果。
