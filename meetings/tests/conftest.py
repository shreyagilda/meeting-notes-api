import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture
def user(db):
    return User.objects.create_user("asha", "asha@example.com", "StrongPass#2026")


@pytest.fixture
def other_user(db):
    return User.objects.create_user("ravi", "ravi@example.com", "StrongPass#2026")


def _auth_client(username):
    client = APIClient()
    resp = client.post("/api/auth/token/", {"username": username, "password": "StrongPass#2026"}, format="json")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
    return client


@pytest.fixture
def client(user):
    return _auth_client("asha")


@pytest.fixture
def other_client(other_user):
    return _auth_client("ravi")


@pytest.fixture
def anon():
    return APIClient()


@pytest.fixture
def meeting(client):
    resp = client.post(
        "/api/meetings/",
        {"title": "Sprint planning", "scheduled_at": "2026-12-20T10:00:00Z", "participants": ["Asha", "Ravi"]},
        format="json",
    )
    assert resp.status_code == 201
    return resp.data
