# 运行与维护

版本 0.2.0 / L0。前提：单卡机器 Linux、可读的现有模型/推理环境、可用 SSH；应用 Python 3.10+。默认端口为模型 18080、应用 18088，均绑定 127.0.0.1。以下是待目标环境核对的运行步骤；已执行项仅见[验收记录](acceptance.md)。

## 目录和安装

在单卡机器**已有工作目录**下新建 `bookbridge-agent`，不要覆盖现有实验；同步本仓源码时排除 `.venv`、`.env`、`data`、`logs`、`.runtime`、`artifacts/private`。不要使用带删除选项的同步命令覆盖未知文件。

```bash
cd /your/workdir
mkdir bookbridge-agent
cd bookbridge-agent
# 将源码同步到这里，或后续从个人 GitHub 仓克隆。
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
cp .env.example .env
```

在 `.env` 中填写实际服务 URL、模型名及模型窗口。模型路径和推理 Python 只在需要新启动推理服务时使用：

```bash
BOOKBRIDGE_MODEL_URL=http://127.0.0.1:18080/v1
BOOKBRIDGE_MODEL=gaac-qwen3-4b
BOOKBRIDGE_MODEL_PYTHON=/existing/inference/.venv/bin/python
BOOKBRIDGE_MODEL_PATH=/existing/checkpoints/Qwen3-4B
```

不要将真实密钥或机器地址写入共享仓库。已有模型服务需要密钥时设置 `BOOKBRIDGE_MODEL_API_KEY`，不要在命令行或日志打印它。

本次 3090 系统 Python 缺少 ensurepip，且直接访问 PyPI 出现 TLS 连接中断；没有安装系统包。实际使用 `python3 -m venv --without-pip .venv` 等价的独立解释器环境，在个人电脑按 `requirements.lock` 下载 CPython 3.12 / Linux x86_64 wheels 后离线安装。wheel 目录和 pip 引导包保存在远端忽略的 `.runtime/`，可按下面的实际命令重装：

```bash
PYTHONPATH=.runtime/bootstrap/pip-26.3-py3-none-any.whl .venv/bin/python -m pip install \
  --no-index --find-links .runtime/bootstrap --find-links .runtime/wheels \
  pip -r requirements.lock
```

准备 wheel 目录的命令在有网络的电脑执行（本轮开发机已执行）；这是当前 x86_64 / Python 3.12 的安装条件，不能直接用于其他架构：

```bash
python3 -m pip download -r requirements.lock --platform manylinux2014_x86_64 \
  --platform manylinux_2_28_x86_64 --python-version 312 --implementation cp \
  --abi cp312 --only-binary=:all: -d .runtime/wheels
python3 -m pip download --no-deps --only-binary=:all: pip==26.3 -d .runtime/bootstrap
```

## 盘点和模型服务

```bash
nvidia-smi
curl --fail http://127.0.0.1:18080/v1/models
.venv/bin/python scripts/inventory.py
```

如果已有期望模型就复用，核对它的上下文配置。若 GPU 空闲且没有现成服务，加载 `.env` 后用本项目的独立进程管理器启动：

```bash
set -a
source .env
set +a
.venv/bin/python scripts/services.py model start
tail -n 50 logs/model.log
curl --fail http://127.0.0.1:18080/v1/models
```

`start` 只表示已创建进程，加载权重需要时间，必须继续检查日志和 `/v1/models`；不承诺固定启动时间。端口已有响应时不创建、不接管进程。模型启动失败时检查显存、现有进程、CUDA 和引擎版本，不修改共享环境来尝试深度优化。服务地址有鉴权时，此管理器的探针未提供鉴权，需要自行检查已有服务。

## 应用启动、访问与停止

前台调试：`bash scripts/serve.sh`，用 Ctrl-C 停止。持久后台运行可以加载 `.env` 后执行：

```bash
.venv/bin/python scripts/services.py app start
curl --fail http://127.0.0.1:18088/api/health
.venv/bin/python scripts/services.py app status
.venv/bin/python scripts/services.py app stop
```

API 健康响应中 `worker=true` 且 `model.ready=true` 才能实际执行翻译。应用不可用或模型离线时，不把服务探针返回 HTTP 200 当作模型就绪。模型未就绪仍可建立任务，工作队列尝试连接后会失败并保留任务，恢复服务后点击重试。

