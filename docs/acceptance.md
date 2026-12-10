# 0.1.0 验收记录

记录日期：2026-12-10（Asia/Shanghai）。版本：0.1.0；成熟度：**L0 工程草稿**。已完成应用开发和单卡实跑，未取得人工通读、具名负责人签核或独立发布复核，因此不标 L1/L2，不作为正式比赛结果。

使用者按 README 启动应用、上传自有中文 TXT、复核译稿后导出。开发侧由 Codex 实际执行下述测试；设备使用者/人工翻译审阅者/发布负责人均待确认。通过条件以[需求矩阵 R01–R12](requirements.md)为准。

## 基线与环境

- 应用：本文件所在 Git 提交的 0.1.0 源码，依赖固定于 `requirements.lock` / `requirements-dev.lock`。开发机 macOS arm64 / Python 3.13；3090 服务器 Linux x86_64 / Python 3.12.3。[开发环境](../artifacts/local-environment.json)、[远端应用环境](../artifacts/agent-environment.json)。
- 模型：既有 Qwen3-4B BF16，vLLM 0.11.0、torch 2.8.0、transformers 4.56.1；RTX 3090 24,576 MiB，驱动 590.48.01。[推理环境](../artifacts/inference-environment.json)、[模型与分词器逐文件 SHA-256](../artifacts/model-manifest.json)。
- 部署：`/path/to/bookbridge-agent`；应用和模型分别监听回环端口 18088/18080，默认单 Worker、顺序生成；没有改动既有推理 Python 环境、模型权重或其他已有服务。
- 真实短样章和长负载试跑早于最终请求体限额/前台重连修复。实际执行源码已保存为 [trial-code-20261210.tar.gz](../artifacts/trial-code-20261210.tar.gz)，[文件清单与摘要](../artifacts/trial-code-manifest.json)标明边界。最终版本另跑上传与模型调用检查，不把旧快照冒充最终完整源码。

## 已完成的自动检查

| 检查 | 实际命令/方法 | 结果及原始证据 |
| --- | --- | --- |
| 开发机后端与 Agent | `.venv/bin/python -m pytest -q --junitxml=artifacts/unit-tests.xml` | 41 项通过；[JUnit](../artifacts/unit-tests.xml)。含 100 万字符无损切分、编码、上传限额、跨站修改拒绝、图修复、连接重试、持久化、暂停/取消、重启、用量缺失及导出 |
| 远端后端与 Agent | 同一 pytest 命令，输出 `artifacts/remote-unit-tests.xml` | 最终轮 41 项全部通过；[远端 JUnit](../artifacts/remote-unit-tests.xml) |
| 浏览器完整工程流程 | `.venv/bin/python tests/browser_smoke.py` | 13 项通过，无 JS 异常；[原始记录](../artifacts/browser-results.json)。模型为 loopback 模拟服务，不是 GPU 或语言质量实测 |
| 界面尺寸与截图 | Chromium，1440×1100 桌面、390×844 手机 | [桌面](../artifacts/ui-desktop.png)、[手机](../artifacts/ui-mobile.png)、[译稿页](../artifacts/ui-job.png)；自动检查手机无横向溢出，Codex 实际查看桌面和手机截图 |
| 真实界面 | 本机 Chromium 经 SSH 转发访问远端应用，实际 TXT 上传、暂停队列任务、刷新、继续、读取译文与下载 | 9 项检查通过，无 JS 异常；[原始记录](../artifacts/live-browser-results.json)、[任务原始工件](../artifacts/live-browser-job.json)、[真实译稿截图](../artifacts/ui-real-upload.png) |
| 依赖与打包 | `pip check`、`node --check bookbridge/static/app.js`、`pip wheel . --no-deps` | 已通过；[打包记录与 wheel 摘要](../artifacts/build-check.json)，wheel 包含全部前端静态资源。wheel 本体保存在忽略的 private 目录 |
| 最终部署核对 | 重启到最终代码后，通过真实浏览器粘贴新样稿、调用真实模型，并逐文件比较远端应用源码 | [最终真实试跑](../artifacts/final-smoke/summary.json)、[原始工件](../artifacts/final-smoke/job.json)、[源码摘要与健康检查](../artifacts/deployment-check.json)；最终代码与开发副本逐字节一致 |

