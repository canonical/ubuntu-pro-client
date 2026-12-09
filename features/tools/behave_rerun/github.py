"""Print GitHub Actions annotations for a behave_rerun results file.

Usage: python3 -m features.tools.behave_rerun.github RESULTS_FILE

Prints a warning for each scenario that failed and then passed on a rerun,
and an error for each scenario that still failed on the last attempt.
"""

import sys
from typing import List, Optional

from features.tools.behave_rerun.results import Attempt, read_results


def passed_on_rerun(attempts: List[Attempt]) -> List[str]:
    """Return the locations that failed on one attempt and passed on the next.

    An attempt that crashed, failing without listing failed scenarios, shows
    nothing about the scenarios it was meant to rerun.
    """
    passed = []  # type: List[str]
    for previous, attempt in zip(attempts, attempts[1:]):
        if attempt.exit_code != 0 and not attempt.failed:
            continue
        passed += [loc for loc in previous.failed if loc not in attempt.failed]
    return passed


def still_failing(attempts: List[Attempt]) -> List[str]:
    """Return the locations that failed on the last attempt."""
    return attempts[-1].failed if attempts else []


def _annotation(level: str, title: str, message: str, location: str) -> str:
    path, _, line = location.rpartition(":")
    return "::{} file={},line={},title={}::{}".format(
        level, path, line, title, message
    )


def _warning(location: str) -> str:
    return _annotation(
        "warning", "Flaky scenario", "Failed, then passed on a rerun", location
    )


def _error(location: str) -> str:
    return _annotation(
        "error", "Failed scenario", "Failed on the last attempt", location
    )


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    attempts = read_results(args[0])
    for location in passed_on_rerun(attempts):
        print(_warning(location))
    for location in still_failing(attempts):
        print(_error(location))
    return 0


if __name__ == "__main__":
    sys.exit(main())
