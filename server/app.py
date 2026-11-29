"""Server PolaKu (Flask).

Fungsi:
1. Menyajikan aplikasi web (folder frontend/) dengan header yang benar untuk PWA.
2. Memperbarui daftar aset offline (sw.js) dan memvalidasi konten setiap kali dinyalakan.
3. (Opsional, untuk penelitian) menerima kiriman data anonim dari siswa jika diaktifkan
   dengan variabel lingkungan POLAKU_PENELITIAN=1. Data disimpan di data/penelitian/.
4. (Opsional) fitur AI "Tanya PolaKu" lewat Cloudflare Workers AI (gratis, bawaan) atau DeepSeek,
   aktif jika POLAKU_AI=1 dan kredensialnya terisi di file .env (lihat .env.example).
   Kredensial tidak pernah dikirim ke browser.

Menjalankan (dari folder aplikasi-pola-bilangan):
    python server/app.py                      # http://localhost:5000
    python server/app.py --host 0.0.0.0       # bisa dibuka dari HP di jaringan Wi-Fi yang sama
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

from server import ai  # noqa: E402
from tools.build_aset import perbarui_sw  # noqa: E402
from tools.validasi_konten import validasi_semua  # noqa: E402

FRONTEND = AKAR / "frontend"
POLA_KODE = re.compile(r"^[A-Z0-9-]{1,12}$")


def buat_app(penelitian_aktif: bool | None = None, folder_data: Path | None = None, frontend: Path = FRONTEND,
             ai_konfig: ai.KonfigurasiAI | None = None, ai_pemanggil=None) -> Flask:
    app = Flask(__name__, static_folder=None)
    konfig_ai = ai_konfig or ai.konfigurasi_dari_lingkungan()
    pemanggil_ai = ai_pemanggil or ai.panggil_ai
    pembatas_ai = ai.PembatasLaju(konfig_ai.batas_permintaan, konfig_ai.jendela_detik)
    batas_harian_ai = ai.BatasHarian(konfig_ai.batas_harian)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # 2 MB per kiriman
    app.config["PENELITIAN_AKTIF"] = (os.environ.get("POLAKU_PENELITIAN") == "1") if penelitian_aktif is None else penelitian_aktif
    app.config["FOLDER_DATA"] = folder_data or (AKAR / "data" / "penelitian")
    try:
        versi = perbarui_sw(frontend)
    except OSError:
        # Hosting serverless (Vercel): sistem file baca-saja dan frontend/ disajikan terpisah.
        # sw.js sudah diperbarui sebelum di-commit, jadi cukup lewati.
        versi = "hosting"
    # Hosting (mis. Vercel) meneruskan permintaan lewat proxy: IP siswa ada di X-Forwarded-For.
    di_balik_proxy = os.environ.get("POLAKU_PROXY") == "1"
    # Situs lain yang boleh memanggil /api/status & /api/ai (mis. https://shofwatunnida.github.io).
    asal_diizinkan = {a.strip().rstrip("/") for a in os.environ.get("POLAKU_ASAL_DIIZINKAN", "").split(",") if a.strip()}

    def ip_klien() -> str:
        if di_balik_proxy:
            terusan = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
            if terusan:
                return terusan
        return request.remote_addr or "?"

    @app.after_request
    def izin_lintas_situs(resp):
        asal = request.headers.get("Origin", "")
        if asal and asal in asal_diizinkan and request.path in ("/api/status", "/api/ai"):
            resp.headers["Access-Control-Allow-Origin"] = asal
            resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
            resp.headers["Access-Control-Max-Age"] = "600"
            resp.headers["Vary"] = "Origin"
        return resp

    @app.after_request
    def header_keamanan(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; "
            "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
        )
        return resp

    @app.get("/api/status")
    def status():
        return jsonify({"aplikasi": "PolaKu", "versi": versi, "penelitianAktif": app.config["PENELITIAN_AKTIF"],
                        "aiAktif": konfig_ai.siap})

    @app.post("/api/ai")
    def tanya_ai():
        if not konfig_ai.siap:
            return jsonify({"pesan": "Fitur Tanya PolaKu belum diaktifkan di server ini."}), 403
        bersih, galat = ai.periksa_masukan(request.get_json(silent=True))
        if galat:
            return jsonify({"pesan": galat}), 400
        if not pembatas_ai.izinkan(ip_klien()):
            return jsonify({"pesan": "Kamu sudah banyak bertanya. Istirahat sebentar, lalu coba lagi beberapa menit lagi ya."}), 429
        kuota_habis = "Kuota Tanya PolaKu untuk hari ini sudah habis. Coba lagi besok, ya. Kamu tetap bisa memakai petunjuk."
        if not batas_harian_ai.izinkan():
            return jsonify({"pesan": kuota_habis}), 429
        try:
            balasan = ai.jawab(bersih, konfig_ai, pemanggil_ai)
        except ai.GALAT_JARINGAN as e:
            if ai.kuota_habis(e):
                return jsonify({"pesan": kuota_habis}), 429
            return jsonify({"pesan": "PolaKu sedang tidak bisa menjawab. Coba lagi nanti, atau buka petunjuk."}), 502
        return jsonify({"balasan": balasan})

    @app.post("/api/penelitian")
    def terima_data():
        if not app.config["PENELITIAN_AKTIF"]:
            return jsonify({"pesan": "Pengiriman data penelitian tidak diaktifkan di server ini."}), 403
        isi = request.get_json(silent=True)
        if not isinstance(isi, dict) or not isinstance(isi.get("data"), dict):
            return jsonify({"pesan": "Format data tidak valid."}), 400
        kode = str(isi.get("kodeSiswa", "")).strip().upper()
        if not POLA_KODE.match(kode) or kode == "TANPA-KODE":
            return jsonify({"pesan": "Kode siswa tidak valid. Gunakan huruf/angka, mis. S01."}), 400
        # Simpan hanya bagian yang dibutuhkan penelitian (tanpa data lain dari perangkat).
        data = isi["data"]
        bersih = {
            "aplikasi": "PolaKu",
            "kodeSiswa": kode,
            "diterima": datetime.now(timezone.utc).isoformat(),
            "diekspor": isi.get("diekspor"),
            "data": {k: data.get(k, [] if k != "progres" else {}) for k in ["progres", "percobaan", "literasi", "skalaBeban", "refleksi", "tes"]},
        }
        folder: Path = app.config["FOLDER_DATA"]
        folder.mkdir(parents=True, exist_ok=True)
        nama = f"{kode}_{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.json"
        (folder / nama).write_text(json.dumps(bersih, ensure_ascii=False, indent=2), encoding="utf-8")
        return jsonify({"pesan": "Tersimpan.", "file": nama}), 201

    @app.get("/")
    def beranda():
        return send_from_directory(frontend, "index.html")

    @app.get("/<path:jalur>")
    def berkas(jalur: str):
        if jalur.startswith("api/"):
            abort(404)
        resp = send_from_directory(frontend, jalur)
        if jalur == "sw.js":
            resp.headers["Cache-Control"] = "no-cache"
            resp.headers["Service-Worker-Allowed"] = "/"
        elif jalur.endswith(".webmanifest"):
            resp.mimetype = "application/manifest+json"
        return resp

    return app


def alamat_lan() -> str | None:
    """IP laptop di jaringan Wi-Fi (untuk dibuka dari HP). Tidak mengirim data apa pun."""
    import socket

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


FILE_LOG = AKAR / "log-server.txt"


def _catat_log(teks: str) -> None:
    try:
        with FILE_LOG.open("a", encoding="utf-8") as f:
            f.write(teks + "\n")
    except OSError:
        pass


def print(*bagian, **kw):  # noqa: A001 - menulis ke layar DAN ke log-server.txt
    import builtins
    builtins.print(*bagian, **kw)
    _catat_log(" ".join(str(b) for b in bagian))


def cek_port(port: int) -> str:
    """'bebas', 'polaku' (PolaKu sudah berjalan di port itu), atau 'lain' (dipakai program lain)."""
    import socket
    import urllib.request

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        if s.connect_ex(("127.0.0.1", port)) != 0:
            return "bebas"
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=2) as r:
            return "polaku" if json.loads(r.read().decode("utf-8")).get("aplikasi") == "PolaKu" else "lain"
    except Exception:  # noqa: BLE001
        return "lain"


def main() -> None:
    import traceback

    try:
        # log ditambahkan (bukan ditimpa) agar catatan jendela lain tidak hilang; dipangkas bila > 200 KB
        if FILE_LOG.exists() and FILE_LOG.stat().st_size > 200_000:
            FILE_LOG.write_text(FILE_LOG.read_text(encoding="utf-8", errors="replace")[-50_000:], encoding="utf-8")
        _catat_log(f"\n=== PolaKu dinyalakan {datetime.now():%Y-%m-%d %H:%M:%S} ===")
    except OSError:
        pass
    try:
        _main()
    except SystemExit:
        raise
    except BaseException as e:  # noqa: BLE001
        if isinstance(e, KeyboardInterrupt):
            print("Server dihentikan (Ctrl+C).")
            return
        _catat_log(traceback.format_exc())
        print(f"GALAT: {type(e).__name__}: {e}")
        print(f"Rincian lengkap disimpan di: {FILE_LOG}")
        sys.exit(1)


def _main() -> None:
    parser = argparse.ArgumentParser(description="Server PolaKu")
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 agar bisa diakses dari perangkat lain di jaringan yang sama")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 5000)))
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(f"Python: {sys.executable}")
    print(f"Folder aplikasi: {AKAR}")

    status_port = cek_port(args.port)
    if status_port == "polaku":
        print(f"PolaKu SUDAH berjalan di http://127.0.0.1:{args.port} (di jendela lain). Tidak perlu dinyalakan lagi.")
        print("Buka alamat itu di browser. Untuk menghentikan, tutup jendela server yang lain.")
        sys.exit(0)
    if status_port == "lain":
        print(f"GALAT: port {args.port} sedang dipakai program lain.")
        print(f"Tutup program itu, atau jalankan PolaKu di port lain: jalankan.bat --port {args.port + 1}")
        sys.exit(1)

    lap = validasi_semua()
    for p in lap.peringatan:
        print("PERINGATAN konten:", p)
    for k in lap.kesalahan:
        print("KESALAHAN konten:", k)

    ai.muat_env(AKAR / ".env")
    app = buat_app()
    print(f"PolaKu berjalan di http://localhost:{args.port}")
    if args.host == "0.0.0.0":
        ip = alamat_lan()
        if ip:
            print(f"Buka dari HP (Wi-Fi yang sama): http://{ip}:{args.port}")
        print("  Catatan: lewat alamat http ini, tombol pasang & mode offline tidak aktif (butuh HTTPS).")
        print("  Untuk mencobanya di HP Android, pakai USB + port forwarding (lihat docs/12, bagian 1).")
    print("Pengiriman data penelitian:", "AKTIF" if app.config["PENELITIAN_AKTIF"] else "nonaktif (aktifkan dengan POLAKU_PENELITIAN=1)")
    k = ai.konfigurasi_dari_lingkungan()
    if k.siap:
        batas = f", batas {k.batas_harian} pertanyaan/hari" if k.batas_harian else ""
        print(f"Fitur AI Tanya PolaKu: AKTIF ({k.nama_penyedia}, model {k.model}{batas})")
    elif k.aktif:
        perlu = "CLOUDFLARE_ACCOUNT_ID (32 karakter) dan CLOUDFLARE_API_TOKEN" if k.penyedia == "cloudflare" else "DEEPSEEK_API_KEY"
        print(f"Fitur AI Tanya PolaKu: POLAKU_AI=1 tetapi {perlu} belum benar -> nonaktif (periksa file .env)")
    else:
        print("Fitur AI Tanya PolaKu: nonaktif (aktifkan di file .env, lihat .env.example)")
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
