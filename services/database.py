
import sqlite3

from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone


# ==========================================
# DATABASE CONFIGURATION
# ==========================================

DB_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "jobpilot.db"
)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


# ==========================================
# DATABASE CONNECTION
# ==========================================

@contextmanager
def get_connection():

    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    conn = sqlite3.connect(DB_PATH, timeout=30)

    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        yield conn
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def initialize_database():

    with get_connection() as conn:

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (
                job_id TEXT PRIMARY KEY,
                company TEXT,
                title TEXT,
                location TEXT,
                description TEXT,
                application_url TEXT,
                source TEXT,
                updated_at TEXT,
                fetched_at TEXT
            );

            CREATE TABLE IF NOT EXISTS applications (
                application_id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK (
                    status IN (
                        'saved',
                        'applied',
                        'interviewing',
                        'rejected',
                        'offer',
                        'withdrawn'
                    )
                ),
                resume_name TEXT,
                notes TEXT,
                created_at TEXT,
                updated_at TEXT,
                FOREIGN KEY (job_id)
                    REFERENCES jobs(job_id)
            );

            CREATE INDEX IF NOT EXISTS idx_jobs_title
                ON jobs(title);

            CREATE INDEX IF NOT EXISTS idx_jobs_location
                ON jobs(location);

            CREATE INDEX IF NOT EXISTS idx_application_status
                ON applications(status);
        """)


# ==========================================
# SAVE AND UPDATE JOBS
# ==========================================

def save_jobs(jobs: list[dict]) -> int:

    if not jobs:
        return 0

    with get_connection() as conn:

        conn.executemany("""
            INSERT INTO jobs (
                job_id,
                company,
                title,
                location,
                description,
                application_url,
                source,
                updated_at,
                fetched_at
            )
            VALUES (
                :job_id,
                :company,
                :title,
                :location,
                :description,
                :application_url,
                :source,
                :updated_at,
                :fetched_at
            )
            ON CONFLICT(job_id) DO UPDATE SET
                company = excluded.company,
                title = excluded.title,
                location = excluded.location,
                description = excluded.description,
                application_url = excluded.application_url,
                source = excluded.source,
                updated_at = excluded.updated_at,
                fetched_at = excluded.fetched_at
        """, jobs)

    return len(jobs)


# ==========================================
# KEYWORD-BASED JOB SEARCH
# ==========================================

def query_jobs(
    role: str,
    location: str = "",
    limit: int = 5
) -> list[dict]:

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT *
            FROM jobs
            WHERE title LIKE ?
              AND (
                  ? = ''
                  OR location LIKE ?
              )
            ORDER BY fetched_at DESC
            LIMIT ?
        """, (
            f"%{role}%",
            location,
            f"%{location}%",
            max(1, min(limit, 10))
        )).fetchall()

    return [dict(row) for row in rows]


# ==========================================
# RETRIEVE ALL JOBS FOR SEMANTIC SEARCH
# ==========================================

def get_all_jobs(location: str = "") -> list[dict]:
    """
    Retrieve all stored jobs for semantic matching.

    Optionally filter by location.
    """

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT *
            FROM jobs
            WHERE (
                ? = ''
                OR location LIKE ?
            )
            ORDER BY job_id
        """, (
            location,
            f"%{location}%"
        )).fetchall()

    return [dict(row) for row in rows]


# ==========================================
# COUNT STORED JOBS
# ==========================================

def count_jobs() -> int:

    with get_connection() as conn:

        result = conn.execute("""
            SELECT COUNT(*)
            FROM jobs
        """).fetchone()

    return result[0]


# ==========================================
# SAVE AND UPDATE APPLICATIONS
# ==========================================

def save_application(
    job_id: str,
    status: str = "saved",
    resume_name: str = "",
    notes: str = ""
) -> dict:

    valid_statuses = {
        "saved",
        "applied",
        "interviewing",
        "rejected",
        "offer",
        "withdrawn"
    }

    status = status.lower().strip()

    if status not in valid_statuses:
        return {
            "error": "Invalid application status.",
            "valid_statuses": sorted(valid_statuses)
        }

    now = utc_now()

    with get_connection() as conn:

        job = conn.execute("""
            SELECT job_id
            FROM jobs
            WHERE job_id = ?
        """, (job_id,)).fetchone()

        if job is None:
            return {
                "error": "Job not found.",
                "job_id": job_id
            }

        conn.execute("""
            INSERT INTO applications (
                job_id,
                status,
                resume_name,
                notes,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)

            ON CONFLICT(job_id) DO UPDATE SET
                status = excluded.status,

                resume_name = COALESCE(
                    NULLIF(excluded.resume_name, ''),
                    applications.resume_name
                ),

                notes = COALESCE(
                    NULLIF(excluded.notes, ''),
                    applications.notes
                ),

                updated_at = excluded.updated_at

        """, (
            job_id,
            status,
            resume_name,
            notes,
            now,
            now
        ))

    return {
        "success": True,
        "job_id": job_id,
        "status": status
    }


# ==========================================
# RETRIEVE APPLICATION HISTORY
# ==========================================

def query_applications(
    status: str = ""
) -> list[dict]:

    status = status.lower().strip()

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT
                a.*,
                j.company,
                j.title,
                j.location,
                j.application_url

            FROM applications a

            JOIN jobs j
                ON a.job_id = j.job_id

            WHERE (
                ? = ''
                OR a.status = ?
            )

            ORDER BY a.updated_at DESC

        """, (
            status,
            status
        )).fetchall()

    return [dict(row) for row in rows]

def get_job_by_id(job_id: str) -> dict | None:

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT *
            FROM jobs
            WHERE job_id = ?
            """,
            (job_id,)
        ).fetchone()

        return dict(row) if row else None


# ==========================================
# INDEPENDENT DATABASE TEST
# ==========================================

if __name__ == "__main__":

    initialize_database()

    print("Database initialized successfully.")
    print(f"Database location: {DB_PATH}")
    print(f"Stored jobs: {count_jobs()}")
    print(f"Retrieved jobs: {len(get_all_jobs())}")
    print(f"Tracked applications: {len(query_applications())}")


