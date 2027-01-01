#!/usr/bin/env python3

"""Company docs domain models for Aiera MCP."""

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


class CategoriesKeywordsMixin(BaseModel):
    """Mixin for models with categories and keywords fields.

    Accepts both a comma-separated string (``"press_release,earnings_release"``)
    and a list of strings (``["press_release", "earnings_release"]``) and
    normalizes to the wire shape find_company_docs' REST endpoint expects
    (comma-separated string). Sibling tools like ``search_company_docs`` want
    a list — its own model handles that normalization symmetrically. Accepting
    both shapes on both tools eliminates a class of contract-validation errors
    where a model calls one tool with one convention and the sibling tool with
    the other (observed on the docs-search smoke test).
    """

    @field_validator("categories", mode="before", check_fields=False)
    @classmethod
    def validate_categories(cls, v):
        """Coerce list input to comma-separated string, then normalize."""
        if v is None:
            return v
        if isinstance(v, list):
            # Caller already separated the values — join verbatim. Running the split
            # helper here would wrongly break a single multi-word item.
            return ",".join(str(x).strip() for x in v if str(x).strip())
        from ..utils import correct_categories

        return correct_categories(v)

    @field_validator("keywords", mode="before", check_fields=False)
    @classmethod
    def validate_keywords(cls, v):
        """Coerce list input to comma-separated string, then normalize."""
        if v is None:
            return v
        if isinstance(v, list):
            # Caller already separated the values — join verbatim. Running the split
            # helper here would wrongly break a single multi-word item (e.g.
            # ["environmental social and governance"]) into four keywords.
            return ",".join(str(x).strip() for x in v if str(x).strip())
        from ..utils import correct_keywords

        return correct_keywords(v)


