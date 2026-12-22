/* bb-motion for the web version (public/). A copy of src/app/motion.js with the two
 * Streamlit-only selectors swapped for the web page's own: .st-key-bb-empty -> .bb-welcome
 * and .st-key-bb-examples -> .bb-examples. Keep the two files in step when changing either.
 *
 * The page redraws the results area on every search, so this installs once and watches
 * for new blocks: the welcome screen, the loading cards, the results and the no-match card.
 * Each block is animated once. A block drawn again with the same content is left alone.
 *
 * Visitors who ask their system for reduced motion get no animation at all: everything is
 * simply shown. The CSS in styles.css is the fallback if this script does not load.
 */
(() => {
  if (window.bbMotion) return;
  const { gsap, ScrollTrigger, SplitText } = window;
  if (!gsap || !ScrollTrigger || !SplitText) return;
  window.bbMotion = true;

  gsap.registerPlugin(ScrollTrigger, SplitText);
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (still.matches) return;
  document.documentElement.classList.add("bb-gsap");

  const EASE = "power3.out";
  const done = (el) => {
    if (el.dataset.bbDone) return true;
    el.dataset.bbDone = "1";
    return false;
  };

  // Finds the element that scrolls (the window on this page).
  function scrollerFor(el) {
    for (let node = el.parentElement; node && node !== document.body; node = node.parentElement) {
      const overflow = getComputedStyle(node).overflowY;
      if (overflow === "auto" || overflow === "scroll") return node;
    }
    return window;
  }

  function splitWords(el, delay = 0) {
    const split = SplitText.create(el, { type: "words", mask: "words" });
    return gsap.from(split.words, {
      yPercent: 110, duration: 0.6, ease: EASE, stagger: 0.05, delay,
      onComplete: () => split.revert(),
    });
  }

  // Ratings and votes count up to their real value, then show the exact original text.
  function countUp(el) {
    const final = el.textContent;
    const end = parseFloat(final.replace(/,/g, ""));
    if (!isFinite(end)) return;
    const decimals = Number(el.dataset.decimals || 0);
    const format = new Intl.NumberFormat("en-US", {
      minimumFractionDigits: decimals, maximumFractionDigits: decimals,
    });
    const value = { n: 0 };
    gsap.to(value, {
      n: end, duration: 0.9, ease: "power2.out",
      onUpdate: () => { el.textContent = format.format(value.n); },
      onComplete: () => { el.textContent = final; },
    });
  }

  function revealCard(card, delay) {
    const tl = gsap.timeline({ delay });
    tl.to(card, { autoAlpha: 1, y: 0, duration: 0.55, ease: EASE })
      .from(card.querySelector(".bb-rank"),
        { scale: 0, rotation: -90, duration: 0.5, ease: "back.out(2)" }, 0.1)
      .from(card.querySelectorAll(".bb-near, .bb-top"),
        { autoAlpha: 0, x: 12, duration: 0.4, ease: EASE }, 0.2)
      .from(card.querySelectorAll(".bb-chip"),
        { autoAlpha: 0, y: 8, duration: 0.35, ease: EASE, stagger: 0.04 }, 0.2)
      .add(() => card.querySelectorAll(".bb-num").forEach(countUp), 0.25)
      .from(card.querySelector(".bb-why"), { autoAlpha: 0, duration: 0.5 }, 0.35);
  }

  function animateResults(stack) {
    if (done(stack)) return;
    const title = stack.querySelector(".bb-results-title");
    const cards = [...stack.querySelectorAll(".bb-result")];

    if (title) splitWords(title);
    gsap.from(stack.querySelectorAll(".bb-search, .bb-edit, .bb-banner, .bb-card-quiet"), {
      autoAlpha: 0, y: 16, duration: 0.5, ease: EASE, stagger: 0.08, delay: 0.1,
    });

    // Cards on screen come in one after another; the rest as they are scrolled into view.
    gsap.set(cards, { autoAlpha: 0, y: 28 });
    ScrollTrigger.batch(cards, {
      scroller: scrollerFor(stack),
      start: "top 92%",
      once: true,
      onEnter: (batch) => batch.forEach((card, i) => revealCard(card, 0.2 + i * 0.12)),
    });
    // Safety net: never leave a card hidden if scrolling cannot be measured.
    setTimeout(() => ScrollTrigger.refresh(), 600);
  }

  function animateWelcome(intro) {
    if (done(intro)) return;
    const icon = intro.querySelector(".bb-hero-icon");
    const tl = gsap.timeline();
    tl.from(icon, { scale: 0, rotation: -25, duration: 0.7, ease: "back.out(1.8)" });
    const title = intro.querySelector(".bb-intro-title");
    if (title) {
      const split = SplitText.create(title, { type: "chars" });
      tl.from(split.chars, {
        autoAlpha: 0, y: 14, rotationX: -60, duration: 0.5, ease: EASE, stagger: 0.025,
        onComplete: () => split.revert(),
      }, 0.2);
    }
    tl.from(intro.querySelector(".bb-intro-text"), { autoAlpha: 0, y: 10, duration: 0.45 }, 0.45)
      .from(intro.querySelectorAll(".bb-steps li"),
        { autoAlpha: 0, x: -16, duration: 0.45, ease: EASE, stagger: 0.1 }, 0.55)
      .from(intro.querySelector(".bb-note"), { autoAlpha: 0, duration: 0.5 }, 0.85);
    gsap.to(icon, { y: -5, duration: 1.8, ease: "sine.inOut", yoyo: true, repeat: -1, delay: 0.8 });
  }

  function animateExamples(box) {
    if (done(box)) return;
    const label = box.closest(".bb-welcome")?.querySelector(".bb-try");
    gsap.from([label, ...box.querySelectorAll("button")].filter(Boolean), {
      autoAlpha: 0, y: 12, scale: 0.92, duration: 0.45, ease: "back.out(1.6)", stagger: 0.08,
      delay: 0.9,
    });
  }

  function animateLoading(block) {
    if (done(block)) return;
    gsap.from(block.querySelectorAll(".bb-skeleton"), {
      autoAlpha: 0, y: 20, duration: 0.45, ease: EASE, stagger: 0.1,
    });
  }

  function animateNoMatch(card) {
    if (done(card)) return;
    gsap.from(card, { autoAlpha: 0, y: 16, duration: 0.5, ease: EASE });
    gsap.fromTo(card.querySelector(".bb-hero-icon"), { x: 0 }, {
      keyframes: { x: [0, -8, 8, -5, 5, 0] }, duration: 0.6, ease: "power1.inOut", delay: 0.35,
    });
  }

  const RULES = [
    [".bb-stagger", animateResults],
    [".bb-intro", animateWelcome],
    [".bb-examples", animateExamples],
    [".bb-stack[role=status]", animateLoading],
    [".bb-empty", animateNoMatch],
  ];

  function scan() {
    for (const [selector, run] of RULES) {
      document.querySelectorAll(selector).forEach((el) => {
        try { run(el); } catch (error) { console.warn("bb-motion:", error); }
      });
    }
  }

  // Runs before the browser paints new content, so nothing flashes before it animates.
  // Many changes in one moment lead to one scan.
  let queued = false;
  new MutationObserver(() => {
    if (queued) return;
    queued = true;
    queueMicrotask(() => { queued = false; scan(); });
  }).observe(document.body, { childList: true, subtree: true });
  scan();
})();
