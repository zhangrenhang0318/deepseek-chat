def _create(client, headers, title=None):
    body = {"title": title} if title is not None else {}
    return client.post("/api/conversations", json=body, headers=headers)


def test_conversations_require_auth(client):
    assert client.get("/api/conversations").status_code == 401
    assert client.post("/api/conversations", json={}).status_code == 401


def test_create_and_list_conversations(client, auth_headers):
    r1 = _create(client, auth_headers)
    assert r1.status_code == 201
    assert r1.json()["title"] == "新对话"

    r2 = _create(client, auth_headers, "我的会话")
    assert r2.json()["title"] == "我的会话"

    listing = client.get("/api/conversations", headers=auth_headers)
    assert listing.status_code == 200
    ids = [c["id"] for c in listing.json()]
    assert ids == [r2.json()["id"], r1.json()["id"]]


def test_get_conversation_detail(client, auth_headers):
    conv = _create(client, auth_headers).json()
    resp = client.get(f"/api/conversations/{conv['id']}", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["conversation"]["id"] == conv["id"]
    assert data["messages"] == []


def test_rename_conversation(client, auth_headers):
    conv = _create(client, auth_headers).json()
    resp = client.patch(
        f"/api/conversations/{conv['id']}",
        json={"title": "  新标题  "},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["title"] == "新标题"


def test_rename_rejects_empty_title(client, auth_headers):
    conv = _create(client, auth_headers).json()
    resp = client.patch(
        f"/api/conversations/{conv['id']}", json={"title": "   "}, headers=auth_headers
    )
    assert resp.status_code == 422


def test_delete_conversation(client, auth_headers):
    conv = _create(client, auth_headers).json()
    resp = client.delete(f"/api/conversations/{conv['id']}", headers=auth_headers)
    assert resp.status_code == 204
    assert (
        client.get(f"/api/conversations/{conv['id']}", headers=auth_headers).status_code
        == 404
    )
    assert client.get("/api/conversations", headers=auth_headers).json() == []


def test_conversations_are_isolated_between_users(client, auth_headers):
    conv = _create(client, auth_headers).json()
    other = client.post(
        "/api/auth/register", json={"username": "other", "password": "secret123"}
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}

    assert client.get("/api/conversations", headers=other_headers).json() == []
    assert (
        client.get(
            f"/api/conversations/{conv['id']}", headers=other_headers
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/conversations/{conv['id']}",
            json={"title": "hack"},
            headers=other_headers,
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/conversations/{conv['id']}", headers=other_headers
        ).status_code
        == 404
    )


def test_missing_conversation_returns_404(client, auth_headers):
    assert (
        client.get("/api/conversations/9999", headers=auth_headers).status_code == 404
    )
