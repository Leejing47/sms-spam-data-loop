# 成员三服务演示证据

2026-12-22 使用 Python 3.10、本机 HTTP 服务及 Playwright CLI，输入合成短信“普通课程通知，请明天到教室领取优惠券”。此文本故意包含演示规则中的“优惠券”，模拟一条误报，不属于真实用户反馈或模型评估样本。

| 步骤 | 实际观察 | 截图 |
|---|---|---|
| 预测 | 返回垃圾、概率 0.8、版本 demo-v1；页面标明演示规则 | [预测](../output/playwright/01_prediction.png) |
| 反馈与队列 | 提交 false_alarm、修正标签 0；队列显示一条待复核记录，次数 1 | [反馈与队列](../output/playwright/02_feedback_queue.png) |
| CSV 导出预览 | 页面通过 `/api/feedback/export` 读取 CSV，显示表头及上述合成样本 | [CSV 预览](../output/playwright/03_csv_export_preview.png) |

这些早期截图只能证明 `demo-v1` 的页面流程，不能作为真实模型效果或真实反馈批次。按轮次导出和冲突明细已使用合成数据通过命令验证。成员一随后交付正式模型；正式接入与切换、回滚的实测证据见 [model_v001 接入记录](MODEL_V001_INTEGRATION.md)。

复演：在仓库根目录运行 `python -m app.service`，打开 http://127.0.0.1:8000；只使用合成短信。正式导出使用 `python -m app.export_round --round R1`，生成的两个 CSV 和 manifest 只私下交成员一。
