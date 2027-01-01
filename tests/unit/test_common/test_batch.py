#!/usr/bin/env python3

"""Unit tests for the batch retrieval helpers shared by the get_ tools."""

import pytest
from pydantic import ValidationError

from aiera_mcp.tools.common.batch import (
    MAX_BATCH_IDS,
    DocumentBatch,
    coerce_id_list,
    dedupe_instructions,
    fetch_documents_by_id,
    fetch_each,
    join_ids,
    merge_requested_ids,
    missing_ids,
    not_found_message,
    response_error,
)
from aiera_mcp.tools.common.models import BatchLookupResponse
from aiera_mcp.tools.registry import TOOL_REGISTRY

BATCH_TOOLS = {
    "get_event": ("event_id", "event_ids"),
    "get_filing": ("filing_id", "filing_ids"),
    "get_company_doc": ("company_doc_id", "company_doc_ids"),
    "get_third_bridge_event": ("thirdbridge_event_id", "thirdbridge_event_ids"),
    "get_research": ("document_id", "document_ids"),
    "get_research_metadata": ("document_id", "document_ids"),
    "get_research_metadata_ratings": ("document_id", "document_ids"),
    "get_sales_commentary": ("document_id", "document_ids"),
}


@pytest.mark.unit
class TestCoerceIdList:
    def test_none_is_empty(self):
        assert coerce_id_list(None, "ids") == []

    def test_int_and_str(self):
        assert coerce_id_list(12, "ids") == ["12"]
        assert coerce_id_list(" 12 ", "ids") == ["12"]

    def test_comma_separated_string_drops_blanks(self):
        assert coerce_id_list("a, b,,c ,", "ids") == ["a", "b", "c"]

    def test_list_of_mixed_items(self):
        assert coerce_id_list(["a", 2, "c,d"], "ids") == ["a", "2", "c", "d"]

    @pytest.mark.parametrize("bad", [True, 1.5, {"a": 1}, [["a"]], [None], [True]])
    def test_rejects_other_types(self, bad):
        with pytest.raises(ValueError, match="ids"):
            coerce_id_list(bad, "ids")

    def test_join_ids(self):
        assert join_ids(["a", "b"], "ids") == "a,b"
        assert join_ids("", "ids") is None
        assert join_ids(None, "ids") is None


@pytest.mark.unit
class TestMergeRequestedIds:
    def test_dedupes_preserving_order(self):
        assert merge_requested_ids(["b", "a,b,c"], "ids") == ["b", "a", "c"]

    def test_requires_an_id(self):
        with pytest.raises(ValueError, match="At least one id"):
            merge_requested_ids([None, ""], "ids")
        assert merge_requested_ids([None, ""], "ids", require=False) == []

    def test_cap_counts_distinct_ids(self):
        ids = [str(i) for i in range(MAX_BATCH_IDS)]
        assert merge_requested_ids([ids[0], ids], "ids") == ids
        with pytest.raises(ValueError, match=f"At most {MAX_BATCH_IDS}"):
            merge_requested_ids([ids + ["extra"]], "ids")


