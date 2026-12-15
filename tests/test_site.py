import json
import os
import shutil
import stat
import subprocess
import tempfile
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from aidigest import site
from aidigest.storage import Post
from aidigest.summarizer import Digest, Item


def post(i: int, platform: str = "x") -> Post:
    return Post(platform, str(i), f"user{i}", f"teks {i}", f"https://example.com/{i}",
                "2026-12-15T00:00:00+00:00", likes=10 * i)


def rmtree(path: Path) -> None:
    # File objek git bersifat read-only di Windows.
    shutil.rmtree(path, onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))


def git(*args, cwd=None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                          check=True).stdout.strip()


class BuildDigestTest(unittest.TestCase):
    def test_categories_and_unknown_sources(self):
        dg = Digest(sorotan="s",
                    berita=[Item(judul="b", ringkasan="r", sumber=["P1"])],
                    pemakaian=[Item(judul="p", ringkasan="r", tips="t", sumber=["P1", "P2", "P99"])])
        d = site.build_digest([post(1), post(2, "threads"), post(3)], dg, 24, "m")
        self.assertEqual([p["kategori"] for p in d["posts"]], ["berita", "pemakaian", "lainnya"])
        self.assertEqual(d["pemakaian"][0]["sumber"], ["x:1", "threads:2"])  # P99 dibuang

    def test_without_ai(self):
        d = site.build_digest([post(1)], None, 24, "m")
        self.assertIsNone(d["sorotan"])
        self.assertIsNone(d["model"])


class WriteSiteTest(unittest.TestCase):
    def test_archive_newest_first_and_rerun_replaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for i in ("2026-12-14_0700", "2026-12-15_0700", "2026-12-14_0700"):
                d = site.build_digest([post(1)], None, 24, "m")
                d["id"] = i
                site.write_site(d, out)
            index = json.loads((out / "data" / "index.json").read_text(encoding="utf-8"))
            self.assertEqual([e["id"] for e in index], ["2026-12-15_0700", "2026-12-14_0700"])
            for f in ("index.html", "app.js", "style.css", ".nojekyll"):
                self.assertTrue((out / f).exists(), f)


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.bare = self.tmp / "remote.git"
        git("init", "-q", "--bare", str(self.bare))
        self.patch = mock.patch.object(site, "SITE_DIR", self.tmp / "site")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        rmtree(self.tmp)

    def run_once(self, digest_id: str) -> bool:
        d = site.build_digest([post(1)], None, 24, "m")
        d["id"] = digest_id
        site.ensure_site_repo(self.bare.as_uri(), "gh-pages", "Bot", "bot@example.invalid")
        site.write_site(d)
        return site.publish(digest_id, "gh-pages")

    def test_publish_history_survives_lost_site_folder(self):
        self.assertTrue(self.run_once("a"))
        self.assertTrue(self.run_once("b"))
        self.assertTrue(site.publish("b", "gh-pages"))  # tanpa perubahan: tanpa commit kosong
        rmtree(site.SITE_DIR)
        self.assertTrue(self.run_once("c"))
        log = git("--git-dir", str(self.bare), "log", "--format=%s|%ae", "gh-pages").splitlines()
        self.assertEqual(log, ["Digest c|bot@example.invalid", "Digest b|bot@example.invalid",
                               "Digest a|bot@example.invalid"])

    def test_unreachable_remote_does_not_create_orphan_branch(self):
        with self.assertRaises(RuntimeError):
            site.ensure_site_repo((self.tmp / "tidak-ada.git").as_uri(), "gh-pages")
        self.assertFalse((site.SITE_DIR / ".git").exists())

    def test_broken_repo_detected(self):
        self.run_once("a")
        (site.SITE_DIR / ".git" / "HEAD").unlink()
        with self.assertRaises(RuntimeError):
            site.ensure_site_repo(self.bare.as_uri(), "gh-pages")


class WaitUntilLiveTest(unittest.TestCase):
    def test_live_and_not_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "data").mkdir()
            (Path(tmp) / "data" / "index.json").write_text('[{"id": "ada"}]', encoding="utf-8")

            class Quiet(SimpleHTTPRequestHandler):
                def log_message(self, *a):
                    pass

            httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=tmp))
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            try:
                url = f"http://127.0.0.1:{httpd.server_port}/"
                self.assertTrue(site.wait_until_live(url, "ada", timeout=5, interval=0.1))
                self.assertFalse(site.wait_until_live(url, "belum", timeout=0.3, interval=0.1))
                self.assertFalse(site.wait_until_live(url + "404/", "ada", timeout=0.3, interval=0.1))
            finally:
                httpd.shutdown()
                httpd.server_close()


if __name__ == "__main__":
    unittest.main()
