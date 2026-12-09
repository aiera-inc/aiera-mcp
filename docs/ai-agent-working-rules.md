# AI Agent Working Rules

## Purpose

To set what AI coding agents (Claude Code, Codex and others) may and may not do in the Aiera MCP tools package (aiera-mcp), so their work stays in scope, reviewable and safe, and so the actions that deploy, change shared state or touch customer data stay with people.

## Scope

All work in this repository by AI agents, run by a developer. The other policies in `docs/` apply to agents in full; this policy adds the rules specific to how agents work. It supports the Secure Development Policy (change control: no change is developed, tested and deployed by a single actor without review) and Trust Services Criteria CC8.1.

It also supports ISO/IEC 42001 controls A.3.2 (AI roles and responsibilities) and A.6 (responsible AI system life cycle).

## Policy

### Branches, Commits and Pull Requests

- Work on a branch named `CORE-<n>-short-description` cut from `main`, and open the pull request into `main`. Never commit or push directly to `main`; the ruleset requires a pull request with one approval.
- This repository is public. Nothing internal goes in code, comments, commits, pull requests or issues: no customer names, internal hostnames, ticket contents, logs or security findings. Ticket keys alone are fine.
- Commit and pull request titles start with `CORE-<n>: ` and an imperative sentence. One ticket per pull request.
- Agent commits carry a `Co-Authored-By:` trailer naming the agent.
- Ask before pushing, unless the developer has said to push for this task.
- Agents do not merge or approve pull requests unless the developer explicitly asks for that pull request.

### Deploys and Shared Environments

- Merging to `main` doesn't deploy anything by itself: the hosted Aiera MCP server pins a commit of this package and moves the pin in its own reviewed pull request. Creating release tags (`v*`), moving a consumer's pin, and building or publishing images (`Dockerfile`) are for people; agents don't do them unless the developer explicitly asks.
- Do not run anything against production, or write to dev, qa or staging (the Aiera API with a real key, `scripts/manual_test.py`, a hosted MCP server), without explicit approval. Tests stay offline.

### Customer Data and Secrets

- Agents shall not read, paste or summarize production customer data (prompts, chat history, licensed content, logs containing them) into a session, prompt, commit, ticket or pull request.
- Agents shall not print, echo or commit secrets. If a secret appears in output, stop, tell the developer, and treat it as exposed.
- Agents use only Aiera's enterprise-licensed AI accounts (Information Security Policy).

### Scope

- Change only what the ticket needs. No drive-by refactors, renames or reformatting of code you didn't otherwise touch.
- Do not change a tool's name, arguments, annotations or output shape, a route, or a prompt unless the ticket says to; these are contracts with clients and with evaluations.
- List problems you notice outside the task in the pull request or a ticket instead of fixing them.

### Prompts, Tools and Guardrails

- Changes to system prompts, tool descriptions, model IDs or guardrail thresholds follow the LLM and Tool Safety Policy and the Testing Policy's evaluation rules. Say in the pull request which evaluation ran and what changed.
- Never weaken a guardrail, an authorization check, a size limit or a timeout to make a test or an evaluation pass.

### Generated and Locked Files

- `uv.lock` changes only as much as the task needs. Don't run `uv lock --upgrade` or add a dependency without asking.
- `aiera_mcp/_version.py` is tracked but rewritten by hatch-vcs whenever the package is installed. Don't commit the rewritten file.
- Snapshot and baseline files change only when the pull request explains each change. Never regenerate them to make a failing test pass.

### Evidence and Reporting

- Report results as they came out: tests run, failures, skips, and anything that couldn't be run, with the command used. Do not claim something is fixed, deployed or in production without checking.
- Before deleting code, search for callers (imports, attribute access, strings, configuration, other repositories that import this one) and say what was searched.

### Definition of Done

The Testing Policy's "Definition of Done for AI Agents" applies to every change.

## Current State

| Area | State |
| --- | --- |
| Branch rules | `main` requires a pull request with one approval; force-push and deletion are blocked |
| Checks in CI | None. Pre-commit (black, flake8, semgrep, pycln) is local and optional, so "ran pre-commit" can't be verified by the reviewer |
| PR conventions | No pull request template or title check |
| Agent permissions | No committed `.claude/settings.json` |
| Gaps to enforce | A CI workflow with tests, hooks and a PR-title check; a committed `.claude/settings.json` that denies `git tag`, `git push --tags` and `uv lock --upgrade` |

## Exceptions

The developer running the agent may lift a rule for a specific task by saying so explicitly in the session or pull request (for example, "push and merge this"). That permission covers that task only. Rules about customer data and secrets can't be lifted this way.

## Violations and Enforcement

Reviewers should send back agent pull requests that break these rules. An agent-triggered deploy, production write or exposure of customer data or secrets is reported to DevOps and the Security Delegate.

## Document History

| Version | Date | Description | Written by | Approved by |
| --- | --- | --- | --- | --- |
| 0.1.0 | 12/09/2026 | Draft for review | Kyle Root | Pending |
