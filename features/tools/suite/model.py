"""The framework-independent model of the end-to-end test suite.

The vocabulary follows dev-docs/reference/e2e_test_suite.md. In many places
this model mirrors the Gherkin used by behave, but it is intentionally
decoupled from it. No behave models should be used here.
"""

from dataclasses import dataclass
from typing import FrozenSet, Tuple

MODEL_VERSION = 1


@dataclass(frozen=True)
class SourceRef:
    """A repository-relative path and a line."""

    path: str
    line: int

    def __str__(self) -> str:
        return "{}:{}".format(self.path, self.line)


@dataclass(frozen=True)
class Diagnostic:
    """One problem found in the source, and where."""

    source: SourceRef
    message: str

    def __str__(self) -> str:
        return "{}: {}".format(self.source, self.message)


@dataclass(frozen=True)
class Parameter:
    name: str
    value: str


@dataclass(frozen=True)
class Target:
    release: str
    machine_type: str


@dataclass(frozen=True)
class ScenarioId:
    feature_path: str
    name: str


@dataclass(frozen=True)
class CaseId:
    """A scenario and its complete, unordered name/value parameters."""

    scenario: ScenarioId
    parameters: FrozenSet[Parameter]


@dataclass(frozen=True)
class Case:
    source: SourceRef  # the row; a locator, not part of the identity
    parameters: Tuple[Parameter, ...]  # complete, in column order
    target: Target
    effective_tags: Tuple[str, ...]  # feature, scenario, then group tags


@dataclass(frozen=True)
class ParameterGroup:
    source: SourceRef
    name: str  # display text only; may be empty
    columns: Tuple[str, ...]
    tags: Tuple[str, ...]
    cases: Tuple[Case, ...]


@dataclass(frozen=True)
class Scenario:
    feature_path: str
    name: str
    source: SourceRef
    tags: Tuple[str, ...]
    parameter_groups: Tuple[ParameterGroup, ...]

    @property
    def id(self) -> ScenarioId:
        return ScenarioId(self.feature_path, self.name)

    def case_id(self, case: Case) -> CaseId:
        return CaseId(self.id, frozenset(case.parameters))


@dataclass(frozen=True)
class Feature:
    path: str
    title: str
    source: SourceRef
    tags: Tuple[str, ...]
    scenarios: Tuple[Scenario, ...]


@dataclass(frozen=True)
class Suite:
    framework: str
    version: int
    features: Tuple[Feature, ...]  # ordered by path
