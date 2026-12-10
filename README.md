# 书桥 BookBridge

本地运行的中文长文本翻译应用。上传 TXT 或粘贴书稿，约定人名与术语，阅读、校订并下载英文译稿；支持暂停、继续和断点恢复。

![翻译工作台](docs/images/workspace.png)

当前版本 **0.2.1**。仓库包含源码、依赖配置、自编测试样例和精简验证报告，**不包含模型权重、venv、数据库、用户书稿或运行日志**。模型需单独下载，或复用已有兼容服务。

源码仓库：[cx1628555321/bookbridge-agent](https://github.com/cx1628555321/bookbridge-agent)。

```bash
git clone https://github.com/cx1628555321/bookbridge-agent.git
cd bookbridge-agent
```

## 设计架构

书桥采用“浏览器工作台 + 应用服务 + 独立模型服务”的单机架构。FastAPI 校验并切分书稿，SQLite 保存任务与译稿；应用进程内的单队列 Worker 驱动 LangGraph，依次完成翻译、规则检查和至多一次修复，再通过 HTTP 调用 vLLM。默认模型在单卡 RTX 3090 上运行，应用环境与 GPU 推理环境分离。

完整的组件/部署图、执行时序、模块与代码导航、数据关系、技术取舍、上下文策略及恢复边界见 **[架构与设计决策](docs/architecture.md)**。阅读代码或评审实现时可从这里开始。

## 目录

```text
bookbridge-agent/
├── bookbridge/              # 翻译 Agent、API、数据库和前台静态页面
├── scripts/                 # 启停、下载模型、检查环境及提交范围
├── requirements/            # 应用、开发、推理和下载依赖
├── tests/                   # 单元测试；browser/ 界面测试；live/ 真机测试
├── examples/                # 中文样章、术语表、API 请求样例
├── docs/                    # 需求、架构、模型、运维及验收说明
├── reports/                 # 已核对的精简验证记录，不保存私人书稿
├── .env.example             # 配置模板，复制成 .env 后修改
└── pyproject.toml           # Python 包配置

# 以下目录使用时生成，不进入 Git：
models/Qwen3-4B/             # 单独下载的模型与分词器
.venv/                      # 应用/测试 Python 环境
.venv-model/                # 可选：本机 GPU 推理环境
runtime/data/               # 任务、译稿与进度数据库
runtime/logs/               # 应用和模型日志
runtime/processes/          # 本项目自有后台进程信息
runtime/reports/            # 新的测试结果和下载记录
runtime/archive/            # 既有原始试跑记录的本地归档
```

## 环境要求

- 推荐 **Python 3.12**。已验证 Linux x86_64 / Python 3.12，以及 macOS arm64 / Python 3.13 的应用和测试路径。
- 应用可以连接已有的 OpenAI 兼容推理服务，本身无需安装 PyTorch 或使用 GPU。
- 自行部署模型时使用 Linux、NVIDIA GPU 和兼容 CUDA 驱动；本项目实跑设备为单卡 RTX 3090 24 GiB，vLLM 0.11.0、PyTorch 2.8.0、Transformers 4.56.1。

所有命令从项目根目录执行。Windows 未验证。

## 方式一：连接已有模型服务

已有模型服务时，只需安装应用依赖：

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements/app.lock
cp .env.example .env
```

在 `.env` 中填写实际端点和服务返回的模型名，例如：

```dotenv
BOOKBRIDGE_MODEL_URL=http://127.0.0.1:18080/v1
BOOKBRIDGE_MODEL=gaac-qwen3-4b
BOOKBRIDGE_CONTEXT_WINDOW=4096
```

确认推理服务能返回该模型，再启动应用：

```bash
curl --fail http://127.0.0.1:18080/v1/models
bash scripts/run_app.sh
```

打开 **http://127.0.0.1:18088**。前台运行用 `Ctrl-C` 停止。不要重复向 `BOOKBRIDGE_MODEL_URL` 末尾添加 `/v1`。

## 方式二：下载并部署本地模型

默认模型为 **Qwen/Qwen3-4B**，官方下载地址：[Hugging Face 模型页](https://huggingface.co/Qwen/Qwen3-4B)、[文件下载列表](https://huggingface.co/Qwen/Qwen3-4B/tree/main)。本仓不重新分发权重，使用模型时遵守其 Apache-2.0 许可和模型卡约定。

下载后的默认目录是项目根目录下的 **`models/Qwen3-4B/`**，其中应包含 `config.json`、分词器文件、`model.safetensors.index.json` 和权重分片。该目录已被 Git 排除。

如果已有可用的推理 Python 环境和权重，直接在 `.env` 中设置它们的绝对路径，跳过新建与下载；不要覆盖共享环境。新机器可以按以下步骤建立独立环境：

```bash
python3.12 -m venv .venv-model
.venv-model/bin/python -m pip install -r requirements/inference.txt
.venv-model/bin/python scripts/download_model.py
```

下载脚本先将 `main` 解析为具体 commit，再下载该版本，并把版本信息写到 `runtime/reports/model-download.json`。也可以指定版本或目录：

```bash
.venv-model/bin/python scripts/download_model.py \
  --revision YOUR_MODEL_COMMIT --output models/Qwen3-4B
```

`.env.example` 已给出项目内的默认路径；使用外部现有环境时修改为实际绝对路径：

```dotenv
BOOKBRIDGE_MODEL_PYTHON=.venv-model/bin/python
BOOKBRIDGE_MODEL_PATH=models/Qwen3-4B
BOOKBRIDGE_MODEL_PORT=18080
```

然后使用应用环境中的进程管理器启动模型：

```bash
.venv/bin/python scripts/manage_services.py model start
tail -n 30 runtime/logs/model.log
curl --fail http://127.0.0.1:18080/v1/models
bash scripts/run_app.sh
```

`start` 只表示创建了进程，需等 `/v1/models` 就绪后再翻译。当前 3090 部署复用了既有环境和权重；本轮没有重新下载约 8 GB 权重或完整重建 GPU 环境。`requirements/inference.txt` 固定直接依赖，**不是完整的 GPU 环境锁文件**。模型版本与已实测文件摘要见[模型说明](docs/model.md)。

## 后台运行与配置

```bash
.venv/bin/python scripts/manage_services.py app start
.venv/bin/python scripts/manage_services.py app status
.venv/bin/python scripts/manage_services.py app stop
```

模型对应使用 `model start`、`model status`、`model stop`。管理器只停止与本项目记录相匹配的自有进程，不接管其他服务。启动脚本自动读取 `.env`；已有 shell 环境变量优先。配置使用 `KEY=value`，含空格的值用引号包住，路径可写绝对路径或相对于项目根目录的路径，不支持 shell 变量展开。

| 配置 | 默认值/含义 |
| --- | --- |
| `BOOKBRIDGE_MODEL_URL` | `http://127.0.0.1:18080/v1`，推理 API |
| `BOOKBRIDGE_MODEL` | `gaac-qwen3-4b`，必须与 `/v1/models` 一致 |
| `BOOKBRIDGE_CONTEXT_WINDOW` | `4096`，必须与引擎实际窗口一致 |
| `BOOKBRIDGE_DATA_DIR` | `./runtime/data`，译稿和进度存储 |
| `BOOKBRIDGE_HOST` / `BOOKBRIDGE_PORT` | `127.0.0.1` / `18088` |
| `BOOKBRIDGE_MODEL_API_KEY` | 仅受保护的模型端点需要；不提交真实值 |

应用和模型的健康检查是两件事：`/api/health` 中 `worker=true` 且 `model.ready=true` 才能执行翻译。机器可读接口定义为 `/openapi.json`。

从个人电脑访问远端部署时：

```bash
ssh -N -L 18088:127.0.0.1:18088 YOUR_3090_HOST
```

再打开本地浏览器。默认没有账号系统，适用于本机或受控 SSH 通道。

## 翻译与样例

1. 上传 `.txt` / `.text`，或粘贴中文原文；支持 UTF-8、UTF-8 BOM、GB18030，最多 100 万字符、8 MiB 文件。
2. 选择译文风格。需要固定人名、地名时，展开“专名与术语”，每行填写 `原文 = 译文`。
3. 点击“开始翻译”。可暂停/继续；关闭页面后后台继续工作，应用重启后可从已保存进度继续。
4. 对照原文校订，保存修改，下载译文 TXT 或双语 Markdown。已有译稿可归档并恢复。

可直接上传 [examples/chinese_book.txt](examples/chinese_book.txt)，术语见 [examples/glossary.json](examples/glossary.json)。API 样例：

```bash
curl --fail http://127.0.0.1:18088/api/jobs \
  -H 'Content-Type: application/json' \
  --data-binary @examples/translation_request.json
```

返回的任务 ID 可用于 `GET /api/jobs/{id}`。完成状态只表示译稿已生成，自动检查不能证明翻译准确；正式使用前需人工通读。

## 测试与提交检查

```bash
.venv/bin/python -m pip install -r requirements/dev.lock
.venv/bin/python -m pytest -q --junitxml=runtime/reports/unit-tests.xml
.venv/bin/python -m playwright install chromium
.venv/bin/python tests/browser/check_ui.py
```

浏览器测试使用明确标记的模拟推理服务，不消耗 GPU；真实模型试跑见[测试说明](tests/README.md)。新报告只写 `runtime/reports/`，精简的已核对记录保存在 [reports/](reports/)。

提交前检查**暂存区实际内容**，即使误用 `git add -f` 加入权重也会报错：

检查同时拒绝本地运行目录、真实配置和超过 1 MiB 的单个文件；当前样例与截图均低于此阈值。

公开报告还会检查个人绝对路径、测试主机名、非回环 IPv4 和进程号。测试原始结果先留在 `runtime/`，分享前匿名化：

```bash
.venv/bin/python scripts/anonymize_report.py runtime/reports/unit-tests.xml \
  runtime/reports/unit-tests-anonymous.xml
```

只把经过检查的匿名报告加入 `reports/`。仓库历史已做环境元数据匿名化，历史基线以版本标签定位；同名远程仓库已重建，6 个原始提交 ID 均无法拉取，见[验证记录](reports/current/recreated-repository-check.json)。已有旧副本应重新克隆，避免合并或推入旧历史。第三方已保存的副本不在本次验证范围内。

```bash
git add .
.venv/bin/python scripts/check_repository.py --staged
git diff --cached --stat
```

分享源码包时使用 Git 已提交版本导出，避免直接压缩整个开发目录：

```bash
mkdir -p runtime
git archive --format=zip --output=runtime/bookbridge-source.zip HEAD
```

## 进一步说明

| 内容 | 文档 |
| --- | --- |
| 目标、范围与验收条件 | [需求](docs/requirements.md) |
| LangGraph、重试、恢复与质量检查 | [架构](docs/architecture.md) |
| 模型基线、文件摘要与下载条件 | [模型说明](docs/model.md) |
| 备份、离线安装与旧目录迁移 | [运维说明](docs/operations.md) |
| 已完成检查、未决事项与审核状态 | [验收记录](docs/acceptance.md) |

当前为 **L0 工程稿**，人工语义验收和正式发布签核待确认。当前范围不包含 PDF/EPUB/OCR、多用户服务、深度推理优化或 GAAC 提交适配。
