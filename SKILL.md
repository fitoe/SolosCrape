---
name: scrape
description: 通用本地网页采集技能：少量优先、硬超时、先落盘、慢站点先问；使用内置本地 Python 采集器抓取网页、抽取文本、生成 report/handoff，不依赖 Bright Data 或外部采集服务。
version: 2.4.1
---

# scrape（本地纯采集器）

## 核心原则
- 采集阶段不调用大模型；只负责抓取、抽取、质检、落盘、交接。
- 原文只落盘，不在对话里粘贴大段正文，节约 token。
- 默认少量采集：入口页 + 少量高价值同域页面；栏目/新闻列表默认最多采集 20 条，是否全量采集必须先询问用户。
- 单页硬超时；慢站点、403/404、JS 壳、验证码、低质量内容先停并询问。
- 不默认全站爬取、不默认浏览器渲染、不默认代理/外部采集服务、不默认下载大附件。

## 默认工作流
1. 确定输出目录：优先项目目录下 `scrape-output/`。
2. 轻量探测：首页、robots、sitemap、RSS、候选链接。
3. 选择少量高价值 URL：同域、去重、include/exclude 过滤。
4. 抓取并落盘：`raw/`、`extracted/`、`meta/`。
5. 生成交接文件：`report.md`、`handoff.json`、`index.json`。
6. 最终只回复状态、质量等级、输出目录、建议下一步。

## 本地脚本入口

```bash
python3 /home/imjzq/.hermes/skills/scrape/scripts/local_scraper.py \
  --url "https://example.com" \
  --out "/mnt/c/Users/imjzq/projects/<project>/scrape-output" \
  --mode auto \
  --max-pages 3 \
  --timeout 10 \
  --workers 2 \
  --total-timeout 90 \
  --discover-sitemap \
  --report-md \
  --handoff
```

常用模式：
- `--dry-run`：只探测和生成候选，不抓正文。
- `--links-only`：只抽链接结构，不扩展抓详情。
- `--include "news|about|contact"`：只优先包含匹配 URL/锚文本的链接。
- `--exclude "login|tag|search"`：排除低价值链接。
- `--preserve`：原样保真模式，适合资料归档。

## 输出文件
- `config.json`：本次参数。
- `index.json`：结构化汇总。
- `report.md`：人类可读报告，不含大段正文。
- `handoff.json`：给后续整理器的交接文件。
- `candidates.jsonl`：候选链接。
- `resources.jsonl`：PDF/图片/文档等资源链接。
- `raw/`：原始 HTML。
- `extracted/`：抽取文本。
- `meta/`：每页元数据、质量评分、失败原因。

## 何时读取详细文档
- 工作流细节：`references/workflow.md`
- 停止/升级/询问规则：`references/decisions.md`
- 输出格式：`references/outputs.md`
- 示例：`references/examples.md`
- 版本记录：`references/changelog.md`

## 结论格式
采集完成后默认简短汇报：

```text
完成/失败：...
质量等级：A/B/C/D
输出目录：...
可整理输入：...
建议下一步：...
```
