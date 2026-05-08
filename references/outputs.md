# scrape 输出规范

## 目录结构

```text
<out>/<domain>-<timestamp>/
  config.json
  index.json
  report.md
  handoff.json
  candidates.jsonl
  resources.jsonl
  queue.jsonl
  raw/
  extracted/
  meta/
  logs/
```

## index.json

结构化汇总，供程序读取：

```json
{
  "scraper_version": "2.4.0",
  "entry_url": "https://example.com/",
  "grade": "A",
  "ready_for整理": true,
  "total": 3,
  "fetched": 3,
  "failed": 0,
  "skipped": 0,
  "usable_pages": [],
  "failed_pages": [],
  "skipped_pages": []
}
```

## report.md

人类可读报告，不包含大段正文：

- 入口 URL。
- 输出目录。
- 参数。
- 统计。
- 等级。
- 每页标题、状态、质量分、字数、路径。
- 建议下一步。

## handoff.json

给后续整理步骤使用：

```json
{
  "ready_for整理": true,
  "grade": "A",
  "reason": "入口页和关键栏目采集成功",
  "recommended_inputs": ["extracted/home.txt"],
  "do_not_read_by_default": ["raw/"],
  "raw_available": true,
  "meta_available": true
}
```

## candidates.jsonl

每行一个候选链接：

```json
{"url":"...","source":"home_nav","anchor":"联系我们","priority":20,"selected":true,"skip_reason":""}
```

## resources.jsonl

每行一个资源链接：

```json
{"url":"...","source_page":"...","type":"pdf","anchor":"下载 PDF"}
```

## meta/*.json

每页元数据：

- url
- status
- reason
- suggestion
- http_status
- elapsed_sec
- title
- text_chars
- quality_score
- signals
- raw_path
- extracted_path
