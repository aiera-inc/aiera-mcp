# Logging and Sensitive Data Policy

## Purpose

To keep credentials, AI interaction data and personal data out of logs, traces, metrics and error reports, which many more people and systems can read than the database, and which Aiera keeps for at least 30 days, while keeping logs useful for operating and debugging the service.

## Scope

All logging, tracing, metrics and error reporting emitted by code in `aiera_mcp/`, in every environment, whether written by people or AI agents. This package logs through Python's `logging`; where the logs go is set by the host (the hosted Aiera MCP server sends them to Aiera's log platform). This policy carries out the Operations Security Policy (Logging and Monitoring, Protection of Log Information) and the Data Management Policy (AI Interaction Data) for this repository, and supports Trust Services Criteria CC7.2 (monitor system components for anomalies) and CC6.1.

It also supports ISO/IEC 42001's expectations for AI system event logs.

## Policy

### Never Log

- **Credentials:** API keys (whole or partial), OAuth, Cognito, ID and refresh tokens, authorization codes, PKCE verifiers, client secrets, provider and BYOK keys, signing secrets, Ably or other channel tokens.
- **Authentication material in transit:** `Authorization`, `Cookie` and `X-API-Key` headers, and URLs whose query string carries a key, token or code. Strip or redact the query string before logging a URL.
- **AI interaction data:** prompt and message text, model responses, conversation titles, attachment contents, tool results and licensed content. Logs are kept at least 30 days; prompts may be kept no more than 15 (AI Data Handling Policy). Log lengths, counts, hashes and IDs instead.
- **Whole payloads:** request and response bodies, event objects, headers dictionaries, `**kwargs`, tool arguments as a whole, and provider error bodies that echo the request.

Log an identifier instead: `user_id`, `organization_id`, session or message ID, tool name, request ID, a token's `jti`, a key's short hash (for example the first 8 hex characters of its SHA-256), status codes, sizes and timings.

### Tool Arguments

Tool arguments are chosen by a model from the user's words, so a search query or a question can carry prompt text. Log the tool name, which arguments were present, and non-free-text values (tickers, IDs, dates, page numbers). Free-text arguments (`query`, `search`, `question` and similar) are logged as length and hash only.

### Event Records

- Tool events are logged by identifier: tool name, outcome (success or error type), latency, request and response sizes, and request ID. Free-text argument values are never logged; structured values follow "Tool Arguments" above.

### Personal Data

- Prefer `user_id` and `organization_id` to email addresses, usernames or names. Log an email only where it is the subject of the operation and no ID exists yet (for example a failed sign-in), and never at DEBUG in a loop.

### Levels and Environments

- The production log level is INFO. Logging that would print anything on the Never Log list shall not exist at any level, DEBUG included, because hosts may run DEBUG in shared non-production environments.
- The package adds no tracing or telemetry export of its own. Adding one (an SDK that ships tool arguments or results to a vendor) needs the Security Delegate's approval under the AI Data Handling Policy.

### Format

- Use `logging.getLogger(__name__)`, never `print`, in `aiera_mcp/` (the stdio transport uses stdout for the protocol, so a stray `print` corrupts the session).
- Pass values as logger arguments (`logger.info("x %s", value)`), not f-strings, so formatting is lazy and structured fields stay separate.
- Use one redaction helper for URLs, headers and tokens rather than ad hoc slicing.

### Error Reporting

- Exceptions logged or sent to an error tracker shall not include request bodies, prompts or headers as context. Attach the specific IDs needed.
- Errors returned to callers follow the LLM and Tool Safety Policy: no stack traces, prompts, provider error bodies or internal URLs.

### Tests

- Every fix that removes sensitive data from a log or error comes with a test that the value is absent (for example with `caplog`).
- Code that logs request or tool data has a property-based test that a generated secret-shaped or prompt-shaped value never appears in captured log output (Testing Policy).

## Current State

| Area | State |
| --- | --- |
| Logger | Modules use `logging.getLogger(__name__)` under the host's logging configuration; `LOG_LEVEL` sets the level (`aiera_mcp/config.py`) |
| Redaction | `_redact_headers` (`aiera_mcp/tools/base.py:28`) is used for request-error logs (`base.py:60`). Request logs record that a key is present, not the key (`base.py:350`) |
| Format | 17 logger calls use f-strings rather than logger arguments |
| Gaps to enforce | A shared redaction helper for URLs and free-text tool arguments; a `caplog` test per logging site that handles request data; flake8 `G004` (f-strings in logging) in the hooks |

## Exceptions

An exception (for example, temporarily logging a field to diagnose an incident) shall be stated in the pull request with the reason, an expiry and a follow-up ticket to remove it, approved by the reviewer, and never applies to credentials.

## Violations and Enforcement

A credential found in logs is a security event: remove it, rotate or expire the exposed value, and purge stored copies where the tool allows. Prompt or customer content found in logs is reported to the Security Delegate and purged where the tool allows. Reviewers shall not approve new log lines that break this policy.

## Document History

| Version | Date | Description | Written by | Approved by |
| --- | --- | --- | --- | --- |
| 0.1.0 | 12/09/2026 | Draft for review | Kyle Root | Pending |
