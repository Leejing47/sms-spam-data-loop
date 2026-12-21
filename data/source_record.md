# 数据来源与使用条款记录

状态：**待确认**（截至 2026-12-21，尚未选定本组可用的中文短信数据文件，`data_v001` 尚未生成）。

本文件是成员一的数据来源与许可审计记录。只有在来源、许可和隐私核查完成并得到本组确认后，才能填写下方“选定来源”并生成 `data_v001`。未确认前不写任何数据统计数字。

## 使用前的硬性要求

- 只使用**公开许可数据**或本组生成的**合成短信**；不使用私人短信或来源不明的数据。
- 数据文件进入公开仓库前，检查是否含真实姓名、手机号、验证码、令牌等个人信息；原始数据只保存在本机，不推送到 GitHub。
- 必须记录：数据集名称、发布者、下载页 URL、许可/使用条款、下载日期、原始文件 SHA256、样本数、中文短信、标签来源、是否脱敏、引用方式。
- 许可不明确、无法追溯来源、或无法确认是否脱敏的数据不采用。

## 候选来源调研（仅记录，未选定）

调研日期：2026-12-21。以下许可均为**页面当时标注**，选定前须再次打开页面核对。

| 候选 | 语言/规模 | 许可（页面标注） | 结论/风险 |
|---|---|---|---|
| [intelli-zen/spam_detect](https://huggingface.co/datasets/intelli-zen/spam_detect) 的 `spam_message_lr` 子集 | 汉语垃圾短信；约 10,973 条（正常 3,983、垃圾 6,990）；完整数据集 863 MB，含邮件/短信多个子集 | Hugging Face 数据卡标注 Apache-2.0 | 数据卡注明从网上收集整理，上游项目 [x-hacker/SpamMessagesLR](https://github.com/x-hacker/SpamMessagesLR) 未找到明确许可；为真实短信，公开前必须做个人信息/脱敏核查。**备选，待确认** |
| [dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset](https://huggingface.co/datasets/dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset) | 英语/中文/西班牙语；1K–10K 条；为英文 SMS Spam Collection 的增强/翻译数据 | GPL | 中文部分来自增强/翻译，不是独立采集的真实中文短信；可用于演示流程，但报告必须注明数据性质和来源。**备选，待确认** |
| [天池“垃圾短信预测”（数据集 6480）](https://tianchi.aliyun.com/dataset/6480) | 2018-11-20 发布；`train.txt` 约 466.71 KB、`test.csv` 约 96.62 KB；来源 lintcode | CC-BY-SA-NC 4.0 | 公开资料显示对应 lintcode 题目使用 5,574 条英文短信；与本项目“中文短信”方向不一致，且使用需遵守非商业/相同方式共享条款。**暂不采用** |
| [x-hacker/SpamMessagesLR](https://github.com/x-hacker/SpamMessagesLR) 的 `train.txt` / `mudou_spam`（亦见 [shaonianruntu/Spam-Message-Classification](https://github.com/shaonianruntu/Spam-Message-Classification)） | 中文；有公开项目记录为训练 10,872、测试 1,382 条 | 仓库中未找到明确 LICENSE | 缺少可核对的许可声明，不能直接作为公开仓库数据来源。**暂不采用** |
| AtomGit/GitCode 上的“80 万条/1 万+ 中文短信”数据集（如 [open-source-toolkit/a9f60](https://atomgit.com/open-source-toolkit/a9f60)、[open-source-toolkit/8a104](https://atomgit.com/open-source-toolkit/8a104)） | 中文；数十万至百万级 | 页面分别出现 MIT、CC BY-NC-SA 4.0 等不同标注 | 许可标注不一致，且为真实短信、可能含敏感信息，不符合公开仓库的隐私要求。**暂不采用** |
| [UCI SMS Spam Collection](https://doi.org/10.24432/C5CC84) | 英语；5,574 条 | CC BY 4.0 | 可作为英文对照或方法参考，但不是中文短信。**仅作参考** |

## 选定来源（确认后填写）

| 字段 | 值 |
|---|---|
| 数据集名称 | 待确认 |
| 发布者/维护者 | 待确认 |
| 下载页 URL | 待确认 |
| 许可/使用条款（原文摘录） | 待确认 |
| 下载日期 | 待确认 |
| 原始文件本机路径 | 待确认（不要提交到公开仓库） |
| 原始文件 SHA256 | 待确认 |
| 样本数/标签来源 | 待确认 |
| 是否中文短信 | 待确认 |
| 个人信息/脱敏核查结论 | 待确认 |
| 引用/致谢方式 | 待确认 |
| 确认人/确认日期 | 待确认 |

## 合成数据的备选方案

课程约定允许使用合成短信，但必须满足：

- 在 `data/README.md`、报告和交接文件中明确标注“**合成数据，仅用于演示流程**”，不得冒充公开真实短信或真实实验结果。
- 合成脚本、生成日期、随机种子和生成规则随仓库保留，数据使用条款由本组明确声明（如 CC0 或仅课程使用）。
- 合成数据不得包含真实个人短信、姓名、手机号、验证码或令牌。

## 判定规则

1. 选定并核对来源与许可后，填写“选定来源”，再运行 `prepare_sms.py` 生成 `data_v001`。
2. 生成后把实际版本信息填入 `data/VERSION_LOG.md`，并把 `manifest.json`、`test_lock.json` 一并保留在快照目录。
3. 没有完成上述步骤前，任何成员都不得引用未生成的统计数字作为实验或报告结果。
