"""Browser tiruan untuk menguji scraper tanpa internet dan tanpa akun."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def x_tweet(rest_id: str, user: str = "penulis", likes: int = 50, hours_ago: float = 2,
            text: str = "tweet contoh") -> dict:
    created = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).strftime(
        "%a %b %d %H:%M:%S +0000 %Y")
    return {"rest_id": rest_id,
            "core": {"user_results": {"result": {"core": {"screen_name": user}}}},
            "legacy": {"full_text": text, "created_at": created, "favorite_count": likes,
                       "retweet_count": 1, "quote_count": 0, "reply_count": 2, "lang": "en"}}


def x_payload(*tweets: dict) -> dict:
    return {"data": {"search_by_raw_query": {"search_timeline": {"timeline": {"instructions": [
        {"entries": [{"content": {"itemContent": {"tweet_results": {"result": t}}}} for t in tweets]}
    ]}}}}}


def threads_post(code: str, user: str = "penulis", likes: int = 5, hours_ago: float = 2,
                 text: str = "postingan contoh") -> dict:
    taken = int((datetime.now(timezone.utc) - timedelta(hours=hours_ago)).timestamp())
    return {"pk": f"pk{code}", "code": code, "taken_at": taken, "user": {"username": user},
            "caption": {"text": text}, "like_count": likes,
            "text_post_app_info": {"repost_count": 1, "direct_reply_count": 3}}


def threads_payload(*posts: dict) -> dict:
    return {"data": {"searchResults": {"edges": [
        {"node": {"thread": {"thread_items": [{"post": p}]}}} for p in posts]}}}


class FakeResponse:
    def __init__(self, url: str, payload=None, status: int = 200):
        self.url, self._payload, self.status = url, payload, status

    def json(self):
        if self._payload is None:
            raise ValueError("bukan JSON")
        return self._payload


class _Mouse:
    def wheel(self, dx, dy):
        pass


class FakePage:
    """`script` memetakan potongan URL -> list FakeResponse, atau Exception untuk dilempar."""

    def __init__(self, script: dict, redirect_home_to: str | None = None):
        self.script, self.redirect_home_to = script, redirect_home_to
        self.url = "about:blank"
        self.mouse = _Mouse()
        self.visited: list[str] = []
        self._handlers = []

    def on(self, event, handler):
        if event == "response":
            self._handlers.append(handler)

    def goto(self, url, wait_until=None):
        self.visited.append(url)
        if url.endswith("/home"):
            self.url = self.redirect_home_to or url
            return
        self.url = url
        for key, action in self.script.items():
            if key in url:
                if isinstance(action, Exception):
                    raise action
                for resp in action:
                    for h in self._handlers:
                        h(resp)
                return

    def evaluate(self, js):
        return []

    def close(self):
        pass


class FakeContext:
    def __init__(self, page: FakePage):
        self.page = page

    def new_page(self):
        return self.page
