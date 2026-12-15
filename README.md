# AI Digest: X + Threads

Mengumpulkan berita AI dan cara orang memakai AI dari X dan Threads lewat pencarian kata kunci,
lalu meringkasnya dengan Gemini dan menerbitkannya ke website. Jadi Anda tidak perlu scrolling.

```
config.yaml ─► Playwright (akun cadangan) ─► data/posts.db ─► Gemini ─► site/ ─► GitHub Pages
```

Website: https://f4rzalions.github.io/scraping-bot/ menampilkan digest terbaru, arsip
digest sebelumnya, serta pencarian dan filter postingan (platform, kategori, urutan).

## Setup (sekali saja)

1. **Aktifkan virtual environment** (`.venv` sudah dibuat dengan Python Miniconda dan semua
   dependensi sudah terpasang):
   ```powershell
   .venv\Scripts\Activate.ps1
   ```
   Kalau perlu membuat ulang: `C:\Users\VICTUS\miniconda3\python.exe -m venv .venv`, lalu
   `pip install -r requirements.txt` dan `playwright install chromium`. Jangan pakai `python`
   biasa, karena di PC ini perintah itu mengarah ke Python MSYS2.
2. **Siapkan API key Gemini (gratis):** buat key di https://aistudio.google.com/apikey,
   salin `.env.example` menjadi `.env`, lalu isi `GEMINI_API_KEY=...`.
3. **Siapkan akun cadangan.** Untuk X, buat akun baru. Untuk Threads, login memakai akun
   Instagram, jadi butuh akun Instagram cadangan.
4. **Login sekali:**
   ```powershell
   python run.py login
   ```
   Browser akan terbuka dengan dua tab. Login di keduanya, lalu tekan Enter di terminal.
   Sesi login disimpan di `browser_profile/` (folder ini tidak ikut ter-commit).
5. **Aktifkan GitHub Pages** (setelah `python run.py` pertama berhasil push): buka
   https://github.com/F4rzalions/scraping-bot/settings/pages, lalu pada *Build and deployment*
   pilih *Deploy from a branch*, branch `gh-pages`, folder `/ (root)`, dan klik Save.

## Pemakaian

```powershell
python run.py                 # scrape + ringkas + terbitkan ke website
python run.py scrape          # hanya scraping
python run.py digest          # ringkas ulang data yang ada lalu terbitkan
python run.py digest --no-ai  # tanpa AI: daftar postingan teratas
python run.py publish         # ulangi push ke GitHub bila sebelumnya gagal
python run.py serve           # buka website secara lokal di http://localhost:8000
```

Kata kunci, rentang waktu, minimal like, model, dan pengaturan website diatur di
`config.yaml`. Set `web.publish: false` kalau tidak ingin digest terbit online.

## Website

- `web/` berisi kode website (`index.html`, `app.js`, `style.css`).
- `site/` adalah repo git terpisah untuk branch `gh-pages`. Folder ini diabaikan oleh repo
  utama. Setiap digest ditulis ke `site/data/digests/<id>.json`, daftar arsipnya ada di
  `site/data/index.json`, lalu semuanya di-commit dan di-push otomatis.
- Website ini **publik**: siapa pun yang tahu URL-nya bisa melihat ringkasan dan postingannya.

## Cara kerjanya

- **X:** halaman `x.com/search` dibuka dengan operator `since:`, `min_faves:`, `lang:`, dan
  `-filter:replies`. Script menggulir halaman sambil menangkap respons JSON `SearchTimeline`
  milik X sendiri, sehingga teks lengkap dan jumlah like terbaca akurat.
- **Threads:** halaman `threads.com/search` dibuka. Data postingan diambil dari JSON yang
  tertanam di halaman serta dari respons GraphQL saat digulir.
- Hasil disimpan ke SQLite (`data/posts.db`), dan duplikat otomatis digabung.
- Postingan diurutkan berdasarkan engagement. Sebanyak `max_posts` teratas dikirim ke Gemini,
  yang mengelompokkannya menjadi **Berita AI** dan **Cara Orang Memakai AI**, lengkap dengan
  link ke sumber.

## Test

Test berjalan tanpa internet dan tanpa akun, karena browser, GitHub, dan website ditiru:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
```

Jalankan test ini setiap kali mengubah parser. Kalau X atau Threads mengubah format datanya,
perbarui contoh JSON di `tests/fakes.py` agar sama dengan format barunya.

## Batasan dan risiko

- Scraping melanggar ToS X dan Threads, jadi akun cadangan bisa terkena limit atau suspend.
  Jangan jalankan terlalu sering, cukup sekali sehari.
- X dan Threads sering mengubah format datanya. Kalau hasilnya tiba-tiba 0, yang perlu
  diperbaiki biasanya fungsi `parse_tweets` di `aidigest/x_scraper.py` atau `parse_posts` di
  `aidigest/threads_scraper.py`.
- Free tier Gemini punya kuota harian. Kalau kuotanya habis, gunakan `--no-ai`.
