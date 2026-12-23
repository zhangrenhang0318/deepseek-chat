def test_register_success_returns_token(client):
    resp = client.post(
        "/api/auth/register", json={"username": "alice", "password": "secret123"}
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["username"] == "alice"
    assert "password" not in data["user"]


def test_register_duplicate_username(client):
    client.post(
        "/api/auth/register", json={"username": "alice", "password": "secret123"}
    )
    resp = client.post(
        "/api/auth/register", json={"username": "alice", "password": "another1"}
    )
    assert resp.status_code == 409
    assert resp.json()["detail"] == "用户名已存在"


def test_register_invalid_username(client):
    resp = client.post(
        "/api/auth/register", json={"username": "a b!", "password": "secret123"}
    )
    assert resp.status_code == 422


def test_register_short_password(client):
    resp = client.post(
        "/api/auth/register", json={"username": "bob", "password": "123"}
    )
    assert resp.status_code == 422


def test_login_success(client):
    client.post(
        "/api/auth/register", json={"username": "alice", "password": "secret123"}
    )
    resp = client.post(
        "/api/auth/login", json={"username": "alice", "password": "secret123"}
    )
    assert resp.status_code == 200
    assert resp.json()["access_token"]


def test_login_wrong_password(client):
    client.post(
        "/api/auth/register", json={"username": "alice", "password": "secret123"}
    )
    resp = client.post(
        "/api/auth/login", json={"username": "alice", "password": "wrongpass"}
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "用户名或密码错误"


def test_login_unknown_user(client):
    resp = client.post(
        "/api/auth/login", json={"username": "nobody", "password": "secret123"}
    )
    assert resp.status_code == 401


def test_me_requires_token(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401


def test_me_with_invalid_token(client):
    resp = client.get(
        "/api/auth/me", headers={"Authorization": "Bearer invalid.token.value"}
    )
    assert resp.status_code == 401


def test_me_with_token(client, auth_headers):
    resp = client.get("/api/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["username"] == "tester"
