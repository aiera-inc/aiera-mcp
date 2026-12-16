#!/usr/bin/env python3

"""SEC filing tools for Aiera MCP."""

import logging

from ..base import get_http_client, make_aiera_request
from ..common.batch import missing_ids, not_found_message
from ..common.models import is_compacted_response
from ... import get_api_key
from .models import (
    FindFilingsArgs,
    GetFilingArgs,
    FindFilingsResponse,
    GetFilingResponse,
)

# Setup logging
logger = logging.getLogger(__name__)


async def find_filings(args: FindFilingsArgs) -> FindFilingsResponse:
    """Find SEC filings, filtered by a date range, and one of the following: ticker(s), watchlist, index, sector, or subsector; and (optionally) by a form number.

    RECOMMENDED: It is highly recommended to include at least one parameter that identifies equity(s), such as bloomberg_ticker, watchlist_id, index_id, sector_id, or subsector_id.
    """
    logger.info("tool called: find_filings")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-filings",
        api_key=api_key,
        params=params,
    )

    response = FindFilingsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_filing(args: GetFilingArgs) -> GetFilingResponse:
    """Retrieve one or more SEC filings, including a summary and other metadata.

    Args:
        args: The filing id(s) to retrieve and the usual transport options.

    Returns:
        The find-filings response for the requested ids. ``error`` is set when none
        was found; ``not_found`` lists the ids that returned nothing when some were.
    """
    logger.info("tool called: get_filing")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    ids = args.requested_ids()
    params = args.model_dump(exclude_none=True)
    params.pop("filing_id", None)
    params.pop("filing_ids", None)
    params["filing_ids"] = ",".join(ids)
    params["include_content"] = "true"

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-filings",
        api_key=api_key,
        params=params,
    )

    response = GetFilingResponse.model_validate(raw_response)

    # Check if the requested filing was found. Skip when the body was compacted:
    # a compacted response carries a summary/preserved shape (no `data` key), so
    # the not-found heuristic would misfire on a filing that WAS found.
    if not is_compacted_response(raw_response):
        response_data = response.response or {}
        data = response_data.get("data", []) if isinstance(response_data, dict) else []
        if not data:
            response.error = not_found_message(
                "Filing", "filing_id", ids, "find_filings or search_filings"
            )
        elif len(ids) > 1:
            response.not_found = missing_ids(ids, data, ("filing_id",))

    if args.exclude_instructions:
        response.instructions = []
    return response
