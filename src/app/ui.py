"""Streamlit interface, styled after bangalore_bites_design_system.md.

Run with: .venv\\Scripts\\python.exe -m streamlit run src\\app\\ui.py
"""

import logging
import re
from base64 import b64encode
from functools import cache
import string
import sys
from pathlib import Path
from typing import NamedTuple

# Streamlit puts this file's folder on the path, not the project root.
PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import streamlit as st  # noqa: E402

from src.app import views  # noqa: E402
from src.app.style import CSS  # noqa: E402
from src.cache import RankingCache  # noqa: E402
from src.config import Settings, load_settings  # noqa: E402
from src.fallback import FALLBACK_NOTICE  # noqa: E402
from src.ingestion.preprocess import CITY  # noqa: E402
from src.llm.groq_client import GroqClient  # noqa: E402
from src.models import BudgetTier, RecommendationResult, UserPreferences  # noqa: E402
from src.prompt import describe_budget  # noqa: E402
from src.recommender import UNCONFIRMED_NOTICE, recommend  # noqa: E402
from src.store import RestaurantStore, StoreError  # noqa: E402

DEFAULTS = {
    "location": CITY,
    "budget": BudgetTier.MEDIUM,
    "cuisines": [],
    "min_rating": 3.5,
    "include_unrated": False,
    "extra": "",
}

# One-click searches on the empty screen. Each is shown only if the data has its area and cuisines.
EXAMPLES = (
    ("Italian in Koramangala", {"location": "Koramangala", "cuisines": ["Italian"]}),
    ("Cafes in Indiranagar", {"location": "Indiranagar", "cuisines": ["Cafe"]}),
    ("Budget biryani in BTM", {"location": "BTM", "budget": BudgetTier.LOW, "cuisines": ["Biryani"]}),
)


APP_FOLDER = Path(__file__).resolve().parent
MOTION_FILES = (
    "vendor/gsap/gsap.min.js",
    "vendor/gsap/ScrollTrigger.min.js",
    "vendor/gsap/SplitText.min.js",
    "motion.js",
)


@cache
def motion_script() -> str:
    """GSAP and our animations, from files in this folder. No outside text goes in.

    Streamlit's HTML cleaner deletes any script containing "<" followed by a letter, which
    minified GSAP is full of. So each file travels base64-encoded (no "<" at all), and this
    small loader decodes the files and runs them in order, with `window` as `this`.
    """
    files = [
        b64encode((APP_FOLDER / name).read_bytes()).decode("ascii") for name in MOTION_FILES
    ]
    listed = ", ".join(f'"{data}"' for data in files)
    return f"""<script>
/* bb-motion loader */
(function () {{
  if (window.bbMotion) return;
  var files = [{listed}];
  files.forEach(function (data) {{
    var bytes = Uint8Array.from(atob(data), function (c) {{ return c.charCodeAt(0); }});
    var script = document.createElement("script");
    script.textContent = "(function () {{\\n" + new TextDecoder().decode(bytes) + "\\n}}).call(window);";
    document.head.appendChild(script);
  }});
}})();
</script>"""


class Resources(NamedTuple):
    """Shared by all visitors. Anything personal belongs in st.session_state."""

    settings: Settings
    store: RestaurantStore
    client: GroqClient
    cache: RankingCache


@st.cache_resource(show_spinner="Loading restaurants...")
def load_resources() -> Resources:
    logging.basicConfig(format="%(levelname)s: %(message)s")
    logging.getLogger("src").setLevel(logging.INFO)
    settings = load_settings()
    return Resources(settings, RestaurantStore.load(), GroqClient(settings), RankingCache())


def start_search() -> None:
    """Store the form's values. Runs on submit, before the page is redrawn."""
    state = st.session_state
    state.pending = UserPreferences(
        location=state.location,
        budget=state.budget,
        cuisines=state.cuisines,
        min_rating=round(state.min_rating, 1),
        extra_preferences=state.extra,
        include_unrated=state.include_unrated,
    )


def run_example(values: dict) -> None:
    """Fill the form with an example and search, as if the user had pressed the button."""
    st.session_state.update({**DEFAULTS, **values})
    start_search()


def reset_form() -> None:
    state = st.session_state
    state.update(DEFAULTS)
    state.pop("result", None)


