# 0.2.1 整理与验收记录

日期：2026-12-10，时区 Asia/Shanghai。版本：0.2.1；成熟度：**L0 工程稿**。按用户要求整理提交内容、目录、依赖和使用说明。用户随后授权将源码推送至 `cx1628555321/bookbridge-agent`，GAAC 适配仍不做，源码分享不改变审核成熟度。

使用者应能只凭 README 安装应用、取得/复用模型、启动并翻译样稿；开发侧由 Codex 执行源码检查、测试和部署核对，人工译文审阅者、具名发布负责人仍待确认。

## 本轮验收条件

1. 当前 Git 提交内容及源码导出包不含权重、venv、`.env`、数据库、运行日志或机器缓存。
2. README 给出官方模型地址、`models/Qwen3-4B/` 存放目录、现有服务/新建推理环境两条路径，以及启停和样例用法。
3. 脚本与文档路径一致；应用/开发依赖固定，可选 GPU 直接依赖单列，不把直接依赖文件称为完整 GPU 锁。
4. 新目录通过回归、浏览器流程和干净源码包检查；当前服务迁移保留原文、译文、调用与事件，模型进程保持原状。

## 实际检查

本轮记录保存在 `reports/current/`。干净源码验证对应版本标签 `v0.2.1-code`；历史重写后使用匿名化版本标签定位，原始导出包及文档字节摘要不再公开。测试结果与计数保留，没有把历史通过值冒充本轮结果。

| 项目 | 当前结果/证据 |
| --- | --- |
| 干净源码回归 | 在独立临时目录、新 venv 中按 `requirements/dev.lock` 安装依赖；56 项通过，见[JUnit](../reports/current/unit-tests-clean.xml) |
| 干净源码浏览器 | 16 项通过，无 JS 异常；模拟推理，不是 GPU 实测，见[原始记录](../reports/current/browser-checks.json) |
| 独立安装与打包 | 依赖安装、pip check、回归、浏览器和 wheel 构建均通过；wheel 含前台资源且无模型，见[独立环境记录](../reports/current/clean-source.json) |
| 提交内容检查 | 暂存区未发现模型、venv、运行数据、私有配置或常见凭据；见[范围记录](../reports/current/source-check.json)，最终提交前再次执行相同检查 |
| 远端回归 | 56 项通过，见[远端 JUnit](../reports/current/unit-tests-server.xml) |
| 远端目录迁移 | 原有 5 任务、42 片段、79 调用、109 事件的查询数据摘要迁移前后完全一致，模型进程 PID/启动标识保持不变，见[完整性记录](../reports/current/runtime-migration.json) |
| 新路径真实翻译 | 经 `tests/live/check_translation.py` 完成 773 字样章 3/3 段真实生成；自动核对项保留，验证任务随后归档，见[试跑摘要](../reports/current/translation-check.json) |
| 部署文件和健康 | 19 个应用/脚本文件与本地逐字节一致，0.2.1 Worker 和真实模型均就绪，见[部署记录](../reports/current/deployment-check.json) |
| 模型下载与新建 GPU 环境 | 复用既有环境和权重；本轮未重新下载/完整重建，不宣称已验证新环境安装 |

## 架构说明补充核对

同日补充 [架构与设计决策](architecture.md) 和 README 入口，应用版本仍为 0.2.1。新增整体设计、部署/进程边界、模块导航、任务时序、数据关系、技术取舍、预算示例及测试映射；修正切分阶段位置，与 `Store.create` 实现一致。

已检查本地 Markdown 链接、代码路径/符号、图块围栏和预算示例，记录见[文档核对](../reports/current/architecture-doc-check.json)。本轮仅文档变更，未重跑应用测试；Mermaid 图形渲染和独立人工架构评审未验证，不增加人工签名或成熟度等级。

## 已有基线与追溯

精简记录保存在 [reports/baseline/](../reports/baseline/)，只有测试元数据、文件摘要和环境记录，没有权重或私人书稿。

