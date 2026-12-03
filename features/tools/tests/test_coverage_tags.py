import os
import re
from datetime import date

import pytest

from features.tools.suite.coverage_tags import decode_coverage
from features.tools.suite.declaration import (
    Fixed,
    LineBounds,
    Rolling,
    Selector,
    Skip,
)
from features.tools.suite.model import ScenarioId
from features.tools.suite.reader import read_suite
from features.tools.suite.releases import Line, Release, UbuntuReleases

LTS = Line.LTS
REFERENCE_PAGE = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "..",
    "dev-docs",
    "reference",
    "e2e_coverage_tags.md",
)
RELEASES = UbuntuReleases(
    (
        Release("alpha", LTS),
        Release("bravo", Line.INTERIM),
        Release("charlie", LTS),
        Release("delta", Line.INTERIM),
        Release("echo", LTS),
    )
)
MACHINE_TYPES = frozenset({"vm", "container"})

# The names the reference page uses in its examples.
REFERENCE_RELEASES = UbuntuReleases(
    (
        Release("focal", LTS),
        Release("jammy", LTS),
        Release("noble", LTS),
        Release("plucky", Line.INTERIM),
    )
)
REFERENCE_MACHINE_TYPES = frozenset({"lxd-container", "lxd-vm"})

FEATURE = """\
{feature_tags}
Feature: Example
  {scenario_tags}
  Scenario Outline: Behavior
    Given a `<release>` `<machine_type>` machine

    {tags}
    Examples:
      | release | machine_type |
      | alpha   | vm           |
"""


def _suite(tmp_path, tags="", feature_tags="", scenario_tags=""):
    text = FEATURE.format(
        tags=tags, feature_tags=feature_tags, scenario_tags=scenario_tags
    )
    (tmp_path / "x.feature").write_text(text)
    return read_suite(str(tmp_path), ["x.feature"])


def _decode(
    tmp_path,
    tags="",
    releases=RELEASES,
    machine_types=MACHINE_TYPES,
    **scope_tags,
):
    suite = _suite(tmp_path, tags, **scope_tags)
    return decode_coverage(suite, releases, machine_types)


def _declaration(tmp_path, tags):
    result = _decode(tmp_path, tags)
    assert result.diagnostics == ()
    (group,) = result.groups
    return group.declaration


def _problems(tmp_path, tags, **kwargs):
    result = _decode(tmp_path, tags, **kwargs)
    return [d.message for d in result.diagnostics]


class TestValid:
    def test_fixed(self, tmp_path):
        assert _declaration(tmp_path, "@releases:fixed") == Fixed()

    def test_rolling_with_every_kind_of_tag(self, tmp_path):
        tags = " ".join(
            [
                "@releases:lts_supported",
                "@releases:interim",
                "@machine_types:vm",
                "@machine_types:container",
                "@releases:since:lts:alpha",
                "@releases:until:lts:charlie",
                "@releases:skip:bravo",
                "@releases:skip:charlie+vm:expires:2030-01-31",
            ]
        )
        assert _declaration(tmp_path, tags) == Rolling(
            selectors=frozenset({Selector.LTS_SUPPORTED, Selector.INTERIM}),
            machine_types=frozenset({"vm", "container"}),
            bounds=(LineBounds(LTS, "alpha", "charlie"),),
            skips=frozenset(
                {
                    Skip("bravo"),
                    Skip("charlie", "vm", date(2030, 1, 31)),
                }
            ),
        )

    def test_latest_lts_and_single_bound(self, tmp_path):
        tags = (
            "@releases:latest_lts @machine_types:vm "
            "@releases:since:lts:charlie"
        )
        assert _declaration(tmp_path, tags) == Rolling(
            frozenset({Selector.LATEST_LTS}),
            frozenset({"vm"}),
            (LineBounds(LTS, "charlie", None),),
        )

    def test_equal_bounds_are_allowed(self, tmp_path):
        tags = (
            "@releases:lts_esm @machine_types:vm "
            "@releases:since:lts:alpha @releases:until:lts:alpha"
        )
        assert isinstance(_declaration(tmp_path, tags), Rolling)

    def test_other_tags_are_returned_unchanged(self, tmp_path):
        result = _decode(
            tmp_path, "@uses.config.contract_url @releases:fixed @slow"
        )
        (group,) = result.groups
        assert group.other_tags == ("uses.config.contract_url", "slow")

    def test_consumer_view_by_scenario(self, tmp_path):
        result = _decode(tmp_path, "@releases:fixed")
        found = result.for_scenario(ScenarioId("x.feature", "Behavior"))
        assert [g.declaration for g in found] == [Fixed()]
        assert found[0].source.path == "x.feature"
        assert result.for_scenario(ScenarioId("x.feature", "Other")) == ()

    def test_groups_decode_independently(self, tmp_path):
        text = """\
Feature: Example
  Scenario Outline: Behavior
    Given a `<release>` `<machine_type>` machine

    @releases:fixed
    Examples: good
      | release | machine_type |
      | alpha   | vm           |

    @releases:bogus
    Examples: bad
      | release | machine_type |
      | bravo   | vm           |
"""
        (tmp_path / "x.feature").write_text(text)
        suite = read_suite(str(tmp_path), ["x.feature"])
        result = decode_coverage(suite, RELEASES, MACHINE_TYPES)
        assert len(result.groups) == 1
        assert len(result.diagnostics) == 1
        assert result.diagnostics[0].source.line == 11


