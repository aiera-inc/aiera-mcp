#!/usr/bin/env python3

"""Equity and company metadata tools for Aiera MCP."""

import logging

from .models import (
    FindEquitiesArgs,
    GetEquitySummariesArgs,
    GetIndexConstituentsArgs,
    GetWatchlistConstituentsArgs,
    GetAvailableWatchlistsArgs,
    GetAvailableIndexesArgs,
    GetSectorsAndSubsectorsArgs,
    GetFinancialsArgs,
    GetRatiosArgs,
    GetKpisAndSegmentsArgs,
    FindEquitiesResponse,
    GetEquitySummariesResponse,
    GetSectorsSubsectorsResponse,
    GetAvailableIndexesResponse,
    GetIndexConstituentsResponse,
    GetAvailableWatchlistsResponse,
    GetWatchlistConstituentsResponse,
    GetFinancialsResponse,
    GetRatiosResponse,
    GetKpisAndSegmentsResponse,
)
from ..base import get_http_client, make_aiera_request
from ... import get_api_key

# Setup logging
logger = logging.getLogger(__name__)


async def find_equities(args: FindEquitiesArgs) -> FindEquitiesResponse:
    """Retrieve equities, filtered by various identifiers, such as ticker, ISIN, or RIC; or by search."""
    logger.info("tool called: find_equities")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)
    params["include_company_metadata"] = "true"

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-equities",
        api_key=api_key,
        params=params,
    )

    response = FindEquitiesResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_sectors_and_subsectors(
    args: GetSectorsAndSubsectorsArgs,
) -> GetSectorsSubsectorsResponse:
    """Retrieve a list of all sectors and subsectors that can be queried."""
    logger.info("tool called: get_sectors_and_subsectors")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-sectors-and-subsectors",
        api_key=api_key,
        params=params,
    )

    return GetSectorsSubsectorsResponse.model_validate(raw_response)


async def get_equity_summaries(
    args: GetEquitySummariesArgs,
) -> GetEquitySummariesResponse:
    """Retrieve detailed summary information about one or more equities, filtered by ticker(s).

    REQUIRED: Must include at least one parameter that identifies equity(s), such as bloomberg_ticker.
    """
    logger.info("tool called: get_equity_summaries")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)
    params["lookback"] = "90"

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/equity-summaries",
        api_key=api_key,
        params=params,
    )

    response = GetEquitySummariesResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_available_indexes(
    args: GetAvailableIndexesArgs,
) -> GetAvailableIndexesResponse:
    """Retrieve the list of available indexes that can be queried."""
    logger.info("tool called: get_available_indexes")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/available-indexes",
        api_key=api_key,
        params=params,
    )

    response = GetAvailableIndexesResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_index_constituents(
    args: GetIndexConstituentsArgs,
) -> GetIndexConstituentsResponse:
    """Retrieve the list of all equities within an index."""
    logger.info("tool called: get_index_constituents")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint=f"/chat-support/index-constituents/{args.index}",
        api_key=api_key,
        params=params,
    )

    return GetIndexConstituentsResponse.model_validate(raw_response)


async def get_available_watchlists(
    args: GetAvailableWatchlistsArgs,
) -> GetAvailableWatchlistsResponse:
    """Retrieve the list of available watchlists that can be queried."""
    logger.info("tool called: get_available_watchlists")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/available-watchlists",
        api_key=api_key,
        params=params,
    )

    response = GetAvailableWatchlistsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_watchlist_constituents(
    args: GetWatchlistConstituentsArgs,
) -> GetWatchlistConstituentsResponse:
    """Retrieve the list of all equities within a watchlist."""
    logger.info("tool called: get_watchlist_constituents")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint=f"/chat-support/watchlist-constituents/{args.watchlist_id}",
        api_key=api_key,
        params=params,
    )

    return GetWatchlistConstituentsResponse.model_validate(raw_response)


async def get_financials(args: GetFinancialsArgs) -> GetFinancialsResponse:
    """Retrieve financial data (income statements, balance sheets, cash flow statements) for a company.

    REQUIRED: Must include at least one parameter that identifies equity(s), such as bloomberg_ticker.

    Each metric's ``citation_information`` names its primary source filing (Aiera ``filing_id``,
    ``accession_number``; as-reported metrics also list their own ``source_documents``), and each
    period's lists every ``source_documents`` entry once. The API builds the filing urls per user.

    Args:
        args: The validated tool arguments.

    Returns:
        The API response, passed through unchanged.
    """
    logger.info("tool called: get_financials")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-financials",
        api_key=api_key,
        params=params,
    )

    response = GetFinancialsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_ratios(args: GetRatiosArgs) -> GetRatiosResponse:
    """Retrieve financial ratios for a company.

    REQUIRED: Must include at least one parameter that identifies equity(s), such as bloomberg_ticker.

    Each ratio's ``citation_information`` names the period's primary source filing (Aiera
    ``filing_id``, ``accession_number``), and each period's lists every ``source_documents`` entry
    once. The API builds the filing urls per user.

    Args:
        args: The validated tool arguments.

    Returns:
        The API response, passed through unchanged.
    """
    logger.info("tool called: get_ratios")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-ratios",
        api_key=api_key,
        params=params,
    )

    response = GetRatiosResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_kpis_and_segments(
    args: GetKpisAndSegmentsArgs,
) -> GetKpisAndSegmentsResponse:
    """Retrieve KPIs and segment information for a company.

    REQUIRED: Must include at least one parameter that identifies equity(s), such as bloomberg_ticker.
    """
    logger.info("tool called: get_kpis_and_segments")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-segments-and-kpis",
        api_key=api_key,
        params=params,
    )

    response = GetKpisAndSegmentsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response
