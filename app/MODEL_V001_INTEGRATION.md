# model_v001 服务接入验证

验证日期：2026-12-23。模型由成员一在 `work/member1` 提供；本记录只使用合成短信进行成员三本机服务验证，不重复训练或评估测试集。

## 交接与验收依据

| 项目 | 核对结果 |
|---|---|
| 数据版本 / 模型版本 | `data_v001` / `model_v001` |
| 模型包 | 私下收到 `model_v001_给成员三.zip`；SHA256 `3e89a0e13a2be1204c38a3de4668ea4c28d3a538aebc75afdd880dfd831e7197` |
| 模型文件 | 本地 `models/model_v001.joblib`；SHA256 `60ee3954d6371ec74aea5f5790557ed2fa13e74ca4fe77bad7b9d36f7dd15141`，与 manifest 一致 |
| 公开证据 | `work/member1` 提交 `564a175` 中的 `results/model_v001/manifest.json` 与 `acceptance.json`；后者 `decision=pass`，模型 SHA256 与 manifest 一致。ZIP 内两份记录的 JSON 内容与 GitHub 相同 |
| 模型环境 | 本机隔离环境 Python 3.10.11、scikit-learn 1.5.2、joblib 1.4.2、numpy 2.2.5、scipy 1.15.3、threadpoolctl 3.5.0。Python 与训练环境 3.10.22 仅补丁号不同；其余依赖版本一致 |

本地 `feedback/models.json` 已登记 `approved=true`，`test_evidence=work/member1:results/model_v001/manifest.json`，当前服务版本切回 `model_v001`。模型文件、注册文件和反馈数据库都由 `.gitignore` 排除，未提交 Git。

## 实际验证

`app.model_smoke` 退出码 0；校验模型 SHA256、版本、`classes_` 含整数 1 及概率范围。合成短信结果：

| 文本 | label | spam_probability | model_version |
|---|---:|---:|---|
| 明天下午三点在教室讨论课程作业。 | 1 | 0.726188 | model_v001 |
| 恭喜抽中限时大奖，立即领取专属礼包！ | 1 | 0.678550 | model_v001 |
| 今晚食堂二楼有夜宵，凭校园卡购买。 | 0 | 0.446596 | model_v001 |

第一条是合成的正常通知，被模型判为垃圾，可用于演示误报反馈。它不是锁定测试集样本，也不代表整体误报率。

服务函数验证：`demo-v1 → model_v001 → demo-v1 → model_v001` 切换成功。实际 HTTP 请求 `GET /api/models`、`POST /api/predict`、`POST /api/models/rollback`、`POST /api/models/switch` 均返回 200；API 预测的第三条概率为 `0.446595848588316`，返回 `demo=false`，回滚和再次切换均成功。演示反馈及导出逻辑未修改。

浏览器页面复演也已完成：输入第一条合成短信后显示“垃圾 · 垃圾概率 72.6% · 版本 model_v001”；点击“回滚”后显示 `demo-v1`，再次选择 `model_v001` 并切换成功。在正式模型下提交该短信的 `false_alarm`、修正标签 `0`，队列出现一条 `model_v001` 待复核记录。截图：[预测](../output/playwright/04_model_v001_prediction.png)、[回滚](../output/playwright/05_model_rollback.png)、[再次切换](../output/playwright/06_model_switch_back.png)、[反馈队列](../output/playwright/07_model_v001_feedback.png)。本机反馈数据库包含演示样本，不能作为真实反馈批次提交给成员一。

## 时延口径

本机 Windows 版本 `10.0.26300`，处理器标识 `AMD64 Family 25 Model 117 Stepping 2`，16 个逻辑 CPU。预热 3 次后，对单条合成短信执行 30 次 `Pipeline.predict_proba([text])`；**只计纯模型推理，不计 HTTP、磁盘读取或每次加载 joblib**。该次运行平均 `0.6633 ms`，中位 `0.6718 ms`。计时有波动，不将它解释为服务端到端延迟；成员一 manifest 中的时延是在另一台环境下测得。

运行命令：

```powershell
& 'feedback\.venv\Scripts\python.exe' -m app.model_smoke --manifest feedback/model_v001_manifest.json --model models/model_v001.joblib
```

本机 `feedback/.venv/`、`feedback/model_v001_manifest.json` 等验证材料只在本地保存。报告中的锁定测试集指标应引用成员一的公开 manifest，并由成员四独立复算；本记录只证明模型在服务中可加载、预测和切换。
