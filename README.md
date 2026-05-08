# 采集器 / SolosCrape

一个本地优先的轻量网页采集技能，面向小范围、可控的网页收集任务。

它的目标不是“全站爬虫”，而是帮助你在**少量、快速、可落盘**的前提下完成网页采集，并把原始材料整理成后续可直接接手的结构化输出。

## 主要特性

- **少量优先**：默认只采集入口页和少量高价值同域页面
- **先探测，再抓取**：先看首页、robots、sitemap、候选链接，再决定抓哪些页面
- **结果落盘**：原始 HTML、抽取文本、元数据、报告文件全部保存到本地
- **节省 token**：不在对话中粘贴大段正文，优先通过文件交接
- **遇到慢站点先停**：对超时、403/404、验证码、JS 壳、低质量内容会先止损并提示
- **不依赖外部采集服务**：不使用 Bright Data 等外部抓取平台

## 适用场景

- 官网首页 + 核心栏目采集
- 新闻/公告/产品/服务页的少量整理
- 资料归档、内容转存、后续文档整理前的素材收集
- 需要把网页内容交给后续流程继续处理的任务

## 项目结构

```text
SolosCrape/
├── SKILL.md
├── README.md
├── scripts/
│   └── local_scraper.py
├── templates/
│   └── config.json
└── references/
    ├── workflow.md
    ├── decisions.md
    ├── outputs.md
    ├── examples.md
    ├── flags.md
    ├── patterns.md
    ├── user-workflow-notes.md
    └── changelog.md
```

## 快速开始

```bash
python3 scripts/local_scraper.py \
  --url "https://example.com" \
  --out "./scrape-output" \
  --mode auto \
  --max-pages 3 \
  --timeout 10 \
  --workers 2 \
  --total-timeout 90 \
  --discover-sitemap \
  --report-md \
  --handoff
```

## 常用参数

- `--dry-run`：只探测和生成候选，不抓正文
- `--links-only`：只抽取链接结构，不展开详情页
- `--include "news|about|contact"`：优先保留匹配的链接
- `--exclude "login|tag|search"`：排除低价值链接
- `--preserve`：保真模式，适合资料归档

## 输出内容

采集结果默认会写入一个独立目录，常见内容包括：

- `config.json`：本次运行参数
- `index.json`：结构化汇总
- `report.md`：给人看的简要报告
- `handoff.json`：给后续整理步骤使用的交接文件
- `candidates.jsonl`：候选链接列表
- `resources.jsonl`：资源链接列表
- `raw/`：原始 HTML
- `extracted/`：抽取后的文本
- `meta/`：每页元数据、质量评分、失败原因
- `logs/`：运行日志

## 默认工作方式

1. 识别入口 URL 和输出目录
2. 探测首页、robots、sitemap、RSS、候选链接
3. 选择少量高价值同域页面
4. 抓取页面并保存原始材料
5. 生成报告与交接文件
6. 仅返回简短状态，不在聊天里输出大段正文

## 采集原则

- 默认不做全站采集
- 默认不做浏览器渲染
- 默认不使用外部代理或采集服务
- 默认单页硬超时
- 默认先抓少量，再决定是否扩展
- 大范围采集前，先确认范围和目标

## 结论示例

采集完成后，通常只需要关注这些信息：

```text
完成/失败：...
质量等级：A/B/C/D
输出目录：...
可整理输入：...
建议下一步：...
```

## 何时查看详细文档

- 工作流细节：`references/workflow.md`
- 停止 / 升级 / 询问规则：`references/decisions.md`
- 输出格式说明：`references/outputs.md`
- 示例：`references/examples.md`
- 版本记录：`references/changelog.md`

## English

SolosCrape is a local-first, lightweight web scraping skill designed for small, controlled collection tasks.

### Highlights

- Probe first, scrape less
- Save raw HTML, extracted text, metadata, and reports to disk
- Avoid pasting large scraped content into chat
- Stop early on slow, blocked, or low-quality sites
- No dependency on external scraping services

### Quick Start

```bash
python3 scripts/local_scraper.py \
  --url "https://example.com" \
  --out "./scrape-output" \
  --mode auto \
  --max-pages 3 \
  --timeout 10 \
  --workers 2 \
  --total-timeout 90 \
  --discover-sitemap \
  --report-md \
  --handoff
```

### Output

- `report.md` for human review
- `handoff.json` for downstream processing
- `index.json` for structured summary
- `raw/`, `extracted/`, `meta/` for full artifacts

## License

MIT
