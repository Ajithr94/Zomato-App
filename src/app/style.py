"""Styling for the Streamlit app, following bangalore_bites_design_system.md.

Theme colours and the font are in .streamlit/config.toml. This CSS covers what the theme cannot:
the top bar, the search panel, the budget buttons, the result cards drawn in views.py,
and the animations. All motion stops for people who ask their system for reduced motion.
"""

from urllib.parse import quote

BACKGROUND = "#0F1115"
SURFACE = "#181B22"
SURFACE_ELEVATED = "#1F232C"
TEXT = "#E8EAED"
MUTED = "#9AA0A6"
OUTLINE = "#2A2F3A"
PRIMARY = "#F5A524"
INFO = "#5B9DFF"
INFO_CONTAINER = "#0E1C33"
ON_INFO_CONTAINER = "#D6E3FF"
WARNING_CONTAINER = "#2A1800"
ON_WARNING_CONTAINER = "#FFDDB5"
NEAR_MATCH = "#FF8A4C"
NEAR_MATCH_CONTAINER = "#351000"
ON_NEAR_MATCH_CONTAINER = "#FFDBCB"

# Material Symbols paths, drawn as CSS masks so they take the colour of the text.
ICONS = {
    "restaurant": "M11 9H9V2H7v7H5V2H3v7c0 2.12 1.66 3.84 3.75 3.97V22h2.5v-9.03C11.34 12.84 13 "
    "11.12 13 9V2h-2v7zm5-3v8h2.5v8H21V2c-2.76 0-5 2.24-5 4z",
    "location": "M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zM7 9c0-2.76 "
    "2.24-5 5-5s5 2.24 5 5c0 2.88-2.88 7.19-5 9.88C9.92 16.21 7 11.85 7 9zm5 2.5a2.5 2.5 0 1 0 "
    "0-5 2.5 2.5 0 0 0 0 5z",
    "star": "M12 17.27 18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 "
    "21z",
    "rupee": "M13.66 7c-.56-1.18-1.76-2-3.16-2H6V3h12v2h-3.26c.48.58.84 1.26 1.05 2H18v2h-2.02c-.25 "
    "2.8-2.61 5-5.48 5h-.73l6.73 7h-2.77L7 14v-2h3.5c1.76 0 3.22-1.3 3.46-3H6V7h7.66z",
    "sparkle": "M19 9l1.25-2.75L23 5l-2.75-1.25L19 1l-1.25 2.75L15 5l2.75 1.25L19 9zm-7.5.5L9 4 6.5 "
    "9.5 1 12l5.5 2.5L9 20l2.5-5.5L17 12l-5.5-2.5zM19 15l-1.25 2.75L15 19l2.75 1.25L19 23l1.25-2.75"
    "L23 19l-2.75-1.25L19 15z",
    "info": "M11 7h2v2h-2zm0 4h2v6h-2zm1-9C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 "
    "2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8z",
    "warning": "M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z",
    "database": "M12 3C7.58 3 4 4.79 4 7v10c0 2.21 3.59 4 8 4s8-1.79 8-4V7c0-2.21-3.58-4-8-4zm6 "
    "14c0 .5-2.13 2-6 2s-6-1.5-6-2v-2.23c1.61.78 3.72 1.23 6 1.23s4.39-.45 6-1.23V17zm0-4.55c-1.3"
    ".95-3.58 1.55-6 1.55s-4.7-.6-6-1.55V9.64c1.47.83 3.61 1.36 6 1.36s4.53-.53 6-1.36v2.81zM12 "
    "9C8.13 9 6 7.5 6 7s2.13-2 6-2 6 1.5 6 2-2.13 2-6 2z",
    "tune": "M3 17v2h6v-2H3zM3 5v2h10V5H3zm10 16v-2h8v-2h-8v-2h-2v6h2zM7 9v2H3v2h4v2h2V9H7zm14 "
    "4v-2H11v2h10zm-6-4h2V7h4V5h-4V3h-2v6z",
    "search": "M15.5 14h-.79l-.28-.27A6.471 6.471 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 "
    "4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 "
    "14 9.5 11.99 14 9.5 14z",
}

