from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "esof401-todo-api"
    assert "student_id" in data


def test_crud_task_lifecycle():
    # Create
    create_resp = client.post(
        "/tasks",
        json={"title": "Write CI pipeline", "description": "Add GitHub Actions", "priority": "high"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    task_id = created["id"]
    assert created["title"] == "Write CI pipeline"
    assert created["completed"] is False

    # List
    list_resp = client.get("/tasks")
    assert list_resp.status_code == 200
    assert any(t["id"] == task_id for t in list_resp.json())

    # Update
    update_resp = client.put(f"/tasks/{task_id}", json={"completed": True})
    assert update_resp.status_code == 200
    assert update_resp.json()["completed"] is True

    # Delete
    del_resp = client.delete(f"/tasks/{task_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True

    # Verify 404 after deletion
    missing_resp = client.delete(f"/tasks/{task_id}")
    assert missing_resp.status_code == 404


def test_metrics_endpoint():
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "tasks_total" in response.text


def test_simulate_error_endpoint():
    response = client.get("/simulate-error")
    assert response.status_code == 500
