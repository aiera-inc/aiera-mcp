#!/usr/bin/env python3

"""Batch retrieval helpers shared by the ``get_`` tools.

Every ``get_`` tool accepts one id through its singular argument and up to
``MAX_BATCH_IDS`` ids through a plural one. The helpers here normalize those
arguments (list or comma-separated string, strings or integers), enforce the cap,
detect ids the API returned nothing for, and fan out one request per id for
endpoints that only look up a single document at a time.
"""

import asyncio
from typing import (
    Any,
    Awaitable,
    Callable,
    Dict,
    Iterable,
    List,
    Optional,
    Sequence,
    Union,
)

# Hard cap on the number of ids one call may request. find-style endpoints clamp
# page_size to 25 server-side, so this keeps a batch within a single page, and it
# bounds the fan-out for the single-document endpoints.
MAX_BATCH_IDS = 10

# How many single-document requests run at once during a fan-out.
BATCH_CONCURRENCY = 5

# error_code values that mean "the id does not exist (or is not visible)", as
# opposed to a failure of the request itself.
NOT_FOUND_ERROR_CODES = frozenset({"not_found", "not_found_or_not_entitled"})

IdArgument = Optional[Union[str, int, List[Union[str, int]]]]


def coerce_id_list(value: Any, field_name: str) -> List[str]:
    """Normalize an id argument into a list of non-empty id strings.

    Args:
        value: ``None``, one id (string or integer), a comma-separated string of
            ids, or a list of strings and integers. Items of a list may themselves
            be comma-separated strings.
        field_name: Name of the argument, used in the error message.

    Returns:
        The ids as stripped strings, in the order given, blanks dropped. Duplicates
        are kept; see ``merge_requested_ids``.

    Raises:
        ValueError: When the value is a boolean, a nested list, or any other type.
    """
    if value is None:
        return []
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be an id, not a boolean")
    if isinstance(value, int):
        return [str(value)]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    if isinstance(value, (list, tuple)):
        ids: List[str] = []
        for item in value:
            if isinstance(item, bool) or not isinstance(item, (str, int)):
                raise ValueError(
                    f"{field_name} must be a list of strings or integers, "
                    f"got {type(item).__name__}"
                )
            ids.extend(coerce_id_list(item, field_name))
        return ids
    raise ValueError(
        f"{field_name} must be a string, an integer or a list of them, "
        f"got {type(value).__name__}"
    )


def join_ids(value: Any, field_name: str) -> Optional[str]:
    """Normalize an id argument to the comma-separated wire form, or ``None``.

    Meant for ``mode="before"`` field validators: the stored value is always a
    string, so ``model_dump`` and the JSON schema stay simple.

    Args:
        value: Anything ``coerce_id_list`` accepts.
        field_name: Name of the argument, used in the error message.

    Returns:
        ``"id1,id2"`` or ``None`` when no id was given.

    Raises:
        ValueError: As ``coerce_id_list``.
    """
    ids = coerce_id_list(value, field_name)
    return ",".join(ids) if ids else None


def merge_requested_ids(
    values: Iterable[Any], field_name: str, require: bool = True
) -> List[str]:
    """Combine the singular and plural id arguments into one bounded list.

    Args:
        values: The raw argument values, singular first.
        field_name: Name used in error messages (the plural argument).
        require: When true, an empty result is an error.

    Returns:
        The distinct ids in first-seen order.

    Raises:
        ValueError: When no id was given (and ``require``), or when more than
            ``MAX_BATCH_IDS`` distinct ids were given.
    """
    ids: List[str] = []
    for value in values:
        for requested_id in coerce_id_list(value, field_name):
            if requested_id not in ids:
                ids.append(requested_id)
    if require and not ids:
        raise ValueError(f"At least one id is required in {field_name}.")
    if len(ids) > MAX_BATCH_IDS:
        raise ValueError(
            f"At most {MAX_BATCH_IDS} ids per call ({len(ids)} given in {field_name}). "
            "Split the request into smaller batches."
        )
    return ids


