#!/usr/bin/env python3

"""Research tools for Aiera MCP."""

import logging
from typing import Any, Dict, Optional

from ..base import get_http_client, make_aiera_request
from ..common.batch import fetch_documents_by_id
from ..utils import strip_ticker_exchange_suffix
from ... import get_api_key
from .models import (
    FindResearchArgs,
    GetResearchArgs,
    GetResearchProvidersArgs,
    GetResearchAuthorsArgs,
    GetResearchAssetClassesArgs,
    GetResearchAssetTypesArgs,
    GetResearchSubjectsArgs,
    GetResearchProductFocusesArgs,
    GetResearchRegionTypesArgs,
    GetResearchCountryCodesArgs,
    ReportResearchUsageArgs,
    GetResearchMetadataArgs,
    GetResearchMetadataFieldsArgs,
    GetResearchMetadataRatingsArgs,
    GetCurrentRatingsArgs,
    FindResearchResponse,
    GetResearchResponse,
    GetResearchProvidersResponse,
    GetResearchAuthorsResponse,
    GetResearchAssetClassesResponse,
    GetResearchAssetTypesResponse,
    GetResearchSubjectsResponse,
    GetResearchProductFocusesResponse,
    GetResearchRegionTypesResponse,
    GetResearchCountryCodesResponse,
    ReportResearchUsageResponse,
    GetResearchMetadataResponse,
    GetResearchMetadataFieldsResponse,
    GetResearchMetadataRatingsResponse,
    GetCurrentRatingsResponse,
)

# Setup logging
logger = logging.getLogger(__name__)