class TestRejected:
    @pytest.mark.parametrize(
        "tags,expected",
        [
            ("", "no coverage tags"),
            ("@releases", "invalid coverage tag @releases"),
            ("@releases:", "empty segment"),
            ("@releases.fixed", "invalid coverage tag @releases.fixed"),
            ("@releases:nope", "unknown keyword 'nope'"),
            ("@releases:since:lts", "not a recognized shape"),
            ("@releases:since:weird:alpha", "unknown line 'weird'"),
            ("@releases:skip:alpha:soon:2030-01-01", "expected 'expires'"),
            ("@releases:skip:alpha:expires:2030-02-30", "not a date"),
            ("@releases:skip:alpha:expires:tomorrow", "not a date"),
            ("@releases:skip:alpha:expires:٢٠٣٠-٠١-٠١", "not a date"),
            ("@releases:skip:a+b+c", "invalid machine type name"),
            ("@machine_types:", "invalid machine type name"),
            ("@machine_types:tablet", "unknown machine type 'tablet'"),
            ("@releases:skip:zulu", "unknown release 'zulu'"),
            ("@releases:skip:alpha+tablet", "unknown machine type 'tablet'"),
            ("@releases:since:lts:zulu", "unknown release 'zulu'"),
            (
                "@releases:since:interim:alpha",
                "alpha is not on the interim line",
            ),
        ],
    )
    def test_tag_problems(self, tmp_path, tags, expected):
        problems = _problems(tmp_path, tags)
        assert len(problems) == 1
        assert expected in problems[0]

    @pytest.mark.parametrize(
        "tags,expected",
        [
            ("@releases:fixed @releases:fixed", "repeated"),
            ("@releases:fixed @machine_types:vm", "fixed cannot"),
            ("@releases:fixed @releases:lts_supported", "fixed cannot"),
            ("@machine_types:vm", "needs a release selector"),
            ("@releases:lts_esm", "needs at least one machine type"),
            (
                "@releases:lts_esm @releases:lts_esm @machine_types:vm",
                "repeated",
            ),
            (
                "@releases:lts_esm @machine_types:vm @machine_types:vm",
                "repeated",
            ),
            (
                "@releases:lts_esm @machine_types:vm "
                "@releases:since:lts:alpha @releases:since:lts:charlie",
                "repeated",
            ),
            (
                "@releases:lts_esm @machine_types:vm "
                "@releases:skip:alpha @releases:skip:alpha:expires:2030-01-01",
                "repeated",
            ),
            (
                "@releases:lts_esm @machine_types:vm "
                "@releases:since:interim:bravo",
                "interim line needs a selector for it",
            ),
            (
                "@releases:lts_esm @machine_types:vm "
                "@releases:since:lts:echo @releases:until:lts:alpha",
                "comes after its upper bound",
            ),
            (
                "@releases:lts_esm @machine_types:vm "
                "@releases:since:lts:charlie @releases:skip:alpha",
                "outside the bounds",
            ),
            (
                "@releases:lts_esm @machine_types:vm @releases:skip:bravo",
                "no selector",
            ),
            (
                "@releases:lts_esm @machine_types:vm "
                "@releases:skip:alpha+container",
                "does not declare",
            ),
            (
                "@releases:lts_esm @machine_types:vm "
                "@releases:skip:alpha @releases:skip:alpha+vm",
                "overlaps the exception for all of alpha",
            ),
        ],
    )
    def test_group_problems(self, tmp_path, tags, expected):
        problems = _problems(tmp_path, tags)
        assert len(problems) == 1, problems
        assert expected in problems[0]

    def test_group_problem_points_at_the_examples_block(self, tmp_path):
        result = _decode(tmp_path, "@releases:nope")
        (diagnostic,) = result.diagnostics
        assert diagnostic.source.path == "x.feature"
        assert diagnostic.source.line == 8
        assert "@releases:nope" in diagnostic.message
        assert result.groups == ()

    def test_every_bad_tag_is_reported(self, tmp_path):
        problems = _problems(tmp_path, "@releases:nope @machine_types:tablet")
        assert len(problems) == 2

    @pytest.mark.parametrize("scope", ["feature", "scenario"])
    def test_coverage_tags_outside_examples(self, tmp_path, scope):
        kwargs = {scope + "_tags": "@releases:fixed"}
        result = _decode(tmp_path, "@releases:fixed", **kwargs)
        (diagnostic,) = result.diagnostics
        assert "only valid on an Examples block" in diagnostic.message
        assert scope in diagnostic.message
        assert len(result.groups) == 1

    def test_unrelated_tags_outside_examples_are_fine(self, tmp_path):
        suite = _suite(
            tmp_path,
            "@releases:fixed",
            feature_tags="@uses.config.x",
            scenario_tags="@slow",
        )
        result = decode_coverage(suite, RELEASES, MACHINE_TYPES)
        assert result.diagnostics == ()
        (feature,) = suite.features
        assert feature.tags == ("uses.config.x",)
        assert feature.scenarios[0].tags == ("slow",)


def _reference_tags():
    with open(REFERENCE_PAGE) as f:
        text = f.read()
    valid = re.search(
        r"<!-- valid-tags -->(.*?)<!-- /valid-tags -->", text, re.S
    )
    assert valid, "reference page has no valid-tags block"
    return re.findall(r"^@\S+.*$", valid.group(1), re.M)


class TestReferencePage:
    @pytest.mark.parametrize("line", _reference_tags())
    def test_valid_examples_decode(self, tmp_path, line):
        result = _decode(
            tmp_path,
            line,
            releases=REFERENCE_RELEASES,
            machine_types=REFERENCE_MACHINE_TYPES,
        )
        assert result.diagnostics == ()
        assert len(result.groups) == 1
