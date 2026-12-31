#!/usr/bin/env python3

"""Unit tests for research tools."""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, patch

from aiera_mcp.tools.research.tools import (
    find_research,
    get_research,
    get_research_providers,
    get_research_metadata,
    get_research_metadata_fields,
)
from aiera_mcp.tools.research.models import (
    FindResearchArgs,
    GetResearchArgs,
    GetResearchProvidersArgs,
    GetResearchMetadataArgs,
    GetResearchMetadataFieldsArgs,
    FindResearchResponse,
    GetResearchResponse,
    GetResearchProvidersResponse,
    GetResearchMetadataResponse,
    GetResearchMetadataFieldsResponse,
)


# Sample response matching the /find-research endpoint format (cursor-based pagination)
FIND_RESEARCH_RESPONSE = {
    "instructions": [
        "This data is provided for institutional finance professionals...",
    ],
    "response": {
        "result": [
            {
                "research_id": "8001234",
                "document_id": "D001",
                "aiera_provider_id": "krypton",
                "title": "Amazon.com Inc - Research Report",
                "abstract": None,
                "published_datetime": "2024-06-15T00:00:00",
                "organization_name": "Goldman Sachs",
                "organization_type": "Broker",
                "product_category": "Research",
                "product_focus": "Equity",
                "language": "English",
                "page_count": 12,
                "subjects": ["Technology"],
                "asset_classes": ["Equity"],
                "asset_types": [],
                "authors": [
                    {
                        "name": "Jane Smith",
                        "author_id": "5001",
                    }
                ],
                "regions": [],
                "countries": [{"code": "US", "primary_indicator": True}],
                "citation_information": {
                    "title": "Amazon.com Inc - Research Report",
                    "url": "https://example.com/research/8001234",
                    "metadata": {
                        "type": "research",
                        "url_target": "aiera",
                        "document_id": "D001",
                    },
                },
            }
        ],
        "pagination": {
            "total": 1,
            "page_size": 25,
            "has_next_page": False,
            "next_search_after": None,
        },
    },
}