def show_form(store: RestaurantStore, settings: Settings, searching: bool) -> None:
    for key, value in DEFAULTS.items():  # widgets take their starting values from here
        st.session_state.setdefault(key, value)
    with st.form("preferences"):
        title, reset = st.columns([4, 1], vertical_alignment="center")
        title.html(views.panel_title())
        reset.form_submit_button(
            "Reset", key="reset", disabled=searching, on_click=reset_form, width="stretch"
        )
        st.selectbox(
            "Area",
            store.get_locations(),
            format_func=lambda area: f"All of {CITY}" if area == CITY else area,
            key="location",
            help="Click and type to search.",
        )
        st.radio(
            "Budget for two",
            list(BudgetTier),
            format_func=lambda tier: budget_label(tier, settings),
            key="budget",
            horizontal=True,
        )
        st.multiselect(
            "Cuisines", store.get_cuisines(), key="cuisines", placeholder="Any cuisine"
        )
        st.slider("Minimum rating", 0.0, 5.0, step=0.1, format="%.1f", key="min_rating")
        st.checkbox("Include restaurants with no rating yet", key="include_unrated")
        st.text_area(
            "Anything else?",
            max_chars=300,
            placeholder="e.g. family-friendly, quiet, good for groups",
            key="extra",
        )
        st.caption("Sent to our AI provider, Groq. Please don't include personal details.")
        st.form_submit_button(
            "Searching…" if searching else "Get recommendations",
            key="submit",
            icon=":material/progress_activity:" if searching else None,
            type="primary",
            width="stretch",
            disabled=searching,
            on_click=start_search,
        )


def budget_label(tier: BudgetTier, settings: Settings) -> str:
    """"Medium", then the range on a second line: "₹301-600"."""
    detail = describe_budget(tier, settings)
    rupees = detail[detail.index("(") + 1 : detail.rindex(" for two")]
    return f"**{tier.value.capitalize()}**  \n{escape(rupees.replace('-', '–'))}"


def show_result(
    preferences: UserPreferences, result: RecommendationResult, settings: Settings
) -> None:
    description = describe_search(preferences, settings)
    if not result.recommendations:
        parts = [views.search_line(description), views.no_matches(result.notices)]
    else:
        parts = [views.results_header(len(result.recommendations), description)]
        relaxed = [n for n in result.notices if n not in (FALLBACK_NOTICE, UNCONFIRMED_NOTICE)]
        if relaxed:
            parts.append(views.banner(" ".join(relaxed)))
        if UNCONFIRMED_NOTICE in result.notices:
            parts.append(views.banner(UNCONFIRMED_NOTICE))
        if result.used_fallback:
            parts.append(views.banner(FALLBACK_NOTICE, "warning"))
        if result.summary:
            parts.append(views.summary_card(result.summary))
        parts.extend(views.restaurant_card(item) for item in result.recommendations)
    st.html(views.stack(parts))


def show_empty(store: RestaurantStore) -> None:
    locations, cuisines = set(store.get_locations()), set(store.get_cuisines())
    examples = [
        (label, values)
        for label, values in EXAMPLES
        if values["location"] in locations and set(values["cuisines"]) <= cuisines
    ]
    with st.container(key="bb-empty", gap="small"):
        st.html(views.empty_intro(CITY))
        if examples:
            st.html(views.examples_label())
            with st.container(key="bb-examples", horizontal=True, gap="small"):
                for number, (label, values) in enumerate(examples):
                    st.button(label, key=f"example_{number}", on_click=run_example, args=(values,))


def scroll_to_results() -> None:
    """On phones, bring the results into view. The script is fixed text, never user input."""
    st.html(views.SCROLL_TO_RESULTS, unsafe_allow_javascript=True)


def describe_search(preferences: UserPreferences, settings: Settings) -> str:
    parts = [
        f"All of {CITY}" if preferences.location == CITY else preferences.location,
        preferences.budget.value.capitalize(),
        ", ".join(preferences.cuisines) or "Any cuisine",
        f"{preferences.min_rating:.1f}+ stars"
        + (" or unrated" if preferences.include_unrated else ""),
    ]
    if preferences.extra_preferences:
        parts.append(f'"{" ".join(preferences.extra_preferences.split())}"')
    return " · ".join(parts)


def escape(text: str) -> str:
    """Make Markdown show the text exactly as written."""
    return re.sub(f"([{re.escape(string.punctuation)}])", r"\\\1", text)


def main() -> None:
    st.set_page_config(page_title="Bangalore Bites", page_icon="🍽️", layout="wide")
    st.html(CSS)
    st.html(motion_script(), unsafe_allow_javascript=True)  # installs once per page
    st.html(views.top_bar(CITY))
    try:
        resources = load_resources()
    except StoreError as error:
        st.error(escape(str(error)))
        st.stop()

    state = st.session_state
    pending = state.get("pending")
    form_column, result_column = st.columns([2, 3], gap="large")
    with form_column:
        show_form(resources.store, resources.settings, searching=pending is not None)
    with result_column:
        slot = st.empty()  # one slot, so the loading cards replace the previous results
        if pending is not None:
            del state.pending  # first, so a failed search cannot repeat itself
            with slot.container():
                st.html(views.loading(describe_search(pending, resources.settings)))
                scroll_to_results()
            result = recommend(
                resources.store, resources.client, pending, resources.settings, resources.cache
            )
            state.result = (pending, result)
            state.scroll = True
            st.rerun()  # redraw with the button enabled
        elif "result" in state:
            with slot.container():
                show_result(*state.result, resources.settings)
                if state.pop("scroll", False):
                    scroll_to_results()
        else:
            with slot.container():
                show_empty(resources.store)


main()
