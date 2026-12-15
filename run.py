"""AI Digest: scraping berita & pemakaian AI dari X dan Threads, lalu diringkas Gemini.

Pemakaian:
    python run.py login            # sekali saja: login manual akun cadangan
    python run.py                  # scrape + digest + terbitkan ke GitHub Pages
    python run.py scrape           # hanya scraping
    python run.py digest           # hanya buat + terbitkan digest dari data yang ada
    python run.py digest --no-ai   # digest tanpa AI (daftar postingan teratas)
    python run.py publish          # ulangi push ke GitHub bila sebelumnya gagal
    python run.py serve            # buka website di http://localhost:8000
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
            # Kegagalan satu platform tidak boleh menggagalkan platform lain atau digest.
            if cfg.get("platforms", {}).get("x", True):
                print("\n== X ==")
                try:
                    posts = x_scraper.scrape(ctx, keywords, cfg.get("x", {}), hours, delay)
                    total += save_posts(posts)
                    print(f"  Total X: {len(posts)}")
                except x_scraper.NotLoggedIn as e:
                    print(f"  [!] {e}")
                except Exception as e:
                    print(f"  [!] Scraping X gagal: {type(e).__name__}: {e}")
            if cfg.get("platforms", {}).get("threads", True):
                print("\n== Threads ==")
                try:
                    posts = threads_scraper.scrape(ctx, keywords, cfg.get("threads", {}), hours, delay)
                    total += save_posts(posts)
                    print(f"  Total Threads: {len(posts)}")
                except Exception as e:
                    print(f"  [!] Scraping Threads gagal: {type(e).__name__}: {e}")
        finally:
            ctx.close()
    print(f"\nTersimpan {total} postingan ke data/posts.db")
    return total


def web_cfg(cfg: dict) -> dict:
    w = cfg.get("web", {}) or {}
    return {
        "publish": bool(w.get("publish", True)),
        "repo": w.get("repo", ""),
        "branch": w.get("branch", "gh-pages"),
        "site_url": (w.get("site_url") or "").rstrip("/") + "/",
        "commit_name": w.get("commit_name", ""),
        "commit_email": w.get("commit_email", ""),
    }


def prepare_site(w: dict) -> bool:
    """Siapkan repo site/. False (dengan pesan) bila gagal, agar digest tetap tersimpan lokal."""
    import subprocess
    from aidigest import site
    try:
        site.ensure_site_repo(w["repo"], w["branch"], w["commit_name"], w["commit_email"])
        return True
    except (RuntimeError, subprocess.CalledProcessError) as e:
        detail = getattr(e, "stderr", "") or ""
        print(f"  [!] Gagal menyiapkan repo website: {e} {detail.strip()}")
        print("      Digest tetap tersimpan lokal; coba lagi nanti dengan: python run.py publish")
        return False


def publish_and_open(w: dict, digest_id: str, open_browser: bool) -> bool:
    from aidigest import site
    print("Menerbitkan ke GitHub Pages...")
    if not site.publish(digest_id, w["branch"]):
        return False
    url = f"{w['site_url']}#{digest_id}"
    print("Menunggu GitHub Pages memperbarui website (maks. 3 menit)...")
    if site.wait_until_live(w["site_url"], digest_id):
        print(f"Online di {url}")
        if open_browser:
            webbrowser.open(url)
    else:
        print(f"  [!] Website belum menampilkan digest ini. Kalau GitHub Pages belum diaktifkan,\n"
              f"      aktifkan di {w['repo'].removesuffix('.git')}/settings/pages (branch "
              f"{w['branch']}, folder / (root)). Setelah aktif, buka: {url}")
    return True


def cmd_digest(cfg: dict, use_ai: bool = True, open_browser: bool = True) -> None:
    from aidigest import site
    from aidigest.storage import load_recent

    hours = int(cfg.get("hours_back", 24))
    s = cfg.get("summary", {})
    model = s.get("model", "gemini-3.8-flash")
    posts = sorted(load_recent(hours), key=lambda p: p.engagement, reverse=True)
    posts = posts[: int(s.get("max_posts", 150))]
    if not posts:
        print("Belum ada postingan dalam rentang waktu ini. Jalankan scraping dulu.")
        return

    digest = None
    if use_ai:
        from aidigest.summarizer import summarize
        print(f"\nMeringkas {len(posts)} postingan dengan {model}...")
        try:
            digest = summarize(posts, model, hours, s.get("language", "Indonesia"))
        except Exception as e:
            print(f"  [!] Gagal meringkas: {e}\n  Membuat digest tanpa AI sebagai gantinya.")

    w = web_cfg(cfg)
    data = site.build_digest(posts, digest, hours, model)
    if w["publish"]:
        w["publish"] = prepare_site(w)
    print(f"Digest disimpan: {site.write_site(data)}")

    if w["publish"] and publish_and_open(w, data["id"], open_browser):
        return
    if open_browser:
        cmd_serve()


def cmd_publish(cfg: dict) -> None:
    import json
    from aidigest import site

    w = web_cfg(cfg)
    index_path = site.SITE_DIR / "data" / "index.json"
    if not index_path.exists():
        print("Belum ada digest. Jalankan: python run.py")
        return
    if not prepare_site(w):
        return
    latest = json.loads(index_path.read_text(encoding="utf-8"))[0]["id"]
    publish_and_open(w, latest, open_browser=True)


def cmd_serve(port: int = 8000) -> None:
    """Buka website di http://localhost:8000 (tanpa internet)."""
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from aidigest import site

    if not (site.SITE_DIR / "index.html").exists():
        print("Belum ada digest. Jalankan: python run.py")
        return
    handler = partial(SimpleHTTPRequestHandler, directory=str(site.SITE_DIR))
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        url = f"http://localhost:{port}/"
        print(f"Website lokal: {url}  (Ctrl+C untuk berhenti)")
        webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


def main() -> None:
    load_dotenv(ROOT / ".env")
    ap = argparse.ArgumentParser(description="AI Digest dari X dan Threads")
    ap.add_argument("command", nargs="?", default="all",
                    choices=["all", "login", "scrape", "digest", "publish", "serve"])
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
    elif args.command == "publish":
        cmd_publish(cfg)
    elif args.command == "serve":
        cmd_serve()
    else:
        cmd_scrape(cfg)
        cmd_digest(cfg, not args.no_ai, not args.no_open)


if __name__ == "__main__":
    main()
