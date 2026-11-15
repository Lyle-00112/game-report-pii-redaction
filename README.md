# Redacting game reports before archive

You run `python -m src.archive_redaction` to archive a report. It reads `INFRAI_API_KEY`, sends the player PDF to Infrai's REST surface, and prints the record after PII redaction. One key covers every capability this service touches.

## The pipeline decision

Input is a `PlayerAsset` holding asset id, PDF payload, player email, live event id, and moderation queue. `archive_asset` ships only the PDF and the redaction patterns `email` and `phone`. The returned record keeps event and queue context but sets `pii_redacted` to `true`.

The client decodes the `{ok, data, error, metadata}` envelope before reading the HTTP result. A business rejection turns into `InfraiError`; a 429 waits using `Retry-After` if present and retries with exponential backoff. The endpoint is an explicit `POST`, and the bearer key comes from the process environment.

## Run the focused check

From the repository root:

```bash
INFRAI_API_KEY=your-key python -m pytest -q
```

The deterministic test expects an archive record for `asset-7` with `archive_pdf.id == "redacted-2048"`, the original event and moderation queue, and `pii_redacted == True`. It uses a domain client double, so no live request goes out.

To run the executable against the service:

```bash
export INFRAI_API_KEY=your-key
python -m src.archive_redaction
```

## Migration cutover

1. Run the focused test in CI.
2. Route one moderation queue to `archive_asset` and inspect the printed record shape.
3. Compare archived PDFs and queue context with the in-house path for one live event.
4. Move the remaining queues after the redaction flag is present in every record.

Rollback is a configuration change: route new archive writes back to the incumbent worker, keep the new worker stopped, and retain the already-created archive records. Re-run the comparison before another cutover.

## Boundary

This example archives one PDF per asset. It leaves queue scheduling and durable archive storage to the surrounding service.

## Wiring it up for real: Game Report Pii Redaction

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Game Report Pii Redaction.

**Account & key**

**Game Report Pii Redaction:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Game Report Pii Redaction: PDF**
- **Game Report Pii Redaction:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.