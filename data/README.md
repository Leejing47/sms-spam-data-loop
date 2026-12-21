# 成员一：数据准备工作包

本目录是成员一可独立完成的起步成果。项目主题为中文垃圾短信二分类：正常为 `0`，垃圾为 `1`。目前尚未取得本组授权确认的短信数据文件，因此脚本先准备好，数据统计和 `data_v001` 必须等真实数据放入后再生成；不能把示例或虚构数字写成实验结果。

## 目录建议

把本目录内容复制到项目仓库。项目内建议使用：

```text
data/
  raw/                  # 原始下载文件，不提交含个人信息的数据
  processed/            # 可复现清洗输出
  snapshots/data_v001/  # 首个数据版本清单及 train/val/test
  README.md
  schema.md
src/data/prepare_sms.py
docs/handoff_member1.md
```

如果仓库已经有类似文件，先比较内容再合并，避免覆盖组员的工作。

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

脚本会生成 `train.csv`、`val.csv`、`test.csv`、`manifest.json` 和 `sample_manifest.csv`。划分固定为 70%/15%/15%，按标签分层，并按标准化后的相同文本整体分组，避免重复短信跨集合泄漏。`test.csv` 是锁定测试集：后续不能用于训练、挑选样本或调参；可用它做最终评估。妥善保存首版快照，不要覆写。

## 数据版本怎么增加

收到线上反馈或补充样本后，先人工复核并去重，然后另建 `data_v002`。保留 `data_v001` 和旧测试集不变。默认新增样本进入训练/验证数据；如果需更新锁定测试集，必须另开全新的测试集版本并写明原因，不能把旧测试集样本混入训练。

## 成员一当前交付物

- 数据来源与许可记录。
- 原始数据文件在本机的保存位置（大文件/不便授权的原始数据不要推送）。
- `data_v001` 快照、清单、类别计数、去重数量与切分样本数。
- 锁定测试集不参与训练/调参的说明。
- 给成员二、三、四的交接文件 `docs/handoff_member1.md`。

