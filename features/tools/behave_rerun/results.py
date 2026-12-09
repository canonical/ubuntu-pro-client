"""The results file: the outcome of every behave attempt, as JSON.

Example::

    {"attempts": [
        {"exit_code": 1, "failed": ["features/a.feature:4"]},
        {"exit_code": 0, "failed": []}
    ]}

``failed`` lists the scenario locations from behave's rerun file. An attempt
with a non-zero exit code and no failed scenarios crashed before behave could
list them.
"""

import json
import os
from dataclasses import asdict, dataclass
from typing import List


@dataclass(frozen=True)
class Attempt:
    exit_code: int
    failed: List[str]


def write_results(path: str, attempts: List[Attempt]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as stream:
        json.dump({"attempts": [asdict(a) for a in attempts]}, stream)


def read_results(path: str) -> List[Attempt]:
    with open(path) as stream:
        return [Attempt(**a) for a in json.load(stream)["attempts"]]
