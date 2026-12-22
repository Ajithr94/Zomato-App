"""Phase 5 interface tests, with a small store and a fake LLM. IDs refer to `edge cases.md`."""

import re
from base64 import b64decode

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from src.app import views
from src.config import PROJECT_ROOT
from src.fallback import FALLBACK_NOTICE
from src.llm.base import LLMError
from src.llm.groq_client import GroqClient
from src.models import LLMRanking
from src.recommender import UNCONFIRMED_NOTICE
from src.store import RestaurantStore, StoreError
from tests.test_filtering import make_store

ROWS = (
    {"name": "#refuel", "rating": 4.5, "votes": 1204, "cost_for_two": 600},
    {"name": "Maia - Eat | Bake | Mom", "rating": 4.0, "location": "Koramangala 5th Block"},
)
ANSWER = LLMRanking(
    recommendations=[
        {"id": 1, "explanation": "<b>Bold</b> *pasta* :red[here]."},
        {"id": 2, "explanation": "Nice cakes."},
    ],
    summary="Two <i>good</i> choices.",
)


@pytest.fixture
def start(monkeypatch):
    """Open the app with the given restaurants and LLM answer. Returns (app, LLM calls)."""

    def open_app(*rows, answer=ANSWER):
        calls = []

        def rank(self, system_prompt, user_prompt):
            calls.append(user_prompt)
            if isinstance(answer, Exception):
                raise answer
            return answer

        store = make_store(*(rows or ROWS))
        monkeypatch.setattr(RestaurantStore, "load", classmethod(lambda cls: store))
        monkeypatch.setattr(GroqClient, "rank", rank)
        app = new_session()
        assert not app.exception
        return app, calls

    st.cache_resource.clear()
    yield open_app
    st.cache_resource.clear()


def new_session() -> AppTest:
    return AppTest.from_file(str(PROJECT_ROOT / "src" / "app" / "ui.py"), default_timeout=20).run()


def submit(app: AppTest) -> AppTest:
    app.button(key="submit").click().run()
    assert not app.exception
    return app


def page(app: AppTest) -> str:
    """All custom HTML on the page (top bar, results, notices), without the animation library."""
    bodies = [element.proto.body for element in app.get("html")]
    return "\n".join(body for body in bodies if "bb-motion" not in body)


def visible_text(app: AppTest) -> str:
    return re.sub(r"<[^>]+>", "", page(app))


def headings(app: AppTest) -> list[str]:
    return re.findall(r"<h3>(.*?)</h3>", page(app))


def test_form_is_filled_from_the_data(start):
    app, calls = start()
    assert app.selectbox(key="location").options == [
        "All of Bangalore",
        "Indiranagar",
        "Koramangala",
        "Koramangala 5th Block",
    ]
    assert app.multiselect(key="cuisines").options == ["Italian"]
    assert app.radio(key="budget").options == [
        "**Low**  \nup to ₹300",
        "**Medium**  \n₹301–600",
        "**High**  \n₹601 or more",
    ]
    assert app.radio(key="budget").value == "medium"
    assert app.slider(key="min_rating").value == 3.5
    assert "Bangalore only" in page(app)
    assert "Pick your preferences" in page(app)
    assert calls == []


def test_results_show_all_required_fields(start):
    app, _ = start()
    shown = page(submit(app))
    assert headings(app) == ["#refuel", "Maia - Eat | Bake | Mom"]
    assert '<span class="bb-chip">Italian</span>' in shown
    assert "4.5 out of 5 (1,204 votes)" in visible_text(app)
    assert '₹</span>600 estimated for two' in shown
    assert "Nice cakes." in shown
    assert "Koramangala 5th Block · Cafe" in shown  # U13
    assert "Why it fits (AI)" in shown
    assert "Your top 2 picks" in shown
    assert shown.count("Top pick</span>") == 1  # only the first card
    assert not app.button(key="submit").disabled


def test_U08_llm_text_is_never_markup(start):
    app, _ = start()
    shown = page(submit(app))
    assert "&lt;b&gt;Bold&lt;/b&gt; *pasta* :red[here]." in shown
    assert "Two &lt;i&gt;good&lt;/i&gt; choices." in shown
    assert "<b>" not in shown and "<i>" not in shown
    assert not any("pasta" in item.value for item in app.markdown)


def test_U02_U03_changing_the_form_keeps_the_old_labelled_results(start):
    app, calls = start()
    submit(app)
    app.radio(key="budget").set_value("high").run()
    assert len(calls) == 1
    assert "Search: All of Bangalore · Medium · Any cuisine · 3.5+ stars" in page(app)


