# scrape changelog

## 2.4.1

- 增加单栏目/新闻/产品/分页列表默认上限：20 条。
- 全量采集栏目内容前必须询问用户确认。
- 脚本新增 `--max-items-per-list` 参数。

## 2.4.0

- 压缩 SKILL.md，降低每次加载 token。
- 将详细规则拆分到 workflow/decisions/outputs/changelog。
- 规划并实现本地采集器增强：dry-run、links-only、include/exclude、report、handoff、candidates、resources。

## 2.3.0

- 增加 `scripts/local_scraper.py` 本地执行器。
- 增加 `templates/config.json`。
- 支持 sitemap/RSS 探测、URL 去重、正文 hash 去重、质量评分、index.json。

## 2.2.0

- 技能主流程改为本地版。
- 明确不依赖 Bright Data。
- 明确采集阶段不调用大模型。
- 增加少量优先、硬超时、慢站点先问、先落盘规则。
