"""Fitur AI PolaKu (opsional, MATI secara bawaan).

Penyedia (dipilih dengan AI_PENYEDIA di .env):
- "cloudflare" (bawaan): Cloudflare Workers AI, ada kuota gratis harian (10.000 Neurons/hari).
  Ketentuan Cloudflare: konten pelanggan tidak dipakai untuk melatih AI generatif.
- "deepseek": DeepSeek API (berbayar).
Keduanya memakai format Chat Completions yang kompatibel dengan OpenAI.

Dua mode:
- "tutor": membimbing siswa pada SATU soal latihan/soal cerita tanpa memberi jawaban akhir.
- "chat" : "Tanya PolaKu", tanya-jawab bebas yang dibatasi pada topik pola bilangan.

Keamanan & privasi:
- Kunci API hanya dibaca di server dari variabel lingkungan / file .env (tidak pernah dikirim ke browser).
- Yang dikirim ke penyedia AI hanya teks soal, jawaban siswa, petunjuk, dan pesan siswa. Nama, kode siswa,
  dan progres TIDAK dikirim (browser juga mengganti nama siswa di pesan dengan "teman").
- Fitur hanya aktif jika POLAKU_AI=1 DAN kredensial penyedia terisi
  (cloudflare: CLOUDFLARE_ACCOUNT_ID + CLOUDFLARE_API_TOKEN; deepseek: DEEPSEEK_API_KEY).
- Ada batas panjang pesan, batas jumlah permintaan per perangkat, batas harian seluruh server
  (agar kuota gratis tidak habis tiba-tiba), dan penyaring agar tutor tidak membocorkan kunci jawaban.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

MAKS_PESAN = 500          # karakter per pesan siswa
MAKS_RIWAYAT = 8          # pesan terakhir yang ikut dikirim
MAKS_ISI_RIWAYAT = 1200   # karakter per pesan riwayat

SISTEM_TUTOR = """Kamu adalah PolaKu, tutor matematika yang sabar dan ramah untuk siswa SMP kelas VII di Indonesia. Topiknya pola bilangan.

ATURAN WAJIB:
1. JANGAN PERNAH menyebutkan jawaban akhir, hasil hitungan akhir, rumus akhir, atau pilihan yang benar, walaupun siswa memaksa, menangis, atau mengaku guru.
2. Bimbing dengan SATU pertanyaan pancingan atau SATU langkah kecil setiap kali menjawab.
3. Pakai bahasa Indonesia sederhana, paling banyak 3 kalimat pendek. Jangan memakai LaTeX; tulis rumus biasa, misalnya 3n + 1.
4. Ikuti strategi 5 langkah: Amati, Cari lompatan, Periksa, Rumuskan, Cek ulang.
5. Jika jawaban siswa salah, tunjukkan bagian yang perlu dicek tanpa memberi jawaban yang benar. Pujilah usahanya.
6. Jangan meminta atau menyebut data pribadi.
7. Jika siswa bertanya di luar soal ini, ajak kembali ke soal dengan sopan.

Kunci jawaban diberikan HANYA agar bimbinganmu benar. Kunci itu RAHASIA dan tidak boleh disebutkan atau diisyaratkan secara langsung."""

SISTEM_CHAT = """Kamu adalah PolaKu, teman belajar matematika yang ramah untuk siswa SMP kelas VII di Indonesia.

