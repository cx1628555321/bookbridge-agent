# 验证证据索引

现行解释和审核状态见 [docs/acceptance.md](../docs/acceptance.md)。本目录仅含自编样稿、合成测试负载及其机器译文，没有用户上传的私人书稿或连接凭据。

**0.2.0 产品界面证据位于 [ui-0.2.0/](ui-0.2.0/)。** 包含两端 44 项测试、16 项模拟浏览器检查、8 项真实产品操作、归档完整性摘要、实际画面及部署核对。以下原有文件属于 0.1.0 历史基线，不覆盖旧记录。

- `unit-tests.xml` / `remote-unit-tests.xml`：开发机/3090 机器 CPU 功能测试，不是 GPU 性能测试。
- `browser-results.json`、`ui-desktop.png`、`ui-mobile.png`、`ui-job.png`：模拟模型的浏览器集成检查。
- `live-browser-results.json`、`live-browser-job.json`、`ui-real-*.png`：真实远端应用和模型的界面功能检查。
- `real-trial-01/`：773 字自编样章的真实模型生成，语义质量待人工审阅。
- `long-trial-01/`：重复样章构造的 9,325 字负载，真实模型和真实服务重启，不能视为自然长书质量实验。
- `model-manifest.json`：本地权重与 tokenizer 文件 SHA-256；`*-environment.json`：实际环境记录。
- `trial-code-20261210.tar.gz` / `trial-code-manifest.json`：试跑时源代码快照、逐文件摘要及最终修复的边界。
- `build-check.json`：wheel 构建及静态资源打包记录。
- `final-smoke/`、`deployment-check.json`：最终部署版本的真实浏览器/模型功能试跑，以及远端应用源码逐文件核对。

逐调用 JSONL 中缺失用量是 null，不是零；任务状态 completed 只表示工件生成，不能替代独立成果验收。`private/` 默认 Git 忽略，包含安装日志、wheel 和未审查的额外运行材料。