@pytest.mark.unit
class TestFindResearch:
    """Test the find_research tool."""

    @pytest.mark.asyncio
    async def test_find_research_success(self, mock_http_dependencies):
        """Test successful research search."""
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        args = FindResearchArgs(
            start_date="2024-01-01",
            end_date="2024-12-31",
        )

        result = await find_research(args)

        assert isinstance(result, FindResearchResponse)
        assert result.response is not None
        assert len(result.response["result"]) == 1

        # Check first result
        first_result = result.response["result"][0]
        assert first_result["title"] == "Amazon.com Inc - Research Report"
        assert first_result["research_id"] == "8001234"

        # Check API call was made correctly
        mock_http_dependencies["mock_make_request"].assert_called_once()
        call_args = mock_http_dependencies["mock_make_request"].call_args
        assert call_args[1]["method"] == "GET"
        assert call_args[1]["endpoint"] == "/chat-support/find-research"

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "search",
        [
            "2282:HK",
            "QDT:FP",
            "LTR:AU lithium outlook",
            "MSFT:US",
            "068270:KS",
            "2282 HK",
            "Netflix",
        ],
    )
    async def test_find_research_sends_search_as_typed(self, mock_http_dependencies, search):
        """CORE-6912: the exchange after the colon must reach the API.

        It was stripped here ("2282:HK" went upstream as "2282"), so the API could not
        resolve non-US tickers in the search term.
        """
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        await find_research(FindResearchArgs(search=search))

        params = mock_http_dependencies["mock_make_request"].call_args[1]["params"]
        assert params["search"] == search

    @pytest.mark.asyncio
    async def test_find_research_with_author_ids(self, mock_http_dependencies):
        """Test find_research maps author_ids to author_person_ids."""
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        args = FindResearchArgs(
            author_ids=["12345", "67890"],
        )

        result = await find_research(args)

        assert isinstance(result, FindResearchResponse)
        call_args = mock_http_dependencies["mock_make_request"].call_args
        params = call_args[1]["params"]
        # Should be mapped to author_person_ids as comma-separated string
        assert "author_person_ids" in params
        assert params["author_person_ids"] == "12345,67890"
        # Original key should be removed
        assert "author_ids" not in params

    @pytest.mark.asyncio
    async def test_find_research_with_provider_ids(self, mock_http_dependencies):
        """Test find_research maps aiera_provider_ids to provider_ids."""
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        args = FindResearchArgs(
            aiera_provider_ids=["krypton", "krypton-test"],
        )

        result = await find_research(args)

        assert isinstance(result, FindResearchResponse)
        call_args = mock_http_dependencies["mock_make_request"].call_args
        params = call_args[1]["params"]
        # Should be mapped to provider_ids as comma-separated string
        assert "provider_ids" in params
        assert params["provider_ids"] == "krypton,krypton-test"
        # Original key should be removed
        assert "aiera_provider_ids" not in params

    @pytest.mark.asyncio
    async def test_find_research_with_regions_and_countries(self, mock_http_dependencies):
        """Test find_research maps regions and countries to comma-separated strings."""
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        args = FindResearchArgs(
            regions=["Americas", "EMEA"],
            countries=["US", "GB"],
        )

        result = await find_research(args)

        assert isinstance(result, FindResearchResponse)
        call_args = mock_http_dependencies["mock_make_request"].call_args
        params = call_args[1]["params"]
        assert params["regions"] == "Americas,EMEA"
        assert params["countries"] == "US,GB"

    @pytest.mark.asyncio
    async def test_find_research_with_search_after(self, mock_http_dependencies):
        """Test find_research with search_after cursor pagination."""
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        args = FindResearchArgs(
            search_after=["1234567890", "abc123"],
        )

        result = await find_research(args)

        assert isinstance(result, FindResearchResponse)
        call_args = mock_http_dependencies["mock_make_request"].call_args
        params = call_args[1]["params"]
        assert params["search_after"] == "1234567890,abc123"

    @pytest.mark.asyncio
    async def test_find_research_is_lean_by_default(self, mock_http_dependencies):
        """CORE-5887: listings ask the API for lean rows unless the caller opts out."""
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        await find_research(FindResearchArgs(search="Merck KGaA"))
        params = mock_http_dependencies["mock_make_request"].call_args[1]["params"]
        assert params["lean"] is True

    @pytest.mark.asyncio
    async def test_find_research_lean_can_be_turned_off(self, mock_http_dependencies):
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        await find_research(FindResearchArgs(search="Merck KGaA", lean=False))
        params = mock_http_dependencies["mock_make_request"].call_args[1]["params"]
        assert params["lean"] is False

    def test_find_research_description_says_what_lean_removes(self):
        schema = FindResearchArgs.model_json_schema()
        assert schema["properties"]["lean"]["default"] is True
        description = schema["description"]
        for phrase in ("LEAN LISTING IS ON BY DEFAULT", "abstract_truncated", "issuers_total", "lean=false"):
            assert phrase in description

    @pytest.mark.asyncio
    async def test_find_research_with_all_filters(self, mock_http_dependencies):
        """Test find_research with all filter parameters."""
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        args = FindResearchArgs(
            start_date="2024-01-01",
            end_date="2024-12-31",
            author_ids=["12345"],
            aiera_provider_ids=["krypton"],
            regions=["Americas"],
            countries=["US"],
            page_size=25,
        )

        result = await find_research(args)

        assert isinstance(result, FindResearchResponse)
        call_args = mock_http_dependencies["mock_make_request"].call_args
        params = call_args[1]["params"]
        assert params["start_date"] == "2024-01-01"
        assert params["end_date"] == "2024-12-31"
        assert params["author_person_ids"] == "12345"
        assert params["provider_ids"] == "krypton"
        assert params["regions"] == "Americas"
        assert params["countries"] == "US"

    @pytest.mark.asyncio
    async def test_find_research_no_filters(self, mock_http_dependencies):
        """Test find_research with no filters."""
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        args = FindResearchArgs()

        result = await find_research(args)

        assert isinstance(result, FindResearchResponse)
        call_args = mock_http_dependencies["mock_make_request"].call_args
        params = call_args[1]["params"]
        # Should only have defaults (page_size, include_base_instructions)
        assert "start_date" not in params
        assert "search_after" not in params

    @pytest.mark.asyncio
    async def test_find_research_exclude_instructions(self, mock_http_dependencies):
        """Test find_research with exclude_instructions."""
        mock_http_dependencies["mock_make_request"].return_value = FIND_RESEARCH_RESPONSE

        args = FindResearchArgs(
            start_date="2024-01-01",
            exclude_instructions=True,
        )

        result = await find_research(args)

        assert result.instructions == []

    @pytest.mark.asyncio
    async def test_find_research_empty_results(self, mock_http_dependencies):
        """Test find_research with no results."""
        empty_response = {
            "instructions": [],
            "response": {
                "result": [],
                "pagination": {
                    "total": 0,
                    "page_size": 25,
                    "has_next_page": False,
                    "next_search_after": None,
                },
            },
        }
        mock_http_dependencies["mock_make_request"].return_value = empty_response

        args = FindResearchArgs(start_date="2024-01-01")

        result = await find_research(args)

        assert isinstance(result, FindResearchResponse)
        assert result.response is not None
        assert len(result.response["result"]) == 0