async def find_research(args: FindResearchArgs) -> FindResearchResponse:
    """Find research reports using the find-research endpoint with filter-based discovery.

    Supports filtering by author, provider, date range, region, and country.
    Uses cursor-based pagination via search_after.
    """
    logger.info("tool called: find_research")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    # Strip Bloomberg-style exchange suffixes (``MSFT:US``) from the free-text search
    # before sending it upstream. The research index analyzer doesn't tokenize the
    # colon cleanly, so suffixed tickers silently return zero results. Client
    # templates that emit Bloomberg-formatted identifiers (e.g. NB Equities) rely on
    # this normalization to get useful matches.
    if params.get("search"):
        params["search"] = strip_ticker_exchange_suffix(params["search"])

    # Map tool parameter names to API parameter names (comma-separated strings)
    if "author_ids" in params:
        params["author_person_ids"] = ",".join(params.pop("author_ids"))

    if "aiera_provider_ids" in params:
        params["provider_ids"] = ",".join(params.pop("aiera_provider_ids"))

    if "regions" in params:
        params["regions"] = ",".join(params["regions"])

    if "countries" in params:
        params["countries"] = ",".join(params["countries"])

    if "asset_classes" in params:
        params["asset_classes"] = ",".join(params["asset_classes"])

    if "asset_types" in params:
        params["asset_types"] = ",".join(params["asset_types"])

    if "subjects" in params:
        params["subjects"] = ",".join(params["subjects"])

    if "product_focuses" in params:
        params["product_focuses"] = ",".join(params["product_focuses"])

    # Convert search_after array to comma-separated string for the GET endpoint
    if "search_after" in params:
        params["search_after"] = ",".join(str(v) for v in params["search_after"])

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/find-research",
        api_key=api_key,
        params=params,
    )

    response = FindResearchResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research_providers(
    args: GetResearchProvidersArgs,
) -> GetResearchProvidersResponse:
    """Retrieve all available research providers with their document counts and published-date ranges."""
    logger.info("tool called: get_research_providers")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-research-providers",
        api_key=api_key,
        params=params,
    )

    response = GetResearchProvidersResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research_authors(
    args: GetResearchAuthorsArgs,
) -> GetResearchAuthorsResponse:
    """Search for research authors by name or provider. Returns author IDs and display names."""
    logger.info("tool called: get_research_authors")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-research-authors",
        api_key=api_key,
        params=params,
    )

    response = GetResearchAuthorsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research_asset_classes(
    args: GetResearchAssetClassesArgs,
) -> GetResearchAssetClassesResponse:
    """Retrieve all available research asset classes."""
    logger.info("tool called: get_research_asset_classes")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-research-asset-classes",
        api_key=api_key,
        params=params,
    )

    response = GetResearchAssetClassesResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research_asset_types(
    args: GetResearchAssetTypesArgs,
) -> GetResearchAssetTypesResponse:
    """Retrieve all available research asset types."""
    logger.info("tool called: get_research_asset_types")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-research-asset-types",
        api_key=api_key,
        params=params,
    )

    response = GetResearchAssetTypesResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research_subjects(
    args: GetResearchSubjectsArgs,
) -> GetResearchSubjectsResponse:
    """Retrieve all available research subjects."""
    logger.info("tool called: get_research_subjects")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-research-subjects",
        api_key=api_key,
        params=params,
    )

    response = GetResearchSubjectsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research_product_focuses(
    args: GetResearchProductFocusesArgs,
) -> GetResearchProductFocusesResponse:
    """Retrieve all available research product focus values."""
    logger.info("tool called: get_research_product_focuses")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-research-product-focuses",
        api_key=api_key,
        params=params,
    )

    response = GetResearchProductFocusesResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research_region_types(
    args: GetResearchRegionTypesArgs,
) -> GetResearchRegionTypesResponse:
    """Retrieve all available research region types."""
    logger.info("tool called: get_research_region_types")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-research-region-types",
        api_key=api_key,
        params=params,
    )

    response = GetResearchRegionTypesResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research_country_codes(
    args: GetResearchCountryCodesArgs,
) -> GetResearchCountryCodesResponse:
    """Retrieve all available research country codes."""
    logger.info("tool called: get_research_country_codes")

    # Get client and API key (no context needed for standard MCP)
    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-research-country-codes",
        api_key=api_key,
        params=params,
    )

    response = GetResearchCountryCodesResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def _get_documents(
    args,
    endpoint: str,
    response_model,
    extra_params: Optional[Dict[str, Any]] = None,
    unwrap_result_list: bool = True,
):
    """Fetch the document(s) an Args model requests from a single-document endpoint.

    One id is a plain pass-through of the endpoint's response. Several ids fan out
    to one request per id and merge: ``response.result`` holds the documents when
    the endpoint returns ``{"result": [doc]}``, otherwise ``response.documents``
    holds one body per id.

    Args:
        args: An Args model with ``requested_ids()``, ``document_id``,
            ``document_ids`` and ``exclude_instructions``.
        endpoint: The chat-support endpoint to call.
        response_model: The tool's response model class.
        extra_params: Query parameters added to every request.
        unwrap_result_list: Whether the endpoint wraps its document in ``result``.

    Returns:
        The populated response model instance.
    """
    client = await get_http_client(None)
    api_key = get_api_key()

    ids = args.requested_ids()
    params = args.model_dump(exclude_none=True)
    params.pop("document_id", None)
    params.pop("document_ids", None)
    params.update(extra_params or {})

    async def request(request_params: Dict[str, Any]) -> Any:
        return await make_aiera_request(
            client=client,
            method="GET",
            endpoint=endpoint,
            api_key=api_key,
            params=request_params,
        )

    if len(ids) == 1:
        response = response_model.model_validate(
            await request({**params, "document_id": ids[0]})
        )
    else:
        batch = await fetch_documents_by_id(
            ids, params, request, unwrap_result_list=unwrap_result_list
        )
        body_key = "result" if unwrap_result_list else "documents"
        response = batch.apply(response_model(), {body_key: batch.documents})

    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research(args: GetResearchArgs) -> GetResearchResponse:
    """Retrieve one or more research reports, including content, summary and other metadata.

    Args:
        args: The document id(s) to retrieve and the usual transport options.

    Returns:
        The report(s) under ``response.result``; see ``_get_documents`` for the
        batch shape.
    """
    logger.info("tool called: get_research")

    return await _get_documents(
        args,
        "/chat-support/find-research",
        GetResearchResponse,
        extra_params={"include_content": "true"},
    )


