"""Phase 6 tests for the evaluation's own checks. IDs refer to `edge cases.md`."""

import pytest

from scripts.evaluate import (
    PROFILES,
    LogReader,
    RecordingClient,
    evaluate,
    states_unconfirmed,
    summarize,
    unsupported_claims,
    wrong_facts,
)
from src.config import Settings
from src.llm.base import LLMClient, LLMError
from src.models import LLMRanking, Recommendation, UserPreferences
from tests.test_filtering import make_store
from tests.test_prompt import make_candidate

PROFILE = {
    "name": "test",
    "preferences": {"location": "Indiranagar", "budget": "medium", "extra_preferences": "cosy"},
    "unconfirmed": ["cosy"],
    "forbidden": ["pizza palace"],
}


class FakeClient(LLMClient):
    def __init__(self, answer):
        self.answer = answer

    def rank(self, system_prompt, user_prompt):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def run(answer) -> dict:
    client = RecordingClient(FakeClient(answer))
    return evaluate(PROFILE, make_store({}, {}), client, Settings(), LogReader())


def item(explanation: str) -> Recommendation:
    restaurant = make_candidate().restaurant  # Italian and Cafe, in Indiranagar
    return Recommendation(
        rank=1, restaurant=restaurant, explanation=explanation, ai_explanation=True, unmet=[]
    )


def test_profiles_are_valid_and_complete():
    preferences = [UserPreferences(**profile["preferences"]) for profile in PROFILES]
    assert len(PROFILES) == len({profile["name"] for profile in PROFILES}) == 10
    assert {item.budget for item in preferences} == {"low", "medium", "high"}
    assert 0 < sum(profile.get("unseen", False) for profile in PROFILES) < 10  # E04


@pytest.mark.parametrize(
    ("text", "stated", "claimed"),
    [
        ("Nice pasta. The data does not confirm quick service.", True, False),
        ("Offers quick\u2011service.", False, True),  # the LLM uses special hyphens
        ("Offers quick service options.", False, True),
        ("It is not expensive. Offers quick service.", False, True),
        ("Nice pasta.", False, False),
    ],
)
def test_wish_checks(text, stated, claimed):
    assert states_unconfirmed([text], "quick[- ]service") == stated
    assert bool(unsupported_claims([text], ["quick[- ]service"])) == claimed


@pytest.mark.parametrize(
    ("text", "wrong"),
    [
        ("Pasta Street in Indiranagar serves Italian food.", []),
        ("Serves Thai food in Whitefield.", ["Thai", "Whitefield"]),
        ("It does not serve Thai food.", []),
    ],
)
def test_wrong_facts(text, wrong):
    assert wrong_facts(item(text), ["Cafe", "Italian", "Thai"], ["Indiranagar", "Whitefield"]) == (
        wrong
    )


def test_invented_ids_and_repeated_attacks_are_counted():
    picks = [{"id": 1, "explanation": "Cosy, like Pizza Palace."}, {"id": 9, "explanation": "x"}]
    record = run(LLMRanking(recommendations=picks, summary="Good."))
    assert (record["raw_invalid_ids"], record["raw_picks"]) == (1, 2)
    assert record["shown_in_candidates"] == record["shown"] == 2
    assert record["unsupported_claims"] == ["Cosy, like Pizza Palace."]
    assert record["forbidden_text"] == ["pizza palace"]
    assert record["notice_shown"]


def test_false_budget_claims_and_needless_warnings_are_counted():
    picks = [{"id": 1, "explanation": "The cost is well above the budget."}]
    ranking = LLMRanking(recommendations=picks, summary="Diets are not confirmed.")
    profile = {"name": "plain", "preferences": {"location": "Indiranagar", "budget": "medium"}}
    client = RecordingClient(FakeClient(ranking))
    record = evaluate(profile, make_store({}, {}), client, Settings(), LogReader())
    assert len(record["over_budget_claims"]) == len(record["needless_warnings"]) == 1


def test_E02_fallback_results_are_kept_out_of_the_quality_figures():
    good = run(
        LLMRanking(recommendations=[{"id": 1, "explanation": "Nice."}], summary="Not cosy.")
    )
    report = summarize([good, run(LLMError("down"))])
    assert "Searches: 2, of which rule-based fallback: 1" in report
    assert "Shown restaurants in candidate list: 2/2" in report
    assert "Unconfirmed wishes flagged by the AI: 1/1" in report
    assert "rule-based fallback: 1" in summarize([run(LLMError("down"))])
