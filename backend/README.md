# AgriRent Backend (Python FastAPI + SQL Server)

Backend API for **AgriRent**, built with **Python 3.11**, **FastAPI**, **SQLAlchemy 2.x**, and **pyodbc** connecting to the existing `AgriRentDB` Microsoft SQL Server database. Intelligence engines (NL query parser, recommendation, pricing estimator, and regional agriculture context) run in-process under `/api/v1/intelligence/*`.

## Local Setup (Windows Authentication)

1. Activate virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. Copy environment template:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Run FastAPI server:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
   ```
4. Inspect OpenAPI docs at `http://127.0.0.1:8000/docs` and database readiness at `http://127.0.0.1:8000/api/v1/health/db`.

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests -v
```
