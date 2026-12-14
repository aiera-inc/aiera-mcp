#!/usr/bin/env python3

"""Equities domain models for Aiera MCP."""

from pydantic import BaseModel, Field, field_validator, field_serializer
from typing import Optional, Any, Union, Literal

from ..common.models import BaseAieraResponse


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
class FindEquitiesArgs(BaseToolArgs, BloombergTickerMixin):
    """Find companies and equities using various identifiers or search. For multiple companies, pass bloomberg_ticker, isin, or ric as a single comma-separated string; or, use a search term. One call handles the full set.

    GOVERNMENT / REGULATORY ENTITIES (Federal Reserve, SEC, ECB, FOMC, etc.):
    - These have no bloomberg_ticker. Find them by name with a plain search, e.g. find_equities(search="Federal Reserve") — the Fed is company_type='regulatory' (equity_id 24829).
    - Optionally narrow by category: company_type='regulatory' (Federal Reserve, SEC, CFTC) or 'government' (Treasury, agencies). This filter can still exclude any entity that lacks a company_id, so for a specific institution a plain search is safest.
    - include_non_tradable is only needed for entities that have no exchange row at all; most government/regulatory entities are returned without it.
    - The result gives an equity_id you can then pass to find_events(equity_ids=...).
    - Individual officials (Powell, Waller, Warsh, etc.) do NOT have their own entities. Find the parent institution first, then search event titles by name.
    """

    self_identification: Optional[str] = Field(
        default=None,
        description="Optional self-identification string for the user/session making the request. Used for tracking and analytics purposes.",
    )

    exclude_instructions: Optional[bool] = Field(
        default=False,
        description="Whether to exclude all instructions from the tool response.",
    )

    bloomberg_ticker: Optional[str] = Field(
        default=None,
        description="Bloomberg ticker(s) in format 'TICKER:COUNTRY' (e.g., 'AAPL:US'). For multiple tickers, use comma-separated list without spaces.",
    )

    isin: Optional[str] = Field(
        default=None,
        description="International Securities Identification Number (ISIN).",
    )

    ric: Optional[str] = Field(
        default=None, description="Reuters Instrument Code (RIC)."
    )

    permid: Optional[str] = Field(
        default=None, description="Refinitiv Permanent Identifier (PermID)."
    )

    search: Optional[str] = Field(
        default=None,
        description="Search term to filter results. Searches within company names or tickers.",
    )

    sector_id: Optional[Union[int, str]] = Field(
        default=None,
        description="ID of a specific sector. Use get_sectors_and_subsectors to find valid IDs.",
    )

    subsector_id: Optional[Union[int, str]] = Field(
        default=None,
        description="ID of a specific subsector. Use get_sectors_and_subsectors to find valid IDs.",
    )

    company_type: Optional[str] = Field(
        default=None,
        description=(
            "Filter by company_type. Valid values: 'corporate' (public/private companies), "
            "'government' (Treasury, government agencies), "
            "'regulatory' (Federal Reserve, SEC, CFTC, FCA). Omit to include ALL types. A narrowing filter only — "
            "government/regulatory entities already appear in default results."
        ),
    )

    include_inactive: Optional[bool] = Field(
        default=False,
        description=(
            "By default only ACTIVE (currently listed) equities are returned. Set to true to "
            "also include delisted / inactive equities: companies that were acquired, taken "
            "private, merged, or otherwise delisted (e.g. Aphria, Hess, Heartland Financial, "
            "CoreLogic). Their historical events, transcripts and filings remain available. "
            "Use this whenever a ticker or name lookup returns nothing for a company that "
            "plausibly existed. Each result carries a `status` field (active, delisted, "
            "inactive, merger, suspended) so you can tell the user the company is no longer listed."
        ),
    )

    include_non_tradable: Optional[bool] = Field(
        default=False,
        description=(
            "Set to true to also include entities that have no exchange row at all. "
            "Most government/regulatory entities (Federal Reserve, SEC, central banks) "
            "already appear in default results, so this flag is only needed for the subset "
            "that has no exchange listing whatsoever. When true, bloomberg_ticker in the "
            "response will be NULL for such entities."
        ),
    )

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )

    @field_validator("company_type")
    @classmethod
    def validate_company_type_values(cls, v):
        if v is None:
            return v
        valid = ("corporate", "government", "regulatory")
        if v not in valid:
            raise ValueError(f"company_type must be one of: {', '.join(valid)}")
        return v


