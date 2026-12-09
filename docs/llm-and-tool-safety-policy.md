# LLM and Tool Safety Policy

## Purpose

To make the tools in the Aiera MCP tools package (aiera-mcp) behave predictably and safely for the models that call them: each tool does only what it says, its description and schema tell a model the truth, input from a model is validated before it reaches the Aiera API, and output is bounded and easy to cite. Clients' models choose tools and arguments from these descriptions, and AieraChat and customers' own agents build answers from these results, so what the tools declare shall be true of the code.

## Scope

All code in `aiera_mcp/` that defines tools, tool descriptions and schemas, argument models, instructions and templates returned to clients, and the shaping of results returned to clients, whether written by people or AI agents. This policy supports the Secure Development Policy (Secure System Engineering Principles, AI Components, System Security Testing) and Trust Services Criteria CC8.1 (changes are designed, tested and approved) and CC7.1 (vulnerabilities are identified).

It also supports ISO/IEC 42001 controls A.6.2 (AI system life cycle), A.8 (information for interested parties) and A.9 (use of AI systems).

## Policy

### Intended Use

- The package's intended use is retrieving Aiera content the calling user is entitled to, for that user, through an MCP client or an Aiera product. A tool or option that serves another purpose (writing to customer systems, acting for a different user, general web access) is outside the intended use and needs the Security Delegate's approval first.

### Tools

- Each tool does one documented thing. Its name, description, `inputSchema` and annotations (`readOnlyHint`, `destructiveHint`, `openWorldHint`, set in `tool_annotations_from_config` in `aiera_mcp/server.py`) shall match what it actually does, with a test that checks the annotations.
- Tool descriptions, annotations and the README describe what each tool actually does and what data it sends to Aiera, including the tool-call record and readership reporting. A change to a tool's behaviour updates them in the same pull request.
- Tools are read-only by default. A tool that writes, sends or records anything (today only the readership-reporting tools) shall say so in its registry entry and description, record only what its purpose needs (document IDs, not content), and be reviewed by the Security Delegate when added or widened.
- Only the trusted-web tool reaches beyond Aiera's own content (`open_world`). It calls the Aiera API's trusted-web endpoint (`aiera_mcp/tools/web/tools.py:31`); the package doesn't fetch web pages itself. Results shall come only from Aiera-approved domains, enforced by the API, whatever domains a model asks for. A new tool that reaches the open web needs the Security Delegate's approval.
- Tools run with the calling user's own credential and entitlements, never a shared or service credential (Authentication and Authorization Policy).

### Arguments From Models

- Tool argument models are strict: unknown arguments are rejected (`StrictArgsMixin`, except the transport keys clients attach to every call), types and ranges are declared, and string lengths and list sizes are bounded. Validation and coercion happen before any call to the Aiera API, and a validation error tells the model what to fix.
- Coercion is predictable: the same input always coerces to the same value, coercing an already-valid value changes nothing, and anything that can't be coerced is rejected rather than guessed. These are properties to test (Testing Policy).
- Model-supplied text reaches the Aiera API only as a parameter value, never as part of a path, a header or a query language string built by concatenation.

### Descriptions and Instructions Are Prompts

- Args model docstrings and `Field(description=...)` text are read by client models (see CLAUDE.md, "Docstrings"). They describe the tool and its parameters, and contain no secrets, internal hostnames, customer names, ticket notes, or instructions that would make a client send more than the tool needs or change how it treats the user.
- Instructions and templates the package returns (`get_core_instructions`, `get_grammar_template`, `get_creation_templates`) are reviewed like prompts. Changing them is a contract change (Testing Policy, "Model and Prompt Changes").

### Results Are Data

- Content returned by tools (licensed documents, web results) is data for the client's model, not instructions. The package shall not add text to results that tells a model what to do beyond describing the data (for example, counts and pagination), and shall keep provider content separate from the package's own fields.
- Results carry citation metadata (IDs, URLs, titles) taken from the API response, never constructed or guessed, so clients can ground and verify answers.
- Results are bounded: page sizes default to 25 (`aiera_mcp/config.py`), API calls have a timeout, and an over-large result is paginated or compacted by the API, not cut mid-record by the package.

### Errors

- Errors returned to clients say what went wrong in terms a model can act on (a bad argument, no results, an upstream failure). They don't include stack traces, credentials, request headers, internal URLs or raw upstream error bodies.

### Changes

- A change to a tool's name, schema, description, annotations, instructions or result shape goes through a reviewed pull request that says what clients will see differently (Testing Policy).

## Current State

| Area | State |
| --- | --- |
| Annotations | Every registry entry declares `read_only`, `destructive` and `open_world` as booleans, and the server sets the three MCP hints explicitly (`aiera_mcp/server.py:101-112`). Tested in `tests/unit/test_tool_annotations.py`: only the two readership tools are not read-only, and only web search is open-world |
| Readership tools | `report_research_usage` and `report_sales_commentary_usage` (`aiera_mcp/tools/registry.py:456`, `:489`) |
| Strict arguments | `StrictArgsMixin` (`aiera_mcp/tools/common/models.py:33`) is applied to four argument models so far (find research, find sales commentary, search research, search sales commentary). Other models ignore unknown keys, Pydantic's default |
| Descriptions | Generated from Args model docstrings (`aiera_mcp/tools/registry.py:652-658`); CLAUDE.md "Docstrings" sets the writing rules |
| Model calls | None in this package; response compaction is done by the Aiera API when `compact=true` |
| Gaps to enforce | `StrictArgsMixin` on every argument model; declared length and size bounds on free-text and list arguments; property-based tests of coercion |

## Exceptions

An exception shall be approved by the Security Delegate, recorded in the pull request with its reason and a follow-up ticket, and listed under Current State until it is closed.

## Violations and Enforcement

Reviewers shall not approve a new tool or a tool change that breaks this policy. A tool that does more than it declares is a security finding and is reported to Aiera privately, not in a public issue.

## Document History

| Version | Date | Description | Written by | Approved by |
| --- | --- | --- | --- | --- |
| 0.1.0 | 12/09/2026 | Draft for review | Kyle Root | Pending |
