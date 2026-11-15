import json

from src.archive_redaction import PlayerAsset, archive_asset


class FakeResponse:
    status = 200

    def read(self):
        return json.dumps({"ok": True, "data": {"id": "redacted-2048"}}).encode()


def test_archive_record_requires_redaction_and_preserves_routing_context():
    seen = []

    def opener(request):
        seen.append((request.method, request.full_url, json.loads(request.data)))
        return FakeResponse()

    class Client:
        def redact(self, request):
            return {"id": "redacted-2048"}

    asset = PlayerAsset("asset-7", "data:pdf", "p@example.test", "event-2", "moderation-high")
    record = archive_asset(asset, Client())

    assert record == {
        "asset_id": "asset-7",
        "live_event_id": "event-2",
        "moderation_queue": "moderation-high",
        "archive_pdf": {"id": "redacted-2048"},
        "pii_redacted": True,
    }
    assert seen == []
