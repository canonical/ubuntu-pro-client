import pytest

from features.tools.behave_rerun.github import main, passed_on_rerun
from features.tools.behave_rerun.results import Attempt, write_results

FIRST = "features/a.feature:4"
SECOND = "features/b.feature:12"
CRASHED = Attempt(2, [])
PASSED = Attempt(0, [])
USAGE_EXIT_CODE = 2


@pytest.mark.parametrize(
    "attempts, expected",
    [
        pytest.param([PASSED], [], id="clean-run"),
        pytest.param(
            [Attempt(1, [FIRST, SECOND]), PASSED],
            [FIRST, SECOND],
            id="all-pass-on-rerun",
        ),
        pytest.param(
            [Attempt(1, [FIRST, SECOND])] + [Attempt(1, [SECOND])] * 2,
            [FIRST],
            id="some-pass-on-rerun",
        ),
        pytest.param([Attempt(1, [FIRST])] * 3, [], id="persistent"),
        pytest.param([Attempt(1, [FIRST])], [], id="no-rerun"),
        pytest.param([Attempt(1, [FIRST]), CRASHED], [], id="rerun-crashed"),
    ],
)
def test_passed_on_rerun(attempts, expected):
    assert passed_on_rerun(attempts) == expected


class TestMain:
    def test_warnings(self, tmp_path, capsys):
        results = str(tmp_path / "results.json")
        write_results(results, [Attempt(1, [FIRST, SECOND]), PASSED])

        code = main([results])

        assert code == 0
        assert capsys.readouterr().out == (
            "::warning file=features/a.feature,line=4,title=Flaky scenario"
            "::Failed, then passed on a rerun\n"
            "::warning file=features/b.feature,line=12,title=Flaky scenario"
            "::Failed, then passed on a rerun\n"
        )

    def test_errors_for_scenarios_failing_on_last_attempt(
        self, tmp_path, capsys
    ):
        results = str(tmp_path / "results.json")
        write_results(results, [Attempt(1, [FIRST]), Attempt(1, [FIRST])])

        assert main([results]) == 0
        assert capsys.readouterr().out == (
            "::error file=features/a.feature,line=4,title=Failed scenario"
            "::Failed on the last attempt\n"
        )

    def test_no_results_file(self):
        assert main([]) == USAGE_EXIT_CODE
