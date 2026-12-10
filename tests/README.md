# 如何验证

从项目根目录运行；测试依赖位于 `requirements/dev.lock`。默认输出进入 Git 排除的 `runtime/reports/`，不会覆盖已保存的历史报告。

```bash
.venv/bin/python -m pip install -r requirements/dev.lock
.venv/bin/python -m pytest -q --junitxml=runtime/reports/unit-tests.xml
.venv/bin/python -m playwright install chromium
.venv/bin/python tests/browser/check_ui.py
```

- `test_*.py`：分块、图执行、质量检查、HTTP 适配、持久化、归档、仓库提交范围与服务配置。
- `browser/check_ui.py`：自动创建临时应用/模拟模型，验证桌面、手机、上传、校订、下载与恢复；结束后清理自有进程，不需要 GPU。
- `browser/mock_inference.py`：仅供浏览器测试的模拟模型端点，不能用作翻译服务。
- `live/check_translation.py`：已有真实应用/模型上的短样章试跑，记录原生结果，不判断人工翻译质量。
- `live/check_resume.py`：真实重复负载、暂停和服务重启检查；会停止并启动本项目自有应用，应在无其他任务时执行。

真实服务已经就绪时：

```bash
.venv/bin/python tests/live/check_translation.py --out runtime/reports/translation-01

.venv/bin/python tests/live/check_resume.py --ssh-host YOUR_3090_HOST \
  --remote-dir /your/workdir/bookbridge-agent \
  --out runtime/reports/resume-01
```

输出目录须全新。报告中模拟推理、真实模型生成及人工待审分别标识；完成生成不等于语义验收通过。
