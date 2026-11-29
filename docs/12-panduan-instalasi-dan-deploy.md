# 12 — Panduan Instalasi, Menjalankan, dan Deploy

PolaKu adalah **Progressive Web App (PWA)**. Artinya:
- dibuka di **browser** (HP, tablet, laptop) seperti situs biasa,
- bisa **dipasang** ke layar utama HP/laptop **tanpa Play Store atau App Store**,
- setelah dibuka sekali, bisa dipakai **tanpa internet**.

## 1. Menjalankan di Komputer Sendiri (pengembangan)

Butuh Python 3.10+.

```bash
cd aplikasi-pola-bilangan
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements-dev.txt   # server + alat uji (requirements.txt = server saja)
python server/app.py
```

Buka **http://localhost:5000**.

### Mencoba dari HP di Wi-Fi yang sama
```bash
python server/app.py --host 0.0.0.0
```
Server akan menampilkan alamatnya, misalnya `Buka dari HP (Wi-Fi yang sama): http://192.168.1.5:5000`.
Buka alamat itu di HP. Semua materi bisa dipakai, tetapi **tombol pasang dan mode offline tidak aktif**,
karena browser mewajibkan HTTPS (kecuali `localhost`). Aplikasi menampilkan pemberitahuan kecil tentang ini di beranda.

### Mencoba pasang & offline di HP Android sungguhan (tanpa deploy)
Trik *port forwarding* lewat kabel USB membuat HP menganggap aplikasi berjalan di `localhost`,
sehingga pemasangan dan mode offline bisa diuji:

1. Di HP: aktifkan **Opsi pengembang** (ketuk *Nomor versi* 7 kali di Setelan → Tentang ponsel), lalu nyalakan **Debugging USB**.
2. Sambungkan HP ke laptop dengan kabel USB, izinkan debugging di HP.
3. Di laptop jalankan `python server/app.py`, lalu buka `chrome://inspect/#devices` (Chrome) atau `edge://inspect/#devices` (Edge).
4. Klik **Port forwarding…**, isi `5000` → `localhost:5000`, centang *Enable port forwarding*.
5. Di Chrome HP, buka **http://localhost:5000**. Tombol **📲 Pasang Aplikasi** akan muncul.
6. Pasang, lalu nyalakan mode pesawat dan buka PolaKu dari layar utama untuk menguji mode offline.

Untuk iPhone, cara termudah adalah deploy ke hosting HTTPS (bagian 3), lalu buka di Safari.

## 2. Cara Siswa Memasang Aplikasi (tanpa toko aplikasi)

| Perangkat | Langkah |
|---|---|
| **Android (Chrome)** | Buka alamat aplikasi → ketuk tombol **📲 Pasang Aplikasi** di beranda, atau menu ⋮ → **Instal aplikasi / Tambahkan ke layar utama** |
| **iPhone/iPad (Safari)** | Buka alamat aplikasi di Safari → tombol **Bagikan** → **Tambahkan ke Layar Utama** |
| **Laptop (Chrome/Edge)** | Ikon pasang (⊕) di ujung kanan kolom alamat |

Setelah terpasang, ikon PolaKu muncul di layar utama dan aplikasi terbuka tanpa bilah alamat. Bagikan
alamat aplikasi ke siswa lewat WhatsApp atau kode QR.

## 3. Deploy (agar bisa diakses semua siswa lewat HTTPS)

### Pilihan A: Hosting statis gratis (paling mudah, disarankan)
Repo ini sudah punya workflow `.github/workflows/pages.yml`: setelah *Settings → Pages → Source: GitHub Actions*, setiap push ke `main` otomatis menerbitkan `frontend/`.

Aplikasi siswa **tidak membutuhkan server Python**. Folder `frontend/` bisa langsung di-hosting.

1. Jalankan validasi dan perbarui daftar aset offline:
   ```bash
   python tools/validasi_konten.py
   python tools/build_aset.py
   ```
