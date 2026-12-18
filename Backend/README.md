# AgriRent Backend (Python FastAPI + SQL Server)

Progressive migration backend for **AgriRent**, built with **Python 3.11**, **FastAPI**, **SQLAlchemy 2.x**, and **pyodbc** connecting to the existing `AgriRentDB` Microsoft SQL Server database.

> **Coexistence Note:** Legacy Express files (`server.js`, `routes/`, `controllers/`, `models/`) remain temporarily inside `Backend/` on port `5000` until each equivalent `/api/v1` FastAPI module on port `8000` is implemented, tested, and verified.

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