从个人电脑访问远端时，使用已经验证可用的 SSH 别名：

```bash
ssh -N -L 18088:127.0.0.1:18088 YOUR_3090_HOST
```

随后打开 http://127.0.0.1:18088。如果本地端口被占用，可以把左侧本地端口换成 18089。不要把远端回环地址误当成个人电脑可以直接访问的 URL。

模型只有确实由本项目创建时才可由下面命令停止：

```bash
.venv/bin/python scripts/services.py model status
.venv/bin/python scripts/services.py model stop
```

管理器核对 PID 与进程启动标识，只向匹配的自有进程组发送 SIGTERM；不强杀其他进程，不停止被复用的服务。同一 `data` 目录只运行一个 Uvicorn worker；禁止 `--workers 2`。`services.py` 本身不读取 `.env`，应先加载它；`serve.sh` 会自动加载。

## 使用与故障恢复

建立任务后浏览器可关闭，服务端继续执行。暂停/取消等当前片段处理完成后生效；当前片段可能经历检查和一次修复。超时默认每次生成请求 180 秒，临时网络故障最多 3 次尝试，因此暂停不是即时停止按钮。

服务关闭时尽量使用 SIGTERM，当前未提交片段会在继续时重新生成；异常退出后重启会将原 running 任务设为 paused，不重复已落盘片段。失败任务点击“继续翻译”。质量硬错误保留候选，不能作为完整译稿导出；可在停止状态人工校订候选，随后继续。

如果提示上下文不足，核对 `BOOKBRIDGE_CONTEXT_WINDOW` 与引擎配置、缩小新任务分块或精简术语。现有任务设置不可修改，可导出 JSON 保留记录后新建。单片段最多命中 12 条术语，超出会显式失败，不静默舍弃译法。

应用没有用户认证，只用于本机或受控 SSH 通道。默认不启用外部追踪；如果运行环境原先配置 LangSmith，请设置 `LANGSMITH_TRACING=false`、`LANGCHAIN_TRACING_V2=false`。不要将无认证端口直接暴露到互联网。

## 备份、清理和真实试跑

暂停任务、停止应用后备份整个 `data/` 目录；运行中不要只复制主 sqlite 文件而忽略 WAL。恢复时还原整个目录再启动，检查任务和导出。删除任务会删除数据库中的原文、译文、调用和事件，但不保证存储介质级安全擦除。

```bash
.venv/bin/python scripts/smoke_real.py --out artifacts/private/real-trial-01
```

此脚本仅使用仓内自编短书，不上传第三方图书；保存原始译文、原生调用、健康信息和试跑结果，不自动评判语义质量。输出目录必须全新，避免覆盖旧证据。真实长书、大负载、长时间稳定性仍须单独验证，不从短样章外推。

另有 `scripts/live_acceptance.py`，在通过 SSH 连接的真实模型上构造重复自编样章负载，实际暂停、停止/启动本项目应用、继续并核对已提交片段没有重复生成。只停止本项目自有应用，不停止推理服务。该脚本当前面向默认 `.env` 设置；自定义端口或数据目录时需要使远端启动环境与原配置一致。

```bash
.venv/bin/python scripts/live_acceptance.py --ssh-host YOUR_3090_HOST \
  --remote-dir /your/workdir/bookbridge-agent --repetitions 12 \
  --out artifacts/private/long-trial-01
```

提交到个人 GitHub 前检查 `git status --short` 和暂存差异：只提交源码、文档、锁文件及明确的自编测试证据；不提交 `.env`、用户书稿、模型权重、私有日志或连接凭据。后续 GAAC 适配另行实施。

## 0.2.0 升级与产品界面

升级前用 SQLite backup API 备份运行中的数据库；本次备份位于 `.runtime/backups/before-ui-0.2.0.sqlite3`，默认不进 Git。首次启动自动补充归档列，正常未归档数据默认值为 0。归档是可恢复的整理操作，不等于删除。

用户从侧栏“已归档”查看归档译稿，打开后点击“移回我的译稿”恢复。内部记录通过 `GET /api/jobs/{id}/export?format=json` 或 `format=calls` 取证；这些入口不在产品页面展示。当前浏览器验证结果写入 `artifacts/ui-0.2.0/`，0.1.0 证据仍保留在原路径。
