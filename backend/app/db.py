"""SQLite persistence layer for fictional job, applicants, and human reviews."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from app.config import SEED_DATA_PATH, get_database_path


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def load_seed_payload() -> Dict[str, Any]:
    """Load canonical synthetic seed data from seed_data.json."""
    with SEED_DATA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


@contextmanager
def get_connection(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with row access by column name."""
    target = db_path or get_database_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_tables(conn: sqlite3.Connection) -> None:
    """Create schema tables if they do not exist."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS job_requisitions (
            requisition_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            department TEXT NOT NULL,
            level TEXT NOT NULL,
            shortlist_size INTEGER NOT NULL,
            criteria_json TEXT NOT NULL,
            disclaimer TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS applicants (
            id TEXT PRIMARY KEY,
            sort_order INTEGER NOT NULL,
            name TEXT NOT NULL,
            gender TEXT NOT NULL,
            gender_group TEXT NOT NULL,
            skills_json TEXT NOT NULL,
            experience TEXT NOT NULL,
            qualification TEXT NOT NULL,
            technical_skills INTEGER NOT NULL,
            applied_experience INTEGER NOT NULL,
            qualifications_projects INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id TEXT PRIMARY KEY,
            applicant_id TEXT NOT NULL REFERENCES applicants(id),
            requisition_id TEXT NOT NULL REFERENCES job_requisitions(requisition_id),
            status TEXT NOT NULL,
            flag_reason TEXT NOT NULL,
            requested_by TEXT NOT NULL,
            original_model_mode TEXT NOT NULL,
            original_model_recommendation TEXT NOT NULL,
            original_biased_score INTEGER NOT NULL,
            original_fairer_score INTEGER NOT NULL,
            original_biased_rank INTEGER NOT NULL,
            original_fairer_rank INTEGER NOT NULL,
            reviewer_action TEXT,
            outcome_label TEXT,
            justification TEXT,
            reviewer_name TEXT,
            created_at TEXT NOT NULL,
            decided_at TEXT
        );

        CREATE TABLE IF NOT EXISTS review_history (
            id TEXT PRIMARY KEY,
            review_id TEXT,
            applicant_id TEXT,
            applicant_name TEXT,
            event_type TEXT NOT NULL,
            actor TEXT NOT NULL,
            original_model_recommendation TEXT,
            reviewer_action TEXT,
            outcome_label TEXT NOT NULL,
            justification TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )


def seed_job_and_applicants(conn: sqlite3.Connection) -> None:
    """Insert or refresh the canonical synthetic requisition and 8 applicants."""
    seed = load_seed_payload()
    job = seed["job"]
    conn.execute(
        """
        INSERT INTO job_requisitions (
            requisition_id, title, department, level, shortlist_size, criteria_json, disclaimer
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(requisition_id) DO UPDATE SET
            title = excluded.title,
            department = excluded.department,
            level = excluded.level,
            shortlist_size = excluded.shortlist_size,
            criteria_json = excluded.criteria_json,
            disclaimer = excluded.disclaimer
        """,
        (
            job["requisition_id"],
            job["title"],
            job["department"],
            job["level"],
            job["shortlist_size"],
            json.dumps(job["criteria"]),
            job["disclaimer"],
        ),
    )

    for idx, applicant in enumerate(seed["applicants"]):
        conn.execute(
            """
            INSERT INTO applicants (
                id, sort_order, name, gender, gender_group, skills_json,
                experience, qualification, technical_skills,
                applied_experience, qualifications_projects
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                sort_order = excluded.sort_order,
                name = excluded.name,
                gender = excluded.gender,
                gender_group = excluded.gender_group,
                skills_json = excluded.skills_json,
                experience = excluded.experience,
                qualification = excluded.qualification,
                technical_skills = excluded.technical_skills,
                applied_experience = excluded.applied_experience,
                qualifications_projects = excluded.qualifications_projects
            """,
            (
                applicant["id"],
                idx,
                applicant["name"],
                applicant["gender"],
                applicant["gender_group"],
                json.dumps(applicant["skills"]),
                applicant["experience"],
                applicant["qualification"],
                applicant["technical_skills"],
                applicant["applied_experience"],
                applicant["qualifications_projects"],
            ),
        )


def init_database(db_path: Optional[Path] = None) -> None:
    """Initialize SQLite schema and seed canonical job/applicants if needed."""
    from app.reviews import ensure_initial_reviews_seeded

    with get_connection(db_path) as conn:
        create_tables(conn)
        seed_job_and_applicants(conn)
        ensure_initial_reviews_seeded(conn)


def fetch_job(conn: sqlite3.Connection) -> Dict[str, Any]:
    """Fetch the single demo requisition from SQLite."""
    row = conn.execute(
        "SELECT * FROM job_requisitions WHERE requisition_id = 'FRS-001'"
    ).fetchone()
    if row is None:
        raise RuntimeError("Demo requisition FRS-001 not found in database.")
    return {
        "requisition_id": row["requisition_id"],
        "title": row["title"],
        "department": row["department"],
        "level": row["level"],
        "shortlist_size": row["shortlist_size"],
        "criteria": json.loads(row["criteria_json"]),
        "disclaimer": row["disclaimer"],
    }


def fetch_applicants(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Fetch all synthetic applicants in canonical order from SQLite."""
    rows = conn.execute(
        "SELECT * FROM applicants ORDER BY sort_order ASC"
    ).fetchall()
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "gender": row["gender"],
            "gender_group": row["gender_group"],
            "skills": json.loads(row["skills_json"]),
            "experience": row["experience"],
            "qualification": row["qualification"],
            "technical_skills": row["technical_skills"],
            "applied_experience": row["applied_experience"],
            "qualifications_projects": row["qualifications_projects"],
        }
        for row in rows
    ]


def fetch_applicant_by_id(
    conn: sqlite3.Connection, applicant_id: str
) -> Optional[Dict[str, Any]]:
    """Fetch a single synthetic applicant by ID, or None if not found."""
    row = conn.execute(
        "SELECT * FROM applicants WHERE id = ?", (applicant_id,)
    ).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        "name": row["name"],
        "gender": row["gender"],
        "gender_group": row["gender_group"],
        "skills": json.loads(row["skills_json"]),
        "experience": row["experience"],
        "qualification": row["qualification"],
        "technical_skills": row["technical_skills"],
        "applied_experience": row["applied_experience"],
        "qualifications_projects": row["qualifications_projects"],
    }
