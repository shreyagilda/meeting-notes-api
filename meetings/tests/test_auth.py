import pytest


@pytest.mark.django_db
def test_health_is_public(anon):
    resp = anon.get("/api/health/")
    assert resp.status_code == 200 and resp.json() == {"status": "ok"}


@pytest.mark.django_db
def test_register_then_login(anon):
    resp = anon.post("/api/auth/register/", {"username": "new", "email": "n@e.com", "password": "Sup3r$ecret99"}, format="json")
    assert resp.status_code == 201
    assert "password" not in resp.data
    token = anon.post("/api/auth/token/", {"username": "new", "password": "Sup3r$ecret99"}, format="json")
    assert token.status_code == 200 and "access" in token.data and "refresh" in token.data


@pytest.mark.django_db
def test_register_rejects_weak_password(anon):
    resp = anon.post("/api/auth/register/", {"username": "weak", "password": "12345678"}, format="json")
    assert resp.status_code == 400


@pytest.mark.django_db
def test_login_wrong_password(user, anon):
    resp = anon.post("/api/auth/token/", {"username": "asha", "password": "nope"}, format="json")
    assert resp.status_code == 401


@pytest.mark.django_db
def test_meetings_require_auth(anon):
    assert anon.get("/api/meetings/").status_code == 401
    assert anon.post("/api/meetings/", {}, format="json").status_code == 401