@pytest.mark.unit
class TestLookupHelpers:
    def test_not_found_message_single_and_batch(self):
        single = not_found_message("Event", "event_id", ["1"], "find_events")
        assert single.startswith("Event not found for event_id '1'")
        batch = not_found_message("Event", "event_id", ["1", "2"], "find_events")
        assert batch.startswith("No events found for event_ids '1,2'")

    def test_missing_ids(self):
        items = [{"event_id": 1}, {"event_id": "3"}]
        assert missing_ids(["1", "2", "3"], items, ("event_id",)) == ["2"]
        assert missing_ids(["1", "3"], items, ("event_id",)) is None

    def test_missing_ids_is_none_when_items_carry_no_id(self):
        assert missing_ids(["1"], [{"title": "x"}], ("event_id",)) is None
        assert missing_ids(["1"], "not a list", ("event_id",)) is None

    def test_missing_ids_matches_any_key(self):
        items = [{"event_id": "abc", "aiera_event_id": 7}]
        assert missing_ids(
            ["abc", "7", "8"], items, ("event_id", "aiera_event_id")
        ) == ["8"]

    def test_dedupe_instructions(self):
        raws = [{"instructions": ["a", "b"]}, {"instructions": ["b", "c"]}, "junk", {}]
        assert dedupe_instructions(raws) == ["a", "b", "c"]

    def test_response_error_top_level_and_nested(self):
        assert response_error({"error": "x", "error_code": "not_found"}) == {
            "error": "x",
            "error_code": "not_found",
            "retryable": None,
        }
        nested = {"instructions": [], "response": {"error": "y", "retryable": True}}
        assert response_error(nested)["retryable"] is True
        assert response_error({"response": {"result": []}}) is None
        assert response_error("text") is None


@pytest.mark.unit
class TestFetchEach:
    @pytest.mark.asyncio
    async def test_keeps_request_order_and_bounds_concurrency(self):
        import asyncio

        in_flight = 0
        peak = 0

        async def fetch(requested_id, position):
            nonlocal in_flight, peak
            in_flight += 1
            peak = max(peak, in_flight)
            await asyncio.sleep(0.01 * (5 - position))  # later ids finish first
            in_flight -= 1
            return {"id": requested_id, "position": position}

        results = await fetch_each(["a", "b", "c", "d", "e"], fetch, concurrency=2)
        assert [r["id"] for r in results] == ["a", "b", "c", "d", "e"]
        assert [r["position"] for r in results] == [0, 1, 2, 3, 4]
        assert peak <= 2

    @pytest.mark.asyncio
    async def test_partial_failure_is_returned_per_id(self):
        async def fetch(requested_id, position):
            if requested_id == "b":
                raise RuntimeError("boom")
            return {"id": requested_id}

        results = await fetch_each(["a", "b"], fetch)
        assert results[0] == {"id": "a"}
        assert isinstance(results[1], RuntimeError)

    @pytest.mark.asyncio
    async def test_total_failure_reraises_the_first_exception(self):
        async def fetch(requested_id, position):
            raise PermissionError(f"denied {requested_id}")

        with pytest.raises(PermissionError, match="denied a"):
            await fetch_each(["a", "b"], fetch)