class GetEquitySummariesArgs(BaseToolArgs, BloombergTickerMixin):
    """Retrieve detailed summary(s) about one or more equities, filtered by bloomberg_ticker (comma-separated string).
    Summaries will include past and upcoming events, information about company leadership, recent financials, and within which indices the equity is included.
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

    bloomberg_ticker: str = Field(
        description="Bloomberg ticker(s) in format 'TICKER:COUNTRY' (e.g., 'AAPL:US'). For multiple tickers, use comma-separated list without spaces."
    )


class GetIndexConstituentsArgs(BaseToolArgs):
    """Get all equities that are members of a specific stock market index (e.g. S&P 500).

    WORKFLOW: call get_available_indexes first to resolve the index name into a valid
    index id or short_name, then pass it here. Do not guess index ids.

    Results are paginated (25 per page) — page through to retrieve full membership for
    large indices.
    """

    self_identification: Optional[str] = Field(
        default=None,
        description="Optional self-identification string for the user/session making the request. Used for tracking and analytics purposes.",
    )

    exclude_instructions: Optional[bool] = Field(
        default=False,
        description="Whether to exclude all instructions from the tool response.",
    )

    index: Union[str, int] = Field(
        description="Index identifier (index_id or short_name). Obtain valid values from get_available_indexes. Example: 1 or 'sp500'"
    )

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )


class GetWatchlistConstituentsArgs(BaseToolArgs):
    """Get all equities that are members of a specific watchlist.

    WORKFLOW: call get_available_watchlists first to resolve the watchlist into a valid
    watchlist_id, then pass it here. Do not guess watchlist ids.

    Results are paginated (25 per page) — page through to retrieve full membership.
    """

    self_identification: Optional[str] = Field(
        default=None,
        description="Optional self-identification string for the user/session making the request. Used for tracking and analytics purposes.",
    )

    exclude_instructions: Optional[bool] = Field(
        default=False,
        description="Whether to exclude all instructions from the tool response.",
    )

    watchlist_id: Union[str, int] = Field(
        description="Watchlist identifier (watchlist_id). Obtain valid values from get_available_watchlists. Example: 42"
    )

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )


class GetAvailableWatchlistsArgs(BaseToolArgs):
    """Retrieve all available watchlists with their IDs, names, and descriptions. Used to find valid watchlist IDs for filtering other tools.

    COUNTS: the response states how many watchlists there are in pagination.total_count. When asked how many, report that number; do not count the list yourself.
    """

    self_identification: Optional[str] = Field(
        default=None,
        description="Optional self-identification string for the user/session making the request. Used for tracking and analytics purposes.",
    )

    exclude_instructions: Optional[bool] = Field(
        default=False,
        description="Whether to exclude all instructions from the tool response.",
    )

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )


class GetAvailableIndexesArgs(BaseToolArgs):
    """Retrieve all available stock market indices with their IDs, names, and descriptions. Used to find valid index IDs for filtering other tools.

    COUNTS: the response states how many indices there are in pagination.total_count. When asked how many, report that number; do not count the list yourself.
    """

    self_identification: Optional[str] = Field(
        default=None,
        description="Optional self-identification string for the user/session making the request. Used for tracking and analytics purposes.",
    )

    exclude_instructions: Optional[bool] = Field(
        default=False,
        description="Whether to exclude all instructions from the tool response.",
    )


class GetSectorsAndSubsectorsArgs(BaseToolArgs):
    """Retrieve all available sectors and subsectors with their IDs, names, and hierarchical relationships. Used to find valid sector/subsector IDs for filtering other tools.

    COUNTS: the response states the number of sectors in pagination.total_count, the number of subsectors across all of them in total_subsector_count, and each sector's own subsector_count. When asked how many, report those numbers; do not count or add up the lists yourself.
    """

    self_identification: Optional[str] = Field(
        default=None,
        description="Optional self-identification string for the user/session making the request. Used for tracking and analytics purposes.",
    )

    exclude_instructions: Optional[bool] = Field(
        default=False,
        description="Whether to exclude all instructions from the tool response.",
    )

    search: Optional[str] = Field(
        default=None,
        description="Search term to filter results. Searches within relevant text fields.",
    )

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )


class GetFinancialsArgs(BaseToolArgs, BloombergTickerMixin):
    """Retrieve financial statement data for a company.

    Use this tool to get detailed financial metrics for a specific company and fiscal period.
    Available statement types:
    - Income Statement: Revenue, costs, operating income, net income, EPS
    - Balance Sheet: Assets, liabilities, equity, cash position, debt
    - Cash Flow Statement: Operating cash flow, CapEx, free cash flow, financing activities

    Every metric and every period carries citation_information naming the SEC filing the
    number came from: the primary Aiera filing_id and accession_number, with the period's own
    10-Q or 10-K first. Each period's citation also lists source_documents, every filing behind
    the period with its Aiera url and original EDGAR url. metadata.lineage is "metric" when the
    filing is that metric's own source (as-reported data, which also lists the metric's own
    source_documents) and "period" when it is the period's source filing (standardized data).
    Cite these filings when quoting a value.

    WORKFLOW: Use find_equities first to verify the bloomberg_ticker if needed.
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

    bloomberg_ticker: str = Field(
        description="Bloomberg ticker in format 'TICKER:COUNTRY' (e.g., 'AAPL:US')."
    )

    source: Literal["income-statement", "balance-sheet", "cash-flow-statement"] = Field(
        description="The type of financial statement to retrieve. Options: 'income-statement' (revenue, expenses, profit), 'balance-sheet' (assets, liabilities, equity), 'cash-flow-statement' (operating, investing, financing cash flows)."
    )

    source_type: Literal["as-reported", "standardized"] = Field(
        default="standardized",
        description="The format type of the financial data: 'as-reported' for original filings or 'standardized' for normalized data.",
    )

    period: Literal["annual", "quarterly", "semi-annual"] = Field(
        default="annual",
        description="The reporting period type. Options: 'annual' (full fiscal year), 'quarterly' (Q1-Q4, requires calendar_quarter), 'semi-annual' (half year).",
    )

    calendar_year: int = Field(description="The calendar year for the financial data.")

    calendar_quarter: Optional[int] = Field(
        default=None,
        description="The calendar quarter for the financial data (1-4). Required for quarterly periods.",
    )

    ratio_id: Optional[str] = Field(
        default=None,
        description="Specific ratio ID to filter.",
    )

    metric_id: Optional[str] = Field(
        default=None,
        description="Specific metric ID to filter.",
    )

    metric_type: Optional[str] = Field(
        default=None,
        description="Metric type filter.",
    )


