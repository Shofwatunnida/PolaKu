"""Titik masuk server PolaKu untuk hosting (WSGI). Dipakai Vercel lewat api/index.py.

Kredensial diambil dari variabel lingkungan yang diisi di dasbor hosting (bukan dari git).
Catatan: batas pertanyaan (per perangkat & per hari) disimpan di memori proses, jadi di hosting
serverless batas ini hanya perkiraan; batas kuota harian Cloudflare tetap berlaku di sisi Cloudflare.
"""
from __future__ import annotations

import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

from server import ai  # noqa: E402
from server.app import buat_app  # noqa: E402

ai.muat_env(AKAR / ".env")  # hanya berlaku bila ada file .env (di hosting biasanya tidak ada)
app = buat_app()
