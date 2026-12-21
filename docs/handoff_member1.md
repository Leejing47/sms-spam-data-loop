# 成员一给其他成员的接口交接

## 给成员二：模型与实验负责人

样本 CSV 字段约定为 `sample_id,text,label,source,split`；标签是整数 `0=正常`、`1=垃圾`。读取 `train.csv` 训练、`val.csv` 选配置；`test.csv` 仅在模型冻结后做报告评估。请把 `dataset_version`、训练配置、代码提交号写入每轮账本，并勿用 test 选样或调参。遇到新列需求请先提出，不要自行改字段含义。

## 给成员三：服务与反馈负责人

预测 API 输入使用 `text`；反馈导出至少包含 `text,predicted_label,spam_probability,model_version,feedback_type,corrected_label,submitted_at,dedup_hash,status`。反馈是候选样本，不直接进入训练集；请导出待复核 CSV 给成员一。不要记录真实个人短信或敏感号码到公开仓库。

## 给成员四：报告与答辩负责人

数据报告请引用 `manifest.json` 中的版本、来源、许可、切分统计及文件哈希。实验样本量和类别数只能从实际快照中读取。测试集锁定后用于最终评估，不能参与训练、主动选样或调参。请标注数据集下载日期与真实来源链接。

## 当前状态

本交接包定义了格式和脚本；在成员一取得并确认真实数据前，不应声称已完成真实数据下载、清洗或版本统计。

