# model_v001 交付说明

> 训练/评估负责人：成员一（接手原成员二模型训练与最终评估）
> 数据版本：`data_v001`；模型版本：`model_v001`；阈值：`0.5`；随机种子：`42`
> 对应训练/评估代码提交：`8bf1a81bc4083e0a3db393ce4616f5fb3906e5c8`（简称 `8bf1a81`）
> 机器可读结果以 `results/model_v001/manifest.json` 为准。

## 1. 文件清单

| 文件 | 是否进 Git | 说明 |
|---|---|---|
| `src/train_baseline.py` | 是 | 在 `train.csv` 上拟合 3 个预声明候选、在 `val.csv` 上选参、保存最终 Pipeline |
| `src/evaluate.py` | 是 | 校验模型/配置哈希，在 val 和锁定 test 上评估并写 manifest、预测概率 CSV、时延 |
| `configs/model_v001.json` | 是 | 冻结的最终配置：特征、分类器、seed、threshold、数据哈希、环境 |
| `models/model_v001.joblib` | **否**（`models/.gitignore` 忽略） | 完整 sklearn Pipeline；只在本机/群文件交付给成员三 |
| `models/.gitignore` | 是 | 忽略 `*.joblib`，防止模型文件误提交 |
| `results/model_v001/manifest.json` | 是 | 最终记录：模型 SHA256、val/test 指标、混淆矩阵、时延、环境、代码提交 |
| `results/model_v001/acceptance.json` | 是 | 成员一的达标结论：按重新分配方案，以冻结模型 + 锁定测试集评估记录作为首个正式模型验收证据 |
| `results/model_v001/training_summary.json` | 是 | 训练脚本输出的冻结记录：选中配置、模型 SHA256、val 指标 |
| `results/model_v001/val_config_comparison.csv` | 是 | 3 个候选在 val 上的全部真实指标（没有使用 test） |
| `results/model_v001/val_predictions.csv` | 是 | val 的 `sample_id,y_true,y_pred,spam_probability`（不含 text） |
| `results/model_v001/test_predictions.csv` | 是 | test 的 `sample_id,y_true,y_pred,spam_probability`（不含 text） |

**锁定测试集使用声明：** 训练选参只读 `train.csv` 和 `val.csv`；`test.csv` 仅由 `src/evaluate.py` 在模型和配置冻结后评估了一次。`test_used_for_training=false`、`test_used_for_selection=false`、`test_used_for_tuning=false`。

## 2. 最终模型与配置

- 完整 Pipeline：`TfidfVectorizer` + `LogisticRegression`（保存为一个 `sklearn.pipeline.Pipeline`）。
- 特征：`analyzer="char"`, `ngram_range=(2,4)`, `min_df=2`, `sublinear_tf=True`, `max_features=80000`, `lowercase=True`；拟合得到 80,000 维特征。
- 分类器：`LogisticRegression(C=4.0, class_weight=None, solver="liblinear", max_iter=1000, random_state=42)`。
- 在 val 上比较的 3 个预声明候选（按 val 的垃圾类 F1 选最高；没有看 test）：

| config | val accuracy | val spam precision | val spam recall | val spam F1 | val normal FPR | 选中 |
|---|---:|---:|---:|---:|---:|---|
| `char_2_4_c4` | 0.960481 | 0.959479 | 0.973568 | 0.966472 | 0.057971 | **是** |
| `char_1_3_c4` | 0.957045 | 0.955267 | 0.972100 | 0.963610 | 0.064182 | 否 |
| `char_2_4_c4_balanced` | 0.958763 | 0.966127 | 0.963289 | 0.964706 | 0.047619 | 否 |

- 模型文件：`models/model_v001.joblib`（1,224,033 字节）。
- **模型文件 SHA256：`60ee3954d6371ec74aea5f5790557ed2fa13e74ca4fe77bad7b9d36f7dd15141`**
- 配置 SHA256：`ef9188a15adb527eb4d6847d4a6c9b9fc14c6154177c018fcad4bcca2d696416`

## 3. 最终指标（来自 `manifest.json` 实际运行输出）

### 3.1 验证集 val（用于选配置；1164 条）

| 指标 | 值 |
|---|---:|
| Accuracy | 0.960481 |
| 垃圾类 Precision | 0.959479 |
| 垃圾类 Recall | 0.973568 |
| 垃圾类 F1 | 0.966472 |
| 正常类 FPR | 0.057971 |
| 混淆矩阵 | TN=455, FP=28, FN=18, TP=663 |

### 3.2 锁定测试集 test（最终评估；1164 条，只评估一次）

