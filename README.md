# FAIRS — Local Setup

## Requirements
- **Node.js 18+** and **npm**
- **Python 3.11+** and **pip**

---

## 1. Start the Backend

Open a terminal in the repository root:

**Windows (PowerShell):**
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --reload --port 8000
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
cp .env.example .env
python3 -m uvicorn app.main:app --reload --port 8000
```

- Backend URL: `http://127.0.0.1:8000`
- API Docs: `http://127.0.0.1:8000/docs`

---

## 2. Start the Frontend

Open a second terminal in the repository root:

```bash
cd Frontend_Clean/fairs-frontend
npm install
npm run dev
```

- Website URL: `http://localhost:5173`
