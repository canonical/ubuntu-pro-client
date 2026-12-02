"""The coverage declaration: what releases and machine types one parameter
group is meant to cover.

See dev-docs/reference/e2e_coverage_tags.md.
"""

from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import FrozenSet, Optional, Tuple, Union

from features.tools.suite.releases import Line


class Selector(Enum):
    """A group of releases that a rolling declaration follows.

    Each value is written as a tag, such as `releases:lts_supported`.
    """

    LTS_SUPPORTED = "lts_supported"
    LTS_ESM = "lts_esm"
    INTERIM = "interim"
    LATEST_LTS = "latest_lts"

    @property
    def line(self) -> Line:
        return Line.INTERIM if self is Selector.INTERIM else Line.LTS


@dataclass(frozen=True)
class LineBounds:
    """Inclusive release bounds for one line.

    A `lower` bound is parsed from `releases:since:<line>:<release>` and an
    `upper` bound from `releases:until:<line>:<release>`.
    """

    line: Line
    lower: Optional[str] = None
    upper: Optional[str] = None


@dataclass(frozen=True)
class Skip:
    """A release that is left out of a rolling declaration that it would
    otherwise be applicable to.

    If no machine type is given, the exception applies on every machine type.
    The exception applies through its expiry date, if it has one.
    """

    release: str
    machine_type: Optional[str] = None
    expires: Optional[date] = None


@dataclass(frozen=True)
class Fixed:
    """A group's current rows are its complete coverage intent and do not
    track release lifecycles.

    Written as the single tag `releases:fixed`.
    """


@dataclass(frozen=True)
class Rolling:
    """The group follows release lifecycles on the named machine types."""

    selectors: FrozenSet[Selector]
    machine_types: FrozenSet[str]
    bounds: Tuple[LineBounds, ...] = ()  # ordered by line
    skips: FrozenSet[Skip] = frozenset()


CoverageDeclaration = Union[Fixed, Rolling]
