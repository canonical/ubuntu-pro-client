"""Read Behave feature files into the suite model.

This module adapts the Behave model into the framework-agnostic model described
in dev-docs/reference/e2e_test_suite.md and implemented in `model.py`.
"""

import os
from functools import partial
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from behave.model import Examples
from behave.model import Feature as BehaveFeature
from behave.model import ScenarioOutline
from behave.parser import ParserError, parse_file

from features.tools.suite import checks
from features.tools.suite.model import (
    MODEL_VERSION,
    Case,
    Diagnostic,
    Feature,
    Parameter,
    ParameterGroup,
    Scenario,
    SourceRef,
    Suite,
    Target,
)

FRAMEWORK = "behave"
DEFAULT_FEATURES_DIR = "features"
DEFAULT_EXTENSION = ".feature"


class SuiteReadError(Exception):
    """The source cannot be represented as a suite."""

    def __init__(self, diagnostics: Iterable[Diagnostic]) -> None:
        self.diagnostics = list(diagnostics)
        super().__init__("\n".join(str(d) for d in self.diagnostics))


def discover_feature_paths(
    repo_root: str,
    features_dir: str = DEFAULT_FEATURES_DIR,
    extension: str = DEFAULT_EXTENSION,
) -> List[str]:
    """Repository-relative paths of every feature file, sorted.

    Files are found under features_dir (relative to repo_root) by extension.
    """
    found = []
    for directory, _, names in os.walk(os.path.join(repo_root, features_dir)):
        for name in names:
            if name.endswith(extension):
                full = os.path.join(directory, name)
                relative = os.path.relpath(full, repo_root)
                found.append(relative.replace(os.sep, "/"))
    return sorted(found)


def read_suite(
    repo_root: str,
    feature_paths: Optional[Iterable[str]] = None,
    features_dir: str = DEFAULT_FEATURES_DIR,
    extension: str = DEFAULT_EXTENSION,
) -> Suite:
    """Read feature files, relative to repo_root, into a suite.

    By default every file with the extension under features_dir is read.
    features_dir and extension only apply when feature_paths is not given.

    :raises SuiteReadError: if any file cannot be represented.
    """
    if feature_paths is None:
        paths = discover_feature_paths(repo_root, features_dir, extension)
    else:
        paths = sorted(set(feature_paths))

    features = []
    diagnostics = []
    for path in paths:
        feature, problems = _read_feature(repo_root, path)
        diagnostics.extend(problems)
        if feature is not None:
            features.append(feature)
    if diagnostics:
        raise SuiteReadError(diagnostics)
    return Suite(FRAMEWORK, MODEL_VERSION, tuple(features))


def read_feature(repo_root: str, feature_path: str) -> Feature:
    """Read one feature file, relative to repo_root.

    :raises SuiteReadError: if the file cannot be represented.
    """
    feature, problems = _read_feature(repo_root, feature_path)
    if feature is None:
        raise SuiteReadError(problems)
    return feature


def _first_problems(
    *checks_to_run: Callable[[], List[Diagnostic]]
) -> List[Diagnostic]:
    """Run the checks in order and return the first non-empty result.

    Later checks assume earlier ones passed, so they are not run after a
    failure.
    """
    for run in checks_to_run:
        problems = run()
        if problems:
            return problems
    return []


def _parse(
    repo_root: str, path: str
) -> Tuple[Optional[BehaveFeature], List[Diagnostic]]:
    try:
        parsed = parse_file(os.path.join(repo_root, path))
    except ParserError as e:
        line = getattr(e, "line", None) or 1
        # str(e) prefixes the absolute path; args[0] is the bare reason.
        reason = str(e.args[0]).strip()
        message = "invalid Gherkin: {}".format(reason)
        return None, [Diagnostic(SourceRef(path, line), message)]
    except (OSError, UnicodeDecodeError) as e:
        return None, [Diagnostic(SourceRef(path, 1), "cannot read: %s" % e)]
    if parsed is None:
        return None, [Diagnostic(SourceRef(path, 1), "no feature found")]
    return parsed, []


def _read_feature(
    repo_root: str, path: str
) -> Tuple[Optional[Feature], List[Diagnostic]]:
    parsed, problems = _parse(repo_root, path)
    if parsed is None:
        return None, problems

    scenarios = []
    feature_tags = tuple(str(t) for t in parsed.tags)
    seen_names = {}  # type: Dict[str, SourceRef]
    for item in parsed.run_items:
        item_problems = _first_problems(
            partial(checks.not_an_outline, path, item),
            partial(checks.duplicate_scenario_name, path, item, seen_names),
            partial(checks.outline_has_examples, path, item),
        )
        if item_problems:
            problems.extend(item_problems)
            continue
        scenario, item_problems = _read_scenario(path, item, feature_tags)
        problems.extend(item_problems)
        if scenario is not None:
            scenarios.append(scenario)
    if problems:
        return None, problems
    feature = Feature(
        path=path,
        title=parsed.name or "",
        source=SourceRef(path, parsed.line),
        tags=feature_tags,
        scenarios=tuple(scenarios),
    )
    return feature, []


def _read_scenario(
    path: str, outline: ScenarioOutline, feature_tags: Tuple[str, ...]
) -> Tuple[Optional[Scenario], List[Diagnostic]]:
    scenario_tags = tuple(str(t) for t in outline.tags)
    problems = []
    groups = []
    seen = {}  # type: Dict[frozenset, SourceRef]
    for examples in outline.examples:
        group_problems = _first_problems(
            partial(checks.examples_has_rows, path, examples),
            partial(checks.examples_columns_are_named_once, path, examples),
            partial(checks.examples_has_target_columns, path, examples),
        )
        if group_problems:
            problems.extend(group_problems)
            continue
        group_tags = tuple(str(t) for t in examples.tags)
        group, group_problems = _read_group(
            path,
            outline.name,
            examples,
            _unique(feature_tags + scenario_tags + group_tags),
            seen,
        )
        problems.extend(group_problems)
        if group is not None:
            groups.append(group)
    if problems:
        return None, problems
    scenario = Scenario(
        feature_path=path,
        name=outline.name,
        source=SourceRef(path, outline.line),
        tags=scenario_tags,
        parameter_groups=tuple(groups),
    )
    return scenario, []


def _read_group(
    path: str,
    scenario_name: str,
    examples: Examples,
    effective_tags: Tuple[str, ...],
    seen: Dict[frozenset, SourceRef],
) -> Tuple[Optional[ParameterGroup], List[Diagnostic]]:
    columns = tuple(examples.table.headings)
    problems = []
    cases = []
    for row in examples.table.rows:
        row_problems = checks.row_has_target_values(path, row)
        if row_problems:
            problems.extend(row_problems)
            continue
        values = row.as_dict()
        parameters = [Parameter(c, values[c]) for c in columns]
        row_problems = checks.duplicate_case(
            path, scenario_name, row, parameters, seen
        )
        if row_problems:
            problems.extend(row_problems)
            continue
        cases.append(
            Case(
                source=SourceRef(path, row.line),
                parameters=tuple(parameters),
                target=Target(values["release"], values["machine_type"]),
                effective_tags=effective_tags,
            )
        )
    if problems:
        return None, problems
    group = ParameterGroup(
        source=SourceRef(path, examples.line),
        name=examples.name or "",
        columns=columns,
        tags=tuple(str(t) for t in examples.tags),
        cases=tuple(cases),
    )
    return group, []


def _unique(tags: Tuple[str, ...]) -> Tuple[str, ...]:
    return tuple(dict.fromkeys(tags))
