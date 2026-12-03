import json
import os
import subprocess
import sys
import textwrap

import pytest

from features.tools.coverage.records import main
from features.tools.suite.releases import (
    Line,
    Release,
    UbuntuReleasesError,
    load_ubuntu_releases,
)

CSV = """\
version,codename,series,created,release,eol
18.04 LTS,Bionic Beaver,bionic,2017-10-19,2018-04-26,2023-05-31
20.04 LTS,Focal Fossa,focal,2019-10-17,2020-04-23,2025-05-29
21.10,Impish Indri,impish,2021-04-22,2021-10-14,2022-07-14
22.04 LTS,Jammy Jellyfish,jammy,2021-10-14,2022-04-21,2027-06-01
24.04 LTS,Noble Numbat,noble,2023-10-12,2024-04-25,2029-05-31
"""
TARGETS = """\
lxd-vm:
  - jammy
  - noble
lxd-container:
  - bionic
  - focal
  - jammy
  - noble
"""
FEATURE = """\
Feature: Example
  Scenario Outline: Behavior
    Given a `<release>` `<machine_type>` machine

    {tags}
    Examples:
      | release | machine_type |
{rows}
"""
ROLLING = "@releases:lts_supported @machine_types:lxd-vm"


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "features").mkdir()
    (tmp_path / "features" / "targets.yaml").write_text(TARGETS)
    (tmp_path / "ubuntu.csv").write_text(CSV)
    return tmp_path


def _feature(repo, rows, tags=ROLLING, name="x.feature"):
    body = "\n".join("      | {} | {} |".format(r, m) for r, m in rows)
    (repo / "features" / name).write_text(FEATURE.format(tags=tags, rows=body))


def _run(repo, capsys):
    code = main([str(repo), "--distro-info-csv", str(repo / "ubuntu.csv")])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


class TestLoadUbuntuReleases:
    def test_marks_lines_and_keeps_file_order(self, tmp_path):
        (tmp_path / "u.csv").write_text(CSV)
        releases = load_ubuntu_releases(str(tmp_path / "u.csv"))
        assert [r.name for r in releases.releases] == [
            "bionic",
            "focal",
            "impish",
            "jammy",
            "noble",
        ]
        assert releases.releases[0] == Release("bionic", Line.LTS)
        assert releases.line_of("impish") is Line.INTERIM

    def test_missing_file(self, tmp_path):
        with pytest.raises(UbuntuReleasesError, match="nope.csv"):
            load_ubuntu_releases(str(tmp_path / "nope.csv"))

    @pytest.mark.parametrize(
        "content,message",
        [
            ("version,series\n", "no releases"),
            ("version,series\n22.04 LTS,\n", "empty 'series'"),
            ("version,series\n,jammy\n", "line 2: empty 'version'"),
        ],
    )
    def test_unusable_rows(self, tmp_path, content, message):
        (tmp_path / "u.csv").write_text(content)
        with pytest.raises(UbuntuReleasesError, match=message):
            load_ubuntu_releases(str(tmp_path / "u.csv"))

    def test_file_with_byte_order_mark(self, tmp_path):
        (tmp_path / "u.csv").write_text(CSV, encoding="utf-8-sig")
        releases = load_ubuntu_releases(str(tmp_path / "u.csv"))
        assert releases.line_of("jammy") is Line.LTS

    def test_missing_column_is_named(self, tmp_path):
        (tmp_path / "u.csv").write_text("version,name\n22.04 LTS,jammy\n")
        with pytest.raises(UbuntuReleasesError, match="'series'") as e:
            load_ubuntu_releases(str(tmp_path / "u.csv"))
        assert "u.csv" in str(e.value)


