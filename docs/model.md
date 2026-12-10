# 模型与推理服务

适用版本 0.2.1 / L0 / 查阅日期 2026-12-10。模型选择以已有环境和本地工作为基础，暂不优化。本轮现机记录与历史依据分开保存。

## 选择与来源

选择 Qwen/Qwen3-4B：中文及多语言生成模型，官方模型卡标示 Apache-2.0 许可，提供 vLLM 兼容服务，并支持 `chat_template_kwargs: {"enable_thinking": false}`。本项目关闭 thinking，使输出预算用于翻译正文；是否适合某一本书仍需人工验证。

权威模型卡：[Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B)。依赖模型许可和权利声明不因应用许可而改变。模型权重不包含在仓库中，不把某一模型卡的当前 main 冒充本机权重版本。

已有本地工作依据：

| 依据 | 固定基线与定位 | 能支持的结论 |
| --- | --- | --- |
| GAAC 交付试行记录 | `gaac-evals` commit `bb2d3d030d260014cee6498fc108be41ece3b943`，`contestant-submission/LIVE_TRIAL.md` | 2026-12-07 曾在 RTX 3090 复用 Qwen3-4B 和 vLLM/SGLang 完成试行；不证明现在仍在运行 |
| 单卡 KV 实验说明 | `deepseek-inference-optimization` commit `34d31e5e36151cfe1c77f1a598f40852d70c03de`，`docs/kv_cache_3090/REPORT.md`、`STORAGE_REPORT.md` | 历史使用 RTX 3090 24 GiB、Qwen3-4B BF16；不证明翻译质量 |
| 现有服务恢复脚本 | 本地 `experiment-backups/kv-cache-round6-20261207/restore_vllm.sh` | 历史服务名 `gaac-qwen3-4b`、回环端口 18080、上下文 4096；当前版本须重新盘点 |

## 首版配置

| 项目 | 配置或状态 |
| --- | --- |
| 模型 | Qwen3-4B，复用现有本地权重 |
| 权重与 tokenizer 精确版本 | [逐文件 SHA-256 清单](../reports/baseline/model-files.json)，10 个文件合计 8,060,896,856 字节；部分下载元数据含 revision，完整基线以文件摘要为准 |
| 引擎 | 已有 vLLM 0.11.0、torch 2.8.0、transformers 4.56.1；不在模型环境安装 Agent 依赖 |
| 计算 | tensor parallel 1、BF16、eager、max model len 4096、最多 4 sequences、显存比例 0.60 |
| 应用并发 | 全局一个任务、一次一个片段；图节点顺序执行 |
| 生成 | temperature 0.2、top_p 0.8、max_tokens 默认 1536、enable_thinking false |
| API | `/v1/models`、`/v1/chat/completions`，可选 `/tokenize` |
| 设备 | RTX 3090，24,576 MiB，驱动 590.48.01；[推理环境原始记录](../reports/baseline/inference-environment.json) |
| 实际模型质量、显存与速度 | 功能试跑见[验收记录](acceptance.md)，语言质量待人工通读；没有性能排名或对其他设备的外推 |

温度 0.2 是本应用为减少译法漂移选择的初始值，并非照抄官方 non-thinking 推荐温度；未做温度对照。4096 是历史服务边界，本轮应以实际推理配置为准。启动脚本只提供便于重现的保守配置，已存在服务应优先复用。

新启动前先检查 GPU 占用、已有 `/v1/models` 和其他工作负载。不要为本项目停止已有业务。模型路径、推理 Python 路径由实际环境提供，写入本地忽略的 `.env`；启动命令见[运行手册](operations.md)。

## 实际版本的补证方法

在推理环境执行 `python scripts/inspect_environment.py`，保存 Python、torch、transformers、vLLM、驱动和 GPU 记录；另保存实际启动参数。对模型目录记录 config、generation config、tokenizer、chat template、safetensors index 和所有权重分片的 SHA-256。Hugging Face snapshot 路径存在时记录其 revision；没有可靠 revision 时使用逐文件摘要，不推断一个远端 commit。

本轮已保存这些记录并完成真实功能试跑。下载元数据中部分配置文件记录 `1cfa9a7208912126459214e8b04321603b3df60c`，权重分片没有对应完整元数据，因此不宣称整套制品均由该 revision 下载；10 个文件的 SHA-256 为当前可核验基线。自编样章的译文由人工审阅后再评价，不凭 API 返回成功自动宣称模型质量达标。