# Results fade in one after another: 70 ms apart, at most 10 steps.
STAGGER = "\n".join(
    f".bb-stagger > :nth-child({n}) {{ animation-delay: {min(n - 1, 10) * 70}ms; }}\n"
    f".bb-stagger > :nth-child({n}) .bb-rank {{ animation-delay: {min(n - 1, 10) * 70 + 150}ms; }}"
    for n in range(1, 13)
)


def icon_rules() -> str:
    rules = []
    for name, path in ICONS.items():
        svg = f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='{path}'/></svg>"
        url = f'url("data:image/svg+xml,{quote(svg)}")'
        rules.append(f".bb-i-{name} {{ -webkit-mask-image: {url}; mask-image: {url}; }}")
    return "\n".join(rules)


CSS = f"""
<style>
/* Page frame */
header[data-testid="stHeader"] {{ display: none; }}
/* Blocks that only hold a script take no space. */
[data-testid="stElementContainer"]:has(script) {{ display: none; }}
[data-testid="stMainBlockContainer"] {{
  max-width: 1200px;
  padding: 88px 24px 48px;
}}
*:focus-visible {{ outline: 2px solid {PRIMARY} !important; outline-offset: 2px; }}

.bb-topbar {{
  position: fixed; top: 0; left: 0; right: 0; z-index: 999990;
  background: rgba(24, 27, 34, 0.85); border-bottom: 1px solid {OUTLINE};
  -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px);
  animation: bb-drop 320ms cubic-bezier(0.2, 0, 0, 1) both;
}}
.bb-topbar-inner {{
  max-width: 1200px; margin: 0 auto; padding: 12px 24px;
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
}}
.bb-brand {{
  display: flex; align-items: center; gap: 8px;
  font-size: 18px; line-height: 26px; font-weight: 600; letter-spacing: -0.1px; color: {TEXT};
}}
.bb-pill {{
  display: inline-flex; align-items: center; gap: 4px; padding: 4px 12px;
  border-radius: 9999px; background: {SURFACE_ELEVATED}; border: 1px solid {OUTLINE};
  color: {MUTED}; font-size: 12px; line-height: 16px; font-weight: 500;
}}
.bb-icon {{
  display: inline-block; width: 1.15em; height: 1.15em; flex-shrink: 0;
  background-color: currentColor;
  -webkit-mask-size: contain; mask-size: contain;
  -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat;
  -webkit-mask-position: center; mask-position: center;
}}
{icon_rules()}
.bb-accent {{ color: {PRIMARY}; }}
.bb-sr {{
  position: absolute; width: 1px; height: 1px; overflow: hidden;
  clip: rect(0 0 0 0); white-space: nowrap;
}}

/* Search panel */
[data-testid="stForm"] {{
  background: {SURFACE}; border: 1px solid {OUTLINE}; border-radius: 12px;
  padding: 24px; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
}}
.bb-panel-title {{
  scroll-margin-top: 84px; margin: 0; font-size: 20px; line-height: 28px; font-weight: 600;
  letter-spacing: -0.2px; color: {TEXT};
}}
[data-testid="stForm"] [data-testid="stWidgetLabel"] p {{
  font-size: 14px; font-weight: 500; color: {TEXT};
}}
[data-testid="stForm"] [data-testid="stCaptionContainer"] p {{ font-size: 12px; color: {MUTED}; }}

/* Budget: the radio buttons drawn as three tiles */
[data-testid="stElementContainer"]:has([data-testid="stRadio"]),
[data-testid="stRadio"], [data-testid="stRadio"] > div {{ width: 100% !important; }}
[data-testid="stRadioGroup"] {{
  display: grid !important; grid-template-columns: repeat(3, 1fr); gap: 8px; width: 100% !important;
}}
[data-testid="stRadioGroup"] > div {{ display: flex; width: 100%; margin: 0; }}
[data-testid="stRadioOption"] {{
  flex: 1; margin: 0; padding: 12px; border: 1px solid {OUTLINE}; border-radius: 8px;
  background: {BACKGROUND}; cursor: pointer;
  transition: background-color 150ms ease-out, border-color 150ms ease-out, transform 150ms ease-out;
}}
[data-testid="stRadioOption"]:hover {{ background: {SURFACE_ELEVATED}; border-color: #3A4150; }}
[data-testid="stRadioOption"]:active {{ transform: scale(0.97); }}
[data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
[data-testid="stRadioOption"] > div,
[data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] {{ width: 100%; }}
[data-testid="stRadioOption"] p {{ margin: 0; font-size: 12px; line-height: 16px; color: {MUTED}; }}
[data-testid="stRadioOption"] strong {{ font-weight: 500; color: {TEXT}; }}
[data-testid="stRadioOption"][data-selected="true"] {{ background: {PRIMARY}; border-color: {PRIMARY}; }}
[data-testid="stRadioOption"][data-selected="true"] p,
[data-testid="stRadioOption"][data-selected="true"] strong {{ color: {BACKGROUND}; }}
[data-testid="stRadioOption"]:has(input:focus-visible) {{
  outline: 2px solid {PRIMARY}; outline-offset: 2px;
}}

/* Selected cuisines as amber chips */
[data-testid="stMultiSelect"] span[data-baseweb="tag"] {{
  background: {PRIMARY}; color: {BACKGROUND}; border-radius: 9999px; font-weight: 500;
  animation: bb-pop 200ms cubic-bezier(0.2, 0, 0, 1) both;
}}
[data-testid="stMultiSelect"] span[data-baseweb="tag"] svg {{ fill: {BACKGROUND}; }}

/* Buttons */
button[data-testid="stBaseButton-primaryFormSubmit"] {{
  color: {BACKGROUND}; font-weight: 500; padding: 12px 24px; border: none;
  transition: transform 150ms ease-out, box-shadow 150ms ease-out, opacity 150ms ease-out;
}}
button[data-testid="stBaseButton-primaryFormSubmit"]:hover,
button[data-testid="stBaseButton-primaryFormSubmit"]:focus,
button[data-testid="stBaseButton-primaryFormSubmit"]:active {{
  background: {PRIMARY}; border-color: {PRIMARY}; color: {BACKGROUND};
}}
button[data-testid="stBaseButton-primaryFormSubmit"]:hover:not(:disabled) {{
  transform: translateY(-1px); box-shadow: 0 6px 18px rgba(245, 165, 36, 0.25);
}}
button[data-testid="stBaseButton-primaryFormSubmit"]:active:not(:disabled) {{
  transform: translateY(0) scale(0.99); box-shadow: none;
}}
button[data-testid="stBaseButton-primaryFormSubmit"]:disabled [data-testid="stIconMaterial"] {{
  animation: bb-spin 0.9s linear infinite;
}}
button[data-testid="stBaseButton-primaryFormSubmit"]:disabled {{
  background: {SURFACE_ELEVATED}; color: {MUTED}; border: 1px solid {OUTLINE}; opacity: 1;
}}
button[data-testid="stBaseButton-secondaryFormSubmit"] {{
  background: transparent; border: none; color: {MUTED}; min-height: 0;
  padding: 4px 8px; font-size: 12px; font-weight: 500;
}}
button[data-testid="stBaseButton-secondaryFormSubmit"]:hover {{
  color: {TEXT}; background: transparent;
}}
button[data-testid="stBaseButton-secondaryFormSubmit"] p {{ font-size: 12px; }}

/* Empty state, drawn in a keyed Streamlit container so it can hold example buttons */
.st-key-bb-empty {{
  background: {SURFACE}; border: 1px solid {OUTLINE}; border-radius: 12px; padding: 40px 32px;
  align-items: center; animation: bb-enter 320ms cubic-bezier(0.2, 0, 0, 1) both;
}}
.bb-intro {{ display: flex; flex-direction: column; align-items: center; text-align: center; gap: 12px; }}
.bb-hero-icon {{
  display: inline-flex; align-items: center; justify-content: center; width: 56px; height: 56px;
  border-radius: 9999px; background: {WARNING_CONTAINER}; color: {PRIMARY}; font-size: 26px;
  box-shadow: 0 0 0 0 rgba(245, 165, 36, 0.35); animation: bb-glow 2.8s ease-in-out infinite;
}}
.bb-hero-muted {{ background: {SURFACE_ELEVATED}; color: {MUTED}; animation: none; }}
.bb-intro-title {{
  margin: 4px 0 0; padding: 0; font-size: 20px; line-height: 28px; font-weight: 600; color: {TEXT};
}}
.bb-intro-text {{ margin: 0; font-size: 15px; line-height: 24px; color: {MUTED}; }}
.bb-steps {{
  list-style: none; margin: 8px 0; padding: 0; display: flex; flex-direction: column; gap: 10px;
  text-align: left;
}}
.bb-steps li {{
  display: flex; align-items: center; gap: 10px; font-size: 14px; line-height: 21px; color: {TEXT};
  animation: bb-enter 320ms cubic-bezier(0.2, 0, 0, 1) both;
}}
.bb-steps li:nth-child(2) {{ animation-delay: 80ms; }}
.bb-steps li:nth-child(3) {{ animation-delay: 160ms; }}
.bb-note {{ max-width: 28rem; margin: 0; font-size: 12px; line-height: 16px; color: {MUTED}; }}
.bb-try {{
  margin: 12px 0 0; font-size: 12px; font-weight: 500; letter-spacing: 0.2px; color: {MUTED};
  text-align: center;
}}
.st-key-bb-examples {{ justify-content: center; }}
.st-key-bb-examples button {{
  border-radius: 9999px; background: {BACKGROUND}; border: 1px solid {OUTLINE}; color: {TEXT};
  min-height: 0; padding: 6px 14px;
  transition: border-color 150ms ease-out, color 150ms ease-out, transform 150ms ease-out;
}}
.st-key-bb-examples button p {{ font-size: 13px; font-weight: 500; }}
.st-key-bb-examples button:hover {{ border-color: {PRIMARY}; color: {PRIMARY}; transform: translateY(-1px); }}
.st-key-bb-examples button:active {{ transform: scale(0.97); }}

/* Results */
.bb-stack {{ display: flex; flex-direction: column; gap: 16px; }}
.bb-stagger > * {{ animation: bb-enter 360ms cubic-bezier(0.2, 0, 0, 1) both; }}
{STAGGER}
.bb-anchor {{ scroll-margin-top: 76px; }}
.bb-results-head {{ display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; }}
.bb-results-title {{
  margin: 0 0 2px; padding: 0; font-size: 20px; line-height: 28px; font-weight: 600;
  letter-spacing: -0.2px; color: {TEXT};
}}
.bb-edit {{
  display: none; align-items: center; gap: 4px; flex-shrink: 0; padding: 6px 12px;
  border-radius: 9999px; border: 1px solid {OUTLINE}; background: {SURFACE};
  color: {TEXT} !important; text-decoration: none !important; font-size: 12px; font-weight: 500;
}}
.bb-loading-title {{ margin: 0 0 2px; font-size: 15px; line-height: 22px; font-weight: 600; color: {TEXT}; }}
.bb-dots span {{ animation: bb-blink 1.2s infinite both; }}
.bb-dots span:nth-child(2) {{ animation-delay: 0.2s; }}
.bb-dots span:nth-child(3) {{ animation-delay: 0.4s; }}
.bb-search {{ margin: 0; font-size: 14px; line-height: 20px; font-weight: 500; color: {MUTED}; }}
.bb-banner {{
  display: flex; align-items: flex-start; gap: 12px; padding: 16px; border-radius: 12px;
  font-size: 14px; line-height: 21px;
}}
.bb-banner p {{ margin: 0; font-size: 14px; line-height: 21px; color: inherit; }}
.bb-banner .bb-icon {{ width: 20px; height: 20px; margin-top: 1px; }}
.bb-banner-info {{
  background: {INFO_CONTAINER}; border: 1px solid rgba(91, 157, 255, 0.3); color: {ON_INFO_CONTAINER};
}}
.bb-banner-info .bb-icon {{ color: {INFO}; }}
.bb-banner-warning {{
  background: {WARNING_CONTAINER}; border: 1px solid rgba(245, 165, 36, 0.3);
  color: {ON_WARNING_CONTAINER};
}}
.bb-banner-warning .bb-icon {{ color: {PRIMARY}; }}

.bb-card {{
  background: {SURFACE}; border: 1px solid {OUTLINE}; border-radius: 12px; padding: 24px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
  display: flex; flex-direction: column; gap: 12px;
}}
.bb-result {{ transition: border-color 200ms ease-out, box-shadow 200ms ease-out; }}
@media (hover: hover) {{
  .bb-result:hover {{ border-color: #3A4150; box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45); }}
}}
.bb-card-quiet {{ padding: 16px; box-shadow: none; gap: 8px; }}
.bb-card-title {{
  margin: 0; display: flex; align-items: center; gap: 8px;
  font-size: 15px; line-height: 22px; font-weight: 600; color: {TEXT};
}}
.bb-card-head {{
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
}}
.bb-name {{ display: flex; align-items: center; gap: 12px; }}
.bb-name h3 {{
  margin: 0; padding: 0; font-size: 18px; line-height: 26px; font-weight: 600;
  letter-spacing: -0.1px; color: {TEXT};
}}
.bb-rank {{
  display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
  width: 32px; height: 32px; border-radius: 9999px; background: {PRIMARY}; color: {BACKGROUND};
  font-size: 14px; font-weight: 500; font-variant-numeric: tabular-nums;
  animation: bb-pop 420ms cubic-bezier(0.34, 1.56, 0.64, 1) both;
}}
.bb-top {{
  display: inline-flex; align-items: center; gap: 4px; padding: 4px 12px; border-radius: 9999px;
  background: {WARNING_CONTAINER}; color: {ON_WARNING_CONTAINER};
  border: 1px solid rgba(245, 165, 36, 0.35); font-size: 12px; line-height: 16px; font-weight: 500;
}}
.bb-top .bb-icon {{ color: {PRIMARY}; }}
.bb-near {{
  display: inline-flex; padding: 4px 12px; border-radius: 9999px;
  background: {NEAR_MATCH_CONTAINER}; color: {ON_NEAR_MATCH_CONTAINER};
  border: 1px solid rgba(255, 138, 76, 0.3); font-size: 12px; line-height: 16px; font-weight: 500;
}}
.bb-meta {{
  margin: 0; display: flex; align-items: center; gap: 4px;
  font-size: 14px; line-height: 21px; color: {MUTED};
}}
.bb-chips {{ display: flex; flex-wrap: wrap; gap: 8px; }}
.bb-chip {{
  display: inline-flex; padding: 4px 12px; border-radius: 9999px; background: {SURFACE_ELEVATED};
  border: 1px solid {OUTLINE}; color: {TEXT}; font-size: 12px; line-height: 16px; font-weight: 500;
}}
.bb-facts {{
  display: flex; flex-wrap: wrap; align-items: center; column-gap: 24px; row-gap: 4px;
  padding-top: 4px; font-size: 14px; line-height: 21px; color: {TEXT};
  font-variant-numeric: tabular-nums;
}}
.bb-fact {{ display: inline-flex; align-items: center; gap: 4px; }}
.bb-fact-muted {{ color: {MUTED}; }}
.bb-why {{
  border-top: 1px solid {OUTLINE}; padding-top: 12px; display: flex; flex-direction: column; gap: 4px;
}}
.bb-why-label {{
  display: flex; align-items: center; gap: 4px;
  font-size: 12px; line-height: 16px; font-weight: 500; color: {MUTED};
}}
.bb-text {{ margin: 0; font-size: 14px; line-height: 21px; color: {TEXT}; white-space: pre-line; }}
.bb-text-muted {{ color: {MUTED}; }}
.bb-empty {{
  min-height: 320px; padding: 48px; justify-content: center; align-items: center; text-align: center;
  box-shadow: none;
}}
.bb-empty p {{ max-width: 28rem; margin: 0; font-size: 15px; line-height: 24px; color: {MUTED}; }}
.bb-empty .bb-note {{ font-size: 12px; line-height: 16px; }}
.bb-empty {{ animation: bb-enter 320ms cubic-bezier(0.2, 0, 0, 1) both; }}

.bb-skeleton {{ animation: bb-pulse 1.5s ease-in-out infinite; box-shadow: none; }}
.bb-bone {{ background: {SURFACE_ELEVATED}; border-radius: 8px; height: 16px; }}

@keyframes bb-pulse {{ 0%, 100% {{ opacity: 0.45; }} 50% {{ opacity: 0.85; }} }}
@keyframes bb-enter {{
  from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }}
}}
@keyframes bb-pop {{ from {{ opacity: 0; transform: scale(0.6); }} to {{ opacity: 1; transform: none; }} }}
@keyframes bb-drop {{ from {{ transform: translateY(-100%); }} to {{ transform: none; }} }}
@keyframes bb-spin {{ to {{ transform: rotate(360deg); }} }}
@keyframes bb-blink {{ 0%, 80%, 100% {{ opacity: 0.2; }} 40% {{ opacity: 1; }} }}
@keyframes bb-glow {{
  0%, 100% {{ box-shadow: 0 0 0 0 rgba(245, 165, 36, 0.3); }}
  50% {{ box-shadow: 0 0 0 10px rgba(245, 165, 36, 0); }}
}}
/* When GSAP is running (motion.js adds .bb-gsap), it does these entrances instead. */
html.bb-gsap .bb-stagger > *, html.bb-gsap .bb-rank, html.bb-gsap .bb-steps li,
html.bb-gsap .st-key-bb-empty, html.bb-gsap .bb-empty {{ animation: none; }}
html.bb-gsap .bb-hero-icon {{ animation-name: bb-glow; }}
.bb-intro-title, .bb-results-title {{ perspective: 400px; }}
/* People who ask their system for less motion get none of it. */
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{
    animation-duration: 0.01ms !important; animation-iteration-count: 1 !important;
    animation-delay: 0ms !important; transition-duration: 0.01ms !important;
  }}
  .bb-skeleton {{ opacity: 0.6; }}
}}

/* Phones */
@media (max-width: 640px) {{
  [data-testid="stMainBlockContainer"] {{ padding: 76px 16px 32px; }}
  .bb-topbar-inner {{ padding: 10px 16px; }}
  [data-testid="stForm"] {{ padding: 20px 16px; }}
  [data-testid="stRadioGroup"] {{ grid-template-columns: 1fr; }}
  [data-testid="stRadioOption"] p {{
    display: flex !important; justify-content: space-between; align-items: center; gap: 12px;
    width: 100%; font-size: 13px;
  }}
  [data-testid="stRadioOption"] p br {{ display: none; }}
  /* Keep "Reset" beside the panel title */
  [data-testid="stForm"] [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap; }}
  [data-testid="stForm"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
    min-width: 0; width: auto !important; flex: 1 1 auto;
  }}
  [data-testid="stForm"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child {{
    flex: 0 0 auto;
  }}
  .bb-card {{ padding: 20px 16px; }}
  .bb-facts {{ flex-direction: column; align-items: flex-start; }}
  .bb-edit {{ display: inline-flex; }}
  .st-key-bb-empty {{ padding: 28px 16px; }}
}}
</style>
"""
