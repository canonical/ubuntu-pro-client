# Coverage tags

Each `Examples` block in an end-to-end feature file says which cases it is
meant to cover using tags on the block. This page defines those tags.

Terms such as feature, scenario, parameter group and case are defined in
[the test suite reference](e2e_test_suite.md).

## Two kinds of coverage declaration

Every `Examples` block carries exactly one type of coverage declaration.

- **Fixed**: the block's current targets are its complete intent. Nothing is
  added when a release is published.
- **Rolling**: the targets follow release lifecycle groups, such as every
  supported LTS release. Its intent changes as releases move between groups.

A fixed declaration is used to state that the targets that are currently tested
are the only targets that should ever be tested on that scenario. The test
scenario has no relationship to a new Ubuntu release coming out, an old
Ubuntu releases reaching ESM, etc.

A rolling declaration is used to state that the targets may change over time,
as new Ubuntu releases come out and as old ones age. It specifies which
Ubuntu releases should be relevant to the test scenario.

## Tags

The following table enumerates all allowed coverage tags:

| Tag | Meaning |
| --- | --- |
| `@releases:fixed` | A fixed declaration |
| `@releases:lts_supported` | Follow LTS releases in standard support |
| `@releases:lts_esm` | Follow LTS releases in ESM only |
| `@releases:interim` | Follow interim releases |
| `@releases:latest_lts` | Follow the newest LTS release |
| `@machine_types:<name>` | Test on this machine type (repeat for more) |
| `@releases:since:<line>:<release>` | Lower bound, inclusive |
| `@releases:until:<line>:<release>` | Upper bound, inclusive |
| `@releases:skip:<release>` | Leave out a release on every machine type |
| `@releases:skip:<release>+<machine_type>` | Leave out one machine type |
| `...:expires:<YYYY-MM-DD>` | Add to a skip: it applies through that date |

`<line>` is `lts` or `interim`. A bound's release must be on that line, and a
bound needs a selector for its line. Names contain no spaces, `:` or `+`.

## Each `Examples` block has an enforced structure

A block has exactly one declaration, written as one set of coverage tags:

- **Fixed:** `@releases:fixed` with no other coverage tags.
- **Rolling:** at least one release selector and at least one machine type.
  Bounds and skips are optional, and must agree with the selectors: a bound or
  skip is for a line that has a selector, and a skip sits inside its line's
  bounds.

### Where the tags go in Behave

In Behave, the tags go on the line above the `Examples` block, which is the
parameter group they describe:

```gherkin
Scenario Outline: Call Livepatched CVEs endpoint
  Given a `<release>` `<machine_type>` machine

  @releases:lts_supported
  @machine_types:lxd-vm
  Examples: ubuntu release
    | release  | machine_type |
    | jammy    | lxd-vm       |
    | noble    | lxd-vm       |
    | resolute | lxd-vm       |

```

Coverage tags on a feature or scenario are not valid coverage declarations.

### Running the validation

The decoder is a library function, `decode_coverage` in
`features/tools/suite/coverage_tags.py`. There is no command-line entry point
yet. It takes a suite read with `read_suite`, the known Ubuntu releases and the
known machine types, and returns the decoded declarations and any diagnostics:

```python
from features.tools.suite.coverage_tags import decode_coverage
from features.tools.suite.reader import read_suite

result = decode_coverage(read_suite("."), releases, machine_types)
for diagnostic in result.diagnostics:
    print(diagnostic.source, diagnostic.message)
```

The unit tests exercise it with representative tag sets:

```
tox -e tools-test
```

### Valid examples

<!-- valid-tags -->
```
@releases:fixed
@releases:lts_supported @machine_types:lxd-vm
@releases:lts_supported @releases:interim @machine_types:lxd-container
@releases:latest_lts @machine_types:lxd-vm @machine_types:lxd-container
@releases:lts_supported @machine_types:lxd-vm @releases:since:lts:jammy
@releases:lts_supported @machine_types:lxd-vm @releases:until:lts:noble
@releases:lts_supported @machine_types:lxd-vm @releases:skip:focal
@releases:lts_supported @machine_types:lxd-vm @releases:skip:jammy+lxd-vm:expires:2030-01-31
```
<!-- /valid-tags -->

### Invalid examples

| Tags | Problem |
| --- | --- |
| `@releases:fixed @machine_types:lxd-vm` | Fixed cannot be combined |
| `@releases:lts_supported` | No machine type |
| `@machine_types:lxd-vm` | No release selector |
| `@releases:lts_supported @releases:lts_supported` | Repeated tag |
| `@releases:since:interim:jammy` | `jammy` is not on the interim line |
| `@releases:skip:jammy:expires:soon` | Not a date |
| `@releases.fixed` | Segments are separated by `:` |
| `@releases:fixed` on a scenario | Coverage tags are only valid on `Examples` |