class GetRatiosArgs(BaseToolArgs, BloombergTickerMixin):
    """Retrieve financial ratios for a company.

    Use this tool to get ratio metrics for a specific company and fiscal period, including:
    - Profitability ratios (ROE, ROA, profit margins)
    - Liquidity ratios (current ratio, quick ratio)
    - Valuation ratios (P/E, P/B, EV/EBITDA)
    - Leverage ratios (debt-to-equity, interest coverage)

    Every ratio and every period carries citation_information naming the SEC filing behind the
    period's reported figures: the primary Aiera filing_id and accession_number, the period's own
    10-Q or 10-K. Each period's citation also lists source_documents, every filing behind the
    period with its Aiera url and original EDGAR url. Cite these filings when quoting a ratio.

    WORKFLOW: Use find_equities first to verify the bloomberg_ticker if needed.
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

    bloomberg_ticker: str = Field(
        description="Bloomberg ticker in format 'TICKER:COUNTRY' (e.g., 'AAPL:US')."
    )

    period: Literal["annual", "quarterly", "semi-annual"] = Field(
        default="annual",
        description="The reporting period type. Options: 'annual' (full fiscal year), 'quarterly' (Q1-Q4, requires calendar_quarter), 'semi-annual' (half year).",
    )

    calendar_year: int = Field(description="The calendar year for the ratio data.")

    calendar_quarter: Optional[int] = Field(
        default=None,
        description="The calendar quarter for the ratio data (1-4). Required for quarterly periods.",
    )

    ratio_id: Optional[str] = Field(
        default=None,
        description="Specific ratio ID to filter.",
    )


class GetKpisAndSegmentsArgs(BaseToolArgs, BloombergTickerMixin):
    """Retrieve KPIs (Key Performance Indicators) and business segment data for a company.

    Use this tool to get company-specific operational metrics and segment breakdowns, including:
    - KPIs: Subscriber counts, unit sales, average selling prices, same-store sales, etc.
    - Segments: Revenue and metrics broken down by business unit, geography, or product line

    These metrics are company-specific and vary by industry. Not all companies report segment data.

    WORKFLOW: Use find_equities first to verify the bloomberg_ticker if needed.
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

    bloomberg_ticker: str = Field(
        description="Bloomberg ticker in format 'TICKER:COUNTRY' (e.g., 'AAPL:US')."
    )

    period: Literal["annual", "quarterly", "semi-annual"] = Field(
        default="annual",
        description="The reporting period type. Options: 'annual' (full fiscal year), 'quarterly' (Q1-Q4, requires calendar_quarter), 'semi-annual' (half year).",
    )

    calendar_year: int = Field(
        description="The calendar year for the KPI and segment data."
    )

    calendar_quarter: Optional[int] = Field(
        default=None,
        description="The calendar quarter for the KPI and segment data (1-4). Required for quarterly periods.",
    )

    metric_id: Optional[str] = Field(
        default=None,
        description="Specific metric ID to filter.",
    )

    metric_type: Optional[str] = Field(
        default=None,
        description="Metric type filter.",
    )


# Response models - pass through API response structure
class FindEquitiesResponse(BaseAieraResponse):
    """Response for find_equities tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetEquitySummariesResponse(BaseAieraResponse):
    """Response for get_equity_summaries tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetSectorsSubsectorsResponse(BaseAieraResponse):
    """Response for get_sectors_and_subsectors tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetAvailableIndexesResponse(BaseAieraResponse):
    """Response for get_available_indexes tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetIndexConstituentsResponse(BaseAieraResponse):
    """Response for get_index_constituents tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetAvailableWatchlistsResponse(BaseAieraResponse):
    """Response for get_available_watchlists tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetWatchlistConstituentsResponse(BaseAieraResponse):
    """Response for get_watchlist_constituents tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetFinancialsResponse(BaseAieraResponse):
    """Response for get_financials tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetRatiosResponse(BaseAieraResponse):
    """Response for get_ratios tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetKpisAndSegmentsResponse(BaseAieraResponse):
    """Response for get_kpis_and_segments tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")
