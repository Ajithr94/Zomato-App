"""Phase 7 web API tests, with a small store and a fake LLM. No network calls."""

import pytest
from fastapi.testclient import TestClient

from src.api import server
from src.api.server import Resources, app, get_resources
from src.cache import RankingCache
from src.config import Settings
from src.fallback import FALLBACK_NOTICE
from src.llm.base import LLMClient, LLMError
from src.models import LLMRanking
from src.recommender import UNCONFIRMED_NOTICE
from src.store import RestaurantStore, StoreError
from tests.test_filtering import make_store

BIG_ID = 1019731149585296585  # real IDs are larger than JavaScript numbers can hold exactly
SEARCH = {"location": "Indiranagar", "budget": "medium", "cuisines": ["Italian"]}


class FakeClient(LLMClient):
    def __init__(self, answer):
        self.answer, self.calls = answer, 0

    def rank(self, system_prompt, user_prompt):
        self.calls += 1
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


GOOD = LLMRanking(
    recommendations=[{"id": 1, "explanation": "<b>Great</b> pasta."}],
    summary="One good choice.",
)


@pytest.fixture
def api():
    """Return a function that builds a test client around the given rows and LLM answer."""

    def build(*rows, answer=GOOD):
        fake = FakeClient(answer)
        store = make_store(*(rows or ({"id": BIG_ID, "name": "Pasta Place"},)))
        app.dependency_overrides[get_resources] = lambda: Resources(
            Settings(), store, fake, RankingCache()
        )
        return TestClient(app), fake

    yield build
    app.dependency_overrides.clear()


def test_health_and_meta(api):
    client, fake = api()
    assert client.get("/api/health").json() == {"status": "ok", "restaurants": 1}
    assert client.get("/api/meta/locations").json() == {
        "city": "Bangalore",
        "locations": ["Bangalore", "Indiranagar"],
    }
    assert client.get("/api/meta/cuisines").json() == {"cuisines": ["Italian"]}
    assert client.get("/api/meta/budgets").json()["budgets"] == [
        {"value": "low", "label": "Low", "range": "up to ₹300"},
        {"value": "medium", "label": "Medium", "range": "₹301–600"},
        {"value": "high", "label": "High", "range": "₹601 or more"},
    ]
    assert fake.calls == 0


def test_search_returns_facts_from_the_data(api):
    client, fake = api()
    response = client.post("/api/recommendations", json=SEARCH | {"extra_preferences": "quiet"})
    assert response.status_code == 200
    body = response.json()
    assert body["summary"] == "One good choice."
    assert body["used_fallback"] is False
    assert body["notices"] == [{"kind": "unconfirmed", "text": UNCONFIRMED_NOTICE}]
    [first] = body["recommendations"]
    assert first == {
        "rank": 1,
        "id": str(BIG_ID),
        "name": "Pasta Place",
        "location": "Indiranagar",
        "rest_type": "Cafe",
        "cuisines": ["Italian"],
        "rating": 4.0,
        "votes": 100,
        "cost_for_two": 500,
        "explanation": "<b>Great</b> pasta.",  # plain data; the page inserts it as text
        "ai_explanation": True,
        "unmet": [],
    }
    assert fake.calls == 1


def test_llm_failure_falls_back(api):
    client, _ = api(answer=LLMError("down"))
    body = client.post("/api/recommendations", json=SEARCH).json()
    assert body["used_fallback"] is True
    assert {"kind": "fallback", "text": FALLBACK_NOTICE} in body["notices"]
    assert body["recommendations"][0]["ai_explanation"] is False


def test_relaxed_filters_are_reported(api):
    client, _ = api(
        {"cuisines": ["Cafe"]}, {"cuisines": ["Italian"], "location": "Koramangala"},
        answer=LLMError("down"),
    )
    body = client.post("/api/recommendations", json=SEARCH).json()
    assert body["relaxed_filters"] == ["cuisine"]
    assert body["notices"][0]["kind"] == "relaxed"
    assert body["recommendations"][0]["unmet"] == ["cuisine"]


def test_no_matches_makes_no_llm_call(api):
    client, fake = api({"rating": 1.0})
    body = client.post("/api/recommendations", json=SEARCH).json()
    assert body["recommendations"] == []
    assert "lower rating" in " ".join(notice["text"] for notice in body["notices"])
    assert fake.calls == 0


@pytest.mark.parametrize(
    "change",
    [
        {"budget": "cheap"},
        {"extra_preferences": "x" * 301},
        {"min_rating": 7},
        {"surprise": True},
        {"cuisines": [f"C{n}" for n in range(21)]},
    ],
)
def test_invalid_input_is_rejected(api, change):
    client, fake = api()
    assert client.post("/api/recommendations", json=SEARCH | change).status_code == 422
    assert fake.calls == 0


def test_unknown_area_is_a_clear_400(api):
    client, _ = api()
    response = client.post("/api/recommendations", json=SEARCH | {"location": "Delhi"})
    assert response.status_code == 400
    assert "Delhi" in response.json()["detail"]


def test_missing_data_gives_503_without_details(monkeypatch):
    def fail(cls):
        raise StoreError(r"Restaurant data not found at C:\secret\path.")

    server.load_resources.cache_clear()
    monkeypatch.setattr(RestaurantStore, "load", classmethod(fail))
    client = TestClient(app)
    for response in (client.get("/api/health"), client.post("/api/recommendations", json=SEARCH)):
        assert response.status_code == 503
        assert "secret" not in response.text
    server.load_resources.cache_clear()


def test_entrypoint_exposes_the_app():
    import main

    assert main.app is app
