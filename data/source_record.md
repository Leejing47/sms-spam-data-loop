# 数据来源与使用条款记录

状态：**已选定并生成 `data_v001`**（2026-12-21）。
提醒：Hugging Face 数据卡声明许可为 Apache-2.0，但上游项目 `x-hacker/SpamMessagesLR` 仓库中未找到 LICENSE 文件；本组按数据卡许可用于课程研究，使用者需知悉此风险，详见下方“许可与使用限制”。

## 选定来源

| 字段 | 值 |
|---|---|
| 数据集名称 | `intelli-zen/spam_detect` 的 `spam_message_lr` 子集（中文垃圾短信） |
| 发布者/维护者 | Hugging Face 数据集作者 Xing Tian（IntelliZen）；上游数据项目 [x-hacker/SpamMessagesLR](https://github.com/x-hacker/SpamMessagesLR) |
| 下载页 URL | https://huggingface.co/datasets/intelli-zen/spam_detect |
| 固定版本 | Hugging Face revision `27bb1fd9ffe94caa0625426a22a1e863fa72ef23` |
| 原始文件下载地址 | https://huggingface.co/datasets/intelli-zen/spam_detect/resolve/27bb1fd9ffe94caa0625426a22a1e863fa72ef23/data/spam_message_lr.jsonl |
| 许可/使用条款 | **Apache-2.0**（Hugging Face 数据卡 tag 与 README front matter 标注，核对日期 2026-12-21；License 链接：https://www.apache.org/licenses/LICENSE-2.0）；上游 GitHub 仓库未找到 LICENSE 文件 |
| 下载日期 | 2026-12-21 |
| 原始文件本机路径 | `data/raw/spam_message_lr.jsonl`（被 `.gitignore` 排除，不提交） |
| 原始文件 SHA256 | `ade197753c9d391530c019dc1ccf39add26fea13c9119fa13f9600d4d93ef863` |
| 原始文件大小/行数 | 2,977,972 字节；10,973 行（`ham` 3,983、`spam` 6,990） |
| 语言 | 汉语 |
| 标签来源 | 上游 `train.txt` 的标签：`1`=spam（垃圾）、`0`=ham（正常）；AI 助手核对 Hugging Face `spam_message_lr.jsonl` 与上游 `train.txt` 的 10,973 行文本和标签逐一一致 |
| 是否中文短信 | 是 |
| 个人信息/脱敏核查结论 | 数据集未声明已脱敏；文本含真实短信特征。保守起见，原始文件与生成的中文 CSV 只保存在本机，不进入公开仓库 |
| 引用/致谢 | 数据卡 citation：Xing Tian, `spam_detect`, version 1.0, 2023-09, Hugging Face；上游：x-hacker/SpamMessagesLR |
| 确认/记录人 | 成员一（AI 助手协助核对页面与数据特征，待成员一本人最终复核）；日期 2026-12-21 |

## 许可与使用限制

- 本次依据 Hugging Face 数据卡声明的 **Apache-2.0** 使用数据；上游项目未找到明确 LICENSE，这是需要向组员说明的许可风险。
- 仅用于本课程的研究与学习，不用于商业用途；使用时保留来源、作者和许可声明。
- 原始数据是真实短信文本，含手机号、银行尾号、验证码、链接等个人信息特征。为保证数据安全：**不把 `data/raw/`、`data/snapshots/data_v001/*.csv` 或任何短信原文提交到 GitHub**；仓库只保留清单、哈希、测试集 ID 列表和聚合统计图。
- 数据卡自带的 `split` 字段为随机生成，未采用；本项目按 `seed=42` 重新分层切分以保证可复现。

## 隐私风险抽查（仅统计匹配次数，不展示原文）

下列数量是通过正则对全部文本做粗略匹配得到，用于判断“不宜公开原文”，并不等同于已确认的个人信息数量：

| 特征 | 匹配次数 |
|---|---|
| 中国大陆手机号样式（11 位） | 1,006 |
| URL 样式 | 2,940 |
| “尾号”+4 位数字 | 274 |
| “验证码”字样 | 204 |
| 银行/信用卡/消费字样 | 1,102 |
| 邮箱样式 | 9 |
| 15–18 位连续数字 | 40 |

因此本版本采用“原始数据与文本快照仅本机保存、GitHub 只提交元数据”的方式。

## 清洗与切分决定

- 输入使用固定的 `spam_message_lr.jsonl`（不使用其自带 split），行数为 10,973。
- 空文本移除 44 行，剩余非空行 10,929。
- 标准化后完全重复的文本只保留首次出现；移除完全重复行 3,164 行。
- 发现 1 个标签冲突组（同一文本同时出现 4 个正常标签和 1 个垃圾标签，共 5 行）；按 `--label-conflict drop` 整组丢弃，避免把冲突标签带入切分。
- 清洗后保留 7,760 条（正常 3,220 / 垃圾 4,540）；按标签分层、固定种子 42 切分为 train 5,432 / val 1,164 / test 1,164。
- 锁定测试集为 1,164 条（正常 483 / 垃圾 681），`test.csv` SHA-256 为 `31ba750f1ce85e813a8fc79ff49a5c2959157de91ec30e8d882b6fb97293ee34`；`sample_id` 排序列表 SHA-256 为 `7fc36baa6c5823fbc3eec0ae3a9269afecf580cc79c90bfc29c6724a3bd26064`。详见 `data/snapshots/data_v001/test_lock.json`。

## 附录：选源时的候选调研（未采用）

调研日期：2026-12-21。以下许可均为页面当时标注，仅供记录。

| 候选 | 语言/规模 | 许可（页面标注） | 结论/风险 |
|---|---|---|---|
| [dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset](https://huggingface.co/datasets/dbarbedillo/SMS_Spam_Multilingual_Collection_Dataset) | 英语/中文/西班牙语；1K–10K 条；英文 SMS Spam Collection 的增强/翻译数据 | GPL | 中文部分为增强/翻译，不是独立采集的真实中文短信；未采用 |
| [天池“垃圾短信预测”（数据集 6480）](https://tianchi.aliyun.com/dataset/6480) | `train.txt` 约 466.71 KB、`test.csv` 约 96.62 KB；来源 lintcode | CC-BY-SA-NC 4.0 | 公开资料显示 lintcode 对应题目使用 5,574 条英文短信，语言不匹配；需平台登录/协议；未采用 |
| [x-hacker/SpamMessagesLR](https://github.com/x-hacker/SpamMessagesLR) 上游 `train.txt` | 中文；10,973 行 | GitHub 仓库未找到 LICENSE | 通过 Hugging Face 镜像使用；上游许可缺失已作为风险记录；未直接复制仓库文本 |
| AtomGit/GitCode 上的“80 万条/1 万+ 中文短信”数据集 | 数十万至百万级 | 页面出现 MIT、CC BY-NC-SA 4.0 等不同标注 | 许可标注不一致，且为真实短信、可能含敏感信息；未采用 |
| [UCI SMS Spam Collection](https://doi.org/10.24432/C5CC84) | 英语；5,574 条 | CC BY 4.0 | 可作英文对照，但不是中文短信；仅参考 |

## 后续规则

1. 本版本生成后不改写 `data_v001` 的 CSV、`manifest.json` 或 `test_lock.json`。
2. 后续新增样本/反馈时新建 `data_v002`，保留本版本的锁定测试集。
3. 若找到来源与许可更清晰的替代数据，只能在**新版本**中使用，不能替换 `data_v001`。
