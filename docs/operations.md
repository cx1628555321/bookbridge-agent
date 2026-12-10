# 运行、备份与目录迁移

适用版本 0.2.1；Linux/macOS 单机、一个 Uvicorn worker。安装、模型地址和基本用法以[README](../README.md)为唯一入口。运行时文件统一存放于 Git 排除的 `runtime/`。

## 服务与日志

```bash
.venv/bin/python scripts/manage_services.py app start
.venv/bin/python scripts/manage_services.py app status
curl --fail http://127.0.0.1:18088/api/health
tail -n 50 runtime/logs/app.log
.venv/bin/python scripts/manage_services.py app stop
```

模型对应使用 `model start/status/stop`，日志为 `runtime/logs/model.log`。`run` 是前台运行，使用 Ctrl-C 停止；后台 `start` 的进程记录写入 `runtime/processes/`。进程管理器核对 PID 和启动标识，只对匹配的自有进程组发送 SIGTERM，不强制终止其他工作负载。

`/api/health` 返回 HTTP 200 只表示应用可响应；还要检查 `worker` 和 `model.ready`。模型尚未就绪时建立的任务可能失败，恢复模型后点击“继续翻译”。不要以多个 Uvicorn worker 同时访问同一个数据目录。

## 旧版本迁移

0.2.0 的 `data/`、`logs/` 和 `.runtime/` 在 0.2.1 中统一整理到运行目录，不能只改 `.env` 然后启动空数据库。

1. 记录现有任务、数据目录和模型服务状态，用 SQLite backup API 做一致性备份。
2. **先用旧版管理器停止自有应用**；模型服务保持运行。确认没有另一个应用进程写数据库。
3. 将完整 `data/`（包括可能的 WAL/SHM 文件）移到 `runtime/data/`，将 `logs/` 移到 `runtime/logs/`。
4. 把旧模型进程记录复制到 `runtime/processes/model.json`，保留原 PID/启动标识；旧 `.runtime/` 内容移入 `runtime/archive/legacy-tools/` 备查。不要修改或停止模型进程本身。
5. 将 `.env` 的 `BOOKBRIDGE_DATA_DIR` 改成 `./runtime/data`；外部模型环境/权重路径保持实际原值。
6. 用新版 `scripts/manage_services.py app start` 启动；核对任务数、源文/译文/调用记录摘要、健康检查与原端口。

当前部署实际迁移和数据完整性结果以[验收记录](acceptance.md)为准。开发机遗留的 `.runtime/` 若仍含活动 SSH 控制 socket，可以保留到连接结束；该目录一直被 Git 排除，之后再归档。

## 备份与恢复

暂停任务、停止应用后，备份整个 `runtime/data/`。若必须在线备份，使用 SQLite backup API，不能只复制主数据库而忽略 WAL：

```bash
mkdir -p runtime/backups
.venv/bin/python - <<'PY'
import sqlite3
with sqlite3.connect('runtime/data/bookbridge.sqlite3') as source:
    with sqlite3.connect('runtime/backups/bookbridge.sqlite3') as target:
        source.backup(target)
PY
```

此命令适用于默认数据目录。自定义 `BOOKBRIDGE_DATA_DIR` 时改为实际路径。恢复时先停止应用，再完整还原；删除译稿不保证介质级安全擦除。

## 暂停、失败与校订

暂停/停止请求在当前片段图结束后生效，可能包含一次修复；不是立即终止模型请求。默认每次生成超时 180 秒、临时传输错误最多 3 次尝试，每片段最多 2 次生成。应用停止时未提交的片段可能在继续时重新调用，已提交片段不会重跑。

失败候选保留供核对，不会混入完成译稿导出。若术语/上下文预算不合适，可精简术语后建立新任务；本版不能修改既有任务的翻译设置。工程记录可通过 `/api/jobs/{id}/export?format=json` 或 `format=calls` 取证，不在产品页面显示。

## 系统缺少 venv 或无法联网

系统 Python 缺少 ensurepip 时，可先配置系统 venv 组件，或使用现成可创建环境的 Python。当前 3090 使用了无 pip 的独立解释器环境与离线 wheel 安装，没有改动共享推理环境。

在有网络的电脑准备 CPython 3.12 / Linux x86_64 的应用 wheel：

```bash
python3 -m pip download -r requirements/app.lock --platform manylinux2014_x86_64 \
  --platform manylinux_2_28_x86_64 --python-version 312 --implementation cp \
  --abi cp312 --only-binary=:all: -d runtime/packages/wheels
python3 -m pip download --no-deps --only-binary=:all: pip==26.3 -d runtime/packages/bootstrap
```

把这两个目录传到目标机后，仅向项目 `.venv` 安装：

```bash
python3 -m venv --without-pip .venv
PYTHONPATH=runtime/packages/bootstrap/pip-26.3-py3-none-any.whl .venv/bin/python -m pip install \
  --no-index --find-links runtime/packages/bootstrap --find-links runtime/packages/wheels \
  pip -r requirements/app.lock
```

上述 wheel 不适用于其他 Python 版本/架构，也不包含 GPU 推理依赖或权重。依赖和模型下载的网络问题按实际环境处理，不应通过覆盖原有共享环境来尝试修复。
