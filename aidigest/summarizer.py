"""Meringkas postingan menjadi digest memakai Gemini API (free tier)."""
from __future__ import annotations

import os

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from .storage import Post


class Item(BaseModel):
    judul: str = Field(description="Judul singkat topik")
    ringkasan: str = Field(description="Ringkasan 2-4 kalimat")
    tips: str = Field(default="", description="Langkah praktis yang bisa ditiru (khusus pemakaian AI)")
    sumber: list[str] = Field(description="ID postingan sumber, misalnya ['P3', 'P7']")


class Digest(BaseModel):
    sorotan: str = Field(description="2-3 kalimat inti hari ini")
    berita: list[Item]
    pemakaian: list[Item]


PROMPT = """Kamu adalah kurator berita AI. Di bawah ini ada postingan dari X dan Threads
hasil pencarian kata kunci seputar AI dalam {hours} jam terakhir.

Tugas:
1. "berita": rilis model/produk, pengumuman perusahaan, riset, regulasi, pendanaan.
   Gabungkan postingan yang membahas hal yang sama menjadi satu item.
2. "pemakaian": cara nyata orang memakai AI (workflow, prompt, tools, studi kasus).
   Isi "tips" dengan langkah konkret yang bisa ditiru pembaca.
3. Abaikan spam, promosi kosong, giveaway, kripto/airdrop, dan postingan tanpa isi.
4. Jangan mengarang. Hanya pakai informasi yang ada di postingan, dan cantumkan ID sumbernya.
5. Urutkan dari yang paling penting/ramai. Maksimal 10 item per kategori.
6. Tulis semuanya dalam bahasa {language} yang santai tapi jelas.

POSTINGAN:
{posts}
"""


def _format_posts(posts: list[Post]) -> str:
    lines = []
    for i, p in enumerate(posts, 1):
        text = " ".join(p.text.split())[:600]
        lines.append(f"[P{i}] ({p.platform}, @{p.author}, {p.likes} like) {text}")
    return "\n".join(lines)


def summarize(posts: list[Post], model: str, hours: int, language: str = "Indonesia") -> Digest:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY belum diisi di file .env")
    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(
        model=model,
        contents=PROMPT.format(hours=hours, language=language, posts=_format_posts(posts)),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Digest,
            temperature=0.3,
        ),
    )
    if resp.parsed is None:
        return Digest.model_validate_json(resp.text)
    return resp.parsed