def not_found_message(
    label: str, field_name: str, ids: Sequence[str], discover_with: str
) -> str:
    """Build the error text for a lookup that returned nothing.

    Args:
        label: Human name of the item, e.g. ``"Event"``.
        field_name: The singular argument name, e.g. ``"event_id"``.
        ids: The ids that were requested.
        discover_with: Tool names that return valid ids.

    Returns:
        The message for ``BaseAieraResponse.error``.
    """
    if len(ids) == 1:
        return (
            f"{label} not found for {field_name} '{ids[0]}'. The {label.lower()} may not "
            f"exist or the ID may be invalid. Use {discover_with} to discover valid IDs."
        )
    return (
        f"No {label.lower()}s found for {field_name}s '{','.join(ids)}'. The IDs may not "
        f"exist or may be invalid. Use {discover_with} to discover valid IDs."
    )


def missing_ids(
    requested: Sequence[str], items: Any, id_keys: Sequence[str]
) -> Optional[List[str]]:
    """Return the requested ids that no returned item carries.

    Args:
        requested: Ids the caller asked for.
        items: The ``data`` list of the API response.
        id_keys: Item keys that may hold an id (compared as strings).

    Returns:
        The missing ids in request order, or ``None`` when nothing is missing or
        when the items carry none of ``id_keys`` (so nothing can be concluded).
    """
    if not isinstance(items, list):
        return None
    found = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        for key in id_keys:
            if item.get(key) is not None:
                found.add(str(item[key]))
    if not found:
        return None
    missing = [requested_id for requested_id in requested if requested_id not in found]
    return missing or None


def dedupe_instructions(responses: Iterable[Any]) -> List[str]:
    """Union the ``instructions`` lists of several API responses, in order, once each.

    Args:
        responses: Raw API response bodies.

    Returns:
        The distinct instruction strings.
    """
    seen: List[str] = []
    for raw in responses:
        if not isinstance(raw, dict):
            continue
        for instruction in raw.get("instructions") or []:
            if instruction not in seen:
                seen.append(instruction)
    return seen


def response_error(raw: Any) -> Optional[Dict[str, Any]]:
    """Extract the error triple from an API response, wherever the API put it.

    Args:
        raw: A raw API response body.

    Returns:
        ``{"error", "error_code", "retryable"}`` or ``None`` when the response is
        not an error.
    """
    if not isinstance(raw, dict):
        return None
    for target in (raw, raw.get("response")):
        if isinstance(target, dict) and isinstance(target.get("error"), str):
            return {
                "error": target["error"],
                "error_code": target.get("error_code"),
                "retryable": target.get("retryable"),
            }
    return None


async def fetch_each(
    ids: Sequence[str],
    fetch: Callable[[str, int], Awaitable[Any]],
    concurrency: int = BATCH_CONCURRENCY,
) -> List[Any]:
    """Run one request per id with bounded concurrency, keeping request order.

    Args:
        ids: The ids to fetch.
        fetch: Coroutine function taking ``(id, position)`` and returning the raw
            API response.
        concurrency: Maximum number of in-flight requests.

    Returns:
        One entry per id: the raw response, or the exception the fetch raised.

    Raises:
        Exception: The first exception, re-raised unchanged, when every id failed
            with an exception. A failure shared by all ids (authentication, an
            outage) then surfaces exactly as a single-id call would.
    """
    semaphore = asyncio.Semaphore(max(1, concurrency))

    async def bounded(requested_id: str, position: int) -> Any:
        async with semaphore:
            return await fetch(requested_id, position)

    results = await asyncio.gather(
        *(bounded(requested_id, i) for i, requested_id in enumerate(ids)),
        return_exceptions=True,
    )
    if results and all(isinstance(result, BaseException) for result in results):
        raise results[0]
    return list(results)


