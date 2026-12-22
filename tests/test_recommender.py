"""Phase 3 and 4 pipeline and Groq client tests. No network. IDs refer to `edge cases.md`."""

import json
import logging
import threading

import httpx
import pytest
from groq import Groq

from src.cache import RankingCache
from src.config import API_KEY_VAR, Settings
from src.fallback import FALLBACK_NOTICE
from src.llm.base import LLMClient, LLMError
from src.llm.groq_client import GroqClient
from src.models import LLMRanking, UserPreferences
from src.recommender import UNCONFIRMED_NOTICE, recommend
from src.store import UnknownValueError
from tests.test_filtering import make_store

ANSWER = {"recommendations": [{"id": 2, "explanation": "Nice pasta."}], "summary": "Good."}


class FakeClient(LLMClient):
    """Gives each answer in turn, then repeats the last one. Errors are raised."""

    def __init__(self, *answers):
        self.answers = list(answers) or [ANSWER]
        self.calls = []

    def rank(self, system_prompt, user_prompt):
        self.calls.append((system_prompt, user_prompt))
        answer = self.answers[min(len(self.calls), len(self.answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return LLMRanking(**answer)


def run(store, client, cache=None, settings=Settings(), **changes):
    defaults = {"location": "Indiranagar", "budget": "medium", "top_k": 2}
    return recommend(store, client, UserPreferences(**defaults | changes), settings, cache)


def test_full_flow_uses_store_facts():
    store = make_store({"rating": 4.5}, {"rating": 4.0})
    result = run(store, FakeClient())
    assert [item.restaurant.name for item in result.recommendations] == ["R2", "R1"]
    assert result.recommendations[0].restaurant == store.get_by_ids([2])[0]
    assert result.summary == "Good."
    assert result.relaxed_filters == []
    assert not result.used_fallback


def test_relaxed_filters_and_notices_are_passed_on():
    result = run(make_store({}, {"cuisines": ["Thai"]}), FakeClient(), cuisines=["Italian"])
    assert result.relaxed_filters == ["cuisine"]
    assert result.notices
    assert [item.unmet for item in result.recommendations] == [[], ["cuisine"]]


def test_no_matches_does_not_call_the_llm():
    client = FakeClient()
    result = run(make_store({"rating": 1.0}), client)
    assert result.recommendations == []
    assert result.notices
    assert not result.used_fallback
    assert client.calls == []


def test_F01_unknown_location_does_not_call_the_llm():
    client = FakeClient()
    with pytest.raises(UnknownValueError):
        run(make_store({}), client, location="Delhi")
    assert client.calls == []


def groq_client(respond, settings=Settings(), max_retries=0) -> GroqClient:
    """A GroqClient using the real SDK, with `respond` in place of the network."""
    sdk = Groq(
        api_key="secret-key",
        max_retries=max_retries,
        http_client=httpx.Client(transport=httpx.MockTransport(respond)),
    )
    return GroqClient(settings, sdk)


def reply(content, finish_reason="stop") -> httpx.Response:
    message = {"role": "assistant", "content": content}
    return httpx.Response(
        200,
        json={
            "id": "x",
            "object": "chat.completion",
            "created": 0,
            "model": "m",
            "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
        },
    )


def test_groq_request_and_answer():
    sent = {}

    def respond(request):
        sent.update(json.loads(request.content))
        return reply(json.dumps(ANSWER))

    assert groq_client(respond).rank("rules", "data") == LLMRanking(**ANSWER)
    assert [message["content"] for message in sent["messages"]] == ["rules", "data"]
    assert sent["model"] == "openai/gpt-oss-120b"
    assert (sent["temperature"], sent["reasoning_effort"]) == (0.2, "low")
    schema = sent["response_format"]["json_schema"]
    assert schema["strict"] is True
    assert schema["schema"]["additionalProperties"] is False


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (reply('{"recommendations": [', "length"), "cut off"),
        (reply(None), "empty"),
        (reply('{"user text": 1}'), "expected format"),
        (
            httpx.Response(401, json={"error": {"message": "secret", "code": "invalid_api_key"}}),
            "status 401, invalid_api_key",
        ),
        (httpx.Response(429, json={"error": {"message": "secret"}}), "RateLimitError, status 429"),
        (httpx.Response(500, text="secret"), "status 500"),
        (httpx.Response(413, json={"error": {"code": "rate_limit_exceeded"}}), "status 413"),
        (httpx.Response(200, text="<html>secret</html>"), "not a chat completion"),
        (httpx.Response(200, text="{", headers={"content-type": "application/json"}), "failed"),
    ],
)
def test_groq_failures_become_llm_errors(response, message):
    with pytest.raises(LLMError, match=message) as caught:
        groq_client(lambda request: response).rank("rules", "data")
    assert "secret" not in str(caught.value)
    assert "user text" not in str(caught.value)


def test_groq_timeout_becomes_llm_error():
    def respond(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(LLMError, match="APITimeoutError"):
        groq_client(respond).rank("rules", "data")


def test_S02_missing_key_is_explained(monkeypatch):
    monkeypatch.delenv(API_KEY_VAR, raising=False)
    client = GroqClient(Settings())  # the app still starts
    with pytest.raises(LLMError, match="No Groq API key"):
        client.rank("rules", "data")
    assert run(make_store({}), client).used_fallback


# Phase 4: fallback


def assert_fallback(result):
    assert result.used_fallback
    assert [item.restaurant.name for item in result.recommendations] == ["R2", "R1"]
    assert not any(item.ai_explanation for item in result.recommendations)
    assert result.recommendations[0].explanation.startswith("Rated 4.5 from 100 votes")
    assert result.summary is None
    assert result.notices[-1] == FALLBACK_NOTICE


SCORED = ({"rating": 4.0}, {"rating": 4.5}, {"rating": 3.6})


@pytest.mark.parametrize(
    "response",
    [
        pytest.param(httpx.Response(500), id="server-error"),
        pytest.param(httpx.Response(429), id="R02-rate-limit"),
        pytest.param(httpx.Response(413), id="too-large"),
        pytest.param(httpx.Response(401), id="R03-invalid-key"),
        pytest.param(httpx.Response(400), id="bad-request"),
        pytest.param(httpx.Response(404), id="R04-unknown-model"),
        pytest.param(reply(None), id="R05-refused-or-empty"),
        pytest.param(reply(json.dumps(ANSWER), "length"), id="R06-cut-off"),
        pytest.param(reply("not json"), id="R07-malformed"),
        pytest.param(
            reply('{"recommendations": [{"id": 99, "explanation": "x"}], "summary": ""}'),
            id="no-valid-ids",
        ),
    ],
)
def test_every_bad_response_gives_rule_based_results(response):
    assert_fallback(run(make_store(*SCORED), groq_client(lambda request: response)))


@pytest.mark.parametrize("error", [httpx.ReadTimeout, httpx.ConnectError])
def test_network_errors_give_rule_based_results(error):
    def respond(request):
        raise error("failed", request=request)

    assert_fallback(run(make_store(*SCORED), groq_client(respond)))


@pytest.mark.parametrize(("status", "attempts"), [(500, 2), (429, 2), (401, 1), (400, 1)])
def test_only_temporary_errors_are_retried(status, attempts):
    calls = []

    def respond(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(status, headers={"retry-after-ms": "1"})
        return reply(json.dumps(ANSWER))

    result = run(make_store(*SCORED), groq_client(respond, max_retries=2))
    assert len(calls) == attempts
    assert result.used_fallback == (attempts == 1)


def test_R01_total_waiting_time_is_limited():
    release = threading.Event()

    def respond(request):
        release.wait(10)
        return reply(json.dumps(ANSWER))

    client = groq_client(respond, Settings(llm_total_timeout_seconds=0.1))
    try:
        with pytest.raises(LLMError, match="TimeoutError"):
            client.rank("rules", "data")
        assert_fallback(run(make_store(*SCORED), client))
    finally:
        release.set()


def test_R08_fallback_copes_with_missing_values():
    row = {"rating": None, "votes": 0, "rest_type": None, "online_order": None, "book_table": None}
    result = run(make_store(row), FakeClient(LLMError("down")), include_unrated=True)
    assert result.used_fallback
    assert result.recommendations[0].explanation.startswith("Not yet rated; serves Italian")


def test_X04_relaxed_filters_and_fallback_give_both_notices():
    store = make_store({}, {"cuisines": ["Thai"]})
    result = run(store, FakeClient(LLMError("down")), cuisines=["Italian"])
    assert result.relaxed_filters == ["cuisine"]
    assert [item.unmet for item in result.recommendations] == [[], ["cuisine"]]
    assert len(result.notices) == 3
    assert result.notices[-1] == FALLBACK_NOTICE


@pytest.mark.parametrize("answer", [ANSWER, ANSWER | {"summary": ""}, LLMError("down")])
def test_L17_unconfirmed_wishes_are_flagged_whatever_the_llm_says(answer):
    store = make_store({}, {})
    flagged = run(store, FakeClient(answer), extra_preferences="peanut allergy")
    assert UNCONFIRMED_NOTICE in flagged.notices
    assert UNCONFIRMED_NOTICE not in run(store, FakeClient(answer)).notices


# Phase 4: logging


def test_R14_logs_explain_the_fallback_without_private_text(caplog):
    caplog.set_level(logging.INFO, logger="src")
    body = {"error": {"message": "bad secret-key", "code": "invalid_api_key"}}
    client = groq_client(lambda request: httpx.Response(401, json=body))
    run(make_store({}), client, extra_preferences="my private wish")
    assert "Found 1 candidates, 1 exact" in caplog.text
    assert "status 401, invalid_api_key" in caplog.text
    assert "openai/gpt-oss-120b" in caplog.text  # R04
    assert "secret-key" not in caplog.text
    assert "private wish" not in caplog.text


# Phase 4: cache


def test_repeated_search_uses_the_cache():
    client, cache = FakeClient(), RankingCache()
    store = make_store({}, {})
    assert run(store, client, cache) == run(store, client, cache)
    assert len(client.calls) == 1


def test_R09_cuisine_order_and_capitals_share_an_entry():
    client, cache = FakeClient(), RankingCache()
    store = make_store({"cuisines": ["Italian", "Thai"]}, {"cuisines": ["Thai"]})
    run(store, client, cache, cuisines=["Italian", "Thai"])
    run(store, client, cache, cuisines=["thai", "ITALIAN"], location="indiranagar")
    assert len(client.calls) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"extra_preferences": "quiet"},
        {"min_rating": 3.0},
        {"top_k": 1},
        {"settings": Settings(llm_model="other")},
    ],
)
def test_R10_R11_different_searches_do_not_share_an_entry(change):
    client, cache = FakeClient(), RankingCache()
    store = make_store({}, {})
    run(store, client, cache)
    run(store, client, cache, **change)
    assert len(client.calls) == 2


def test_R11_changed_data_is_not_served_from_the_cache():
    client, cache = FakeClient(), RankingCache()
    run(make_store({}, {}), client, cache)
    run(make_store({}, {"votes": 101}), client, cache)
    assert len(client.calls) == 2


@pytest.mark.parametrize(
    "failure", [LLMError("down"), {"recommendations": [], "summary": "Nothing."}]
)
def test_R12_fallback_results_are_not_cached(failure):
    client, cache = FakeClient(failure, ANSWER), RankingCache()
    store = make_store({}, {})
    assert run(store, client, cache).used_fallback
    assert not run(store, client, cache).used_fallback
    assert len(client.calls) == 2


def test_R13_cache_has_a_size_limit_and_expiry():
    now = [0.0]
    cache = RankingCache(max_entries=2, max_age_seconds=10, clock=lambda: now[0])
    ranking = LLMRanking(**ANSWER)
    cache.put("a", ranking)
    cache.put("b", ranking)
    cache.get("a")  # now "b" is the least recently used
    cache.put("c", ranking)
    assert [cache.get(key) is not None for key in "abc"] == [True, False, True]
    now[0] = 10.0
    assert cache.get("a") is None
