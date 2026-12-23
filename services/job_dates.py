import argparse
import asyncio
import json
import logging

from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import quote

import httpx

from services.database import get_connection


logger = logging.getLogger(__name__)


# ==========================================
# DATABASE MIGRATION
# ==========================================

def migrate_job_dates():

    with get_connection() as conn:

        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(jobs)"
            )
        }

        for name in (
            "posted_at",
            "posted_date_source",
            "date_checked_at"
        ):

            if name not in columns:

                conn.execute(
                    f"ALTER TABLE jobs ADD COLUMN {name} TEXT"
                )

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_posted_at
            ON jobs(posted_at)
        """)


# ==========================================
# DATE NORMALIZATION
# ==========================================

def normalize_date(value):

    if not isinstance(value, str):
        return None

    try:

        dt = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )

        now = datetime.now(timezone.utc)

        if dt.tzinfo is None:

            return (
                dt.date().isoformat()
                if dt.date() <= now.date()
                else None
            )

        dt = dt.astimezone(timezone.utc)

        return dt.isoformat() if dt <= now else None

    except ValueError:

        return None


# ==========================================
# STRUCTURED JOB PAGE METADATA
# ==========================================

class JsonLdParser(HTMLParser):

    def __init__(self):

        super().__init__()

        self.reading = False
        self.blocks = []

    def handle_starttag(self, tag, attrs):

        if tag == "script":

            self.reading = (
                dict(attrs).get("type")
                == "application/ld+json"
            )

            if self.reading:
                self.blocks.append("")

    def handle_data(self, data):

        if self.reading:
            self.blocks[-1] += data

    def handle_endtag(self, tag):

        if tag == "script":
            self.reading = False


def extract_date_posted(html):

    parser = JsonLdParser()
    parser.feed(html)

    dates = set()

    def visit(value):

        if isinstance(value, list):

            for item in value:
                visit(item)

        elif isinstance(value, dict):

            types = value.get("@type", [])

            if isinstance(types, str):
                types = [types]

            if (
                isinstance(types, list)
                and "JobPosting" in types
            ):

                date = normalize_date(
                    value.get("datePosted")
                )

                if date:
                    dates.add(date)

            for child in value.values():

                if isinstance(child, (list, dict)):
                    visit(child)

    for block in parser.blocks:

        try:
            visit(json.loads(block))

        except json.JSONDecodeError:
            continue

    return next(iter(dates)) if len(dates) == 1 else None


# ==========================================
# SOURCE-SPECIFIC DATE EXTRACTION
# ==========================================

async def lookup_date(client, job):

    source = job["source"]

    company = quote(
        job["company"],
        safe=""
    )

    job_id = quote(
        job["job_id"].rsplit(":", 1)[-1],
        safe=""
    )

    # Greenhouse

    if source == "greenhouse":

        response = await client.get(
            f"https://boards-api.greenhouse.io"
            f"/v1/boards/{company}/jobs/{job_id}"
        )

        response.raise_for_status()

        return (
            normalize_date(
                response.json().get("first_published")
            ),
            "greenhouse.first_published"
        )

    # Lever

    if source == "lever":

        response = await client.get(
            f"https://jobs.lever.co/{company}/{job_id}"
        )

        response.raise_for_status()

        return (
            extract_date_posted(response.text),
            "lever.datePosted"
        )

    return None, None


# ==========================================
# POSTING DATE BACKFILL
# ==========================================

async def backfill_dates(limit=100, active_only=False):

    migrate_job_dates()

    with get_connection() as conn:

        jobs = [
            dict(row)
            for row in conn.execute(("\n                SELECT job_id, company, source\n                FROM jobs\n                WHERE source IN ('greenhouse', 'lever')\n                  AND posted_at IS NULL" + (' AND is_active = 1' if active_only else '') + "\n                  AND (\n                      date_checked_at IS NULL\n                      OR julianday(date_checked_at)\n                         < julianday('now', '-1 day')\n                  )\n                ORDER BY\n                    date_checked_at IS NOT NULL,\n                    COALESCE(\n                        julianday(updated_at),\n                        julianday(fetched_at)\n                    ) DESC,\n                    job_id\n                LIMIT ?\n            "), (max(1, min(limit, 500)),))
        ]

    semaphore = asyncio.Semaphore(2)
    throttled = asyncio.Event()

    async with httpx.AsyncClient(
        timeout=15,
        follow_redirects=True
    ) as client:

        async def check(job):

            async with semaphore:

                if throttled.is_set():
                    return None

                await asyncio.sleep(0.5)

                date = provenance = None

                try:

                    date, provenance = await lookup_date(
                        client,
                        job
                    )

                except httpx.HTTPStatusError as error:

                    if error.response.status_code == 429:

                        throttled.set()
                        return None

                    logger.warning(
                        "%s: HTTP %s",
                        job["job_id"],
                        error.response.status_code
                    )

                except (
                    httpx.HTTPError,
                    ValueError,
                    TypeError,
                    AttributeError
                ) as error:

                    logger.warning(
                        "%s: %s",
                        job["job_id"],
                        error
                    )

                return (
                    date,
                    provenance if date else None,
                    datetime.now(timezone.utc).isoformat(),
                    job["job_id"]
                )

        results = [
            result
            for result in await asyncio.gather(
                *(check(job) for job in jobs)
            )
            if result
        ]

    # Save verified dates

    with get_connection() as conn:

        conn.executemany("""
            UPDATE jobs
            SET posted_at = ?,
                posted_date_source = ?,
                date_checked_at = ?
            WHERE job_id = ?
              AND posted_at IS NULL
        """, results)

        stats = dict(conn.execute("""
            SELECT
                COUNT(*) AS stored_jobs,
                COUNT(posted_at) AS dated_jobs,

                COUNT(*) - COUNT(posted_at)
                    AS unknown_dates,

                COUNT(
                    CASE
                        WHEN julianday(posted_at)
                            BETWEEN
                            julianday('now', '-14 days')
                            AND julianday('now')
                        THEN 1
                    END
                ) AS recent_dated_jobs

            FROM jobs
        """).fetchone())

    print("Checked:", len(results))

    print(
        "Dates found:",
        sum(result[0] is not None for result in results)
    )

    print("Rate limited:", throttled.is_set())

    print(json.dumps(stats, indent=2))

    return stats


# ==========================================
# CLI ENTRY POINT
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=100
    )

    args = parser.parse_args()

    asyncio.run(backfill_dates(args.limit))