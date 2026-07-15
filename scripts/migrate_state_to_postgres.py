"""Validate or migrate local SQLite operational state into PostgreSQL.

The source SQLite files are never deleted. Use --dry-run first; imports are
explicit and refuse conflicting IDs rather than silently overwriting records.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from modelops.persistence.postgres import PostgresConnectionPool, initialize_schema


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--job-store", default="reports/jobs/jobs.sqlite3")
    parser.add_argument("--promotion-store", default="reports/promotions/decisions.sqlite3")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--jobs", action="store_true")
    parser.add_argument("--promotions", action="store_true")
    parser.add_argument("--verify", action="store_true")
    return parser


def _rows(path: Path, table: str) -> list[sqlite3.Row]:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        return connection.execute(f"SELECT * FROM {table}").fetchall()
    finally:
        connection.close()


def _validate_source(path: Path, table: str) -> int:
    if not path.is_file():
        raise FileNotFoundError(path)
    rows = _rows(path, table)
    ids = [str(row[0]) for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError(f"Duplicate IDs found in {path}.")
    return len(rows)


def _import_jobs(pool: PostgresConnectionPool, path: Path, *, dry_run: bool) -> int:
    rows = _rows(path, "jobs")
    imported = 0
    for row in rows:
        values = {
            "job_id": row["job_id"],
            "job_type": row["job_type"],
            "status": row["status"],
            "created_at": row["created_at"],
            "started_at": row["started_at"],
            "completed_at": row["completed_at"],
            "progress": row["progress"],
            "attempt_count": row["attempt_count"],
            "payload_metadata": row["payload_metadata"],
            "error_code": row["error_code"],
            "error_message": row["error_message"],
            "result_metadata": row["result_metadata"],
            "artifact_path": row["artifact_path"],
            "cancellation_requested": row["cancellation_requested"],
        }
        if dry_run:
            imported += 1
            continue
        with pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO modelops_state.jobs("
                    "job_id,job_type,status,created_at,started_at,completed_at,"
                    "progress,attempt_count,payload_metadata,error_code,error_message,result_metadata,"
                    "artifact_path,cancellation_requested) VALUES ("
                    "%(job_id)s,%(job_type)s,%(status)s,"
                    "%(created_at)s,%(started_at)s,%(completed_at)s,%(progress)s,%(attempt_count)s,"
                    "%(payload_metadata)s::jsonb,%(error_code)s,%(error_message)s,%(result_metadata)s::jsonb,"
                    "%(artifact_path)s,%(cancellation_requested)s) ON CONFLICT(job_id) DO NOTHING",
                    {
                        **values,
                        "payload_metadata": json.dumps(json.loads(values["payload_metadata"])),
                        "result_metadata": json.dumps(json.loads(values["result_metadata"])),
                    },
                )
                imported += int(cursor.rowcount)
    return imported


def _import_promotions(pool: PostgresConnectionPool, path: Path, *, dry_run: bool) -> int:
    rows = _rows(path, "promotion_decisions")
    imported = 0
    for row in rows:
        if dry_run:
            imported += 1
            continue
        with pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO modelops_state.promotion_decisions("
                    "decision_id,created_at,decision_json,execution_json) "
                    "VALUES (%s,%s,%s::jsonb,%s::jsonb) ON CONFLICT(decision_id) DO NOTHING",
                    (
                        row["decision_id"],
                        row["created_at"],
                        row["decision_json"],
                        row["execution_json"],
                    ),
                )
                imported += int(cursor.rowcount)
    return imported


def main() -> int:
    args = _parser().parse_args()
    jobs_path = Path(args.job_store)
    promotions_path = Path(args.promotion_store)
    do_jobs = args.jobs or not args.promotions
    do_promotions = args.promotions or not args.jobs
    job_count = _validate_source(jobs_path, "jobs") if do_jobs else 0
    promotion_count = (
        _validate_source(promotions_path, "promotion_decisions") if do_promotions else 0
    )
    print(f"validated SQLite state: jobs={job_count}, promotions={promotion_count}")
    if args.dry_run:
        print("dry-run: no PostgreSQL writes performed")
        return 0
    pool = PostgresConnectionPool(
        args.database_url,
        min_size=1,
        max_size=2,
        acquire_timeout=5,
    )
    try:
        initialize_schema(pool)
        imported_jobs = _import_jobs(pool, jobs_path, dry_run=False) if do_jobs else 0
        imported_promotions = (
            _import_promotions(pool, promotions_path, dry_run=False) if do_promotions else 0
        )
        print(f"imported state: jobs={imported_jobs}, promotions={imported_promotions}")
        if args.verify:
            with pool.connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT count(*) FROM modelops_state.jobs")
                    print(f"postgres jobs: {cursor.fetchone()[0]}")
                    cursor.execute("SELECT count(*) FROM modelops_state.promotion_decisions")
                    print(f"postgres promotions: {cursor.fetchone()[0]}")
    finally:
        pool.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
