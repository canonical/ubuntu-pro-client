"""The Ubuntu releases that coverage tags are checked against.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Sequence


class Line(Enum):
    """A release line: LTS releases or interim releases."""

    LTS = "lts"
    INTERIM = "interim"


@dataclass(frozen=True)
class Release:
    name: str
    line: Line


@dataclass(frozen=True)
class UbuntuReleases:
    """Ubuntu releases in release order, oldest first."""

    releases: Sequence[Release]

    def line_of(self, name: str) -> Optional[Line]:
        for release in self.releases:
            if release.name == name:
                return release.line
        return None

    def order_of(self, name: str) -> int:
        """Position among the releases, oldest first. Raises if unknown."""
        for index, release in enumerate(self.releases):
            if release.name == name:
                return index
        raise KeyError(name)
