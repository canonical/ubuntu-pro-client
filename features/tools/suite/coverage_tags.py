"""Parse coverage tags on parameter groups into coverage declarations.

The tag language is defined in dev-docs/reference/e2e_coverage_tags.md.
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Dict, FrozenSet, List, Optional, Set, Tuple

from features.tools.suite.declaration import (
    CoverageDeclaration,
    Fixed,
    LineBounds,
    Rolling,
    Selector,
    Skip,
)
from features.tools.suite.model import (
    Diagnostic,
    ParameterGroup,
    Scenario,
    ScenarioId,
    SourceRef,
    Suite,
)
from features.tools.suite.releases import Line, UbuntuReleases

NAMESPACES = ("releases", "machine_types")
_DATE_RE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")


class _BlockTags:
    """The parsed tags of one group, sorted by kind."""

    def __init__(self) -> None:
        self.fixed = False
        self.selectors: Set[Selector] = set()
        self.machine_types: Set[str] = set()
        self.bounds: List[_BoundTag] = []
        self.skips: List[Skip] = []


class _ParsedTag:
    """One parsed tag. Each kind knows how to check and file itself."""

    def key(self) -> tuple:
        """Two tags with the same key repeat each other."""
        return (self,)

    def name_problems(
        self, releases: UbuntuReleases, machine_types: FrozenSet[str]
    ) -> List[str]:
        return []

    def add_to(self, block: _BlockTags) -> None:
        raise NotImplementedError


@dataclass(frozen=True)
class _FixedTag(_ParsedTag):
    """`releases:fixed`: the group's current targets are its whole coverage
    intent.
    """

    def add_to(self, block: _BlockTags) -> None:
        block.fixed = True


@dataclass(frozen=True)
class _SelectorTag(_ParsedTag):
    """A release selector such as `releases:lts_supported` or
    `releases:interim`, representing which releases a rolling declaration
    follows.
    """

    selector: Selector

    def add_to(self, block: _BlockTags) -> None:
        block.selectors.add(self.selector)


@dataclass(frozen=True)
class _MachineTypeTag(_ParsedTag):
    """`machine_types:<name>`, such as `machine_types:lxd-vm`."""

    name: str

    def name_problems(
        self, releases: UbuntuReleases, machine_types: FrozenSet[str]
    ) -> List[str]:
        return _unknown_machine_type(self.name, machine_types)

    def add_to(self, block: _BlockTags) -> None:
        block.machine_types.add(self.name)


@dataclass(frozen=True)
class _BoundTag(_ParsedTag):
    """An inclusive limit on one line, e.g., `releases:since:lts:jammy` for a
    lower bound and/or `releases:until:lts:noble` for upper bound.
    """

    kind: str  # "since" (lower) or "until" (upper)
    line: Line
    release: str

    def key(self) -> tuple:
        return (_BoundTag, self.kind, self.line)

    def name_problems(
        self, releases: UbuntuReleases, machine_types: FrozenSet[str]
    ) -> List[str]:
        line = releases.line_of(self.release)
        if line is None:
            return ["unknown release {!r}".format(self.release)]
        if line is not self.line:
            return [
                "{} is not on the {} line".format(
                    self.release, self.line.value
                )
            ]
        return []

    def add_to(self, block: _BlockTags) -> None:
        block.bounds.append(self)


@dataclass(frozen=True)
class _SkipTag(_ParsedTag):
    """A release left out of a rolling declaration.

    E.g., `releases:skip:focal` to skip every machine type, or
    `releases:skip:jammy+lxd-vm` to skip one.

    An expiry on a skip is added as
    `releases:skip:jammy+lxd-vm:expires:2030-01-31`.
    """

    skip: Skip

    def key(self) -> tuple:
        return (_SkipTag, self.skip.release, self.skip.machine_type)

    def name_problems(
        self, releases: UbuntuReleases, machine_types: FrozenSet[str]
    ) -> List[str]:
        problems = []
        if releases.line_of(self.skip.release) is None:
            problems.append("unknown release {!r}".format(self.skip.release))
        if self.skip.machine_type is not None:
            problems += _unknown_machine_type(
                self.skip.machine_type, machine_types
            )
        return problems

    def add_to(self, block: _BlockTags) -> None:
        block.skips.append(self.skip)


def _unknown_machine_type(
    name: str, machine_types: FrozenSet[str]
) -> List[str]:
    if name in machine_types:
        return []
    return ["unknown machine type {!r}".format(name)]


@dataclass(frozen=True)
class GroupCoverage:
    """One parameter group's declaration.

    `other_tags` are the non-coverage tags on the scenario.
    """

    scenario: ScenarioId
    source: SourceRef  # the parameter group
    declaration: CoverageDeclaration
    other_tags: Tuple[str, ...]  # as authored


@dataclass(frozen=True)
class DecodeResult:
    """The coverage groups that were decoded and every problem found while
    decoding."""

    groups: Tuple[GroupCoverage, ...]
    diagnostics: Tuple[Diagnostic, ...]

    def for_scenario(self, scenario: ScenarioId) -> Tuple[GroupCoverage, ...]:
        return tuple(g for g in self.groups if g.scenario == scenario)


class _BadTag(Exception):
    """A tag that does not match the grammar."""


def decode_coverage(
    suite: Suite, releases: UbuntuReleases, machine_types: FrozenSet[str]
) -> DecodeResult:
    """Decode the declaration of every parameter group in the suite.

    releases and machine_types are what tag names are checked against.
    """
    groups = []  # type: List[GroupCoverage]
    diagnostics = []  # type: List[Diagnostic]
    for feature in suite.features:
        diagnostics += _misplaced(feature.source, "feature", feature.tags)
        for scenario in feature.scenarios:
            diagnostics += _misplaced(
                scenario.source, "scenario", scenario.tags
            )
            for group in scenario.parameter_groups:
                decoded, problems = _decode_group(
                    scenario, group, releases, machine_types
                )
                diagnostics += problems
                if decoded is not None:
                    groups.append(decoded)
    return DecodeResult(tuple(groups), tuple(diagnostics))


def _is_coverage_tag(tag: str) -> bool:
    return re.split(r"[:.]", tag, maxsplit=1)[0] in NAMESPACES


def _misplaced(
    source: SourceRef, scope: str, tags: Tuple[str, ...]
) -> List[Diagnostic]:
    return [
        Diagnostic(
            source,
            "coverage tag @{} is only valid on an Examples block, not on a "
            "{}".format(tag, scope),
        )
        for tag in tags
        if _is_coverage_tag(tag)
    ]


def _decode_group(
    scenario: Scenario,
    group: ParameterGroup,
    releases: UbuntuReleases,
    machine_types: FrozenSet[str],
) -> Tuple[Optional[GroupCoverage], List[Diagnostic]]:
    coverage_tags = [t for t in group.tags if _is_coverage_tag(t)]
    other_tags = tuple(t for t in group.tags if not _is_coverage_tag(t))
    if not coverage_tags:
        return None, [Diagnostic(group.source, "no coverage tags")]

    parsed_tags = []  # type: List[Tuple[str, _ParsedTag]]
    messages = []  # type: List[str]
    for tag in coverage_tags:
        try:
            parsed = _parse(tag)
        except _BadTag as e:
            messages.append("invalid coverage tag @{}: {}".format(tag, e))
            continue
        problems = parsed.name_problems(releases, machine_types)
        messages += ["@{}: {}".format(tag, p) for p in problems]
        if not problems:
            parsed_tags.append((tag, parsed))

    declaration = None
    if not messages:
        declaration, messages = _combine(parsed_tags, releases)
    if declaration is None:
        return None, [Diagnostic(group.source, m) for m in messages]
    return (
        GroupCoverage(scenario.id, group.source, declaration, other_tags),
        [],
    )


def _parse(tag: str) -> _ParsedTag:
    namespace, colon, rest = tag.partition(":")
    if not colon or namespace not in NAMESPACES:
        raise _BadTag("segments are separated by ':', as in releases:fixed")
    if namespace == "machine_types":
        return _MachineTypeTag(_name(rest, "machine type"))
    return _parse_release_tag(rest.split(":"))


def _parse_release_tag(segments: List[str]) -> _ParsedTag:
    if "" in segments:
        raise _BadTag("empty segment")
    head = segments[0]
    if len(segments) == 1:
        if head == "fixed":
            return _FixedTag()
        try:
            return _SelectorTag(Selector(head))
        except ValueError:
            raise _BadTag("unknown keyword {!r}".format(head))
    if head in ("since", "until") and len(segments) == 3:
        return _BoundTag(
            head, _line(segments[1]), _name(segments[2], "release")
        )
    if head == "skip" and len(segments) in (2, 4):
        return _SkipTag(_parse_skip(segments))
    raise _BadTag("not a recognized shape")


def _parse_skip(segments: List[str]) -> Skip:
    release, plus, machine_type = segments[1].partition("+")
    expires = None
    if len(segments) == 4:
        if segments[2] != "expires":
            raise _BadTag("expected 'expires' before the date")
        expires = _date(segments[3])
    return Skip(
        _name(release, "release"),
        _name(machine_type, "machine type") if plus else None,
        expires,
    )


def _name(value: str, what: str) -> str:
    if not value or any(c in value for c in "+: \t"):
        raise _BadTag("invalid {} name {!r}".format(what, value))
    return value


def _line(value: str) -> Line:
    try:
        return Line(value)
    except ValueError:
        raise _BadTag("unknown line {!r}".format(value))


def _date(value: str) -> date:
    match = _DATE_RE.fullmatch(value)
    try:
        if match is None:
            raise ValueError(value)
        return date(*(int(g) for g in match.groups()))
    except ValueError:
        raise _BadTag("{!r} is not a date in YYYY-MM-DD form".format(value))


def _combine(
    tags: List[Tuple[str, _ParsedTag]], releases: UbuntuReleases
) -> Tuple[Optional[CoverageDeclaration], List[str]]:
    """Check the tags of one group together and build its declaration."""
    problems = _repeated(tags)
    if problems:
        return None, problems

    block = _BlockTags()
    for _, parsed in tags:
        parsed.add_to(block)
    if block.fixed:
        if len(tags) > 1:
            return None, ["fixed cannot be combined with other coverage tags"]
        return Fixed(), []

    selectors = frozenset(block.selectors)
    machine_types = frozenset(block.machine_types)
    bounds = block.bounds
    skips = block.skips
    if not selectors:
        problems.append("rolling coverage needs a release selector")
    if not machine_types:
        problems.append("rolling coverage needs at least one machine type")
    if problems:
        return None, problems

    selected_lines = {s.line for s in selectors}
    limits = _limits(bounds, selected_lines, releases, problems)
    _check_skips(
        skips, selected_lines, machine_types, limits, releases, problems
    )
    if problems:
        return None, problems
    line_bounds = tuple(
        LineBounds(line, *limits[line]) for line in Line if line in limits
    )
    return Rolling(selectors, machine_types, line_bounds, frozenset(skips)), []


def _repeated(tags: List[Tuple[str, _ParsedTag]]) -> List[str]:
    """Report every tag that appears more than once.

    Two bounds of one kind on one line, or two exceptions for one release and
    machine type, repeat the same tag even when their values differ.
    """
    by_key = defaultdict(list)  # type: Dict[tuple, List[str]]
    for tag, parsed in tags:
        by_key[parsed.key()].append(tag)
    return [
        "repeated coverage tag: {}".format(
            ", ".join("@" + t for t in authored)
        )
        for authored in by_key.values()
        if len(authored) > 1
    ]


def _limits(
    bounds: List[_BoundTag],
    selected_lines: set,
    releases: UbuntuReleases,
    problems: List[str],
) -> Dict[Line, Tuple[Optional[str], Optional[str]]]:
    lower = {b.line: b.release for b in bounds if b.kind == "since"}
    upper = {b.line: b.release for b in bounds if b.kind == "until"}
    limits = {}
    for line in sorted(set(lower) | set(upper), key=list(Line).index):
        if line not in selected_lines:
            problems.append(
                "a bound for the {} line needs a selector for it".format(
                    line.value
                )
            )
            continue
        low, high = lower.get(line), upper.get(line)
        if low and high and releases.order_of(low) > releases.order_of(high):
            problems.append(
                "the {} lower bound {} comes after its upper bound {}".format(
                    line.value, low, high
                )
            )
        limits[line] = (low, high)
    return limits


def _check_skips(
    skips: List[Skip],
    selected_lines: set,
    machine_types: frozenset,
    limits: Dict[Line, Tuple[Optional[str], Optional[str]]],
    releases: UbuntuReleases,
    problems: List[str],
) -> None:
    whole = {s.release for s in skips if s.machine_type is None}
    for skip in skips:
        name = skip.release + (
            "+" + skip.machine_type if skip.machine_type else ""
        )
        line = releases.line_of(skip.release)
        assert line is not None  # names were checked before combining
        if line not in selected_lines:
            problems.append(
                "exception {} is for a line with no selector".format(name)
            )
            continue
        low, high = limits.get(line, (None, None))
        order = releases.order_of(skip.release)
        if (low and order < releases.order_of(low)) or (
            high and order > releases.order_of(high)
        ):
            problems.append(
                "exception {} is outside the bounds of its line".format(name)
            )
        if skip.machine_type and skip.machine_type not in machine_types:
            problems.append(
                "exception {} names a machine type the group does not "
                "declare".format(name)
            )
        if skip.machine_type and skip.release in whole:
            problems.append(
                "exception {} overlaps the exception for all of {}".format(
                    name, skip.release
                )
            )
