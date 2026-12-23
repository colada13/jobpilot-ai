# JobPilot AI | Public edition

Streamlit + FastAPI job search with daily MiniLM scoring and optional Groq drafting. This edition uses two fictional candidates. It has no personal PDF handling, private database, MCP, LangGraph agent or persistent application records. Chat is a single-turn job question. Tracking and generated documents last for the session.

## First deployment

1. Use a new empty GitHub repo with main as the default branch. Push this directory including .github and .streamlit. Keep the private project separate. Never add private files or credentials. GitHub must permit Actions to write contents on main.
2. Under Actions select Refresh jobs and Run workflow on main. Check the publish log and confirm feed.json appears before deploying. The first run downloads a CPU model and looks up posting dates. The scheduled run is at 14:23 UTC daily. Monitor failures and inactivity in Actions. If a configured board fails, review config.py and the log, correct the board and rerun. A failed build leaves the prior snapshot in place.
3. At https://dashboard.render.com create a Python web service from main. Choose Free, use Python 3.12, build with `pip install -r backend.txt` and start with `uvicorn api:app --host 0.0.0.0 --port $PORT`. Enable automatic deployment on commits. Check /health for a recent updated timestamp and nonzero stored_jobs. No API keys go on Render.
4. At https://share.streamlit.io deploy app.py from main using Python 3.12. Put the following top-level settings in Advanced settings → Secrets. Use the actual Render origin without /health. Omit both Groq settings for browsing only.

```toml
JOBPILOT_API_URL = "https://YOUR-SERVICE.onrender.com"
GROQ_API_KEY = "REPLACE_IN_STREAMLIT_ONLY"
GROQ_MODEL = "openai/gpt-oss-120b"
```

5. Use an available Groq model supporting tool calls. Keep the account on a free plan and verify usage limits. The in-memory throttle allows ten AI actions per hour per process and resets on restart. It is not a billing cap. AI sends the selected fictional profile, posting context and any question to Groq. Treat drafts as unverified. Check publishing rights for source listings before sharing widely.
6. Test switching sample resumes, sorting by newest, saving a job, changing its status and downloading an application ZIP. Open a separate browser session to verify isolation. Check /health again after the next scheduled run. If the timestamp is stale after a successful commit, redeploy the latest commit on Render. A cold start may require a retry.

## Data and limits

Only active listings from the last successful board scan with a known publication date in the rolling 14-day UTC window appear. Date-only values use midnight UTC. The feed is cached for five minutes in Streamlit with an additional age check. Scheduled updates can be delayed. Historical snapshots remain in Git history, including public posting excerpts. dates.json retains dates for currently seen IDs to reduce repeat calls. No private job tracking is committed. The repo will grow over time. For sustained operations move snapshots to object storage.

## Optional local testing

Use a separate virtual environment with Python 3.12. Install requirements.txt, backend.txt and ranking.txt with pip. Run python smoke.py for fixture-based checks (mock vectors and HTTP). To build a real snapshot run python build.py or pull the generated files from GitHub. Start python -m uvicorn api:app on port 8000 and python -m streamlit run app.py --server.port 8502 in another terminal. Stop other local apps using those ports first.
