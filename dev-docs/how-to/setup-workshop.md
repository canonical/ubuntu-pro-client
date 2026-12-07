# Set up Workshop for Ubuntu Pro Client

[Canonical Workshop](https://ubuntu.com/workshop/docs/) is the
recommended way to get a development environment running quickly. It manages a
sandboxed Ubuntu container with all required tooling pre-installed.

## Prerequisites

Workshop uses [LXD](https://documentation.ubuntu.com/lxd/default/tutorial/first_steps/) to manage containers. Install it before proceeding:

```bash
sudo snap install --channel 6/stable lxd
```

## Install Workshop

Use the latest installation instructions from [workshop](https://github.com/canonical/workshop).

## Clone the repository

```bash
git clone https://github.com/canonical/ubuntu-pro-client.git
cd ubuntu-pro-client
```

## Launch the workshop

From the root of the repository, run:

```bash
workshop launch
```

This creates an Ubuntu 24.04 LXD container, installs the SDKs listed in
`workshop.yaml`, the package build dependencies and `tox`, and mounts your
checkout at `/project`. The first launch takes about five minutes.

## Sign in to GitHub

This step is optional. It lets `gh` use GitHub inside the workshop, for
example for an AI agent that reads issues and pull requests.

Store a GitHub personal access token in your host keyring. `secret-tool`
prompts for the token:

```bash
secret-tool store --label="GitHub token for workshops" service github account workshop-agents
```

Connect the token to the workshop's `gh-cli` SDK:

```bash
workshop connect ubuntu-pro-client/gh-cli:github-token ubuntu-pro-client/system:github-token
```

`gh` reads the token from your keyring each time it runs, so a new token takes
effect immediately. The connection lasts until you remove the workshop.

## Verify the setup

Run the unit tests to confirm everything is working:

```bash
workshop run test
```

If the tests pass, your environment is set up correctly.

## Run the CI checks

`workshop.yaml` defines an action for each check that CI runs on a pull
request. Each action runs a `tox` environment:

| Command | What it does |
| --- | --- |
| `workshop run test` | Unit tests with coverage. Arguments go to pytest, for example `workshop run test uaclient/tests/test_actions.py -k attach`. |
| `workshop run lint` | black, isort, flake8 and vermin checks. |
| `workshop run typecheck` | mypy. |
| `workshop run format` | Rewrites files with black and isort. |
| `workshop run spellcheck` | Fails on misspelled words in `uaclient/messages/__init__.py`. |
| `workshop run check` | All of the above checks, the `features/tools` unit tests and the version consistency check. Run it before you open a pull request. |

`workshop run` treats its first argument as a workshop name unless your shell
is interactive. In scripts and AI agents, put `--` before the action name:

```bash
workshop run -- test
```

`tox` is also installed inside the workshop, so in `workshop shell` you can run
any environment in `tox.ini` directly, for example `tox -e shellcheck`.

## Commit from the host

Run git on the host. The workshop has no git identity and no pre-commit hook.
To run the formatting checks on each commit, install `pre-commit` on the host
and enable it in your clone:

```bash
sudo apt install pre-commit
pre-commit install
```

Without it, run `workshop run format` and `workshop run lint` before you
commit.