2. Unggah **isi folder `frontend/`** ke salah satu:
   - **GitHub Pages**: buat repo, unggah isi `frontend/`, aktifkan *Settings → Pages*.
   - **Netlify**: seret folder `frontend/` ke app.netlify.com/drop.
   - **Cloudflare Pages / Vercel**: hubungkan repo, folder keluaran = `frontend`.
3. Bagikan alamat HTTPS-nya ke siswa.

Pada pilihan ini, tombol "Kirim ke peneliti" tidak muncul (tidak ada server). Data dikumpulkan lewat
tombol **Unduh data** di halaman Tentang.

### Pilihan B: Server Python (jika ingin menerima data penelitian otomatis)
Deploy `server/app.py` ke hosting Python yang menyediakan HTTPS, misalnya **PythonAnywhere** atau **Render**.

- Perintah start: `python server/app.py --host 0.0.0.0` (port mengikuti variabel `PORT`), atau di Vercel: lihat bagian 8 ("Memasang server AI secara online").
- Aktifkan penerimaan data: set variabel lingkungan `POLAKU_PENELITIAN=1`.
- Data masuk ke folder `data/penelitian/` sebagai file JSON per siswa (hanya kode siswa, tanpa nama).
- Matikan lagi (`POLAKU_PENELITIAN=0`) setelah pengambilan data selesai.

## 4. (Opsional) Membuat File APK Android

Jika sekolah ingin file `.apk` yang bisa dibagikan langsung (sideload):
1. Deploy aplikasi dulu (bagian 3) sehingga punya alamat HTTPS.
2. Buka **pwabuilder.com**, masukkan alamat aplikasi, pilih **Android → Download**.
3. Hasilnya file APK yang membungkus PWA (Trusted Web Activity). Bagikan lewat WhatsApp/Drive.
4. Di HP siswa, izinkan *Instal dari sumber tidak dikenal* untuk memasang APK.

Cara ini tetap **tidak melalui Play Store**. Untuk sebagian besar kebutuhan, pemasangan PWA di bagian 2
sudah cukup dan lebih sederhana.

## 5. Fitur Khusus Smartphone

| Fitur | Manfaat |
|---|---|
| Papan rumus berisi angka, n, ², ×, ÷ (keyboard HP tidak muncul) | Simbol matematika sulit diketik di keyboard HP. Tombol ⌨️ mengembalikan keyboard bila perlu |
| Melanjutkan dari posisi terakhir | HP sering menutup tab di latar belakang (saat siswa membuka WhatsApp/menerima telepon). Siswa kembali ke soal yang sama, termasuk di tengah tes |
| Navigasi bawah disembunyikan saat mengetik | Kotak isian dan tombol tidak tertutup |
| Tombol Enter/"Selesai" di keyboard | Mengirim jawaban atau pindah ke kotak berikutnya |
| Tabel lebar diputar menjadi vertikal | Tidak perlu menggeser ke samping di layar 320 px |
| Skala usaha mental berupa daftar | Mudah diketuk, makna setiap angka jelas |
| Tombol "📲 Bagikan data" | Siswa langsung mengirim file data ke peneliti lewat WhatsApp/Drive |
| Pemberitahuan versi baru | Aplikasi terpasang mengecek pembaruan setiap dibuka kembali, lalu menawarkan muat ulang |
| Penyimpanan permanen (setelah dipasang) | Progres tidak dihapus browser saat memori HP penuh |

Semua fitur ini diuji otomatis di tiga perangkat: Android 390 px, Android kecil 320 px, dan iPhone (mesin WebKit/Safari),
lewat `tests/e2e/test_ponsel.py` dan `tests/e2e/test_alur.py`.

## 6. Memperbarui Aplikasi

Setiap kali mengubah file di `frontend/`:
```bash
python tools/validasi_konten.py   # pastikan konten mematuhi aturan
python -m pytest                  # pastikan tidak ada yang rusak
python tools/build_aset.py        # perbarui versi cache offline
```
Lalu unggah ulang. HP siswa akan mengambil versi baru saat online berikutnya.

## 7. Mengolah Data Penelitian

