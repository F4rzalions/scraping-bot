"""Website digest: simpan digest sebagai JSON lalu terbitkan ke GitHub Pages.

Struktur folder site/ (repo git sendiri, branch gh-pages):
    index.html, app.js, style.css   <- disalin dari folder web/
    data/index.json                 <- daftar semua digest (arsip)
    data/digests/<id>.json          <- satu digest lengkap + postingannya
"""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .storage import Post, to_dict
from .summarizer import Digest

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
SITE_DIR = ROOT / "site"


def build_digest(posts: list[Post], digest: Digest | None, hours: int, model: str) -> dict:
    """posts harus berurutan sama dengan yang dikirim ke AI (P1, P2, ...)."""
    now = datetime.now()
    pid_to_uid = {f"P{i}": p.uid for i, p in enumerate(posts, 1)}
    kategori: dict[str, str] = {}

    def items(name: str) -> list[dict]:
        if not digest:
            return []
        out = []
        for it in getattr(digest, name):
            uids = [pid_to_uid[s] for s in it.sumber if s in pid_to_uid]
            for u in uids:
                kategori.setdefault(u, name)
            out.append({"judul": it.judul, "ringkasan": it.ringkasan,
                        "tips": it.tips, "sumber": uids})
        return out

    berita, pemakaian = items("berita"), items("pemakaian")
    post_dicts = []
    for p in posts:
        d = to_dict(p)
        d["kategori"] = kategori.get(p.uid, "lainnya")
        post_dicts.append(d)

    return {
        "id": now.strftime("%Y-%m-%d_%H%M"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "hours": hours,
        "model": model if digest else None,
        "sorotan": digest.sorotan if digest else None,
        "berita": berita,
        "pemakaian": pemakaian,
        "posts": post_dicts,
    }


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=SITE_DIR, capture_output=True,
                          text=True, encoding="utf-8", check=check)


def ensure_site_repo(repo_url: str, branch: str) -> None:
    """Siapkan folder site/ sebagai repo git yang menunjuk ke branch gh-pages."""
    SITE_DIR.mkdir(exist_ok=True)
    if (SITE_DIR / ".git").exists():
        if _git("rev-parse", "--git-dir", check=False).returncode != 0:
            raise RuntimeError(f"Repo git di {SITE_DIR} rusak. Hapus folder itu lalu jalankan ulang; "
                               "arsip digest akan diambil kembali dari GitHub.")
        return
    _git("init", "-q")
    _git("remote", "add", "origin", repo_url)
    # Kalau branch gh-pages sudah ada di GitHub (mis. dari laptop lain), ambil isinya.
    if _git("fetch", "-q", "origin", branch, check=False).returncode == 0:
        _git("checkout", "-q", "-B", branch, f"origin/{branch}")
    else:
        _git("checkout", "-q", "-b", branch)


def write_site(digest: dict, site_dir: Path | None = None) -> Path:
    """Tulis file website + data digest ke site_dir. Mengembalikan path JSON digest."""
    site = site_dir or SITE_DIR
    (site / "data" / "digests").mkdir(parents=True, exist_ok=True)
    for f in WEB_DIR.iterdir():
        if f.is_file():
            shutil.copy2(f, site / f.name)
    (site / ".nojekyll").touch()  # GitHub Pages: sajikan file apa adanya

    path = site / "data" / "digests" / f"{digest['id']}.json"
    path.write_text(json.dumps(digest, ensure_ascii=False), encoding="utf-8")

    index_path = site / "data" / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else []
    index = [e for e in index if e["id"] != digest["id"]]
    index.append({
        "id": digest["id"],
        "created_at": digest["created_at"],
        "sorotan": digest["sorotan"],
        "n_posts": len(digest["posts"]),
        "n_x": sum(p["platform"] == "x" for p in digest["posts"]),
        "n_threads": sum(p["platform"] == "threads" for p in digest["posts"]),
    })
    index.sort(key=lambda e: e["id"], reverse=True)
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def publish(digest_id: str, branch: str) -> bool:
    """Commit dan push folder site/ ke GitHub. True bila berhasil."""
    _git("add", "-A")
    if _git("diff", "--cached", "--quiet", check=False).returncode == 0:
        print("  Tidak ada perubahan untuk diterbitkan.")
        return True
    _git("commit", "-q", "-m", f"Digest {digest_id}")
    res = _git("push", "-q", "origin", branch, check=False)
    if res.returncode != 0:
        print(f"  [!] Gagal push ke GitHub:\n{res.stderr.strip()}")
        print("  Digest tetap tersimpan lokal; coba lagi dengan: python run.py publish")
        return False
    return True
