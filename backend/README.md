# Fairs educational API

This is a classroom prototype for demonstrating how documented, job-related
criteria and an intentionally fictional group preference can change simulated
screening recommendations. **It is not for real hiring.** Scores are not
objective measures of a person's worth or suitability.

## Setup and run

Requires Python 3.11 or newer.

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

The service listens at `http://127.0.0.1:8000`. Interactive OpenAPI
documentation is available at `/docs`.

Run the backend tests from the repository root:

```bash
python3.11 -m pytest -c backend/pytest.ini backend/tests
```

## Endpoints

- `GET /health` — health status.
- `GET /applicants` — fictional applicants, including synthetic groups used
  only for auditing and the controlled comparison.
- `GET /job` — the fictional demo role and its configured criteria.
- `POST /score` — score all applicants or selected IDs. Fair mode is the
  default:

  ```json
  {"mode": "fair", "applicant_ids": ["app-001"]}
  ```

  The bias demonstration requires a visibly explicit preference:

  ```json
  {
    "mode": "bias_demo",
    "applicant_ids": ["app-003", "app-004"],
    "bias_preference": {
      "attribute": "synthetic_group",
      "preferred_value": "Group A",
      "points": 20
    }
  }
  ```

- `POST /fairness/compare` — group selection rates and disparate-impact
  indicators for fair and bias-demo scores, plus controlled paired results:

  ```json
  {
    "cutoff": 60,
    "bias_preference": {
      "attribute": "synthetic_group",
      "preferred_value": "Group A",
      "points": 20
    }
  }
  ```

- `POST /reviews` — submit an independent human decision:

  ```json
  {
    "applicant_id": "app-001",
    "decision": "advance",
    "reason": "Optional classroom note"
  }
  ```

  Decisions are `advance`, `do_not_advance`, or `needs_more_information`.
  The response includes a review ID and UTC timestamp.
- `GET /reviews` — retrieve all submitted reviews; optionally filter with
  `?applicant_id=app-001`.

Invalid request bodies receive FastAPI/Pydantic `422` responses. Unknown
applicant IDs receive `404` responses.

## Scoring and fairness demonstration

The fair score in `app/scoring.py` uses only the job's listed skills (40
possible points), relevant experience (30), and required certifications (30).
Experience points scale up to the configured minimum-years target. The total is
compared with the demo job's 60-point threshold. Every criterion and its
earned/possible points is returned as a breakdown.

The separate bias-demo adjustment adds explicitly configured points when an
applicant matches the selected fictional `synthetic_group`; its score is capped
at 100 and its breakdown item is clearly labeled as invalid hiring logic. It is
not part of the fair-scoring function. Fair scores are included alongside the
adjusted score so the artificial change is visible.

Group selection rates use the request's score cutoff. The disparate-impact
ratio is the lowest non-empty-group rate divided by the highest; it is `null`
when no groups have data or every rate is zero. Empty groups have a `null`
selection rate. These are educational indicators, **not legal conclusions**.
The controlled pairs have identical skills, experience, and certifications
with different fictional group labels. Their comparisons are descriptive,
not inferential statistical tests.

## Data provenance and limitations

`data/applicants.csv` and `data/demo_job.json` are hand-authored, entirely
fictional fixtures created for this classroom demonstration. Names are invented;
no real resumes, personal data, external dataset, hiring outcome, or model
prediction is used. `Group A` and `Group B` are synthetic stand-ins for
demographic groups, not claims about real people or populations. These tiny
examples cannot establish that a system is fair or discriminatory, and the
configured criteria and threshold are illustrative choices rather than a
validated hiring standard.

Human-review decisions are stored separately from recommendations in an
in-memory list. They are lost when the service process stops; this prototype
does not provide authentication, durable storage, or a real hiring workflow.
