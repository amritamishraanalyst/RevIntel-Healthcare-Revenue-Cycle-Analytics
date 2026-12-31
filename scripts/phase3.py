"""Install reporting views in one transaction. Source data remains untouched."""
from pathlib import Path

from psycopg import sql

from scripts.phase1 import connect

SQL = Path(__file__).resolve().parents[1] / "analytics" / "sql"


def install(conn, source="phase2_s42_n50000", target="phase3"):
    with conn.transaction():
        conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(target)))
        conn.execute(sql.SQL("SET LOCAL search_path TO {}, {}, pg_temp").format(
            sql.Identifier(target), sql.Identifier(source)))
        for filename in ("claims.sql", "metrics.sql"):
            conn.execute((SQL / filename).read_text(encoding="utf8"))


if __name__ == "__main__":
    with connect() as connection:
        install(connection)
        print(connection.execute("SELECT claims,net,difference FROM phase3.executive").fetchone())
