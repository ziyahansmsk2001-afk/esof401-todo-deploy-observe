# ESOF401 Final Assignment: From Code to Production

**Course:** ESOF401 – Software Deployment and Maintenance  
**Student:** `[Ziyahan Şimşek]` (`[20232022837]`)  
**Application:** FastAPI To-Do REST API with Automated CI/CD, Metrics, Alerting, and Centralized Logging

## Architecture Overview

```mermaid
flowchart LR
    Dev[Developer / GitHub Push] --> GHA[GitHub Actions CI/CD<br/>Build → Test → Package → GHCR]
    Client[Client / Traffic Script] --> App[FastAPI To-Do App<br/>:8000 /health /tasks /metrics]
    App -- "/metrics scrape (5s)" --> Prom[Prometheus :9090]
    App -- "JSON stdout logs" --> Promtail[Promtail]
    Promtail -- "Push logs" --> Loki[Grafana Loki :3100]
    Prom --> Grafana[Grafana :3000<br/>Dashboards & Alerts]
    Loki --> Grafana
```

## Chosen Tools (4 Phases — 3 Mandatory + 1 Bonus)

1. **Packaging:** Docker & Docker Compose (`Dockerfile`, `docker-compose.yml`)
2. **Deployment (CI/CD):** GitHub Actions (`.github/workflows/ci.yml` — builds, runs `pytest`, packages Docker image, smoke-tests it, and pushes to `ghcr.io`)
3. **Monitoring:** Prometheus + Grafana (`monitoring/prometheus.yml`, pre-provisioned dashboard & HTTP 5xx alert rule)
4. **Logging (Bonus):** Grafana Loki + Promtail (`logging/loki-config.yml`, `logging/promtail-config.yml`)

## Quick Start

### Prerequisites
- Docker Desktop (or Docker Engine + Docker Compose v2)
- Python 3.11+ (optional, for running local tests or traffic script)

### 1. Configure your Student Name & ID
```bash
cp .env.example .env
```
Edit `.env` and set `STUDENT_NAME` and `STUDENT_ID` to your own name and student number. Also update the dashboard title in `monitoring/grafana/provisioning/dashboards/todo-observability-dashboard.json`.

### 2. Start the entire stack
```bash
docker compose up -d --build
```

### 3. Access the services

| Service | URL | Credentials / Notes |
| :--- | :--- | :--- |
| **To-Do API** | http://localhost:8000 | Swagger UI: http://localhost:8000/docs |
| **Health Check** | http://localhost:8000/health | Returns JSON status + Student ID |
| **Prometheus Metrics** | http://localhost:8000/metrics | Raw Prometheus exposition format |
| **Prometheus UI** | http://localhost:9090 | Check Status → Targets |
| **Grafana** | http://localhost:3000 | `admin` / `admin` (Dashboard: *ESOF401*) |
| **Loki Ready Endpoint** | http://localhost:3100/ready | Queried via Grafana → Explore → Loki |

### 4. Generate Demo Traffic (Normal + Warnings + Errors)
```bash
python3 scripts/generate_traffic.py
```

### 5. Filter Logs in Grafana Loki
Open **Grafana → Explore → Select Loki**, then run:
- All logs: `{service="esof401-todo-api"}`
- Errors only: `{service="esof401-todo-api", level="ERROR"}`
- Warnings only: `{service="esof401-todo-api", level="WARNING"}`

### 6. Run Automated Tests Locally
```bash
pip install -r requirements.txt
pytest -v
```

### 7. Stop and Clean Up
```bash
docker compose down
```
