"""Uji browser fitur Tanya PolaKu dengan DeepSeek PALSU (tanpa internet, tanpa kuota)."""
import threading

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
from werkzeug.serving import make_server  # noqa: E402

from server import ai  # noqa: E402
from server.app import buat_app  # noqa: E402
from test_alur import alamat, foto, halaman, peramban, pw, tombol, PERANGKAT  # noqa: E402,F401


class DeepSeekPalsu:
    def __init__(self):
        self.diterima = []

    def __call__(self, pesan, konfig):
        self.diterima.append(pesan)
        return "Coba hitung dulu lompatan dari 5 ke 8. Berapa hasilnya?"


@pytest.fixture(scope="module")
def palsu():
    return DeepSeekPalsu()


@pytest.fixture(scope="module")
def alamat_ai(tmp_path_factory, palsu):
    app = buat_app(penelitian_aktif=False, folder_data=tmp_path_factory.mktemp("data"),
                   ai_konfig=ai.KonfigurasiAI(aktif=True, kunci="sk-uji"), ai_pemanggil=palsu)
    srv = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture
def hal_ai(pw, peramban, alamat_ai):  # noqa: F811
    mesin, desk = PERANGKAT["android-390"]
    ctx = peramban(mesin).new_context(**desk, locale="id-ID")
    ctx.add_init_script("try { localStorage.setItem('polaku:nama', 'Kiara'); } catch (e) {}")
    page = ctx.new_page()
    page.perangkat = "android-390"
    galat = []
    page.on("pageerror", lambda e: galat.append(str(e)))
    yield page
    ctx.close()
    assert galat == [], galat


def buka_semua_petunjuk(page):
    for _ in range(3):
        page.locator(".petunjuk-wadah .tombol").click()


def test_tutor_muncul_setelah_semua_petunjuk_dan_menyamarkan_nama(hal_ai, alamat_ai, palsu):
    page = hal_ai
    page.goto(alamat_ai + "/#/modul/m2/latihan")
    page.get_by_text("Soal 1 dari 5").wait_for()
    page.locator(".soal input.isian").first.fill("15")
    assert page.get_by_role("button", name="🤖 Masih bingung? Tanya PolaKu").count() == 0   # belum: petunjuk dulu
    buka_semua_petunjuk(page)
    page.get_by_role("button", name="🤖 Masih bingung? Tanya PolaKu").click()
    page.locator(".obrolan-isian").fill("aku Kiara bingung banget")
    page.locator(".panel-tanya").get_by_role("button", name="Kirim", exact=True).click()
    page.get_by_text("Coba hitung dulu lompatan dari 5 ke 8").wait_for()
    foto(page, "ai-tutor")
    pesan = palsu.diterima[-1]
    assert pesan[-1]["content"] == "aku teman bingung banget"          # nama diganti sebelum dikirim
    konteks = pesan[1]["content"]
    assert "5, 8, 11, 14" in konteks and "KUNCI (RAHASIA" in konteks and "Jawaban terakhir siswa: 15" in konteks
    assert "Kiara" not in str(pesan)


def test_tidak_ada_ai_di_kuis_dan_tes(hal_ai, alamat_ai):
    page = hal_ai
    page.goto(alamat_ai + "/#/modul/m2/kuis")
    tombol(page, "Mulai kuis").click()
    page.get_by_text("Soal 1 dari 4").wait_for()
    page.wait_for_timeout(500)
    assert page.locator(".tutor-wadah, .panel-tanya").count() == 0
    page.goto(alamat_ai + "/#/tes/awal")
    tombol(page, "Mulai").click()
    page.get_by_text("Soal 1 dari 6").wait_for()
    page.wait_for_timeout(500)
    assert page.locator(".tutor-wadah, .panel-tanya").count() == 0


def test_kartu_beranda_dan_halaman_tanya(hal_ai, alamat_ai, palsu):
    page = hal_ai
    page.goto(alamat_ai + "/#/")
    page.locator(".kartu-tanya").click()
    page.get_by_role("heading", name="Tanya PolaKu").wait_for()
    page.locator(".obrolan-isian").fill("apa itu pola bilangan?")
    page.locator(".obrolan-isian").press("Enter")
    page.locator(".gelembung-assistant").nth(1).wait_for()
    assert palsu.diterima[-1][0]["content"].startswith("Kamu adalah PolaKu, teman belajar")
    foto(page, "ai-chat")


def test_tanpa_ai_tidak_ada_tombol_maupun_kartu(halaman, alamat):  # noqa: F811
    """Server bawaan (AI mati): tidak ada tombol tutor, tidak ada kartu Tanya PolaKu."""
    page = halaman
    if page.perangkat != "android-390":
        pytest.skip("cukup satu perangkat")
    page.goto(alamat + "/#/")
    page.get_by_role("heading", name="PolaKu").wait_for()
    page.wait_for_timeout(500)
    assert page.locator(".kartu-tanya").count() == 0
    page.goto(alamat + "/#/modul/m2/latihan")
    page.get_by_text("Soal 1 dari 5").wait_for()
    buka_semua_petunjuk(page)
    page.wait_for_timeout(500)
    assert page.locator(".tutor-wadah button").count() == 0
    page.goto(alamat + "/#/tanya")
    page.get_by_text("Fitur Tanya PolaKu sedang tidak tersedia").wait_for()


# ---------- Tombol "Tanya" mengambang ----------
TAMPIL = ["#/", "#/peta", "#/modul/m2", "#/modul/m2/konsep", "#/modul/m2/latihan", "#/modul/m2/literasi", "#/progres", "#/tentang"]
SEMBUNYI = ["#/modul/m2/kuis", "#/tes/awal", "#/tes/akhir", "#/tanya"]


