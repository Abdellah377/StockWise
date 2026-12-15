# StockWise SQLite-to-MySQL migration runbook

This is an operator-run procedure. Application startup must not create, alter, or seed production tables.

## Approved source manifest

- Path: `backend/stockwise_integrated.db`
- SHA-256: `0D79F0A118BBB2EB37FF44BE1A614E8EDA70EF55B36BF8D6E1988F3600A18AF6`
- Total application rows: `2508`
- SQLite integrity: `ok`; foreign-key violations: `0`
- Source Alembic version: none (`alembic_version` is absent); the reviewed initial MySQL head is `20261215_0001`

| Table | Rows |
|---|---:|
| consommations | 1722 |
| details_recettes | 48 |
| details_ventes | 308 |
| ingredients | 41 |
| lots | 82 |
| mouvements_stock | 82 |
| plats | 13 |
| predictions | 3 |
| recettes | 13 |
| resultats_optimisation | 0 |
| services | 4 |
| stocks | 41 |
| ventes | 151 |

Business baselines are sales headers `17013.5`, sales details `17013.5`, sold quantity `1133.0`, stock quantity `291.7`, and lot quantity `263.78000000000003`. All 82 lots have status `active`. Every one of the 41 ingredients has an existing stock-versus-lot discrepancy; their net difference is `27.92`. These are source data and must be preserved, not reconciled during migration.

## 1. Freeze and identify the source

1. Stop application writes.
2. Make a timestamped, read-only copy outside the working tree.
3. Calculate its SHA-256 and compare it to the approved value.
4. Use the copy for migration; retain both files unchanged.

If the hash differs, stop and obtain approval for a new source manifest. Never “fix” source records as part of transfer.

## 2. Prepare an empty target

Create a dedicated MySQL database and least-privilege application/migration users. Put credentials in environment variables or the platform secret store, not shell history or Git. For Azure MySQL set:

```text
DATABASE_URL=mysql+pymysql://<user>:<password>@<server>:3306/<database>
DATABASE_SSL_MODE=verify_identity
DATABASE_SSL_CA=/path/to/DigiCertGlobalRootG2.crt.pem
```

Apply the reviewed schema from `backend`:

```bash
python -m alembic -c alembic.ini upgrade head
python -m alembic -c alembic.ini current
python -m alembic -c alembic.ini check
```

Expected Alembic head: `20261215_0001`. It creates 13 application tables with MySQL `DOUBLE` values and microsecond-capable `DATETIME(6)` columns.

## 3. Perform a no-write preflight

The utility opens SQLite with `mode=ro` and `PRAGMA query_only`, then verifies integrity, schema, nullability, types, foreign keys, counts, approved hash, financial totals, and target emptiness.

```bash
python -m scripts.migrate_sqlite_to_mysql \
  --source-sqlite /absolute/path/to/stockwise_integrated.db \
  --target-database stockwise \
  --expected-source-sha256 0D79F0A118BBB2EB37FF44BE1A614E8EDA70EF55B36BF8D6E1988F3600A18AF6
```

Save the JSON output. Approval gates are: exact hash; 2,508 rows with the manifest counts; zero source FK violations; matching business baselines; complete target schema; and an empty target.

## 4. Execute once, under explicit approval

```bash
python -m scripts.migrate_sqlite_to_mysql \
  --source-sqlite /absolute/path/to/stockwise_integrated.db \
  --target-database stockwise \
  --expected-source-sha256 0D79F0A118BBB2EB37FF44BE1A614E8EDA70EF55B36BF8D6E1988F3600A18AF6 \
  --execute \
  --confirm-target stockwise
```

The import preserves IDs and insertion order, never updates/deletes/overwrites, and runs in one transaction. Before commit it compares every target value to the source (including float bit representations and microsecond timestamps), all table counts, FK orphan counts, and business totals. Any failure rolls back.

## 5. Acceptance evidence

Retain the JSON report and verify:

- `status` is `imported-and-validated`;
- source and target totals are both `2508`;
- every per-table count matches the manifest;
- every `orphan_counts` value is zero;
- source and target business-consistency objects are identical;
- both sale mismatch counts and all negative-quantity counts are zero;
- a second execution is refused because the target is non-empty.

Run authenticated API smoke tests for inventory, lots, sales, forecasting, optimization, and the assistant. AI results must use the imported database without retraining either model.

## Rollback boundaries

- Validation/import failure: the importer transaction rolls back; retain its error and review before retrying.
- Failure before public cutover: retain immutable SQLite, and recreate only an explicitly approved target before rerunning.
- Application failure after deployment but before writes: route traffic to the previous application revision; MySQL remains the source of truth.
- Failure after production writes: stop writes and export/snapshot MySQL before recovery. Reverting to stale SQLite would lose records.
- Never use `alembic downgrade` on populated production: this initial downgrade drops application tables.
