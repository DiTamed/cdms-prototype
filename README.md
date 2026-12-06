# Change Data Management Service (CDMS)

CDMS is a Python/FastAPI prototype that captures product snapshots and changes from a local Faker-backed
simulated inventory service, scheduled polling, webhooks, and Excel uploads. It does not connect to or
authenticate with a real VietFul service.

## Architecture

- `app/simulated_inventory.py`: separate simulated inventory HTTP service.
- `app/services/change_detector.py`: shared canonical-hash change detection and database writes.
- `app/scheduler.py`: scheduled paginated polling.
- `app/api.py`: health, product, change, webhook, REST, and Excel endpoints.
- PostgreSQL: latest product state and append-only change history.

## Run with Docker Compose

```powershell
docker compose up --build
```

The CDMS API is at `http://localhost:8000/docs`; the simulated inventory service is at
`http://localhost:8001/docs`.

## Simulated inventory

The service starts with 100 Faker-generated products. It supports paginated listing, creation, updates,
automatic product changes every 30 seconds, and temporary failure simulation:

```powershell
Invoke-RestMethod -Method Post http://localhost:8001/admin/failure/true
Invoke-RestMethod -Method Post http://localhost:8001/admin/failure/false
```

## Ingestion

- Polling reads `PageIndex`/`PageSize` pages and sends all snapshots through `ingest_many`.
- Webhooks accept `POST /api/v1/webhooks/inventory` with an `id` and optional `product` or `data` object.
- Excel accepts `.xlsx` or `.xls` uploads at `POST /api/v1/imports/excel`; `productId` is required and
  invalid rows are skipped.

All three mechanisms call `ingest_many`, then `ingest_product`.

## Exactly-once behavior

A canonical JSON SHA-256 hash is compared with the latest product hash. PostgreSQL transactions commit
the latest product and append-only change event together. PostgreSQL advisory transaction locks serialize
same-product writes, a unique product ID constraint prevents duplicate current rows, and
`(source_product_id, content_hash)` prevents duplicate versions. Webhook event IDs are primary keys in
`processed_events`, so duplicate deliveries return without business effects.

Exactly-once means exactly-once database effects, not exactly-once network delivery.

## Failure handling

Polling failures are logged and retried at the next interval. Database transaction failures roll back
the complete batch. Process restarts re-run polling and preserve database transaction state.
Temporary inventory outages can be enabled through the simulated service and are retried by polling.

## Database schema

- `products`: current product snapshot and content hash.
- `change_events`: append-only new/update versions.
- `processed_events`: webhook event-id idempotency ledger.
- `sync_state`: reserved synchronization state.

`create_all` is used for this prototype; migrations are a production follow-up.

## Tests

```powershell
venv\Scripts\python.exe -m pytest -q
```

## Spike load

After starting the services:

```powershell
venv\Scripts\locust.exe -f locustfile.py --host http://localhost:8000
```

## Known limitations

- In-memory simulated inventory state resets when the container restarts.
- This prototype has no external authentication mechanism by assignment design.
- Database outages and process crashes are handled through transactions/restart polling; there is no
  persistent dead-letter queue or delivery replay scheduler.
