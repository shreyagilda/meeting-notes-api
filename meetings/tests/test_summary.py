import pytest
from django.test import override_settings

from meetings import services

TRANSCRIPT = """Asha: Welcome everyone. Today we review the sprint goals.
We agreed to ship the login feature by Friday. QA found two bugs in checkout.
Ravi will fix the checkout bugs by Thursday.
Action: Update the release notes
Priya should schedule the demo with the client."""


@pytest.mark.django_db
def test_transcript_upsert_and_get(client, meeting):
    url = f"/api/meetings/{meeting['id']}/transcript/"
    assert client.get(url).status_code == 404
    assert client.put(url, {"content": TRANSCRIPT}, format="json").status_code == 201
    assert client.put(url, {"content": TRANSCRIPT + " More."}, format="json").status_code == 200
    assert client.get(url).data["content"].endswith("More.")
    assert client.put(url, {"content": ""}, format="json").status_code == 400
    assert client.get(f"/api/meetings/{meeting['id']}/").data["has_transcript"] is True


@pytest.mark.django_db
def test_summarize_requires_transcript(client, meeting):
    assert client.post(f"/api/meetings/{meeting['id']}/summarize/").status_code == 400


@pytest.mark.django_db
def test_summarize_creates_summary_and_action_items(client, meeting):
    client.put(f"/api/meetings/{meeting['id']}/transcript/", {"content": TRANSCRIPT}, format="json")
    resp = client.post(f"/api/meetings/{meeting['id']}/summarize/")
    assert resp.status_code == 200
    assert "Welcome everyone" in resp.data["summary"]
    descriptions = " | ".join(i["description"] for i in resp.data["action_items"])
    assert "Ravi" in descriptions and "release notes" in descriptions and "Priya" in descriptions
    detail = client.get(f"/api/meetings/{meeting['id']}/").data
    assert detail["summary"] and detail["action_item_count"] == len(resp.data["action_items"])


@pytest.mark.django_db
def test_summarize_keeps_completed_items_and_regenerates_open_ones(client, meeting):
    client.put(f"/api/meetings/{meeting['id']}/transcript/", {"content": TRANSCRIPT}, format="json")
    first = client.post(f"/api/meetings/{meeting['id']}/summarize/").data["action_items"]
    client.patch(f"/api/action-items/{first[0]['id']}/", {"done": True}, format="json")
    client.post(f"/api/meetings/{meeting['id']}/summarize/")
    items = client.get(f"/api/action-items/?meeting={meeting['id']}").data["results"]
    assert sum(1 for i in items if i["done"]) == 1
    assert len(items) == len(first) + 1  # one completed kept + regenerated open ones


@pytest.mark.django_db
def test_action_items_are_scoped_to_owner(client, other_client, meeting):
    client.put(f"/api/meetings/{meeting['id']}/transcript/", {"content": TRANSCRIPT}, format="json")
    item = client.post(f"/api/meetings/{meeting['id']}/summarize/").data["action_items"][0]
    assert other_client.get("/api/action-items/").data["count"] == 0
    assert other_client.patch(f"/api/action-items/{item['id']}/", {"done": True}, format="json").status_code == 404
    resp = other_client.post("/api/action-items/", {"meeting": meeting["id"], "description": "sneaky"}, format="json")
    assert resp.status_code == 400


def test_heuristic_summarizer_unit():
    result = services.heuristic_summarize(TRANSCRIPT)
    assert len(result.action_items) == 3
    assert services.heuristic_summarize("").summary == "No content to summarize."


@override_settings(SUMMARIZER_BACKEND="llm", ANTHROPIC_API_KEY="test-key")
def test_llm_path_parses_json_and_falls_back(monkeypatch):
    monkeypatch.setattr(
        services, "_call_llm",
        lambda text: '```json\n{"summary": "Short recap.", "action_items": [{"description": "Ship it", "assignee": "Ravi"}]}\n```',
    )
    result = services.summarize("anything")
    assert result.summary == "Short recap." and result.action_items[0]["assignee"] == "Ravi"

    def boom(text):
        raise RuntimeError("API down")

    monkeypatch.setattr(services, "_call_llm", boom)
    fallback = services.summarize("Ravi will deploy the fix.")
    assert fallback.action_items and "deploy" in fallback.action_items[0]["description"]


def test_heuristic_handles_single_paragraph_and_pronouns():
    result = services.heuristic_summarize(
        "We reviewed the roadmap. Ravi will fix the bugs by Friday. We will ship the beta next week. Action: send the notes"
    )
    by_desc = {i["description"]: i["assignee"] for i in result.action_items}
    assert by_desc["Ravi will fix the bugs by Friday"] == "Ravi"
    assert by_desc["We will ship the beta next week"] == ""
    assert by_desc["send the notes"] == ""
    assert result.summary == "We reviewed the roadmap."
