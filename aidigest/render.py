"""Membuat file HTML digest."""
from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path

from .storage import Post
from .summarizer import Digest, Item

OUT_DIR = Path(__file__).resolve().parent.parent / "digest"

CSS = """
:root{--bg:#f7f7f5;--card:#fff;--text:#1d1d1f;--muted:#6b6b70;--line:#e4e4e0;
--accent:#2f6fde;--x:#111;--threads:#7a3fd1}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--card:#1e1e21;--text:#ececef;
--muted:#9a9aa2;--line:#2e2e33;--accent:#6b9cff;--x:#ddd;--threads:#b58cff}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:860px;margin:0 auto;padding:40px 20px 80px}
h1{font-size:28px;margin:0 0 4px} .meta{color:var(--muted);font-size:14px}
.sorotan{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--accent);
border-radius:10px;padding:16px 20px;margin:24px 0}
h2{font-size:20px;margin:36px 0 12px;padding-bottom:6px;border-bottom:1px solid var(--line)}
.item{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 20px;margin:12px 0}
.item h3{margin:0 0 6px;font-size:17px} .item p{margin:6px 0}
.tips{background:color-mix(in srgb,var(--accent) 10%,transparent);border-radius:8px;padding:8px 12px;font-size:15px}
.src{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.src a,.post a{color:var(--accent);text-decoration:none}
.chip{font-size:13px;border:1px solid var(--line);border-radius:999px;padding:2px 10px}
.post{border-bottom:1px solid var(--line);padding:12px 0}
.post .who{font-size:14px;color:var(--muted)}
.post .txt{white-space:pre-wrap;margin:4px 0}
.pf-x{color:var(--x);font-weight:600} .pf-threads{color:var(--threads);font-weight:600}
details summary{cursor:pointer;color:var(--muted)}
"""


def _post_chip(p: Post) -> str:
    return (f'<a class="chip" href="{escape(p.url)}" target="_blank" rel="noopener">'
            f'<span class="pf-{p.platform}">{"X" if p.platform == "x" else "Threads"}</span> '
            f'@{escape(p.author)} · {p.likes} ♥</a>')


def _items(items: list[Item], id_map: dict[str, Post]) -> str:
    out = []
    for it in items:
        chips = "".join(_post_chip(id_map[s]) for s in it.sumber if s in id_map)
        tips = f'<p class="tips"><b>Cara meniru:</b> {escape(it.tips)}</p>' if it.tips else ""
        out.append(f'<div class="item"><h3>{escape(it.judul)}</h3>'
                   f'<p>{escape(it.ringkasan)}</p>{tips}<div class="src">{chips}</div></div>')
    return "\n".join(out) or '<p class="meta">Tidak ada.</p>'


def _post_list(posts: list[Post]) -> str:
    out = []
    for p in posts:
        out.append(
            f'<div class="post"><div class="who"><span class="pf-{p.platform}">'
            f'{"X" if p.platform == "x" else "Threads"}</span> · @{escape(p.author)} · '
            f'{p.likes} ♥ · {p.reposts} ⟲ · {p.replies} 💬 · kata kunci: {escape(p.keyword)}</div>'
            f'<div class="txt">{escape(p.text)}</div>'
            f'<a href="{escape(p.url)}" target="_blank" rel="noopener">Buka postingan →</a></div>')
    return "\n".join(out)


def render(posts: list[Post], digest: Digest | None, hours: int) -> Path:
    """posts harus dalam urutan yang sama dengan yang dikirim ke AI (P1, P2, ...)."""
    OUT_DIR.mkdir(exist_ok=True)
    now = datetime.now()
    id_map = {f"P{i}": p for i, p in enumerate(posts, 1)}
    n_x = sum(p.platform == "x" for p in posts)
    n_t = len(posts) - n_x

    if digest:
        body = (f'<div class="sorotan"><b>Sorotan:</b> {escape(digest.sorotan)}</div>'
                f'<h2>📰 Berita AI</h2>{_items(digest.berita, id_map)}'
                f'<h2>🛠️ Cara Orang Memakai AI</h2>{_items(digest.pemakaian, id_map)}'
                f'<h2>Semua postingan</h2><details><summary>Tampilkan {len(posts)} '
                f'postingan (urut engagement)</summary>{_post_list(posts)}</details>')
    else:
        body = (f'<div class="sorotan">Mode tanpa AI: berikut postingan teratas '
                f'berdasarkan engagement.</div>{_post_list(posts)}')

    html = f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Digest {now:%d %b %Y}</title><style>{CSS}</style></head>
<body><main>
<h1>AI Digest</h1>
<div class="meta">{now:%A, %d %B %Y %H:%M} · {hours} jam terakhir · {n_x} dari X, {n_t} dari Threads</div>
{body}
</main></body></html>"""

    path = OUT_DIR / f"{now:%Y-%m-%d_%H%M}.html"
    path.write_text(html, encoding="utf-8")
    return path
