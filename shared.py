from datetime import datetime, timezone, timedelta

profiles = {
    "Data Engineer": dict(skills=["Python","SQL","Airflow","BigQuery","dbt"],
        work_experience=["Built Python ingestion jobs and scheduled SQL data quality checks with Airflow.", "Modeled customer events in BigQuery using dbt."]),
    "Software Engineer": dict(skills=["Python","SQL","FastAPI","Docker","PostgreSQL"],
        work_experience=["Built FastAPI services backed by PostgreSQL.", "Containerized Python services with Docker and added integration tests."])
}
for name,p in profiles.items():
    p.update(resume_name=name, experience_years=3, professional_summary=f"{name} with three years of experience.")

def recent(value, now):
    try:
        dt = datetime.fromisoformat(value.replace("Z","+00:00"))
        dt = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        return now-timedelta(days=14) <= dt <= now
    except (ValueError, AttributeError, TypeError):
        return False
