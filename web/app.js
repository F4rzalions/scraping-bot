// AI Digest: tampilkan digest dari data/index.json + data/digests/<id>.json
const $ = (s) => document.querySelector(s);
const state = { q: "", platform: "all", kategori: "all", sort: "likes" };
let current = null;
let byUid = new Map();

// Buat elemen DOM dengan aman (teks lewat textContent, bukan innerHTML)
function el(tag, attrs = {}, ...children) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else n.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c == null || c === "") continue;
    n.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return n;
}

const fmtDate = (iso) =>
  new Date(iso).toLocaleString("id-ID", { dateStyle: "full", timeStyle: "short" });
const platformName = (p) => (p === "x" ? "X" : "Threads");
const engagement = (p) => p.likes + 2 * p.reposts + p.replies;

async function getJSON(url) {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

function chip(post) {
  return el("a", { class: "chip", href: post.url, target: "_blank", rel: "noopener" },
    el("span", { class: `pf-${post.platform}` }, platformName(post.platform)),
    ` @${post.author} · ${post.likes} ♥`);
}

function renderItems(target, items) {
  const box = $(target);
  box.replaceChildren();
  if (!items.length) {
    box.append(el("p", { class: "none" }, "Tidak ada."));
    return;
  }
  for (const it of items) {
    box.append(el("div", { class: "item" },
      el("h3", {}, it.judul),
      el("p", {}, it.ringkasan),
      it.tips ? el("p", { class: "tips" }, el("b", {}, "Cara meniru: "), it.tips) : null,
      el("div", { class: "src" }, it.sumber.map((u) => byUid.get(u)).filter(Boolean).map(chip)),
    ));
  }
}

function renderPosts() {
  const q = state.q.toLowerCase();
  let posts = current.posts.filter((p) =>
    (state.platform === "all" || p.platform === state.platform) &&
    (state.kategori === "all" || p.kategori === state.kategori) &&
    (!q || `${p.text} ${p.author} ${p.keyword}`.toLowerCase().includes(q)));

  const sorters = {
    likes: (a, b) => b.likes - a.likes,
    engagement: (a, b) => engagement(b) - engagement(a),
    baru: (a, b) => b.created_at.localeCompare(a.created_at),
  };
  posts.sort(sorters[state.sort]);

  $("#count").textContent = `Menampilkan ${posts.length} dari ${current.posts.length} postingan`;
  $("#posts").replaceChildren(...posts.map((p) => el("div", { class: "post" },
    el("div", { class: "who" },
      el("span", { class: `pf-${p.platform}` }, platformName(p.platform)),
      el("span", {}, `@${p.author}`),
      el("span", {}, `${p.likes} ♥ · ${p.reposts} ⟲ · ${p.replies} 💬`),
      p.kategori !== "lainnya" ? el("span", { class: `badge ${p.kategori}` }, p.kategori) : null,
      el("span", {}, `kata kunci: ${p.keyword}`),
    ),
    el("div", { class: "txt" }, p.text),
    el("a", { href: p.url, target: "_blank", rel: "noopener" }, "Buka postingan →"),
  )));
}

async function show(id) {
  current = await getJSON(`data/digests/${encodeURIComponent(id)}.json`);
  byUid = new Map(current.posts.map((p) => [p.uid, p]));
  $("#arsip").value = id;

  const nx = current.posts.filter((p) => p.platform === "x").length;
  $("#meta").textContent = `${fmtDate(current.created_at)} · ${current.hours} jam terakhir · ` +
    `${nx} dari X, ${current.posts.length - nx} dari Threads`;

  const sorotan = $("#sorotan");
  sorotan.hidden = false;
  sorotan.replaceChildren(current.sorotan
    ? el("span", {}, el("b", {}, "Sorotan: "), current.sorotan)
    : "Digest ini dibuat tanpa ringkasan AI. Lihat daftar postingan di bawah.");

  const hasAI = current.sorotan != null;
  $("#sec-berita").hidden = !hasAI;
  $("#sec-pemakaian").hidden = !hasAI;
  if (hasAI) {
    renderItems("#berita", current.berita);
    renderItems("#pemakaian", current.pemakaian);
  }
  renderPosts();
}

async function init() {
  let index = [];
  try {
    index = await getJSON("data/index.json");
  } catch {
    /* belum ada data */
  }
  if (!index.length) {
    $("#meta").textContent = "";
    $("#empty").hidden = false;
    $("#digest").hidden = true;
    return;
  }

  $("#arsip").replaceChildren(...index.map((e, i) =>
    el("option", { value: e.id },
      `${new Date(e.created_at).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" })}` +
      ` (${e.n_posts} postingan)${i === 0 ? " · terbaru" : ""}`)));
  $("#arsip").addEventListener("change", (e) => { location.hash = e.target.value; });

  $("#q").addEventListener("input", (e) => { state.q = e.target.value; renderPosts(); });
  $("#kategori").addEventListener("change", (e) => { state.kategori = e.target.value; renderPosts(); });
  $("#sort").addEventListener("change", (e) => { state.sort = e.target.value; renderPosts(); });
  $("#platform").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    state.platform = b.dataset.v;
    for (const x of $("#platform").children) x.classList.toggle("on", x === b);
    renderPosts();
  });

  const pick = () => {
    const id = decodeURIComponent(location.hash.slice(1));
    return show(index.some((e) => e.id === id) ? id : index[0].id);
  };
  window.addEventListener("hashchange", pick);
  await pick();
}

init().catch((err) => {
  $("#meta").textContent = `Gagal memuat digest: ${err.message}`;
});
