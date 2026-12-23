
import asyncio
import logging
import httpx

from datetime import datetime, timezone
from bs4 import BeautifulSoup
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

from config import (
    GREENHOUSE_COMPANIES,
    LEVER_COMPANIES
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def clean_html(text: str) -> str:
    return BeautifulSoup(
        text or "", "html.parser"
    ).get_text(separator=" ", strip=True)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(min=1, max=5),
    retry=retry_if_exception_type(
        httpx.TransportError
    ),
    reraise=True
)
async def fetch_json(client, url, params=None):
    response = await client.get(
        url,
        params=params,
        timeout=20
    )
    response.raise_for_status()
    return response.json()


async def fetch_greenhouse(client, company):

    url = (
        "https://boards-api.greenhouse.io"
        f"/v1/boards/{company}/jobs"
    )

    data = await fetch_json(
        client,
        url,
        params={"content": "true"}
    )

    if not isinstance(data, dict):
        raise ValueError("Invalid Greenhouse response.")

    if not isinstance(data.get("jobs"), list):
        raise ValueError("Missing Greenhouse jobs list.")

    total = data.get("meta", {}).get("total")

    if total != len(data["jobs"]):
        raise ValueError("Incomplete Greenhouse board.")

    return [
        {
            "job_id": f"greenhouse:{company}:{job['id']}",
            "company": company,
            "title": job.get("title", ""),
            "location": job.get(
                "location", {}
            ).get("name", ""),
            "description": clean_html(
                job.get("content", "")
            ),
            "application_url": job.get(
                "absolute_url", ""
            ),
            "posted_at": job.get("first_published"),
            "updated_at": job.get("updated_at"),
            "fetched_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "source": "greenhouse"
        }
        for job in data.get("jobs", [])
    ]


async def fetch_lever(client, company):

    url = (
        "https://api.lever.co"
        f"/v0/postings/{company}"
    )

    data = []
    seen = set()

    for _ in range(100):

        page = await fetch_json(
            client,
            url,
            params={
                "mode": "json",
                "skip": len(data),
                "limit": 100
            }
        )

        if not isinstance(page, list):
            raise ValueError("Invalid Lever response.")

        if not page:
            break

        ids = [str(job["id"]) for job in page]

        if len(ids) != len(set(ids)) or seen.intersection(ids):
            raise ValueError("Repeated Lever postings.")

        seen.update(ids)
        data.extend(page)

    else:
        raise ValueError("Lever pagination limit exceeded.")

    return [
        {
            "job_id": f"lever:{company}:{job['id']}",
            "company": company,
            "title": job.get("text", ""),
            "location": job.get(
                "categories", {}
            ).get("location", ""),
            "description": (
                job.get("descriptionPlain")
                or clean_html(job.get("description", ""))
            ),
            "application_url": job.get(
                "applyUrl", ""
            ),
            "updated_at": None,
            "fetched_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "source": "lever"
        }
        for job in data
    ]


async def discover_jobs():

    semaphore = asyncio.Semaphore(5)

    async with httpx.AsyncClient() as client:

        async def safe_fetch(fetcher, company):

            async with semaphore:
                try:
                    jobs = await fetcher(
                        client, company
                    )

                    logger.info(
                        "%s: %d jobs",
                        company,
                        len(jobs)
                    )

                    return jobs

                except Exception as error:
                    logger.warning(
                        "%s failed: %s",
                        company,
                        error
                    )
                    return []

        tasks = [
            safe_fetch(fetch_greenhouse, company)
            for company in GREENHOUSE_COMPANIES
        ]

        tasks += [
            safe_fetch(fetch_lever, company)
            for company in LEVER_COMPANIES
        ]

        results = await asyncio.gather(*tasks)

    unique_jobs = {}

    for company_jobs in results:
        for job in company_jobs:
            unique_jobs[job["job_id"]] = job

    return list(unique_jobs.values())


if __name__ == "__main__":

    jobs = asyncio.run(discover_jobs())

    print(f"\nTotal unique jobs: {len(jobs)}")

    for job in jobs[:5]:
        print(
            job["company"],
            job["title"],
            job["location"]
        )
