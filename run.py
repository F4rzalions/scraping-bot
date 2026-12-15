"""AI Digest: scraping berita & pemakaian AI dari X dan Threads, lalu diringkas Gemini.

Pemakaian:
    python run.py login            # sekali saja: login manual akun cadangan
    python run.py                  # scrape + buat digest + buka di browser
    python run.py scrape           # hanya scraping
    python run.py digest           # hanya buat digest dari data yang sudah ada
    python run.py digest --no-ai   # digest tanpa AI (daftar postingan teratas)
"""
from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")  # emoji/teks non-ASCII aman di terminal Windows


def load_config() -> dict:
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def all_keywords(cfg: dict) -> list[str]:
    kw = cfg.get("keywords", {})
    if isinstance(kw, dict):
        return [k for group in kw.values() for k in (group or [])]
    return list(kw)


def cmd_login(cfg: dict) -> None:
    from playwright.sync_api import sync_playwright
    from aidigest.browser import launch

    b = cfg.get("browser", {})
    with sync_playwright() as pw:
        ctx = launch(pw, b.get("channel", "msedge"), headless=False)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://x.com/login")
        ctx.new_page().goto("https://www.threads.com/login")
        print("\nSilakan login dengan AKUN CADANGAN di kedua tab (X dan Threads).")
        input("Setelah selesai login di keduanya, tekan Enter di sini... ")
        ctx.close()
    print("Sesi login tersimpan di folder browser_profile/.")


def cmd_scrape(cfg: dict) -> int:
    from playwright.sync_api import sync_playwright
    from aidigest import threads_scraper, x_scraper
    from aidigest.browser import launch
    from aidigest.storage import save_posts

    b = cfg.get("browser", {})
    delay = (float(b.get("min_delay", 4)), float(b.get("max_delay", 9)))
    hours = int(cfg.get("hours_back", 24))
    keywords = all_keywords(cfg)
    total = 0

    with sync_playwright() as pw:
        ctx = launch(pw, b.get("channel", "msedge"), headless=bool(b.get("headless", False)))
        try:
            if cfg.get("platforms", {}).get("x", True):
                print("\n== X ==")
                try:
                    posts = x_scraper.scrape(ctx, keywords, cfg.get("x", {}), hours, delay)
                    total += save_posts(posts)
                    print(f"  Total X: {len(posts)}")
                except x_scraper.NotLoggedIn as e:
                    print(f"  [!] {e}")
            if cfg.get("platforms", {}).get("threads", True):
                print("\n== Threads ==")
                posts = threads_scraper.scrape(ctx, keywords, cfg.get("threads", {}), hours, delay)
                total += save_posts(posts)
                print(f"  Total Threads: {len(posts)}")
        finally:
            ctx.close()
    print(f"\nTersimpan {total} postingan ke data/posts.db")
    return total


def cmd_digest(cfg: dict, use_ai: bool = True, open_browser: bool = True) -> Path | None:
    from aidigest.render import render
    from aidigest.storage import load_recent

    hours = int(cfg.get("hours_back", 24))
    s = cfg.get("summary", {})
    posts = sorted(load_recent(hours), key=lambda p: p.engagement, reverse=True)
    posts = posts[: int(s.get("max_posts", 150))]
    if not posts:
        print("Belum ada postingan dalam rentang waktu ini. Jalankan scraping dulu.")
        return None

    digest = None
    if use_ai:
        from aidigest.summarizer import summarize
        print(f"\nMeringkas {len(posts)} postingan dengan {s.get('model')}...")
        try:
            digest = summarize(posts, s.get("model", "gemini-2.5-flash"), hours,
                               s.get("language", "Indonesia"))
        except Exception as e:
            print(f"  [!] Gagal meringkas: {e}\n  Membuat digest tanpa AI sebagai gantinya.")

    path = render(posts, digest, hours)
    print(f"Digest: {path}")
    if open_browser:
        webbrowser.open(path.as_uri())
    return path


def main() -> None:
    load_dotenv(ROOT / ".env")
    ap = argparse.ArgumentParser(description="AI Digest dari X dan Threads")
    ap.add_argument("command", nargs="?", default="all",
                    choices=["all", "login", "scrape", "digest"])
    ap.add_argument("--no-ai", action="store_true", help="buat digest tanpa ringkasan AI")
    ap.add_argument("--no-open", action="store_true", help="jangan buka browser otomatis")
    args = ap.parse_args()
    cfg = load_config()

    if args.command == "login":
        cmd_login(cfg)
    elif args.command == "scrape":
        cmd_scrape(cfg)
    elif args.command == "digest":
        cmd_digest(cfg, not args.no_ai, not args.no_open)
    else:
        cmd_scrape(cfg)
        cmd_digest(cfg, not args.no_ai, not args.no_open)


if __name__ == "__main__":
    main()