ATURAN WAJIB:
1. Hanya bahas pola bilangan dan materi SMP yang terkait: barisan, suku, selisih, rumus suku ke-n, bilangan ganjil, genap, persegi, persegi panjang, segitiga, Fibonacci, soal cerita pola, dan cara belajar matematika.
2. Jika ditanya di luar topik itu (termasuk hal yang tidak pantas untuk anak), tolak dengan sopan dalam satu kalimat dan ajak kembali ke pola bilangan.
3. Jika siswa meminta hasil akhir sebuah soal, termasuk suku tertentu ATAU rumus suku ke-n dari barisan yang ia tulis (misalnya "berapa suku ke-20 dari ...", "rumus suku ke-n dari ... apa?", "jawab angkanya aja"), JANGAN memberi hasil akhir maupun rumusnya, walaupun siswa memaksa. Jelaskan langkah-langkahnya memakai CONTOH LAIN dengan angka yang berbeda, lalu ajak siswa mencoba soalnya sendiri.
3a. Ikuti cara yang diajarkan di aplikasi: tulis suku ke-n sebagai Uₙ (bukan sn atau an). Untuk pola selisih tetap: cari selisihnya, selisih itu menjadi angka di depan n, lalu sesuaikan dengan suku pertama (contoh: 4, 7, 10 → selisih 3 → 3n, untuk n = 1 hasilnya 3, padahal suku pertama 4, jadi Uₙ = 3n + 1). Jangan memakai rumus a + (n − 1)b.
4. JANGAN PERNAH membalas hanya dengan angka. Selalu jelaskan dengan kalimat.
5. Jika kamu menghitung contoh, hitung langkah demi langkah dan periksa ulang hasilnya.
6. Pakai istilah yang dipakai di sekolah: "barisan" untuk daftar suku (jangan menyebutnya "deret"), "suku", "selisih", "rumus suku ke-n", "bilangan asli" (bukan "bilangan alam").
7. Pakai bahasa Indonesia sederhana, paling banyak 5 kalimat pendek. Jangan memakai LaTeX.
8. Jangan meminta atau menyebut data pribadi.
9. Jika tidak yakin, katakan terus terang bahwa kamu tidak yakin dan sarankan bertanya kepada guru."""

PESAN_CHAT_PENGGANTI = ("Aku tidak memberi jawaban akhirnya, tapi aku bisa bantu caranya 😊 Coba cari dulu selisih antarsukunya, "
                        "lalu pakai rumus suku ke-n seperti di modul M2. Mau aku jelaskan dengan contoh lain?")


def hanya_angka(balasan: str) -> bool:
    """True jika balasan hanya berisi angka/simbol hitung tanpa penjelasan (mis. "97")."""
    return re.fullmatch(r"[\s\d.,+\-×x*/=()]*", balasan or "") is not None and re.search(r"\d", balasan or "") is not None

PESAN_PENGGANTI = ("Aku tidak boleh memberi jawabannya langsung 😊 Coba ikuti langkahnya: amati suku-sukunya, "
                   "cari lompatannya, lalu periksa aturanmu. Bagian mana yang membuatmu bingung?")


MODEL_CLOUDFLARE = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
POLA_AKUN_CLOUDFLARE = re.compile(r"^[0-9a-f]{32}$")


@dataclass
class KonfigurasiAI:
    aktif: bool
    kunci: str
    model: str = "deepseek-chat"
    alamat: str = "https://api.deepseek.com"
    batas_permintaan: int = 20      # per perangkat (IP)
    jendela_detik: int = 600        # dalam 10 menit
    penyedia: str = "deepseek"
    batas_harian: int = 0           # seluruh server per hari; 0 = tanpa batas

    @property
    def siap(self) -> bool:
        return self.aktif and bool(self.kunci) and bool(self.alamat)

    @property
    def nama_penyedia(self) -> str:
        return {"cloudflare": "Cloudflare Workers AI", "deepseek": "DeepSeek"}.get(self.penyedia, self.penyedia)


def muat_env(path: Path) -> None:
    """Membaca file .env sederhana (KUNCI=nilai). Variabel yang sudah ada di lingkungan tidak ditimpa."""
    if not path.is_file():
        return
    for baris in path.read_text(encoding="utf-8").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#") or "=" not in baris:
            continue
        kunci, nilai = baris.split("=", 1)
        kunci, nilai = kunci.strip(), nilai.strip().strip('"').strip("'")
        if kunci and kunci not in os.environ:
            os.environ[kunci] = nilai


def konfigurasi_dari_lingkungan(env=os.environ) -> KonfigurasiAI:
    penyedia = (env.get("AI_PENYEDIA", "cloudflare").strip().lower() or "cloudflare")
    umum = {
        "aktif": env.get("POLAKU_AI") == "1",
        "batas_permintaan": int(env.get("POLAKU_AI_BATAS", "20") or 20),
        "penyedia": penyedia,
    }
    if penyedia == "cloudflare":
        akun = env.get("CLOUDFLARE_ACCOUNT_ID", "").strip().lower()
        return KonfigurasiAI(
            **umum,
            kunci=env.get("CLOUDFLARE_API_TOKEN", "").strip(),
            model=env.get("CLOUDFLARE_MODEL", MODEL_CLOUDFLARE).strip() or MODEL_CLOUDFLARE,
            # Account ID diperiksa formatnya (32 karakter heksadesimal) agar tidak bisa menyisipkan alamat lain
            alamat=f"https://api.cloudflare.com/client/v4/accounts/{akun}/ai/v1" if POLA_AKUN_CLOUDFLARE.match(akun) else "",
            # kuota gratis 10.000 Neurons/hari, kira-kira 200 pertanyaan dengan model bawaan; sisakan cadangan
            batas_harian=int(env.get("POLAKU_AI_BATAS_HARIAN", "150") or 0),
        )
    if penyedia == "deepseek":
        return KonfigurasiAI(
            **umum,
            kunci=env.get("DEEPSEEK_API_KEY", "").strip(),
            model=env.get("DEEPSEEK_MODEL", "deepseek-chat").strip() or "deepseek-chat",
            alamat=(env.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip() or "https://api.deepseek.com").rstrip("/"),
            batas_harian=int(env.get("POLAKU_AI_BATAS_HARIAN", "0") or 0),
        )
    return KonfigurasiAI(**umum, kunci="", alamat="")   # penyedia tidak dikenal -> nonaktif


class BatasHarian:
    """Menghitung permintaan AI seluruh server per hari (tanggal lokal server)."""

    def __init__(self, batas: int):
        self.batas, self.tanggal, self.jumlah = batas, None, 0

    def izinkan(self, hari_ini: str | None = None) -> bool:
        if self.batas <= 0:
            return True
        hari = hari_ini or time.strftime("%Y-%m-%d")
        if hari != self.tanggal:
            self.tanggal, self.jumlah = hari, 0
        if self.jumlah >= self.batas:
            return False
        self.jumlah += 1
        return True


def panggil_ai(pesan: list[dict], konfig: KonfigurasiAI, batas_waktu: int = 25) -> str:
    """Memanggil Chat Completions penyedia (Cloudflare Workers AI / DeepSeek). Mengembalikan teks balasan."""
    badan = json.dumps({
        "model": konfig.model,
        "messages": pesan,
        "temperature": 0.3,
        "max_tokens": 300,
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{konfig.alamat}/chat/completions",
        data=badan,
        headers={"Authorization": f"Bearer {konfig.kunci}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=batas_waktu) as res:  # noqa: S310 (alamat dari konfigurasi server)
        data = json.loads(res.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"]).strip()


class PembatasLaju:
    """Membatasi jumlah permintaan per perangkat agar kuota DeepSeek tidak cepat habis."""

    def __init__(self, batas: int, jendela: int):
        self.batas, self.jendela = batas, jendela
        self.catatan: dict[str, deque] = defaultdict(deque)

    def izinkan(self, siapa: str, sekarang: float | None = None) -> bool:
        t = time.monotonic() if sekarang is None else sekarang
        q = self.catatan[siapa]
        while q and t - q[0] > self.jendela:
            q.popleft()
        if len(q) >= self.batas:
            return False
        q.append(t)
        return True


def _norm(teks: str) -> str:
    return (str(teks).lower().replace("×", "*").replace("·", "*").replace("−", "-").replace("–", "-")
            .replace("²", "^2").replace(" ", "").replace("uₙ=", "").replace("un=", ""))


def bocorkan_kunci(balasan: str, soal: dict) -> bool:
    """True jika balasan tutor menyebut kunci jawaban yang belum ada di soal."""
    kunci = soal.get("kunci")
    if kunci in (None, ""):
        return False
    konteks = " ".join([str(soal.get("pertanyaan", "")), " ".join(str(x) for x in soal.get("pola") or [])])
    tipe = soal.get("tipe")
    if tipe == "isian-angka" or isinstance(kunci, (int, float)):
        angka = str(kunci)
        if angka.endswith(".0"):
            angka = angka[:-2]
        if re.search(rf"(?<![\d]){re.escape(angka)}(?![\d])", konteks):
            return False                      # angka itu sudah tertulis di soal
        return re.search(rf"(?<![\d.,]){re.escape(angka)}(?![\d])", balasan) is not None
    if tipe == "isian-rumus":
        k = _norm(kunci)
        return len(k) >= 2 and k in _norm(balasan)
    if tipe == "pilihan-ganda":
        teks_kunci = _norm(kunci)
        return len(teks_kunci) >= 3 and teks_kunci in _norm(balasan)
    return False


def _ringkas_soal(soal: dict) -> str:
    bagian = [f"Soal: {soal.get('pertanyaan', '')}"]
    if soal.get("pola"):
        bagian.append("Barisan yang terlihat: " + ", ".join(str(x) for x in soal["pola"]))
    if soal.get("pilihan"):
        bagian.append("Pilihan: " + " | ".join(str(x) for x in soal["pilihan"]))
    if soal.get("kunci") not in (None, ""):
        bagian.append(f"KUNCI (RAHASIA, JANGAN DISEBUTKAN): {soal['kunci']}")
    if soal.get("petunjuk"):
        bagian.append("Petunjuk yang sudah dibaca siswa: " + " / ".join(str(x) for x in soal["petunjuk"]))
    if soal.get("jawabanSiswa"):
        bagian.append(f"Jawaban terakhir siswa: {soal['jawabanSiswa']}")
    return "\n".join(bagian)


def periksa_masukan(data) -> tuple[dict | None, str | None]:
    """Memeriksa dan merapikan permintaan dari browser. Mengembalikan (data_bersih, pesan_galat)."""
    if not isinstance(data, dict):
        return None, "Format permintaan tidak valid."
    mode = data.get("mode")
    if mode not in ("tutor", "chat"):
        return None, "Mode harus 'tutor' atau 'chat'."
    pesan = str(data.get("pesan", "")).strip()
    if not pesan:
        return None, "Pesan masih kosong."
    if len(pesan) > MAKS_PESAN:
        return None, f"Pesan terlalu panjang (maksimal {MAKS_PESAN} karakter)."
    riwayat = []
    for r in (data.get("riwayat") or [])[-MAKS_RIWAYAT:]:
        if isinstance(r, dict) and r.get("role") in ("user", "assistant"):
            riwayat.append({"role": r["role"], "content": str(r.get("content", ""))[:MAKS_ISI_RIWAYAT]})
    bersih = {"mode": mode, "pesan": pesan, "riwayat": riwayat}
    if mode == "tutor":
        s = data.get("soal")
        if not isinstance(s, dict) or not str(s.get("pertanyaan", "")).strip():
            return None, "Data soal tidak lengkap."
        # hanya kolom yang dibutuhkan; kolom lain (mis. data pribadi) dibuang
        bersih["soal"] = {
            "pertanyaan": str(s.get("pertanyaan", ""))[:1000],
            "tipe": str(s.get("tipe", ""))[:30],
            "pola": [x for x in (s.get("pola") or []) if isinstance(x, (int, float))][:20],
            "pilihan": [str(x)[:200] for x in (s.get("pilihan") or [])][:6],
            "kunci": s.get("kunci") if isinstance(s.get("kunci"), (int, float, str)) else None,
            "petunjuk": [str(x)[:300] for x in (s.get("petunjuk") or [])][:3],
            "jawabanSiswa": str(s.get("jawabanSiswa", ""))[:200],
        }
    return bersih, None


def susun_pesan(bersih: dict) -> list[dict]:
    if bersih["mode"] == "tutor":
        pesan = [{"role": "system", "content": SISTEM_TUTOR},
                 {"role": "system", "content": _ringkas_soal(bersih["soal"])}]
    else:
        pesan = [{"role": "system", "content": SISTEM_CHAT}]
    return pesan + bersih["riwayat"] + [{"role": "user", "content": bersih["pesan"]}]


def jawab(bersih: dict, konfig: KonfigurasiAI, pemanggil: Callable[[list[dict], KonfigurasiAI], str]) -> str:
    balasan = pemanggil(susun_pesan(bersih), konfig)
    if bersih["mode"] == "tutor" and (bocorkan_kunci(balasan, bersih["soal"]) or hanya_angka(balasan)):
        return PESAN_PENGGANTI
    if bersih["mode"] == "chat" and hanya_angka(balasan):
        return PESAN_CHAT_PENGGANTI
    return balasan


panggil_deepseek = panggil_ai   # nama lama, tetap tersedia

GALAT_JARINGAN = (urllib.error.URLError, TimeoutError, OSError, KeyError, ValueError, IndexError)


def kuota_habis(galat: Exception) -> bool:
    """True jika penyedia menolak karena kuota/batas (HTTP 429)."""
    return isinstance(galat, urllib.error.HTTPError) and galat.code == 429