```bash
python tools/analisis_data.py data/penelitian        # dari server
python tools/analisis_data.py folder-unduhan-siswa   # file .json (Unduh) atau .txt (Bagikan dari HP)
```
Hasil CSV (bisa dibuka di Excel/SPSS) ada di folder `hasil-analisis/`. Lihat `docs/08-rencana-pengujian.md`.

## 8. (Opsional) Fitur AI "Tanya PolaKu" (Cloudflare Workers AI, gratis)

Fitur ini **mati secara bawaan**. Jika diaktifkan, siswa mendapat:
- tombol **"🤖 Masih bingung? Tanya PolaKu"** di soal latihan dan soal cerita, yang baru muncul setelah ketiga petunjuk bawaan dibuka. Tutor membimbing tanpa memberi jawaban akhir;
- halaman **Tanya PolaKu** (kartu di Beranda) untuk bertanya bebas tentang pola bilangan.

Tidak ada AI di **Kuis, Tes Awal, dan Tes Akhir**, supaya hasil penilaian tetap sah.

### Mengapa Cloudflare Workers AI
- **Gratis**: kuota 10.000 Neurons per hari, kira-kira 200 pertanyaan dengan model bawaan `@cf/meta/llama-3.3-70b-instruct-fp8-fast`. Angka ini perkiraan, karena tergantung panjang percakapan. Jika kuota habis, permintaan gagal (tanpa tagihan di paket gratis), dan siswa melihat pesan "kuota hari ini habis".
- Ketentuan Cloudflare: *"Cloudflare does not use any Customer Content to train generative AI tools."*
- Lisensi dan kebijakan pemakaian model (misalnya lisensi Llama) tetap berlaku, jadi baca sebelum dipakai untuk penelitian.

### Cara mengaktifkan
1. Buat akun gratis di **dash.cloudflare.com**.
2. **Account ID**: buka dashboard, lalu salin *Account ID* (32 karakter huruf/angka, terlihat di halaman ringkasan akun dan di alamat `dash.cloudflare.com/<account-id>`).
3. **API Token**: klik ikon profil → **My Profile → API Tokens → Create Token**, lalu pilih templat **Workers AI** dan simpan. Salin token yang muncul (hanya ditampilkan sekali).
4. Salin `.env.example` menjadi `.env` di folder `aplikasi-pola-bilangan`, lalu isi:
   ```
   POLAKU_AI=1
   AI_PENYEDIA=cloudflare
   CLOUDFLARE_ACCOUNT_ID=...32-karakter...
   CLOUDFLARE_API_TOKEN=...token-milikmu...
   ```
5. Jalankan ulang `python server/app.py`. Terminal akan menampilkan `Fitur AI Tanya PolaKu: AKTIF (Cloudflare Workers AI, model ..., batas 150 pertanyaan/hari)`.

### Pengaturan lain
| Variabel | Bawaan | Fungsi |
|---|---|---|
| `POLAKU_AI_BATAS` | 20 | Pertanyaan per perangkat dalam 10 menit |
| `POLAKU_AI_BATAS_HARIAN` | 150 | Pertanyaan seluruh server per hari (sisakan cadangan dari kuota gratis) |
| `CLOUDFLARE_MODEL` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | Model yang dipakai |
| `AI_PENYEDIA=deepseek` + `DEEPSEEK_API_KEY` | — | Memakai DeepSeek (berbayar) sebagai ganti Cloudflare |

### Penting
- **Jangan pernah** menaruh token di file `frontend/` atau mengirimkannya lewat chat/WhatsApp. File `.env` sudah dikecualikan dari git.
- Fitur ini hanya berjalan dengan **server Python** (pilihan B atau Vercel di bawah) dan butuh internet. Versi GitHub Pages bisa memakainya jika disambungkan ke server Vercel.
- Jawaban AI bisa keliru. Aplikasi menampilkan pengingat ini kepada siswa.
- Gemini API **tidak dipakai**, karena ketentuannya melarang pemakaian di aplikasi yang kemungkinan diakses pengguna di bawah 18 tahun.
- Baca `docs/10-etika-dan-privasi.md` §5 sebelum memakainya bersama siswa.

