#!/usr/bin/env python3

"""Company document tools for Aiera MCP."""

import logging

from .models import (
    FindCompanyDocsArgs,
    GetCompanyDocArgs,
    GetCompanyDocCategoriesArgs,
    GetCompanyDocKeywordsArgs,
    FindCompanyDocsResponse,
    GetCompanyDocResponse,
    GetCompanyDocCategoriesResponse,
    GetCompanyDocKeywordsResponse,
)
from ..base import get_http_client, make_aiera_request
from ..common.batch import missing_ids, not_found_message
from ..common.models import is_compacted_response
from ... import get_api_key

# Setup logging
logger = logging.getLogger(__name__)


async def find_company_docs(args: FindCompanyDocsArgs) -> FindCompanyDocsResponse:
    """Find company-published documents (press releases, annual reports, earnings releases, etc.) filtered by date range and optional company/document filters.

    IMPORTANT: When users request specific document types (e.g., 'press releases', 'annual reports'), ALWAYS use the 'categories' parameter to filter by document type.
    Example: 'Find all press releases from Apple in Q1 2024' should use categories='press_release' with bloomberg_ticker='AAPL:US'.

    REQUIRED: include at least one parameter that identifies equity(s) (bloomberg_ticker, watchlist_id, index_id, sector_id, or subsector_id) or explicit company_doc_ids. The API rejects unscoped calls. For cross-company topic discovery use search_company_docs.
    """
    logger.info("tool called: find_company_docs")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-company-docs",
        api_key=api_key,
        params=params,
    )

    response = FindCompanyDocsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_company_doc(args: GetCompanyDocArgs) -> GetCompanyDocResponse:
    """Retrieve one or more company documents, including a summary and other metadata.

    Args:
        args: The company document id(s) to retrieve and the usual transport options.

    Returns:
        The find-company-docs response for the requested ids. ``error`` is set when
        none was found; ``not_found`` lists the ids that returned nothing when some
        were.
    """
    logger.info("tool called: get_company_doc")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    ids = args.requested_ids()
    params = args.model_dump(exclude_none=True)
    params.pop("company_doc_id", None)
    params.pop("company_doc_ids", None)
    params["company_doc_ids"] = ",".join(ids)
    params["include_content"] = "true"

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-company-docs",
        api_key=api_key,
        params=params,
    )

    response = GetCompanyDocResponse.model_validate(raw_response)

    # Check which requested documents came back. Skip when the body was compacted:
    # a compacted response carries a summary/preserved shape (no `data` key).
    if not is_compacted_response(raw_response):
        response_data = response.response or {}
        data = response_data.get("data", []) if isinstance(response_data, dict) else []
        if not data:
            response.error = not_found_message(
                "Company document", "company_doc_id", ids, "find_company_docs"
            )
        elif len(ids) > 1:
            response.not_found = missing_ids(ids, data, ("company_doc_id",))

    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_company_doc_categories(
    args: GetCompanyDocCategoriesArgs,
) -> GetCompanyDocCategoriesResponse:
    """Retrieve document categories within a company or sector scope (a scoping filter is required)."""
    logger.info("tool called: get_company_doc_categories")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-company-doc-categories",
        api_key=api_key,
        params=params,
    )

    response = GetCompanyDocCategoriesResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_company_doc_keywords(
    args: GetCompanyDocKeywordsArgs,
) -> GetCompanyDocKeywordsResponse:
    """Retrieve document keywords within a company or sector scope (a scoping filter is required)."""
    logger.info("tool called: get_company_doc_keywords")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-company-doc-keywords",
        api_key=api_key,
        params=params,
    )

    response = GetCompanyDocKeywordsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response
