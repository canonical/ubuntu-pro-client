"""Check that the feature files can be read into the suite model.

Usage: python -m features.tools.suite [REPO_ROOT]
"""

import sys
from typing import List, Optional

from features.tools.suite.reader import SuiteReadError, read_suite


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    repo_root = args[0] if args else "."
    try:
        suite = read_suite(repo_root)
    except SuiteReadError as e:
        for diagnostic in e.diagnostics:
            print(diagnostic)
        count = len(e.diagnostics)
        print("{} problem(s) found".format(count), file=sys.stderr)
        return 1
    print("{} features OK".format(len(suite.features)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
