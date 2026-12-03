"""Print one coverage record per parameter group, as JSON.

A record holds what a parameter group actually runs (based on its test cases
and targets) and what its coverage tags say it should cover. If there are
problems parsing the coverage records, this prints diagnostic info on each
problem it encountered.

Usage: python -m features.tools.coverage [REPO_ROOT]
           [--distro-info-csv PATH]
"""

import argparse
import dataclasses
import enum
import json
import os
import sys
from dataclasses import dataclass
from datetime import date
from typing import Any, List, Optional, Tuple

from features.tools.suite.coverage_tags import (
    DecodeResult,
    GroupCoverage,
    decode_coverage,
)
from features.tools.suite.declaration import CoverageDeclaration
from features.tools.suite.model import (
    Case,
    Diagnostic,
    Feature,
    ParameterGroup,
    Scenario,
    SourceRef,
    Suite,
    Target,
)
from features.tools.suite.reader import SuiteReadError, read_suite
from features.tools.suite.releases import (
    DEFAULT_DISTRO_INFO_PATH,
    UbuntuReleases,
    UbuntuReleasesError,
    load_ubuntu_releases,
)
from features.tools.targets import (
    ApplicabilityDataError,
    TargetApplicability,
    UnknownMachineTypeError,
    UnknownReleaseError,
)

TARGETS_PATH = "features/targets.yaml"


@dataclass(frozen=True)
class CoverageRecord:
    """What one parameter group runs today and what its coverage tags say it
    should cover.
    """

    feature_path: str
    feature_title: str
    scenario_name: str
    source: SourceRef  # the parameter group
    cases: Tuple[Case, ...]
    targets: Tuple[Target, ...]  # distinct, by release then machine type
    declaration: CoverageDeclaration


class _InputError(Exception):
    """Raised when ubuntu.csv or targets.yaml cannot be used to check rows.

    `problems` has one message per bad input.
    """

    def __init__(self, problems: List[str]) -> None:
        self.problems = problems


def build_records(
    suite: Suite, decoded: DecodeResult, releases: UbuntuReleases
) -> List[CoverageRecord]:
    """Build one record per decoded parameter group, ordered by source position.

    Every release in the suite must be known to `releases`.
    """
    declarations = {g.source: g for g in decoded.groups}
    records = []
    for feature in suite.features:
        for scenario in feature.scenarios:
            for group in scenario.parameter_groups:
                coverage = declarations.get(group.source)
                if coverage is not None:
                    records.append(
                        _record(feature, scenario, group, coverage, releases)
                    )
    return records


def _record(
    feature: Feature,
    scenario: Scenario,
    group: ParameterGroup,
    coverage: GroupCoverage,
    releases: UbuntuReleases,
) -> CoverageRecord:
    """Build a `CoverageRecord` with a stable order of targets sorted by
    release, then machine_type.
    """

    targets = sorted(
        {case.target for case in group.cases},
        key=lambda t: (releases.order_of(t.release), t.machine_type),
    )
    return CoverageRecord(
        feature_path=feature.path,
        feature_title=feature.title,
        scenario_name=scenario.name,
        source=group.source,
        cases=group.cases,
        targets=tuple(targets),
        declaration=coverage.declaration,
    )


def check_targets(
    suite: Suite, releases: UbuntuReleases, applicability: TargetApplicability
) -> List[Diagnostic]:
    """Report each row whose release or machine type is not in distro-info or
    targets.yaml.

    A release that no machine type offers counts as unknown.
    """
    problems = []
    for feature in suite.features:
        for scenario in feature.scenarios:
            for group in scenario.parameter_groups:
                for case in group.cases:
                    problems += _check_case(case, releases, applicability)
    return problems


def _check_case(
    case: Case, releases: UbuntuReleases, applicability: TargetApplicability
) -> List[Diagnostic]:
    release = case.target.release
    machine_type = case.target.machine_type
    messages = []
    try:
        applicability.is_applicable(release, machine_type)  # False is fine
    except UnknownMachineTypeError:
        messages.append(
            "machine type {!r} is not in {}".format(machine_type, TARGETS_PATH)
        )
    except UnknownReleaseError:
        pass  # reported below, whether or not the machine type is known
    if releases.line_of(release) is None:
        messages.append(
            "release {!r} is not a known Ubuntu release".format(release)
        )
    elif release not in applicability.releases:
        messages.append(
            "release {!r} is not offered by any machine type in {}".format(
                release, TARGETS_PATH
            )
        )
    return [Diagnostic(case.source, m) for m in messages]


def _load_inputs(
    repo_root: str, distro_info_csv: str
) -> Tuple[UbuntuReleases, TargetApplicability]:
    """Load distro-info and targets.yaml.

    Raises _InputError if either is unusable, or if targets.yaml lists a
    release that distro-info does not know.
    """
    problems = []
    releases = None
    applicability = None
    try:
        releases = load_ubuntu_releases(distro_info_csv)
    except UbuntuReleasesError as e:
        problems.append(str(e))
    try:
        applicability = TargetApplicability.from_file(
            os.path.join(repo_root, TARGETS_PATH)
        )
    except ApplicabilityDataError as e:
        problems.append(str(e))
    if releases is None or applicability is None:
        raise _InputError(problems)
    unknown = sorted(
        r for r in applicability.releases if releases.line_of(r) is None
    )
    if unknown:
        source = SourceRef(TARGETS_PATH, 1)
        raise _InputError(
            [
                str(
                    Diagnostic(
                        source,
                        "release {!r} is not a known Ubuntu release".format(r),
                    )
                )
                for r in unknown
            ]
        )
    return releases, applicability


def _sorted_diagnostics(diagnostics: List[Diagnostic]) -> List[str]:
    ordered = sorted(
        diagnostics, key=lambda d: (d.source.path, d.source.line, d.message)
    )
    return [str(d) for d in ordered]


def _json_default(value: Any) -> Any:
    """JSON serializer hook for any non-JSON-native types.

    Sets are represented as sorted lists."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (set, frozenset)):
        return sorted(value, key=_canonical)
    raise TypeError("cannot write {!r} as JSON".format(type(value)))


def _canonical(value: Any) -> str:
    return json.dumps(value, default=_json_default, sort_keys=True)


def records_to_json(records: List[CoverageRecord]) -> str:
    return json.dumps(records, default=_json_default, indent=2, sort_keys=True)


def _fail(problems: List[str]) -> int:
    for problem in problems:
        print(problem)
    print("{} problems found".format(len(problems)), file=sys.stderr)
    return 1


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m features.tools.coverage",
        description="Print one coverage record per parameter group as JSON.",
    )
    parser.add_argument("repo_root", nargs="?", default=".")
    parser.add_argument(
        "--distro-info-csv",
        default=DEFAULT_DISTRO_INFO_PATH,
        help="distro-info ubuntu.csv (default: %(default)s)",
    )
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    try:
        releases, applicability = _load_inputs(
            args.repo_root, args.distro_info_csv
        )
    except _InputError as e:
        return _fail(e.problems)
    try:
        suite = read_suite(args.repo_root)
    except SuiteReadError as e:
        return _fail(_sorted_diagnostics(e.diagnostics))

    decoded = decode_coverage(suite, releases, applicability.machine_types)
    problems = list(decoded.diagnostics) + check_targets(
        suite, releases, applicability
    )
    if problems:
        return _fail(_sorted_diagnostics(problems))

    print(records_to_json(build_records(suite, decoded, releases)))
    return 0
