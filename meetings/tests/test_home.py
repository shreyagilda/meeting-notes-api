import pytest


@pytest.mark.django_db
def test_home_page_serves_ui(anon):
    resp = anon.get("/")
    assert resp.status_code == 200
    body = resp.content.decode()
    assert "Try the live demo" in body and "/api" in body
