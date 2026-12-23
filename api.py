import json
from pathlib import Path
from fastapi import FastAPI
from shared import datetime, timezone, recent

app = FastAPI(title="JobPilot public feed")
path = Path(__file__).with_name("feed.json")
snapshot = json.loads(path.read_text()) if path.exists() else {"updated":None,"jobs":[]}

@app.get("/health")
def health():
    return {"updated":snapshot["updated"],"stored_jobs":len(feed()["jobs"])}

@app.get("/feed")
def feed():
    now = datetime.now(timezone.utc)
    return {"updated":snapshot["updated"],"jobs":[j for j in snapshot["jobs"] if recent(j["posted_at"],now)]}
