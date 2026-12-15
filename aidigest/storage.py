"""Penyimpanan postingan ke SQLite (data/posts.db)."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "posts.db"


@dataclass
class Post:
    platform: str          # "x" atau "threads"
    post_id: str
    author: str
    text: str
    url: str
    created_at: str        # ISO 8601 UTC
    likes: int = 0
    reposts: int = 0
    replies: int = 0
    lang: str = ""
    keyword: str = ""

    @property
    def uid(self) -> str:
        return f"{self.platform}:{self.post_id}"

    @property
    def engagement(self) -> int:
        return self.likes + 2 * self.reposts + self.replies


SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    uid        TEXT PRIMARY KEY,
    platform   TEXT NOT NULL,
    post_id    TEXT NOT NULL,
    author     TEXT,
    text       TEXT,
    url        TEXT,
    created_at TEXT,
    likes      INTEGER,
    reposts    INTEGER,
    replies    INTEGER,
    lang       TEXT,
    keyword    TEXT,
    scraped_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_posts_created ON posts(created_at);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    return conn


def save_posts(posts: list[Post]) -> int:
    """Simpan / perbarui postingan. Mengembalikan jumlah baris yang ditulis."""
    if not posts:
        return 0
    now = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        conn.executemany(
            """
            INSERT INTO posts (uid, platform, post_id, author, text, url, created_at,
                               likes, reposts, replies, lang, keyword, scraped_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(uid) DO UPDATE SET
                likes=excluded.likes, reposts=excluded.reposts,
                replies=excluded.replies, scraped_at=excluded.scraped_at
            """,
            [
                (p.uid, p.platform, p.post_id, p.author, p.text, p.url, p.created_at,
                 p.likes, p.reposts, p.replies, p.lang, p.keyword, now)
                for p in posts
            ],
        )
    return len(posts)


def load_recent(hours: int) -> list[Post]:
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    with connect() as conn:
        rows = conn.execute(
            """SELECT platform, post_id, author, text, url, created_at,
                      likes, reposts, replies, lang, keyword
               FROM posts WHERE created_at >= ?""",
            (since,),
        ).fetchall()
    return [Post(*r) for r in rows]


def to_dict(p: Post) -> dict:
    d = asdict(p)
    d["uid"] = p.uid
    return d