def test_form_values_reach_the_search(start):
    app, calls = start()
    app.selectbox(key="location").set_value("Koramangala")
    app.multiselect(key="cuisines").set_value(["Italian"])
    app.slider(key="min_rating").set_value(3.9)
    app.text_area(key="extra").set_value("quiet")
    submit(app)
    assert "Location: Koramangala\n" in calls[0]
    assert "Cuisine: Italian" in calls[0]
    assert "Minimum rating: 3.9" in calls[0]
    assert "<user_notes>\nquiet\n" in calls[0]
    assert "Search: Koramangala · Medium · Italian · 3.9+ stars · &quot;quiet&quot;" in page(app)
    assert views.text(UNCONFIRMED_NOTICE) in page(app)


def test_reset_restores_the_defaults_and_clears_results(start):
    app, _ = start()
    app.selectbox(key="location").set_value("Koramangala")
    app.slider(key="min_rating").set_value(4.2)
    submit(app)
    app.button(key="reset").click().run()
    assert not app.exception
    assert app.selectbox(key="location").value == "Bangalore"
    assert app.slider(key="min_rating").value == 3.5
    assert app.radio(key="budget").value == "medium"
    assert headings(app) == []
    assert "Pick your preferences" in page(app)


def test_example_search_fills_the_form_and_searches(start):
    app, calls = start()
    assert [button.label for button in app.button if button.key.startswith("example_")] == [
        "Italian in Koramangala"  # the others need areas and cuisines this small store lacks
    ]
    app.button(key="example_0").click().run()
    assert not app.exception
    assert app.selectbox(key="location").value == "Koramangala"
    assert app.multiselect(key="cuisines").value == ["Italian"]
    assert "Location: Koramangala\n" in calls[0]
    assert "Your top" in page(app)


def test_phone_scroll_script_runs_once_after_a_search(start):
    app, _ = start()
    assert "scrollIntoView" not in page(app)
    assert "scrollIntoView" in page(submit(app))
    app.radio(key="budget").set_value("high").run()
    assert "scrollIntoView" not in page(app)


def test_repeated_search_is_cached_across_sessions(start):
    app, calls = start()
    submit(app)
    submit(new_session())
    assert len(calls) == 1


def test_U05_sessions_do_not_share_results(start):
    app, _ = start()
    submit(app)
    assert headings(new_session()) == []


def test_U06_relaxed_and_fallback_notices_are_both_shown(start):
    app, _ = start({"cuisines": ["Thai"]}, {"cuisines": ["Cafe"]}, answer=LLMError("down"))
    app.multiselect(key="cuisines").set_value(["Thai"])
    shown = page(submit(app))
    assert "near matches" in shown
    assert views.text(FALLBACK_NOTICE) in shown
    assert "bb-banner-warning" in shown
    assert "Near match: different cuisine" in shown
    assert "From the restaurant data" in shown


def test_U07_no_matches_suggests_a_change(start):
    app, calls = start({"rating": 1.0})
    shown = page(submit(app))
    assert "No matches" in shown
    assert "lower rating" in shown
    assert headings(app) == []
    assert calls == []


def test_U10_X07_missing_values(start):
    app, _ = start({"rating": None, "votes": 0, "rest_type": None}, answer=LLMError("down"))
    app.checkbox(key="include_unrated").check()
    shown = page(submit(app))
    assert "Not yet rated" in shown
    assert "<span>Indiranagar</span>" in shown
    assert "None" not in shown and "nan" not in shown


def test_animations_load_once_and_hold_no_outside_text(start):
    app, _ = start()
    scripts = [e.proto.body for e in app.get("html") if "bb-motion" in e.proto.body]
    assert len(scripts) == 1
    assert not re.search(r"<[/\w!]", scripts[0].removeprefix("<script>").removesuffix("</script>"))
    files = [b64decode(data).decode("utf-8") for data in re.findall(r'"([A-Za-z0-9+/=]{200,})"', scripts[0])]
    assert [f.split("\n")[1] for f in files[:3]] == [
        " * GSAP 3.15.1", " * ScrollTrigger 3.15.1", " * SplitText 3.15.1"
    ]
    assert "bb-motion" in files[3]
    assert not any("Indiranagar" in f for f in files)  # nothing from the data
    submit(app)
    assert len([e for e in app.get("html") if "bb-motion" in e.proto.body]) == 1


def test_missing_cost_is_explained():
    assert views.describe_cost(None) == "Cost not available"


def test_R15_missing_data_is_explained(start, monkeypatch):
    def fail(cls):
        raise StoreError("Run scripts/build_dataset.py to build it.")

    monkeypatch.setattr(RestaurantStore, "load", classmethod(fail))
    app = new_session()
    assert not app.exception
    assert "build\\_dataset" in app.error[0].value
    assert not app.button