| 指标 | 值 |
|---|---:|
| Accuracy | 0.949313 |
| 垃圾类 Precision | 0.939266 |
| 垃圾类 Recall | 0.976505 |
| 垃圾类 F1 | 0.957523 |
| 正常类 FPR | 0.089027 |
| 混淆矩阵 | TN=440, FP=43, FN=16, TP=665 |

**结论：** 模型和配置已冻结，并在 `data_v001` 锁定测试集上完成了一次真实评估，结果记录在 `manifest.json`。按重新分配方案（未另设数值门槛），可作为首个正式模型 `model_v001` 的验收证据，供成员三接入前的 `approved=true` / `test_evidence` 依据（详见下节）。

公式（正类=垃圾=1）：`accuracy=(tp+tn)/n`，`spam_precision=tp/(tp+fp)`，`spam_recall=tp/(tp+fn)`，`spam_f1=2tp/(2tp+fp+fn)`，`normal_fpr=fp/(fp+tn)`。

## 4. 推理时延（纯模型推理）

- 硬件：AMD Ryzen 7 8845H w/ Radeon 780M Graphics；16 logical CPUs；Windows-10-10.0.26100-SP0。
- 测量范围：`sklearn Pipeline.predict_proba([text])` 单条文本调用，batch_size=1；不含 HTTP、服务、模型加载和文件 I/O。
- 计时方式：用 `val.csv` 的前 300 条文本逐条调用；预热 30 次；记录每次耗时。
- 结果：median **0.3032 ms**，mean 0.3159 ms，p95 0.4458 ms，min 0.1981 ms，max 0.6624 ms。

## 5. 运行环境与复现

| 依赖 | 版本 |
|---|---|
| Python | 3.10.22 (CPython) |
| scikit-learn | 1.5.2 |
| joblib | 1.4.2 |
| numpy | 2.2.5 |
| scipy | 1.15.3 |
| threadpoolctl | 3.5.0 |
| 平台 | Windows 10.0.26100 |

`results/model_v001/requirements.txt` 记录相同版本。成员三接入时请确保服务运行环境中的 Python、scikit-learn、joblib、numpy、scipy 版本与 `manifest.json` 的 `environment` 一致（或按该文件安装同版本），再加载 `model_v001.joblib`。

在仓库根目录（Python 3.10 环境）重新运行：

```powershell
python src/train_baseline.py   # 只用 train+val，生成候选对比、配置与 model_v001.joblib
python src/evaluate.py         # 读取已冻结的模型/配置，对 val 和 test 评估，写 manifest 与预测 CSV
```

> 注意：当前分支中的 `configs/model_v001.json` 和 `manifest.json` 是已经冻结的一次最终评估结果。若要重新训练，请复制到临时/独立工作副本后再运行，不要在已提交的最终版本上覆盖重跑；也不要因为看到 test 指标而回头改参数或阈值。

## 6. 给成员三的模型接入要点

- 将本机 `models/model_v001.joblib` 以群文件/私聊发给成员三；**不要把 `.joblib` 提交 Git**。
- 模型是完整的 sklearn Pipeline，支持 `predict_proba([text])`，`classes_` 为 `[0, 1]`；`classes_.index(1)` 对应的概率是垃圾类概率；标签为 0=正常、1=垃圾；阈值固定 `0.5`。
- 本地 `feedback/models.json` 登记信息应使用：
  - `model_version`: `model_v001`
  - `dataset_version`: `data_v001`
  - `sha256`: `60ee3954d6371ec74aea5f5790557ed2fa13e74ca4fe77bad7b9d36f7dd15141`
  - `approved`: `true`（依据：`work/member1:results/model_v001/manifest.json` 有真实的锁定测试集评估记录，模型和配置已冻结）
  - `test_evidence`: `work/member1:results/model_v001/manifest.json`
- 接入后用合成短信验证预测、切换和回滚；不要用真实私人短信，不要修改模型文件。

## 7. 给成员四的账本 / 报告依据

- 账本 R0 行请使用 `manifest.json` 的 **`test_metrics`**（最终锁定测试集成绩），不要混入 val 指标：Accuracy 0.949313、spam_precision 0.939266、spam_recall 0.976505、spam_f1 0.957523、normal_fpr 0.089027、TN 440、FP 43、FN 16、TP 665、threshold 0.5、latency_ms 0.3032、model_sha256 `60ee3954…15141`、config_path `configs/model_v001.json`、code_commit `8bf1a81bc4083e0a3db393ce4616f5fb3906e5c8`、evidence_path `results/model_v001/manifest.json`。
- R1–R3 主动/随机对照按重新分配方案**本轮未做**，不能编造或填“已做”；报告中保留“未做/不纳入本次”。
- 报告可引用本文件、`manifest.json` 和 `results/model_v001/val_config_comparison.csv`；数字请以 `manifest.json` 为准并自行复算。