浏览器工程检查覆盖粘贴、章节预览、TXT 上传、LangGraph 经 HTTP 适配器执行、刷新、校订、双语下载、服务重启、断网自动恢复、过期任务引用恢复及删除。百万字仅验证分块覆盖，不代表完成过百万字模型翻译。

## 真实 3090 试跑

模型均为同一张 RTX 3090 上的真实 Qwen3-4B，应用并发 1；没有做框架、模型或优化前后比较，也没有正式评分。以下耗时是功能试跑总时长，不是吞吐/延迟基准。

| 负载 | 实际结果 | 原始证据 |
| --- | --- | --- |
| 仓内自编样章，773 字、3 章，分块上限 400 字 | 3/3 段已生成；状态 completed_with_warnings；3 段有待核对项；6 次生成调用，原生输入 2,329 token、输出 1,216 token，未知用量 0 次；脚本全程 21.028 秒 | [摘要](../artifacts/real-trial-01/summary.json)、[原生任务与逐调用记录](../artifacts/real-trial-01/json.json)、[双语工件](../artifacts/real-trial-01/bilingual.md) |
| 自编样章重复 12 轮并重编号，9,325 字、36 段，分块上限 400 字 | 36/36 段已生成；状态 completed_with_warnings；34 段有待核对项；70 次生成调用，原生输入 28,347 token、输出 14,435 token，未知用量 0 次；含暂停/应用重启共 229.011 秒 | [摘要](../artifacts/long-trial-01/summary.json)、[暂停时原始快照](../artifacts/long-trial-01/before-restart.json)、[最终原始工件](../artifacts/long-trial-01/json.json)、[双语文本](../artifacts/long-trial-01/bilingual.md) |

Token 数为各表行所属任务全部原生调用分别求和，分母是表中所列调用数，包含语义修复；没有把重试删除或把未知用量填零。日期使用原始 UTC 时间记录，需要时换算为本地时间。长负载的源文本属于**重复合成负载**，模型推理为**真机实测**，不是自然长书的语言质量实验。

长负载实际核对了五项：翻译中暂停先提交当前片段、真实停止/启动自有应用后保留进度、全文片段拼接覆盖全部 9,325 字、继续时未重复已提交片段的调用、每次生成保留原生用量。检查由 `scripts/live_acceptance.py` 执行，命令见[运行手册](operations.md)。

## 发现与适用边界

1. 已观察到数字规则误报：`4月` 译成 `April`、`3` 译成 `three` 后，字符匹配会提示数字缺失；模型也可能改变段落。疑点真实保留，没有宣称 36/36 为人工质量验收通过。
2. 文学忠实度、代词、专名、长距离一致性和提示注入抵抗能力没有人工完整验收；日文目标待实测，三种风格没有比较实验。请实际通读机器译稿。
3. 单账号本地工作台，无公开部署认证。暂停/取消需等待当前片段图结束；模型超时与重试可能延长等待。传输重试的超时调用即使没有收到响应，也可能已经在模型端消耗用量，保留未知。
4. 已验证约九千字重复负载，未验证自然整本长书、百万字端到端生成、断电/磁盘满、全天持续运行、跨平台 SQLite 迁移或多用户并发。备份/介质级删除尚未实测。
5. 没有深度推理优化，没有推理性能排名，没有 GAAC Runner、路由注入、提交清单和评分适配。正式规范以原 GAAC 入口为准。

## 审核与交付状态

- 实际人工修改/复核：无人工审稿或签核记录；用户提供了 SSH 连接信息，不将其视为审核签名。
- AI 执行：Codex 编写实现、执行测试、查看截图和核对原生证据；不把这些操作写成人工复核。
- L1 所需人工全文通读署名：待确认。L2 所需具名负责人、发布签核：待确认。独立读者/独立 AI 会话仅凭产出物复述“使用者做什么、谁验证、凭什么通过”：**未验证**；本轮未公开发布，未代填该检查。
- 唯一现行入口：[README](../README.md)，本文件为验收现行记录；历史试跑快照有明确边界，不替代当前代码。
- GitHub：仅准备个人仓源码与本地版本，未创建或推送远端仓库。最终源码版本由 Git 提交定位；部署副本与开发副本在交付时核对。
