"""Entorno mínimo para los tests sin necesitar .env ni servidor levantado."""

import os

os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "admin123")
os.environ.setdefault("PUBLIC_BASE_URL", "http://localhost:8080")
os.environ.setdefault("TOOL_DB_PATH", "data/test_tool.db")
