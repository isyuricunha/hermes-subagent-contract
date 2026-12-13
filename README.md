# Hermes Subagent Contract

Validate delegated task briefs and inject reusable scope and verification guidance.

## Purpose and use cases

Reduce ambiguous delegation by requiring sufficient task context and adding general engineering guidance to native delegate_task requests. The plugin rejects thin briefs rather than creating a new delegation engine.

Typical use cases:

- Give parallel reviewers a clear objective and verification expectations.
- Reject an underspecified delegation before it starts consuming model quota.
- Keep task boundaries and preservation of existing behavior explicit when delegating implementation.

## Installation

Requires [Hermes Agent](https://github.com/NousResearch/hermes-agent) 1.0.0 or a compatible later 1.x release with the native plugin manager.

```bash
hermes plugins install isyuricunha/hermes-subagent-contract --enable
hermes plugins doctor subagent-contract --ci
```

## Update and removal

```bash
hermes plugins update subagent-contract
hermes plugins disable subagent-contract
```

Use the activation information printed by Hermes. Start a new session when required; restart an existing gateway only when idle if Hermes reports that it is necessary.

## Brief validation

Give each task a standalone objective, specific target, sources, permissions, and expected result. For example, use `goal` of “Audit src/parser.py” with `context` of “Read only. Compare empty input against the API tests and return uncovered cases.” A short goal can use supporting context or a native output schema. The check rejects empty goals and obvious filler. It cannot establish semantic completeness or grant permission.

A malformed task blocks its batch before dispatch. The hook preserves task metadata, appends its contract once and leaves control calls alone. The child's structured response must follow the native output schema when present.

## Verification

Run `hermes --run-module unittest discover -s . -p test_compat.py` with Hermes 1.0 installed. Review the plugin and its permissions before enabling it.

## Releases

[![CI](https://github.com/isyuricunha/hermes-subagent-contract/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/isyuricunha/hermes-subagent-contract/actions/workflows/test.yml) [![Release](https://img.shields.io/github/v/release/isyuricunha/hermes-subagent-contract)](https://github.com/isyuricunha/hermes-subagent-contract/releases)

CI runs offline regression tests against a pinned Hermes runtime. Semantic Release maintains version stamps and the changelog after successful tests on `main`. Releases do not deploy to a running agent.

## Local preferences

Use `plugins.entries.subagent-contract.settings.marker` to keep an existing prefix such as `[project-brief]`. Use up to 64 letters, digits, periods, underscores or hyphens inside brackets. Use the sibling setting `guidance` to supply local workflow instructions after the fixed opening paragraph. Blank values and text longer than 4,096 characters fall back to the defaults. Delegation validation stays in effect. Reload plugins after editing these settings.

## Release automation

After the test jobs pass on `main`, the workflow runs `@semantic-release/core` with locked dependencies under `release/`. Conventional Commits determine the next stable version. A release updates the version stamps and changelog, then verifies the Git tag and GitHub release. CI and documentation changes alone do not require a version bump.

Run `node --test release/manifest.test.mjs` from the checkout root with Node.js 26 to check version handling without publishing. After a release, fast-forward a clean development checkout with `git pull --ff-only`. Update the installed plugin separately with `hermes plugins update subagent-contract`.

If publication stops after a version commit, compare the tested commit, changelog, tag, Git notes and GitHub release before retrying. Restore only missing artifacts from the verified release commit. Never move a published tag.
