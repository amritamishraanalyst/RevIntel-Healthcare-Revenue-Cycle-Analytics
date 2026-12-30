"""Integration check against the running RevIntel PostgreSQL service."""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv


def test_postgresql_connection():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    with psycopg.connect(
        host="127.0.0.1",
        port=os.getenv("POSTGRES_PORT", "5433"),
        dbname=os.getenv("POSTGRES_DB", "revintel"),
        user=os.getenv("POSTGRES_USER", "revintel"),
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
    ) as connection:
        assert connection.info.server_version // 10000 == 16
        assert connection.execute("SELECT 1").fetchone() == (1,)
