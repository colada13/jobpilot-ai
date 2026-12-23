import asyncio, json, logging
from pathlib import Path
import httpx
from shared import profiles, recent, datetime, timezone
from config import GREENHOUSE_COMPANIES, LEVER_COMPANIES
from services.ingestion import fetch_greenhouse, fetch_lever
from services.job_dates import normalize_date, lookup_date
from services.job_intelligence import analyze_job, clean_description
from services.scoring import score_job
from services.embeddings import generate_embeddings
from texts import build_job_text, build_candidate_text

logging.getLogger("httpx").setLevel(logging.WARNING)

async def fetch():
    cache = Path("dates.json")
    dates = json.loads(cache.read_text()) if cache.exists() else {}
    found = {}
    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        for fn, companies in [(fetch_greenhouse,GREENHOUSE_COMPANIES),(fetch_lever,LEVER_COMPANIES)]:
            for company in companies:
                rows = await fn(client, company)
                print(company,len(rows),flush=True)
                for j in rows:
                    found[j["job_id"]] = j
        pending = []
        for key,j in found.items():
            date = normalize_date(j.get("posted_at") or dates.get(key))
            if date:
                j["posted_at"] = date
            else:
                pending.append(j)
        async def fill(j):
            try:
                j["posted_at"], _ = await lookup_date(client,j)
            except httpx.HTTPStatusError as e:
                if e.response.status_code != 404:
                    raise
                j["posted_at"] = None
        for i in range(0,len(pending),3):
            await asyncio.gather(*(fill(j) for j in pending[i:i+3]))
            await asyncio.sleep(1)
    now = datetime.now(timezone.utc)
    cache.write_text(json.dumps({k:j["posted_at"] for k,j in found.items() if j["posted_at"]}))
    return [j for j in found.values() if recent(j["posted_at"],now)]

def rank(jobs):
    if not jobs:
        raise ValueError("No verified recent jobs. Keeping previous snapshot.")
    for j in jobs:
        j["description"] = clean_description(j["description"])
        j["scores"] = {}
    vectors = generate_embeddings([build_job_text(j) for j in jobs])
    for name,p in profiles.items():
        sims = vectors @ generate_embeddings([build_candidate_text(p)])[0]
        for j,s in zip(jobs,sims):
            r = score_job(p,j,analyze_job(j),float(s),target_role=name)
            j["scores"][name] = {k:r[k] for k in ("relevance_score","matched_skills","missing_skills","score_breakdown")}
    for j in jobs:
        j["description"] = j["description"][:6000]
    return dict(updated=datetime.now(timezone.utc).isoformat(),jobs=jobs)

if __name__ == "__main__":
    result = rank(asyncio.run(fetch()))
    Path("feed.json").write_text(json.dumps(result, allow_nan=False))
    print(len(result["jobs"]), "recent jobs")
