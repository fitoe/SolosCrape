#!/usr/bin/env python3
"""
local_scraper.py - scrape skill 本地纯采集器

特点：少量优先、硬超时、先落盘、慢站点先问；不调用大模型，不依赖外部采集服务。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import html
import json
import re
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRAPER_VERSION = "2.4.1"

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
BLOCK_PATTERNS = ["access denied", "just a moment", "attention required", "checking your browser", "captcha", "cf-browser-verification", "cloudflare", "403 forbidden"]
JS_SHELL_PATTERNS = ["please enable javascript", "you need to enable javascript", "id=\"root\"", "id=\"__next\""]
HIGH_PRIORITY_KEYWORDS = ["about", "company", "profile", "intro", "product", "service", "news", "article", "contact", "join", "关于", "公司", "简介", "产品", "服务", "新闻", "动态", "联系", "招聘", "加入"]
LOW_PRIORITY_KEYWORDS = ["login", "register", "search", "tag", "privacy", "terms", "cart", "user", "admin", "登录", "注册", "搜索", "标签", "隐私", "条款", "购物车", "后台"]
TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "spm", "from", "ref"}
RESOURCE_EXTS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".zip", ".rar", ".7z"}


@dataclass
class QueueItem:
    url: str
    source: str = "manual"
    depth: int = 0
    priority: int = 0
    anchor: str = ""
    selected: bool = False
    skip_reason: str = ""


@dataclass
class PageResult:
    url: str
    name: str
    source: str
    depth: int
    status: str
    reason: str = ""
    suggestion: str = ""
    http_status: Optional[int] = None
    content_type: str = ""
    elapsed_sec: float = 0.0
    bytes: int = 0
    title: str = ""
    text_chars: int = 0
    link_count: int = 0
    quality_score: int = 0
    content_hash: str = ""
    raw_path: str = ""
    extracted_path: str = ""
    meta_path: str = ""
    error: str = ""
    signals: Dict[str, object] = field(default_factory=dict)


class Extractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = False
        self.in_title = False
        self.title_parts: List[str] = []
        self.text_parts: List[str] = []
        self.links: List[Tuple[str, str]] = []
        self.images: List[str] = []
        self.headings: List[str] = []
        self._current_href: Optional[str] = None
        self._heading_tag: Optional[str] = None

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        if tag in {"script", "style", "noscript", "template"}:
            self.skip = True
        if tag == "title":
            self.in_title = True
        if tag == "a":
            self._current_href = attrs_dict.get("href")
        if tag == "img" and attrs_dict.get("src"):
            self.images.append(attrs_dict["src"])
        if tag in {"h1", "h2", "h3"}:
            self._heading_tag = tag
        if tag in {"p", "div", "li", "section", "article", "h1", "h2", "h3", "br", "tr"}:
            self.text_parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "template"}:
            self.skip = False
        if tag == "title":
            self.in_title = False
        if tag == "a":
            self._current_href = None
        if tag == self._heading_tag:
            self._heading_tag = None

    def handle_data(self, data):
        if self.skip:
            return
        text = re.sub(r"\s+", " ", data).strip()
        if not text:
            return
        if self.in_title:
            self.title_parts.append(text)
        if self._heading_tag:
            self.headings.append(text)
        if self._current_href:
            self.links.append((text, self._current_href))
        self.text_parts.append(text)

    def result(self):
        title = html.unescape(" ".join(self.title_parts)).strip()
        text = html.unescape(" ".join(self.text_parts))
        text = re.sub(r"\n\s*", "\n", text)
        text = re.sub(r"[ \t]{2,}", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        return title, text, self.links, self.headings, self.images


def now_ts() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def safe_domain(url: str) -> str:
    netloc = urllib.parse.urlparse(url).netloc.lower() or "site"
    return re.sub(r"[^A-Za-z0-9._-]+", "-", netloc).strip("-._") or "site"


def slugify_url(url: str, fallback: str = "page") -> str:
    parsed = urllib.parse.urlparse(url)
    path = parsed.path.strip("/") or "home"
    slug = re.sub(r"[^A-Za-z0-9\u4e00-\u9fff._-]+", "-", path).strip("-._") or fallback
    h = hashlib.md5(url.encode("utf-8")).hexdigest()[:8]
    return f"{slug[:60]}-{h}"


def normalize_url(url: str, base: Optional[str] = None) -> Optional[str]:
    if base:
        url = urllib.parse.urljoin(base, url)
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return None
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    query = [(k, v) for k, v in query if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")]
    normalized = urllib.parse.urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path or "/", "", urllib.parse.urlencode(query, doseq=True), ""))
    if normalized.endswith("/") and parsed.path not in {"", "/"}:
        normalized = normalized.rstrip("/")
    return normalized


def is_same_domain(url: str, root: str) -> bool:
    return urllib.parse.urlparse(url).netloc.lower() == urllib.parse.urlparse(root).netloc.lower()


def ext_of_url(url: str) -> str:
    path = urllib.parse.urlparse(url).path.lower()
    for ext in RESOURCE_EXTS:
        if path.endswith(ext):
            return ext.lstrip(".")
    return ""


def is_resource_url(url: str) -> bool:
    return bool(ext_of_url(url))


def regex_match(pattern: str, value: str) -> bool:
    if not pattern:
        return False
    try:
        return re.search(pattern, value, re.I) is not None
    except re.error:
        return pattern.lower() in value.lower()


def priority_for_url(url: str, text: str = "") -> int:
    target = f"{url} {text}".lower()
    score = 0
    if any(k.lower() in target for k in HIGH_PRIORITY_KEYWORDS):
        score += 20
    if any(k.lower() in target for k in LOW_PRIORITY_KEYWORDS):
        score -= 20
    if is_resource_url(url):
        score -= 50
    return score


def fetch_url(url: str, timeout: int, max_bytes: int = 2_000_000) -> Tuple[int, str, bytes]:
    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", 200)
        content_type = resp.headers.get("content-type", "")
        raw = resp.read(max_bytes + 1)
    return status, content_type, raw


def decode_bytes(raw: bytes, content_type: str) -> str:
    m = re.search(r"charset=([^;\s]+)", content_type, re.I)
    encodings = []
    if m:
        encodings.append(m.group(1).strip('"'))
    encodings.extend(["utf-8", "gb18030", "big5", "latin-1"])
    for enc in encodings:
        try:
            return raw.decode(enc)
        except Exception:
            pass
    return raw.decode("utf-8", errors="replace")


def extract_fields(text: str) -> Dict[str, List[str]]:
    emails = sorted(set(re.findall(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text)))
    phones = sorted(set(re.findall(r"(?:\+?86[-\s]?)?(?:1[3-9]\d{9}|\d{3,4}[-\s]?\d{7,8})", text)))
    dates = sorted(set(re.findall(r"\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?", text)))
    return {"emails": emails[:20], "phones": phones[:20], "dates": dates[:20]}


def classify_quality(status: Optional[int], content_type: str, html_text: str, text: str, title: str, links: list, headings: list) -> Tuple[int, str, str, Dict[str, object]]:
    low_html, low_text = html_text.lower(), text.lower()
    fields = extract_fields(text)
    signals = {
        "has_title": bool(title),
        "has_heading": bool(headings),
        "text_chars": len(text),
        "link_count": len(links),
        "is_block_page": any(p in low_html or p in low_text for p in BLOCK_PATTERNS),
        "is_js_shell": any(p in low_html or p in low_text for p in JS_SHELL_PATTERNS) and len(text) < 800,
        "fields": fields,
    }
    score = 0
    if status and 200 <= status < 300:
        score += 20
    elif status:
        score -= 40
    if "text/html" in content_type.lower() or not content_type:
        score += 5
    if title:
        score += 10
    if headings:
        score += 10
    if len(text) > 500:
        score += 20
    elif len(text) > 100:
        score += 5
    else:
        score -= 30
    if links:
        score += 5
    if fields["emails"] or fields["phones"]:
        score += 10
    if signals["is_block_page"]:
        score -= 100
    if signals["is_js_shell"]:
        score -= 50
    reason = "ok"
    suggestion = "ready"
    if signals["is_block_page"]:
        reason, suggestion = "block_page", "stop"
    elif signals["is_js_shell"]:
        reason, suggestion = "js_shell", "ask_user_then_browser_render"
    elif len(text) < 100:
        reason, suggestion = "low_text", "ask_user_or_seed_url"
    elif status and status >= 400:
        reason, suggestion = f"http_{status}", "check_url_or_stop"
    return score, reason, suggestion, signals


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def append_jsonl(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False) + "\n")


def discover_known_feeds(root_url: str, timeout: int, limit: int = 50) -> List[QueueItem]:
    parsed = urllib.parse.urlparse(root_url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    candidates = ["/sitemap.xml", "/sitemap_index.xml", "/robots.txt", "/feed", "/rss", "/rss.xml", "/atom.xml"]
    found: List[QueueItem] = []
    for path in candidates:
        if len(found) >= limit:
            break
        url = base + path
        try:
            status, content_type, raw = fetch_url(url, timeout=min(timeout, 8))
            if status >= 400 or not raw:
                continue
            body = decode_bytes(raw, content_type)
            urls: List[str] = []
            if path == "/robots.txt":
                for line in body.splitlines():
                    if line.lower().startswith("sitemap:"):
                        sm_url = line.split(":", 1)[1].strip()
                        urls.extend(fetch_xml_urls(sm_url, timeout, limit - len(found)))
            else:
                urls.extend(fetch_xml_urls(url, timeout, limit - len(found), body=body))
            for u in urls:
                nu = normalize_url(u)
                if nu and is_same_domain(nu, root_url):
                    found.append(QueueItem(url=nu, source=path.strip("/") or "feed", depth=1, priority=priority_for_url(nu)))
        except Exception:
            continue
    return found[:limit]


def fetch_xml_urls(url: str, timeout: int, limit: int, body: Optional[str] = None) -> List[str]:
    if limit <= 0:
        return []
    if body is None:
        status, content_type, raw = fetch_url(url, timeout=min(timeout, 8))
        if status >= 400:
            return []
        body = decode_bytes(raw, content_type)
    urls = re.findall(r"<loc>\s*([^<]+)\s*</loc>", body, flags=re.I)
    if not urls:
        urls = re.findall(r"<link[^>]*>(https?://[^<]+)</link>", body, flags=re.I)
        urls += re.findall(r"<link[^>]+href=[\"'](https?://[^\"']+)[\"']", body, flags=re.I)
    return [html.unescape(u.strip()) for u in urls[:limit]]


def filter_candidates(items: List[QueueItem], root_url: str, include: str, exclude: str, max_items: int, resources_path: Path, candidates_path: Path) -> List[QueueItem]:
    seen = set()
    selected: List[QueueItem] = []
    for item in sorted(items, key=lambda x: x.priority, reverse=True):
        nu = normalize_url(item.url)
        if not nu or nu in seen:
            continue
        seen.add(nu)
        item.url = nu
        target = f"{item.url} {item.anchor}"
        if not is_same_domain(item.url, root_url):
            item.skip_reason = "external_domain"
        elif is_resource_url(item.url):
            item.skip_reason = "resource"
            append_jsonl(resources_path, {"url": item.url, "source_page": root_url, "type": ext_of_url(item.url), "anchor": item.anchor})
        elif include and not regex_match(include, target):
            item.skip_reason = "include_not_match"
        elif exclude and regex_match(exclude, target):
            item.skip_reason = "exclude_match"
        else:
            item.selected = len(selected) < max_items
            if item.selected:
                selected.append(item)
        append_jsonl(candidates_path, asdict(item))
    return selected


def process_one(item: QueueItem, out_dir: Path, timeout: int, root_url: str, content_hashes: set, links_only: bool, preserve: bool, resources_path: Path) -> Tuple[PageResult, List[QueueItem]]:
    started = time.time()
    name = slugify_url(item.url)
    result = PageResult(url=item.url, name=name, source=item.source, depth=item.depth, status="started")
    raw_path = out_dir / "raw" / f"{name}.html"
    extracted_path = out_dir / "extracted" / f"{name}.txt"
    meta_path = out_dir / "meta" / f"{name}.json"
    result.raw_path, result.extracted_path, result.meta_path = str(raw_path), str(extracted_path), str(meta_path)
    discovered: List[QueueItem] = []
    try:
        if is_resource_url(item.url):
            result.status, result.reason, result.suggestion = "skipped", "resource_url", "record_only"
            append_jsonl(resources_path, {"url": item.url, "source_page": root_url, "type": ext_of_url(item.url), "anchor": item.anchor})
            return result, discovered
        status, content_type, raw = fetch_url(item.url, timeout=timeout)
        html_text = decode_bytes(raw, content_type)
        parser = Extractor(); parser.feed(html_text)
        title, text, links, headings, images = parser.result()
        if preserve:
            # 保真模式仍去脚本样式，但不做额外正文筛选；当前基础抽取已是保守模式。
            pass
        for link_text, href in links:
            nu = normalize_url(href, item.url)
            if nu and is_resource_url(nu):
                append_jsonl(resources_path, {"url": nu, "source_page": item.url, "type": ext_of_url(nu), "anchor": link_text})
        for src in images:
            nu = normalize_url(src, item.url)
            if nu:
                append_jsonl(resources_path, {"url": nu, "source_page": item.url, "type": ext_of_url(nu) or "image", "anchor": ""})
        c_hash = hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest() if text else ""
        score, reason, suggestion, signals = classify_quality(status, content_type, html_text, text, title, links, headings)
        result.status, result.reason, result.suggestion = "fetched", reason, suggestion
        result.http_status, result.content_type, result.bytes = status, content_type, len(raw)
        result.title, result.text_chars, result.link_count = title, len(text), len(links)
        result.quality_score, result.content_hash, result.signals = score, c_hash, signals
        if c_hash and c_hash in content_hashes:
            result.status, result.reason, result.suggestion = "skipped", "duplicate_content", "skip"
        else:
            if c_hash:
                content_hashes.add(c_hash)
            if not links_only:
                raw_path.parent.mkdir(parents=True, exist_ok=True); extracted_path.parent.mkdir(parents=True, exist_ok=True)
                raw_path.write_text(html_text, encoding="utf-8")
                extracted_path.write_text(text, encoding="utf-8")
        if item.depth == 0:
            for link_text, href in links:
                nu = normalize_url(href, item.url)
                if nu and is_same_domain(nu, root_url):
                    discovered.append(QueueItem(url=nu, source="home_nav", depth=item.depth + 1, priority=priority_for_url(nu, link_text), anchor=link_text))
    except urllib.error.HTTPError as e:
        result.status, result.http_status, result.reason, result.suggestion, result.error = "failed", e.code, f"http_{e.code}", "check_url_or_stop", repr(e)
    except urllib.error.URLError as e:
        result.status, result.reason, result.suggestion, result.error = "failed", "url_error", "check_network_or_url", repr(e)
    except TimeoutError as e:
        result.status, result.reason, result.suggestion, result.error = "failed", "timeout", "ask_user_or_increase_timeout", repr(e)
    except Exception as e:
        result.status, result.reason, result.suggestion, result.error = "failed", "exception", "inspect_meta", repr(e) + "\n" + traceback.format_exc(limit=3)
    finally:
        result.elapsed_sec = round(time.time() - started, 3)
        write_json(meta_path, asdict(result))
    return result, discovered


def grade_results(results: List[PageResult]) -> Tuple[str, bool, str]:
    if not results:
        return "D", False, "没有采集到页面"
    fetched = [r for r in results if r.status == "fetched"]
    high = [r for r in fetched if r.quality_score >= 50]
    entry = results[0]
    bad_reasons = {r.reason for r in results if r.reason in {"block_page", "js_shell", "timeout", "http_403", "http_429"}}
    if entry.status != "fetched" or bad_reasons:
        return "D", False, f"入口失败或存在关键失败：{','.join(sorted(bad_reasons)) or entry.reason}"
    if len(high) >= 2:
        return "A", True, "入口页和关键页面质量较高"
    if fetched and max(r.quality_score for r in fetched) >= 40:
        return "B", True, "有可用内容，但页面数量或质量一般"
    return "C", False, "内容偏少或结构不完整"


def write_report(out_dir: Path, summary: dict) -> None:
    lines = [
        "# 采集报告", "",
        f"- 版本：{summary['scraper_version']}",
        f"- 入口：{summary['entry_url']}",
        f"- 等级：{summary['grade']}",
        f"- 可进入整理：{summary['ready_for整理']}",
        f"- 原因：{summary['reason']}",
        f"- 输出目录：{summary['out_dir']}", "",
        "## 统计", "",
        f"- 总数：{summary['total']}",
        f"- 成功：{summary['fetched']}",
        f"- 失败：{summary['failed']}",
        f"- 跳过：{summary['skipped']}", "",
        "## 页面", "",
        "| 状态 | 分数 | 字数 | 标题 | URL | 文本文件 |",
        "|---|---:|---:|---|---|---|",
    ]
    for r in summary["results"]:
        title = (r.get("title") or "").replace("|", " ")[:80]
        lines.append(f"| {r.get('status')}:{r.get('reason')} | {r.get('quality_score')} | {r.get('text_chars')} | {title} | {r.get('url')} | {r.get('extracted_path')} |")
    lines += ["", "## 建议", "", f"- {summary['next_action']}"]
    (out_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")


def load_config(path: Optional[str]) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else {}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="scrape skill 本地纯采集器")
    ap.add_argument("--url", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--config")
    ap.add_argument("--mode", default="auto", choices=["auto", "single", "site-lite"])
    ap.add_argument("--max-pages", type=int, default=3)
    ap.add_argument("--max-items-per-list", type=int, default=20, help="单个栏目/列表页默认最多采集条数；全量采集需先确认")
    ap.add_argument("--timeout", type=int, default=10)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--total-timeout", type=int, default=90)
    ap.add_argument("--discover-sitemap", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--links-only", action="store_true")
    ap.add_argument("--include", default="")
    ap.add_argument("--exclude", default="")
    ap.add_argument("--report-md", action="store_true")
    ap.add_argument("--handoff", action="store_true")
    ap.add_argument("--preserve", action="store_true")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    url = normalize_url(cfg.get("url", args.url))
    if not url:
        print("无效 URL", file=sys.stderr); return 2
    timeout = int(cfg.get("timeout", args.timeout)); max_pages = int(cfg.get("max_pages", args.max_pages))
    max_items_per_list = int(cfg.get("max_items_per_list", args.max_items_per_list))
    workers = max(1, min(int(cfg.get("workers", args.workers)), 4)); total_timeout = int(cfg.get("total_timeout", args.total_timeout))
    mode = cfg.get("mode", args.mode); discover_sitemap = bool(cfg.get("discover_sitemap", args.discover_sitemap))
    dry_run = bool(cfg.get("dry_run", args.dry_run)); links_only = bool(cfg.get("links_only", args.links_only))
    include = cfg.get("include", args.include); exclude = cfg.get("exclude", args.exclude)
    report_md = bool(cfg.get("report_md", args.report_md)); handoff_enabled = bool(cfg.get("handoff", args.handoff))
    preserve = bool(cfg.get("preserve", args.preserve))

    out_dir = Path(args.out) / f"{safe_domain(url)}-{now_ts()}"
    for sub in ["raw", "extracted", "meta", "logs"]:
        (out_dir / sub).mkdir(parents=True, exist_ok=True)
    candidates_path, resources_path = out_dir / "candidates.jsonl", out_dir / "resources.jsonl"
    effective_max_pages = min(max_pages, max_items_per_list)
    run_config = {"scraper_version": SCRAPER_VERSION, "url": url, "mode": mode, "max_pages": max_pages, "effective_max_pages": effective_max_pages, "max_items_per_list": max_items_per_list, "timeout": timeout, "workers": workers, "total_timeout": total_timeout, "discover_sitemap": discover_sitemap, "dry_run": dry_run, "links_only": links_only, "include": include, "exclude": exclude, "preserve": preserve, "started_at": now_ts()}
    write_json(out_dir / "config.json", run_config)

    start = time.time()
    initial = [QueueItem(url=url, source="entry", depth=0, priority=100, selected=True)]
    if discover_sitemap and mode != "single":
        initial.extend(discover_known_feeds(url, timeout=timeout, limit=effective_max_pages * 5))
    selected = filter_candidates(initial, url, include, exclude, effective_max_pages, resources_path, candidates_path)
    if not selected:
        selected = [initial[0]]

    results: List[PageResult] = []
    content_hashes = set()
    pending = selected[:]

    if dry_run:
        grade, ready, reason = "C", False, "dry-run 只生成候选链接，未抓正文"
        summary = {"scraper_version": SCRAPER_VERSION, "out_dir": str(out_dir), "entry_url": url, "grade": grade, "ready_for整理": ready, "reason": reason, "total": 0, "fetched": 0, "failed": 0, "skipped": 0, "usable_pages": [], "failed_pages": [], "skipped_pages": [], "results": [], "next_action": "如候选链接符合预期，可去掉 --dry-run 执行采集。", "finished_at": now_ts()}
        write_json(out_dir / "index.json", summary)
        if report_md: write_report(out_dir, summary)
        if handoff_enabled: write_json(out_dir / "handoff.json", {"ready_for整理": ready, "grade": grade, "reason": reason, "recommended_inputs": [], "do_not_read_by_default": ["raw/"], "raw_available": False, "meta_available": False})
        print(f"dry-run 完成，输出目录: {out_dir}")
        return 0

    while pending and len(results) < effective_max_pages:
        if time.time() - start > total_timeout:
            break
        batch = pending[:workers]; pending = pending[workers:]
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(process_one, item, out_dir, timeout, url, content_hashes, links_only, preserve, resources_path) for item in batch]
            for fut in concurrent.futures.as_completed(futs):
                result, discovered = fut.result(); results.append(result)
                append_jsonl(out_dir / "queue.jsonl", asdict(result))
                print(f"[{result.status}] {result.reason} score={result.quality_score} {result.url}")
                if mode != "single" and not links_only and len(results) < effective_max_pages:
                    extra = filter_candidates(discovered, url, include, exclude, effective_max_pages - len(results), resources_path, candidates_path)
                    known = {i.url for i in pending} | {r.url for r in results}
                    pending.extend([i for i in extra if i.url not in known])
                    pending = sorted(pending, key=lambda x: x.priority, reverse=True)
                if len(results) >= effective_max_pages or time.time() - start > total_timeout:
                    break

    grade, ready, reason = grade_results(results)
    usable = [asdict(r) for r in results if r.status == "fetched" and r.quality_score >= 20]
    failed = [asdict(r) for r in results if r.status == "failed"]
    skipped = [asdict(r) for r in results if r.status == "skipped"]
    next_action = "可进入整理阶段。" if ready else "不建议直接整理；请查看 report/meta 后决定是否继续、换入口或升级。"
    if max_pages > max_items_per_list:
        next_action += f" 已按单栏目默认上限 {max_items_per_list} 条执行；如需全量采集，请先向用户确认。"
    summary = {"scraper_version": SCRAPER_VERSION, "out_dir": str(out_dir), "entry_url": url, "grade": grade, "ready_for整理": ready, "reason": reason, "total": len(results), "fetched": sum(1 for r in results if r.status == "fetched"), "failed": len(failed), "skipped": len(skipped), "usable_pages": usable, "failed_pages": failed, "skipped_pages": skipped, "results": [asdict(r) for r in results], "next_action": next_action, "finished_at": now_ts()}
    write_json(out_dir / "index.json", summary)
    if report_md: write_report(out_dir, summary)
    if handoff_enabled:
        write_json(out_dir / "handoff.json", {"ready_for整理": ready, "grade": grade, "reason": reason, "recommended_inputs": [r["extracted_path"] for r in usable[:5] if r.get("extracted_path")], "do_not_read_by_default": ["raw/"], "raw_available": bool(results) and not links_only, "meta_available": bool(results), "report": str(out_dir / "report.md"), "index": str(out_dir / "index.json")})
    print("\n完成")
    print(f"质量等级: {grade} ready={ready}")
    print(f"输出目录: {out_dir}")
    print(f"成功: {summary['fetched']} 失败: {summary['failed']} 跳过: {summary['skipped']}")
    print(next_action)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
