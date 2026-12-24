"""איסוף RSS מרשימה לבנה בלבד וסינון שכבה ראשונה נגד פרסום מפורש."""
from __future__ import annotations

import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

USER_AGENT = "Mozilla/5.0 (compatible; DailyEconomyBriefing/1.0)"
TAG_RE = re.compile(r"<[^>]+>")


def _clean_text(value: str) -> str:
    if not value:
        return ""
    text = html.unescape(value)
    text = TAG_RE.sub(" ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def load_sources(config_path: Path) -> dict:
    return json.loads(config_path.read_text(encoding="utf-8"))


PAYWALL_URL_PATTERNS = (
    "/investingclub/",
    "cnbc.com/pro/",
    "ft.com/",
    "wsj.com/",
    "themarker.com/",
    "bloomberg.com/news/",
)


def _detect_access(url: str, default_access: str = "open") -> str:
    low = (url or "").lower()
    if any(p in low for p in PAYWALL_URL_PATTERNS):
        return "paywall"
    return default_access


def _is_explicit_promo(text: str, url: str, block_keywords: list[str]) -> bool:
    hay = f"{text} {url}".lower()
    return any(kw.lower() in hay for kw in block_keywords)


def _parse_rss(xml_bytes: bytes, source_meta: dict, category: str, block_keywords: list[str], limit: int = 12) -> tuple[list[dict], int]:
    items: list[dict] = []
    blocked = 0
    root = ET.fromstring(xml_bytes)

    entries = root.findall(".//item")
    if not entries:
        entries = root.findall(".//{http://www.w3.org/2005/Atom}entry")

    for entry in entries[:limit]:
        title = _clean_text(entry.findtext("title") or entry.findtext("{http://www.w3.org/2005/Atom}title") or "")
        desc = _clean_text(
            entry.findtext("description")
            or entry.findtext("{http://www.w3.org/2005/Atom}summary")
            or ""
        )
        link = (entry.findtext("link") or "").strip()
        if not link:
            link_el = entry.find("{http://www.w3.org/2005/Atom}link")
            if link_el is not None:
                link = (link_el.attrib.get("href") or "").strip()

        if not title or not link:
            continue

        if _is_explicit_promo(f"{title} {desc}", link, block_keywords):
            blocked += 1
            continue

        items.append({
            "category": category,
            "region": "israel" if category in ("israel_news", "private_assets") else "global",
            "title": title,
            "snippet": desc[:600],
            "url": link,
            "source": source_meta.get("name", ""),
            "access": _detect_access(link, source_meta.get("access", "open")),
        })
    return items, blocked


def fetch_all_news(config_path: Path) -> tuple[list[dict], int]:
    cfg = load_sources(config_path)
    block_keywords = cfg.get("promo_block_keywords", [])
    collected: list[dict] = []
    seen_urls: set[str] = set()
    blocked_total = 0

    for category in ("israel_news", "global_news", "private_assets"):
        for src in cfg.get(category, []):
            if src.get("type") == "page_ref":
                continue
            url = src.get("url", "")
            if not url:
                continue
            try:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    raw = resp.read()
                parsed, blocked = _parse_rss(raw, src, category, block_keywords)
                blocked_total += blocked
                for it in parsed:
                    if it["url"] in seen_urls:
                        continue
                    seen_urls.add(it["url"])
                    collected.append(it)
            except Exception as exc:
                print(f"[fetch_news] שגיאה במשיכת {src.get('name')}: {exc}")

    return collected, blocked_total