@pytest.mark.unit
class TestGetResearch:
    """Test the get_research tool."""

    @pytest.mark.asyncio
    async def test_get_research_success(self, mock_http_dependencies, sample_api_responses):
        """Test successful research retrieval."""
        research_responses = sample_api_responses.get("research", {})
        mock_http_dependencies["mock_make_request"].return_value = research_responses["get_research_success"]

        args = GetResearchArgs(document_id="8001234")

        result = await get_research(args)

        assert isinstance(result, GetResearchResponse)
        assert result.response is not None

        mock_http_dependencies["mock_make_request"].assert_called_once()
        call_args = mock_http_dependencies["mock_make_request"].call_args
        assert call_args[1]["method"] == "GET"
        assert call_args[1]["endpoint"] == "/chat-support/find-research"

    @pytest.mark.asyncio
    async def test_get_research_passes_document_id_and_include_content(
        self, mock_http_dependencies, sample_api_responses
    ):
        """Test that get_research passes document_id and include_content in params."""
        research_responses = sample_api_responses.get("research", {})
        mock_http_dependencies["mock_make_request"].return_value = research_responses["get_research_success"]

        args = GetResearchArgs(document_id="8001234")

        await get_research(args)

        call_args = mock_http_dependencies["mock_make_request"].call_args
        params = call_args[1]["params"]
        assert params["document_id"] == "8001234"
        assert params["include_content"] == "true"

    @pytest.mark.asyncio
    async def test_get_research_exclude_instructions(self, mock_http_dependencies, sample_api_responses):
        """Test get_research with exclude_instructions."""
        research_responses = sample_api_responses.get("research", {})
        mock_http_dependencies["mock_make_request"].return_value = research_responses["get_research_success"]

        args = GetResearchArgs(
            document_id="8001234",
            exclude_instructions=True,
        )

        result = await get_research(args)

        assert result.instructions == []


