#!/usr/bin/env python3
"""Execute a SQL file against the configured database."""

import argparse
import os
import sys


def run_postgres(sql: str) -> str:
    import psycopg

    conn_params = {
        "host": os.environ.get("PGHOST", "postgres"),
        "port": int(os.environ.get("PGPORT", "5432")),
        "user": os.environ.get("PGUSER", "dea_bench"),
        "password": os.environ.get("PGPASSWORD", "dea_bench"),
        "dbname": os.environ.get("PGDATABASE", "dea_bench"),
    }

    with psycopg.connect(**conn_params) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            if cur.description:
                rows = cur.fetchall()
                return "\n".join(str(row) for row in rows)
    return ""


def run_duckdb(sql: str) -> str:
    import duckdb

    db_path = os.environ.get("DUCKDB_PATH", "/app/database.duckdb")
    con = duckdb.connect(db_path)
    result = con.execute(sql).fetchall()
    con.close()
    return "\n".join(str(row) for row in result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sql_file", help="Path to SQL file to execute")
    parser.add_argument("--db-type", default="postgres", choices=["postgres", "duckdb"])
    args = parser.parse_args()

    with open(args.sql_file) as f:
        sql = f.read()

    runners = {
        "postgres": run_postgres,
        "duckdb": run_duckdb,
    }

    try:
        output = runners[args.db_type](sql)
        if output:
            print(output)
    except Exception as e:
        print(f"Error executing SQL: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
