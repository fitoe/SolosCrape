# scrape 本地采集示例

以下示例都使用本地 Python 完成：请求网页、保存原始 HTML、抽取文本、写入 meta。

## 示例 1：单页采集并落盘

```python
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from html.parser import HTMLParser
import json, re, time

class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = False
        self.parts = []
        self.title = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.skip = True
        if tag == "title":
            self.in_title = True
        if tag in {"p", "div", "li", "h1", "h2", "h3", "br"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"}:
            self.skip = False
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.skip:
            return
        text = data.strip()
        if not text:
            return
        if self.in_title:
            self.title.append(text)
        self.parts.append(text)

    def result(self):
        text = re.sub(r"\n{3,}", "\n\n", " ".join(self.parts))
        text = re.sub(r"[ \t]{2,}", " ", text).strip()
        return " ".join(self.title).strip(), text


def fetch_one(url, out_dir, name="page", timeout=10):
    out = Path(out_dir)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    (out / "extracted").mkdir(parents=True, exist_ok=True)
    (out / "meta").mkdir(parents=True, exist_ok=True)

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    started = time.time()
    meta = {"url": url, "name": name, "status": "started"}

    try:
        req = Request(url, headers=headers)
        with urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", None)
            content_type = resp.headers.get("content-type", "")
            raw = resp.read()
        html = raw.decode("utf-8", errors="replace")

        parser = TextExtractor()
        parser.feed(html)
        title, text = parser.result()

        (out / "raw" / f"{name}.html").write_text(html, encoding="utf-8")
        (out / "extracted" / f"{name}.txt").write_text(text, encoding="utf-8")

        meta.update({
            "status": "fetched",
            "http_status": status,
            "content_type": content_type,
            "title": title,
            "bytes": len(raw),
            "text_chars": len(text),
            "elapsed_sec": round(time.time() - started, 3),
        })
    except Exception as e:
        meta.update({
            "status": "failed",
            "error": repr(e),
            "elapsed_sec": round(time.time() - started, 3),
        })

    (out / "meta" / f"{name}.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return meta

meta = fetch_one("https://example.com", "scrape-output/example", "home")
print(json.dumps(meta, ensure_ascii=False, indent=2))
```

## 示例 2：首页 + 少量关键栏目

```python
from urllib.parse import urljoin

base = "https://example.com/"
pages = {
    "home": base,
    "about": urljoin(base, "/about"),
    "contact": urljoin(base, "/contact"),
}

results = []
for name, url in pages.items():
    meta = fetch_one(url, "scrape-output/example", name, timeout=10)
    results.append(meta)
    if meta.get("status") == "failed":
        break
```

## 示例 3：质量检查

```python
BLOCK_PATTERNS = [
    "access denied",
    "just a moment",
    "checking your browser",
    "captcha",
    "cloudflare",
    "403 forbidden",
]

def quality_ok(meta, text):
    if meta.get("status") != "fetched":
        return False, "fetch failed"
    if meta.get("text_chars", 0) < 100:
        return False, "too little text"
    low = text.lower()
    if any(p in low for p in BLOCK_PATTERNS):
        return False, "block page"
    return True, "ok"
```

## 示例 4：分页采集，带上限

```python
max_pages = 3
for page in range(1, max_pages + 1):
    url = f"https://example.com/news?page={page}"
    meta = fetch_one(url, "scrape-output/example-news", f"news-{page}", timeout=10)
    if meta.get("status") != "fetched" or meta.get("text_chars", 0) < 100:
        break
```

分页默认必须有上限。除非用户明确要求，不做无上限循环。
