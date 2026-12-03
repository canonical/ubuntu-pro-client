"""The Ubuntu releases that coverage tags are checked against."""

import csv
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Sequence


class Line(Enum):
    """A release line: LTS releases or interim releases."""

    LTS = "lts"
    INTERIM = "interim"


@dataclass(frozen=True)
class Release:
    """An Ubuntu release, identified by its series name, such as `noble`."""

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


DEFAULT_DISTRO_INFO_PATH = "/usr/share/distro-info/ubuntu.csv"
_REQUIRED_COLUMNS = ("version", "series")


class UbuntuReleasesError(ValueError):
    """Raised when ubuntu.csv cannot give a list of releases.

    The file is missing, unreadable, lacks a required column, has a row with
    an empty `series` or `version`, or lists no releases.
    """


def load_ubuntu_releases(
    path: str = DEFAULT_DISTRO_INFO_PATH,
) -> UbuntuReleases:
    """Load every release in a distro-info ubuntu.csv, in file order.

    The file is read directly so that tests can supply their own. A release
    is on the LTS line when its `version` contains `LTS`.

    Raises UbuntuReleasesError if the file cannot be used.
    """
    releases = []
    try:
        with open(path, encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            columns = reader.fieldnames or []
            missing = [c for c in _REQUIRED_COLUMNS if c not in columns]
            if missing:
                raise UbuntuReleasesError(
                    "{}: missing column {}".format(
                        path, ", ".join(repr(c) for c in missing)
                    )
                )
            for row in reader:
                series = (row["series"] or "").strip()
                if not series:
                    raise UbuntuReleasesError(
                        "{}: line {}: empty 'series' value".format(
                            path, reader.line_num
                        )
                    )
                version = (row["version"] or "").strip()
                if not version:
                    raise UbuntuReleasesError(
                        "{}: line {}: empty 'version' value".format(
                            path, reader.line_num
                        )
                    )
                is_lts = "LTS" in version
                releases.append(
                    Release(series, Line.LTS if is_lts else Line.INTERIM)
                )
    except (OSError, csv.Error, UnicodeDecodeError) as e:
        raise UbuntuReleasesError("cannot read {}: {}".format(path, e))
    if not releases:
        raise UbuntuReleasesError("{}: no releases found".format(path))
    return UbuntuReleases(tuple(releases))
