# AgriRent Deployment, Containers, CI/CD & AWS Architecture

> **Status:** Target Containerization & Cloud Readiness Specification  
> **Runtime Stack:** Three-folder topology — `backend/` (Python FastAPI `:8000` + `backend/.venv`), `intelligence/` (dedicated Python FastAPI `:8001` + `intelligence/.venv`), SQLAlchemy 2.x + `pyodbc` (`ODBC Driver 18 for SQL Server`), and `frontend/` (Vite + React 19 + TypeScript)  
> **Provisioning Policy:** **No live AWS resources** (ECS/EC2, S3 buckets, RDS for SQL Server, Secrets Manager entries) may be provisioned until explicit user authorization and production credentials are provided.

---

## 1. Local Development vs. Containerized Topologies

| Environment | Backend Runtime (`backend/`) | Intelligence Runtime (`intelligence/`) | Frontend Runtime (`frontend/`) | SQL Server (`AgriRentDB`) | External Adapters |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Windows Host Dev (Primary)** | Native `backend/.venv` (`uvicorn app.main:app --port 8000 --reload`) | Native `intelligence/.venv` (`uvicorn app.main:app --port 8001 --reload`) | Vite dev server (`npm run dev` on `:3000`, proxying `/api/v1` -> `:8000`) | Local `THEJAS\SQLEXPRESS` via Windows Auth (`Trusted_Connection=yes`) | Local FS storage, Razorpay mock, `UNCONFIGURED` / mocked Weather, Gemini, Voice |
| **Docker Compose (CI / Linux Parity)** | `backend/Dockerfile` (`:8000`) | `intelligence/Dockerfile` (`:8001`) | `frontend/Dockerfile` (Nginx `:80` / `:3000`) | Containerized SQL Server (`mssql/server:2022-latest` for schema parity/tests) or SQL login to host | Adapter stubs or test env vars |
| **AWS Production (Target)** | ECS Fargate (or EC2 ASG) behind ALB | ECS Fargate internal service (`:8001`, called by `backend/` via `httpx`) | S3 + CloudFront CDN | Amazon RDS for SQL Server (Multi-AZ, private subnet, TLS) | AWS S3, Razorpay Live, OpenWeatherMap, Google Gemini, Cloud STT/TTS |

> **Windows Auth Container Note:** Linux Docker containers cannot use Windows SSPI/NTLM (`Trusted_Connection=yes`) against `THEJAS\SQLEXPRESS` without Kerberos configuration. For Windows host development with Windows Auth, run both `backend/` (`:8000`) and `intelligence/` (`:8001`) natively from `backend/.venv` and `intelligence/.venv`; use `docker-compose.yml` with SQL authentication (`DB_USER`/`DB_PASSWORD`) for container parity testing and CI.

---

## 2. Backend & Intelligence `Dockerfile`s (`backend/Dockerfile`, `intelligence/Dockerfile`)

Python 3.11+ slim images installing Microsoft **ODBC Driver 18 for SQL Server** (`msodbcsql18` + `unixodbc`) for `pyodbc`:

```dockerfile
# backend/Dockerfile (intelligence/Dockerfile follows the same pattern exposing 8001)
FROM python:3.12-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    gnupg2 \
    unixodbc-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv && \
    /opt/venv/bin/pip install --upgrade pip && \
    /opt/venv/bin/pip install -r requirements.txt

FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gnupg2 \
    unixodbc \
    ca-certificates \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && apt-get purge -y gnupg2 \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system appgroup && useradd --system --gid appgroup --create-home appuser

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY ./app ./app

RUN mkdir -p /app/uploads && chown -R appuser:appgroup /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/v1/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
```

---

## 3. Frontend `Dockerfile` (`frontend/Dockerfile`)

Multi-stage Node 22 build compiling TypeScript (`npm run typecheck && npm run build`) and serving static assets via unprivileged Nginx (`nginx:1.27-alpine`):

```dockerfile
# frontend/Dockerfile
FROM node:22-alpine AS builder

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
ARG VITE_API_BASE_URL=""
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run typecheck && npm run build

FROM nginx:1.27-alpine AS runtime

COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -qO- http://127.0.0.1/healthz || exit 1
```

