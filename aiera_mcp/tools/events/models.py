#!/usr/bin/env python3

"""Events domain models for Aiera MCP."""

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    field_serializer,
    model_validator,
)
from typing import Optional, Any, Union, List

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
        "conference_id",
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
        "conference_id",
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


class EventTypeMixin(BaseModel):
    """Mixin for models with event_type field."""

    @field_validator("event_type", mode="before", check_fields=False)
    @classmethod
    def validate_event_type_correction(cls, v):
        """Automatically correct event type format."""
        if v is None:
            return v
        from ..utils import correct_event_type

        return correct_event_type(v)


# Parameter models (extracted from params.py)
class FindEventsArgs(BaseToolArgs, BloombergTickerMixin, EventTypeMixin):
    """Search for corporate events including earnings calls, investor presentations, shareholder meetings, and more. Search across all companies by date range, or filter by specific companies using bloomberg_ticker, watchlists, indexes, sectors, or subsectors.

    RETURNS METADATA AND SUMMARIES ONLY — NOT full transcripts. To retrieve actual transcript text, call get_event with the event_id from these results. Never summarize a document from metadata alone; always retrieve full content first. The workflow is: find_events → identify the event → get_event(event_id=...) → summarize from the transcript. For keyword-level search across many events, use search_transcripts instead.

    EVENT TYPE MAPPING - CRITICAL:
    - "earnings calls" or "earnings" → use event_type='earnings' (ONE call)
    - "conference calls" or "presentations" → use event_type='presentation' (ONE call)
    - "investor meetings" → use event_type='investor_meeting' (ONE call)
    - "shareholder meetings" → use event_type='shareholder_meeting' (ONE call)
    - "conference calls AND meetings" → make TWO separate calls: first with event_type='presentation', then with event_type='investor_meeting', and combine the results
    - "all events" or "any type of event" → make MULTIPLE calls for each event_type you want to include and combine results

    MULTIPLE EVENT TYPES: This tool only accepts ONE event_type per call. To search multiple event types, you MUST make separate calls for each event_type and combine the results yourself.

    MULTIPLE COMPANIES: To find events for multiple companies, pass bloomberg_ticker as a single comma-separated string (e.g. "AAPL:US,MSFT:US,GOOGL:US") in one call — do not make per-company calls.

    GOVERNMENT / REGULATORY ENTITIES (Fed, FOMC, SEC, ECB, etc.):
    - These entities have no bloomberg_ticker. Do NOT try to search them by ticker.
    - Resolve them first with find_equities(search="Federal Reserve"), then pass the resulting equity_id (or list of ids) here via the equity_ids parameter.
    - Their events are stored as event_type='presentation' (speeches, testimony, press conferences), NOT 'earnings'. You MUST pass event_type='presentation' for these entities — the default of 'earnings' returns zero results.
    - Individual officials (e.g. "Waller", "Powell", "Warsh") do not have their own entities — their remarks appear in the parent institution's event titles. Combine equity_ids=<Fed> with search="<name>" (and event_type='presentation') to surface those events.

    This tool provides access to a comprehensive database of corporate events with transcripts and summaries.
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

    start_date: str = Field(
        description="Start date in ISO format (YYYY-MM-DD). All dates are in Eastern Time (ET). Required to define the search period.",
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    )

    end_date: str = Field(
        description="End date in ISO format (YYYY-MM-DD). All dates are in Eastern Time (ET). Required to define the search period.",
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    )

    search: Optional[str] = Field(
        default=None,
        description="Search term to filter events by title.",
    )

    bloomberg_ticker: Optional[str] = Field(
        default=None,
        description="Optional: Bloomberg ticker(s) to filter by specific companies in format 'TICKER:COUNTRY' (e.g., 'AAPL:US'). For multiple tickers, use comma-separated list without spaces (e.g., 'AAPL:US,MSFT:US,GOOGL:US'). Defaults to ':US' if country code omitted. Leave empty to search across all companies.",
    )

    include_delisted: Optional[bool] = Field(
        default=True,
        description=(
            "Whether ticker/ISIN/RIC/permid filters may resolve to delisted or inactive "
            "equities (acquired, taken private, merged). Defaults to true: a company's "
            "historical events remain available after it is delisted, so e.g. "
            "bloomberg_ticker='APHA:CN' still finds Aphria's 2019 earnings calls. Set to "
            "false only to restrict results to currently listed companies."
        ),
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

    conference_id: Optional[Union[int, str]] = Field(
        default=None,
        description="ID of a specific conference. Use find_conferences to find valid IDs.",
    )

    equity_ids: Optional[Union[str, List[Union[int, str]]]] = Field(
        default=None,
        description=(
            "Aiera equity_id values — a list (e.g. [24829, 25164]) or a comma-separated "
            "string (e.g. '24829,25164'); both shapes work. USE THIS for entities that have "
            "no bloomberg_ticker — most importantly government/regulatory entities (Federal "
            "Reserve, SEC, ECB, etc.) surfaced via find_equities. When supplied, this REPLACES "
            "the identifier filters: bloomberg_ticker/isin/permid/ric are ignored. The grouping "
            "filters (watchlist_id/index_id/sector_id/subsector_id) still apply and narrow the "
            "ids given, like every other combination of company filters (they are ANDed; a "
            "combination that matches no company returns zero events). Like the ticker path, it "
            "ROLLS UP to the company — passing one listing's equity_id also returns events for "
            "that company's other active listings. (Entities with no company_id — e.g. some "
            "government/regulatory bodies — match only the exact ids given.)"
        ),
    )

    company_type: Optional[str] = Field(
        default=None,
        description=(
            "Filter events by the participating company's company_type. "
            "Valid values: 'corporate' (public/private companies), "
            "'government' (Treasury, government agencies, etc.), "
            "'regulatory' (Federal Reserve, SEC, CFTC, FCA, etc.). Omit to include ALL types (the default). "
            "This is a narrowing filter only — government/regulatory events are already "
            "included in default results; use it to restrict results to a given type, or "
            "pass equity_ids to target a specific entity."
        ),
    )

    event_type: str = Field(
        default="earnings",
        description="Type of event to search for. ONLY ONE type per call - to search multiple types, make separate calls. Options: 'earnings' (quarterly earnings calls with Q&A), 'presentation' (investor conferences, company presentations at events - use this for 'conference calls'), 'investor_meeting' (investor day events, one-on-one meetings - use this for 'investor meetings'), 'shareholder_meeting' (annual/special shareholder meetings), 'special_situation' (M&A announcements, other corporate actions). Example: for 'conference calls AND meetings', make TWO calls: one with event_type='presentation' and one with event_type='investor_meeting'. Defaults to 'earnings'.",
    )

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )

    @field_validator("event_type")
    @classmethod
    def validate_event_type_values(cls, v):
        """Validate event_type against allowed values."""
        valid_types = [
            "earnings",
            "presentation",
            "shareholder_meeting",
            "investor_meeting",
            "special_situation",
        ]
        if v not in valid_types:
            raise ValueError(f"event_type must be one of: {', '.join(valid_types)}")
        return v

    @field_validator("company_type")
    @classmethod
    def validate_company_type_values(cls, v):
        if v is None:
            return v
        valid = ("corporate", "government", "regulatory")
        if v not in valid:
            raise ValueError(f"company_type must be one of: {', '.join(valid)}")
        return v

    @field_validator("equity_ids", mode="before")
    @classmethod
    def validate_equity_ids(cls, v):
        # None / "" mean "not provided" -> omit the filter entirely.
        if v is None:
            return None
        was_collection = isinstance(v, (list, tuple))
        if was_collection:
            v = ",".join(str(x) for x in v)
        s = str(v).strip()
        if s == "" and not was_collection:
            return None
        parts = [p.strip() for p in s.split(",") if p.strip()]
        if not parts:
            # e.g. equity_ids="," or [] — the caller intended a filter but gave no IDs.
            # Do NOT collapse to "" (the backend reads "" as "no filter" and returns
            # every event in the window). Fail loudly instead.
            raise ValueError(
                "equity_ids was provided but contained no valid IDs — pass at least one "
                "integer equity_id, or omit the parameter entirely."
            )
        for p in parts:
            try:
                int(p)
            except ValueError:
                raise ValueError(
                    f"equity_ids must be integer equity_id values, got: {p!r}"
                )
        return ",".join(parts)


# Parameter models (extracted from params.py)
class FindConferencesArgs(BaseToolArgs, BloombergTickerMixin, EventTypeMixin):
    """Find investor/industry conferences by date range, and optionally by hosting company
    (bloomberg_ticker) or event type.

    WHEN TO USE: use this for multi-company conference events (industry conferences,
    broker-hosted summits). For a single company's own events (earnings calls,
    presentations, shareholder meetings), use find_events instead.

    Covers both upcoming and historical conferences.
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

    search: Optional[str] = Field(
        default=None,
        description="Search term to filter conferences by title.",
    )

    start_date: str = Field(
        description="Start date in ISO format (YYYY-MM-DD). All dates are in Eastern Time (ET). Required to define the search period.",
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    )

    end_date: str = Field(
        description="End date in ISO format (YYYY-MM-DD). All dates are in Eastern Time (ET). Required to define the search period.",
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    )

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )


