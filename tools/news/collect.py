"""RSS 뉴스 수집기 (GitHub Actions에서 1시간마다 실행).

사용법: python tools/news/collect.py <저장소 루트>
- tools/news/feeds.json 의 피드를 받아 data/news/feed.json(최근 7일)과
  data/news/archive/YYYY-MM.json(월별 보관, 최근 3개월)을 갱신합니다.
- 기사 본문은 저장하지 않고 제목·출처·날짜·링크·짧은 설명만 저장합니다.
- 표준 라이브러리만 사용합니다.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

KST = timezone(timedelta(hours=9))
KEEP_DAYS = 7
ARCHIVE_MONTHS = 3
DESC_LEN = 120
MAX_ITEMS = 4000
UA = "Mozilla/5.0 (compatible; pcb-registry-news/1.0; +https://mingugim33.github.io/pcb-registry/)"
ATOM = "{http://www.w3.org/2005/Atom}"


def now_kst() -> datetime:
    return datetime.now(KST)


def clean_text(value: str | None, limit: int | None = None) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", value or ""))
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[:limit].rstrip() + "…"
    return text


def parse_date(value: str | None) -> datetime | None:
    value = (value or "").strip()
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
        if parsed is not None:
            return (parsed if parsed.tzinfo else parsed.replace(tzinfo=KST)).astimezone(KST)
    except (TypeError, ValueError, IndexError):
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(value.replace("Z", "+0000"), fmt)
            return (parsed if parsed.tzinfo else parsed.replace(tzinfo=KST)).astimezone(KST)
        except ValueError:
            continue
    return None


def parse_feed(xml_bytes: bytes) -> list[dict]:
    """RSS 2.0 / Atom 공통 파싱. [{title, url, date(datetime|None), desc}]"""
    root = ET.fromstring(xml_bytes)
    entries: list[dict] = []
    for item in root.iter("item"):
        entries.append({
            "title": clean_text(item.findtext("title")),
            "url": (item.findtext("link") or "").strip(),
            "date": parse_date(item.findtext("pubDate") or item.findtext("{http://purl.org/dc/elements/1.1/}date")),
            "desc": clean_text(item.findtext("description"), DESC_LEN),
        })
    if not entries:
        for entry in root.iter(ATOM + "entry"):
            link = ""
            for node in entry.findall(ATOM + "link"):
                if node.get("rel", "alternate") == "alternate":
                    link = node.get("href", "")
                    break
            entries.append({
                "title": clean_text(entry.findtext(ATOM + "title")),
                "url": link.strip(),
                "date": parse_date(entry.findtext(ATOM + "updated") or entry.findtext(ATOM + "published")),
                "desc": clean_text(entry.findtext(ATOM + "summary"), DESC_LEN),
            })
    return [e for e in entries if e["title"] and e["url"].startswith(("https://", "http://"))]


def classify(title: str, desc: str, feed: dict, keywords: list[str]) -> str:
    if feed.get("keep_all"):
        return "업무"
    if feed.get("cat") in {"증권", "공시", "스포츠"}:
        return feed["cat"]  # 증권·공시는 업무 키워드가 있어도 자기 분류 유지
    haystack = f"{title} {desc}".casefold()
    if any(word.casefold() in haystack for word in keywords):
        return "업무"
    return feed.get("cat") or "일반"


def tag_item(title: str, desc: str, feed: dict, tag_rules: dict) -> list[str]:
    haystack = f"{title} {desc}".casefold()
    tags = [name for name, words in tag_rules.items() if any(w.casefold() in haystack for w in words)]
    if feed.get("cat") == "공시" and "공시" not in tags:
        tags.append("공시")
    return tags


def included(title: str, feed: dict) -> bool:
    words = feed.get("include")
    return not words or any(w in title for w in words)


def item_id(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.read(5_000_000)
        except urllib.error.HTTPError as exc:
            if attempt == 0 and exc.code in (429, 500, 502, 503, 504):
                time.sleep(10)
                continue
            raise
    raise RuntimeError("unreachable")


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def collect(root: Path, fetcher=fetch, now: datetime | None = None) -> dict:
    now = now or now_kst()
    config = load_json(root / "tools/news/feeds.json", {})
    keywords = config.get("business_keywords", [])
    tag_rules = config.get("tags", {})
    news_dir = root / "data/news"
    feed_path = news_dir / "feed.json"
    existing = {item["id"]: item for item in load_json(feed_path, {}).get("items", []) if "id" in item}
    status = load_json(news_dir / "status.json", {"feeds": {}})
    status.setdefault("feeds", {})
    previous_ids = sorted(existing)
    errors = 0

    for index, feed in enumerate(config.get("feeds", [])):
        if index and fetcher is fetch:
            time.sleep(2)  # 같은 사이트에 연달아 요청하지 않도록 간격
        record = status["feeds"].setdefault(feed["id"], {})
        record["name"] = feed["name"]
        try:
            entries = parse_feed(fetcher(feed["url"]))
        except Exception as exc:  # 피드 하나가 실패해도 나머지는 계속
            code = getattr(exc, "code", "")
            record.update({"last_error": f"{type(exc).__name__} {code}".strip(), "last_error_at": now.strftime("%Y-%m-%d %H:%M")})
            print(f"[실패] {feed['id']}: {type(exc).__name__} {code}")
            errors += 1
            continue
        added = 0
        for entry in entries:
            if not included(entry["title"], feed):
                continue
            when = entry["date"] or now
            if when > now + timedelta(hours=1):
                when = now
            if when < now - timedelta(days=KEEP_DAYS):
                continue  # 보관 기간보다 오래된 기사는 받지 않음
            uid = item_id(entry["url"])
            item = {
                "id": uid,
                "cat": classify(entry["title"], entry["desc"], feed, keywords),
                "tags": tag_item(entry["title"], entry["desc"], feed, tag_rules),
                "title": entry["title"],
                "desc": entry["desc"],
                "src": feed["name"],
                "date": when.strftime("%Y-%m-%d %H:%M"),
                "url": entry["url"],
            }
            if uid not in existing:
                added += 1
            existing[uid] = {**existing.get(uid, {}), **item, "date": existing.get(uid, item)["date"]}
        record.update({"last_ok_at": now.strftime("%Y-%m-%d %H:%M"), "last_count": len(entries), "last_added": added})
        print(f"[성공] {feed['id']}: {len(entries)}건, 신규 {added}건")

    cutoff = (now - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d %H:%M")
    items = sorted((i for i in existing.values() if i["date"] >= cutoff), key=lambda i: i["date"], reverse=True)[:MAX_ITEMS]
    feed_data = {"updated": now.strftime("%Y-%m-%d %H:%M"), "count": len(items), "items": items}
    if sorted(i["id"] for i in items) == previous_ids and feed_path.exists():
        # 새 기사도 만료된 기사도 없으면 파일을 그대로 둔다(불필요한 커밋 방지).
        if errors:
            save_json(news_dir / "status.json", status)
        print("변경 없음")
        return feed_data
    save_json(feed_path, feed_data)

    # 월별 보관 (최근 3개월 파일만 유지)
    archive_dir = news_dir / "archive"
    by_month: dict[str, list[dict]] = {}
    for item in items:
        by_month.setdefault(item["date"][:7], []).append(item)
    for month, month_items in by_month.items():
        path = archive_dir / f"{month}.json"
        stored = {i["id"]: i for i in load_json(path, {}).get("items", []) if "id" in i}
        for item in month_items:
            stored.setdefault(item["id"], item)
        save_json(path, {"month": month, "count": len(stored), "items": sorted(stored.values(), key=lambda i: i["date"], reverse=True)})
    keep = set()
    cursor = now.replace(day=1)
    for _ in range(ARCHIVE_MONTHS):
        keep.add(cursor.strftime("%Y-%m"))
        cursor = (cursor - timedelta(days=1)).replace(day=1)
    if archive_dir.exists():
        for path in archive_dir.glob("*.json"):
            if path.stem not in keep:
                path.unlink()

    status["updated"] = now.strftime("%Y-%m-%d %H:%M")
    save_json(news_dir / "status.json", status)
    return feed_data


if __name__ == "__main__":
    result = collect(Path(sys.argv[1] if len(sys.argv) > 1 else "."))
    print(f"저장: {result['count']}건 (최근 {KEEP_DAYS}일)")
