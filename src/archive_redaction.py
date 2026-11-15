"""Redact player-generated PDFs before an archive write."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """A business response returned by the API."""

    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class RedactRequest:
    pdf: str
    patterns: list[str] = field(default_factory=list)
    regions: list[dict[str, Any]] = field(default_factory=list)

    def body(self) -> dict[str, Any]:
        result: dict[str, Any] = {"pdf": self.pdf}
        if self.patterns:
            result["patterns"] = self.patterns
        if self.regions:
            result["regions"] = self.regions
        return result


class InfraiPdfClient:
    """Small HTTP boundary with envelope-first response handling."""

    def __init__(self, api_key: str, opener: Callable[..., Any] = urlopen):
        self.api_key = api_key
        self.opener = opener

    def redact(self, request: RedactRequest) -> dict[str, Any]:
        payload = json.dumps(request.body()).encode("utf-8")
        http_request = Request(
            "https://api.infrai.cc/v1/pdf/redact",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        for attempt in range(3):
            try:
                response = self.opener(http_request)
                status = getattr(response, "status", 200)
                envelope = json.loads(response.read().decode("utf-8"))
                return self._decode(envelope, status)
            except HTTPError as error:
                envelope = json.loads(error.read().decode("utf-8"))
                if envelope.get("ok") is False:
                    if error.code == 429 and attempt < 2:
                        retry_after = error.headers.get("Retry-After")
                        delay = float(retry_after) if retry_after else 2**attempt
                        time.sleep(delay)
                        continue
                    return self._decode(envelope, error.code)
                raise
            except URLError:
                raise
        raise RuntimeError("redaction retry budget exhausted")

    @staticmethod
    def _decode(envelope: dict[str, Any], status: int) -> dict[str, Any]:
        if not envelope.get("ok"):
            error = envelope.get("error") or {}
            raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
        return envelope.get("data") or {}


@dataclass(frozen=True)
class PlayerAsset:
    asset_id: str
    pdf: str
    player_email: str | None
    live_event_id: str
    moderation_queue: str


def archive_asset(asset: PlayerAsset, client: InfraiPdfClient) -> dict[str, Any]:
    """Return an archive record only after the asset has been redacted."""
    request = RedactRequest(
        pdf=asset.pdf,
        patterns=["email", "phone"],
    )
    redacted = client.redact(request)
    return {
        "asset_id": asset.asset_id,
        "live_event_id": asset.live_event_id,
        "moderation_queue": asset.moderation_queue,
        "archive_pdf": redacted,
        "pii_redacted": True,
    }


def main() -> None:
    api_key = os.environ["INFRAI_API_KEY"]
    asset = PlayerAsset(
        asset_id="match-2048-report",
        pdf=(
            "data:application/pdf;base64,"
            "JVBERi0xLjQKMSAwIG9iago8PCAvVHlwZSAvQ2F0YWxvZyAvUGFnZXMgMiAwIFIgPj4K"
            "ZW5kb2JqCjIgMCBvYmoKPDwgL1R5cGUgL1BhZ2VzIC9LaWRzIFszIDAgUl0gL0NvdW50"
            "IDEgPj4KZW5kb2JqCjMgMCBvYmoKPDwgL1R5cGUgL1BhZ2UgL1BhcmVudCAyIDAgUiAv"
            "TWVkaWFCb3ggWzAgMCA2MTIgNzkyXSA+PgplbmRvYmoKeHJlZgowIDQKMDAwMDAwMDAw"
            "MCA2NTUzNSBmIAowMDAwMDAwMDA5IDAwMDAwIG4gCjAwMDAwMDA1OCAwMDAwMCBuIAow"
            "MDAwMDAwMTE1IDAwMDAwIG4gCnRyYWlsZXIKPDwgL1NpemUgNCAvUm9vdCAxIDAgUiA+"
            "PgpzdGFydHhyZWYKMTg2CiUlRU9GCg=="
        ),
        player_email="player@example.test",
        live_event_id="event-season-final",
        moderation_queue="queue-review",
    )
    record = archive_asset(asset, InfraiPdfClient(api_key))
    print(json.dumps(record, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
