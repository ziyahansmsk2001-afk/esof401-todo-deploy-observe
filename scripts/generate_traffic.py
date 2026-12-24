"""Generates normal, warning (404), and error (500) traffic against the local API."""

import json
import time
import urllib.error
import urllib.request

BASE_URL = "http://localhost:8000"


def send_request(method: str, path: str, body: dict | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    req = urllib.request.Request(f"{BASE_URL}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


def main():
    print("Generating observability traffic against", BASE_URL)

    # 1. Normal health and list requests (INFO logs)
    for i in range(10):
        status, _ = send_request("GET", "/health")
        print(f"[INFO] GET /health -> {status}")
        status, _ = send_request("GET", "/tasks")
        print(f"[INFO] GET /tasks -> {status}")
        time.sleep(0.2)

    # 2. Create, update and delete tasks (INFO logs)
    created_ids = []
    for i in range(5):
        status, body = send_request(
            "POST",
            "/tasks",
            {"title": f"Demo task #{i + 1}", "description": "Generated for metrics/logs", "priority": "medium"},
        )
        print(f"[INFO] POST /tasks -> {status}")
        if status == 201:
            created_ids.append(json.loads(body)["id"])
        time.sleep(0.2)

    for tid in created_ids[:2]:
        status, _ = send_request("PUT", f"/tasks/{tid}", {"completed": True})
        print(f"[INFO] PUT /tasks/{tid} -> {status}")

    for tid in created_ids[2:4]:
        status, _ = send_request("DELETE", f"/tasks/{tid}")
        print(f"[INFO] DELETE /tasks/{tid} -> {status}")

    # 3. Warning requests: 404 Not Found (WARNING logs)
    for bad_id in (999, 1000, 1001):
        status, _ = send_request("DELETE", f"/tasks/{bad_id}")
        print(f"[WARNING] DELETE /tasks/{bad_id} -> {status}")
        time.sleep(0.2)

    # 4. Error requests: 500 Internal Server Error (ERROR logs + triggers Grafana Alert >= 3)
    for i in range(5):
        status, _ = send_request("GET", "/simulate-error")
        print(f"[ERROR] GET /simulate-error -> {status}")
        time.sleep(0.3)

    print("Done! Open Grafana at http://localhost:3000 to view metrics, alerts, and Loki logs.")


if __name__ == "__main__":
    main()