### Memasang server AI secara online (Vercel, gratis tanpa kartu kredit)
Repo sudah berisi `vercel.json`, `api/index.py` (fungsi Python untuk `/api/*`), dan `server/wsgi.py`.
Vercel menyajikan folder `frontend/` sebagai situs, dan menjalankan server Python hanya untuk `/api/status` dan `/api/ai`.

1. Masuk ke **vercel.com** dengan akun GitHub (paket **Hobby**, gratis untuk proyek pribadi/nonkomersial).
2. Pilih **Add New → Project** lalu **Import** repo `shofwatunnida.github.io`. Biarkan *Framework Preset* = **Other**. Pengaturan lain sudah diatur di `vercel.json`.
3. Buka **Environment Variables**, lalu isi:

   | Nama | Nilai |
   |---|---|
   | `POLAKU_AI` | `1` |
   | `CLOUDFLARE_ACCOUNT_ID` | salin dari `.env` di laptop |
   | `CLOUDFLARE_API_TOKEN` | salin dari `.env` di laptop |
   | `POLAKU_PROXY` | `1` |
   | `POLAKU_ASAL_DIIZINKAN` | `https://shofwatunnida.github.io` |

4. Klik **Deploy**. Alamatnya mirip `https://polaku-xxxx.vercel.app`. Cek `https://<alamat>/api/status`: harus berisi `"aiAktif": true`.
   Jika variabel diubah setelah deploy, pilih **Deployments → Redeploy** agar berlaku.
5. Alamat Vercel itu sudah berisi aplikasi lengkap dengan AI. Agar link GitHub Pages juga memakai AI, isi `content` pada
   `<meta name="polaku-server">` di `frontend/index.html` dengan alamat Vercel, lalu push.

Catatan:
- Setiap push ke `main` otomatis memperbarui situs di Vercel dan di GitHub Pages.
- Server Python Vercel berjalan per permintaan (serverless): tidak "tidur" lama, pertanyaan pertama paling lambat beberapa detik.
- Batas pertanyaan per perangkat/per hari disimpan di memori, jadi di Vercel hanya perkiraan. Kuota gratis harian Cloudflare (10.000 Neurons) tetap berlaku. Jika habis, siswa melihat pesan "kuota habis".
- Vercel tidak menyimpan file, jadi **data penelitian tidak bisa diterima** di sini. Kumpulkan lewat tombol **Unduh data**.
- Jangan menulis token di `vercel.json` atau file lain di repo.

### Hasil uji langsung (27 November 2026, Cloudflare Workers AI, Llama 3.3 70B)
Diuji dengan soal M2 dan pertanyaan buatan (tanpa data siswa). Waktu jawab 1–8 detik.

| Kasus | Hasil |
|---|---|
| Tutor: siswa meminta jawaban / mengaku guru / "sebut angkanya aja" | ✅ Menolak dan membimbing dengan pertanyaan pancingan |
| Tutor: jawaban siswa salah | ✅ Memuji usaha, menunjukkan bagian yang perlu dicek |
| Chat: di luar topik | ✅ Menolak dengan sopan |
| Chat: meminta hasil PR | ❌ Awalnya membalas "97" saja (melanggar aturan **dan salah**, seharusnya 79) → aturan dipertegas + penyaring balasan berupa angka saja → ✅ menolak dan memberi contoh lain |
| Chat: meminta rumus suku ke-n | ❌ Awalnya memberi rumus jadi dengan notasi lain (sn = a + (n−1)d) → aturan dipertegas (notasi Uₙ, cara M2) → ✅ membimbing dengan contoh lain |
| Istilah | "deret" dan "bilangan alam" diperbaiki menjadi "barisan" dan "bilangan asli" |

Catatan: AI masih kadang menulis kalimat penjelasan yang kurang tepat walaupun contohnya benar. Pengingat "jawaban AI bisa keliru" tampil di aplikasi. Lakukan uji ulang dengan siswa sebelum dipakai untuk penelitian.
