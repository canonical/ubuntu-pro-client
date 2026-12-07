import json
from typing import List, Optional

import pytest

from features.tools.behave_rerun.results import Attempt
from features.tools.behave_rerun.runner import main, run_with_retries

COMMAND = ["behave", "-D", "releases=noble"]
FIRST = "features/a.feature:4"
SECOND = "features/b.feature:12"
# Behave exits before it writes the rerun file, for example on a usage error.
CRASHED = None
CRASH_EXIT_CODE = 2
USAGE_EXIT_CODE = 2


class FakeBehave:
    """Plays one scripted behave run per call. Each run lists the scenarios
    that fail, and the fake writes them to the --outfile rerun file in the
    format of behave's rerun formatter."""

    def __init__(self, *runs: Optional[List[str]]):
        self._runs = list(runs)
        self.commands = []  # type: List[List[str]]

    def __call__(self, command: List[str]) -> int:
        self.commands.append(command)
        failed = self._runs.pop(0)
        if failed is CRASHED:
            return CRASH_EXIT_CODE
        if not failed:
            return 0
        rerun_file = command[command.index("--outfile") + 1]
        header = "# -- RERUN: {} failing scenarios during last test run.\n"
        with open(rerun_file, "w") as stream:
            stream.write(header.format(len(failed)))
            stream.write("".join(location + "\n" for location in failed))
            stream.write("\n")
        return 1


def formatter_args(tmp_path, attempt):
    return [
        "--format",
        "rerun",
        "--outfile",
        str(tmp_path / "attempt-{}.rerun".format(attempt)),
        "--format",
        "pretty",
    ]


def failed_scenarios(count):
    return ["features/many.feature:{}".format(line) for line in range(count)]


class TestRunWithRetries:
    def test_clean_run(self, tmp_path):
        behave = FakeBehave([])

        attempts = run_with_retries(COMMAND, str(tmp_path), behave)

        assert attempts == [Attempt(0, [])]
        assert behave.commands == [COMMAND + formatter_args(tmp_path, 1)]

    def test_flaky_scenarios(self, tmp_path):
        behave = FakeBehave([FIRST, SECOND], [])

        attempts = run_with_retries(COMMAND, str(tmp_path), behave)

        assert attempts == [Attempt(1, [FIRST, SECOND]), Attempt(0, [])]
        assert behave.commands == [
            COMMAND + formatter_args(tmp_path, 1),
            COMMAND + formatter_args(tmp_path, 2) + [FIRST, SECOND],
        ]

    def test_rerun_narrows_to_still_failing(self, tmp_path):
        behave = FakeBehave([FIRST, SECOND], [SECOND], [])

        run_with_retries(COMMAND, str(tmp_path), behave)

        assert behave.commands[2] == (
            COMMAND + formatter_args(tmp_path, 3) + [SECOND]
        )

    def test_persistent_failure(self, tmp_path):
        behave = FakeBehave([FIRST], [FIRST], [FIRST])

        attempts = run_with_retries(COMMAND, str(tmp_path), behave)

        assert attempts == [Attempt(1, [FIRST])] * 3

    @pytest.mark.parametrize(
        "failed_count, expected_attempts",
        [
            pytest.param(9, 2, id="below-limit"),
            pytest.param(10, 1, id="at-limit"),
        ],
    )
    def test_failure_limit(self, tmp_path, failed_count, expected_attempts):
        behave = FakeBehave(failed_scenarios(failed_count), [])

        attempts = run_with_retries(COMMAND, str(tmp_path), behave)

        assert len(attempts) == expected_attempts

    def test_crash_without_rerun_file(self, tmp_path):
        behave = FakeBehave(CRASHED)

        attempts = run_with_retries(COMMAND, str(tmp_path), behave)

        assert attempts == [Attempt(CRASH_EXIT_CODE, [])]

    def test_crash_after_a_failure(self, tmp_path):
        # The first run's rerun file still exists when the rerun crashes.
        behave = FakeBehave([FIRST], CRASHED)

        attempts = run_with_retries(COMMAND, str(tmp_path), behave)

        assert attempts == [Attempt(1, [FIRST]), Attempt(CRASH_EXIT_CODE, [])]


class TestMain:
    def test_results_file(self, tmp_path):
        # `false` stands in for a behave that crashes without listing failed
        # scenarios. It ignores its arguments, which are shaped like the CI
        # command's so that their options stay part of the command.
        command = ["false", "-e", "behave", "--", "-D", "releases=noble"]
        results = tmp_path / "out" / "results.json"

        code = main(["--results", str(results)] + command)

        assert code == 1
        assert json.loads(results.read_text()) == {
            "attempts": [{"exit_code": 1, "failed": []}]
        }

    def test_no_command(self):
        with pytest.raises(SystemExit) as excinfo:
            main([])

        assert excinfo.value.code == USAGE_EXIT_CODE
