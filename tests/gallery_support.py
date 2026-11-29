BASE = "https://gallery.test"
PASSWORD = "disposable-test-password"


def enter(client, role, email=None):
    csrf = client.get("/api/session").json()["csrf"]
    if role == "visitor":
        path, body = "visitor", {"name": "Guest"}
    else:
        path, body = "login", {"role": role, "email": email or role + "@example.test", "password": PASSWORD}
    response = client.post("/api/auth/" + path, json=body, headers={"x-csrf-token": csrf})
    assert response.status_code == 200
    client.headers["x-csrf-token"] = response.json()["csrf"]


def create_draft(owner, day="2026-11-29"):
    result = owner.post("/api/editions/draft", json={"date": day})
    assert result.status_code == 201
    return "/api/editions/" + result.json()["id"]
