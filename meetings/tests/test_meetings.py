import pytest


@pytest.mark.django_db
def test_create_and_retrieve(client, meeting):
    resp = client.get(f"/api/meetings/{meeting['id']}/")
    assert resp.status_code == 200
    assert resp.data["title"] == "Sprint planning"
    assert resp.data["status"] == "scheduled"
    assert resp.data["has_transcript"] is False and resp.data["action_item_count"] == 0


@pytest.mark.django_db
def test_update_and_delete(client, meeting):
    url = f"/api/meetings/{meeting['id']}/"
    assert client.patch(url, {"status": "completed"}, format="json").data["status"] == "completed"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


@pytest.mark.django_db
def test_validation_errors(client):
    resp = client.post("/api/meetings/", {"title": "x", "scheduled_at": "bad-date", "status": "nope"}, format="json")
    assert resp.status_code == 400
    assert {"scheduled_at", "status"} <= set(resp.data)
    resp = client.post("/api/meetings/", {"title": "x", "scheduled_at": "2026-12-20T10:00:00Z", "participants": "Asha"}, format="json")
    assert resp.status_code == 400 and "participants" in resp.data


@pytest.mark.django_db
def test_users_only_see_their_own_meetings(client, other_client, meeting):
    assert other_client.get("/api/meetings/").data["count"] == 0
    assert other_client.get(f"/api/meetings/{meeting['id']}/").status_code == 404
    assert other_client.delete(f"/api/meetings/{meeting['id']}/").status_code == 404
    assert client.get("/api/meetings/").data["count"] == 1


@pytest.mark.django_db
def test_filter_search_order_and_pagination(client):
    for i in range(12):
        client.post(
            "/api/meetings/",
            {"title": f"Meeting {i}", "scheduled_at": f"2026-12-{i + 1:02d}T09:00:00Z",
             "status": "completed" if i % 2 else "scheduled"},
            format="json",
        )
    page1 = client.get("/api/meetings/")
    assert page1.data["count"] == 12 and len(page1.data["results"]) == 10 and page1.data["next"]
    assert client.get("/api/meetings/?status=completed").data["count"] == 6
    assert client.get("/api/meetings/?scheduled_after=2026-12-10T00:00:00Z").data["count"] == 3
    assert client.get("/api/meetings/?search=Meeting 3").data["count"] >= 1
    asc = client.get("/api/meetings/?ordering=scheduled_at").data["results"]
    assert asc[0]["title"] == "Meeting 0"


@pytest.mark.django_db
def test_create_response_includes_counts(client, meeting):
    assert meeting["action_item_count"] == 0 and meeting["has_transcript"] is False
