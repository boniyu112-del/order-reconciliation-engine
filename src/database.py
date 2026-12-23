import os
from pathlib import Path

import psycopg


def load_local_env():
    env_path = Path(__file__).resolve().parents[1] / ".env"

    if not env_path.exists():
        return {}

    values = {}

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#"):
            continue

        key, separator, value = line.partition("=")

        if separator:
            values[key.strip()] = value.strip().strip('"').strip("'")

    return values


def get_connection():
    settings = load_local_env()

    def setting(name):
        return os.environ.get(name) or settings.get(name)

    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.environ.get("POSTGRES_PORT", "15432")),
        dbname=setting("POSTGRES_DB"),
        user=setting("POSTGRES_USER"),
        password=setting("POSTGRES_PASSWORD"),
        connect_timeout=5,
    )
