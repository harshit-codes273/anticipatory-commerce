(function () {
  const FILTER_KEYS = ["category", "colour", "size", "brand", "max_price", "min_price"];

  const inputEl = document.getElementById("request-input");
  const playBtn = document.getElementById("btn-play");
  const stepBtn = document.getElementById("btn-step");
  const resetBtn = document.getElementById("btn-reset");
  const speedRange = document.getElementById("speed-range");
  const speedLabel = document.getElementById("speed-label");

  const howWordsEl = document.getElementById("how-words");
  const liveActionEl = document.getElementById("live-action");
  const liveConfEl = document.getElementById("live-conf");
  const liveSearchesEl = document.getElementById("live-searches");
  const filtersBody = document.getElementById("filters-body");
  const traceBody = document.getElementById("trace-body");
  const howFinalEmpty = document.getElementById("how-final-empty");
  const finalSection = document.getElementById("final-section");
  const finalStatusEl = document.getElementById("final-status");
  const finalWhenEl = document.getElementById("final-when");
  const finalMsgEl = document.getElementById("final-message");
  const finalTyposEl = document.getElementById("final-typos");
  const finalUnknownEl = document.getElementById("final-unknown");
  const selectedProductEl = document.getElementById("selected-product");
  const alternativesBox = document.getElementById("alternatives-box");
  const alternativesBody = document.getElementById("alternatives-body");

  let sessionId = null;
  let startedText = "";
  let isPlaying = false;
  let isDone = false;
  let timerId = null;

  function formatProductLine(p) {
    return (
      p.title +
      " — " +
      p.brand +
      ", " +
      p.colour +
      ", size " +
      (p.size || "One Size") +
      " · Rs. " +
      p.price
    );
  }

  function renderFilterTable(filters, correctedFields) {
    filtersBody.textContent = "";
    const correctedSet = new Set(correctedFields || []);
    FILTER_KEYS.forEach((key) => {
      const tr = document.createElement("tr");
      const tdKey = document.createElement("td");
      tdKey.textContent = key;
      const tdVal = document.createElement("td");
      const val = filters[key];
      tdVal.textContent = val !== undefined && val !== null ? String(val) : "—";
      if (correctedSet.has(key)) {
        const badge = document.createElement("span");
        badge.className = "badge-corrected";
        badge.textContent = "corrected";
        tdVal.appendChild(badge);
      }
      tr.appendChild(tdKey);
      tr.appendChild(tdVal);
      filtersBody.appendChild(tr);
    });
  }

  function clearUI() {
    howWordsEl.textContent = "—";
    liveActionEl.textContent = "—";
    liveActionEl.className = "metric-val";
    liveConfEl.textContent = "0.00";
    liveSearchesEl.textContent = "0";
    renderFilterTable({}, []);
    traceBody.textContent = "";
    howFinalEmpty.classList.remove("hidden");
    finalSection.classList.add("hidden");
    finalWhenEl.textContent = "";
    finalTyposEl.classList.add("hidden");
    finalUnknownEl.classList.add("hidden");
    selectedProductEl.classList.add("hidden");
    alternativesBox.classList.add("hidden");
    alternativesBody.textContent = "";
  }

  async function ensureSession() {
    const currentText = inputEl.value.trim();
    if (!currentText) return false;
    if (sessionId && currentText === startedText && !isDone) {
      return true;
    }
    await resetSession();
    const res = await fetch("/api/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: currentText }),
    });
    const data = await res.json();
    sessionId = data.session_id;
    startedText = currentText;
    isDone = false;
    return true;
  }

  async function resetSession() {
    stopPlaying();
    if (sessionId) {
      await fetch("/api/reset", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId }),
      });
    }
    sessionId = null;
    startedText = "";
    isDone = false;
    clearUI();
  }

  function stopPlaying() {
    isPlaying = false;
    if (timerId) {
      clearTimeout(timerId);
      timerId = null;
    }
    playBtn.textContent = "Play";
  }

  function renderFinal(finalData) {
    howFinalEmpty.classList.add("hidden");
    finalSection.classList.remove("hidden");
    finalStatusEl.textContent = finalData.status;
    const isGood = finalData.status === "exact match";
    finalStatusEl.className = "final-status-value " + (isGood ? "status-ok" : "status-warn");
    finalWhenEl.textContent = finalData.decided_when ? "(" + finalData.decided_when + ")" : "";

    if (finalData.status === "several matches") {
      finalMsgEl.textContent = finalData.follow_up || "";
    } else if (finalData.reason) {
      finalMsgEl.textContent = finalData.reason;
    } else {
      finalMsgEl.textContent = "All filters matched a single product.";
    }

    if (finalData.typo_fixes && finalData.typo_fixes.length > 0) {
      finalTyposEl.textContent =
        "Typo corrections: " +
        finalData.typo_fixes.map((pair) => pair[0] + " -> " + pair[1]).join(", ");
      finalTyposEl.classList.remove("hidden");
    }

    if (finalData.unknown_words && finalData.unknown_words.length > 0) {
      finalUnknownEl.textContent =
        "Words not understood: " + finalData.unknown_words.join(", ");
      finalUnknownEl.classList.remove("hidden");
    }

    if (finalData.selected_product) {
      const p = finalData.selected_product;
      const prefix = finalData.status === "several matches" ? "Top match so far: " : "Selected product: ";
      selectedProductEl.textContent = prefix + p.product_id + " — " + formatProductLine(p);
      selectedProductEl.classList.remove("hidden");
    }

    if (finalData.alternatives && finalData.alternatives.length > 0) {
      alternativesBody.textContent = "";
      finalData.alternatives.forEach((alt) => {
        const p = alt.product;
        const tr = document.createElement("tr");
        [p.product_id, p.title, p.size || "N/A", "Rs. " + p.price, alt.diffs.join(", ")].forEach(
          (cellText) => {
            const td = document.createElement("td");
            td.textContent = String(cellText);
            tr.appendChild(td);
          }
        );
        alternativesBody.appendChild(tr);
      });
      alternativesBox.classList.remove("hidden");
    }
  }

  async function doStep() {
    const ok = await ensureSession();
    if (!ok || isDone) {
      stopPlaying();
      return false;
    }

    const res = await fetch("/api/step", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId }),
    });
    const data = await res.json();
    if (data.error) {
      stopPlaying();
      return false;
    }

    howWordsEl.textContent = data.words_so_far.join(" ");
    liveActionEl.textContent = data.action;
    liveActionEl.className = "metric-val" + (data.commit_id ? " metric-commit" : "");
    liveConfEl.textContent = Number(data.confidence).toFixed(2);
    liveSearchesEl.textContent = String(data.searches);
    renderFilterTable(data.filters, data.corrected_fields);

    const tr = document.createElement("tr");
    if (data.commit_id) {
      tr.className = "row-commit";
    }
    const changedText = data.changes && data.changes.length > 0 ? data.changes.join(", ") : "—";
    [data.step, data.word, changedText, data.action, data.searches].forEach((val) => {
      const td = document.createElement("td");
      td.textContent = String(val);
      tr.appendChild(td);
    });
    traceBody.appendChild(tr);
    traceBody.parentElement.parentElement.scrollTop =
      traceBody.parentElement.parentElement.scrollHeight;

    if (data.is_done) {
      isDone = true;
      stopPlaying();
      if (data.final) {
        renderFinal(data.final);
      }
      return false;
    }
    return true;
  }

  async function playLoop() {
    if (!isPlaying) return;
    const more = await doStep();
    if (more && isPlaying) {
      timerId = setTimeout(playLoop, Number(speedRange.value));
    }
  }

  playBtn.addEventListener("click", async () => {
    if (isPlaying) {
      stopPlaying();
      return;
    }
    if (isDone) {
      await resetSession();
    }
    isPlaying = true;
    playBtn.textContent = "Pause";
    playLoop();
  });

  stepBtn.addEventListener("click", async () => {
    stopPlaying();
    if (isDone) {
      await resetSession();
    }
    await doStep();
  });

  resetBtn.addEventListener("click", () => {
    resetSession();
  });

  speedRange.addEventListener("input", () => {
    speedLabel.textContent = speedRange.value + " ms";
  });

  document.querySelectorAll(".sample-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      inputEl.value = btn.getAttribute("data-text") || "";
      await resetSession();
    });
  });

  clearUI();
})();
