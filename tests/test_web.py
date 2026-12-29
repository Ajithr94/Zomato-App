"""Checks on the web version in public/ and the Vercel setup. No browser needed."""

import json
import re
from pathlib import Path

import pytest

from src.api.server import app

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
APP_JS = (PUBLIC / "app.js").read_text(encoding="utf-8")
INDEX = (PUBLIC / "index.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("risky", ["innerHTML", "outerHTML", "insertAdjacentHTML",
                                   "document.write", "eval(", "new Function"])
def test_page_script_never_parses_text_as_markup(risky):
    assert risky not in APP_JS


def test_page_references_exist():
    refs = re.findall(r'(?:src|href)="(/[^"]*)"', INDEX)
    assert refs, "index.html should load its CSS and scripts"
    for ref in refs:
        assert (PUBLIC / ref.lstrip("/")).is_file(), ref


def test_page_loads_scripts_in_order():
    scripts = re.findall(r'<script src="([^"]+)" defer></script>', INDEX)
    assert scripts == ["/vendor/gsap/gsap.min.js", "/vendor/gsap/ScrollTrigger.min.js",
                       "/vendor/gsap/SplitText.min.js", "/app.js", "/motion.js"]


def test_every_element_the_script_needs_is_on_the_page():
    ids = set(re.findall(r'\bid="([\w-]+)"', INDEX))
    wanted = set(re.findall(r'\$\("([\w-]+)"\)', APP_JS))
    assert wanted and wanted <= ids, wanted - ids


def test_every_icon_used_is_defined():
    defined = set(re.findall(r"^\s{4}(\w+): \"M", APP_JS, re.M))
    used = set(re.findall(r'data-icon="(\w+)"', INDEX)) | set(re.findall(r'icon\("(\w+)"', APP_JS))
    used |= set(re.findall(r'\["(\w+)", "', APP_JS)) & {"location", "restaurant", "sparkle"}
    assert used and used <= defined, used - defined


def test_script_calls_only_real_endpoints():
    paths = {route.path for route in app.routes}
    called = set(re.findall(r'"(/api/[\w/]+)"', APP_JS))
    assert called and called <= paths, called - paths


def test_web_motion_matches_streamlit_motion():
    """public/motion.js is src/app/motion.js with two selectors swapped and its own header."""
    def body(text):
        return text[text.index("(() => {"):]

    streamlit = (ROOT / "src/app/motion.js").read_text(encoding="utf-8")
    web = (PUBLIC / "motion.js").read_text(encoding="utf-8")
    expected = body(streamlit).replace(".st-key-bb-empty", ".bb-welcome") \
        .replace(".st-key-bb-examples", ".bb-examples") \
        .replace("// Streamlit scrolls an inner element, not the window.",
                 "// Finds the element that scrolls (the window on this page).")
    assert body(web) == expected
    assert "st-key" not in body(web)


def test_web_gsap_files_are_the_vendored_ones():
    def read(path):  # Git on Windows may check files out with CRLF line endings
        return path.read_bytes().replace(b"\r\n", b"\n")

    for name in ("gsap.min.js", "ScrollTrigger.min.js", "SplitText.min.js"):
        web = read(PUBLIC / "vendor/gsap" / name)
        assert web == read(ROOT / "src/app/vendor/gsap" / name), name


def test_vercel_bundle_keeps_what_the_api_needs():
    config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    excluded = config["functions"]["main.py"]["excludeFiles"]
    for left_out in ("tests/**", "public/**", "src/app/**", "data/raw/**"):
        assert left_out in excluded
    for needed in ("src/api", "src/**", "data/processed", "data/**"):
        assert needed not in excluded


def test_deploy_requirements_leave_out_dev_tools():
    deploy = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    for name in ("fastapi", "groq", "pandas", "pyarrow", "pydantic"):
        assert re.search(rf"^{name}==", deploy, re.M), name
    for name in ("streamlit", "pytest", "uvicorn", "huggingface_hub", "httpx"):
        assert not re.search(rf"^{name}\b", deploy, re.M), name
    dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "-r requirements.txt" in dev.splitlines()


def test_python_version_matches_vercel_default():
    assert (ROOT / ".python-version").read_text(encoding="utf-8").strip() == "3.12"


def test_photos_the_script_uses_exist_and_are_small():
    photos = set(re.findall(r'"(/images/[\w.-]+)"', APP_JS))
    assert photos, "app.js should name its illustrative photos"
    for photo in photos:
        path = PUBLIC / photo.lstrip("/")
        assert path.is_file(), photo
        assert path.stat().st_size < 200_000, f"{photo} is too large for a page image"


def test_cards_label_photos_as_illustrative():
    assert "Illustrative photo" in APP_JS
