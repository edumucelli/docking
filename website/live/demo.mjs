export function mountDemo(section) {
  const screen = section.querySelector("[data-demo-screen]");
  const preview = section.querySelector("[data-demo-preview]");
  const still = section.querySelector("[data-demo-still]");
  const gif = section.querySelector("[data-demo-gif]");
  const start = section.querySelector("[data-demo-start]");
  const reset = section.querySelector("[data-demo-reset]");
  const marquee = document.querySelector(".animate-marquee");
  let session;
  let visible = true;

  function updateMotion() {
    const state = section.dataset.demoState;
    still.media = visible && (state === "idle" || state === "unsupported") ? "not all" : "all";
    if (marquee) marquee.style.animationPlayState = visible && (state === "loading" || state === "ready") ? "paused" : "";
  }

  function show(state) {
    for (const message of section.querySelectorAll("[data-demo-message]")) {
      message.hidden = message.dataset.demoMessage !== state;
    }
    preview.classList.toggle("invisible", state === "ready");
    screen.classList.toggle("invisible", state !== "ready");
    const live = state !== "idle" && state !== "unsupported";
    gif.setAttribute("aria-pressed", String(!live));
    start.setAttribute("aria-pressed", String(live));
    reset.hidden = state !== "ready";
    section.dataset.demoState = state;
    updateMotion();
  }

  function stopSession() {
    const previous = session;
    session = undefined;
    previous?.abort();
    screen.replaceChildren();
  }

  async function launch() {
    stopSession();
    const next = new AbortController();
    session = next;
    show("loading");
    try {
      const { openDesktop } = await import("./desktop.mjs");
      await openDesktop(screen, next.signal, () => {
        if (session !== next || next.signal.aborted) return;
        next.abort();
        show("failed");
      });
      if (session !== next || next.signal.aborted) return;
      const canvas = screen.querySelector("canvas");
      canvas.tabIndex = 0;
      canvas.setAttribute("role", "application");
      canvas.setAttribute("aria-label", screen.getAttribute("aria-label"));
      canvas.setAttribute("aria-describedby", "docking-demo-help");
      show("ready");
    } catch (error) {
      if (session !== next || next.signal.aborted) return;
      console.warn("Docking demo:", error);
      next.abort();
      show("failed");
    }
  }

  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      updateMotion();
    }).observe(screen);
  }
  if (!isSecureContext || typeof globalThis.WebAssembly?.Suspending !== "function") {
    show("unsupported");
    return;
  }

  section.querySelector("[data-demo-modes]").hidden = false;
  gif.addEventListener("click", () => {
    stopSession();
    show("idle");
  });
  start.addEventListener("click", () => {
    if (section.dataset.demoState === "idle" || section.dataset.demoState === "failed") void launch();
  });
  reset.addEventListener("click", () => void launch());
  screen.addEventListener("keydown", (event) => {
    if (event.shiftKey && event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      reset.focus();
    }
  }, true);
  window.addEventListener("pagehide", (event) => {
    if (!event.persisted) session?.abort();
  });

  show("idle");
}
