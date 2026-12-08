import csv
import json
from pathlib import Path
from typing import List, Tuple

from app.models import Applicant, DemoJob

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_demo_data() -> Tuple[List[Applicant], DemoJob]:
    with (DATA_DIR / "applicants.csv").open(newline="", encoding="utf-8") as file:
        applicants = [
            Applicant(
                applicant_id=row["applicant_id"],
                name=row["name"],
                skills=[value for value in row["skills"].split("|") if value],
                years_experience=float(row["years_experience"]),
                certifications=[
                    value for value in row["certifications"].split("|") if value
                ],
                synthetic_group=row["synthetic_group"],
                pair_id=row["pair_id"],
            )
            for row in csv.DictReader(file)
        ]
    with (DATA_DIR / "demo_job.json").open(encoding="utf-8") as file:
        job = DemoJob(**json.load(file))
    return applicants, job