class TestCoverageRecords:
    def test_ticket_example(self, repo, capsys):
        _feature(repo, [("jammy", "lxd-vm")])
        code, out, err = _run(repo, capsys)
        assert (code, err) == (0, "")
        [record] = json.loads(out)
        assert record["targets"] == [
            {"machine_type": "lxd-vm", "release": "jammy"}
        ]
        assert "selectors" in record["declaration"]
        assert record["declaration"]["machine_types"] == ["lxd-vm"]
        assert record["declaration"]["selectors"] == ["lts_supported"]
        assert record["scenario_name"] == "Behavior"
        assert record["feature_path"] == "features/x.feature"
        assert len(record["cases"]) == 1

    def test_fixed_declaration_and_target_order(self, repo, capsys):
        _feature(
            repo,
            [
                ("noble", "lxd-vm"),
                ("jammy", "lxd-container"),
                ("jammy", "lxd-vm"),
            ],
            tags="@releases:fixed",
        )
        code, out, _ = _run(repo, capsys)
        assert code == 0
        [record] = json.loads(out)
        assert record["declaration"] == {}
        assert [
            (t["release"], t["machine_type"]) for t in record["targets"]
        ] == [
            ("jammy", "lxd-container"),
            ("jammy", "lxd-vm"),
            ("noble", "lxd-vm"),
        ]

    def test_records_follow_suite_order_and_keep_their_own_declaration(
        self, repo, capsys
    ):
        two_groups = """\
Feature: {title}
  Scenario Outline: {first}
    Given a `<release>` `<machine_type>` machine

    @releases:fixed
    Examples:
      | release | machine_type |
      | noble   | lxd-vm       |

    @releases:lts_supported @machine_types:lxd-container
    Examples:
      | release | machine_type  |
      | jammy   | lxd-container |

  Scenario Outline: {second}
    Given a `<release>` `<machine_type>` machine

    @releases:fixed
    Examples:
      | release | machine_type |
      | focal   | lxd-container |
"""
        for name, title in [("b.feature", "B"), ("a.feature", "A")]:
            (repo / "features" / name).write_text(
                two_groups.format(title=title, first="One", second="Two")
            )
        code, out, _ = _run(repo, capsys)
        assert code == 0
        summary = [
            (
                r["feature_path"],
                r["scenario_name"],
                r["targets"][0]["release"],
                "selectors" in r["declaration"],
            )
            for r in json.loads(out)
        ]
        assert summary == [
            ("features/a.feature", "One", "noble", False),
            ("features/a.feature", "One", "jammy", True),
            ("features/a.feature", "Two", "focal", False),
            ("features/b.feature", "One", "noble", False),
            ("features/b.feature", "One", "jammy", True),
            ("features/b.feature", "Two", "focal", False),
        ]

    def test_rolling_declaration_is_written_in_full(self, repo, capsys):
        _feature(
            repo,
            [("jammy", "lxd-vm")],
            tags=ROLLING
            + " @releases:since:lts:jammy @releases:until:lts:noble"
            + " @releases:skip:jammy+lxd-vm:expires:2030-01-31",
        )
        code, out, _ = _run(repo, capsys)
        assert code == 0
        [record] = json.loads(out)
        assert record["declaration"] == {
            "bounds": [{"line": "lts", "lower": "jammy", "upper": "noble"}],
            "machine_types": ["lxd-vm"],
            "selectors": ["lts_supported"],
            "skips": [
                {
                    "expires": "2030-01-31",
                    "machine_type": "lxd-vm",
                    "release": "jammy",
                }
            ],
        }
        assert record["feature_title"] == "Example"
        assert record["source"] == {"line": 6, "path": "features/x.feature"}
        assert record["cases"][0]["parameters"] == [
            {"name": "release", "value": "jammy"},
            {"name": "machine_type", "value": "lxd-vm"},
        ]

    def test_unoffered_pair_still_yields_record(self, repo, capsys):
        _feature(repo, [("focal", "lxd-vm")])
        code, out, _ = _run(repo, capsys)
        assert code == 0
        assert json.loads(out)[0]["targets"][0]["release"] == "focal"

    def test_skip_with_expiry_is_written_as_iso_date(self, repo, capsys):
        _feature(
            repo,
            [("jammy", "lxd-vm")],
            tags=ROLLING + " @releases:skip:focal+lxd-vm:expires:2030-01-31",
        )
        code, out, _ = _run(repo, capsys)
        assert code == 0
        [skip] = json.loads(out)[0]["declaration"]["skips"]
        assert skip == {
            "expires": "2030-01-31",
            "machine_type": "lxd-vm",
            "release": "focal",
        }

    def test_module_entry_point(self, repo):
        _feature(repo, [("jammy", "lxd-vm")])
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "features.tools.coverage",
                str(repo),
                "--distro-info-csv",
                str(repo / "ubuntu.csv"),
            ],
            stdout=subprocess.PIPE,
            universal_newlines=True,
        )
        assert result.returncode == 0
        assert json.loads(result.stdout)[0]["targets"]

    def test_output_is_identical_across_hash_seeds(self, repo):
        _feature(
            repo,
            [("jammy", "lxd-vm")],
            tags="@releases:lts_supported @releases:interim "
            "@machine_types:lxd-vm @machine_types:lxd-container "
            "@releases:skip:focal @releases:skip:bionic+lxd-vm",
        )
        outputs = {
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "features.tools.coverage",
                    str(repo),
                    "--distro-info-csv",
                    str(repo / "ubuntu.csv"),
                ],
                stdout=subprocess.PIPE,
                universal_newlines=True,
                env=dict(os.environ, PYTHONHASHSEED=seed),
            ).stdout
            for seed in ("1", "2", "3")
        }
        assert len(outputs) == 1
        declaration = json.loads(outputs.pop())[0]["declaration"]
        assert declaration["machine_types"] == ["lxd-container", "lxd-vm"]
        assert declaration["selectors"] == ["interim", "lts_supported"]


