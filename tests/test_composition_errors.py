"""Tests for composition delete, deleted reads and error bodies."""

from __future__ import annotations

import httpx
import pytest

from oehrpy.client import (
    CompositionDeletedError,
    NotFoundError,
    OpenEHRClient,
    OpenEHRError,
    ValidationError,
)

EHR_ID = "7d44b88c-4199-4bad-97dc-d78268e01398"
OBJECT_ID = "8849182c-82ad-4088-a07f-48ead4180515"
VERSION_UID = f"{OBJECT_ID}::cdr.example.org::2"


def _client(response: httpx.Response, requests: list[httpx.Request] | None = None) -> OpenEHRClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if requests is not None:
            requests.append(request)
        return response

    client = OpenEHRClient(base_url="http://localhost:8080")
    client._client = httpx.AsyncClient(
        base_url="http://localhost:8080", transport=httpx.MockTransport(handler)
    )
    return client


async def test_delete_sends_full_version_uid() -> None:
    requests: list[httpx.Request] = []
    await _client(httpx.Response(204), requests).delete_composition(EHR_ID, VERSION_UID)

    assert requests[0].method == "DELETE"
    assert requests[0].url.path.endswith(f"/composition/{VERSION_UID}")


@pytest.mark.parametrize("uid", [OBJECT_ID, f"{OBJECT_ID}::cdr.example.org"])
async def test_delete_rejects_incomplete_uid(uid: str) -> None:
    requests: list[httpx.Request] = []
    with pytest.raises(ValueError, match="full version UID"):
        await _client(httpx.Response(204), requests).delete_composition(EHR_ID, uid)

    assert requests == []


async def test_reading_deleted_composition_raises() -> None:
    client = _client(httpx.Response(204))

    with pytest.raises(CompositionDeletedError):
        await client.get_composition(EHR_ID, OBJECT_ID)
    with pytest.raises(NotFoundError):
        await client.get_composition_at_time(EHR_ID, OBJECT_ID, "2025-01-01T00:00:00Z")


@pytest.mark.parametrize(
    ("status", "error"),
    [(400, ValidationError), (404, NotFoundError), (422, ValidationError), (500, OpenEHRError)],
)
async def test_user_and_developer_messages_are_reported(
    status: int, error: type[OpenEHRError]
) -> None:
    body = {
        "status": status,
        "code": "COMP-1081",
        "userMessage": "Unprocessable composition.",
        "developerMessage": "Missing systolic.",
    }

    with pytest.raises(error) as caught:
        await _client(httpx.Response(status, json=body)).get_ehr(EHR_ID)

    assert "COMP-1081: Unprocessable composition. Missing systolic." in str(caught.value)
    assert caught.value.response == body


async def test_message_field_is_reported_for_404() -> None:
    body = {"error": "Not Found", "message": "No COMPOSITION with given id"}

    with pytest.raises(NotFoundError, match="Resource not found - No COMPOSITION"):
        await _client(httpx.Response(404, json=body)).get_ehr(EHR_ID)


async def test_long_detail_is_truncated() -> None:
    with pytest.raises(NotFoundError) as caught:
        await _client(httpx.Response(404, json={"message": "x" * 500})).get_ehr(EHR_ID)

    assert str(caught.value).endswith("x" * 200 + "...")


@pytest.mark.parametrize(
    "response", [httpx.Response(422, text="boom"), httpx.Response(422, json=[])]
)
async def test_non_object_error_body(response: httpx.Response) -> None:
    with pytest.raises(ValidationError) as caught:
        await _client(response).get_ehr(EHR_ID)

    assert caught.value.response == {"message": response.text}
