# 书桥 BookBridge

单卡、本地运行的中文电子书翻译 Agent。上传 TXT 或粘贴长文本，在浏览器中查看分段译稿、维护术语、暂停续跑、人工校订，并导出译文与双语文本。

**版本：0.2.0；成熟度：L0 工程草稿。** 已部署于单卡 RTX 3090，自动化验证不代替人工签核；实际试跑和翻译质量状态见[验收记录](docs/acceptance.md)。本仓是独立应用，GAAC 的 Runner、提交清单和正式评测适配留待后续。

## 先看这三件事

1. 使用者要做什么：启动已有的兼容模型服务和本应用，上传自有中文 TXT，以术语表约束译法，核对疑点后下载译稿。
2. 谁来验证：开发侧执行仓内自动化测试；设备使用者按[运行手册](docs/operations.md)验证 3090 启停；实际通读译稿的人工审阅者确认语义、文风及可用性。具名负责人、人工审阅者均待确认。
3. 凭什么通过：按[需求与验收矩阵](docs/requirements.md)验证功能、恢复和导出，以原始测试记录为证据。工程测试和人工翻译验收分别记录，不生成 GAAC 成绩。

## 快速启动

需要 Linux 或 macOS、Python 3.10+；浏览器支持 ES2022。应用本身不依赖 GPU；真实翻译通过已有 vLLM 服务访问单卡 RTX 3090 上的 Qwen3-4B。锁文件已在 Python 3.13/macOS 和 Python 3.12/Linux x86_64 安装并验证；Python 3.10/3.11 未验证。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
cp .env.example .env
# 修改 .env 中的模型 URL、模型名称及上下文长度，与现有服务保持一致。
bash scripts/serve.sh
```

浏览器访问 **http://127.0.0.1:18088**。健康检查：`GET /api/health`；机器可读接口定义：`/openapi.json`。健康响应分别报告应用和模型状态；应用可用不代表模型就绪。页面不依赖外部 CDN，现有推理环境与模型不会被应用安装命令修改。

在远端使用时推荐只绑定回环地址，通过 SSH 转发访问，具体命令见[运行手册](docs/operations.md)。默认没有账号系统，定位为单使用者本地工作台。

## 能力与边界

- 输入：`.txt` / `.text` 文件或粘贴文本；UTF-8、UTF-8 BOM、GB18030；最多 100 万 Unicode 字符、8 MiB 文件。行尾标准化为 LF，之后分块按位置无损覆盖原文。
- 翻译：产品界面提供中文 → 英文及三种译文风格：忠实自然、文学表达、清晰易读。原有日文 API 路径保留，未实测的语言入口不在产品界面显示。
- 工作流：章节/段落规划 → 有限上下文和用户术语 → 逐段翻译 → 规则检查 → 至多一次语义修复 → 持久化；一个 GPU 工作队列顺序处理任务。
- 恢复：SQLite 保存原文、译文、状态、事件和调用记录；关闭页面后继续执行；服务中断后暂停，用户继续时跳过已提交片段。
- 复核：提示数字、术语、段落和异常长度；拦截空白、截断、大量未翻译内容和明显重复。规则是启发式，不能证明语义忠实。任务完成仍需人工审阅。
- 产品界面：上传/粘贴、翻译偏好、原文对照校订和下载；不显示分块参数、调用/Token 指标、时间线或 JSON/JSONL 调试导出。专名与术语、校对建议可按需展开。
- 导出：界面提供纯译文 TXT、双语 Markdown。工程取证仍可通过原有 API 导出项目 JSON 和原生模型调用 JSONL。未完成导出明确标记；失败候选不混入完成译稿。
- 译稿整理：支持归档与恢复；升级前由 Codex 生成的四份测试译稿移入归档，原文、译文和调用记录保留。

本版不处理 PDF/EPUB/OCR、富文本版式、全文检索记忆、外部工具执行、多账号、互联网公开服务或推理深度优化。前后文只保留上一片段末尾最多 240 字；长距离专有词一致性依赖人工术语表。

## 文档与证据入口

| 内容 | 现行来源 |
| --- | --- |
| 需求、范围、验收口径 | [docs/requirements.md](docs/requirements.md) |
| 架构与 harness 取舍 | [docs/architecture.md](docs/architecture.md) |
| 模型介绍、参数、来源 | [docs/model.md](docs/model.md) |
| 安装、模型复用、启停、备份 | [docs/operations.md](docs/operations.md) |
| 实际验收结果、已知问题、审核状态 | [docs/acceptance.md](docs/acceptance.md) |
| 版本变更 | [CHANGELOG.md](CHANGELOG.md) |
| 自编验证文本 | [examples/star-river.txt](examples/star-river.txt) |
| 自动化原始证据 | [artifacts/](artifacts/) |

## 开发验证

```bash
.venv/bin/python -m pip install -r requirements-dev.lock
.venv/bin/python -m pytest -q --junitxml=artifacts/ui-0.2.0/unit-tests.xml
.venv/bin/python -m playwright install chromium
.venv/bin/python tests/browser_smoke.py
node --check bookbridge/static/app.js
```

浏览器脚本使用临时目录和明确标识的模拟模型端点，结束后清理自有进程。测试结果不构成 GPU 实测或翻译质量证明。真实模型功能试跑使用：

```bash
.venv/bin/python scripts/smoke_real.py --out artifacts/private/real-trial-01
```

`data/`、`.env`、运行日志和真实试跑默认不进入 Git。对外分享项目 JSON 前检查其中的原文和译文。计划后续提交至 `cx1628555321` 的个人 GitHub 仓库；当前不创建或推送远端仓库。