def test_tombol_mengambang_ada_di_semua_halaman_kecuali_kuis_dan_tes(hal_ai, alamat_ai):
    page = hal_ai
    for rute in TAMPIL:
        page.goto(alamat_ai + "/" + rute)
        page.locator("main h1").first.wait_for()
        assert page.locator(".fab-tanya").is_visible(), f"tombol Tanya harus tampil di {rute}"
    for rute in SEMBUNYI:
        page.goto(alamat_ai + "/" + rute)
        page.locator("main h1").first.wait_for()
        assert not page.locator(".fab-tanya").is_visible(), f"tombol Tanya TIDAK boleh tampil di {rute}"


def test_tombol_mengambang_membuka_chat(hal_ai, alamat_ai, palsu):
    page = hal_ai
    page.goto(alamat_ai + "/#/modul/m2/konsep")
    page.get_by_text("Bagian 1 dari 5").wait_for()
    page.locator(".fab-tanya").click()
    lembar = page.locator(".lembar-tanya")
    lembar.locator(".obrolan-isian").fill("apa itu selisih?")
    lembar.get_by_role("button", name="Kirim", exact=True).click()
    lembar.locator(".gelembung-assistant").nth(1).wait_for()
    assert page.get_by_text("Bagian 1 dari 5").is_visible()       # tetap di halaman yang sama
    foto(page, "ai-fab")
    page.keyboard.press("Escape")
    assert lembar.is_hidden()
    # percakapan tetap ada saat dibuka lagi di halaman lain
    page.goto(alamat_ai + "/#/peta")
    page.locator(".fab-tanya").click()
    assert lembar.locator(".gelembung-user").count() == 1


def test_tombol_mengambang_menjelaskan_jika_ai_mati(halaman, alamat):  # noqa: F811
    page = halaman
    if page.perangkat != "android-390":
        pytest.skip("cukup satu perangkat")
    page.goto(alamat + "/#/")
    page.get_by_role("heading", name="PolaKu").wait_for()
    assert page.locator(".fab-tanya").is_visible()                 # tetap tampil walau AI mati
    page.locator(".fab-tanya").click()
    page.get_by_text("Fitur AI belum diaktifkan di server").wait_for()


# ---------- GitHub Pages (statis) memakai server PolaKu di hosting lain ----------
PAGES = "https://shofwatunnida.github.io"
SERVER = "https://polaku-uji.vercel.app"


def test_github_pages_memakai_server_hosting(pw, peramban, tmp_path, monkeypatch):  # noqa: F811
    """Halaman dari *.github.io memanggil /api di server dari <meta name="polaku-server">.
    Catatan: Playwright melonggarkan CORS untuk respons yang dicegat (route.fulfill), jadi izin CORS
    diperiksa dari header balasan server di sini dan di tests/test_ai.py, bukan oleh browser."""
    import mimetypes
    import re
    from server.app import FRONTEND

    monkeypatch.setenv("POLAKU_ASAL_DIIZINKAN", PAGES)
    palsu = DeepSeekPalsu()
    klien = buat_app(penelitian_aktif=False, folder_data=tmp_path, ai_pemanggil=palsu,
                     ai_konfig=ai.KonfigurasiAI(aktif=True, kunci="sk-uji")).test_client()
    asal_api = []

    def layani_pages(route):
        jalur = route.request.url[len(PAGES):].split("#")[0].split("?")[0].lstrip("/") or "index.html"
        berkas = FRONTEND / jalur
        if "api/" in jalur or not berkas.is_file():
            return route.fulfill(status=404, body="")   # GitHub Pages tidak punya /api
        isi = berkas.read_bytes()
        if jalur == "index.html":
            isi = re.sub(rb'name="polaku-server" content="[^"]*"', f'name="polaku-server" content="{SERVER}/"'.encode(), isi)
            assert SERVER.encode() in isi
        route.fulfill(status=200, body=isi, content_type=mimetypes.guess_type(jalur)[0] or "application/octet-stream")

    def layani_server(route):
        req = route.request
        r = klien.open(req.url[len(SERVER):], method=req.method, data=req.post_data,
                       headers={k: v for k, v in req.headers.items() if k.lower() in ("origin", "content-type")})
        asal_api.append((req.method, req.headers.get("origin"), r.headers.get("Access-Control-Allow-Origin")))
        route.fulfill(status=r.status_code, body=r.data, headers=dict(r.headers))

    mesin, desk = PERANGKAT["android-390"]
    ctx = peramban(mesin).new_context(**desk, locale="id-ID", service_workers="block")
    ctx.add_init_script("try { localStorage.setItem('polaku:nama', 'Kiara'); } catch (e) {}")
    ctx.route(PAGES + "/**", layani_pages)
    ctx.route(SERVER + "/**", layani_server)
    page = ctx.new_page()
    galat = []
    page.on("pageerror", lambda e: galat.append(str(e)))
    try:
        page.goto(PAGES + "/#/peta")
        page.locator("main h1").first.wait_for()
        page.locator(".fab-tanya").click()
        lembar = page.locator(".lembar-tanya")
        lembar.locator(".obrolan-isian").fill("apa itu selisih?")
        lembar.get_by_role("button", name="Kirim", exact=True).click()
        page.get_by_text("Coba hitung dulu lompatan dari 5 ke 8").wait_for()
        assert palsu.diterima, "pertanyaan harus sampai ke server hosting"
        post = [x for x in asal_api if x[0] == "POST"]
        assert post and all(asal == PAGES and izin == PAGES for _, asal, izin in post), asal_api
    finally:
        ctx.close()
    assert galat == [], galat
