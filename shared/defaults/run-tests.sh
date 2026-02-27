#!/bin/bash
#
# Generic DEA-Bench test runner.
# Runs all test files in /tests/:
#   *.sql — SQL assertions (query returns rows = FAIL)
#   *.sh  — Shell assertions (exit code != 0 = FAIL)
#
# Emits structured output for the GenericParser:
#   [dea-bench] PASS|FAIL test_name
#   [dea-bench] results: PASS=N FAIL=N TOTAL=N

set -o pipefail

PASS=0
FAIL=0
TOTAL=0

# Parse arguments
for arg in "$@"; do
    case $arg in
        --environment=*) ENVIRONMENT="${arg#*=}" ;;
    esac
done

# Step 1: Run test setup script if it exists
if [ -f "/scripts/test-setup.sh" ]; then
    bash /scripts/test-setup.sh
fi

# Step 2: Run SQL test files
for test_file in /tests/*.sql; do
    [ -f "$test_file" ] || continue
    test_name=$(basename "$test_file" .sql)
    TOTAL=$((TOTAL + 1))

    result=$(bash /scripts/run_sql.sh "$test_file" 2>&1)
    exit_code=$?

    # SQL test passes if query returns 0 rows (empty result)
    # A non-empty result or non-zero exit code means failure
    if [ $exit_code -ne 0 ]; then
        echo "[dea-bench] FAIL $test_name"
        FAIL=$((FAIL + 1))
    elif [ -z "$result" ] || [ "$result" = "(0 rows)" ]; then
        echo "[dea-bench] PASS $test_name"
        PASS=$((PASS + 1))
    else
        # Check if result contains only column headers (no data rows)
        row_count=$(echo "$result" | grep -c "^" || true)
        if [ "$row_count" -le 2 ]; then
            echo "[dea-bench] PASS $test_name"
            PASS=$((PASS + 1))
        else
            echo "[dea-bench] FAIL $test_name"
            echo "  output: $result"
            FAIL=$((FAIL + 1))
        fi
    fi
done

# Step 3: Run shell test files
for test_file in /tests/*.sh; do
    [ -f "$test_file" ] || continue
    test_name=$(basename "$test_file" .sh)
    TOTAL=$((TOTAL + 1))

    bash "$test_file" 2>&1
    exit_code=$?

    if [ $exit_code -eq 0 ]; then
        echo "[dea-bench] PASS $test_name"
        PASS=$((PASS + 1))
    else
        echo "[dea-bench] FAIL $test_name"
        FAIL=$((FAIL + 1))
    fi
done

echo "[dea-bench] expected_test_count=$TOTAL"
echo "[dea-bench] results: PASS=$PASS FAIL=$FAIL TOTAL=$TOTAL"

# Exit with failure if any test failed
if [ $FAIL -gt 0 ]; then
    exit 1
fi
exit 0