# Parameter models (extracted from params.py)
class FindCompanyDocsArgs(BaseToolArgs, BloombergTickerMixin, CategoriesKeywordsMixin):
    """Find company-published documents (press releases, annual reports, earnings releases, etc.) filtered by date range and optional filters.

    RETURNS METADATA AND SUMMARIES ONLY — NOT full document text. To retrieve the actual document content, call get_company_doc with the company_doc_id from these results. For keyword-level search across many documents, use search_company_docs instead.

    SCOPE REQUIRED: every call must include at least one company-scoping parameter (bloomberg_ticker, watchlist_id, index_id, sector_id, subsector_id) or explicit company_doc_ids. Calls without a scope are rejected by the API. If the company is unknown or the question is about a topic across the market, use search_company_docs instead.

    DOCUMENT TYPE MAPPING - CRITICAL:
    When users request specific document types, ALWAYS use the 'categories' parameter:
    - "press releases" → use categories='press_release'
    - "annual reports" → use categories='annual_report'
    - "earnings releases" → use categories='earnings_release'
    - "slide presentations" or "investor decks" → use categories='slide_presentation'
    - "compliance documents" → use categories='compliance'
    - "disclosure documents" → use categories='disclosure'
    - "press releases and annual reports" → use categories='press_release,annual_report'

    MULTIPLE DOCUMENT TYPES: For multiple document types, provide comma-separated categories without spaces (e.g., 'press_release,earnings_release').

    MULTIPLE COMPANIES: For multiple companies, pass bloomberg_ticker as a single comma-separated string (e.g. "AAPL:US,MSFT:US") in one call.

    SIZE LIMIT: each call has a time budget of a few seconds. There is no fixed company limit: the cost grows with the number of companies and the length of the date range, so a request that works for one date range can fail for a longer one. A call that goes over returns an error with error_code='timeout'; retrying it unchanged will not help. To stay under it, send about 10 companies per call and keep the date range bounded, or use search_company_docs for keyword discovery.

    This tool provides access to company-published documents with summaries and metadata.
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
        description="Optional substring filter on document title or category, applied within the selected company scope. Requires a company-scoping parameter (bloomberg_ticker, watchlist_id, index_id, sector_id, subsector_id) or company_doc_ids; unscoped calls are rejected. For topic or keyword discovery across all companies use search_company_docs with query_text instead.",
    )

    bloomberg_ticker: Optional[str] = Field(
        default=None,
        description="Optional: Bloomberg ticker(s) to filter by specific companies in format 'TICKER:COUNTRY' (e.g., 'AAPL:US'). For multiple tickers, use comma-separated list without spaces (e.g., 'AAPL:US,MSFT:US'). Defaults to ':US' if country code omitted.",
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

    categories: Optional[Union[str, List[str]]] = Field(
        default=None,
        description=(
            "CRITICAL: Filter by document type/category. Common categories: "
            "'press_release' (press releases/news), 'annual_report' (annual reports), "
            "'earnings_release' (earnings releases), 'slide_presentation' (investor "
            "presentations/decks), 'compliance' (compliance filings), 'disclosure' "
            "(disclosure documents). Use get_company_doc_categories to see all valid "
            "categories. Accepts either a list (e.g., ['press_release']) or a "
            "comma-separated string without spaces (e.g., 'press_release,earnings_release'); "
            "both shapes work. Example: For 'Find all press releases from Apple in Q1 2024', "
            "use categories=['press_release'] or categories='press_release'."
        ),
    )

    keywords: Optional[Union[str, List[str]]] = Field(
        default=None,
        description=(
            "Optional: Filter by keywords/topics (e.g., 'ESG', 'diversity', 'risk management', "
            "'sustainability'). Use get_company_doc_keywords to see all valid keywords. "
            "Accepts either a list (e.g., ['ESG', 'sustainability']) or a comma-separated "
            "string without spaces; both shapes work."
        ),
    )

    exclude_categories: Optional[Union[str, List[str]]] = Field(
        default=None,
        description=(
            "Category slugs to exclude from results. Accepts either a list "
            "(e.g., ['press_release']) or a comma-separated string; both shapes work."
        ),
    )

    exclude_keywords: Optional[Union[str, List[str]]] = Field(
        default=None,
        description=(
            "Keywords to exclude from results. Accepts either a list (e.g., ['ESG']) "
            "or a comma-separated string; both shapes work."
        ),
    )

    @field_validator(
        "exclude_categories", "exclude_keywords", mode="before", check_fields=False
    )
    @classmethod
    def _coerce_exclude_lists(cls, v):
        """Accept a list or comma-separated string; join lists verbatim (no re-splitting)."""
        if isinstance(v, list):
            return ",".join(str(x).strip() for x in v if str(x).strip())
        return v

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )


class GetCompanyDocArgs(BaseToolArgs, CompactArgsMixin):
    """Get detailed information about specific company documents including summary, content, and metadata.

    RESPONSE SIZE WARNING: This tool returns full document content which can be extensive,
    especially for annual reports and detailed press releases.

    WHEN TO USE:
    - Use this when you need complete document content and summary
    - Use this when you need full metadata for specific documents
    - For browsing documents by type/date, use find_company_docs instead

    BATCH: Pass one id as company_doc_id, or up to 10 ids as company_doc_ids (a list or a
    comma-separated string) to retrieve several documents in one call. Each document is an item
    in response.data, and ids that returned nothing are listed in not_found.

    WORKFLOW: Use find_company_docs first to obtain valid company_doc_ids.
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

    company_doc_id: Optional[Union[str, int]] = Field(
        default=None,
        description="Unique identifier for one company document. Obtain company_doc_id from find_company_docs results. Example: '12345'. Either company_doc_id or company_doc_ids is required.",
    )

    company_doc_ids: Optional[Union[str, List[Union[str, int]]]] = Field(
        default=None,
        description=f"Up to {MAX_BATCH_IDS} company document identifiers to retrieve in one call, as a list or a comma-separated string. Example: [12345, 12346]. Either company_doc_id or company_doc_ids is required.",
    )

    @field_validator("company_doc_id", mode="before")
    @classmethod
    def coerce_company_doc_id_to_str(cls, v):
        """Accept both string and int company document IDs."""
        if v is not None:
            return str(v)
        return v

    @field_validator("company_doc_ids", mode="before")
    @classmethod
    def coerce_company_doc_ids(cls, v):
        """Accept a list or a comma-separated string of string or int company document IDs."""
        return join_ids(v, "company_doc_ids")

    @model_validator(mode="after")
    def validate_requested_ids(self):
        """Require at least one id and no more than MAX_BATCH_IDS distinct ids."""
        self.requested_ids()
        return self

    def requested_ids(self) -> List[str]:
        """Return the distinct company document ids requested, singular argument first.

        Returns:
            The ids as strings, in the order given.
        """
        return merge_requested_ids(
            [self.company_doc_id, self.company_doc_ids], "company_doc_ids"
        )


