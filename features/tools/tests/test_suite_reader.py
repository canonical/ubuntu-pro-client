import dataclasses
import textwrap

import pytest
from behave.parser import parse_feature

from features.tools.suite.model import (
    Parameter,
    ScenarioId,
    SourceRef,
    Suite,
    Target,
)
from features.tools.suite.reader import (
    SuiteReadError,
    read_feature,
    read_suite,
)

VALID = '''\
@feature_tag
Feature: Fix command

  Background:
    Given a clean checkout

  @scenario_tag
  Scenario Outline: Useful failure for <package>
    Given a `<release>` `<machine_type>` machine
    When I run `pro fix <package>`
    Then I will see the following on stdout:
      """
      Not fixed: <REDACTED>
      """

    @first
    Examples: ubuntu release
      | release | machine_type  | package |
      | focal   | lxd-container | a       |
      | focal   | lxd-container | b       |

    @second
    Examples:
      | release | machine_type | package |
      | noble   | lxd-vm       |         |

  Scenario Outline: Second behavior
    Given a `<release>` `<machine_type>` machine

    Examples:
      | release | machine_type |
      | noble   | lxd-vm       |
'''


RULE = """\
Feature: F
  Rule: R
"""

PLAIN_SCENARIO = """\
Feature: F
  Scenario: S
    Given x
"""


def _write(tmp_path, content, name="a.feature"):
    (tmp_path / name).write_text(textwrap.dedent(content))
    return str(tmp_path)


def _errors(root):
    with pytest.raises(SuiteReadError) as excinfo:
        read_suite(root, ["a.feature"])
    return [str(d) for d in excinfo.value.diagnostics]


class TestValidFeature:
    def test_full_model(self, tmp_path):
        suite = read_suite(_write(tmp_path, VALID), ["a.feature"])

        assert (suite.framework, suite.version) == ("behave", 1)
        (feature,) = suite.features
        assert feature.path == "a.feature"
        assert feature.title == "Fix command"
        assert feature.tags == ("feature_tag",)
        assert feature.source == SourceRef("a.feature", 2)

        first, second = feature.scenarios
        assert first.id == ScenarioId(
            "a.feature", "Useful failure for <package>"
        )
        assert first.tags == ("scenario_tag",)
        assert first.source.line == 8
        assert second.tags == ()

        group_one, group_two = first.parameter_groups
        assert (group_one.name, group_one.tags) == (
            "ubuntu release",
            ("first",),
        )
        assert group_one.source.line == 17
        assert group_one.columns == ("release", "machine_type", "package")
        assert (group_two.name, group_two.tags) == ("", ("second",))

        case_a, case_b = group_one.cases
        assert (case_a.source.line, case_b.source.line) == (19, 20)
        assert case_a.parameters == (
            Parameter("release", "focal"),
            Parameter("machine_type", "lxd-container"),
            Parameter("package", "a"),
        )
        assert (
            case_a.target == case_b.target == Target("focal", "lxd-container")
        )
        assert first.case_id(case_a) != first.case_id(case_b)
        assert case_a.effective_tags == (
            "feature_tag",
            "scenario_tag",
            "first",
        )
        assert group_two.cases[0].effective_tags == (
            "feature_tag",
            "scenario_tag",
            "second",
        )
        # An empty value is a legitimate parameter.
        assert group_two.cases[0].parameters[2] == Parameter("package", "")

    def test_model_holds_no_behave_objects(self, tmp_path):
        def walk(value):
            if dataclasses.is_dataclass(value):
                assert type(value).__module__ == "features.tools.suite.model"
                for field in dataclasses.fields(value):
                    walk(getattr(value, field.name))
            elif isinstance(value, (tuple, frozenset)):
                for item in value:
                    walk(item)
            else:
                assert isinstance(value, (str, int))

        walk(read_suite(_write(tmp_path, VALID), ["a.feature"]))

    def test_column_order_does_not_change_case_identity(self, tmp_path):
        root = _write(
            tmp_path,
            """\
            Feature: F
              Scenario Outline: S
                Given a thing

                Examples:
                  | release | machine_type |
                  | noble   | lxd-vm       |

                Examples:
                  | machine_type | release |
                  | lxd-vm       | noble   |
            """,
        )
        (error,) = _errors(root)
        assert error.startswith("a.feature:11: duplicate case")
        assert "a.feature:7" in error