class GetEventArgs(BaseToolArgs, CompactArgsMixin):
    """Get detailed information about a specific event including the full transcript.

    RESPONSE SIZE WARNING: This tool returns large text content. The transcript field can contain
    thousands of words for earnings calls and presentations. Consider using search_transcripts
    for targeted content extraction instead of reading full transcripts.

    WHEN TO USE:
    - Use this when you need the complete transcript text
    - Use this when you need full event metadata and summary
    - For finding specific quotes or topics, prefer search_transcripts instead

    LIMITATIONS:
    - Transcripts are not available for future events
    - For broad keyword search across many events, use search_transcripts instead.

    BATCH: Pass one id as event_id, or up to 10 ids as event_ids (a list or a comma-separated
    string) to retrieve several events in one call. Each event is an item in response.data, and
    ids that returned nothing are listed in not_found.

    WORKFLOW: Use find_events first to obtain valid event_ids.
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

    event_id: Optional[Union[str, int]] = Field(
        default=None,
        description="Unique identifier for one event. Obtain event_id from find_events or search_transcripts results. Example: '12345'. Either event_id or event_ids is required.",
    )

    event_ids: Optional[Union[str, List[Union[str, int]]]] = Field(
        default=None,
        description=f"Up to {MAX_BATCH_IDS} event identifiers to retrieve in one call, as a list or a comma-separated string. Example: [12345, 67890]. Either event_id or event_ids is required.",
    )

    @field_validator("event_id", mode="before")
    @classmethod
    def coerce_event_id_to_str(cls, v):
        """Accept both string and int event IDs."""
        if v is not None:
            return str(v)
        return v

    @field_validator("event_ids", mode="before")
    @classmethod
    def coerce_event_ids(cls, v):
        """Accept a list or a comma-separated string of string or int event IDs."""
        return join_ids(v, "event_ids")

    @model_validator(mode="after")
    def validate_requested_ids(self):
        """Require at least one id and no more than MAX_BATCH_IDS distinct ids."""
        self.requested_ids()
        return self

    def requested_ids(self) -> List[str]:
        """Return the distinct event ids requested, singular argument first.

        Returns:
            The ids as strings, in the order given.
        """
        return merge_requested_ids([self.event_id, self.event_ids], "event_ids")


class GetUpcomingEventsArgs(BaseToolArgs, BloombergTickerMixin):
    """Get confirmed and estimated upcoming events within a date range. Requires one of the following: bloomberg_ticker (comma-separated string), watchlist_id, index_id, sector_id, or subsector_id.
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

    start_date: str = Field(
        description="Start date in ISO format (YYYY-MM-DD). All dates are in Eastern Time (ET).",
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    )

    end_date: str = Field(
        description="End date in ISO format (YYYY-MM-DD). All dates are in Eastern Time (ET).",
        pattern=r"^\d{4}-\d{2}-\d{2}$",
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


# Response models - pass through API response structure
class FindEventsResponse(BaseAieraResponse):
    """Response for find_events tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class FindConferencesResponse(BaseAieraResponse):
    """Response for find_conferences tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetEventResponse(BatchLookupResponse):
    """Response for get_event tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetUpcomingEventsResponse(BaseAieraResponse):
    """Response for get_upcoming_events tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")
