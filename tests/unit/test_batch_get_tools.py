#!/usr/bin/env python3

"""Batch behaviour of the eight get_ tools (several ids per call).

The find-backed tools (events, filings, company docs, Third Bridge) send every id in
one request and compare what came back. The single-document tools (research,
research metadata, ratings, sales commentary) fan out one request per id and merge.
"""

import pytest

from aiera_mcp.tools.company_docs.models import GetCompanyDocArgs
from aiera_mcp.tools.company_docs.tools import get_company_doc
from aiera_mcp.tools.events.models import GetEventArgs
from aiera_mcp.tools.events.tools import get_event
from aiera_mcp.tools.filings.models import GetFilingArgs
from aiera_mcp.tools.filings.tools import get_filing
from aiera_mcp.tools.research.models import (
    GetResearchArgs,
    GetResearchMetadataArgs,
    GetResearchMetadataRatingsArgs,
)
from aiera_mcp.tools.research.tools import (
    get_research,
    get_research_metadata,
    get_research_metadata_ratings,
)
from aiera_mcp.tools.sales_commentary.models import GetSalesCommentaryArgs
from aiera_mcp.tools.sales_commentary.tools import get_sales_commentary
from aiera_mcp.tools.third_bridge.models import GetThirdBridgeEventArgs
from aiera_mcp.tools.third_bridge.tools import get_third_bridge_event


def _find_response(items):
    return {"instructions": ["base"], "response": {"data": items, "pagination": {}}}


@pytest.mark.unit
class TestFindBackedBatch:
    @pytest.mark.asyncio
    async def test_get_event_sends_all_ids_in_one_request(self, mock_http_dependencies):
        mock = mock_http_dependencies["mock_make_request"]
        mock.return_value = _find_response([{"event_id": 1}, {"event_id": 3}])

        result = await get_event(GetEventArgs(event_ids=[1, "2", 3]))

        mock.assert_called_once()
        params = mock.call_args[1]["params"]
        assert params["event_ids"] == "1,2,3"
        assert "event_id" not in params
        assert params["include_transcripts"] == "true"
        assert result.error is None
        assert result.not_found == ["2"]
        assert len(result.response["data"]) == 2

    @pytest.mark.asyncio
    async def test_get_event_singular_and_plural_are_merged(
        self, mock_http_dependencies
    ):
        mock = mock_http_dependencies["mock_make_request"]
        mock.return_value = _find_response([{"event_id": 1}, {"event_id": 2}])

        result = await get_event(GetEventArgs(event_id=2, event_ids="1,2"))

        assert mock.call_args[1]["params"]["event_ids"] == "2,1"
        assert result.not_found is None

    @pytest.mark.asyncio
    async def test_get_event_batch_with_nothing_found_is_an_error(
        self, mock_http_dependencies
    ):
        mock_http_dependencies["mock_make_request"].return_value = _find_response([])

        result = await get_event(GetEventArgs(event_ids=["1", "2"]))

        assert result.error.startswith("No events found for event_ids '1,2'")
        assert result.not_found is None

    @pytest.mark.asyncio
    async def test_single_id_keeps_the_single_error_text(self, mock_http_dependencies):
        mock_http_dependencies["mock_make_request"].return_value = _find_response([])

        result = await get_event(GetEventArgs(event_id="9"))

        assert result.error.startswith("Event not found for event_id '9'")
        assert result.not_found is None

    @pytest.mark.asyncio
    async def test_not_found_is_skipped_on_a_compacted_body(
        self, mock_http_dependencies
    ):
        mock_http_dependencies["mock_make_request"].return_value = {
            "instructions": [],
            "response": {"compacted": True, "summary": "two events"},
        }

        result = await get_event(GetEventArgs(event_ids=["1", "2"], compact=True))

        assert result.error is None
        assert result.not_found is None

    @pytest.mark.asyncio
    async def test_get_filing_batch(self, mock_http_dependencies):
        mock = mock_http_dependencies["mock_make_request"]
        mock.return_value = _find_response([{"filing_id": "10"}])

        result = await get_filing(GetFilingArgs(filing_ids="10,11"))

        params = mock.call_args[1]["params"]
        assert params["filing_ids"] == "10,11"
        assert params["include_content"] == "true"
        assert "filing_id" not in params
        assert result.not_found == ["11"]

    @pytest.mark.asyncio
    async def test_get_company_doc_batch_and_not_found_error(
        self, mock_http_dependencies
    ):
        mock = mock_http_dependencies["mock_make_request"]
        mock.return_value = _find_response(
            [{"company_doc_id": 5}, {"company_doc_id": 6}]
        )

        result = await get_company_doc(GetCompanyDocArgs(company_doc_ids=[5, 6, 7]))

        assert mock.call_args[1]["params"]["company_doc_ids"] == "5,6,7"
        assert result.not_found == ["7"]

        mock.return_value = _find_response([])
        result = await get_company_doc(GetCompanyDocArgs(company_doc_id="5"))
        assert result.error.startswith(
            "Company document not found for company_doc_id '5'"
        )

    @pytest.mark.asyncio
    async def test_get_third_bridge_event_mixed_ids(self, mock_http_dependencies):
        mock = mock_http_dependencies["mock_make_request"]
        mock.return_value = _find_response(
            [
                {"event_id": "abc", "aiera_event_id": 1},
                {"event_id": "def", "aiera_event_id": 2},
            ]
        )

        result = await get_third_bridge_event(
            GetThirdBridgeEventArgs(
                thirdbridge_event_ids=["abc", "zzz"],
                aiera_event_id=2,
                aiera_event_ids=[3],
            )
        )

        params = mock.call_args[1]["params"]
        assert params["event_ids"] == "abc,zzz"
        assert params["aiera_event_ids"] == "2,3"
        assert "event_id" not in params and "aiera_event_id" not in params
        assert "thirdbridge_event_ids" not in params
        assert result.not_found == ["zzz", "3"]

    @pytest.mark.asyncio
    async def test_get_third_bridge_event_only_sends_the_kind_given(
        self, mock_http_dependencies
    ):
        mock = mock_http_dependencies["mock_make_request"]
        mock.return_value = _find_response([])

        result = await get_third_bridge_event(
            GetThirdBridgeEventArgs(aiera_event_ids="7")
        )

        params = mock.call_args[1]["params"]
        assert params["aiera_event_ids"] == "7"
        assert "event_ids" not in params
        assert "Third Bridge event not found" in result.error

    def test_third_bridge_cap_spans_both_kinds(self):
        with pytest.raises(ValueError, match="At most 10"):
            GetThirdBridgeEventArgs(
                thirdbridge_event_ids=[f"tb{i}" for i in range(6)],
                aiera_event_ids=list(range(5)),
            )


