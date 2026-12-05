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
    meta: "decision_trace_id · policy-gated",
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
