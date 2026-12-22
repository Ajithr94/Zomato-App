"""HTML for the top bar and the results area.

Every piece of text from the data, the user or the LLM goes through `text()`, which escapes it,
so none of it can add markup, links or scripts.
"""

from html import escape

from src.app.style import ICONS
from src.models import Recommendation

PANEL_ID = "find-a-place"

# Fixed code with no outside text in it. On phones the results sit below the long form, so
# after a search this scrolls down to them.
SCROLL_TO_RESULTS = """
<script>
(() => {
  if (window.innerWidth > 640) return;
  const target = document.querySelector(".bb-anchor");
  if (!target) return;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  target.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "start" });
})();
</script>
"""


def icon(name: str, extra_class: str = "") -> str:
    """Streamlit removes inline SVG, so each icon is a CSS mask (see style.py)."""
    if name not in ICONS:
        raise KeyError(name)
    return f'<span class="bb-icon bb-i-{name} {extra_class}" aria-hidden="true"></span>'


def text(value: object) -> str:
    return escape(str(value), quote=True)


def top_bar(city: str) -> str:
    return (
        '<div class="bb-topbar"><div class="bb-topbar-inner">'
        f'<div class="bb-brand">{icon("restaurant", "bb-accent")}Bangalore Bites</div>'
        f'<span class="bb-pill">{icon("location", "bb-accent")}{text(city)} only</span>'
        "</div></div>"
    )


def panel_title() -> str:
    return f'<h1 class="bb-panel-title" id="{PANEL_ID}">Find a place to eat</h1>'


def results_header(count: int, description: str) -> str:
    title = "Your top pick" if count == 1 else f"Your top {count} picks"
    return (
        '<div class="bb-results-head bb-anchor">'
        f'<div><h2 class="bb-results-title">{title}</h2>{search_line(description)}</div>'
        f'<a class="bb-edit" href="#{PANEL_ID}">{icon("tune")}Edit search</a>'
        "</div>"
    )


def search_line(description: str) -> str:
    return f'<p class="bb-search">Search: {text(description)}</p>'


def banner(message: str, kind: str = "info") -> str:
    """kind is "info" or "warning"."""
    return (
        f'<div class="bb-banner bb-banner-{kind}" role="note">'
        f"{icon(kind)}<p>{text(message)}</p></div>"
    )


def summary_card(summary: str) -> str:
    return (
        '<div class="bb-card bb-card-quiet">'
        f'<h2 class="bb-card-title">{icon("sparkle", "bb-accent")}AI summary</h2>'
        f'<p class="bb-text bb-text-muted">{text(summary)}</p></div>'
    )


def restaurant_card(item: Recommendation) -> str:
    restaurant = item.restaurant
    if item.unmet:
        badge = f'<span class="bb-near">Near match: different {text(" and ".join(item.unmet))}</span>'
    elif item.rank == 1:
        badge = f'<span class="bb-top">{icon("star")}Top pick</span>'
    else:
        badge = ""
    place = " · ".join(filter(None, [restaurant.location, restaurant.rest_type]))
    chips = "".join(f'<span class="bb-chip">{text(c)}</span>' for c in restaurant.cuisines)
    if item.ai_explanation:
        why = f'{icon("sparkle", "bb-accent")}Why it fits (AI)'
    else:
        why = f'{icon("database")}From the restaurant data'
    return (
        '<article class="bb-card bb-result">'
        '<div class="bb-card-head"><div class="bb-name">'
        f'<span class="bb-rank">{item.rank}</span><h3>{text(restaurant.name)}</h3></div>{badge}</div>'
        f'<p class="bb-meta">{icon("location")}<span>{text(place)}</span></p>'
        f'<div class="bb-chips">{chips}</div>'
        '<div class="bb-facts">'
        f'<span class="bb-fact">{icon("star", "bb-accent")}'
        f"<span>{rating_html(restaurant.rating, restaurant.votes)}</span></span>"
        f'<span class="bb-fact bb-fact-muted">{icon("rupee")}'
        f"{describe_cost(restaurant.cost_for_two)}</span>"
        "</div>"
        f'<div class="bb-why"><div class="bb-why-label">{why}</div>'
        f'<p class="bb-text">{text(item.explanation)}</p></div>'
        "</article>"
    )


def describe_rating(rating: float | None, votes: int) -> str:
    if rating is None:
        return "Not yet rated"
    return f"{rating:.1f} out of 5 ({votes:,} {'vote' if votes == 1 else 'votes'})"


def rating_html(rating: float | None, votes: int) -> str:
    """Same words as describe_rating, with the numbers marked so they can count up."""
    if rating is None:
        return "Not yet rated"
    return (
        f'<span class="bb-num" data-decimals="1">{rating:.1f}</span> out of 5 '
        f'(<span class="bb-num">{votes:,}</span> {"vote" if votes == 1 else "votes"})'
    )


def describe_cost(cost: int | None) -> str:
    """The rupee sign is an icon, so screen readers get it from the hidden text."""
    if cost is None:
        return "Cost not available"
    return f'<span class="bb-sr">₹</span>{cost:,} estimated for two'


def empty_intro(city: str) -> str:
    steps = (
        ("location", "Pick an area and a budget for two."),
        ("restaurant", "Add cuisines and a minimum rating, if you like."),
        ("sparkle", "Tell us anything else. The AI explains why each place fits."),
    )
    items = "".join(f"<li>{icon(name, 'bb-accent')}<span>{words}</span></li>" for name, words in steps)
    return (
        '<div class="bb-intro">'
        f'<div class="bb-hero-icon">{icon("restaurant")}</div>'
        '<h2 class="bb-intro-title">Where shall we eat?</h2>'
        '<p class="bb-intro-text">Pick your preferences and press Get recommendations.</p>'
        f'<ol class="bb-steps">{items}</ol>'
        f'<p class="bb-note">Covers {text(city)} only. Ratings and prices are a fixed snapshot, '
        "so check with the restaurant before you go.</p></div>"
    )


def examples_label() -> str:
    return '<p class="bb-try">Or try a popular search</p>'


def no_matches(notices: list[str]) -> str:
    message = " ".join(notices) or (
        "No restaurants match these choices. Try a wider area, another budget or a lower rating."
    )
    return (
        '<div class="bb-card bb-empty bb-anchor">'
        f'<div class="bb-hero-icon bb-hero-muted">{icon("search")}</div>'
        '<h2 class="bb-intro-title">No matches</h2>'
        f"<p>{text(message)}</p>"
        '<p class="bb-note">Tip: "All of Bangalore", a lower minimum rating or fewer cuisines '
        "usually find more places.</p></div>"
    )


def loading(description: str) -> str:
    bone = '<div class="bb-bone" style="width:{}"></div>'
    card = (
        '<div class="bb-card bb-skeleton">'
        '<div style="display:flex;gap:12px;align-items:center">'
        '<div class="bb-bone" style="width:32px;height:32px;border-radius:9999px"></div>'
        + bone.format("12rem")
        + "</div>"
        + bone.format("16rem")
        + bone.format("100%")
        + bone.format("80%")
        + "</div>"
    )
    return (
        '<div class="bb-stack bb-anchor" role="status">'
        '<div><p class="bb-loading-title">Finding and comparing restaurants'
        '<span class="bb-dots" aria-hidden="true"><span>.</span><span>.</span><span>.</span></span></p>'
        f"{search_line(description)}</div>"
        f"{card * 3}</div>"
    )


def stack(parts: list[str]) -> str:
    """Results in a column. Each part fades in a moment after the one before (style.py)."""
    return f'<div class="bb-stack bb-stagger">{"".join(parts)}</div>'
