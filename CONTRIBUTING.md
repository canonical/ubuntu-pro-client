# Ubuntu Pro Client development

This section contains developer documentation for the Ubuntu Pro Client project.

## Before you begin

Before starting work on a contribution, [open an issue](https://github.com/canonical/ubuntu-pro-client/issues/new/choose) describing your proposed change and ask to be assigned. Or, you can comment on an existing issue and ask to be assigned to it.

Please wait until a maintainer confirms that the work is wanted and assigns the issue to you before opening a PR. This helps us avoid duplicated work and ensures that proposed changes align with the project's plans.

## Getting started

The recommended way to get a working development environment is
[Canonical Workshop](https://ubuntu.com/workshop/docs/).
Install it, then from the repository root run:

```bash
workshop launch
workshop run test
```

Workshop installs the build dependencies and Python tooling, and exposes the
CI checks as `workshop run <ACTION>`. See
[Set up Workshop](./dev-docs/how-to/setup-workshop.md) for the list of actions.

If you prefer a manual setup, or need to run the integration tests, follow the
full tutorial:

* [Get started developing for Ubuntu Pro Client](dev-docs/tutorial/getting-started.md)
* [How to contribute documentation](dev-docs/tutorial/contribute_docs.md)

## How-to guides

* [Run the code formatting tools](dev-docs/how-to/code_formatting.md)
* [How to spellcheck messages](dev-docs/how-to/spellcheck.md)
* [Release a new version](dev-docs/how-to/release_a_new_version.md)
* [Release a hotfix](dev-docs/how-to/release_a_hotfix.md)
* [Use the contract staging environment](dev-docs/how-to/use_staging_environment.md)
* [Use the magic attach endpoints](dev-docs/how-to/magic_attach_endpoints.md)
* [Permanently detach Pro instances](dev-docs/how-to/detach_pro_instances.md)
* [Troubleshoot security confinement](dev-docs/how-to/troubleshoot_security_confinement.md)
* [Troubleshoot APT news security confinement](dev-docs/how-to/troubleshoot_apt_news_security_confinement.md)
* [Set up a Windows machine for WSL testing](dev-docs/how-to/wsl_testing_setup.md)
* [Maintain the target list](dev-docs/how-to/maintain_targets.md)
* [Run unit tests](dev-docs/how-to/unit_testing.md)
* [Run integration tests](dev-docs/how-to/integration_testing.md)
* [Run dep8 tests](dev-docs/how-to/run_dep8_tests.md)
* [Move a Legacy Ubuntu release off `main`](dev-docs/how-to/move_a_legacy_release_off_main.md)

## Reference

* [Version string formatting](dev-docs/reference/version_string_formatting.md)
* [Our documentation style guide](dev-docs/reference/styleguide.md)

## Explanation

* [Ubuntu release and branch policy](dev-docs/explanation/release_and_branch_policy.md)
* [PR review policy](dev-docs/explanation/pr_review_policy.md)
* [Early review sign-off](dev-docs/explanation/early_review_signoff.md)
* [Translations](dev-docs/explanation/translations.md)
* [Policy on string changes](dev-docs/explanation/string_changes_policy.md)
* [Auto-attach mechanisms](dev-docs/explanation/autoattach_mechanisms.md)
* [How auto-attach works](dev-docs/explanation/how_auto_attach_works.md)
* [What happens during attach](dev-docs/explanation/what_happens_during_attach.md)
