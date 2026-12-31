"""Run a synthetic generation, acceptance and measurement pass."""
import argparse
import json
from time import perf_counter

from psycopg import sql

from scripts.phase1 import connect
from src.revintel.data_generation.population import generate
from src.revintel.etl.pipeline import ingest


def measure(conn, schema):
    with conn.transaction():
        conn.execute(sql.SQL("SET LOCAL search_path TO {}, pg_temp").format(sql.Identifier(schema)))
        stats = {}
        for key, query in {
            "coverage": "SELECT min(submitted),max(submitted),count(DISTINCT date_trunc('month',submitted)) FROM claims",
            "reversal_count": "SELECT count(*) FROM payments WHERE amount<0",
            "storage_bytes": """SELECT sum(pg_total_relation_size(oid)) FROM pg_class
                WHERE relnamespace=current_schema()::regnamespace AND relkind='r'""",
            "multi_child_claims": """SELECT count(*) FROM
                (SELECT claim FROM lines GROUP BY claim HAVING count(*)>1) l
                JOIN (SELECT claim FROM payments GROUP BY claim HAVING count(*)>1) p USING(claim)
                JOIN (SELECT claim FROM denials GROUP BY claim HAVING count(*)>1) d USING(claim)""",
        }.items():
            stats[key] = conn.execute(query).fetchone()
        for key, group in {
            "initial": "initial FROM claims", "current": "status FROM claims",
            "payer": "label FROM claims c JOIN contracts k ON k.id=c.contract JOIN payers p ON p.id=k.payer",
            "unit": "label FROM claims c JOIN providers v ON v.id=c.provider JOIN departments d ON d.id=v.department",
            "appeals": "outcome FROM appeals",
        }.items():
            stats[key] = dict(
                (label, count) for count, label in conn.execute(f"SELECT count(*), {group} GROUP BY 2"))
        return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--size", type=int, default=50000)
    args = parser.parse_args()
    schema = f"phase2_s{args.seed}_n{args.size}"
    start = perf_counter()
    delivery = generate(args.seed, args.size)
    generated = perf_counter() - start
    with connect() as conn:
        conn.autocommit = True
        start = perf_counter()
        result = ingest(conn, delivery, schema)
        elapsed = perf_counter() - start
        result.update(measure(conn, schema))
    result.update(schema=schema, generation_s=round(generated, 3), ingestion_s=round(elapsed, 3),
                  input_rows_per_s=round(result["inputs"] / elapsed))
    print(json.dumps(result, default=str, indent=2))


if __name__ == "__main__":
    main()