def _research_doc(document_id, extra=None):
    return {
        "instructions": ["base"],
        "response": {"result": [{"title": f"doc {document_id}", **(extra or {})}]},
    }


@pytest.mark.unit
class TestSingleDocumentFanOut:
    @pytest.mark.asyncio
    async def test_get_research_single_id_is_unchanged(self, mock_http_dependencies):
        mock = mock_http_dependencies["mock_make_request"]
        mock.return_value = _research_doc("a")

        result = await get_research(GetResearchArgs(document_ids=["a"]))

        mock.assert_called_once()
        params = mock.call_args[1]["params"]
        assert params["document_id"] == "a"
        assert "document_ids" not in params
        assert params["include_content"] == "true"
        assert result.response == {"result": [{"title": "doc a"}]}
        assert result.not_found is None and result.errors is None

    @pytest.mark.asyncio
    async def test_get_research_fans_out_and_merges(self, mock_http_dependencies):
        mock = mock_http_dependencies["mock_make_request"]

        async def by_id(**kwargs):
            document_id = kwargs["params"]["document_id"]
            if document_id == "missing":
                return {"instructions": ["base"], "response": {"result": []}}
            if document_id == "broken":
                return {
                    "response": {
                        "error": "upstream timeout",
                        "error_code": "timeout",
                        "retryable": True,
                    }
                }
            return _research_doc(document_id)

        mock.side_effect = by_id

        result = await get_research(
            GetResearchArgs(document_id="a", document_ids=["missing", "b", "broken"])
        )

        assert mock.call_count == 4
        sent = {
            c[1]["params"]["document_id"]: c[1]["params"] for c in mock.call_args_list
        }
        assert all(p["include_content"] == "true" for p in sent.values())
        assert all("document_ids" not in p for p in sent.values())
        assert sent["a"]["include_base_instructions"] is True
        assert sent["b"]["include_base_instructions"] is False

        assert result.response == {
            "result": [
                {"title": "doc a", "document_id": "a"},
                {"title": "doc b", "document_id": "b"},
            ]
        }
        assert result.instructions == ["base"]
        assert result.not_found == ["missing"]
        assert result.errors == [
            {
                "document_id": "broken",
                "error": "upstream timeout",
                "error_code": "timeout",
                "retryable": True,
            }
        ]
        assert result.error is None

    @pytest.mark.asyncio
    async def test_exclude_instructions_applies_to_the_merged_response(
        self, mock_http_dependencies
    ):
        mock_http_dependencies["mock_make_request"].return_value = _research_doc("x")

        result = await get_research(
            GetResearchArgs(document_ids=["a", "b"], exclude_instructions=True)
        )

        assert result.instructions == []
        assert len(result.response["result"]) == 2

    @pytest.mark.asyncio
    async def test_all_ids_raising_propagates_like_a_single_call(
        self, mock_http_dependencies
    ):
        mock_http_dependencies["mock_make_request"].side_effect = PermissionError("401")

        with pytest.raises(PermissionError):
            await get_research(GetResearchArgs(document_ids=["a", "b"]))

    @pytest.mark.asyncio
    async def test_one_id_raising_is_recorded_per_id(self, mock_http_dependencies):
        mock = mock_http_dependencies["mock_make_request"]

        async def by_id(**kwargs):
            if kwargs["params"]["document_id"] == "b":
                raise RuntimeError("Network error calling Aiera API")
            return _research_doc("a")

        mock.side_effect = by_id

        result = await get_research(GetResearchArgs(document_ids=["a", "b"]))

        assert [d["document_id"] for d in result.response["result"]] == ["a"]
        assert result.errors == [
            {
                "document_id": "b",
                "error": "Network error calling Aiera API",
                "error_code": "error",
                "retryable": False,
            }
        ]

    @pytest.mark.asyncio
    async def test_nothing_found_sets_the_error_triple(self, mock_http_dependencies):
        mock_http_dependencies["mock_make_request"].return_value = {
            "instructions": [],
            "response": {"result": []},
        }

        result = await get_research(GetResearchArgs(document_ids=["a", "b"]))

        assert result.response == {"result": []}
        assert result.not_found == ["a", "b"]
        assert result.error == "None of the requested ids were found: a,b."
        assert result.error_code == "not_found"
        assert result.retryable is False

    @pytest.mark.asyncio
    async def test_get_research_metadata_batch_returns_documents(
        self, mock_http_dependencies
    ):
        mock = mock_http_dependencies["mock_make_request"]

        async def by_id(**kwargs):
            document_id = kwargs["params"]["document_id"]
            if document_id == "gone":
                return {
                    "response": {
                        "error": "not found",
                        "error_code": "not_found_or_not_entitled",
                        "retryable": False,
                    }
                }
            return {
                "instructions": [],
                "response": {"document_id": document_id, "rixml": {"id": document_id}},
            }

        mock.side_effect = by_id

        result = await get_research_metadata(
            GetResearchMetadataArgs(document_ids="x,gone,y", fields="Research.Product")
        )

        assert all(
            c[1]["params"]["fields"] == "Research.Product" for c in mock.call_args_list
        )
        assert all(
            c[1]["endpoint"] == "/chat-support/get-research-metadata"
            for c in mock.call_args_list
        )
        assert result.response == {
            "documents": [
                {"document_id": "x", "rixml": {"id": "x"}},
                {"document_id": "y", "rixml": {"id": "y"}},
            ]
        }
        assert result.not_found == ["gone"]
        assert result.errors is None

    @pytest.mark.asyncio
    async def test_get_research_metadata_single_id_shape_is_unchanged(
        self, mock_http_dependencies
    ):
        mock_http_dependencies["mock_make_request"].return_value = {
            "instructions": [],
            "response": {"document_id": "x", "rixml": {}},
        }

        result = await get_research_metadata(GetResearchMetadataArgs(document_id="x"))

        assert result.response == {"document_id": "x", "rixml": {}}
        assert (
            mock_http_dependencies["mock_make_request"].call_args[1]["params"][
                "document_id"
            ]
            == "x"
        )

    @pytest.mark.asyncio
    async def test_get_research_metadata_ratings_batch(self, mock_http_dependencies):
        mock = mock_http_dependencies["mock_make_request"]

        async def by_id(**kwargs):
            document_id = kwargs["params"]["document_id"]
            return {"instructions": [], "response": {"issuers": [], "doc": document_id}}

        mock.side_effect = by_id

        result = await get_research_metadata_ratings(
            GetResearchMetadataRatingsArgs(document_ids=["r1", "r2"])
        )

        assert all(
            c[1]["endpoint"] == "/chat-support/get-research-metadata-ratings"
            for c in mock.call_args_list
        )
        assert result.response == {
            "documents": [
                {"issuers": [], "doc": "r1", "document_id": "r1"},
                {"issuers": [], "doc": "r2", "document_id": "r2"},
            ]
        }

    @pytest.mark.asyncio
    async def test_get_sales_commentary_batch(self, mock_http_dependencies):
        mock = mock_http_dependencies["mock_make_request"]

        async def by_id(**kwargs):
            document_id = kwargs["params"]["document_id"]
            if document_id == "sc-2":
                return {"instructions": [], "response": {"result": []}}
            return {
                "instructions": ["sc"],
                "response": {
                    "result": [{"subject": document_id, "prose_available": True}]
                },
            }

        mock.side_effect = by_id

        result = await get_sales_commentary(
            GetSalesCommentaryArgs(document_ids=["sc-1", "sc-2", "sc-3"])
        )

        assert mock.call_count == 3
        assert all(
            c[1]["endpoint"] == "/chat-support/find-sales-commentary"
            for c in mock.call_args_list
        )
        assert all(
            c[1]["params"]["include_content"] == "true" for c in mock.call_args_list
        )
        assert [d["subject"] for d in result.response["result"]] == ["sc-1", "sc-3"]
        assert result.not_found == ["sc-2"]
        assert result.instructions == ["sc"]

    @pytest.mark.asyncio
    async def test_get_sales_commentary_single_id_is_unchanged(
        self, mock_http_dependencies
    ):
        mock = mock_http_dependencies["mock_make_request"]
        mock.return_value = {
            "instructions": [],
            "response": {"result": [{"subject": "s"}]},
        }

        result = await get_sales_commentary(GetSalesCommentaryArgs(document_id="sc-1"))

        mock.assert_called_once()
        assert mock.call_args[1]["params"]["document_id"] == "sc-1"
        assert result.response == {"result": [{"subject": "s"}]}