@pytest.mark.unit
class TestDocumentBatch:
    def test_result_list_unwrapping(self):
        batch = DocumentBatch("document_id")
        batch.add("d1", {"response": {"result": [{"title": "one"}]}}, True)
        batch.add("d2", {"response": {"result": []}}, True)
        batch.add(
            "d3", {"response": {"error": "gone", "error_code": "not_found"}}, True
        )
        batch.add(
            "d4",
            {"response": {"error": "slow", "error_code": "timeout", "retryable": True}},
            True,
        )
        batch.add("d5", RuntimeError("network"), True)

        assert batch.documents == [{"title": "one", "document_id": "d1"}]
        assert batch.not_found == ["d2", "d3"]
        assert [e["document_id"] for e in batch.errors] == ["d4", "d5"]
        assert batch.errors[0]["retryable"] is True
        assert batch.errors[1] == {
            "document_id": "d5",
            "error": "network",
            "error_code": "error",
            "retryable": False,
        }

    def test_document_body_passthrough(self):
        batch = DocumentBatch("document_id")
        batch.add("d1", {"response": {"rixml": {}}}, False)
        batch.add("d2", {"response": {"compacted": True, "summary": "s"}}, False)
        batch.add("d3", {"instructions": []}, False)
        assert batch.documents == [
            {"rixml": {}, "document_id": "d1"},
            {"compacted": True, "summary": "s", "document_id": "d2"},
        ]
        assert batch.not_found == ["d3"]

    def test_apply_sets_fields_and_merges_instructions(self):
        batch = DocumentBatch("document_id")
        batch.add(
            "d1", {"instructions": ["i1"], "response": {"result": [{"a": 1}]}}, True
        )
        batch.add(
            "d2", {"instructions": ["i1", "i2"], "response": {"result": []}}, True
        )
        response = batch.apply(BatchLookupResponse(), {"result": batch.documents})
        assert response.instructions == ["i1", "i2"]
        assert response.response == {"result": [{"a": 1, "document_id": "d1"}]}
        assert response.not_found == ["d2"]
        assert response.errors is None
        assert response.error is None

    def test_apply_reports_error_when_nothing_was_retrieved(self):
        batch = DocumentBatch("document_id")
        batch.add("d1", {"response": {"result": []}}, True)
        response = batch.apply(BatchLookupResponse(), {"result": []})
        assert response.error == "None of the requested ids were found: d1."
        assert response.error_code == "not_found"
        assert response.retryable is False

        batch = DocumentBatch("document_id")
        batch.add(
            "d1",
            {
                "response": {
                    "error": "rate",
                    "error_code": "rate_limited",
                    "retryable": True,
                }
            },
            True,
        )
        batch.add("d2", {"response": {"result": []}}, True)
        response = batch.apply(BatchLookupResponse(), {"result": []})
        assert (response.error, response.error_code, response.retryable) == (
            "rate",
            "rate_limited",
            True,
        )
        assert response.not_found == ["d2"]

    @pytest.mark.asyncio
    async def test_fetch_documents_by_id_sends_base_instructions_once(self):
        calls = []

        async def request(params):
            calls.append(params)
            return {"response": {"result": [{"id": params["document_id"]}]}}

        batch = await fetch_documents_by_id(
            ["a", "b"], {"include_base_instructions": True, "x": "y"}, request
        )
        assert sorted(c["document_id"] for c in calls) == ["a", "b"]
        by_id = {c["document_id"]: c for c in calls}
        assert by_id["a"]["include_base_instructions"] is True
        assert by_id["b"]["include_base_instructions"] is False
        assert all(c["x"] == "y" for c in calls)
        assert [d["id"] for d in batch.documents] == ["a", "b"]


@pytest.mark.unit
class TestBatchToolContracts:
    """The eight get_ tools advertise the batch argument and its cap to the client."""

    @pytest.mark.parametrize("tool_name", sorted(BATCH_TOOLS))
    def test_schema_declares_both_arguments_and_neither_is_required(self, tool_name):
        singular, plural = BATCH_TOOLS[tool_name]
        schema = TOOL_REGISTRY[tool_name]["input_schema"]
        assert singular in schema["properties"]
        assert plural in schema["properties"]
        assert singular not in schema.get("required", [])
        assert plural not in schema.get("required", [])
        assert str(MAX_BATCH_IDS) in schema["properties"][plural]["description"]

    @pytest.mark.parametrize("tool_name", sorted(BATCH_TOOLS))
    def test_description_mentions_the_batch_cap(self, tool_name):
        description = TOOL_REGISTRY[tool_name]["description"]
        assert "BATCH" in description
        assert f"up to {MAX_BATCH_IDS} ids" in description
        assert "sequential" not in description
        assert "one event_id per call" not in description

    @pytest.mark.parametrize("tool_name", sorted(BATCH_TOOLS))
    def test_cap_is_enforced_before_any_request(self, tool_name):
        singular, plural = BATCH_TOOLS[tool_name]
        args_model = TOOL_REGISTRY[tool_name]["args_model"]
        with pytest.raises(ValidationError, match=f"At most {MAX_BATCH_IDS}"):
            args_model(**{plural: [str(i) for i in range(MAX_BATCH_IDS + 1)]})
        with pytest.raises(ValidationError, match="At least one"):
            args_model()
        args = args_model(**{singular: "1", plural: ["1", "2"]})
        assert args.requested_ids() == ["1", "2"]
