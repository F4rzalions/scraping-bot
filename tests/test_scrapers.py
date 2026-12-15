import unittest
from unittest import mock
from urllib.parse import quote

from aidigest import threads_scraper, x_scraper
from tests.fakes import (FakeContext, FakePage, FakeResponse, threads_payload, threads_post,
                         x_payload, x_tweet)

NO_DELAY = (0, 0)
X_CFG = {"scrolls_per_keyword": 1, "min_likes": 10, "languages": ["en", "id"]}


def kw(word: str) -> str:
    """Potongan URL yang unik untuk kata kunci tertentu."""
    return f"q={quote(word)}%20"


@mock.patch("aidigest.x_scraper.human_pause", lambda *a: None)
class XScraperTest(unittest.TestCase):
    def test_parse_long_tweet_and_skip_retweet(self):
        long = x_tweet("1", text="pendek")
        long["note_tweet"] = {"note_tweet_results": {"result": {"text": "teks panjang"}}}
        wrapped = {"__typename": "TweetWithVisibilityResults", "tweet": long}
        rt = x_tweet("2", text="RT @orang: isi")
        posts = x_scraper.parse_tweets(x_payload(wrapped, rt), "AI")
        self.assertEqual([p.text for p in posts], ["teks panjang"])
        self.assertEqual(posts[0].url, "https://x.com/penulis/status/1")

    def test_query_operators(self):
        q = x_scraper.build_query("AI agent", X_CFG, 24)
        for part in ("AI agent", "since:", "-filter:replies", "min_faves:10", "(lang:en OR lang:id)"):
            self.assertIn(part, q)

    def test_not_logged_in(self):
        page = FakePage({}, redirect_home_to="https://x.com/i/flow/login")
        with self.assertRaises(x_scraper.NotLoggedIn):
            x_scraper.scrape(FakeContext(page), ["AI"], X_CFG, 24, NO_DELAY)

    def test_error_on_one_keyword_does_not_stop_the_rest(self):
        page = FakePage({
            kw("rusak"): RuntimeError("Execution context was destroyed"),
            kw("bagus"): [FakeResponse("https://x.com/i/api/graphql/abc/SearchTimeline",
                                       x_payload(x_tweet("10")))],
        })
        posts = x_scraper.scrape(FakeContext(page), ["rusak", "bagus"], X_CFG, 24, NO_DELAY)
        self.assertEqual([p.post_id for p in posts], ["10"])

    def test_rate_limit_stops_x(self):
        page = FakePage({
            kw("satu"): [FakeResponse("https://x.com/i/api/graphql/abc/SearchTimeline", {}, 429)],
            kw("dua"): [FakeResponse("https://x.com/i/api/graphql/abc/SearchTimeline",
                                     x_payload(x_tweet("20")))],
        })
        posts = x_scraper.scrape(FakeContext(page), ["satu", "dua"], X_CFG, 24, NO_DELAY)
        self.assertEqual(posts, [])
        self.assertFalse(any(kw("dua") in u for u in page.visited), "kata kunci kedua tidak boleh dibuka")

    def test_old_tweets_filtered(self):
        page = FakePage({kw("AI"): [FakeResponse(
            "https://x.com/i/api/graphql/abc/SearchTimeline",
            x_payload(x_tweet("1", hours_ago=2), x_tweet("2", hours_ago=48)))]})
        posts = x_scraper.scrape(FakeContext(page), ["AI"], X_CFG, 24, NO_DELAY)
        self.assertEqual([p.post_id for p in posts], ["1"])


@mock.patch("aidigest.threads_scraper.human_pause", lambda *a: None)
class ThreadsScraperTest(unittest.TestCase):
    CFG = {"scrolls_per_keyword": 1, "min_likes": 1, "filter": "recent"}

    def tkw(self, word):
        return f"q={quote(word)}&"

    def test_parse_skips_media_only_posts(self):
        media_only = threads_post("B")
        media_only["caption"] = None
        posts = threads_scraper.parse_posts(threads_payload(threads_post("A"), media_only), "AI")
        self.assertEqual([p.url for p in posts], ["https://www.threads.com/@penulis/post/A"])

    def test_min_likes_and_error_isolation(self):
        page = FakePage({
            self.tkw("rusak"): RuntimeError("Execution context was destroyed"),
            self.tkw("bagus"): [FakeResponse("https://www.threads.com/graphql/query", threads_payload(
                threads_post("A", likes=3), threads_post("B", likes=0)))],
        })
        posts = threads_scraper.scrape(FakeContext(page), ["rusak", "bagus"], self.CFG, 24, NO_DELAY)
        self.assertEqual([p.post_id for p in posts], ["pkA"])

    def test_rate_limit_stops_threads(self):
        page = FakePage({
            self.tkw("satu"): [FakeResponse("https://www.threads.com/graphql/query", {}, 429)],
            self.tkw("dua"): [FakeResponse("https://www.threads.com/graphql/query",
                                           threads_payload(threads_post("A")))],
        })
        posts = threads_scraper.scrape(FakeContext(page), ["satu", "dua"], self.CFG, 24, NO_DELAY)
        self.assertEqual(posts, [])
        self.assertEqual(len(page.visited), 1)


if __name__ == "__main__":
    unittest.main()
