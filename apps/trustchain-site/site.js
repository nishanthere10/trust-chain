const copyStatus = document.querySelector(".copy-status");
let statusTimer;

function announceCopy(message) {
  copyStatus.textContent = message;
  copyStatus.classList.add("is-visible");
  window.clearTimeout(statusTimer);
  statusTimer = window.setTimeout(() => copyStatus.classList.remove("is-visible"), 2200);
}

async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }

  const temporary = document.createElement("textarea");
  temporary.value = text;
  temporary.setAttribute("readonly", "");
  temporary.style.position = "fixed";
  temporary.style.opacity = "0";
  document.body.append(temporary);
  temporary.select();
  const copied = document.execCommand("copy");
  temporary.remove();
  if (!copied) throw new Error("Clipboard access is unavailable");
}

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const target = document.getElementById(button.dataset.copy);
    if (!target) {
      announceCopy("Code block was not found.");
      return;
    }

    try {
      await copyText(target.textContent);
      announceCopy("Code copied to clipboard.");
    } catch {
      announceCopy("Could not copy automatically. Select the code and copy it manually.");
    }
  });
});

document.querySelectorAll(".mobile-nav nav a").forEach((link) => {
  link.addEventListener("click", () => {
    link.closest("details").open = false;
  });
});

const TRACE_STEP_DETAILS = {
  evidence: {
    kicker: "step 01 · trace",
    meta: "trustchain.debug.v1 · redacted",
    summary:
      "Application-owned evidence items (core_ledger, payment_gateway, consent_ledger) are wrapped by explicit SDK spans without altering your app’s return values.",
  },
  decision: {
    kicker: "step 02 · decision",
    meta: "legacy_decision_trace_id · policy-gated",
    summary:
      "The caller correlates its signed decision record (conflict flags, confidence route, and deterministic policy gate) directly with the SDK trace.",
  },
  outcome: {
    kicker: "step 03 · outcome",
    meta: "outcome_events · signed",
    summary:
      "A separately signed outcome event records actual resolution against the predicted action without mutating the original decision block.",
  },
  audit: {
    kicker: "step 04 · audit",
    meta: "HMAC-SHA256 · verified chain",
    summary:
      "Beta-Binomial calibration updates strictly from HMAC-verified outcome events, detecting any post-capture tampering of stored records.",
  },
};

const stepButtons = Array.from(document.querySelectorAll("[data-trace-step]"));
const detailKind = document.getElementById("trace-detail-kind");
const detailMeta = document.getElementById("trace-detail-meta");
const detailText = document.getElementById("trace-detail-text");

function selectTraceStep(stepKey) {
  const detail = TRACE_STEP_DETAILS[stepKey];
  if (!detail || !detailKind || !detailMeta || !detailText) return;
  stepButtons.forEach((button) => {
    const active = button.dataset.traceStep === stepKey;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });
  detailKind.textContent = detail.kicker;
  detailMeta.textContent = detail.meta;
  detailText.textContent = detail.summary;
}

stepButtons.forEach((button, index) => {
  button.addEventListener("mouseenter", () => selectTraceStep(button.dataset.traceStep));
  button.addEventListener("click", () => selectTraceStep(button.dataset.traceStep));
  button.addEventListener("keydown", (event) => {
    let nextIndex = null;
    if (event.key === "ArrowDown" || event.key === "ArrowRight") {
      nextIndex = (index + 1) % stepButtons.length;
    } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
      nextIndex = (index - 1 + stepButtons.length) % stepButtons.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = stepButtons.length - 1;
    }
    if (nextIndex !== null) {
      event.preventDefault();
      const target = stepButtons[nextIndex];
      target.focus();
      selectTraceStep(target.dataset.traceStep);
    }
  });
});

// Recorded RBI chatbot trace preview — static replay of one captured run.
const RBI_STEP_DETAILS = {
  request: {
    kicker: "event 01 · application",
    meta: "app-measured · 842.829 ms",
    text: "Root span for the chat request. Pipeline duration and request duration are measured locally by the app; the trace itself was captured metadata-only and later HMAC-verified.",
  },
  bm25: {
    kicker: "event 02 · retrieval",
    meta: "app-measured · 32.718 ms",
    text: "Sparse keyword search over the public RBI corpus: 10 candidates in 32.718 ms using bm25s. Candidate counts come from the retrieval run, not an estimate.",
  },
  dense: {
    kicker: "event 03 · retrieval",
    meta: "skipped · disabled_by_configuration",
    text: "Dense embedding was disabled for this run, so the stage is recorded as skipped with its reason — never as a zero-duration success.",
  },
  rrf: {
    kicker: "event 04 · retrieval",
    meta: "app-measured · 0.073 ms",
    text: "Reciprocal-rank fusion merged 10 candidates in 0.073 ms. The fused list feeds the context assembler.",
  },
  rerank: {
    kicker: "event 05 · retrieval",
    meta: "skipped · disabled_by_configuration",
    text: "FlashRank reranking was disabled for this run and is recorded as skipped with its reason, keeping the measured stages distinct from the unmeasured ones.",
  },
  context: {
    kicker: "event 06 · retrieval",
    meta: "app-measured · 5 passages",
    text: "Five public RBI passages were assembled into the model context. Context precision stays unmeasured: no labeled relevance judgments exist for these queries.",
  },
  generation: {
    kicker: "event 07 · model",
    meta: "provider-reported · 642 / 88 tokens",
    text: "Model qwen/qwen3.8-27b (model provider: Groq) answered in 808.983 ms on one attempt. Token counts are provider-reported; the answer text is never stored in the trace.",
  },
};

const rbiStepButtons = Array.from(document.querySelectorAll("[data-rbi-step]"));
const rbiDetailKind = document.getElementById("rbi-detail-kind");
const rbiDetailMeta = document.getElementById("rbi-detail-meta");
const rbiDetailText = document.getElementById("rbi-detail-text");

function selectRbiStep(stepKey) {
  const detail = RBI_STEP_DETAILS[stepKey];
  if (!detail || !rbiDetailKind || !rbiDetailMeta || !rbiDetailText) return;
  rbiStepButtons.forEach((button) => {
    const active = button.dataset.rbiStep === stepKey;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });
  rbiDetailKind.textContent = detail.kicker;
  rbiDetailMeta.textContent = detail.meta;
  rbiDetailText.textContent = detail.text;
}

rbiStepButtons.forEach((button, index) => {
  button.addEventListener("mouseenter", () => selectRbiStep(button.dataset.rbiStep));
  button.addEventListener("click", () => selectRbiStep(button.dataset.rbiStep));
  button.addEventListener("keydown", (event) => {
    let nextIndex = null;
    if (event.key === "ArrowDown" || event.key === "ArrowRight") {
      nextIndex = (index + 1) % rbiStepButtons.length;
    } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
      nextIndex = (index - 1 + rbiStepButtons.length) % rbiStepButtons.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = rbiStepButtons.length - 1;
    }
    if (nextIndex !== null) {
      event.preventDefault();
      const target = rbiStepButtons[nextIndex];
      target.focus();
      selectRbiStep(target.dataset.rbiStep);
    }
  });
});