@pytest.mark.unit
class TestResearchToolsErrorHandling:
    """Test error handling for research tools."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("exception_type", [ConnectionError, ValueError, TimeoutError])
    async def test_find_research_network_errors_propagate(self, mock_http_dependencies, exception_type):
        """Test that network errors are properly propagated from find_research."""
        mock_http_dependencies["mock_make_request"].side_effect = exception_type("Test error")

        args = FindResearchArgs(start_date="2024-01-01")

        with pytest.raises(exception_type):
            await find_research(args)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("exception_type", [ConnectionError, ValueError, TimeoutError])
    async def test_get_research_network_errors_propagate(self, mock_http_dependencies, exception_type):
        """Test that network errors are properly propagated from get_research."""
        mock_http_dependencies["mock_make_request"].side_effect = exception_type("Test error")

        args = GetResearchArgs(document_id="123")

        with pytest.raises(exception_type):
            await get_research(args)


@pytest.mark.unit
class TestGetResearchProviders:
    """Test the get_research_providers tool."""

    @pytest.mark.asyncio
    async def test_get_research_providers_success(self, mock_http_dependencies):
        """Test successful research providers retrieval."""
        providers_response = {
            "instructions": [
                "This data is provided for institutional finance professionals...",
            ],
            "response": [
                {
                    "provider_id": "krypton",
                    "name": "Krypton Research",
                    "description": "Independent research provider",
                },
                {
                    "provider_id": "acme",
                    "name": "Acme Analytics",
                    "description": "Global equity research",
                },
            ],
        }
        mock_http_dependencies["mock_make_request"].return_value = providers_response

        args = GetResearchProvidersArgs()

        result = await get_research_providers(args)

        assert isinstance(result, GetResearchProvidersResponse)
        assert result.response is not None
        assert len(result.response) == 2
        assert result.response[0]["provider_id"] == "krypton"
        assert result.response[1]["name"] == "Acme Analytics"

        # Check API call was made correctly
        mock_http_dependencies["mock_make_request"].assert_called_once()
        call_args = mock_http_dependencies["mock_make_request"].call_args
        assert call_args[1]["method"] == "GET"
        assert call_args[1]["endpoint"] == "/chat-support/get-research-providers"

    @pytest.mark.asyncio
    async def test_get_research_providers_exclude_instructions(self, mock_http_dependencies):
        """Test get_research_providers with exclude_instructions."""
        providers_response = {
            "instructions": [
                "This data is provided for institutional finance professionals...",
            ],
            "response": [],
        }
        mock_http_dependencies["mock_make_request"].return_value = providers_response

        args = GetResearchProvidersArgs(exclude_instructions=True)

        result = await get_research_providers(args)

        assert isinstance(result, GetResearchProvidersResponse)
        assert result.instructions == []

    @pytest.mark.asyncio
    async def test_get_research_providers_empty_response(self, mock_http_dependencies):
        """Test get_research_providers with empty response."""
        mock_http_dependencies["mock_make_request"].return_value = {
            "instructions": [],
            "response": [],
        }

        args = GetResearchProvidersArgs()

        result = await get_research_providers(args)

        assert isinstance(result, GetResearchProvidersResponse)
        assert result.response == []


METADATA_RESPONSE = {
    "instructions": [],
    "response": {
        "document_id": "deutsche_abc123",
        "rixml": {
            "Research": {
                "@researchID": "abc123",
                "Product": {"Content": {"Title": "Test Report"}},
            }
        },
    },
}

METADATA_FIELDS_RESPONSE = {
    "instructions": [],
    "response": {
        "fields": [
            {
                "path": "Research.Product.Content.Title",
                "kind": "element",
                "docs_pct": 100.0,
                "mean_size_pct": 0.5,
            }
        ],
        "hidden_by_default": ["ContactInfo", "EntitlementGroup", "Legal"],
        "usage": {"fields": "...", "max_list_items": "..."},
    },
}


@pytest.mark.unit
class TestGetResearchMetadata:
    """get_research_metadata is a thin pass-through returning the full source metadata record."""

    @pytest.mark.asyncio
    async def test_calls_endpoint_and_forwards_document_id(self, mock_http_dependencies):
        mock_http_dependencies["mock_make_request"].return_value = METADATA_RESPONSE

        result = await get_research_metadata(GetResearchMetadataArgs(document_id="deutsche_abc123"))

        assert isinstance(result, GetResearchMetadataResponse)
        call = mock_http_dependencies["mock_make_request"].call_args
        assert call[1]["method"] == "GET"
        assert call[1]["endpoint"] == "/chat-support/get-research-metadata"
        assert call[1]["params"]["document_id"] == "deutsche_abc123"
        assert result.response["rixml"]["Research"]["@researchID"] == "abc123"

    @pytest.mark.asyncio
    async def test_forwards_fields_and_max_list_items(self, mock_http_dependencies):
        mock_http_dependencies["mock_make_request"].return_value = METADATA_RESPONSE

        await get_research_metadata(
            GetResearchMetadataArgs(
                document_id="deutsche_abc123",
                fields="Research.Product.Content,Research.Product.Context.ProductClassifications",
                max_list_items=100,
            )
        )

        params = mock_http_dependencies["mock_make_request"].call_args[1]["params"]
        assert params["fields"] == "Research.Product.Content,Research.Product.Context.ProductClassifications"
        assert params["max_list_items"] == 100

    @pytest.mark.asyncio
    async def test_omits_unset_optional_params(self, mock_http_dependencies):
        mock_http_dependencies["mock_make_request"].return_value = METADATA_RESPONSE

        await get_research_metadata(GetResearchMetadataArgs(document_id="deutsche_abc123"))

        params = mock_http_dependencies["mock_make_request"].call_args[1]["params"]
        assert "fields" not in params
        assert "max_list_items" not in params

    @pytest.mark.asyncio
    async def test_exclude_instructions(self, mock_http_dependencies):
        mock_http_dependencies["mock_make_request"].return_value = METADATA_RESPONSE

        result = await get_research_metadata(
            GetResearchMetadataArgs(document_id="deutsche_abc123", exclude_instructions=True)
        )
        assert result.instructions == []


@pytest.mark.unit
class TestGetResearchMetadataFields:
    """get_research_metadata_fields returns the field-path catalog for fields= selection."""

    @pytest.mark.asyncio
    async def test_calls_endpoint_and_parses_catalog(self, mock_http_dependencies):
        mock_http_dependencies["mock_make_request"].return_value = METADATA_FIELDS_RESPONSE

        result = await get_research_metadata_fields(GetResearchMetadataFieldsArgs())

        assert isinstance(result, GetResearchMetadataFieldsResponse)
        call = mock_http_dependencies["mock_make_request"].call_args
        assert call[1]["method"] == "GET"
        assert call[1]["endpoint"] == "/chat-support/get-research-metadata-fields"
        assert result.response["fields"][0]["path"] == "Research.Product.Content.Title"
        assert "ContactInfo" in result.response["hidden_by_default"]

    @pytest.mark.asyncio
    async def test_exclude_instructions(self, mock_http_dependencies):
        mock_http_dependencies["mock_make_request"].return_value = METADATA_FIELDS_RESPONSE

        result = await get_research_metadata_fields(GetResearchMetadataFieldsArgs(exclude_instructions=True))
        assert result.instructions == []


RATINGS_RESPONSE = {
    "instructions": [],
    "response": {
        "document_id": "bernsteinsg_249187",
        "title": "European HPC: Pricing Power Rankings",
        "issuers": [
            {
                "name": "Beiersdorf",
                "primary": True,
                "securities": [
                    {
                        "ids": {"RIC": "BEIG.DE"},
                        "rating": {"current": "Outperform"},
                        "target_price": {"current": {"value": "129.00", "currency": "EUR"}},
                    }
                ],
            }
        ],
    },
}


@pytest.mark.unit
class TestGetResearchMetadataRatings:
    """get_research_metadata_ratings is a thin pass-through returning compact rating/target data."""

    @pytest.mark.asyncio
    async def test_calls_endpoint_and_parses(self, mock_http_dependencies):
        from aiera_mcp.tools.research.tools import get_research_metadata_ratings
        from aiera_mcp.tools.research.models import (
            GetResearchMetadataRatingsArgs,
            GetResearchMetadataRatingsResponse,
        )

        mock_http_dependencies["mock_make_request"].return_value = RATINGS_RESPONSE

        result = await get_research_metadata_ratings(GetResearchMetadataRatingsArgs(document_id="bernsteinsg_249187"))

        assert isinstance(result, GetResearchMetadataRatingsResponse)
        call = mock_http_dependencies["mock_make_request"].call_args
        assert call[1]["method"] == "GET"
        assert call[1]["endpoint"] == "/chat-support/get-research-metadata-ratings"
        assert call[1]["params"]["document_id"] == "bernsteinsg_249187"
        sec = result.response["issuers"][0]["securities"][0]
        assert sec["rating"] == {"current": "Outperform"}
        assert sec["target_price"]["current"]["value"] == "129.00"

    @pytest.mark.asyncio
    async def test_exclude_instructions(self, mock_http_dependencies):
        from aiera_mcp.tools.research.tools import get_research_metadata_ratings
        from aiera_mcp.tools.research.models import GetResearchMetadataRatingsArgs

        mock_http_dependencies["mock_make_request"].return_value = RATINGS_RESPONSE
        result = await get_research_metadata_ratings(GetResearchMetadataRatingsArgs(document_id="x", exclude_instructions=True))
        assert result.instructions == []


CURRENT_RATINGS_RESPONSE = {
    "instructions": [],
    "response": {
        "as_of": {"barclays": "2026-08-04T16:00:09Z"},
        "results": [
            {
                "identifier": "FIBK",
                "matches": [
                    {
                        "provider_id": "barclays",
                        "company": "First Interstate BancSystem, Inc.",
                        "ids": {"ticker": "FIBK", "isin": "US32055Y2019"},
                        "rating": "Underweight",
                        "sector_view": "Positive",
                        "price_target": {"value": "37.0", "currency": "USD"},
                        "analyst": "Jared Shaw",
                        "published_date": "2026-08-03",
                    }
                ],
            }
        ],
        "unmatched": ["ZZZQX"],
    },
}


@pytest.mark.unit
class TestGetCurrentRatings:
    """get_current_ratings is a thin pass-through over provider structured coverage feeds."""

    @pytest.mark.asyncio
    async def test_joins_identifiers_and_providers_into_params(self, mock_http_dependencies):
        from aiera_mcp.tools.research.tools import get_current_ratings
        from aiera_mcp.tools.research.models import (
            GetCurrentRatingsArgs,
            GetCurrentRatingsResponse,
        )

        mock_http_dependencies["mock_make_request"].return_value = CURRENT_RATINGS_RESPONSE

        result = await get_current_ratings(
            GetCurrentRatingsArgs(identifiers=["FIBK", "TEL NO", "ZZZQX"], provider_ids=["barclays"])
        )

        assert isinstance(result, GetCurrentRatingsResponse)
        call = mock_http_dependencies["mock_make_request"].call_args
        assert call[1]["method"] == "GET"
        assert call[1]["endpoint"] == "/chat-support/get-current-ratings"
        assert call[1]["params"]["identifiers"] == "FIBK,TEL NO,ZZZQX"
        assert call[1]["params"]["provider_ids"] == "barclays"
        match = result.response["results"][0]["matches"][0]
        assert match["rating"] == "Underweight"
        assert match["price_target"] == {"value": "37.0", "currency": "USD"}
        assert result.response["unmatched"] == ["ZZZQX"]

    @pytest.mark.asyncio
    async def test_commas_inside_identifiers_are_sanitized(self, mock_http_dependencies):
        # "Under Armour, Inc." must not be split by the API's comma-separated
        # parameter into "Under Armour" + "Inc." — a bare "Inc." fans out to
        # hundreds of irrelevant coverage rows (2026-08-17 fabricated-tables
        # incident). Embedded commas are replaced with spaces before joining.
        from aiera_mcp.tools.research.tools import get_current_ratings
        from aiera_mcp.tools.research.models import GetCurrentRatingsArgs

        mock_http_dependencies["mock_make_request"].return_value = CURRENT_RATINGS_RESPONSE
        await get_current_ratings(
            GetCurrentRatingsArgs(identifiers=["Under Armour, Inc.", "Arkema"])
        )
        params = mock_http_dependencies["mock_make_request"].call_args[1]["params"]
        assert params["identifiers"] == "Under Armour Inc.,Arkema"

    @pytest.mark.asyncio
    async def test_providers_default_omitted(self, mock_http_dependencies):
        from aiera_mcp.tools.research.tools import get_current_ratings
        from aiera_mcp.tools.research.models import GetCurrentRatingsArgs

        mock_http_dependencies["mock_make_request"].return_value = CURRENT_RATINGS_RESPONSE
        await get_current_ratings(GetCurrentRatingsArgs(identifiers=["FIBK"]))
        params = mock_http_dependencies["mock_make_request"].call_args[1]["params"]
        assert params["identifiers"] == "FIBK"
        assert "provider_ids" not in params

    @pytest.mark.asyncio
    async def test_exclude_instructions(self, mock_http_dependencies):
        from aiera_mcp.tools.research.tools import get_current_ratings
        from aiera_mcp.tools.research.models import GetCurrentRatingsArgs

        mock_http_dependencies["mock_make_request"].return_value = CURRENT_RATINGS_RESPONSE
        result = await get_current_ratings(GetCurrentRatingsArgs(identifiers=["x"], exclude_instructions=True))
        assert result.instructions == []