class GetCompanyDocCategoriesArgs(BaseToolArgs, BloombergTickerMixin):
    """Retrieve document categories for filtering company documents. Used to find valid category values for find_company_docs.

    Requires at least one company-scoping filter: bloomberg_ticker, isin, ric, permid, sector_id, or subsector_id. The returned categories are the ones that exist for documents within that scope. Global (unscoped) aggregation is not supported.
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

    bloomberg_ticker: Optional[str] = Field(
        default=None,
        description="Bloomberg ticker(s) in format 'TICKER:COUNTRY' (e.g., 'AAPL:US') to scope categories to a specific company. At least one company-scoping filter is required.",
    )

    isin: Optional[str] = Field(
        default=None,
        description="International Securities Identification Number (ISIN) to scope categories to a specific company. At least one company-scoping filter is required.",
    )

    ric: Optional[str] = Field(
        default=None,
        description="Reuters Instrument Code (RIC) to scope categories to a specific company. At least one company-scoping filter is required.",
    )

    permid: Optional[str] = Field(
        default=None,
        description="Refinitiv Permanent Identifier (PermID) to scope categories to a specific company. At least one company-scoping filter is required.",
    )

    sector_id: Optional[Union[int, str]] = Field(
        default=None,
        description="Sector ID to scope categories to companies in a specific sector. Use get_sectors_and_subsectors to find valid IDs. At least one company-scoping filter is required.",
    )

    subsector_id: Optional[Union[int, str]] = Field(
        default=None,
        description="Subsector ID to scope categories to companies in a specific subsector. Use get_sectors_and_subsectors to find valid IDs. At least one company-scoping filter is required.",
    )

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )


class GetCompanyDocKeywordsArgs(BaseToolArgs, BloombergTickerMixin):
    """Retrieve keywords for filtering company documents. Used to find valid keyword values for find_company_docs.

    Requires at least one company-scoping filter: bloomberg_ticker, isin, ric, permid, sector_id, or subsector_id. The returned keywords are the ones that exist for documents within that scope. Global (unscoped) aggregation is not supported.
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

    bloomberg_ticker: Optional[str] = Field(
        default=None,
        description="Bloomberg ticker(s) in format 'TICKER:COUNTRY' (e.g., 'AAPL:US') to scope keywords to a specific company. At least one company-scoping filter is required.",
    )

    isin: Optional[str] = Field(
        default=None,
        description="International Securities Identification Number (ISIN) to scope keywords to a specific company. At least one company-scoping filter is required.",
    )

    ric: Optional[str] = Field(
        default=None,
        description="Reuters Instrument Code (RIC) to scope keywords to a specific company. At least one company-scoping filter is required.",
    )

    permid: Optional[str] = Field(
        default=None,
        description="Refinitiv Permanent Identifier (PermID) to scope keywords to a specific company. At least one company-scoping filter is required.",
    )

    sector_id: Optional[Union[int, str]] = Field(
        default=None,
        description="Sector ID to scope keywords to companies in a specific sector. Use get_sectors_and_subsectors to find valid IDs. At least one company-scoping filter is required.",
    )

    subsector_id: Optional[Union[int, str]] = Field(
        default=None,
        description="Subsector ID to scope keywords to companies in a specific subsector. Use get_sectors_and_subsectors to find valid IDs. At least one company-scoping filter is required.",
    )

    page: Union[int, str] = Field(
        default=1, ge=1, description="Page number for pagination (1-based)."
    )

    page_size: Union[int, str] = Field(
        default=25,
        ge=1,
        description="Number of items per page (max 25). Values above 25 are capped server-side.",
    )


# Response models - pass through API response structure
class FindCompanyDocsResponse(BaseAieraResponse):
    """Response for find_company_docs tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetCompanyDocResponse(BatchLookupResponse):
    """Response for get_company_doc tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetCompanyDocCategoriesResponse(BaseAieraResponse):
    """Response for get_company_doc_categories tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")


class GetCompanyDocKeywordsResponse(BaseAieraResponse):
    """Response for get_company_doc_keywords tool - passes through the API response structure."""

    response: Optional[Any] = Field(None, description="Response data from the API")