- 0.2.0 commit `v0.2.0`：两端各 44 项测试、16 项模拟浏览器流程、8 项真实 3090 产品操作通过。保留的 [浏览器检查](../reports/baseline/browser-checks.json)、[真实模型操作](../reports/baseline/real-model-checks.json)、[归档保全摘要](../reports/baseline/archive-preservation.json)对应当时版本。
- 0.1.0 的自编样章重复负载为 9,325 字、36 段，70 次真实生成调用；全部片段保存，但 34 段有自动核对提示，语言质量待人工。见[长文本摘要](../reports/baseline/long-text-check.json)。不构成自然长书质量或性能排名。
- 模型与分词器的实测文件摘要见 [model-files.json](../reports/baseline/model-files.json)，仅是校验记录，不是模型制品。

完整原始试跑文件从当前源码树移入本地忽略的 `runtime/archive/artifacts-20261210/`，保留原内容。历史匿名化版本也能定位试跑数据，机器元数据已替换，例如：

```bash
git show v0.2.0:artifacts/ui-0.2.0/real-job.json
git show v0.2.0:artifacts/long-trial-01/json.json
git show v0.1.0:artifacts/trial-code-manifest.json
```

目录整理阶段未改写历史；随后环境匿名化统一重写了历史，历史结果没有标成新一轮实测。目录迁移对照和发布检查以本轮当前报告为准。

## 环境信息匿名化

本次发现历史文档/测试报告含主机名、个人部署目录及进程标识；未在 Git 历史中发现非回环 IPv4 地址或登录凭据。已统一匿名化全部提交，移除历史源码压缩包，以匿名版本标签替代旧提交引用，并增加报告匿名化与提交拦截。历史测试的结果和计数保持原样；匿名报告不再表示原始文件逐字节未变。

仅重写分支后，曾实测仍可按原始提交 ID 拉回未匿名版本。因此用户手动删除旧仓库后，已重建同名仓库并恢复匿名历史和 6 个标签，仓库 URL 不变，仓库 ID 已改变。

本次由 Codex 自动核验，判定通过须同时满足：新镜像无原始提交和已知机器标识；6 个原始提交 ID 逐一拉取均被服务器拒绝；相应 API 和原始 README 链接不能返回原版。实测新镜像含 8 个提交、51 个 tree、161 个 blob，识别值为 0；6/6 原始 ID 的 Git 拉取均被拒绝，提交 API 均返回 422，原始 README 均返回 404。核验基线和命令见[重建仓库验证](../reports/current/recreated-repository-check.json)。记录入库产生的后续提交不计入这次基线对象数。

以上是本次对该远程仓库的实测，第三方已经保存的旧副本或独立缓存无法据此宣称删除。已有旧克隆应重新克隆，避免重新推入旧历史。原始记录/备份只保留在 Git 排除的私有运行目录，不得重新提交。当前总览见[匿名化审计](../reports/current/privacy-audit.json)；重建前的远端扫描记录已标明被本次验证替代。应用代码未改动，本次不重跑应用与 GPU 测试。

本次增补已由独立 AI 只读核对验收三问、基线一致性及第三方副本边界，见[阅读记录](../reports/current/repository-recreation-review.json)。该阅读没有复跑远端请求；公开报告省略原始 ID，复现旧 ID 请求须使用私有审计输入。

## 已知边界与审核状态

规则检查仍可能误报数字、日期或段落变化；没有人工完整语义验收。未验证 Windows、全天稳定负载、自然长书/百万字端到端生成、多用户或公开互联网服务。应用和模型默认只绑定回环地址。

实际人工修改/审阅记录：无。Codex 编写、执行自动检查及核对证据，不作为人工签名。发布前独立 AI 文档阅读已完成，能仅凭文档回答使用者要做什么、谁验证和凭什么通过，见[独立阅读记录](../reports/current/prepush-review.json)。该检查没有重跑应用测试或开展人工语义审阅，未取得 L1 全文通读署名或 L2 负责人签核，保持 L0。正式产品发布日期待定。
