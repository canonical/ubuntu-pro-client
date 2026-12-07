"""Print GitHub Actions annotations for a behave_rerun results file.

Usage: python3 -m features.tools.behave_rerun.github RESULTS_FILE

Prints a warning for each scenario that failed and then passed on a rerun.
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


def _warning(location: str) -> str:
    path, _, line = location.rpartition(":")
    return "::warning file={},line={},title=Flaky scenario::{}".format(
        path, line, "Failed, then passed on a rerun"
    )


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    for location in passed_on_rerun(read_results(args[0])):
        print(_warning(location))
    return 0


if __name__ == "__main__":
    sys.exit(main())
