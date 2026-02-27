#!/bin/bash
#
# Execute a SQL file against the configured database.
# For postgres: uses psql with PGHOST/PGUSER/etc env vars.
# For duckdb: uses the duckdb CLI.
#
# Usage: run_sql.sh <sql_file> [--db-type=postgres|duckdb]

SQL_FILE="$1"
DB_TYPE="${DB_TYPE:-postgres}"

# Parse optional arguments
for arg in "$@"; do
    if [[ "$arg" == --db-type=* ]]; then
        DB_TYPE="${arg#*=}"
    fi
done

if [ ! -f "$SQL_FILE" ]; then
    echo "Error: SQL file not found: $SQL_FILE" >&2
    exit 1
fi

case "$DB_TYPE" in
    postgres)
        # psql returns rows; empty output (or "(0 rows)") = pass
        psql -t -A -f "$SQL_FILE" 2>&1
        ;;
    duckdb)
        DB_PATH="${DUCKDB_PATH:-/app/database.duckdb}"
        duckdb "$DB_PATH" < "$SQL_FILE" 2>&1
        ;;
    *)
        echo "Error: unsupported db type: $DB_TYPE" >&2
        exit 1
        ;;
esac
