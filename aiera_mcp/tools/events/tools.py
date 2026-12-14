#!/usr/bin/env python3

"""Event tools for Aiera MCP."""

import logging

from .models import (
    FindEventsArgs,
    FindConferencesArgs,
    GetEventArgs,
    GetUpcomingEventsArgs,
    FindEventsResponse,
    FindConferencesResponse,
    GetEventResponse,
    GetUpcomingEventsResponse,
)
from ..base import get_http_client, make_aiera_request
from ..common.batch import missing_ids, not_found_message
from ..common.models import is_compacted_response
from ... import get_api_key

# Setup logging
logger = logging.getLogger(__name__)


async def find_events(args: FindEventsArgs) -> FindEventsResponse:
    """Find events, filtered by a date range, and (optionally) ticker(s), watchlist, index, sector, or subsector; or event type(s).

    RECOMMENDED: It is highly recommended to include at least one parameter that identifies equity(s), such as bloomberg_ticker, watchlist_id, index_id, sector_id, or subsector_id.
    """
    logger.info("tool called: find_events")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)
    params["include_transcripts"] = "false"

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-events",
        api_key=api_key,
        params=params,
    )

    response = FindEventsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def find_conferences(args: FindConferencesArgs) -> FindConferencesResponse:
    """Find conferences, filtered by a date range."""
    logger.info("tool called: find_conferences")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-conferences",
        api_key=api_key,
        params=params,
    )

    response = FindConferencesResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_event(args: GetEventArgs) -> GetEventResponse:
    """Retrieve one or more events, including the summary, transcript, and other metadata.

    Args:
        args: The event id(s) to retrieve and the usual transport options.

    Returns:
        The find-events response for the requested ids. ``error`` is set when none
        was found; ``not_found`` lists the ids that returned nothing when some were.
    """
    logger.info("tool called: get_event")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    ids = args.requested_ids()
    params = args.model_dump(exclude_none=True)
    params.pop("event_id", None)
    params.pop("event_ids", None)
    params["event_ids"] = ",".join(ids)
    params["include_transcripts"] = "true"

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-events",
        api_key=api_key,
        params=params,
    )

    response = GetEventResponse.model_validate(raw_response)

    # Check if the requested event was found. Skip when the body was compacted:
    # a compacted response carries a summary/preserved shape (no `data` key), so
    # the not-found heuristic would misfire on an event that WAS found.
    if not is_compacted_response(raw_response):
        response_data = response.response or {}
        data = response_data.get("data", []) if isinstance(response_data, dict) else []
        if not data:
            response.error = not_found_message(
                "Event", "event_id", ids, "find_events or search_transcripts"
            )
        elif len(ids) > 1:
            response.not_found = missing_ids(ids, data, ("event_id",))

    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_upcoming_events(args: GetUpcomingEventsArgs) -> GetUpcomingEventsResponse:
    """Retrieve confirmed and estimated upcoming events, filtered by a date range, and one of the following: ticker(s), watchlist, index, sector, or subsector."""
    logger.info("tool called: get_upcoming_events")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/estimated-and-upcoming-events",
        api_key=api_key,
        params=params,
    )

    response = GetUpcomingEventsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response
