# AI Data Handling Policy

## Purpose

To set how the Aiera MCP tools package (aiera-mcp) handles the data that flows through it: the tool arguments an MCP client's model sends, the licensed content the Aiera API returns, and the credential that ties each call to one user. The package runs inside the hosted Aiera MCP server and AieraChat, so its code decides much of what those products can promise: that each customer's data reaches only that customer, that the package never asks clients for more than a tool needs, and that what it records is limited and accounted for.

## Scope

All code in `aiera_mcp/` that receives, sends, stores, logs or caches tool arguments, tool results, licensed content or user credentials, whether written by people or AI agents. The package doesn't call model providers; a host that does (AieraChat) has its own AI Data Handling Policy for providers, model choice, residency and tracing.

This policy carries out, for this repository:

- the **Data Management Policy**: AI Interaction Data (prompts and queries kept on a 15-day rolling basis and never used to train models; the Aiera MCP server does not receive clients' full prompts), and Confidential and Restricted data handling;
- the **Secure Development Policy**, AI Components: changes to AI components follow normal change control;
- the **Operations Security Policy**: no confidential production customer data in development or testing;
- Aiera's Content Contribution Agreements, the standard agreement each research contributor signs, whose terms apply to all contributor research content (see "Contributor Research Content" below), and Aiera's agreements with other content providers;
- Trust Services Criteria CC6.1 (logical access), CC6.7 (restrict and protect data in transmission) and CC8.1 (protect confidential information during development and testing).

It also supports ISO/IEC 42001 controls A.7 (data for AI systems) and A.10 (third-party and customer relationships).

## Policy

### Data Classes

| Class | Examples in this package | Classification |
| --- | --- | --- |
| AI interaction data | Tool arguments chosen by a client's model (search queries, questions, filters), `self_identification` context | Confidential (customer data) |
| Licensed content | Transcripts, filings, broker research, expert-call transcripts, sales commentary returned by tools | Confidential; use limited by each provider's agreement |
| Credentials | The user's Aiera API key from the host's provider, `AIERA_API_KEY` | Restricted |
| Usage records | Tool name, document IDs, durations, error flags, readership events | Internal |

Treat anything you can't place as AI interaction data.

### Minimization

- The MCP server receives tool calls, not a client's conversation. Don't add arguments, fields, descriptions or telemetry that would make a client send prompt or conversation text, or more of the user's context than the tool needs.
- Tool descriptions, instructions and templates (`get_core_instructions`, `get_grammar_template`, `get_creation_templates`) contain no credentials, internal hostnames, customer names or internal configuration.
- Responses carry what the client needs to answer and cite: content, citations, pagination and IDs. Don't pass through internal fields from the API that the client has no use for.

### Isolation Between Users

- Every Aiera API call uses the calling user's own key, obtained per call from the host's provider (`set_api_key_provider`). The Aiera API enforces that user's entitlements.
- Nothing about a user (key, results, request context) is kept in module-level state that could serve the next call. Shared objects such as the HTTP client hold no per-user headers. Per-user state in request context is set by the host per request; a test proves two consecutive calls with different keys don't see each other's key or results.

### No Training, No Secondary Use

- Tool arguments and licensed content shall not be used to train, fine-tune or evaluate models, build datasets or tune descriptions, except evaluation data built from synthetic or public content, or content whose provider agreement allows that use, approved by its owner in Aiera.
- Licensed content shall be used only as its provider's agreement allows. Code that changes how a provider's content is retrieved, shaped, cached or reported needs a reviewer to confirm the change fits those terms; ask the Security Delegate when unsure.

- No dataset for training, fine-tuning or evaluating a model is built from tool output unless it has a provenance record: its source, the agreement that allows the use, how it was prepared, its owner in Aiera, and its retention.

### Shared Responsibility

- Once a result leaves the package, the host application and the client's model provider govern it: where it is stored, how long it is kept, and what the model does with it. The package is responsible for what it sends and records; it doesn't claim controls over content after it is returned.
- With `compact=true`, the Aiera API calls a model to compact the response. That model is an AI component and shall use an approved provider under the AI Data Handling Policy that governs the Aiera API; the package shall not call a model provider directly.

### Contributor Research Content

Under Aiera's Content Contribution Agreements, the standard agreement each research contributor signs, Aiera is obliged, for all contributor research content, to:

- keep contributor content in the United States;
- use only published research to generate answers;
- report readership to the contributor;
- anonymize content and follow the contributor's rules before any use in model development or training;
- notify the contributor of a security incident affecting its content within 24 hours.

Code in this package shall not work against these obligations, for example by routing content to a non-US service, surfacing unpublished research, or weakening readership reporting.
- Readership and usage reporting (`report_research_usage`, `report_sales_commentary_usage`) is a contractual obligation to contributors and content providers. Don't remove, disable or bypass it without the Security Delegate's approval, and keep what it records to document IDs, not content.

### What the Package Records

- The package posts a record of each tool call to the Aiera API (`send_tool_log` in `aiera_mcp/tools/base.py`). That record is AI interaction data and licensed content held by Aiera, subject to the Data Management Policy's retention. Don't widen what it sends (new fields, request context, headers) without the Security Delegate's approval, and never include a credential in its body.
- Logs follow the Logging and Sensitive Data Policy: identifiers, not prompt-derived text or content.

### Non-Production Use and Tests

- Production customer data shall not be copied into tests, fixtures (`tests/fixtures/`), issues, pull requests or examples. This repository is public: anything committed is published.
- `scripts/manual_test.py` and tests marked `requires_api_key` use a developer's own key against non-production data where possible, and their output isn't committed.

### Transmission

- All calls to the Aiera API use HTTPS (`AIERA_BASE_URL` defaults to an `https://` URL). Don't add an option that disables TLS verification.
- The key travels in the `X-API-Key` header, never in a URL or query string.

### Incidents

- AI interaction data, licensed content or a credential reaching a party not allowed to see it (another customer, a public log, this public repository) is a security incident under the Incident Response Plan. Report it to the Security Delegate immediately: the Content Contribution Agreements require notice to the affected contributor within 24 hours, and some customer contracts set similar deadlines.

## Current State

| Area | State |
| --- | --- |
| Model calls | None in this package. `compact=true` asks the Aiera API to compact a response, and the API calls the model (`aiera_mcp/tools/base.py:309-318`, CLAUDE.md "Configuration") |
| Credential | Sent as `X-API-Key` (`aiera_mcp/tools/base.py:327`); hosts supply it through `set_api_key_provider` (`aiera_mcp/__init__.py:19`) |
| Tool-call record | Every registered tool posts its tool name, parameters, response, error flag and duration to the Aiera API, fire-and-forget (`aiera_mcp/tools/registry.py:661-694`, `aiera_mcp/tools/base.py:157-214`) |
| Readership tools | `report_research_usage` and `report_sales_commentary_usage` are registered as not read-only (`aiera_mcp/tools/registry.py:456`, `:489`), checked by `tests/unit/test_tool_annotations.py` |
| Gaps to enforce | A test that consecutive calls with different keys stay isolated; a test that the tool-call record never contains a credential |

## Exceptions

An exception shall be approved in writing by the Security Delegate before the change, with its scope, an expiry and a follow-up ticket, and recorded in the pull request.

## Violations and Enforcement

Reviewers shall not approve changes that ask clients for more data than a tool needs, record more than this policy allows, or weaken isolation between users. A violation found in existing code is a security finding and is reported to Aiera privately, not in a public issue.

## Document History

| Version | Date | Description | Written by | Approved by |
| --- | --- | --- | --- | --- |
| 0.1.0 | 12/09/2026 | Draft for review | Kyle Root | Pending |
