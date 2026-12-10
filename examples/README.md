# 测试样例

本目录的中文样章由本项目自编，可用于功能验证，不是外部电子书数据集。

| 文件 | 用途 |
| --- | --- |
| `chinese_book.txt` | 773 字、3 章中文样稿；在页面上传或粘贴 |
| `glossary.json` | 对应的人名、地名、船名译法；页面填写时每行用 `原文 = 译文` |
| `translation_request.json` | 包含完整样章和术语的 API 请求，可直接传给 `/api/jobs` |

应用和模型已经启动时，在项目根目录运行：

```bash
curl --fail http://127.0.0.1:18088/api/jobs \
  -H 'Content-Type: application/json' \
  --data-binary @examples/translation_request.json
```

查看自动化试跑方式：[tests/README.md](../tests/README.md)。机器生成的译文不作为语义质量标准答案。
