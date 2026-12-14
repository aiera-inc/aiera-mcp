#!/usr/bin/env python3

"""Third Bridge event tools for Aiera MCP."""

import logging

from .models import (
    FindThirdBridgeEventsArgs,
    GetThirdBridgeEventArgs,
    FindThirdBridgeEventsResponse,
    GetThirdBridgeEventResponse,
)
from ..base import get_http_client, make_aiera_request
from ..common.batch import missing_ids, not_found_message
from ..common.models import is_compacted_response
from ... import get_api_key

# Setup logging
logger = logging.getLogger(__name__)


async def find_third_bridge_events(
    args: FindThirdBridgeEventsArgs,
) -> FindThirdBridgeEventsResponse:
    """Find expert insight events from Third Bridge, filtering by a date range and (optionally) by ticker, index, watchlist, sector, or subsector.

    RECOMMENDED: It is highly recommended to include at least one parameter that identifies equity(s), such as bloomberg_ticker, watchlist_id, index_id, sector_id, or subsector_id.
    """
    logger.info("tool called: find_third_bridge_events")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)
    params["include_transcripts"] = "false"

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-third-bridge",
        api_key=api_key,
        params=params,
    )

    response = FindThirdBridgeEventsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_third_bridge_event(
    args: GetThirdBridgeEventArgs,
) -> GetThirdBridgeEventResponse:
    """Retrieve one or more Third Bridge expert insight events, with agenda, insights and transcript.

    Args:
        args: The Third Bridge and/or Aiera event id(s) to retrieve and the usual
            transport options.

    Returns:
        The find-third-bridge response for the requested ids. ``error`` is set when
        none was found; ``not_found`` lists the ids that returned nothing when some
        were.
    """
    logger.info("tool called: get_third_bridge_event")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    thirdbridge_ids = args.requested_thirdbridge_ids()
    aiera_ids = args.requested_aiera_ids()
    ids = args.requested_ids()

    params = args.model_dump(exclude_none=True, by_alias=True)
    for key in (
        "event_id",
        "event_ids",
        "thirdbridge_event_ids",
        "aiera_event_id",
        "aiera_event_ids",
    ):
        params.pop(key, None)
    if thirdbridge_ids:
        params["event_ids"] = ",".join(thirdbridge_ids)
    if aiera_ids:
        params["aiera_event_ids"] = ",".join(aiera_ids)
    params["include_transcripts"] = "true"

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-third-bridge",
        api_key=api_key,
        params=params,
    )

    response = GetThirdBridgeEventResponse.model_validate(raw_response)

    # Check which requested events came back. Skip when the body was compacted:
    # a compacted response carries a summary/preserved shape (no `data` key).
    if not is_compacted_response(raw_response):
        response_data = response.response or {}
        data = response_data.get("data", []) if isinstance(response_data, dict) else []
        if not data:
            response.error = not_found_message(
                "Third Bridge event",
                "thirdbridge_event_id or aiera_event_id",
                ids,
                "find_third_bridge_events or search_thirdbridge",
            )
        elif len(ids) > 1:
            # An item carries both ids, so either kind of requested id can be matched.
            response.not_found = missing_ids(ids, data, ("event_id", "aiera_event_id"))

    if args.exclude_instructions:
        response.instructions = []
    return response
