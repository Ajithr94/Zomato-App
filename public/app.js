/* Bangalore Bites, web version: hero search, form, API calls, results, saved places.
 *
 * Safety rule: every value from the API (restaurant names, AI text, notices) goes into the
 * page as text, through h() and textContent. Nothing here parses a string as HTML, so no value can add
 * markup, links or scripts. tests/test_web.py checks this.
 */
"use strict";

(() => {
  // Material Symbols paths, the same as src/app/style.py, plus a few for this page.
  const ICONS = {
    restaurant: "M11 9H9V2H7v7H5V2H3v7c0 2.12 1.66 3.84 3.75 3.97V22h2.5v-9.03C11.34 12.84 13 11.12 13 9V2h-2v7zm5-3v8h2.5v8H21V2c-2.76 0-5 2.24-5 4z",
    location: "M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zM7 9c0-2.76 2.24-5 5-5s5 2.24 5 5c0 2.88-2.88 7.19-5 9.88C9.92 16.21 7 11.85 7 9zm5 2.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
    star: "M12 17.27 18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z",
    rupee: "M13.66 7c-.56-1.18-1.76-2-3.16-2H6V3h12v2h-3.26c.48.58.84 1.26 1.05 2H18v2h-2.02c-.25 2.8-2.61 5-5.48 5h-.73l6.73 7h-2.77L7 14v-2h3.5c1.76 0 3.22-1.3 3.46-3H6V7h7.66z",
    sparkle: "M19 9l1.25-2.75L23 5l-2.75-1.25L19 1l-1.25 2.75L15 5l2.75 1.25L19 9zm-7.5.5L9 4 6.5 9.5 1 12l5.5 2.5L9 20l2.5-5.5L17 12l-5.5-2.5zM19 15l-1.25 2.75L15 19l2.75 1.25L19 23l1.25-2.75L23 19l-2.75-1.25L19 15z",
    info: "M11 7h2v2h-2zm0 4h2v6h-2zm1-9C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8z",
    warning: "M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z",
    database: "M12 3C7.58 3 4 4.79 4 7v10c0 2.21 3.59 4 8 4s8-1.79 8-4V7c0-2.21-3.58-4-8-4zm6 14c0 .5-2.13 2-6 2s-6-1.5-6-2v-2.23c1.61.78 3.72 1.23 6 1.23s4.39-.45 6-1.23V17zm0-4.55c-1.3.95-3.58 1.55-6 1.55s-4.7-.6-6-1.55V9.64c1.47.83 3.61 1.36 6 1.36s4.53-.53 6-1.36v2.81zM12 9C8.13 9 6 7.5 6 7s2.13-2 6-2 6 1.5 6 2-2.13 2-6 2z",
    tune: "M3 17v2h6v-2H3zM3 5v2h10V5H3zm10 16v-2h8v-2h-8v-2h-2v6h2zM7 9v2H3v2h4v2h2V9H7zm14 4v-2H11v2h10zm-6-4h2V7h4V5h-4V3h-2v6z",
    search: "M15.5 14h-.79l-.28-.27A6.471 6.471 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z",
    expand: "M16.59 8.59 12 13.17 7.41 8.59 6 10l6 6 6-6z",
    close: "M19 6.41 17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z",
    progress: "M12 2a10 10 0 1 0 10 10h-2a8 8 0 1 1-8-8V2z",
    bookmark: "M17 3H7c-1.1 0-1.99.9-1.99 2L5 21l7-3 7 3V5c0-1.1-.9-2-2-2zm0 15-5-2.18L7 18V5h10v13z",
    bookmarked: "M17 3H7c-1.1 0-1.99.9-1.99 2L5 21l7-3 7 3V5c0-1.1-.9-2-2-2z",
    arrow: "M12 4l-1.41 1.41L16.17 11H4v2h12.17l-5.58 5.59L12 20l8-8z",
  };

  const DEFAULTS = {
    location: "Bangalore", budget: "medium", cuisines: [], minRating: 3.5,
    includeUnrated: false, extra: "",
  };
  // One-click searches under the hero bar. Shown only if the data has the area they name.
  const VIBES = [
    ["Date night", "Italian dinner in Indiranagar for a date night"],
    ["Breakfast darshini", "South Indian breakfast in Jayanagar under ₹300"],
    ["Quiet Italian", "Quiet Italian dinner in Koramangala under ₹600"],
    ["Filter coffee", "Cafe in Malleshwaram with good filter coffee"],
    ["Group dinner", "North Indian dinner in Indiranagar for a big group"],
    ["Biryani run", "Biryani in BTM under ₹300"],
  ];
  // Popular cuisines offered as one-tap chips under the cuisine box.
  const POPULAR_CUISINES = ["North Indian", "South Indian", "Chinese", "Biryani", "Cafe", "Italian", "Continental", "Desserts"];
  // Words people type for a cuisine the data names differently.
  const CUISINE_WORDS = [
    [/\b(dosas?|idlis?|vadas?|darshini|tiffin|breakfast)\b/, "South Indian"],
    [/\b(momos?|dumplings?)\b/, "Momos"],
    [/\b(noodles?|ramen|hakka)\b/, "Chinese"],
    [/\b(coffee|espresso|latte)\b/, "Cafe"],
    [/\bbiriyani\b/, "Biryani"],
    [/\b(sweets?|dessert)\b/, "Desserts"],
  ];
  // Neighbouring areas, by common Bangalore geography. Used only to suggest other searches.
  const NEIGHBOURS = {
    Koramangala: ["HSR", "BTM", "Ejipura", "Indiranagar", "Domlur", "Jayanagar"],
    Indiranagar: ["Domlur", "Ulsoor", "Old Airport Road", "CV Raman Nagar", "Koramangala", "Kammanahalli"],
    HSR: ["Koramangala", "BTM", "Bellandur", "Sarjapur Road", "Bommanahalli", "Electronic City"],
    BTM: ["Koramangala", "HSR", "JP Nagar", "Jayanagar", "Bannerghatta Road", "Bommanahalli"],
    Jayanagar: ["JP Nagar", "Basavanagudi", "BTM", "Banashankari", "Wilson Garden", "Koramangala"],
    "JP Nagar": ["Jayanagar", "BTM", "Bannerghatta Road", "Banashankari", "Kumaraswamy Layout", "Uttarahalli"],
    Whitefield: ["Marathahalli", "Brookefield", "KR Puram", "ITPL Main Road, Whitefield", "Varthur Main Road, Whitefield", "Old Airport Road"],
    Marathahalli: ["Whitefield", "Bellandur", "Brookefield", "Old Airport Road", "Kaggadasapura", "Sarjapur Road"],
    "MG Road": ["Brigade Road", "Church Street", "Residency Road", "St. Marks Road", "Ulsoor", "Lavelle Road"],
    "Brigade Road": ["MG Road", "Church Street", "Residency Road", "Richmond Road", "St. Marks Road", "Lavelle Road"],
    Malleshwaram: ["Rajajinagar", "Seshadripuram", "Sadashiv Nagar", "Yeshwantpur", "Vasanth Nagar", "Basaveshwara Nagar"],
    Bellandur: ["Sarjapur Road", "Marathahalli", "HSR", "Koramangala", "Brookefield", "Kaggadasapura"],
  };
  const POPULAR_AREAS = ["Koramangala", "Indiranagar", "HSR", "Jayanagar", "Whitefield", "MG Road", "Malleshwaram", "BTM"];
  // Illustrative photos. The data has no restaurant photos, so cards say so.
  const PHOTOS = {
    south: "/images/dosa.webp", italian: "/images/pizza.webp", general: "/images/courtyard.webp",
  };
  const CROPS = ["50% 55%", "28% 60%", "72% 50%", "45% 72%", "62% 40%", "35% 45%"];
  const SAVED_KEY = "bb-saved-v1";

  const PHONE = window.matchMedia("(max-width: 640px)");
  const STILL = window.matchMedia("(prefers-reduced-motion: reduce)");

  const $ = (id) => document.getElementById(id);
  const results = $("results");
  const form = $("search-form");
  const submit = $("submit");

  let meta = { city: "Bangalore", locations: [], cuisines: [], budgets: [] };
  let state = { ...DEFAULTS, cuisines: [] };
  let busy = false;
  let saved = loadSaved();

  // ---------- Building blocks ----------

  /** Create an element. Strings and numbers among the children become text, never markup. */
  function h(tag, props = {}, ...children) {
    const el = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "class") el.className = value;
      else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
      else el.setAttribute(key, value === true ? "" : String(value));
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      el.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return el;
  }

  function icon(name, extraClass = "") {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", `bb-icon ${extraClass}`.trim());
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", ICONS[name]);
    svg.append(path);
    return svg;
  }

  const areaLabel = (area) => (area === meta.city ? `All of ${meta.city}` : area);
  const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1);
  const number = (value) => Number(value).toLocaleString("en-US");
  const escapeRegExp = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const scrollBehavior = () => (STILL.matches ? "auto" : "smooth");

  function describeSearch(prefs) {
    const parts = [
      areaLabel(prefs.location),
      capitalize(prefs.budget),
      prefs.cuisines.join(", ") || "Any cuisine",
      `${prefs.minRating.toFixed(1)}+ stars${prefs.includeUnrated ? " or unrated" : ""}`,
    ];
    const extra = prefs.extra.split(/\s+/).filter(Boolean).join(" ");
    if (extra) parts.push(`"${extra}"`);
    return parts.join(" · ");
  }

  // ---------- API ----------

  async function getJson(path) {
    const response = await fetch(path, { headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error(`${path} returned ${response.status}`);
    return response.json();
  }

  async function loadMeta() {
    const [places, kitchens, tiers] = await Promise.all([
      getJson("/api/meta/locations"), getJson("/api/meta/cuisines"), getJson("/api/meta/budgets"),
    ]);
    meta = { city: places.city, locations: places.locations, cuisines: kitchens.cuisines, budgets: tiers.budgets };
  }

  async function postSearch(prefs) {
    const response = await fetch("/api/recommendations", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({
        location: prefs.location,
        budget: prefs.budget,
        cuisines: prefs.cuisines,
        min_rating: prefs.minRating,
        extra_preferences: prefs.extra,
        include_unrated: prefs.includeUnrated,
      }),
      signal: AbortSignal.timeout(70000),
    });
    const body = await response.json().catch(() => ({}));
    return { status: response.status, body };
  }

  // ---------- Saved places (this device only) ----------

  function loadSaved() {
    try {
      const list = JSON.parse(localStorage.getItem(SAVED_KEY) || "[]");
      return Array.isArray(list)
        ? list.filter((item) => item && typeof item.id === "string" && typeof item.name === "string")
        : [];
    } catch {
      return [];
    }
  }

  function storeSaved() {
    try { localStorage.setItem(SAVED_KEY, JSON.stringify(saved)); } catch { /* storage may be off */ }
  }

  const isSaved = (id) => saved.some((item) => item.id === id);

  function drawSavedCount(bump = false) {
    const badge = $("saved-count");
    badge.textContent = String(saved.length);
    if (bump && !STILL.matches) {
      badge.classList.remove("bb-bump");
      void badge.offsetWidth;  // restart the animation
      badge.classList.add("bb-bump");
    }
  }

  function saveButton(item) {
    const button = h("button", { type: "button", class: "bb-save" });
    const draw = () => {
      const on = isSaved(item.id);
      button.setAttribute("aria-pressed", on ? "true" : "false");
      button.setAttribute("aria-label", on ? `Remove ${item.name} from saved` : `Save ${item.name}`);
      button.replaceChildren(icon(on ? "bookmarked" : "bookmark"));
    };
    button.addEventListener("click", () => {
      saved = isSaved(item.id) ? saved.filter((s) => s.id !== item.id) : [...saved, { ...item }];
      storeSaved();
      draw();
      drawSavedCount(true);
      if (results.dataset.view === "saved") showSaved();
    });
    draw();
    return button;
  }

  // ---------- Combobox (area and cuisines) ----------

  function combobox({ input, list, options, label = (v) => v, onPick, keepOpen = false }) {
    let active = -1;
    let shown = [];

    function open() {
      const query = input.value.trim().toLowerCase();
      shown = options().filter((value) => label(value).toLowerCase().includes(query)).slice(0, 80);
      active = shown.length ? 0 : -1;
      const items = shown.map((value, index) =>
        h("li", {
          role: "option", id: `${list.id}-${index}`, "aria-selected": index === active ? "true" : "false",
          onmousedown: (event) => { event.preventDefault(); pick(index); },
        }, label(value)));
      list.replaceChildren(...(items.length ? items : [h("li", { class: "bb-empty-option" }, "No matches")]));
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");
      mark();
    }
    function close() {
      list.hidden = true;
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
    }
    function mark() {
      [...list.children].forEach((item, index) => item.setAttribute("aria-selected", index === active ? "true" : "false"));
      if (active >= 0) {
        input.setAttribute("aria-activedescendant", `${list.id}-${active}`);
        list.children[active]?.scrollIntoView({ block: "nearest" });
      }
    }
    function pick(index) {
      if (index < 0 || index >= shown.length) return;
      onPick(shown[index]);
      if (keepOpen) { input.value = ""; open(); } else close();
    }

    input.addEventListener("focus", open);
    input.addEventListener("input", open);
    input.addEventListener("blur", () => setTimeout(close, 100));
    input.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        if (list.hidden) return open();
        const step = event.key === "ArrowDown" ? 1 : -1;
        active = Math.max(0, Math.min(shown.length - 1, active + step));
        mark();
      } else if (event.key === "Enter" && !list.hidden && active >= 0) {
        event.preventDefault();
        pick(active);
      } else if (event.key === "Escape") {
        close();
      }
    });
    return { close };
  }

  // ---------- Hero: sentence search, budget pills, popular searches ----------

  /** Upper price limits of the low and medium tiers, read from the budget labels. */
  function budgetLimits() {
    const numbers = (tier) => (meta.budgets.find((b) => b.value === tier)?.range.match(/\d[\d,]*/g) || [])
      .map((n) => Number(n.replace(/,/g, "")));
    return { low: numbers("low").at(-1) ?? 300, medium: numbers("medium").at(-1) ?? 600 };
  }

  /** Pick an area, cuisines and a budget out of a sentence. Anything not found stays unset. */
  function parseSentence(text) {
    const lower = ` ${text.toLowerCase()} `;
    const found = {};
    const word = (phrase) => new RegExp(`(^|[^a-z0-9])${escapeRegExp(phrase.toLowerCase())}(e?s)?([^a-z0-9]|$)`);

    const areas = meta.locations.filter((a) => a !== meta.city).sort((a, b) => b.length - a.length);
    const area = areas.find((a) => word(a).test(lower));
    if (area) found.location = area;
    else if (/\b(anywhere|all of bangalore|bengaluru|bangalore)\b/.test(lower)) found.location = meta.city;

    const cuisines = meta.cuisines.filter((c) => word(c).test(lower));
    for (const [pattern, cuisine] of CUISINE_WORDS) {
      if (pattern.test(lower) && meta.cuisines.includes(cuisine)) cuisines.push(cuisine);
    }
    found.cuisines = [...new Set(cuisines)].slice(0, 20);

    const limits = budgetLimits();
    const price = lower.match(/(?:under|below|less than|up ?to|within|max)\s*(?:₹|rs\.?|inr)?\s*(\d[\d,]{1,6})/);
    if (price) {
      const amount = Number(price[1].replace(/,/g, ""));
      found.budget = amount <= limits.low ? "low" : amount <= limits.medium ? "medium" : "high";
    } else if (/\b(cheap|budget|inexpensive|affordable|pocket[- ]friendly)\b/.test(lower)) {
      found.budget = "low";
    } else if (/\b(fancy|upscale|fine dining|splurge|luxury|premium)\b/.test(lower)) {
      found.budget = "high";
    }
    return found;
  }

  function buildHero() {
    const select = $("hero-area");
    select.replaceChildren(...meta.locations.map((area) => h("option", { value: area }, areaLabel(area))));
    select.addEventListener("change", () => { state.location = select.value; $("area-input").value = areaLabel(state.location); });

    const pills = meta.budgets.map((tier) =>
      h("button", {
        type: "button", class: "bb-chip-btn", "data-budget": tier.value, "aria-pressed": "false",
        "aria-label": `${tier.label} budget, ${tier.range}`,
        onclick: () => { state.budget = tier.value; syncBudget(); },
      }, tier.range));
    $("hero-budgets").append(...pills);

    const vibes = VIBES.filter(([, sentence]) => parseSentence(sentence).location);
    $("vibes").replaceChildren(...vibes.map(([label, sentence]) =>
      h("button", {
        type: "button", class: "bb-chip-btn", "aria-pressed": "false",
        onclick: (event) => {
          $("sentence-input").value = sentence;
          $("vibes").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b === event.currentTarget ? "true" : "false"));
          heroSearch();
        },
      }, label)));

    $("sentence-form").addEventListener("submit", (event) => { event.preventDefault(); heroSearch(); });
    $("sentence-input").addEventListener("input", () => {
      $("vibes").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", "false"));
    });
  }

  function heroSearch() {
    if (busy) return;
    const sentence = $("sentence-input").value.split(/\s+/).filter(Boolean).join(" ").slice(0, 300);
    if (sentence) {
      const found = parseSentence(sentence);
      fillForm({
        ...state,
        location: found.location ?? state.location,
        budget: found.budget ?? state.budget,
        cuisines: found.cuisines,
        extra: sentence,
      });
    }
    $("smart-picks").scrollIntoView({ behavior: scrollBehavior(), block: "start" });
    runSearch();
  }

  /** Keep the hero's area and budget in step with the search panel. */
  function syncHero() {
    $("hero-area").value = state.location;
    syncBudget();
  }

  function syncBudget() {
    form.querySelectorAll('input[name="budget"]').forEach((radio) => { radio.checked = radio.value === state.budget; });
    $("hero-budgets").querySelectorAll("button").forEach((pill) =>
      pill.setAttribute("aria-pressed", pill.dataset.budget === state.budget ? "true" : "false"));
  }

  // ---------- Form ----------

  function buildForm() {
    $("city-only").textContent = `${meta.city} only`;

    const tiles = meta.budgets.map((tier) =>
      h("label", { class: "bb-tile" },
        h("input", { type: "radio", name: "budget", value: tier.value }),
        h("span", { class: "bb-tile-label" }, tier.label),
        h("span", { class: "bb-tile-range" }, tier.range)));
    $("budget-tiles").replaceChildren(...tiles);
    $("budget-tiles").addEventListener("change", (event) => { state.budget = event.target.value; syncBudget(); });

    const area = $("area-input");
    combobox({
      input: area, list: $("area-list"), options: () => meta.locations, label: areaLabel,
      onPick: (value) => { state.location = value; area.value = areaLabel(value); syncHero(); },
    });
    area.addEventListener("blur", () => setTimeout(() => { area.value = areaLabel(state.location); }, 120));

    const cuisineInput = $("cuisine-input");
    combobox({
      input: cuisineInput, list: $("cuisine-list"), keepOpen: true,
      options: () => meta.cuisines.filter((c) => !state.cuisines.includes(c)),
      onPick: (value) => addCuisine(value),
    });
    cuisineInput.addEventListener("keydown", (event) => {
      if (event.key === "Backspace" && !cuisineInput.value && state.cuisines.length) {
        state.cuisines = state.cuisines.slice(0, -1);
        drawCuisines();
      }
    });

    $("rating").addEventListener("input", (event) => {
      state.minRating = Number(event.target.value);
      $("rating-value").textContent = state.minRating.toFixed(1);
    });
    $("include-unrated").addEventListener("change", (event) => { state.includeUnrated = event.target.checked; });
    $("extra").addEventListener("input", (event) => {
      state.extra = event.target.value;
      $("extra-count").textContent = `${state.extra.length} / 300`;
    });

    form.addEventListener("submit", (event) => { event.preventDefault(); runSearch(); });
    $("reset").addEventListener("click", () => {
      fillForm(DEFAULTS);
      $("sentence-input").value = "";
      $("vibes").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", "false"));
      showWelcome();
    });
    $("saved-link").addEventListener("click", () => {
      showSaved();
      $("smart-picks").scrollIntoView({ behavior: scrollBehavior(), block: "start" });
    });
  }

  function addCuisine(name) {
    if (state.cuisines.includes(name) || state.cuisines.length >= 20) return;
    state.cuisines = [...state.cuisines, name];
    drawCuisines();
  }

  function drawCuisines() {
    const chips = state.cuisines.map((name) =>
      h("span", { class: "bb-tag" }, name,
        h("button", {
          type: "button", "aria-label": `Remove ${name}`,
          onclick: () => { state.cuisines = state.cuisines.filter((c) => c !== name); drawCuisines(); },
        }, icon("close"))));
    $("cuisine-chips").replaceChildren(...chips);
    $("cuisine-input").placeholder = state.cuisines.length ? "Add another" : "Any cuisine";
    const offers = POPULAR_CUISINES.filter((c) => meta.cuisines.includes(c) && !state.cuisines.includes(c)).slice(0, 6);
    $("cuisine-suggest").replaceChildren(...offers.map((name) =>
      h("button", { type: "button", "aria-label": `Add ${name}`, onclick: () => addCuisine(name) }, `+ ${name}`)));
  }

  function fillForm(values) {
    state = { ...DEFAULTS, ...values, cuisines: [...(values.cuisines || [])] };
    $("area-input").value = areaLabel(state.location);
    drawCuisines();
    $("rating").value = String(state.minRating);
    $("rating-value").textContent = state.minRating.toFixed(1);
    $("include-unrated").checked = state.includeUnrated;
    $("extra").value = state.extra;
    $("extra-count").textContent = `${state.extra.length} / 300`;
    syncHero();
  }

  function setBusy(value) {
    busy = value;
    submit.disabled = value;
    $("reset").disabled = value;
    $("hero-submit").disabled = value;
    submit.replaceChildren(...(value
      ? [icon("progress", "bb-spinner"), "Searching…"]
      : ["Get recommendations"]));
  }

  // ---------- Results ----------

  function banner(text, kind = "info") {
    return h("div", { class: `bb-banner bb-banner-${kind}`, role: "note" }, icon(kind), h("p", {}, text));
  }

  function searchLine(prefs) {
    return h("p", { class: "bb-search" }, `Search: ${describeSearch(prefs)}`);
  }

  function ratingText(rating, votes) {
    if (rating === null) return ["Not yet rated"];
    return [
      h("span", { class: "bb-num", "data-decimals": "1" }, rating.toFixed(1)),
      " out of 5 (",
      h("span", { class: "bb-num" }, number(votes)),
      ` ${votes === 1 ? "vote" : "votes"})`,
    ];
  }

  function photoFor(item) {
    const kinds = item.cuisines.map((c) => c.toLowerCase());
    const has = (...names) => kinds.some((k) => names.some((n) => k.includes(n)));
    if (has("south indian", "andhra", "kerala", "chettinad", "biryani", "udupi", "mangalorean", "hyderabadi")) return PHOTOS.south;
    if (has("italian", "pizza", "continental", "european", "mediterranean", "cafe", "bakery")) return PHOTOS.italian;
    return PHOTOS.general;
  }

  function card(item, { savedView = false } = {}) {
    let badge = null;
    if (!savedView && item.unmet.length) badge = h("span", { class: "bb-near" }, `Near match: different ${item.unmet.join(" and ")}`);
    else if (!savedView && item.rank === 1) badge = h("span", { class: "bb-top" }, icon("star"), "Top pick");
    const place = [item.location, item.rest_type].filter(Boolean).join(" · ");
    const cost = item.cost_for_two === null
      ? ["Cost not available"]
      : [h("span", { class: "bb-sr" }, "₹"), `${number(item.cost_for_two)} estimated for two`];
    const why = item.ai_explanation
      ? [icon("sparkle", "bb-accent"), "Why it fits (AI)"]
      : [icon("database"), "From the restaurant data"];
    return h("article", { class: "bb-card bb-result" },
      h("div", { class: "bb-photo" },
        h("img", {
          src: photoFor(item), alt: "", loading: "lazy", width: "1200", height: "670",
          style: `object-position:${CROPS[(item.rank - 1) % CROPS.length]}`,
        }),
        h("span", { class: "bb-photo-tag" }, "Illustrative photo")),
      h("div", { class: "bb-result-body" },
        h("div", { class: "bb-card-head" },
          h("div", { class: "bb-name" }, h("span", { class: "bb-rank" }, item.rank), h("h3", {}, item.name)),
          h("div", { class: "bb-card-actions" }, badge, saveButton(item))),
        h("p", { class: "bb-meta" }, icon("location"), h("span", {}, place)),
        h("div", { class: "bb-chips" }, item.cuisines.map((c) => h("span", { class: "bb-chip" }, c))),
        h("div", { class: "bb-facts" },
          h("span", { class: "bb-fact" }, icon("star", "bb-accent"), h("span", {}, ...ratingText(item.rating, item.votes))),
          h("span", { class: "bb-fact bb-fact-muted" }, icon("rupee"), h("span", {}, ...cost))),
        h("div", { class: "bb-why" },
          h("div", { class: "bb-why-label" }, ...why),
          h("p", { class: "bb-text" }, item.explanation))));
  }

  function nearbyAreas(location) {
    const group = Object.keys(NEIGHBOURS).find((name) => location === name || location.startsWith(`${name} `));
    const list = (group ? NEIGHBOURS[group] : POPULAR_AREAS)
      .filter((area) => meta.locations.includes(area) && area !== location && area !== group);
    return { areas: list.slice(0, 6), near: Boolean(group) };
  }

  function nearbySection(prefs) {
    const { areas, near } = nearbyAreas(prefs.location);
    if (!areas.length) return null;
    const photos = [PHOTOS.general, PHOTOS.south, PHOTOS.italian];
    return h("section", { class: "bb-nearby", "aria-labelledby": "nearby-title" },
      h("div", {},
        h("h2", { class: "bb-nearby-title", id: "nearby-title" }, near ? "Nearby areas to explore" : "Popular areas to explore"),
        h("p", { class: "bb-nearby-note" }, near
          ? `The same search in neighbourhoods close to ${prefs.location}.`
          : "The same search in another well-loved neighbourhood.")),
      h("div", { class: "bb-strip" }, areas.map((area, index) =>
        h("button", {
          type: "button", class: "bb-area-card", "aria-label": `Run the same search in ${area}`,
          onclick: () => {
            fillForm({ ...state, location: area });
            $("smart-picks").scrollIntoView({ behavior: scrollBehavior(), block: "start" });
            runSearch();
          },
        },
          h("img", { src: photos[index % photos.length], alt: "", loading: "lazy", width: "1200", height: "670",
            style: `object-position:${CROPS[(index + 2) % CROPS.length]}` }),
          h("span", { class: "bb-area-card-body" },
            h("span", { class: "bb-area-name" }, area),
            h("span", { class: "bb-area-sub" }, `${capitalize(prefs.budget)} · ${prefs.cuisines.join(", ") || "Any cuisine"}`),
            h("span", { class: "bb-area-go" }, `Search ${area}`, icon("arrow")))))));
  }

  function setView(name, ...children) {
    results.dataset.view = name;
    results.replaceChildren(...children);
  }

  function showWelcome() {
    const steps = [
      ["sparkle", "Describe what you feel like in the search bar above."],
      ["location", "Or pick an area, a budget and cuisines in this panel."],
      ["restaurant", "The AI explains why each place fits. Save the ones you like."],
    ];
    setView("welcome", h("div", { class: "bb-welcome" },
      h("div", { class: "bb-intro" },
        h("div", { class: "bb-hero-icon" }, icon("restaurant")),
        h("h2", { class: "bb-intro-title" }, "Where shall we eat?"),
        h("p", { class: "bb-intro-text" }, "Pick your preferences and press Get recommendations."),
        h("ol", { class: "bb-steps" }, steps.map(([name, words]) => h("li", {}, icon(name, "bb-accent"), h("span", {}, words)))),
        h("p", { class: "bb-note" }, `Covers ${meta.city} only. Ratings and prices are a fixed snapshot, so check with the restaurant before you go.`))));
  }

  function showSaved() {
    if (!saved.length) {
      setView("saved", h("div", { class: "bb-welcome" },
        h("div", { class: "bb-intro" },
          h("div", { class: "bb-hero-icon" }, icon("bookmark")),
          h("h2", { class: "bb-intro-title", tabindex: "-1" }, "No saved places yet"),
          h("p", { class: "bb-intro-text" }, "Tap the bookmark on any restaurant to keep it here."),
          h("p", { class: "bb-note" }, "Saved places stay in this browser only."))));
      return afterResults();
    }
    setView("saved", h("div", { class: "bb-stack bb-stagger" },
      h("div", { class: "bb-results-head bb-anchor" },
        h("div", {},
          h("h2", { class: "bb-results-title", tabindex: "-1" }, `Saved places (${saved.length})`),
          h("p", { class: "bb-search" }, "Kept in this browser only.")),
        h("a", { class: "bb-edit", href: "#find-a-place" }, icon("tune"), "New search")),
      saved.map((item, index) => card({ ...item, rank: index + 1 }, { savedView: true }))));
    afterResults();
  }

  function showLoading(prefs) {
    const bone = (width, extra = "") => h("div", { class: "bb-bone", style: `width:${width};${extra}` });
    const skeleton = () => h("div", { class: "bb-card bb-skeleton" },
      h("div", { class: "bb-skeleton-photo" }),
      h("div", { class: "bb-skeleton-body" },
        h("div", { style: "display:flex;gap:12px;align-items:center" }, bone("36px", "height:36px;border-radius:9999px"), bone("12rem")),
        bone("16rem"), bone("100%"), bone("80%")));
    setView("loading", h("div", { class: "bb-stack bb-anchor", role: "status" },
      h("div", {},
        h("p", { class: "bb-loading-title" }, "Finding and comparing restaurants",
          h("span", { class: "bb-dots", "aria-hidden": "true" }, h("span", {}, "."), h("span", {}, "."), h("span", {}, "."))),
        searchLine(prefs)),
      skeleton(), skeleton(), skeleton()));
  }

  function showResults(prefs, body) {
    if (!body.recommendations.length) {
      const message = body.notices.map((n) => n.text).join(" ")
        || "No restaurants match these choices. Try a wider area, another budget or a lower rating.";
      setView("results", h("div", { class: "bb-stack bb-stagger" },
        searchLine(prefs),
        h("div", { class: "bb-card bb-empty bb-anchor" },
          h("div", { class: "bb-hero-icon bb-hero-muted" }, icon("search")),
          h("h2", { class: "bb-intro-title", tabindex: "-1" }, "No matches"),
          h("p", {}, message)),
        nearbySection(prefs)));
      return afterResults();
    }
    const count = body.recommendations.length;
    const order = ["relaxed", "unconfirmed", "fallback"];
    const notices = [...body.notices].sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind));
    setView("results", h("div", { class: "bb-stack bb-stagger" },
      h("div", { class: "bb-results-head bb-anchor" },
        h("div", {},
          h("h2", { class: "bb-results-title", tabindex: "-1" }, count === 1 ? "Your top pick" : `Your top ${count} picks`),
          searchLine(prefs)),
        h("a", { class: "bb-edit", href: "#find-a-place" }, icon("tune"), "Edit search")),
      notices.map((n) => banner(n.text, n.kind === "fallback" ? "warning" : "info")),
      body.summary ? h("div", { class: "bb-card bb-card-quiet" },
        h("h2", { class: "bb-card-title" }, h("span", { class: "bb-badge-icon" }, icon("sparkle")), "AI summary"),
        h("p", { class: "bb-text bb-text-muted" }, body.summary)) : null,
      body.recommendations.map((item) => card(item)),
      nearbySection(prefs)));
    afterResults();
  }

  function showError(prefs, message) {
    setView("error", h("div", { class: "bb-stack bb-stagger" },
      prefs ? searchLine(prefs) : null,
      h("div", { class: "bb-anchor" }, banner(message, "warning"))));
    afterResults();
  }

  /** Move focus to the new results, and on phones bring them into view. */
  function afterResults() {
    const heading = results.querySelector("[tabindex='-1']");
    heading?.focus({ preventScroll: true });
    if (PHONE.matches) {
      results.querySelector(".bb-anchor")?.scrollIntoView({ behavior: scrollBehavior(), block: "start" });
    }
  }

  async function runSearch() {
    if (busy) return;
    const prefs = { ...state, cuisines: [...state.cuisines], minRating: Math.round(state.minRating * 10) / 10 };
    setBusy(true);
    showLoading(prefs);
    if (PHONE.matches) afterResults();
    try {
      const { status, body } = await postSearch(prefs);
      if (status === 200) showResults(prefs, body);
      else if (status === 429) showError(prefs, "Too many searches right now. Please wait a minute and try again.");
      else if (status === 400 && typeof body.detail === "string") showError(prefs, body.detail);
      else if (status === 422) showError(prefs, "Please check your choices and try again.");
      else showError(prefs, "Something went wrong on our side. Please try again in a moment.");
    } catch {
      showError(prefs, "Could not reach the server. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  // ---------- Start ----------

  document.querySelectorAll("[data-icon]").forEach((slot) => slot.replaceChildren(icon(slot.dataset.icon)));
  drawSavedCount();

  async function start() {
    setBusy(true);
    try {
      await loadMeta();
    } catch {
      showError(null, "The restaurant data could not be loaded. Please refresh the page in a moment.");
      submit.replaceChildren("Unavailable");
      return;
    }
    buildHero();
    buildForm();
    fillForm(DEFAULTS);
    setBusy(false);
    showWelcome();
  }

  start();
})();
