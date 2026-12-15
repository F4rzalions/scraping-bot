"""Scraper pencarian X (Twitter).

Alih-alih membaca HTML (yang sering berubah), script ini "menguping" respons
JSON GraphQL `SearchTimeline` yang diterima browser saat halaman pencarian
digulir. Datanya lebih lengkap (teks penuh, jumlah like, waktu posting, bahasa).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from playwright.sync_api import BrowserContext, Error as PWError, Response

from .browser import human_pause, iter_dicts
from .storage import Post


class NotLoggedIn(RuntimeError):
    pass


def build_query(keyword: str, cfg: dict, hours_back: int) -> str:
    since = (datetime.now(timezone.utc) - timedelta(hours=hours_back)).strftime("%Y-%m-%d")
    parts = [keyword, f"since:{since}", "-filter:replies"]
    if cfg.get("min_likes"):
        parts.append(f"min_faves:{int(cfg['min_likes'])}")
    langs = cfg.get("languages") or []
    if len(langs) == 1:
        parts.append(f"lang:{langs[0]}")
    elif langs:
        parts.append("(" + " OR ".join(f"lang:{l}" for l in langs) + ")")
    return " ".join(parts)


def _username(tweet: dict) -> str:
    user = (((tweet.get("core") or {}).get("user_results") or {}).get("result") or {})
    return ((user.get("core") or {}).get("screen_name")
            or (user.get("legacy") or {}).get("screen_name")
            or "unknown")


def parse_tweets(payload: dict, keyword: str) -> list[Post]:
    posts = []
    for d in iter_dicts(payload):
        legacy = d.get("legacy")
        if not (isinstance(legacy, dict) and "full_text" in legacy and d.get("rest_id")):
            continue
        text = legacy["full_text"]
        note = (((d.get("note_tweet") or {}).get("note_tweet_results") or {}).get("result") or {})
        if note.get("text"):  # tweet panjang (> 280 karakter)
            text = note["text"]
        if text.startswith("RT @"):
            continue
        try:
            created = datetime.strptime(legacy["created_at"], "%a %b %d %H:%M:%S %z %Y")
        except (KeyError, ValueError):
            continue
        user = _username(d)
        posts.append(Post(
            platform="x",
            post_id=d["rest_id"],
            author=user,
            text=text,
            url=f"https://x.com/{user}/status/{d['rest_id']}",
            created_at=created.astimezone(timezone.utc).isoformat(),
            likes=int(legacy.get("favorite_count") or 0),
            reposts=int(legacy.get("retweet_count") or 0) + int(legacy.get("quote_count") or 0),
            replies=int(legacy.get("reply_count") or 0),
            lang=legacy.get("lang", ""),
            keyword=keyword,
        ))
    return posts


def scrape(ctx: BrowserContext, keywords: list[str], cfg: dict, hours_back: int,
           delay: tuple[float, float]) -> list[Post]:
    page = ctx.new_page()
    captured: list[Response] = []
    page.on("response", lambda r: captured.append(r) if "SearchTimeline" in r.url else None)

    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_back)
    results: dict[str, Post] = {}
    tab = cfg.get("tab", "top")

    # Cek sesi login dulu: tanpa login, X mengarahkan /home ke halaman login.
    try:
        page.goto("https://x.com/home", wait_until="domcontentloaded")
        human_pause(3, 5)
    except PWError:
        pass
    if not page.url.startswith("https://x.com/home"):
        page.close()
        raise NotLoggedIn("Belum login ke X. Jalankan: python run.py login")

    for i, kw in enumerate(keywords, 1):
        captured.clear()
        q = build_query(kw, cfg, hours_back)
        url = f"https://x.com/search?q={quote(q)}&src=typed_query" + ("&f=live" if tab == "live" else "")
        print(f"  [X {i}/{len(keywords)}] {kw}")
        try:
            page.goto(url, wait_until="domcontentloaded")
            human_pause(3, 5)
            for _ in range(int(cfg.get("scrolls_per_keyword", 6))):
                page.mouse.wheel(0, 2500)
                human_pause(1.5, 3.0)
        except Exception as e:  # satu kata kunci gagal: lanjut ke berikutnya
            msg = getattr(e, "message", str(e)).splitlines()[0]
            print(f"      [!] Gagal memproses kata kunci ini: {msg}")
            human_pause(*delay)
            continue

        if any(r.status == 429 for r in captured):
            # Terus mencoba saat dibatasi memperbesar risiko akun di-suspend.
            print("      [!] X membatasi permintaan (HTTP 429). Scraping X dihentikan untuk run ini;"
                  " coba lagi beberapa jam lagi.")
            break

        found = 0
        for resp in captured:
            try:
                payload = resp.json()
            except Exception:
                continue
            for p in parse_tweets(payload, kw):
                if datetime.fromisoformat(p.created_at) >= cutoff and p.uid not in results:
                    results[p.uid] = p
                    found += 1
        print(f"      -> {found} tweet baru")
        if not captured:
            print("      [!] Tidak ada respons pencarian dari X (halaman mungkin berubah atau dibatasi).")
        human_pause(*delay)

    page.close()
    return list(results.values())
