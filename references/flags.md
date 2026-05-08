# scrape 本地采集参数参考

本技能默认使用本地 Python 采集，不依赖 Bright Data、云代理或外部采集服务。

## 常用参数

| 参数 | 建议值 | 说明 |
|---|---:|---|
| `timeout` | 8-15 秒 | 单页硬超时。首页建议 10 秒左右，慢站点不要无限等。 |
| `max_pages` | 1-5 | 默认只抓首页和少量关键栏目。除非用户明确要求，不做全站采集。 |
| `max_items_per_list` | 20 | 单个栏目/新闻/产品/分页列表默认最多采集 20 条；全量采集必须先询问用户。 |
| `max_retries` | 1-2 | 失败后最多轻量重试，不做无意义循环。 |
| `delay` | 0.5-2 秒 | 多页采集时请求间隔，避免过快访问。 |
| `user_agent` | 桌面浏览器 UA | 避免默认 Python UA 被拒。 |
| `save_dir` | 项目内明确目录 | 原始 HTML、抽取文本、meta 都要落盘。 |
| `encoding` | 自动检测 + 容错 | 优先响应头 / apparent_encoding，失败时 `utf-8/errors=replace`。 |

## 推荐默认值

```python
DEFAULT_TIMEOUT = 10
DEFAULT_MAX_PAGES = 3
DEFAULT_MAX_RETRIES = 1
DEFAULT_DELAY = 1.0
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
```

## 落盘目录

建议每次采集建一个独立目录：

```text
scrape-output/<site-or-task>/<timestamp>/
  raw/
    home.html
    about.html
  extracted/
    home.txt
    about.txt
  meta/
    home.json
    about.json
  index.json
```

## 何时停止

出现以下情况时默认停止，不继续扩大采集：

- 首页请求超时或连续失败。
- 返回 403 / 404 / 429 / 5xx。
- 内容为空、明显乱码、只有 JS 框架壳。
- 命中验证码 / Cloudflare / Access Denied / 代理错误页面。
- 页面质量太低，不满足任务目标。

如用户明确要求继续，再升级方案，例如增加超时、换入口、使用浏览器渲染等。
