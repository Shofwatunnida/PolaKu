// "Tanya PolaKu": tutor & chat AI (Cloudflare Workers AI atau DeepSeek, diatur di server) lewat server PolaKu.
// - Tidak ada kunci API di sini: browser hanya memanggil /api/ai di server sendiri.
// - Hanya tampil jika server mengaktifkannya (/api/status -> aiAktif) dan perangkat sedang online.
// - Nama siswa diganti "teman" sebelum pesan dikirim; nama, kode siswa, dan progres tidak pernah dikirim.
// - Riwayat percakapan hanya disimpan di memori halaman (tidak disimpan di perangkat atau server).
import { h, tombol } from "./ui.js";
import { namaAktif } from "./nama.js";

let statusCache = null;

// Di GitHub Pages (statis) tidak ada /api: pakai server PolaKu dari <meta name="polaku-server">.
// Di tempat lain (laptop, Render) API selalu di alamat yang sama dengan halaman.
function serverJauh() {
  const meta = document.querySelector('meta[name="polaku-server"]');
  const alamat = ((meta && meta.content) || "").trim().replace(/\/+$/, "");
  return alamat && /\.github\.io$/.test(location.hostname) ? alamat : "";
}
const jalurApi = (jalur) => (serverJauh() ? `${serverJauh()}/${jalur}` : jalur);

export function statusAI() {
  if (!statusCache) {
    statusCache = fetch(jalurApi("api/status"), { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : {}))
      .then((d) => !!d.aiAktif)
      .catch(() => false);
  }
  return statusCache.then((aktif) => aktif && navigator.onLine);
}

// Mengganti nama panggilan siswa dengan "teman" agar tidak ikut terkirim.
export function samarkanNama(teks, nama = namaAktif()) {
  if (!nama) return teks;
  const pola = new RegExp(`(^|[^\\p{L}])${nama.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?=$|[^\\p{L}])`, "giu");
  return teks.replace(pola, (_, awal) => `${awal}teman`);
}

async function kirim(data) {
  let res;
  try {
    res = await fetch(jalurApi("api/ai"), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
  } catch (e) {
    throw new Error("Tidak bisa terhubung. Pastikan ada internet, atau buka petunjuk.");
  }
  const d = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(d.pesan || "PolaKu sedang tidak bisa menjawab.");
  return d.balasan;
}

// Panel percakapan. opsi.mode: "tutor" | "chat"; opsi.konteks(): data soal terbaru (khusus tutor).
export function panelTanya(opsi = {}) {
  const { mode = "chat", konteks = () => null, sapaan = "Halo! Ada yang ingin kamu tanyakan tentang pola bilangan?" } = opsi;
  const riwayat = [];
  const daftar = h("div", { class: "obrolan", role: "log", "aria-live": "polite" });
  const gelembung = (peran, teks) => {
    const el = h("div", { class: `gelembung gelembung-${peran}` }, h("span", { class: "gelembung-siapa" }, peran === "user" ? "Kamu" : "🤖 PolaKu"), h("p", {}, teks));
    daftar.append(el);
    el.scrollIntoView({ block: "nearest" });
    return el;
  };
  gelembung("assistant", sapaan);

  const input = h("textarea", { class: "isian isian-panjang obrolan-isian", rows: "2", maxlength: "500", "aria-label": "Pertanyaanmu", placeholder: "Tulis pertanyaanmu…" });
  const info = h("p", { class: "teks-peringatan obrolan-galat", role: "alert" });
  const tKirim = tombol("Kirim", async () => {
    const teks = input.value.trim();
    info.textContent = "";
    if (!teks) { info.textContent = "Tulis pertanyaanmu dulu, ya."; return; }
    const pesan = samarkanNama(teks);
    gelembung("user", teks);
    input.value = "";
    tKirim.disabled = true;
    const tunggu = gelembung("assistant", "PolaKu sedang berpikir…");
    tunggu.classList.add("gelembung-tunggu");
    try {
      const balasan = await kirim({ mode, pesan, riwayat: riwayat.slice(-8), soal: mode === "tutor" ? konteks() : undefined });
      tunggu.remove();
      gelembung("assistant", balasan);
      riwayat.push({ role: "user", content: pesan }, { role: "assistant", content: balasan });
    } catch (e) {
      tunggu.remove();
      info.textContent = e.message;
    } finally {
      tKirim.disabled = false;
    }
  }, "tombol tombol-kecil");
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); tKirim.click(); }
  });

  return h("div", { class: "panel-tanya" },
    daftar,
    h("div", { class: "obrolan-kirim" }, input, tKirim),
    info,
    h("p", { class: "kecil obrolan-catatan" },
      "🔒 Jangan menulis nama atau data pribadi. Jawaban PolaKu dibuat oleh AI dan bisa keliru, jadi periksa lagi, ya."));
}

