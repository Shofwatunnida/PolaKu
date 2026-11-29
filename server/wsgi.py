"""Titik masuk untuk hosting (gunicorn), mis. Render:

    gunicorn --workers 1 --threads 8 --bind 0.0.0.0:$PORT server.wsgi:app

Pakai SATU worker: batas pertanyaan (per perangkat & per hari) disimpan di memori proses.
Kredensial diambil dari variabel lingkungan yang diisi di dasbor hosting (bukan dari git).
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
