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
checkout at `/project`.

## Sign in to GitHub

This step is optional. It enables use of the `gh` CLI inside the workshop.

First, create a GitHub PAT and assign your preferred permissions. Note that
agents working inside your workshop may have full access to the `gh` CLI, so
use the smallest set of permissions that is necessary.

Store the PAT in your host keyring. `secret-tool` prompts for the token:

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
