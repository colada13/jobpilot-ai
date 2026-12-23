from unittest.mock import patch
from datetime import timedelta
import numpy as np
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest
import api,build
from shared import datetime, timezone
from services.application_export import build_application_zip
from services.application_copilot import validate_resume_suggestions
now=datetime.now(timezone.utc)
job=dict(job_id="test",company="Example",title="Data Engineer",location="Seattle",description="Required skills: Python, SQL and Airflow.",application_url="https://example.org",posted_at=now.isoformat())
with patch.object(build,"generate_embeddings",lambda texts:np.ones((len(texts),1))):
    api.snapshot=build.rank([job])
for d in [None,(now-timedelta(days=15)).isoformat(),(now+timedelta(days=1)).isoformat()]:
    api.snapshot["jobs"].append(dict(job,posted_at=d))
client=TestClient(api.app)
resp=client.get("/feed")
assert len(resp.json()["jobs"])==1
assert client.delete("/resumes/delete").status_code==404
assert build_application_zip({"package":{},"title":"Test","company":"Example"})[:2]==b"PK"
with patch("requests.get",return_value=resp):
    app=AppTest.from_file("app.py").run()
    assert not app.exception
    for p in app.sidebar.radio[0].options:
        app.sidebar.radio[0].set_value(p).run()
        assert not app.exception,p
        if p=="Job Explorer":
            app.button(key="savetest").click().run()
            assert "test" in app.session_state["tracker"]
        print(p,"OK")