class TestRejectedSource:
    def test_invalid_gherkin(self, tmp_path):
        root = _write(
            tmp_path,
            """\
            Feature: F
              Scenario Outline: S
                Given a thing
                Examples:
                  | a |
                Bogus line
            """,
        )
        (error,) = _errors(root)
        assert error.startswith("a.feature:")
        assert "invalid Gherkin" in error

    def test_empty_examples(self, tmp_path):
        root = _write(
            tmp_path,
            """\
            Feature: F
              Scenario Outline: S
                Given a thing

                Examples:
                  | release | machine_type |
            """,
        )
        assert _errors(root) == ["a.feature:5: Examples has no rows"]

    @pytest.mark.parametrize("keyword", ["Scenario", "Rule"])
    def test_scenario_shapes_outside_the_model(self, tmp_path, keyword):
        root = _write(
            tmp_path,
            """\
            Feature: F
              {}: S
                Given a thing
            """.format(
                keyword
            ),
        )
        (error,) = _errors(root)
        assert error.startswith("a.feature:2:")
        assert "not supported" in error

    @pytest.mark.parametrize("missing", ["release", "machine_type"])
    def test_missing_target_column(self, tmp_path, missing):
        present = "machine_type" if missing == "release" else "release"
        root = _write(
            tmp_path,
            """\
            Feature: F
              Scenario Outline: S
                Given a thing

                Examples:
                  | {} |
                  | x |
            """.format(
                present
            ),
        )
        assert _errors(root) == [
            "a.feature:5: Examples is missing the required {!r} column".format(
                missing
            )
        ]

    def test_all_problems_are_reported_and_no_suite_returned(self, tmp_path):
        _write(tmp_path, RULE, name="bad1.feature")
        _write(tmp_path, PLAIN_SCENARIO, name="bad2.feature")
        _write(tmp_path, VALID)
        with pytest.raises(SuiteReadError) as excinfo:
            read_suite(
                str(tmp_path), ["a.feature", "bad1.feature", "bad2.feature"]
            )
        assert [str(d.source) for d in excinfo.value.diagnostics] == [
            "bad1.feature:2",
            "bad2.feature:2",
        ]

    def test_default_discovery_reads_features_directory(self, tmp_path):
        features = tmp_path / "features"
        features.mkdir()
        (features / "a.feature").write_text(VALID)
        suite = read_suite(str(tmp_path))
        assert isinstance(suite, Suite)
        assert [f.path for f in suite.features] == ["features/a.feature"]

    def test_discovery_takes_a_directory_and_extension(self, tmp_path):
        other = tmp_path / "specs"
        other.mkdir()
        (other / "a.fakefeature").write_text(textwrap.dedent(VALID))
        (other / "b.feature").write_text("not gherkin")
        suite = read_suite(
            str(tmp_path), features_dir="specs", extension=".fakefeature"
        )
        assert [f.path for f in suite.features] == ["specs/a.fakefeature"]


OUTLINE = """\
Feature: F
  Scenario Outline: {name}
    Given a `<release>` `<machine_type>` machine
{extra}
    Examples:
{table}
"""


VALID_TABLE = """\
| release | machine_type |
| a       | b            |
"""


def _outline(tmp_path, table, name="S", extra=""):
    content = OUTLINE.format(
        name=name,
        extra=textwrap.indent(textwrap.dedent(extra), "    ").rstrip(),
        table=textwrap.indent(textwrap.dedent(table), "      "),
    )
    return _write(tmp_path, content)


class TestMoreRejectedSource:
    def test_outline_without_examples(self, tmp_path):
        root = _write(
            tmp_path,
            """\
            Feature: F
              Scenario Outline: S
                Given a thing
            """,
        )
        assert _errors(root) == [
            "a.feature:2: Scenario Outline 'S' has no Examples"
        ]

    def test_duplicate_scenario_name(self, tmp_path):
        root = _write(
            tmp_path,
            """\
            Feature: F
              Scenario Outline: S
                Given a thing

                Examples:
                  | release | machine_type |
                  | a       | b            |

              Scenario Outline: S
                Given a thing

                Examples:
                  | release | machine_type |
                  | c       | d            |
            """,
        )
        assert _errors(root) == [
            "a.feature:9: duplicate scenario name 'S'; "
            "first used at a.feature:2"
        ]

    def test_duplicate_column(self, tmp_path):
        root = _outline(
            tmp_path,
            """\
            | release | machine_type | release |
            | a       | b            | c       |
            """,
        )
        assert _errors(root) == [
            "a.feature:5: duplicate Examples column 'release'"
        ]

    def test_empty_column_name(self, tmp_path):
        root = _outline(
            tmp_path,
            """\
            | release | machine_type |   |
            | a       | b            | c |
            """,
        )
        assert _errors(root) == [
            "a.feature:5: Examples has an empty column name"
        ]

    def test_empty_target_values(self, tmp_path):
        root = _outline(
            tmp_path,
            """\
            | release | machine_type |
            |         |              |
            """,
        )
        assert _errors(root) == [
            "a.feature:7: row has an empty release and machine_type value"
        ]

    def test_row_width_is_rejected_by_the_parser(self, tmp_path):
        root = _outline(
            tmp_path,
            """\
            | release | machine_type |
            | a       |
            """,
        )
        (error,) = _errors(root)
        assert "invalid Gherkin" in error and "Malformed table" in error


class TestReadFeature:
    def test_reads_one_file(self, tmp_path):
        root = _write(tmp_path, VALID)
        assert read_feature(root, "a.feature").title == "Fix command"

    def test_raises_for_a_bad_file(self, tmp_path):
        root = _write(tmp_path, RULE)
        with pytest.raises(SuiteReadError):
            read_feature(root, "a.feature")


class TestBehaveBehaviourTheReaderRelies:
    def test_row_as_dict_maps_headings_to_cells(self):
        parsed = parse_feature(
            textwrap.dedent(
                """\
                Feature: F
                  Scenario Outline: S
                    Given x
                    Examples:
                      | a | b |
                      | 1 | 2 |
                """
            )
        )
        row = parsed.scenarios[0].examples[0].table.rows[0]
        assert dict(row.as_dict()) == {"a": "1", "b": "2"}

    def test_duplicate_headings_collapse_silently_in_behave(self):
        parsed = parse_feature(
            textwrap.dedent(
                """\
                Feature: F
                  Scenario Outline: S
                    Given x
                    Examples:
                      | a | a |
                      | 1 | 2 |
                """
            )
        )
        row = parsed.scenarios[0].examples[0].table.rows[0]
        assert dict(row.as_dict()) == {"a": "2"}