class DocumentBatch:
    """Accumulates the per-id outcomes of a fan-out and builds the merged response.

    Attributes:
        id_key: Name of the id in per-document entries, e.g. ``"document_id"``.
        documents: Successfully retrieved documents, in request order.
        not_found: Ids the API knew nothing about.
        errors: Per-id failures as ``{id_key, error, error_code, retryable}``.
        raw_responses: The successful raw responses, for instruction merging.
    """

    def __init__(self, id_key: str):
        self.id_key = id_key
        self.documents: List[Any] = []
        self.not_found: List[str] = []
        self.errors: List[Dict[str, Any]] = []
        self.raw_responses: List[Any] = []

    def add(self, requested_id: str, result: Any, unwrap_result_list: bool) -> None:
        """Classify one id's outcome.

        Args:
            requested_id: The id the request was for.
            result: The raw API response, or the exception the request raised.
            unwrap_result_list: True for endpoints whose body is ``{"result": [doc]}``
                (an empty list means not found); false for endpoints whose body is
                the document itself.
        """
        if isinstance(result, BaseException):
            self.errors.append(
                {
                    self.id_key: requested_id,
                    "error": str(result),
                    "error_code": "error",
                    "retryable": False,
                }
            )
            return

        error = response_error(result)
        if error is not None:
            if error.get("error_code") in NOT_FOUND_ERROR_CODES:
                self.not_found.append(requested_id)
            else:
                self.errors.append({self.id_key: requested_id, **error})
            return

        self.raw_responses.append(result)
        body = result.get("response") if isinstance(result, dict) else None

        if (
            unwrap_result_list
            and isinstance(body, dict)
            and isinstance(body.get("result"), list)
        ):
            if not body["result"]:
                self.not_found.append(requested_id)
                return
            for document in body["result"]:
                if isinstance(document, dict):
                    document.setdefault(self.id_key, requested_id)
                self.documents.append(document)
            return

        if body is None:
            self.not_found.append(requested_id)
            return
        if isinstance(body, dict):
            body.setdefault(self.id_key, requested_id)
        self.documents.append(body)

    def apply(self, response: Any, body: Dict[str, Any]) -> Any:
        """Fill a tool response model from the accumulated outcomes.

        Args:
            response: The tool's response model instance (a ``BaseAieraResponse``
                with ``response``, ``not_found`` and ``errors`` fields).
            body: The merged ``response`` body, already holding the documents.

        Returns:
            The same response instance, with ``error``/``error_code``/``retryable``
            set when nothing was retrieved.
        """
        response.instructions = dedupe_instructions(self.raw_responses)
        response.response = body
        response.not_found = self.not_found or None
        response.errors = self.errors or None

        if not self.documents:
            if self.errors:
                first = self.errors[0]
                response.error = first["error"]
                response.error_code = first.get("error_code")
                response.retryable = first.get("retryable")
            elif self.not_found:
                response.error = (
                    f"None of the requested ids were found: {','.join(self.not_found)}."
                )
                response.error_code = "not_found"
                response.retryable = False
        return response


async def fetch_documents_by_id(
    ids: Sequence[str],
    base_params: Dict[str, Any],
    request: Callable[[Dict[str, Any]], Awaitable[Any]],
    id_key: str = "document_id",
    unwrap_result_list: bool = True,
) -> DocumentBatch:
    """Fetch several documents from an endpoint that takes one id per request.

    Args:
        ids: The distinct ids to fetch, in request order.
        base_params: Query parameters shared by every request; the id is added per
            request under ``id_key``. Only the first request keeps the caller's
            ``include_base_instructions``; the others send false, so the base
            instructions arrive once.
        request: Coroutine function taking the per-request params and returning
            the raw API response.
        id_key: Query parameter (and per-document key) holding the id.
        unwrap_result_list: See ``DocumentBatch.add``.

    Returns:
        The classified outcomes.

    Raises:
        Exception: As ``fetch_each``, when every request raised.
    """

    async def fetch_one(requested_id: str, position: int) -> Any:
        params = dict(base_params)
        params[id_key] = requested_id
        if position > 0:
            params["include_base_instructions"] = False
        return await request(params)

    results = await fetch_each(ids, fetch_one)
    batch = DocumentBatch(id_key)
    for requested_id, result in zip(ids, results):
        batch.add(requested_id, result, unwrap_result_list)
    return batch
