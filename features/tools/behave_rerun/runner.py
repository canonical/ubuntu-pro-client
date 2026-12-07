"""Run behave, then rerun only the failed scenarios, to absorb flaky tests.

Usage: python3 -m features.tools.behave_rerun [--results FILE] COMMAND...

COMMAND is the full command that runs behave, such as
``tox -e behave -- -D releases=noble``. Each run appends behave's rerun
formatter, the pretty formatter and, on a rerun, the locations of the
scenarios that failed, so the command must not set ``--format`` itself.

There is no rerun when behave fails without listing a failed scenario, or
when MAX_FAILING_SCENARIOS or more fail, because that points to a real
breakage rather than flaky tests. The exit code is the last attempt's.
With ``--results``, the outcome of every attempt is written to FILE (see
``results.py``).
"""

import argparse
import os
import subprocess
import tempfile
from typing import Callable, List, Optional

from features.tools.behave_rerun.results import Attempt, write_results

MAX_ATTEMPTS = 3
MAX_FAILING_SCENARIOS = 10


def _log(message: str) -> None:
    # Flush so these lines stay in order with behave's output in CI logs.
    print(message, flush=True)


def _read_locations(rerun_file: str) -> List[str]:
    if not os.path.exists(rerun_file):
        return []
    with open(rerun_file) as stream:
        lines = [line.strip() for line in stream]
    return [line for line in lines if line and not line.startswith("#")]


def run_with_retries(
    command: List[str],
    rerun_dir: str,
    run: Callable[[List[str]], int] = subprocess.call,
) -> List[Attempt]:
    """Run command up to MAX_ATTEMPTS times and return every attempt.

    Each attempt writes its own rerun file in rerun_dir, so a run that
    crashes before writing one is never mistaken for the previous run.
    """
    attempts = []  # type: List[Attempt]
    targets = []  # type: List[str]
    for number in range(1, MAX_ATTEMPTS + 1):
        rerun_file = os.path.join(rerun_dir, "attempt-{}.rerun".format(number))
        # Behave pairs --outfile with the --format before it. Without a
        # formatter for stdout, behave prints nothing to the console.
        argv = (
            command
            + ["--format", "rerun", "--outfile", rerun_file]
            + ["--format", "pretty"]
            + targets
        )
        _log(
            "Behave attempt {}/{}: {}".format(
                number, MAX_ATTEMPTS, " ".join(argv)
            )
        )
        attempt = Attempt(run(argv), _read_locations(rerun_file))
        attempts.append(attempt)
        if attempt.exit_code == 0:
            return attempts
        if not attempt.failed:
            _log("Behave failed without listing failed scenarios; no rerun")
            return attempts
        _log("Failed scenarios:\n  " + "\n  ".join(attempt.failed))
        if len(attempt.failed) >= MAX_FAILING_SCENARIOS:
            _log("{} scenarios failed; no rerun".format(len(attempt.failed)))
            return attempts
        targets = attempt.failed

    _log("Behave still failing after {} attempts".format(MAX_ATTEMPTS))
    return attempts


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m features.tools.behave_rerun",
        description=__doc__.splitlines()[0],
    )
    parser.add_argument(
        "--results", help="write the outcome of every attempt to this file"
    )
    parser.add_argument(
        "command",
        nargs=argparse.REMAINDER,
        help="the command that runs behave",
    )
    args = parser.parse_args(argv)
    if not args.command:
        parser.error("the command that runs behave is missing")

    with tempfile.TemporaryDirectory() as rerun_dir:
        attempts = run_with_retries(args.command, rerun_dir)
    if args.results:
        write_results(args.results, attempts)
    return attempts[-1].exit_code
