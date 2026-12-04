"""The list tools tell the model to read the stated count, and pass the counts through (CORE-3762)."""

import pytest

from aiera_mcp.tools.equities.models import (
    GetAvailableIndexesArgs,
    GetAvailableIndexesResponse,
    GetAvailableWatchlistsArgs,
    GetSectorsAndSubsectorsArgs,
    GetSectorsSubsectorsResponse,
)


@pytest.mark.parametrize(
    "args_model,field",
    [
        (GetAvailableIndexesArgs, "pagination.total_count"),
        (GetAvailableWatchlistsArgs, "pagination.total_count"),
        (GetSectorsAndSubsectorsArgs, "total_subsector_count"),
    ],
)
def test_the_description_says_to_report_the_stated_count(args_model, field):
    description = args_model.__doc__

    assert field in description
    assert "do not count" in description


def test_the_index_count_reaches_the_caller():
    raw = {
        "response": {
            "pagination": {"total_count": 191, "current_page": 1, "total_pages": 1, "page_size": 191},
            "data": [{"index_id": 53, "name": "S&P 500", "short_name": "SPX"}],
        }
    }

    dumped = GetAvailableIndexesResponse.model_validate(raw).model_dump()

    assert dumped["response"]["pagination"]["total_count"] == 191


def test_the_subsector_counts_reach_the_caller():
    raw = {
        "response": {
            "pagination": {"total_count": 1, "current_page": 1, "total_pages": 1, "page_size": 25},
            "total_subsector_count": 2,
            "data": [{"sector_id": 1, "name": "Energy", "subsector_count": 2, "subsectors": [{}, {}]}],
        }
    }

    dumped = GetSectorsSubsectorsResponse.model_validate(raw).model_dump()

    assert dumped["response"]["total_subsector_count"] == 2
    assert dumped["response"]["data"][0]["subsector_count"] == 2
