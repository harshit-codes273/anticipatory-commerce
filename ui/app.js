(function () {
  const FILTER_KEYS = ["category", "colour", "size", "brand", "max_price", "min_price"];

  const tabShop = document.getElementById("tab-shop");
  const tabHow = document.getElementById("tab-how");
  const viewShop = document.getElementById("view-shop");
  const viewHow = document.getElementById("view-how");
  const howOnlyEls = document.querySelectorAll(".how-only");

  const inputEl = document.getElementById("request-input");
  const playBtn = document.getElementById("btn-play");
  const stepBtn = document.getElementById("btn-step");
  const resetBtn = document.getElementById("btn-reset");
  const speedRange = document.getElementById("speed-range");
  const speedLabel = document.getElementById("speed-label");

  // Shop view elements
  const shopWordsEl = document.getElementById("shop-words");
  const shopDetailsBody = document.getElementById("shop-details-body");
  const shopWaitingEl = document.getElementById("shop-waiting");
  const shopEarlyBox = document.getElementById("shop-early-box");
  const shopStatusBox = document.getElementById("shop-status-box");
  const shopStatusMsg = document.getElementById("shop-status-msg");
  const shopTyposEl = document.getElementById("shop-typos");
  const shopAltsBox = document.getElementById("shop-alts-box");
  const shopAltsBody = document.getElementById("shop-alts-body");

  // How-it-works view elements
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

  let activeView = "shop";
  let sessionId = null;
  let startedText = "";
  let isPlaying = false;
  let isDone = false;
  let timerId = null;

  function setView(mode) {
    activeView = mode;
    if (mode === "shop") {
      tabShop.classList.add("active");
      tabHow.classList.remove("active");
      viewShop.classList.remove("hidden");
      viewHow.classList.add("hidden");
      howOnlyEls.forEach((el) => el.classList.add("hidden"));
      playBtn.textContent = isPlaying ? "Pause" : "Find";
    } else {
      tabHow.classList.add("active");
      tabShop.classList.remove("active");
      viewHow.classList.remove("hidden");
      viewShop.classList.add("hidden");
      howOnlyEls.forEach((el) => el.classList.remove("hidden"));
      playBtn.textContent = isPlaying ? "Pause" : "Play";
    }
  }

  tabShop.addEventListener("click", () => setView("shop"));
  tabHow.addEventListener("click", () => setView("how"));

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

  function renderShopDetails(filters) {
    shopDetailsBody.textContent = "";
    const rows = [
      ["Category", filters.category || "—"],
      ["Colour", filters.colour || "—"],
      ["Size", filters.size || "—"],
      ["Brand", filters.brand || "—"],
    ];
    let budgetText = "—";
    if (filters.min_price != null && filters.max_price != null) {
      budgetText = "Rs. " + filters.min_price + " to Rs. " + filters.max_price;
    } else if (filters.max_price != null) {
      budgetText = "Under Rs. " + filters.max_price;
    } else if (filters.min_price != null) {
      budgetText = "Over Rs. " + filters.min_price;
    }
    rows.push(["Budget", budgetText]);

    rows.forEach(([label, value]) => {
      const tr = document.createElement("tr");
      const tdK = document.createElement("td");
      tdK.textContent = label;
      const tdV = document.createElement("td");
      tdV.textContent = String(value);
      tr.appendChild(tdK);
      tr.appendChild(tdV);
      shopDetailsBody.appendChild(tr);
    });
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
    shopWordsEl.textContent = "—";
    howWordsEl.textContent = "—";
    renderShopDetails({});
    shopWaitingEl.textContent = "Press Find to start reading your request.";
    shopWaitingEl.classList.remove("hidden");
    shopEarlyBox.classList.add("hidden");
    shopEarlyBox.textContent = "";
    shopStatusBox.classList.add("hidden");
    shopTyposEl.classList.add("hidden");
    shopAltsBox.classList.add("hidden");
    shopAltsBody.textContent = "";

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
    shopWaitingEl.textContent = "Reading your request...";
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
    playBtn.textContent = activeView === "shop" ? "Find" : "Play";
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

    // Update Shop view
    shopWaitingEl.classList.add("hidden");
    shopStatusBox.classList.remove("hidden");

    if (finalData.status === "exact match" && finalData.selected_product) {
      shopEarlyBox.textContent = formatProductLine(finalData.selected_product);
      shopEarlyBox.classList.remove("hidden");
      shopStatusMsg.textContent = "";
    } else if (finalData.status === "several matches") {
      shopStatusMsg.textContent = finalData.follow_up || "Could you add one more detail?";
      if (finalData.selected_product) {
        shopEarlyBox.textContent = "One option: " + formatProductLine(finalData.selected_product);
        shopEarlyBox.classList.remove("hidden");
      }
    } else {
      shopEarlyBox.classList.add("hidden");
      shopStatusMsg.textContent = finalData.reason || "Could not find an exact match.";
    }

    if (finalData.typo_fixes && finalData.typo_fixes.length > 0) {
      shopTyposEl.textContent =
        "Corrected spelling: " +
        finalData.typo_fixes.map((pair) => pair[0] + " -> " + pair[1]).join(", ");
      shopTyposEl.classList.remove("hidden");
    }

    if (finalData.alternatives && finalData.alternatives.length > 0) {
      shopAltsBody.textContent = "";
      finalData.alternatives.forEach((alt) => {
        const p = alt.product;
        const tr = document.createElement("tr");
        [
          p.title + " (" + p.brand + ", " + p.colour + ", size " + (p.size || "One Size") + ")",
          "Rs. " + p.price,
          alt.diffs.join(", "),
        ].forEach((txt) => {
          const td = document.createElement("td");
          td.textContent = String(txt);
          tr.appendChild(td);
        });
        shopAltsBody.appendChild(tr);
      });
      shopAltsBox.classList.remove("hidden");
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

    const wordsJoined = data.words_so_far.join(" ");
    shopWordsEl.textContent = wordsJoined;
    howWordsEl.textContent = wordsJoined;
    renderShopDetails(data.filters);

    if (data.committed_product) {
      shopWaitingEl.classList.add("hidden");
      shopEarlyBox.textContent = formatProductLine(data.committed_product);
      shopEarlyBox.classList.remove("hidden");
    }

    liveActionEl.textContent = data.action;
    liveActionEl.className = "metric-val" + (data.commit_id ? " metric-commit" : "");
    liveConfEl.textContent = Number(data.confidence).toFixed(2);
    liveSearchesEl.textContent = String(data.searches);
    renderFilterTable(data.filters, data.corrected_fields);

    const tr = document.createElement("tr");
    if (data.commit_id) {
      tr.className = "row-commit";
    }
    const changedText = (data.changes && data.changes.length > 0) ? data.changes.join(", ") : "—";
    [data.step, data.word, changedText, data.action, data.searches].forEach((val) => {
      const td = document.createElement("td");
      td.textContent = String(val);
      tr.appendChild(td);
    });
    traceBody.appendChild(tr);
    traceBody.parentElement.parentElement.scrollTop = traceBody.parentElement.parentElement.scrollHeight;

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
  setView("shop");
})();
