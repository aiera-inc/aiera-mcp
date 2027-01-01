# Testing Policy

## Purpose

To make sure changes to the Aiera MCP tools package (aiera-mcp) are tested well enough that a reviewer can trust them before they reach a shared environment, and that the code most exposed to untrusted input (request parsing, credentials, tool arguments, model output, and content returned by other services) is tested against inputs nobody thought to write by hand. This policy sets when unit tests, property-based tests, fuzz tests and model evaluations are required, what coverage a change needs, and what "done" means for changes written by people or by AI agents.

## Scope

All code in `aiera_mcp/` and the tests in `tests/`, whether written by Aiera personnel, contractors or AI coding agents. This package is used by AieraChat and the hosted Aiera MCP server, which are in scope for SOC 2. This policy carries out the testing requirements of the Secure Development Policy (System Change Control, System Security Testing) and the Operations Security Policy (change management, separation of environments), and supports Trust Services Criteria CC8.1 (test system changes before implementation) and CC7.1 (detect vulnerabilities).

It also supports ISO/IEC 42001's expectations for verifying AI system changes.

## Policy

### Running Tests

- Run the suite with `uv run pytest` (Python 3.11 or later; `pytest.ini` sets `asyncio_mode = strict`). Install the hooks with `uv run pre-commit install` and run them with `uv run pre-commit run --all-files` (black, flake8, semgrep with `semgrep.yml`, pycln).
- This repository has no CI workflow yet, so the author runs the full suite and the hooks before opening a pull request and pastes the result (the pytest summary line) into the pull request. The reviewer checks it is there.
- Tests marked `integration` or `requires_api_key` need a real key and are not part of the required suite. Never run them with a production customer's key.
- The full suite shall pass before a pull request is opened or marked ready for review. Once CI exists, it shall run the suite on every pull request.
- Tests shall not call real external services (the Aiera API, a hosted MCP server, search providers) or depend on the network. Mock at the client boundary; use recorded or synthetic responses.
- Tests shall not contain production customer data: no real prompts, chat transcripts, API keys, tokens, user emails or licensed content copied from production. Use synthetic data, or public sample content (for example a public company's published filing). See the AI Data Handling Policy.

### Unit Tests and Coverage

- New or changed code shall come with tests. As a guide, about **80% of the changed lines** should be covered, measured with `pytest --cov`.
- A change shall not lower the coverage of a module it touches.
- **Every bug fix shall include a test that fails without the fix** and passes with it. Say in the pull request that you saw it fail.
- Tests check behaviour through the module's public functions, not private helpers or internal state. Each test asserts something specific; a test that only proves "no exception was raised" is acceptable only when that is the behaviour under test.
- Mock at I/O boundaries (HTTP clients, model clients, AWS, the clock), not the code under test. A test whose subject is mocked proves nothing.
- Model calls in unit tests use a fake or stubbed model that returns fixed output. Unit tests shall be deterministic: no live model, no randomness without a fixed seed, no dependence on wall-clock time.

### Property-Based Testing

Property-based tests use [Hypothesis](https://hypothesis.readthedocs.io/): the test states a property that must hold for every input, and Hypothesis generates inputs, including edge cases, to try to break it.

- **Required** for new or changed code that:
  - parses, coerces or validates input from a caller, a model or another service: tool arguments, request bodies and headers, query strings, dates and date ranges, tickers and identifiers, pagination cursors, JSON from a model;
  - decides access: credential parsing, token and key classification, redirect URI and origin matching, permission and entitlement filters;
  - builds a query, URL or path from input (search queries, API URLs, channel or cache keys);
  - truncates, compacts, splits or paginates content (size limits, token budgets, chunking);
  - encodes and decodes (a round-trip should return the original value);
  - applies a regular expression to input. Include a test with a `deadline` and long, near-matching input to catch catastrophic backtracking (ReDoS).
- **Not required** for code that is mostly I/O or orchestration (a handler that calls three clients). Use example-based tests there, and pull any pure parsing, validation or limit logic out into a function that can be property-tested.
- State properties as invariants, for example:
  - only the documented exceptions are raised (a validation error, a typed tool error), never a stray `TypeError`, `KeyError` or `IndexError`;
  - output stays within bounds: at most N items, at most the byte or token limit, page numbers in range, spans inside the input;
  - normalising is idempotent: `f(f(x)) == f(x)`;
  - a round-trip returns the input;
  - access decisions are monotonic and fail closed: malformed or unknown input is refused, never treated as allowed; adding a permission never removes access, removing one never adds it;
  - input never leaks into places it must not reach: no caller text in a log line, a channel name, a URL path segment or another user's cache key.
- **Mechanics:**
  - Property tests go in `tests/property/`, one file per target area, and call the function directly.
  - Register two profiles in `tests/conftest.py`: `ci` (200 examples, derandomized, 500 ms deadline) and `dev` (Hypothesis defaults), chosen with `HYPOTHESIS_PROFILE`. CI sets `ci`.
  - Every counterexample Hypothesis finds shall be added as an `@example(...)` on the test, so it is checked on every run whatever the profile.
  - A known problem not fixed in the same change gets a ticket and an `xfail(strict=True, reason="CORE-<n>: ...")` test with exactly one `@example` that fails today, so the expected failure does not depend on the random search finding it. Strict means the test fails once the problem is fixed, so the marker gets removed.
  - `.hypothesis/` is git-ignored and shall not be committed.
  - The whole of `tests/property/` should add no more than about 60 seconds to a CI run. A slow test narrows its strategy rather than lowering `max_examples` for everyone.

### Fuzzing at Trust Boundaries

A trust boundary is anywhere data crosses from something we don't control into our code. Each boundary in this repository shall have a fuzz test that throws malformed, oversized and hostile input at it and checks that it fails safely.

This package sits between an MCP client's model and the Aiera API, so its boundaries are:

| Boundary | Code | What the fuzz test throws at it |
| --- | --- | --- |
| Tool arguments chosen by a model | the Args models in `aiera_mcp/tools/*/models.py`, their coercion validators, `StrictArgsMixin` and `BaseAieraArgs` (`aiera_mcp/tools/common/models.py`) | input generated from each tool's `inputSchema` and deliberate violations: unknown keys, wrong types, comma lists with spaces and empty items, malformed tickers and dates, huge strings and lists |
| Aiera API responses | the Response models and serialization (`aiera_mcp/tools/*/models.py`, `aiera_mcp/tools/common/models.py`, including `is_compacted_response`) | missing, null and extra fields, wrong types, empty and oversized result lists, unexpected compacted bodies, non-JSON bodies, error payloads |
| Response size and pagination | page-size settings (`aiera_mcp/config.py`), `PaginatedResponse`, `_truncate_long_params` (`aiera_mcp/tools/base.py`) | page numbers and sizes at and beyond their limits; over-long parameter values |
| The API key provider | `get_api_key` and `set_api_key_provider` (`aiera_mcp/__init__.py`), `get_api_key_from_context` (`aiera_mcp/tools/base.py`) | providers that return None, an empty string, a non-string, or raise; concurrent requests with different keys |
| The tool-call log post | `send_tool_log` / `_send_tool_log` (`aiera_mcp/tools/base.py`), called from `aiera_mcp/tools/registry.py` | unserializable parameters and responses, very large responses, a failing or slow endpoint: the tool's own result must be unaffected |
| Search query building | the search tools (`aiera_mcp/tools/search/tools.py`) and `make_aiera_request` (`aiera_mcp/tools/base.py`) | query text with operators, quotes, control and Unicode characters, and maximum lengths; the request sent must carry it only as a parameter value |

- "Fails safely" means: a documented error response or typed error, no unhandled exception, no secret, stack trace or internal URL in the response, no partial side effect (nothing logged as success, no usage reported), and memory and time stay bounded.
- Fuzz tests are property-based tests whose strategies generate hostile input: wrong types, missing and extra fields, empty and huge strings, deeply nested JSON, Unicode edge cases (NUL, RTL marks, combining characters, lone surrogates), and values just outside each limit. Where a JSON Schema exists (MCP tool `inputSchema`, an OpenAPI document), generate input from the schema (for example with `hypothesis-jsonschema`) and also deliberately violate it.
- A new boundary (a new route, tool, event source or external client) shall get its fuzz test in the same pull request.

### Model and Prompt Changes

This package makes no model calls itself. With `compact=true` (or `COMPACT_RESPONSES=true`) it asks the Aiera API to compact a large response; the API, not this package, calls a model (`aiera_mcp/tools/base.py:309-318`).

Tool names, argument schemas, descriptions, annotations and the registry are contracts: the hosted Aiera MCP server pins a commit of this package, MCP clients and their models read the descriptions, and AieraChat's evaluations depend on tool behaviour. So:

- A change to a tool's name, arguments, description, annotations or response shape shall update `tests/unit/test_registry_parity.py` and `tests/unit/test_tool_annotations.py` as needed, and say in the pull request what clients will see differently.
- Args model docstrings and `Field(description=...)` text are read by client models (see CLAUDE.md, "Docstrings"); review them as prompts: no internal notes, no instructions beyond what the tool needs.
- The verification record for a tool-contract change is the test result stated in its pull request: the command run, the summary line, and which contract tests changed.
- Releases are git tags (`v1.3.x`; the version comes from the tag through hatch-vcs). A contract change is called out in the pull request so whoever tags the next release can note it, and so consumers that pin a commit can run their own tests and evaluations before moving the pin.

### Security-Relevant Code

- Every new or changed route, tool or handler that serves customer data shall have tests that an anonymous caller, a caller with a malformed credential and a caller without the entitlement are refused, and that a permitted caller is allowed. See the Authentication and Authorization Policy.
- Every fix that removes sensitive data from a log, response or error comes with a test that the value is absent. See the Logging and Sensitive Data Policy.
- Static analysis (`semgrep.yml`) and the pre-commit hooks shall pass on changed files.

### Definition of Done for AI Agents

Work by an AI agent is complete only when the agent has:

1. run the tests for the code it changed, then the full suite, and reported the result as it came out, including failures, skips and anything it could not run, with the command used;
2. run the pre-commit hooks on the changed files;
3. added the tests this policy requires, and for a bug fix, seen the new test fail before the fix;
4. not deleted, skipped or weakened a test, an assertion, an eval threshold or a snapshot to make the suite pass. A flaky test gets a ticket and is reported, not retried until green.

## Current State

| Area | State |
| --- | --- |
| Suite | 720 tests collected with `uv run pytest --collect-only` on 2026-12-14, under `tests/unit/` (per-domain tool and model tests), `tests/property/` and `tests/test_tools.py` |
| CI | None: there is no `.github/workflows/` directory. Tests and hooks run only on developers' machines |
| Coverage | Not measured in CI. The `pytest-cov` pre-push hook runs `poetry run pytest --cov=aiera_mcp` (`.pre-commit-config.yaml:39`), but the project uses uv, and `pytest-cov` is not in the dev dependencies, so the hook fails as written |
| Property-based tests | Hypothesis is in the `dev` dependency group and the `ci` and `dev` profiles are registered in `tests/conftest.py`. `tests/property/test_batch_ids.py` covers the id-list coercion, cap and lookup helpers the batch `get_` tools share. Other argument coercion, pagination, query building and the key provider are still example-based only |
| Boundary tests | Example-based tests exist for argument coercion (`tests/unit/test_arg_coercion_validators.py`), strict arguments (`tests/unit/test_common/test_strict_args.py`), the API key provider (`tests/unit/test_api_key_provider.py`), serialization (`tests/unit/test_serialization_comprehensive.py`) and annotations (`tests/unit/test_tool_annotations.py`). No generated or hostile-input tests yet |
| Hygiene | A stale `tests/unit/test_company_docs/test_company_docs_tools.py.bak` is tracked in git; delete it in a later change |
| Gaps to enforce | A CI workflow running pytest and the hooks on every pull request (with `HYPOTHESIS_PROFILE=ci`); a fixed pre-push hook; property tests for the remaining boundaries listed above |

## Exceptions

An exception to this policy (for example, merging a change without the required tests during an incident) shall be stated in the pull request description, with the reason and a follow-up ticket, and agreed by the reviewer who approves the pull request.

## Violations and Enforcement

Reviewers should ask for missing tests before approving. Pull requests that don't meet this policy may be sent back for changes.

## Document History

| Version | Date | Description | Written by | Approved by |
| --- | --- | --- | --- | --- |
| 0.1.0 | 12/09/2026 | Draft for review | Kyle Root | Pending |