// Tombol "Tanya PolaKu" untuk satu soal latihan. Muncul jika fitur aktif; panel terbuka saat diketuk.
export function tombolTutor(konteks) {
  const wadah = h("div", { class: "tutor-wadah" });
  statusAI().then((aktif) => {
    if (!aktif) return;
    const t = tombol("🤖 Masih bingung? Tanya PolaKu", () => {
      t.replaceWith(panelTanya({ mode: "tutor", konteks, sapaan: "Aku bantu langkah demi langkah, tanpa memberi jawabannya langsung. Bagian mana yang membuatmu bingung?" }));
    }, "tombol tombol-garis tombol-blok");
    wadah.append(t);
  });
  return wadah;
}

// ---------- Tombol "Tanya" mengambang (ada di semua halaman, kecuali kuis/tes) ----------
// Membuka lembar chat tanpa meninggalkan halaman. Jika AI tidak bisa dipakai, lembar menjelaskan sebabnya.
let fab = null;
let lembar = null;
let isiLembar = null;
let panelChat = null;

// Alasan AI tidak tersedia (diperiksa ulang setiap kali lembar dibuka, tanpa cache).
async function alasanTidakTersedia() {
  if (!navigator.onLine) return "Perangkat sedang offline. Fitur Tanya PolaKu butuh internet.";
  if (/\.github\.io$/.test(location.hostname) && !serverJauh()) {
    return "Versi GitHub Pages ini belum disambungkan ke server PolaKu, jadi fitur AI belum bisa dipakai di sini.";
  }
  const henti = new AbortController();
  const batas = setTimeout(() => henti.abort(), 75000);   // server gratis bisa butuh ±1 menit untuk "bangun"
  try {
    const r = await fetch(jalurApi("api/status"), { cache: "no-store", signal: henti.signal });
    if (!r.ok) throw new Error();
    const d = await r.json();
    if (!d.aiAktif) return "Fitur AI belum diaktifkan di server. Guru/peneliti perlu mengisi file .env (lihat docs/12 bagian 8), lalu menyalakan ulang server.";
    return null;
  } catch (e) {
    if (serverJauh()) return "Server PolaKu sedang tidak bisa dihubungi. Tunggu sebentar, lalu tutup dan buka lagi tombol Tanya.";
    return "Server PolaKu tidak sedang berjalan. Nyalakan dengan klik dua kali jalankan.bat dan biarkan jendelanya terbuka, lalu muat ulang halaman ini.";
  } finally {
    clearTimeout(batas);
  }
}

function tutupLembar() {
  if (!lembar || lembar.hidden) return;
  lembar.hidden = true;
  fab.setAttribute("aria-expanded", "false");
  fab.focus({ preventScroll: true });
}

async function bukaLembar() {
  lembar.hidden = false;
  fab.setAttribute("aria-expanded", "true");
  if (!panelChat) {
    isiLembar.replaceChildren(h("p", { class: "kecil lembar-memuat", role: "status" },
      "Menghubungkan ke PolaKu… Jika server baru bangun, ini bisa sampai 1 menit."));
  }
  const alasan = await alasanTidakTersedia();
  if (alasan) {
    panelChat = null;
    isiLembar.replaceChildren(h("div", { class: "kartu kartu-info lembar-info" },
      h("p", {}, h("strong", {}, "Tanya PolaKu sedang tidak tersedia.")),
      h("p", { class: "kecil" }, alasan),
      h("p", { class: "kecil" }, "Sementara itu, pakai tombol 💡 petunjuk di setiap soal.")));
    return;
  }
  if (!panelChat) {
    panelChat = panelTanya({ mode: "chat", sapaan: "Halo! Ada yang ingin kamu tanyakan tentang pola bilangan? Aku akan menjelaskan dengan contoh, bukan mengerjakan soalmu." });
    isiLembar.replaceChildren(panelChat);
  }
  const masukan = isiLembar.querySelector("textarea");
  if (masukan && !window.matchMedia("(pointer: coarse)").matches) masukan.focus();
}

export function pasangTombolMengambang() {
  if (fab) return;
  fab = h("button", { type: "button", class: "fab-tanya", "aria-label": "Tanya PolaKu (AI)", "aria-haspopup": "dialog", "aria-expanded": "false" },
    h("span", { "aria-hidden": "true" }, "🤖"), h("span", { class: "fab-label" }, "Tanya"));
  isiLembar = h("div", { class: "lembar-isi" });
  lembar = h("div", { class: "lembar-tanya", role: "dialog", "aria-modal": "false", "aria-label": "Tanya PolaKu", hidden: true },
    h("div", { class: "lembar-kepala" },
      h("strong", {}, "🤖 Tanya PolaKu"),
      h("button", { type: "button", class: "lembar-tutup", "aria-label": "Tutup", onclick: tutupLembar }, "✕")),
    isiLembar);
  fab.addEventListener("click", () => (lembar.hidden ? bukaLembar() : tutupLembar()));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") tutupLembar(); });
  document.body.append(lembar, fab);
}

// Disembunyikan di kuis & tes (penilaian harus tanpa bantuan AI), di halaman sambutan, dan di halaman Tanya itu sendiri.
export function aturTombolMengambang(jalur, tanpaNav) {
  if (!fab) return;
  const sembunyi = tanpaNav || /^\/tes\//.test(jalur) || /\/kuis$/.test(jalur) || jalur === "/tanya" || jalur === "/sambutan";
  fab.hidden = sembunyi;
  if (sembunyi) tutupLembar();
}