Key `nginx.conf` directives:
- SPA fallback: `try_files $uri $uri/ /index.html;`
- Reverse proxy `/api/v1` and `/api/v1/ws` (with `Upgrade` / `Connection "upgrade"` headers for FastAPI WebSockets) to `http://backend:8000` in Compose or ALB in AWS.
- Security headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`.

---

## 4. Local Container Orchestration (`docker-compose.yml`)

```yaml
services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    env_file:
      - ./backend/.env
    environment:
      APP_ENV: development
      DB_SERVER: sqlserver,1433
      DB_NAME: AgriRentDB
      DB_TRUSTED_CONNECTION: "false"
      INTELLIGENCE_SERVICE_URL: http://intelligence:8001
    ports:
      - "8000:8000"
    depends_on:
      sqlserver:
        condition: service_healthy
      intelligence:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8000/api/v1/health/db"]
      interval: 15s
      timeout: 5s
      retries: 5
      start_period: 20s

  intelligence:
    build:
      context: ./intelligence
      dockerfile: Dockerfile
    env_file:
      - ./intelligence/.env
    environment:
      APP_ENV: development
      DB_SERVER: sqlserver,1433
      DB_NAME: AgriRentDB
      DB_TRUSTED_CONNECTION: "false"
    ports:
      - "8001:8001"
    depends_on:
      sqlserver:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8001/api/v1/health/db"]
      interval: 15s
      timeout: 5s
      retries: 5
      start_period: 20s

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "3000:80"
    depends_on:
      backend:
        condition: service_healthy

  sqlserver:
    image: mcr.microsoft.com/mssql/server:2022-latest
    environment:
      ACCEPT_EULA: "Y"
      MSSQL_PID: "Express"
      MSSQL_SA_PASSWORD: "${LOCAL_MSSQL_SA_PASSWORD}"
    ports:
      - "14333:1433"
    volumes:
      - agrirent_mssql_data:/var/opt/mssql
    healthcheck:
      test: ["/opt/mssql-tools18/bin/sqlcmd", "-S", "localhost", "-U", "sa", "-P", "${LOCAL_MSSQL_SA_PASSWORD}", "-C", "-Q", "SELECT 1"]
      interval: 10s
      timeout: 5s
      retries: 10

volumes:
  agrirent_mssql_data:
```

---

## 5. Environment Configuration (`.env.example`) & Secrets Handling

All runtime configuration is validated at FastAPI startup using `pydantic-settings` (`BaseSettings`). `.env` files are excluded in [`.gitignore`](../.gitignore) and must never be committed.

### 5.1 Reference `.env.example`

```dotenv
# Application
APP_ENV=development                  # development | test | staging | production
APP_NAME=AgriRent API
LOG_LEVEL=INFO
CORS_ORIGINS=["http://localhost:3000"]

# SQL Server (AgriRentDB)
DB_DRIVER=ODBC Driver 18 for SQL Server
DB_SERVER=THEJAS\SQLEXPRESS
DB_NAME=AgriRentDB
DB_TRUSTED_CONNECTION=true           # true for local Windows Auth; false in production/Docker
DB_USER=                             # Required when DB_TRUSTED_CONNECTION=false
DB_PASSWORD=                         # Required when DB_TRUSTED_CONNECTION=false (Secrets Manager in AWS)
DB_TRUST_SERVER_CERTIFICATE=true     # false in production with valid RDS CA cert
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20

# Auth & Security (fail-fast in production if default/short)
JWT_SECRET_KEY=replace-with-64-char-random-secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=30
COOKIE_SECURE=false                  # true in staging/production HTTPS

# Internal Microservice Routing (backend/ -> intelligence/)
INTELLIGENCE_SERVICE_URL=http://127.0.0.1:8001

# Pricing Configuration (Module 2)
PRICING_SERVICE_FEE_BPS=0
PRICING_GST_BPS=1800

# External Service Adapters (Server-Side Only)
STORAGE_PROVIDER=local               # local | s3
LOCAL_UPLOAD_DIR=./uploads
AWS_REGION=ap-south-1
S3_BUCKET_NAME=

PAYMENT_PROVIDER=mock                # mock | razorpay
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
RAZORPAY_WEBHOOK_SECRET=

WEATHER_PROVIDER=unconfigured        # unconfigured | openweathermap
OPENWEATHER_API_KEY=

LLM_PROVIDER=fallback                # fallback | gemini
GEMINI_API_KEY=

