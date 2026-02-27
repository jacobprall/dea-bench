"""
Generic parser for DEA-Bench test output.

Expects test scripts to emit lines in the format:
    [dea-bench] PASS test_name
    [dea-bench] FAIL test_name

And a summary line:
    [dea-bench] results: PASS=N FAIL=N TOTAL=N

The summary is informational; the parser counts individual PASS/FAIL lines
as the source of truth.
"""

import re

from dea_bench.parsers.base_parser import BaseParser, UnitTestStatus, ParserResult


class GenericParser(BaseParser):
    INDIVIDUAL_RESULT_PATTERN = r"\[dea-bench\]\s+(PASS|FAIL)\s+(\S+)"
    SUMMARY_PATTERN = r"\[dea-bench\]\s+results:\s+PASS=(\d+)\s+FAIL=(\d+)\s+TOTAL=(\d+)"
    EXPECTED_COUNT_PATTERN = r"\[dea-bench\]\s+expected_test_count=(\d+)"

    def parse(self, content: str) -> ParserResult:
        results: dict[str, UnitTestStatus] = {}

        for match in re.finditer(self.INDIVIDUAL_RESULT_PATTERN, content):
            status_str = match.group(1)
            test_name = match.group(2)
            if status_str == "PASS":
                results[test_name] = UnitTestStatus.PASSED
            else:
                results[test_name] = UnitTestStatus.FAILED

        expected_match = re.search(self.EXPECTED_COUNT_PATTERN, content)
        expected_test_count = int(expected_match.group(1)) if expected_match else None

        pass_count = sum(1 for s in results.values() if s == UnitTestStatus.PASSED)
        fail_count = sum(1 for s in results.values() if s == UnitTestStatus.FAILED)
        total = len(results)

        if total == 0:
            status_message = "ERROR - no test results found"
        elif fail_count == 0 and (expected_test_count is None or total >= expected_test_count):
            status_message = (
                f"PASS - test results - Pass:{pass_count:3d}, "
                f"Fail:{fail_count:3d}, Total:{total:3d}"
            )
        else:
            status_message = (
                f"FAIL - test results - Pass:{pass_count:3d}, "
                f"Fail:{fail_count:3d}, Total:{total:3d}"
            )
            if expected_test_count is not None and total < expected_test_count:
                missing = expected_test_count - total
                status_message += f" [ WARNING: {missing} test result(s) not found ]"

        return ParserResult(
            test_results=results,
            status_message=status_message,
            expected_test_count=expected_test_count,
        )
