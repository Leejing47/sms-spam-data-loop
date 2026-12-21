# 成员一：数据准备工作包

本目录是成员一可独立完成的起步成果。项目主题为中文垃圾短信二分类：正常为 `0`，垃圾为 `1`。目前尚未取得本组授权确认的短信数据文件，因此脚本先准备好，数据统计和 `data_v001` 必须等数据来源确认后再生成；不能把示例或虚构数字写成实验结果。数据来源与许可记录见 [`source_record.md`](source_record.md)。

## 仓库内文件位置

```text
data/
  README.md
  schema.md
  source_record.md      # 数据来源、许可与脱敏核查记录
  manifest_template.csv # 数据版本清单模板
  VERSION_LOG.md        # 数据版本记录
  raw/                  # 原始下载文件（.gitignore，不提交含个人信息的数据）
  processed/            # 可复现清洗输出（.gitignore）
  snapshots/data_v001/  # 脚本生成的快照：train/val/test、manifest.json、test_lock.json 等
src/data/prepare_sms.py
docs/handoff_member1.md
```

只提交自己负责的文件；如果仓库已经有类似文件，先比较内容再合并，避免覆盖组员的工作。

## 输入 CSV 约定

输入至少有两列：短信文本和标签。脚本支持常见列名 `text`/`message`/`sms`/`内容` 与 `label`/`target`/`类别`。如果现有列名不在其中，运行时用 `--text-col` 和 `--label-col` 明确指定。标签支持 `0/1`、`ham/spam`、`正常/垃圾` 等常见写法。

保留原始文件；清洗只去除空行、首尾空白和完全重复文本。不会抹去网址、电话号码样式、数字、标点、表情或谐音，因为它们可能是模型识别线索。原始短信若含个人身份信息，不要上传到公开仓库；优先改用公开、许可明确且已脱敏的数据。

## 创建首版数据快照

在仓库根目录运行（先装 Python 3.9 或更新版本；无需额外安装第三方包）：

```powershell
python src/data/prepare_sms.py `
  --input data/raw/你的数据.csv `
  --output data/snapshots/data_v001 `
  --source-name 数据集名称 `
  --source-url "数据集下载页链接" `
  --license "页面注明的许可或使用条款" `
  --seed 42
```

若列名特殊，例如内容列叫 `短信内容`、标签列叫 `分类`：

```powershell
python src/data/prepare_sms.py --input data/raw/你的数据.csv --output data/snapshots/data_v001 --source-name 数据集名称 --source-url "下载页链接" --license "许可说明" --text-col 短信内容 --label-col 分类 --seed 42
```

脚本会生成 `train.csv`、`val.csv`、`test.csv`、`manifest.json`、`sample_manifest.csv` 和 `test_lock.json`。划分固定为 70%/15%/15%，按标签分层，并按标准化后的相同文本整体分组，避免重复短信跨集合泄漏。`test.csv` 是锁定测试集：后续不能用于训练、挑选样本或调参；可用它做最终评估。`test_lock.json` 固定记录测试集的 `sample_id` 列表、ID 列表哈希和 `test.csv` 文件哈希，`manifest.json` 同时记录 `test_lock.json` 的哈希；生成后不要修改 `test.csv` 或 `test_lock.json`。妥善保存首版快照，不要覆写。

## 数据版本怎么增加

收到线上反馈或补充样本后，先人工复核并去重，然后另建 `data_v002`。保留 `data_v001` 和旧测试集不变。默认新增样本进入训练/验证数据；如果需更新锁定测试集，必须另开全新的测试集版本并写明原因，不能把旧测试集样本混入训练。

## 成员一当前交付物

- 数据来源与许可记录：`data/source_record.md`（当前待确认）。
- 原始数据文件在本机的保存位置（大文件/不便授权的原始数据不要推送；用 `source_record.md` 登记本机路径和 SHA256）。
- `data_v001` 快照、清单、类别计数、去重数量与切分样本数：待数据来源确认后由脚本生成，写入 `data/snapshots/data_v001/`。
- 版本与锁定测试集记录：`data/VERSION_LOG.md`、`data/snapshots/data_v001/manifest.json`、`data/snapshots/data_v001/test_lock.json`。
- 给成员二、三、四的交接文件 `docs/handoff_member1.md`；其中列有当前实际交付位置。

## 脚本验证状态

2026-12-21 已用临时合成样例验证 `prepare_sms.py`：能生成 5 个数据文件/清单文件，空文本被移除，完全重复被去重，按标签分层切分成功，三个 split 的 `sample_id` 无交集，`test_lock.json` 的 ID 列表与 `test.csv` 一致，`manifest.json` 中的哈希与该锁定文件一致。样例只用于冒烟测试，未提交，也不作为任何实验结果。

