"""Peluncur browser Playwright dengan profil persisten (sesi login tersimpan)."""
from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Any, Iterator

from playwright.sync_api import BrowserContext, Playwright

PROFILE_DIR = Path(__file__).resolve().parent.parent / "browser_profile"


def launch(pw: Playwright, channel: str = "msedge", headless: bool = False) -> BrowserContext:
    """Buka browser dengan profil di folder browser_profile/.

    Cookie login disimpan di sana, jadi login cukup sekali.
    """
    PROFILE_DIR.mkdir(exist_ok=True)
    kwargs: dict[str, Any] = dict(
        user_data_dir=str(PROFILE_DIR),
        headless=headless,
        viewport={"width": 1280, "height": 900},
        locale="en-US",
        args=["--disable-blink-features=AutomationControlled"],
    )
    if channel and channel != "chromium":
        try:
            return pw.chromium.launch_persistent_context(channel=channel, **kwargs)
        except Exception as e:  # browser channel tidak terpasang
            print(f"  [!] Gagal membuka '{channel}' ({e.__class__.__name__}), "
                  "pakai Chromium bawaan Playwright.")
    return pw.chromium.launch_persistent_context(**kwargs)


def human_pause(min_s: float, max_s: float) -> None:
    time.sleep(random.uniform(min_s, max_s))


def iter_dicts(obj: Any) -> Iterator[dict]:
    """Telusuri JSON bersarang dan hasilkan setiap dict di dalamnya."""
    stack = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            yield cur
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)


def safe_json(text: str) -> Any:
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None
