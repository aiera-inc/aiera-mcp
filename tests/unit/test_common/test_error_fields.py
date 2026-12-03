"""error_code and retryable reach the caller beside error (CORE-5887).

The API returns a failed call as a normal result with an "error" message. It now adds
error_code and retryable; the response models must carry them, or they are dropped on the way out.
"""

from aiera_mcp.tools.company_docs.models import FindCompanyDocsArgs, FindCompanyDocsResponse
from aiera_mcp.tools.research.models import GetResearchResponse


def test_error_code_and_retryable_survive_the_response_model():
    raw = {
        "error": "This research document exists, but the user is not entitled to it. Do not retry.",
        "error_code": "not_entitled",
        "retryable": False,
    }

    dumped = GetResearchResponse.model_validate(raw).model_dump()

    assert dumped["error"] == raw["error"]
    assert dumped["error_code"] == "not_entitled"
    assert dumped["retryable"] is False


def test_a_successful_result_has_no_error_fields_set():
    dumped = FindCompanyDocsResponse.model_validate({"response": {"result": []}}).model_dump()

    assert dumped["error"] is None and dumped["error_code"] is None and dumped["retryable"] is None


def test_an_error_nested_under_response_passes_through_unchanged():
    nested = {"error": "query exceeded its time budget", "error_code": "timeout", "retryable": False}

    dumped = FindCompanyDocsResponse.model_validate({"instructions": ["x"], "response": nested}).model_dump()

    assert dumped["response"] == nested


def test_the_error_fields_are_described_in_the_output_schema():
    properties = GetResearchResponse.model_json_schema()["properties"]

    assert "not_entitled" in properties["error_code"]["description"]
    assert "unchanged" in properties["retryable"]["description"]


def test_find_company_docs_documents_its_time_budget():
    description = FindCompanyDocsArgs.__doc__

    assert "SIZE LIMIT" in description
    assert "no fixed company limit" in description
    assert "error_code='timeout'" in description
