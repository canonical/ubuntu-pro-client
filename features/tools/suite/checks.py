"""Rules a parsed Behave object must satisfy to be part of the suite.

Each check takes Behave objects and returns diagnostics.
"""

from typing import Dict, List, Union

from behave.model import Examples, Row, Rule, Scenario, ScenarioOutline

from features.tools.suite.model import Diagnostic, Parameter, SourceRef

TARGET_COLUMNS = ("release", "machine_type")


def not_an_outline(
    path: str, item: Union[Scenario, ScenarioOutline, Rule]
) -> List[Diagnostic]:
    if item.type == "scenario_outline":
        return []
    kind = "Rule" if item.type == "rule" else "plain Scenario"
    return [
        Diagnostic(
            SourceRef(path, item.line),
            "{} {!r} is not supported; use a Scenario Outline".format(
                kind, item.name
            ),
        )
    ]


def outline_has_examples(
    path: str, outline: ScenarioOutline
) -> List[Diagnostic]:
    if outline.examples:
        return []
    return [
        Diagnostic(
            SourceRef(path, outline.line),
            "Scenario Outline {!r} has no Examples".format(outline.name),
        )
    ]


def duplicate_scenario_name(
    path: str, outline: ScenarioOutline, seen: Dict[str, SourceRef]
) -> List[Diagnostic]:
    source = SourceRef(path, outline.line)
    if outline.name in seen:
        return [
            Diagnostic(
                source,
                "duplicate scenario name {!r}; first used at {}".format(
                    outline.name, seen[outline.name]
                ),
            )
        ]
    seen[outline.name] = source
    return []


def examples_has_rows(path: str, examples: Examples) -> List[Diagnostic]:
    if examples.table is not None and examples.table.rows:
        return []
    return [Diagnostic(SourceRef(path, examples.line), "Examples has no rows")]


def examples_columns_are_named_once(
    path: str, examples: Examples
) -> List[Diagnostic]:
    source = SourceRef(path, examples.line)
    headings = list(examples.table.headings)
    problems = []
    if any(not heading.strip() for heading in headings):
        problems.append(
            Diagnostic(source, "Examples has an empty column name")
        )
    for heading in dict.fromkeys(headings):
        if heading.strip() and headings.count(heading) > 1:
            problems.append(
                Diagnostic(
                    source, "duplicate Examples column {!r}".format(heading)
                )
            )
    return problems


def examples_has_target_columns(
    path: str, examples: Examples
) -> List[Diagnostic]:
    return [
        Diagnostic(
            SourceRef(path, examples.line),
            "Examples is missing the required {!r} column".format(column),
        )
        for column in TARGET_COLUMNS
        if column not in examples.table.headings
    ]


def row_has_target_values(path: str, row: Row) -> List[Diagnostic]:
    values = row.as_dict()
    empty = [c for c in TARGET_COLUMNS if not values[c].strip()]
    if not empty:
        return []
    return [
        Diagnostic(
            SourceRef(path, row.line),
            "row has an empty {} value".format(" and ".join(empty)),
        )
    ]


def duplicate_case(
    path: str,
    scenario_name: str,
    row: Row,
    parameters: List[Parameter],
    seen: Dict[frozenset, SourceRef],
) -> List[Diagnostic]:
    """Reject a complete parameter binding used twice in one scenario."""
    binding = frozenset(parameters)
    source = SourceRef(path, row.line)
    if binding in seen:
        return [
            Diagnostic(
                source,
                "duplicate case in scenario {!r}: same parameters as the "
                "row at {}".format(scenario_name, seen[binding]),
            )
        ]
    seen[binding] = source
    return []
