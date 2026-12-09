# Authentication and Authorization Policy

## Purpose

To make sure every call the Aiera MCP tools package (aiera-mcp) makes to the Aiera API is made as one identified user, with that user's own credential, so that the Aiera API can enforce that user's entitlements and no customer's licensed content or activity is reachable through a shared credential or another user's key by accident.

## Scope

All code in `aiera_mcp/` that obtains, holds or sends a credential, and every tool that calls the Aiera API, whether written by people or AI agents. The package doesn't authenticate clients itself: the host (the hosted Aiera MCP server, AieraChat, or a developer's local stdio session) authenticates the user, then gives the package that user's Aiera API key through `set_api_key_provider`. OAuth, client registration and transport security belong to the host and its own policy.

This policy carries out the Access Control Policy (least privilege, unique identities) and the Cryptography Policy (key handling) for this repository, and supports Trust Services Criteria CC6.1 (logical access security), CC6.2 and CC6.3 (authorization tied to identity) and CC6.7 (restrict transmission).

It also supports ISO/IEC 42001 controls A.9 (use of AI systems, here limited to the calling user's entitled content) and A.10 (responsibilities shared with the host).

## Policy

### One User, One Key, Per Call

- Every tool call to the Aiera API uses the key of the user the host authenticated for that call, obtained from the host's provider at the time of the call (`get_api_key`). The key is never taken from a tool argument or from text a model wrote.
- When a host has configured a provider, a missing key from that provider fails the call. There is no fallback to a shared, service or environment key on any path that serves customer data, including logging, retries and error handling.
- `AIERA_API_KEY` from the environment is for a single developer running the package locally with their own key. Hosts that serve more than one user shall configure a provider.
- Keys are held per call (the provider and request context the host sets), never cached in module globals or on shared objects such as the HTTP client.

### Authorization Is the API's Job, Done With the User's Key

- Entitlements (which content, providers and tools a user may use) are enforced by the Aiera API using the caller's own key. The package doesn't widen access: it never calls the API with a different identity to fill gaps, and it never merges results across users.
- Tools that list or filter what a user can see (for example `available_tools`) are conveniences; the API's refusal is the control.

### Credential Handling

- Keys travel in the `X-API-Key` header, never in URLs or query strings.
- Keys are never logged in whole or in part (no prefixes, suffixes or lengths in logs or tool output), never returned to a client, and never included in the tool-call record body.
- Calls go only to the configured `AIERA_BASE_URL` over HTTPS. The key shall not be sent to any other host, including on redirects.
- No secrets in code, tests, fixtures or examples. Example files such as `.env.example` hold placeholders only. This repository is public.

### Request Context From the Host

- Headers and metadata the host injects through the request-context provider (`set_request_context_provider`) are trusted only because the host sets them per request after authenticating the user. Tool arguments and model text can't add to or override them.

## Current State

| Area | State |
| --- | --- |
| Key provider | Hosts call `set_api_key_provider` (`aiera_mcp/__init__.py:19`); `get_api_key` asks the provider first and reads `AIERA_API_KEY` for local use (`aiera_mcp/__init__.py:34-79`). Tested in `tests/unit/test_api_key_provider.py` |
| Header | The key is sent as `X-API-Key` (`aiera_mcp/tools/base.py:327`); request logs record only that a key is present (`base.py:350`) |
| Context headers | Injected from the host's request-context provider (`aiera_mcp/tools/base.py:330-335`) |
| Gaps to enforce | A test that consecutive calls with different keys stay isolated; property-based tests of the provider contract (Testing Policy) |

## Exceptions

An exception shall be listed in the pull request with its reason and a ticket, approved by the Security Delegate, and listed under Current State until it is closed.

## Violations and Enforcement

Reviewers shall not approve a change that lets a tool call reach the Aiera API without the calling user's own key. A bypass found in existing code is a security finding and is reported to Aiera privately, not in a public issue.

## Document History

| Version | Date | Description | Written by | Approved by |
| --- | --- | --- | --- | --- |
| 0.1.0 | 12/09/2026 | Draft for review | Kyle Root | Pending |
