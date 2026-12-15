"""Scraper pencarian Threads.

Threads menyimpan data postingan sebagai JSON, baik di tag
<script type="application/json"> saat halaman dimuat maupun di respons GraphQL
saat digulir. Script ini mengambil keduanya, lalu mencari objek "post"
(yang punya caption, taken_at, code, dan user).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from playwright.sync_api import BrowserContext, Response

from .browser import human_pause, iter_dicts, safe_json
from .storage import Post

JS_HIDDEN_DATA = """
() => Array.from(document.querySelectorAll('script[type="application/json"]'))
        .map(s => s.textContent)
        .filter(t => t && t.includes('thread_items'))
"""


def parse_posts(payload, keyword: str) -> list[Post]:
    posts = []
    for d in iter_dicts(payload):
        if not all(k in d for k in ("caption", "taken_at", "code", "user")):
            continue
        caption = d.get("caption") or {}
        text = caption.get("text") if isinstance(caption, dict) else None
        user = (d.get("user") or {}).get("username")
        if not text or not user or not d.get("taken_at"):
            continue
        info = d.get("text_post_app_info") or {}
        posts.append(Post(
            platform="threads",
            post_id=str(d.get("pk") or d["code"]),
            author=user,
            text=text,
            url=f"https://www.threads.com/@{user}/post/{d['code']}",
            created_at=datetime.fromtimestamp(int(d["taken_at"]), tz=timezone.utc).isoformat(),
            likes=int(d.get("like_count") or 0),
            reposts=int(info.get("repost_count") or 0) + int(info.get("quote_count") or 0),
            replies=int(info.get("direct_reply_count") or 0),
            lang="",
            keyword=keyword,
        ))
    return posts


def scrape(ctx: BrowserContext, keywords: list[str], cfg: dict, hours_back: int,
           delay: tuple[float, float]) -> list[Post]:
    page = ctx.new_page()
    captured: list[Response] = []
    page.on("response", lambda r: captured.append(r) if "graphql" in r.url else None)

    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_back)
    min_likes = int(cfg.get("min_likes", 0))
    flt = cfg.get("filter", "recent")
    results: dict[str, Post] = {}

    for i, kw in enumerate(keywords, 1):
        captured.clear()
        url = f"https://www.threads.com/search?q={quote(kw)}&serp_type=default"
        if flt:
            url += f"&filter={flt}"
        print(f"  [Threads {i}/{len(keywords)}] {kw}")
        try:
            page.goto(url, wait_until="domcontentloaded")
            human_pause(3, 5)
            if "/login" in page.url:
                print("      [!] Diarahkan ke halaman login. Jalankan: python run.py login")
                break
            payloads = [safe_json(t) for t in page.evaluate(JS_HIDDEN_DATA)]
            for _ in range(int(cfg.get("scrolls_per_keyword", 6))):
                page.mouse.wheel(0, 2500)
                human_pause(1.5, 3.0)
        except Exception as e:  # satu kata kunci gagal: lanjut ke berikutnya
            msg = getattr(e, "message", str(e)).splitlines()[0]
            print(f"      [!] Gagal memproses kata kunci ini: {msg}")
            human_pause(*delay)
            continue

        if any(r.status == 429 for r in captured):
            print("      [!] Threads membatasi permintaan (HTTP 429). Scraping Threads dihentikan"
                  " untuk run ini; coba lagi beberapa jam lagi.")
            break

        for resp in captured:
            try:
                payloads.append(resp.json())
            except Exception:
                continue

        found = 0
        for payload in payloads:
            if payload is None:
                continue
            for p in parse_posts(payload, kw):
                if (datetime.fromisoformat(p.created_at) >= cutoff
                        and p.likes >= min_likes and p.uid not in results):
                    results[p.uid] = p
                    found += 1
        print(f"      -> {found} postingan baru")
        human_pause(*delay)

    page.close()
    return list(results.values())