class TestFailures:
    def test_unknown_names_fail_with_source_and_no_records(self, repo, capsys):
        _feature(
            repo,
            [("jammy", "wsl2"), ("zesty", "lxd-vm"), ("impish", "lxd-vm")],
        )
        code, out, err = _run(repo, capsys)
        assert code == 1
        assert err == "3 problem(s) found\n"
        assert out.splitlines() == [
            "features/x.feature:8: machine type 'wsl2' is not in "
            "features/targets.yaml",
            "features/x.feature:9: release 'zesty' is not a known Ubuntu "
            "release",
            "features/x.feature:10: release 'impish' is not offered by any "
            "machine type in features/targets.yaml",
        ]

    def test_row_with_both_unknown_gets_two_diagnostics(self, repo, capsys):
        _feature(repo, [("zesty", "wsl2")])
        code, out, err = _run(repo, capsys)
        assert code == 1
        assert err == "2 problem(s) found\n"
        assert len(out.splitlines()) == 2

    def test_dropped_release_flags_every_row(self, repo, capsys):
        (repo / "features" / "targets.yaml").write_text(
            "lxd-vm:\n  - jammy\n  - noble\n"
        )
        _feature(
            repo,
            [("jammy", "lxd-vm"), ("focal", "lxd-vm"), ("bionic", "lxd-vm")],
        )
        code, out, _ = _run(repo, capsys)
        assert code == 1
        assert out.splitlines() == [
            "features/x.feature:9: release 'focal' is not offered by any "
            "machine type in features/targets.yaml",
            "features/x.feature:10: release 'bionic' is not offered by any "
            "machine type in features/targets.yaml",
        ]

    def test_decoder_and_target_problems_both_reported(self, repo, capsys):
        _feature(repo, [("jammy", "wsl2")], tags="", name="a.feature")
        _feature(repo, [("zesty", "lxd-vm")], tags="", name="b.feature")
        code, out, err = _run(repo, capsys)
        assert code == 1
        lines = out.splitlines()
        assert [line.rsplit(": ", 1)[0] for line in lines] == [
            "features/a.feature:6",
            "features/a.feature:8",
            "features/b.feature:6",
            "features/b.feature:8",
        ]
        assert "wsl2" in lines[1] and "zesty" in lines[3]
        assert err == "4 problem(s) found\n"

    def test_both_data_files_missing_are_both_reported(self, repo, capsys):
        (repo / "ubuntu.csv").unlink()
        (repo / "features" / "targets.yaml").unlink()
        code, out, err = _run(repo, capsys)
        assert code == 1
        assert err == "2 problem(s) found\n"
        assert "ubuntu.csv" in out and "targets.yaml" in out

    def test_applicability_release_unknown_to_distro_info(self, repo, capsys):
        (repo / "features" / "targets.yaml").write_text(
            "lxd-vm:\n  - jammy\n  - typo\n"
        )
        # an unparsable feature file must not be reached
        (repo / "features" / "bad.feature").write_text("not gherkin\n")
        code, out, err = _run(repo, capsys)
        assert code == 1
        assert out.splitlines() == [
            "features/targets.yaml:1: release 'typo' is not a known Ubuntu "
            "release"
        ]
        assert err == "1 problem(s) found\n"

    @pytest.mark.parametrize(
        "name,content",
        [
            ("ubuntu.csv", None),
            ("ubuntu.csv", "version,name\n22.04 LTS,jammy\n"),
            ("features/targets.yaml", None),
            ("features/targets.yaml", "lxd-vm: [unclosed\n"),
            ("features/targets.yaml", "- just\n- a list\n"),
        ],
    )
    def test_unusable_data_input(self, repo, capsys, name, content):
        _feature(repo, [("jammy", "lxd-vm")])
        if content is None:
            (repo / name).unlink()
        else:
            (repo / name).write_text(textwrap.dedent(content))
        code, out, err = _run(repo, capsys)
        assert code == 1
        assert name.split("/")[-1] in out
        assert err == "1 problem(s) found\n"

    def test_unreadable_feature_file(self, repo, capsys):
        (repo / "features" / "bad.feature").write_text(
            "Feature: X\n  Scenario: plain\n    Given a thing\n"
        )
        code, out, err = _run(repo, capsys)
        assert code == 1
        assert "bad.feature" in out
        assert "problem(s) found" in err
