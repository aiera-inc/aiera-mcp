#!/usr/bin/env python3

"""Property-based tests for the id-list coercion, cap and lookup helpers.

These helpers sit on the trust boundary with the MCP client: whatever shape the
model sends for an id argument must either normalize to a bounded list of
non-empty strings or be rejected before any request is made.
"""

from typing import List

import pytest
from hypothesis import example, given, strategies as st
from pydantic import ValidationError

from aiera_mcp.tools.common.batch import (
    MAX_BATCH_IDS,
    coerce_id_list,
    join_ids,
    merge_requested_ids,
    missing_ids,
)
from aiera_mcp.tools.events.models import GetEventArgs
from aiera_mcp.tools.research.models import GetResearchArgs

# An id token: printable text with no comma and no surrounding whitespace.
id_token = (
    st.text(
        alphabet=st.characters(blacklist_categories=("Cs",), blacklist_characters=","),
        min_size=1,
        max_size=40,
    )
    .map(str.strip)
    .filter(bool)
)

id_item = st.one_of(id_token, st.integers(min_value=0, max_value=10**12))
id_argument = st.one_of(
    st.none(),
    id_item,
    st.lists(id_item, max_size=15),
    st.lists(id_token, max_size=15).map(",".join),
)


def _expected(value) -> List[str]:
    """Reference normalization: strings split on commas, everything stripped, blanks dropped."""
    if value is None:
        return []
    if isinstance(value, int):
        return [str(value)]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    out: List[str] = []
    for item in value:
        out.extend(_expected(item))
    return out


@pytest.mark.unit
@given(value=id_argument)
@example(value=" a , ,b ")
@example(value=["a,b", 3])
def test_coerce_matches_reference_and_yields_clean_tokens(value):
    ids = coerce_id_list(value, "ids")
    assert ids == _expected(value)
    for requested_id in ids:
        assert requested_id and requested_id == requested_id.strip()
        assert "," not in requested_id


@pytest.mark.unit
@given(value=id_argument)
def test_join_round_trips_through_coerce(value):
    joined = join_ids(value, "ids")
    if joined is None:
        assert coerce_id_list(value, "ids") == []
    else:
        assert coerce_id_list(joined, "ids") == coerce_id_list(value, "ids")


@pytest.mark.unit
@given(
    value=st.one_of(
        st.booleans(),
        st.floats(allow_nan=False),
        st.dictionaries(st.text(max_size=3), st.integers(), max_size=3),
        st.lists(
            st.one_of(st.none(), st.booleans(), st.lists(id_token, max_size=2)),
            min_size=1,
            max_size=3,
        ),
    )
)
def test_other_shapes_are_rejected(value):
    with pytest.raises(ValueError):
        coerce_id_list(value, "ids")


@pytest.mark.unit
@given(singular=st.one_of(st.none(), id_item), plural=id_argument)
@example(singular="1", plural=["1", "1", "1"])
def test_merge_dedupes_preserves_order_and_enforces_the_cap(singular, plural):
    distinct: List[str] = []
    for requested_id in _expected(singular) + _expected(plural):
        if requested_id not in distinct:
            distinct.append(requested_id)

    if not distinct:
        with pytest.raises(ValueError, match="At least one id"):
            merge_requested_ids([singular, plural], "ids")
        assert merge_requested_ids([singular, plural], "ids", require=False) == []
    elif len(distinct) > MAX_BATCH_IDS:
        with pytest.raises(ValueError, match=f"At most {MAX_BATCH_IDS}"):
            merge_requested_ids([singular, plural], "ids")
    else:
        assert merge_requested_ids([singular, plural], "ids") == distinct


@pytest.mark.unit
@given(singular=st.one_of(st.none(), id_item), plural=id_argument)
def test_args_models_accept_exactly_what_the_helper_accepts(singular, plural):
    """An Args model validates iff the merged ids are between 1 and the cap."""
    try:
        expected = merge_requested_ids([singular, plural], "ids")
    except ValueError:
        expected = None

    for model, fields in (
        (GetEventArgs, ("event_id", "event_ids")),
        (GetResearchArgs, ("document_id", "document_ids")),
    ):
        kwargs = {fields[0]: singular, fields[1]: plural}
        if model is GetResearchArgs and isinstance(singular, int):
            kwargs[fields[0]] = str(singular)  # document_id is a string argument
        if expected is None:
            with pytest.raises(ValidationError):
                model(**kwargs)
        else:
            assert model(**kwargs).requested_ids() == expected


@pytest.mark.unit
@given(
    requested=st.lists(id_token, min_size=1, max_size=MAX_BATCH_IDS, unique=True),
    data=st.data(),
)
def test_missing_ids_is_exactly_the_requested_minus_returned(requested, data):
    returned = data.draw(st.lists(st.sampled_from(requested), unique=True))
    extra = data.draw(st.lists(id_token, max_size=3))
    items = [{"event_id": r} for r in returned] + [{"event_id": e} for e in extra]

    missing = missing_ids(requested, items, ("event_id",))
    if not items:
        assert missing is None
    else:
        expected = [r for r in requested if r not in returned]
        assert missing == (expected or None)
