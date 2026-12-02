# End-to-end test suite reference

The end-to-end tests under `features/` describe Ubuntu Pro Client behavior on
different Ubuntu releases and machine types. This document gives names to the
parts of those tests so that the test runner, coverage checks, and other tools
describe the same thing.

This document describes the vocabulary of our tests. Behave is how the tests
are written today, but the basic model does not depend on Behave.

## A simple test

Consider this shortened test:

```gherkin
Feature: Ua fix command behaviour

  Scenario Outline: Useful SSL failure message
    Given a `<release>` `<machine_type>` machine
    When I run `pro fix`
    Then I see a useful error

    Examples: ubuntu release
      | release | machine_type  |
      | focal   | lxd-container |
      | noble   | lxd-container |
```

This file contains:

* one **feature**, which groups related behaviors;
* one **scenario**, which names the behavior being tested;
* one **parameter group**, the `Examples` block;
* two **cases**, one for each row;
* two **targets**, `focal` on `lxd-container` and `noble` on
  `lxd-container`.

Running one case creates a **job**. When that job finishes, it produces a
**result**.

## The parts of the suite

### Feature

A feature is a file that groups related scenarios. Its identity is its path
relative to the repository, for example `features/fix.feature`.

### Scenario

A scenario is one named behavior that a maintainer recognizes, selects, and
reports on, for example `Fix command on an unattached machine`.

Scenario names must be unique within a feature file. When similar behavior
needs different setup or assertions, each scenario must have a name
that explains the difference.

### Parameter group

A parameter group is a set of cases in one scenario that are declared
together, so they share the same tags. In Behave, it is an `Examples` block.

For example, the following is a parameter group:

```
    Examples: ubuntu release
      | release | machine_type  |
      | focal   | lxd-container |
      | noble   | lxd-container |
```

A scenario can have more than one parameter group.

Every parameter group contains at least one row. Each row has explicit
`release` and `machine_type` values.

### Case

A case is one specific test scenario plus all of its parameter values. In a
Scenario Outline, one `Examples` row produces one case.

The case is the smallest test that a tool can select or report independently.
Its parameters include all columns in the row, not only `release` and
`machine_type`.

Two cases can use the same target. For example, two rows might both run on
`noble` and `lxd-vm` but test different package versions. Those rows are
different cases.

A case is identified by its scenario and its complete set of parameters.
Its source line is a convenient way to select it in Behave, but note that
simply moving a row does not change the logical case it describes.

Duplicate cases are not allowed. Therefore, in the behave suite, two rows in
one scenario cannot contain an identical set of parameters, even across
separate parameter groups, because they would describe the same case twice.

### Target

A target describes the system under test. The current suite uses two target
fields:

* `release`, such as `noble`;
* `machine_type`, such as `lxd-vm`.

In the behave suite, these are columns in the `Examples`, just like other
parameters. However, they are differentiated in this model because they
describe the system under test where other parameters typically describe the
behavior under test.

### Job and result

A job is one attempt to run one case. Retrying a case creates another job.

A result records the outcome of a completed job, such as passed, failed,
skipped, or error.

## Canonical scenario shape

In Behave, every scenario is a `Scenario Outline` with at least one
`Examples` block, and every `Examples` block has `release` and `machine_type`
columns:

```gherkin
Scenario Outline: Call Livepatched CVEs endpoint
  Given a `<release>` `<machine_type>` machine

  Examples: ubuntu release
    | release | machine_type |
    | noble   | lxd-vm       |
```

A test that runs on a single target still uses this shape, with one row.

## Structural errors

A **structural error** means a tool cannot safely describe part of the suite.
Structural errors make validation fail and give the file and line of each
problem.

To list the structural errors in the current suite, run this from the
repository root:

```sh
# Create the environment
tox -e tools-test
.tox/tools-test/bin/python -m features.tools.suite
```

## How Behave maps to these names

| Behave source | Suite concept |
| --- | --- |
| `.feature` file | Feature |
| `Scenario Outline` node | Scenario |
| `Examples` block | Parameter group |
| `Examples` row | Case |
| `release` and `machine_type` values | Target |
