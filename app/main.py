import os
import time
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

from app.logger import get_logger

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
STUDENT_NAME = os.getenv("STUDENT_NAME", "Ad Soyad")
STUDENT_ID = os.getenv("STUDENT_ID", "2026000000")
START_TIME = time.time()

logger = get_logger()

app = FastAPI(
    title="ESOF401 To-Do API",
    description="Small observable FastAPI application for ESOF401 Final Assignment.",
    version=APP_VERSION,
)

# Prometheus metrics
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["method", "endpoint", "status_code"],
)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)
HTTP_ERRORS_TOTAL = Counter(
    "http_errors_total",
    "Total number of HTTP 4xx and 5xx error responses",
    ["endpoint", "status_code"],
)
TASKS_TOTAL = Gauge(
    "tasks_total",
    "Current number of tasks stored in memory",
)


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=120, description="Task title")
    description: Optional[str] = Field(default="", max_length=500)
    priority: str = Field(default="medium", pattern="^(low|medium|high)$")


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=500)
    priority: Optional[str] = Field(default=None, pattern="^(low|medium|high)$")
    completed: Optional[bool] = None


class Task(BaseModel):
    id: int
    title: str
    description: str
    priority: str
    completed: bool = False


# In-memory store (seeded with one sample task)
tasks_db: Dict[int, Task] = {
    1: Task(
        id=1,
        title="Configure Docker, CI/CD, Prometheus, Grafana and Loki",
        description="ESOF401 Final Assignment starter task",
        priority="high",
        completed=False,
    )
}
next_task_id = 2
TASKS_TOTAL.set(len(tasks_db))


@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    start = time.perf_counter()
    path = request.url.path
    method = request.method
    try:
        response = await call_next(request)
        status_code = response.status_code
    except Exception:
        duration = time.perf_counter() - start
        HTTP_REQUESTS_TOTAL.labels(method=method, endpoint=path, status_code="500").inc()
        HTTP_ERRORS_TOTAL.labels(endpoint=path, status_code="500").inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(method=method, endpoint=path).observe(duration)
        logger.error(
            "Unhandled internal server error",
            extra={
                "method": method,
                "path": path,
                "status_code": 500,
                "duration_ms": round(duration * 1000, 2),
            },
            exc_info=True,
        )
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    duration = time.perf_counter() - start
    if path != "/metrics":
        HTTP_REQUESTS_TOTAL.labels(
            method=method, endpoint=path, status_code=str(status_code)
        ).inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(method=method, endpoint=path).observe(duration)
        if status_code >= 400:
            HTTP_ERRORS_TOTAL.labels(endpoint=path, status_code=str(status_code)).inc()
        log_extra = {
            "method": method,
            "path": path,
            "status_code": status_code,
            "duration_ms": round(duration * 1000, 2),
        }
        if status_code >= 500:
            logger.error("HTTP request failed with server error", extra=log_extra)
        elif status_code >= 400:
            logger.warning("HTTP request returned client error", extra=log_extra)
        else:
            logger.info("HTTP request completed", extra=log_extra)

    return response


@app.get("/", response_class=HTMLResponse)
def home():
    student_name = os.getenv("STUDENT_NAME", STUDENT_NAME)
    student_id = os.getenv("STUDENT_ID", STUDENT_ID)
    return f"""
    <html>
      <head><title>ESOF401 To-Do API</title></head>
      <body style="font-family: Arial, sans-serif; max-width: 680px; margin: 40px auto;">
        <h1>ESOF401 To-Do API</h1>
        <p><strong>Student:</strong> {student_name} ({student_id})</p>
        <p><strong>Version:</strong> {APP_VERSION}</p>
        <ul>
          <li><a href="/docs">Swagger API Docs (/docs)</a></li>
          <li><a href="/health">Health Check (/health)</a></li>
          <li><a href="/tasks">Tasks List (/tasks)</a></li>
          <li><a href="/metrics">Prometheus Metrics (/metrics)</a></li>
        </ul>
      </body>
    </html>
    """


@app.get("/health")
def health_check():
    student_name = os.getenv("STUDENT_NAME", STUDENT_NAME)
    student_id = os.getenv("STUDENT_ID", STUDENT_ID)
    uptime = round(time.time() - START_TIME, 2)
    logger.info("Health check requested", extra={"path": "/health", "status_code": 200})
    return {
        "status": "healthy",
        "service": "esof401-todo-api",
        "version": APP_VERSION,
        "student_name": student_name,
        "student_id": student_id,
        "uptime_seconds": uptime,
        "tasks_count": len(tasks_db),
    }


@app.get("/tasks", response_model=List[Task])
def list_tasks(completed: Optional[bool] = Query(default=None)):
    items = list(tasks_db.values())
    if completed is not None:
        items = [t for t in items if t.completed == completed]
    logger.info("Listed tasks", extra={"path": "/tasks", "status_code": 200})
    return items


@app.post("/tasks", response_model=Task, status_code=201)
def create_task(payload: TaskCreate):
    global next_task_id
    task = Task(
        id=next_task_id,
        title=payload.title.strip(),
        description=(payload.description or "").strip(),
        priority=payload.priority,
        completed=False,
    )
    tasks_db[next_task_id] = task
    next_task_id += 1
    TASKS_TOTAL.set(len(tasks_db))
    logger.info(
        f"Created task '{task.title}'",
        extra={"path": "/tasks", "status_code": 201, "task_id": task.id},
    )
    return task


@app.put("/tasks/{task_id}", response_model=Task)
def update_task(task_id: int, payload: TaskUpdate):
    task = tasks_db.get(task_id)
    if not task:
        logger.warning(
            f"Attempted to update non-existent task {task_id}",
            extra={"path": f"/tasks/{task_id}", "status_code": 404, "task_id": task_id},
        )
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    updated = task.model_copy(
        update={
            k: v
            for k, v in payload.model_dump(exclude_unset=True).items()
            if v is not None
        }
    )
    tasks_db[task_id] = updated
    logger.info(
        f"Updated task {task_id}",
        extra={"path": f"/tasks/{task_id}", "status_code": 200, "task_id": task_id},
    )
    return updated


@app.delete("/tasks/{task_id}")
def delete_task(task_id: int):
    if task_id not in tasks_db:
        logger.warning(
            f"Attempted to delete non-existent task {task_id}",
            extra={"path": f"/tasks/{task_id}", "status_code": 404, "task_id": task_id},
        )
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    del tasks_db[task_id]
    TASKS_TOTAL.set(len(tasks_db))
    logger.info(
        f"Deleted task {task_id}",
        extra={"path": f"/tasks/{task_id}", "status_code": 200, "task_id": task_id},
    )
    return {"deleted": True, "task_id": task_id}


@app.get("/simulate-error")
def simulate_error():
    """Deliberately triggers a 500 error for observability and alerting demos."""
    logger.error(
        "Simulated critical failure triggered on /simulate-error",
        extra={"path": "/simulate-error", "status_code": 500},
    )
    raise HTTPException(status_code=500, detail="Simulated internal failure for observability demo")


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
