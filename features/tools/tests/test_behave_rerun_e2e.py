"""Run the helper against real behave on a tiny generated suite.

The suite lives in a temporary directory: a .feature file anywhere under the
repository's features/ would run as part of the real integration suite.
"""

import functools
import subprocess
import sys

import pytest

from features.tools.behave_rerun.results import Attempt
from features.tools.behave_rerun.runner import run_with_retries

pytestmark = pytest.mark.e2e

STEPS = """\
import os

from behave import given


@given('the step for "{key}" fails on its first run')
def step_fails_once(context, key):
    marker = "ran-" + key
    if not os.path.exists(marker):
        open(marker, "w").close()
        raise AssertionError("first run of " + key)


@given("the step always fails")
def step_always_fails(context):
    raise AssertionError("always fails")
"""

FLAKY_OUTLINE = """\
Feature: Flaky
  Scenario Outline: Fails on its first run
    Given the step for "<key>" fails on its first run

    Examples:
      | key |
      | a   |
      | b   |
"""

ALWAYS_FAILS = """\
Feature: Broken
  Scenario: Always fails
    Given the step always fails
"""


def write_suite(tmp_path, feature_text):
    steps = tmp_path / "suite" / "features" / "steps"
    steps.mkdir(parents=True)
    (steps / "steps.py").write_text(STEPS)
    (steps.parent / "test.feature").write_text(feature_text)
    (tmp_path / "rerun").mkdir()
    return tmp_path / "suite"


def run_helper(tmp_path, feature_text):
    suite_dir = str(write_suite(tmp_path, feature_text))
    return run_with_retries(
        [sys.executable, "-m", "behave"],
        str(tmp_path / "rerun"),
        functools.partial(subprocess.call, cwd=suite_dir),
    )


def test_flaky_outline_rows(tmp_path):
    attempts = run_helper(tmp_path, FLAKY_OUTLINE)

    assert attempts == [
        Attempt(1, ["features/test.feature:7", "features/test.feature:8"]),
        Attempt(0, []),
    ]


def test_persistent_failure(tmp_path):
    # A rerun that selected no scenario would pass, so the second and third
    # failures show that each rerun ran the failed scenario again.
    attempts = run_helper(tmp_path, ALWAYS_FAILS)

    assert attempts == [Attempt(1, ["features/test.feature:2"])] * 3


def test_console_output(tmp_path, capfd):
    run_helper(tmp_path, ALWAYS_FAILS)

    assert "Scenario: Always fails" in capfd.readouterr().out
