#!/usr/bin/env python3

"""Third Bridge domain models for Aiera MCP."""

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    field_serializer,
    model_validator,
)
from typing import List, Optional, Any, Union

from ..common.batch import MAX_BATCH_IDS, join_ids, merge_requested_ids
from ..common.models import BaseAieraResponse, BatchLookupResponse, CompactArgsMixin


# Mixins for validation (extracted from original params.py)
class BaseToolArgs(BaseModel):
    """Base class for all Aiera MCP tool arguments with common serializers."""

    @field_validator(
        "watchlist_id",
        "index_id",
        "sector_id",
        "subsector_id",
        "page",
        "page_size",
        mode="before",
        check_fields=False,
    )
    @classmethod
    def validate_numeric_fields(cls, v):
        """Accept both integers and string representations of integers."""
        if v is None:
            return None
        if isinstance(v, str):
            try:
                return int(v)
            except ValueError:
                raise ValueError(f"Cannot convert '{v}' to integer")
        return v

    @field_serializer(
        "watchlist_id",
        "index_id",
        "sector_id",
        "subsector_id",
        "page",
        "page_size",
        when_used="always",
        check_fields=False,
    )
    def serialize_numeric_fields(self, value: Any) -> str:
        """Convert numeric fields to strings for API requests."""
        if value is None:
            return None
        return str(value)


class BloombergTickerMixin(BaseModel):
    """Mixin for models with bloomberg_ticker field."""

    @field_validator("bloomberg_ticker", mode="before", check_fields=False)
    @classmethod
    def validate_bloomberg_ticker(cls, v):
        """Automatically correct Bloomberg ticker format."""
        if v is None:
            return v
        from ..utils import correct_bloomberg_ticker

        return correct_bloomberg_ticker(v)


# Parameter models (extracted from params.py)
class FindThirdBridgeEventsArgs(BaseToolArgs, BloombergTickerMixin):
    """Find expert insight events from Third Bridge filtered by date range and optional filters.

    ABOUT THIRD BRIDGE: Third Bridge provides expert network insights - interviews and forums
    with industry experts, former executives, and specialists who provide unique perspectives
    on companies, industries, and market trends. These are NOT earnings calls but expert interviews.

    RETURNS METADATA AND SUMMARIES ONLY — NOT full transcripts. To retrieve full interview content, call get_third_bridge_event with the event_id from these results. For keyword-level search across many interviews, use search_thirdbridge instead.

    ORDERING: results are newest-first by call_date (the same convention as find_events), so "the most recent" call is the first item on page 1. Still read call_date rather than assuming it when the user asks about a specific period.

    OPEN-ENDED QUERIES: For queries with no user-specified time period, OMIT start_date and end_date. Third Bridge content is valuable across its full historical corpus — only apply date filters when the user explicitly requests a specific time window.

    WHEN TO USE: Use this when you need expert/industry perspectives rather than official company communications.
    For official company events (earnings calls, presentations), use find_events instead.

    For multiple companies, pass bloomberg_ticker as a single comma-separated string (e.g. "AAPL:US,MSFT:US") in one call.
    """

    self_identification: Optional[str] = Field(
        default=None,
        description="Optional self-identification string for the user/session making the request. Used for tracking and analytics purposes.",
    )

    include_base_instructions: Optional[bool] = Field(
        default=True,
        description="Whether or not to include initial critical instructions in the API response. This only needs to be done once per session.",
    )

    exclude_instructions: Optional[bool] = Field(
        default=False,
        description="Whether to exclude all instructions from the tool response.",
    )

    start_date: Optional[str] = Field(
        default=None,
        description="Start date in ISO format (YYYY-MM-DD). All dates are in Eastern Time (ET). For open-ended queries (no user-specified time period), OMIT this field to search the full historical corpus — do not default to a narrow window.",
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    )

    end_date: Optional[str] = Field(
        default=None,
        description="End date in ISO format (YYYY-MM-DD). All dates are in Eastern Time (ET). For open-ended queries (no user-specified time period), OMIT this field.",
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    )

    search: Optional[str] = Field(
        default=None,
        description="Search term to filter by title or description.",
    )

    bloomberg_ticker: Optional[str] = Field(
        default=None,
        description="Bloomberg ticker(s) in format 'TICKER:COUNTRY' (e.g., 'AAPL:US'). For multiple tickers, use comma-separated list without spaces.",
    )

    watchlist_id: Optional[Union[int, str]] = Field(
        default=None,
        description="ID of a specific watchlist. Use get_available_watchlists to find valid IDs.",
    )

    index_id: Optional[Union[int, str]] = Field(
        default=None,
        description="ID of a specific index. Use get_available_indexes to find valid IDs.",
    )

    sector_id: Optional[Union[int, str]] = Field(
        default=None,
        description="ID of a specific sector. Use get_sectors_and_subsectors to find valid IDs.",
    )

    subsector_id: Optional[Union[int, str]] = Field(
        default=None,
        description="ID of a specific subsector. Use get_sectors_and_subsectors to find valid IDs.",
    )

    content_type: Optional[str] = Field(
        default=None,
        description="Filter by content type. Options: 'FORUM', 'PRIMER', 'COMMUNITY'.",
    )

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )


class GetThirdBridgeEventArgs(BaseToolArgs, CompactArgsMixin):
    """Get detailed information about a specific Third Bridge expert insight event.

    ABOUT THIRD BRIDGE: Third Bridge provides expert network insights - interviews and forums
    with industry experts, former executives, and specialists who provide unique perspectives
    on companies, industries, and market trends.

    RESPONSE SIZE WARNING: This tool returns full transcript content from expert interviews,
    which can be extensive. The response includes agenda, key insights, and complete transcripts.

    WHEN TO USE:
    - Use this when you need complete expert interview content
    - Use this for full context on expert insights and analysis
    - For finding specific topics across multiple events, use find_third_bridge_events with filtering

    BATCH: Pass one id as thirdbridge_event_id or aiera_event_id, or up to 10 ids in total as
    thirdbridge_event_ids and/or aiera_event_ids (each a list or a comma-separated string) to
    retrieve several events in one call. Each event is an item in response.data, and ids that
    returned nothing are listed in not_found.

    WORKFLOW / WHICH ID TO PASS:
    - If the previous tool was ``find_third_bridge_events``: pass its ``event_id`` field as
      ``thirdbridge_event_id`` (e.g. ``thirdbridge_event_id="9c73e90f758aeb839236cc555b80de86"``).
      Note that ``find_third_bridge_events`` items ALSO contain ``aiera_event_id`` — both
      identifiers refer to the same event, but ``thirdbridge_event_id`` is preferred here
      because it's the provider's canonical id.
    - If the previous tool was ``search_thirdbridge``: pass its ``aiera_event_id`` field as
      ``aiera_event_id`` (integer). ``search_thirdbridge`` doesn't surface the Third-Bridge id.
    - At least one id of either kind is required. Passing both kinds for the same event is
      redundant; passing no id at all is an error.
    """

    self_identification: Optional[str] = Field(
        default=None,
        description="Optional self-identification string for the user/session making the request. Used for tracking and analytics purposes.",
    )

    include_base_instructions: Optional[bool] = Field(
        default=True,
        description="Whether or not to include initial critical instructions in the API response. This only needs to be done once per session.",
    )

    exclude_instructions: Optional[bool] = Field(
        default=False,
        description="Whether to exclude all instructions from the tool response.",
    )

    thirdbridge_event_id: Optional[str] = Field(
        default=None,
        serialization_alias="event_id",  # Serialize to API as "event_id"
        description=(
            "Third Bridge's canonical event identifier (hex string). PREFERRED when coming from "
            "find_third_bridge_events — use its ``event_id`` field verbatim. "
            "Example: 'thirdbridge_event_id=\"9c73e90f758aeb839236cc555b80de86\"'. "
            "At least one of thirdbridge_event_id / aiera_event_id is required; passing both is redundant."
        ),
    )

    aiera_event_id: Optional[Union[int, str]] = Field(
        default=None,
        description=(
            "Aiera event ID (scheduled_audio_call_id, integer). Use ONLY when coming from "
            "search_thirdbridge (which returns aiera_event_id but not the Third-Bridge id). "
            "If you have a thirdbridge_event_id from find_third_bridge_events, pass THAT instead. "
            "At least one of thirdbridge_event_id / aiera_event_id is required; passing both is redundant."
        ),
    )

    thirdbridge_event_ids: Optional[Union[str, List[str]]] = Field(
        default=None,
        description=(
            f"Up to {MAX_BATCH_IDS} Third Bridge event identifiers (hex strings) to retrieve in one "
            "call, as a list or a comma-separated string. Counted together with aiera_event_ids "
            "against the per-call limit."
        ),
    )

    aiera_event_ids: Optional[Union[str, List[Union[int, str]]]] = Field(
        default=None,
        description=(
            f"Up to {MAX_BATCH_IDS} Aiera event IDs (integers) to retrieve in one call, as a list "
            "or a comma-separated string. Counted together with thirdbridge_event_ids against the "
            "per-call limit."
        ),
    )

    @field_validator("thirdbridge_event_ids", mode="before")
    @classmethod
    def coerce_thirdbridge_event_ids(cls, v):
        """Accept a list or a comma-separated string of Third Bridge event IDs."""
        return join_ids(v, "thirdbridge_event_ids")

    @field_validator("aiera_event_ids", mode="before")
    @classmethod
    def coerce_aiera_event_ids(cls, v):
        """Accept a list or a comma-separated string of string or int Aiera event IDs."""
        return join_ids(v, "aiera_event_ids")

    @model_validator(mode="after")
    def validate_at_least_one_id(self):
        """Require at least one id of either kind and no more than MAX_BATCH_IDS in total."""
        if not self.requested_ids():
            raise ValueError(
                "At least one of 'thirdbridge_event_id', 'thirdbridge_event_ids', "
                "'aiera_event_id' or 'aiera_event_ids' must be provided."
            )
        return self

    def requested_thirdbridge_ids(self) -> List[str]:
        """Return the distinct Third Bridge event ids requested, singular argument first.

        Returns:
            The ids as strings, in the order given.
        """
        return merge_requested_ids(
            [self.thirdbridge_event_id, self.thirdbridge_event_ids],
            "thirdbridge_event_ids",
            require=False,
        )

    def requested_aiera_ids(self) -> List[str]:
        """Return the distinct Aiera event ids requested, singular argument first.

        Returns:
            The ids as strings, in the order given.
        """
        return merge_requested_ids(
            [self.aiera_event_id, self.aiera_event_ids],
            "aiera_event_ids",
            require=False,
        )

    def requested_ids(self) -> List[str]:
        """Return every id requested, Third Bridge ids first, bounded by MAX_BATCH_IDS.

        Returns:
            The distinct ids as strings.

        Raises:
            ValueError: When the two kinds together exceed MAX_BATCH_IDS.
        """
        return merge_requested_ids(
            [self.requested_thirdbridge_ids(), self.requested_aiera_ids()],
            "thirdbridge_event_ids and aiera_event_ids",
            require=False,
        )


# Response models - pass through API response structure
class FindThirdBridgeEventsResponse(BaseAieraResponse):
    """Response for find_third_bridge_events tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetThirdBridgeEventResponse(BatchLookupResponse):
    """Response for get_third_bridge_event tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")