VOICE_PROVIDER=unconfigured          # unconfigured | sarvam | google
VOICE_API_KEY=
```

### 5.2 Production Secrets Guardrails

- **Startup Fail-Fast:** When `APP_ENV in ("staging", "production")`:
  - `JWT_SECRET_KEY` must be `>= 32` chars and not equal to any placeholder value.
  - `DB_TRUSTED_CONNECTION` must be `false` with non-empty `DB_USER` / `DB_PASSWORD`, and `DB_TRUST_SERVER_CERTIFICATE=false` (verifying RDS TLS certificate).
  - `COOKIE_SECURE` must be `true`.
- **AWS Secrets Manager Injection:** In ECS Fargate, secrets (`DB_PASSWORD`, `JWT_SECRET_KEY`, `RAZORPAY_*`, `OPENWEATHER_API_KEY`, `GEMINI_API_KEY`, `VOICE_API_KEY`) are injected as ECS `secrets` references at container launch—never baked into Docker layers or `.env` files in the image.

---

## 6. Health Probes & Structured Logging

### 6.1 Health & Readiness Endpoints

| Endpoint | Purpose | Checks Executed | Responses |
| :--- | :--- | :--- | :--- |
| **`GET /api/v1/health`** | Process liveness probe (ALB / ECS / Docker `HEALTHCHECK`) | FastAPI event loop alive; zero external DB calls so transient DB hiccups do not restart healthy app containers unnecessarily | `200 OK`: `{"status": "ok", "service": "agrirent-api", "version": "...", "timestamp": "..."}` |
| **`GET /api/v1/health/db`** | Database readiness probe (deployment verification & Compose dependency gate) | Executes `SELECT DB_NAME() AS db_name, COUNT(*) AS table_count FROM sys.tables` via SQLAlchemy `SessionLocal` with short timeout | `200 OK`: `{"status": "ok", "database": "AgriRentDB", "tableCount": 30}`<br>`503 Service Unavailable` if SQL Server unreachable or `table_count < 30` |

### 6.2 Structured JSON Logging

Every FastAPI worker emits single-line JSON logs to `stdout` for CloudWatch Logs / container log drivers:

```json
{
  "timestamp": "2026-12-18T14:55:00.123Z",
  "level": "INFO",
  "logger": "agrirent.http",
  "request_id": "9f8b2d3a-4c12-4e7a-9b1f-1a2b3c4d5e6f",
  "user_id": "104",
  "method": "POST",
  "path": "/api/v1/bookings",
  "status_code": 201,
  "latency_ms": 42.6,
  "message": "request completed"
}
```

- **Correlation Alignment:** Middleware binds `X-Request-Id` (`request_id`) to `contextvars`, echoes it in the HTTP response header, and passes the same UUID to `core.AuditLogs.CorrelationId`.
- **Redaction Filter:** Logging middleware and adapter wrappers strictly redact `Authorization`, `Cookie`, `Set-Cookie`, `PasswordHash`, `TokenHash`, `RAZORPAY_WEBHOOK_SECRET`, `OPENWEATHER_API_KEY`, `GEMINI_API_KEY`, and raw voice audio bytes.

---

## 7. GitHub Actions CI/CD Pipeline

### 7.1 Continuous Integration (`.github/workflows/ci.yml`)

Triggered on pull requests to `develop` and `main` and pushes to `develop`:

```yaml
name: AgriRent CI
on:
  pull_request:
    branches: [develop, main]
  push:
    branches: [develop]

jobs:
  backend-test:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: backend
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: "pip"
      - run: pip install -r requirements-dev.txt
      - run: pytest tests/unit tests/api -v

  intelligence-test:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: intelligence
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: "pip"
      - run: pip install -r requirements-dev.txt
      - run: pytest tests -v

  frontend-test:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: frontend
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "22"
          cache: "npm"
          cache-dependency-path: frontend/package-lock.json
      - run: npm ci
      - run: npm run typecheck
      - run: npm test
      - run: npm run build

  docker-build-check:
    runs-on: ubuntu-latest
    needs: [backend-test, intelligence-test, frontend-test]
    steps:
      - uses: actions/checkout@v4
      - run: docker build -f backend/Dockerfile backend
      - run: docker build -f intelligence/Dockerfile intelligence
      - run: docker build -f frontend/Dockerfile frontend
