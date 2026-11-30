# 01: Repo skeleton, toolchain and CI static checks

Status: ready-for-human

## What

A repository layout that later slices fill in, pinned engine versions, one local command that runs the static checks, and a GitHub Actions workflow that runs them on Terraform and OpenTofu.

The checks need something real to check, so this slice also adds the first framework module: `modules/platform-contract`, which validates a platform contract and resolves private DNS zone IDs.

## Done when

- [x] Terraform 1.17.2 and OpenTofu 1.13.x are pinned in the repo
- [x] One local command runs format, validate and test for every module on either engine
- [ ] `modules/platform-contract` has tests that pass on both engines without Azure access
- [x] A GitHub Actions workflow runs the same checks, plus tflint and checkov
- [ ] The workflow has run green on GitHub
- [x] `README.md` and `AGENTS.md` explain the layout and the checks

## Comments

2026-11-30

- Terraform 1.17.2: `python scripts/check.py` passes, 11 tests. Seven deliberate breakages of the module were each caught by a test.
- OpenTofu: not verified on a supported version. The tests pass on 1.7.2 in a scratch copy with `required_version` lowered. CI is the first run on 1.13.
- tflint and checkov have not been run; neither is installed locally.
- `git init` done on branch `main`. Nothing is committed and there is no remote.

Remaining, needs a human: commit, create the GitHub repository and push, then confirm the workflow is green.
