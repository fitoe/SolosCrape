# scrape 工作流

## 默认流程

1. 解析任务
   - 识别入口 URL。
   - 识别目标项目和输出目录。
   - 默认 max-pages=3、timeout=10、workers=2、total-timeout=90。

2. 探测
   - 请求首页。
   - 探测 robots.txt、sitemap.xml、sitemap_index.xml、RSS/Atom。
   - 提取首页候选链接。
   - 写入 candidates.jsonl。

3. 选择 URL
   - 同域限制。
   - 去掉 fragment 和追踪参数。
   - 跳过资源文件。
   - include/exclude 过滤。
   - 高价值关键词优先：关于、产品、服务、新闻、联系、招聘等。
   - 如果候选属于栏目/新闻/产品/分页列表，默认最多选择 20 条；全量采集必须先询问用户。

4. 抓取
   - 单页硬超时。
   - 小并发。
   - 总任务超时。
   - 失败分类记录。

5. 抽取
   - 保存 raw HTML。
   - 抽取 title、headings、links、正文文本。
   - 记录 emails、phones、resource links。
   - 不总结、不改写。

6. 质检
   - 计算 quality_score。
   - 检测 block/captcha/JS 壳/低文本量。
   - 正文 hash 去重。
   - 给出 A/B/C/D 等级。

7. 交接
   - 生成 report.md。
   - 生成 handoff.json。
   - 最终回复只报状态、路径和建议。

## Token 节约规则

- 不在对话中粘贴网页正文。
- 后续整理优先读取 handoff.json 和 report.md。
- 只有整理阶段需要时才读 extracted/*.txt。
- 默认不读 raw/*.html。