```

### 7.2 Continuous Deployment (`.github/workflows/cd.yml` — Gated)

- Configured as a manual `workflow_dispatch` / protected-environment job (`staging`, `production`) using GitHub OIDC (`aws-actions/configure-aws-credentials`) rather than long-lived IAM keys.
- **Disabled / Not Executed** until AWS account provisioning is explicitly approved by the user: pushes tagged images to Amazon ECR, updates ECS task definition, waits for `/api/v1/health` and `/api/v1/health/db` target group health, and rolls back automatically on failed health checks.

---

## 8. AWS Production Deployment Architecture (Blueprint)

> [!IMPORTANT]
> This section is an **architecture blueprint only**. No live AWS infrastructure (ECS, EC2, S3, RDS, CloudFront, Secrets Manager) is created or modified without explicit user authorization.

```mermaid
flowchart TB
    User["Farmer / Owner / Admin Browser"] -->|"HTTPS / WSS"| R53["Amazon Route 53 + ACM TLS"]
    R53 --> CF["Amazon CloudFront"]
    CF -->|"Static SPA (/*)"| S3Web["S3 Bucket: Frontend Static Assets"]
    CF -->|"API (/api/v1/*) & WebSockets (/api/v1/ws)"| ALB["Application Load Balancer (HTTPS, WebSocket sticky routing)"]

    subgraph VPC["AWS VPC (ap-south-1)"]
        subgraph PrivateApp["Private App Subnets"]
            ECS["ECS Fargate Service: backend/ (:8000)<br/>FastAPI + Uvicorn (backend/Dockerfile)<br/>Health: /api/v1/health & /api/v1/health/db"]
            ECSIntel["ECS Fargate Internal Service: intelligence/ (:8001)<br/>FastAPI + Uvicorn (intelligence/Dockerfile)<br/>Read-Only AgriRentDB + Engines"]
        end
        subgraph PrivateDB["Private DB Subnets"]
            RDS[("Amazon RDS for SQL Server<br/>Multi-AZ | AgriRentDB (30 Tables)<br/>TLS Enforced")]
        end
        Secrets["AWS Secrets Manager<br/>(DB creds, JWT, Razorpay, OWM, Gemini)"]
        Logs["CloudWatch Logs & Alarms"]
    end

    S3Media["S3 Bucket: Equipment Images & KYC Docs<br/>(Private + Presigned URLs)"]
    ExtAPIs["External APIs<br/>Razorpay | OpenWeatherMap | Gemini | Voice"]

    ALB --> ECS
    ECS -->|"httpx (:8001)"| ECSIntel
    ECS -->|"SQLAlchemy 2.x + pyodbc (R/W)"| RDS
    ECSIntel -->|"SQLAlchemy 2.x + pyodbc (Read-Only)"| RDS
    ECS --> Secrets
    ECS --> Logs
    ECS -->|"Presigned PUT/GET"| S3Media
    ECS -->|"Outbound NAT Gateway"| ExtAPIs
```

### 8.1 AWS Component Responsibilities

1. **Compute (ECS Fargate preferred over EC2):** Runs `backend/Dockerfile` (`:8000`) and internal `intelligence/Dockerfile` (`:8001`) in private subnets across 2+ AZs with auto-scaling on CPU/request count and ALB health checks targeting `/api/v1/health` (and deployment smoke verification on `/api/v1/health/db`).
2. **Database (Amazon RDS for SQL Server):** Deployed in isolated private DB subnets (zero public internet access), Multi-AZ standby, automated encrypted snapshots, TLS enforced, and a least-privilege SQL Server service account (`SELECT`/`INSERT`/`UPDATE`/`DELETE` on the 8 `AgriRentDB` schemas without `sysadmin`). Existing `AgriRentDB` schema is restored/imported cleanly—never via `Base.metadata.create_all()`.
3. **Object Storage (Amazon S3):**
   - **Media/KYC Bucket:** Private (`Block Public Access` enabled), SSE-S3/KMS encryption, accessed via short-lived presigned PUT/GET URLs generated by FastAPI `StorageAdapter` (matching `market.EquipmentImages.StorageKey` and `market.OwnerDocuments`).
   - **Static Frontend Bucket:** Serves Vite `dist/` behind CloudFront OAC.
4. **Networking & Security:**
   - Security groups restrict RDS port `1433` exclusively to the ECS/EC2 application security group, and restrict ECS port `8000` exclusively to the ALB security group.
   - Outbound calls to Razorpay, OpenWeatherMap, Google Gemini, and Voice APIs route through a VPC NAT Gateway with strict timeouts (`httpx` connect/read timeouts).
5. **Pre-Provisioning Checklist (Before Any Live Rollout):**
   - User approval for AWS account/region (`ap-south-1` Mumbai recommended for KA/TN/KL latency).
   - Execution of approved `docs/sql/add-auth-token-tables.sql` (if email verification / password reset tables are enabled).
   - Provisioned Secrets Manager entries for all external provider keys and SQL service credentials.
   - Verified passing CI run (`pytest`, `vitest run`, `tsc --noEmit`, Docker builds).