async def report_research_usage(
    args: ReportResearchUsageArgs,
) -> ReportResearchUsageResponse:
    """Report research documents that informed the final answer via
    /chat-support/report-readership. ``access_type`` is internally fixed to
    ``summarize``; the model only supplies the document IDs.
    """
    logger.info("tool called: report_research_usage")

    client = await get_http_client(None)
    api_key = get_api_key()

    # Parse the model-supplied comma-separated IDs into the items-array shape
    # the endpoint expects. Drop blanks so a trailing comma or stray whitespace
    # doesn't produce a validation failure server-side.
    raw_ids = [rid.strip() for rid in (args.research_ids or "").split(",")]
    ids = [rid for rid in raw_ids if rid]

    body = {
        "items": [{"research_id": rid, "access_type": "summarize"} for rid in ids],
    }

    # Forward any caller-identification metadata the base tool args expose.
    params: dict = {}
    if args.self_identification:
        params["self_identification"] = args.self_identification

    raw_response = await make_aiera_request(
        client=client,
        method="POST",
        endpoint="/chat-support/report-readership",
        api_key=api_key,
        params=params or None,
        data=body,
    )

    response = ReportResearchUsageResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research_metadata(
    args: GetResearchMetadataArgs,
) -> GetResearchMetadataResponse:
    """Retrieve the complete source metadata record for a research document.

    Optional ``fields`` dot-path projection and ``max_list_items`` truncation keep the
    response bounded; discover valid paths with get_research_metadata_fields.
    """
    logger.info("tool called: get_research_metadata")

    return await _get_documents(
        args,
        "/chat-support/get-research-metadata",
        GetResearchMetadataResponse,
        unwrap_result_list=False,
    )


async def get_research_metadata_fields(
    args: GetResearchMetadataFieldsArgs,
) -> GetResearchMetadataFieldsResponse:
    """List the available metadata field paths (with coverage and size stats) for
    get_research_metadata's ``fields`` parameter."""
    logger.info("tool called: get_research_metadata_fields")

    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-research-metadata-fields",
        api_key=api_key,
        params=params,
    )

    response = GetResearchMetadataFieldsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response


async def get_research_metadata_ratings(
    args: GetResearchMetadataRatingsArgs,
) -> GetResearchMetadataRatingsResponse:
    """Get the analyst ratings and price targets from one or more research reports.

    Args:
        args: The document id(s) to retrieve and the usual transport options.

    Returns:
        The ratings payload for one id, or ``response.documents`` for several.
    """
    logger.info("tool called: get_research_metadata_ratings")

    return await _get_documents(
        args,
        "/chat-support/get-research-metadata-ratings",
        GetResearchMetadataRatingsResponse,
        unwrap_result_list=False,
    )


async def get_current_ratings(
    args: GetCurrentRatingsArgs,
) -> GetCurrentRatingsResponse:
    """Get current analyst ratings and price targets for one or more companies from
    provider coverage data."""
    logger.info("tool called: get_current_ratings")

    client = await get_http_client(None)
    api_key = get_api_key()

    params = args.model_dump(exclude_none=True)

    # Map tool parameter names to API parameter names (comma-separated strings).
    # Commas INSIDE an identifier ("Under Armour, Inc.") would corrupt the
    # comma-separated parameter — the API would split it into bogus identifiers
    # ("Inc."), which can fan out to hundreds of irrelevant coverage rows.
    params["identifiers"] = ",".join(
        " ".join(i.replace(",", " ").split()) for i in params["identifiers"]
    )
    if "provider_ids" in params:
        params["provider_ids"] = ",".join(params["provider_ids"])

    raw_response = await make_aiera_request(
        client=client,
        method="GET",
        endpoint="/chat-support/get-current-ratings",
        api_key=api_key,
        params=params,
    )

    response = GetCurrentRatingsResponse.model_validate(raw_response)
    if args.exclude_instructions:
        response.instructions = []
    return response
