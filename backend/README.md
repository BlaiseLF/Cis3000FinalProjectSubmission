# Fairs: Discrimination-Free AI Hiring — Backend

Educational Python/FastAPI backend for **Fairs: Discrimination-Free AI Hiring**, reproducing the deterministic Figma simulation and providing a separate experimental `scikit-learn` fairness module.

> **Educational Simulation Notice:** All applicants, requisition details (`FRS-001`), scores, reviews, and ML training examples are 100% synthetic. This system is not intended for real hiring or production recruitment workflows.

---

## Setup & Running Locally

Requires **Python 3.11+**.

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

- API base URL: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

Run the test suite from `backend/`:

```powershell
pytest
```

---

## Architecture & Data Flow

```text
backend/
├── .env.example
├── pytest.ini
├── requirements.txt
├── README.md
├── data/
│   ├── seed_data.json      # Canonical FRS-001 job & 8 synthetic applicants
│   └── fairs.db            # SQLite persistence (auto-created on startup)
├── app/
│   ├── config.py           # Environment config, DB path, CORS origins
│   ├── db.py               # SQLite schema, connection management, seeding
│   ├── schemas.py          # Pydantic v2 request/response contracts
│   ├── scoring.py          # Deterministic rule-based scoring, ranking, tie-breaking & explanations
│   ├── fairness.py         # Dynamic gender selection rates, gaps, shortlist changes & limitations
│   ├── reviews.py          # Human review queue, APPROVE/OVERRIDE/RECONSIDER & audit history
│   ├── ml_experiment.py    # Separate scikit-learn synthetic ML fairness experiment
│   └── main.py             # FastAPI routes, OpenAPI docs & CORS middleware
└── tests/
    └── test_api.py         # End-to-end pytest verification suite
```

### Canonical Rule-Based Scoring & Tie-Breaking
- **Job-related evidence (`/100`)**: `technical_skills (/40) + applied_experience (/30) + qualifications_projects (/30)`.
  - Note: Nora Patel uses the exact required component split `30 + 21 + 23 = 74` (matching `Frontend_Clean/fairs-frontend/src/data.ts` evidence total `74`, where `data.ts` splits `30 + 20 + 24`).
- **BIASED mode**: adds an explicitly labeled unjustified `+14` demographic bonus to male applicants.
  - Top-4 shortlist: `Owen (99)`, `Theo (96)`, `Maya (92)`, `Eli (90)`.
- **FAIRER mode**: removes the bonus and scores strictly on job-related evidence.
  - Top-4 shortlist: `Maya (92)`, `Lena (88)`, `Owen (85)`, `Theo (82)`.
- **Deterministic tie-breaking rule**: descending `final_score`, then descending `evidence_total`, `technical_skills`, `applied_experience`, `qualifications_projects`, then ascending `name` and `id`.

### Experimental ML Module Separation (`GET /api/ml/metrics`)
- The deterministic Figma simulation above is **rule-based** and is never altered by ML predictions.
- `app/ml_experiment.py` trains three `scikit-learn` `StandardScaler + LogisticRegression` pipelines on a reproducible (`random_state=42`) synthetic dataset (`N=600`, stratified 75/25 split):
  1. **Biased Historical ML Model** (trained on discriminatory historical labels with `gender_is_male` and `proxy_network_score`).
  2. **Proxy-Blindness Diagnostic Model** (gender column dropped, `proxy_network_score` kept — showing proxy bias persists).
  3. **Job-Related ML Model** (trained on job-related qualification labels using only the three rubric features).
- **Departure from optional external pretrained model**: No Kaggle or Hugging Face pretrained model was downloaded because no license-verified, domain-matched model exists for this synthetic rubric schema; transparent in-repo `scikit-learn` training on synthetic data avoids unverified external bias and licensing ambiguity.

---

## REST Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Service health and SQLite readiness |
| `GET` | `/api/job` | Fictional requisition `FRS-001` |
| `GET` | `/api/applicants` | All 8 applicants with dual-mode scores & ranks |
| `GET` | `/api/applicants/{id}` | Single applicant detail & rubric breakdown |
| `GET` | `/api/screening?mode=biased\|fairer` | Deterministic ranking & top-4 shortlist |
| `GET` | `/api/fairness` | Gender selection rates, gaps, shortlist changes & warnings |
| `GET` | `/api/explanations/{id}` | Arithmetic breakdown, ranks & dynamic explanations |
| `GET` | `/api/reviews` | Flagged queue, decided reviews & audit history |
| `POST` | `/api/reviews` | Create human review request (`applicant_id`) |
| `POST` | `/api/reviews/{id}/decision` | Record `APPROVE`, `OVERRIDE`, or `RECONSIDER` |
| `POST` | `/api/reviews/reset` | Reset review queue & history to demo baseline |
| `GET` | `/api/ml/metrics` | Real evaluation metrics from the synthetic ML experiment |

---

## Example Frontend `fetch()` Calls

```ts
const API_BASE = "http://127.0.0.1:8000";

// 1. Load screening rankings in fairer mode
const screening = await fetch(`${API_BASE}/api/screening?mode=fairer`).then(r => r.json());

// 2. Load fairness audit comparison
const fairness = await fetch(`${API_BASE}/api/fairness`).then(r => r.json());

// 3. Load arithmetic explanation for Lena
const explanation = await fetch(`${API_BASE}/api/explanations/lena`).then(r => r.json());

// 4. Record a human review decision
const decision = await fetch(`${API_BASE}/api/reviews/rev-lena/decision`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    action: "OVERRIDE",
    justification: "Lena has 88 job-related evidence points and only missed the biased cutoff due to the +14 boost.",
    reviewer_name: "Hiring Lead"
  })
}).then(r => r.json());

// 5. Reset demo human reviews
await fetch(`${API_BASE}/api/reviews/reset`, { method: "POST" });
```
