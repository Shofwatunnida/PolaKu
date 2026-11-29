"""Fungsi Python untuk Vercel: menjalankan server PolaKu (Flask) untuk alamat /api/*.

Folder frontend/ disajikan Vercel sebagai file statis (lihat vercel.json), jadi fungsi ini hanya
melayani /api/status dan /api/ai. Kredensial diisi di dasbor Vercel (Environment Variables), bukan di git.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.wsgi import app  # noqa: E402,F401
