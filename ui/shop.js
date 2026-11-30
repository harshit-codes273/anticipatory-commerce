(function () {
  const COLOUR_HEX = {
    beige: "#e6dcc8",
    black: "#1a1917",
    blue: "#355c7d",
    brown: "#6f4e37",
    gold: "#c9a227",
    green: "#2f6b47",
    grey: "#8a8d8f",
    maroon: "#6e2230",
    navy: "#1c2e4a",
    olive: "#5d6b3c",
    pink: "#d98a9c",
    red: "#a63429",
    silver: "#c4c7ca",
    tan: "#c29b6c",
    white: "#ffffff",
    yellow: "#e3bd33",
  };

  const CATEGORY_GLYPH = {
    "running shoes": "👟",
    "sneakers": "👟",
    "sandals": "🩴",
    "shirts": "👔",
    "t-shirts": "👕",
    "kurtas": "👘",
    "dresses": "👗",
    "hoodies": "🧥",
    "jackets": "🧥",
    "jeans": "👖",
    "track pants": "👖",
    "backpacks": "🎒",
    "caps": "🧢",
    "watches": "⌚",
    "wallets": "👛",
    "headphones": "🎧",
  };

  const formEl = document.getElementById("shop-form");
  const inputEl = document.getElementById("request-input");
  const clearBtn = document.getElementById("btn-clear");

  const funnelSummaryEl = document.getElementById("funnel-summary");
  const funnelTrackEl = document.getElementById("funnel-track");
  const funnelBarFillEl = document.getElementById("funnel-bar-fill");
  const gateBadgeEl = document.getElementById("gate-badge");
  const gateBadgeTextEl = document.getElementById("gate-badge-text");
  const explainerTotalEl = document.getElementById("explainer-total");

  const emptyEl = document.getElementById("shop-empty");
  const entryEl = document.getElementById("catalogue-entry");
  const entryVisualEl = document.getElementById("entry-visual");
  const entryBrandEl = document.getElementById("entry-brand");
  const entryCategoryEl = document.getElementById("entry-category");
  const entryEarlyEl = document.getElementById("entry-early-note");
  const entryTitleEl = document.getElementById("entry-title");
  const entryDescEl = document.getElementById("entry-desc");
  const entrySwatchEl = document.getElementById("entry-swatch");
  const entryColourEl = document.getElementById("entry-colour");
  const entrySizeEl = document.getElementById("entry-size");
  const entryPriceEl = document.getElementById("entry-price");
  const entryReasonsEl = document.getElementById("entry-reasons");

  const liveMatchesBox = document.getElementById("live-matches-box");
  const liveMatchesTitle = document.getElementById("live-matches-title");
  const liveMatchesHint = document.getElementById("live-matches-hint");
  const liveMatchesGrid = document.getElementById("live-matches-grid");

  const statusBox = document.getElementById("shop-status-box");
  const statusMsg = document.getElementById("shop-status-msg");
  const typosEl = document.getElementById("shop-typos");
  const altsBox = document.getElementById("shop-alts-box");
  const altsGrid = document.getElementById("shop-alts-grid");

  const understoodSection = document.getElementById("understood-section");
  const understoodChips = document.getElementById("understood-chips");

  let sessionId = null;
  let sentWords = [];
  let lastDispatchedKey = "";
  let requestSeq = 0;
  let debounceTimer = null;
  let queue = Promise.resolve();
  let totalCatalogueCount = 1074;

  function enqueue(fn) {
    queue = queue.then(fn, fn);
    return queue;
  }

  function capWord(s) {
    if (!s) return "";
    return s.charAt(0).toUpperCase() + s.slice(1);
  }

  function setProductVisual(el, product) {
    const hex = COLOUR_HEX[(product.colour || "").toLowerCase()] || "#d8d2c7";
    const glyph = CATEGORY_GLYPH[(product.category || "").toLowerCase()] || "🛍️";
    el.style.backgroundColor = hex === "#ffffff" ? "#f4f1ea" : hex + "22";
    el.style.borderColor = hex === "#ffffff" ? "#c8c2b6" : hex;
    el.textContent = glyph;
  }

  function renderUnderstoodChips(filters, candidates) {
    const f = filters || {};
    const labels = [];
    if (f.category) {
      labels.push(capWord(f.category));
    } else if (candidates && candidates.length > 0) {
      labels.push(candidates.map(capWord).join(" / "));
    }
    if (f.colour) labels.push(capWord(f.colour));
    if (f.size) labels.push("Size " + f.size);
    if (f.brand) labels.push(f.brand);
    if (f.min_price != null && f.max_price != null) {
      labels.push("Rs. " + f.min_price + " – " + f.max_price);
    } else if (f.max_price != null) {
      labels.push("Under Rs. " + f.max_price);
    } else if (f.min_price != null) {
      labels.push("Over Rs. " + f.min_price);
    }

    understoodChips.textContent = "";
    if (labels.length === 0) {
      understoodSection.classList.add("hidden");
      return;
    }
    labels.forEach((text) => {
      const span = document.createElement("span");
      span.className = "detail-chip";
      span.textContent = text;
      understoodChips.appendChild(span);
    });
    understoodSection.classList.remove("hidden");
  }

  function renderFunnel(funnel, gateStatus, matchingCount, totalCount) {
    const total = totalCount || totalCatalogueCount;
    totalCatalogueCount = total;
    if (explainerTotalEl) explainerTotalEl.textContent = total.toLocaleString();

    const stages =
      funnel && funnel.length > 0
        ? funnel
        : [{ key: "all", label: "Catalogue", value: "All products", count: total }];

    funnelTrackEl.textContent = "";
    stages.forEach((stage, idx) => {
      if (idx > 0) {
        const arrow = document.createElement("span");
        arrow.className = "funnel-arrow";
        arrow.setAttribute("aria-hidden", "true");
        arrow.textContent = "→";
        funnelTrackEl.appendChild(arrow);
      }
      const box = document.createElement("div");
      const isLast = idx === stages.length - 1;
      box.className = "funnel-stage" + (isLast ? " is-current" : "");
      if (isLast && gateStatus === "COMMIT") box.classList.add("is-commit");
      if (isLast && (gateStatus === "NO_MATCH" || gateStatus === "NOT_UNDERSTOOD")) {
        box.classList.add("is-zero");
      }

      const cnt = document.createElement("div");
      cnt.className = "funnel-count";
      cnt.textContent = String(stage.count);

      const tag = document.createElement("div");
      tag.className = "funnel-tag";
      tag.textContent = idx === 0 ? "All products" : stage.label + ": " + capWord(stage.value);

      box.appendChild(cnt);
      box.appendChild(tag);
      funnelTrackEl.appendChild(box);
    });

    const pct = total > 0 ? Math.max(matchingCount > 0 ? 4 : 0, Math.round((matchingCount / total) * 100)) : 100;
    funnelBarFillEl.style.width = pct + "%";

    gateBadgeEl.className = "gate-badge";
    if (gateStatus === "COMMIT") {
      gateBadgeEl.classList.add("gate-commit");
      gateBadgeTextEl.textContent = "COMMITTED · 1 MATCH";
      funnelSummaryEl.textContent = "Narrowed " + total.toLocaleString() + " → 1 unique product";
    } else if (gateStatus === "NO_MATCH") {
      gateBadgeEl.classList.add("gate-nomatch");
      gateBadgeTextEl.textContent = "NO MATCH · 0";
      funnelSummaryEl.textContent = "0 matching products — waiting for a change";
    } else if (gateStatus === "NOT_UNDERSTOOD") {
      gateBadgeEl.classList.add("gate-nomatch");
      gateBadgeTextEl.textContent = "CLARIFY";
      funnelSummaryEl.textContent = "Unrecognized constraint — gate held open";
    } else {
      gateBadgeEl.classList.add("gate-waiting");
      gateBadgeTextEl.textContent = "WAITING · " + matchingCount + " LEFT";
      funnelSummaryEl.textContent = matchingCount + " of " + total.toLocaleString() + " products still match";
    }
  }

  function renderCatalogueEntry(p, isEarly, reasons) {
    setProductVisual(entryVisualEl, p);
    entryBrandEl.textContent = p.brand;
    entryCategoryEl.textContent = capWord(p.category || "");
    entryTitleEl.textContent = p.title;
    entryDescEl.textContent = p.description || "";
    entryColourEl.textContent = capWord(p.colour);
    entrySwatchEl.style.backgroundColor = COLOUR_HEX[(p.colour || "").toLowerCase()] || "#d8d2c7";
    entrySizeEl.textContent = p.size ? "Size " + p.size : "One Size";
    entryPriceEl.textContent = "Rs. " + p.price;

    if (isEarly) {
      entryEarlyEl.classList.remove("hidden");
    } else {
      entryEarlyEl.classList.add("hidden");
    }

    entryReasonsEl.textContent = "";
    if (reasons && reasons.length > 0) {
      reasons.forEach((r) => {
        const li = document.createElement("li");
        li.textContent = r;
        entryReasonsEl.appendChild(li);
      });
      entryReasonsEl.classList.remove("hidden");
    } else {
      entryReasonsEl.classList.add("hidden");
    }

    entryEl.classList.remove("hidden");
  }

  function renderLiveMatches(matches, matchingCount) {
    liveMatchesGrid.textContent = "";
    if (!matches || matches.length === 0) {
      liveMatchesBox.classList.add("hidden");
      return;
    }

    liveMatchesTitle.textContent =
      matchingCount > matches.length
        ? "Top " + matches.length + " of " + matchingCount + " Matching Products"
        : matchingCount + " Matching Products";
    liveMatchesHint.textContent = "Multiple options remain — keep typing to narrow down to 1";

    matches.forEach((p) => {
      const card = document.createElement("article");
      card.className = "match-card";

      const top = document.createElement("div");
      top.className = "match-card-top";

      const vis = document.createElement("div");
      vis.className = "product-visual product-visual-sm";
      vis.setAttribute("aria-hidden", "true");
      setProductVisual(vis, p);

      const meta = document.createElement("div");
      meta.className = "match-meta";
      const brand = document.createElement("div");
      brand.className = "match-brand";
      brand.textContent = p.brand + " · " + capWord(p.category || "");
      const title = document.createElement("h3");
      title.className = "match-title";
      title.textContent = p.title;
      meta.appendChild(brand);
      meta.appendChild(title);

      top.appendChild(vis);
      top.appendChild(meta);

      const specs = document.createElement("div");
      specs.className = "match-specs";
      const sw = document.createElement("span");
      sw.className = "colour-swatch colour-swatch-sm";
      sw.style.backgroundColor = COLOUR_HEX[(p.colour || "").toLowerCase()] || "#d8d2c7";
      const spText = document.createElement("span");
      spText.textContent = capWord(p.colour) + " · " + (p.size ? "Size " + p.size : "One Size");
      const price = document.createElement("span");
      price.className = "match-price";
      price.textContent = "Rs. " + p.price;

      specs.appendChild(sw);
      specs.appendChild(spText);
      specs.appendChild(price);

      card.appendChild(top);
      card.appendChild(specs);
      liveMatchesGrid.appendChild(card);
    });

    liveMatchesBox.classList.remove("hidden");
  }

  function renderAlternatives(alts) {
    altsGrid.textContent = "";
    alts.forEach((alt) => {
      const p = alt.product;
      const card = document.createElement("article");
      card.className = "alt-card";

      const badge = document.createElement("div");
      badge.className = "alt-badge";
      badge.textContent = "not an exact match";

      const brand = document.createElement("div");
      brand.className = "alt-brand";
      brand.textContent = p.brand;

      const title = document.createElement("h3");
      title.className = "alt-title";
      title.textContent = p.title;

      const specs = document.createElement("div");
      specs.className = "alt-specs";

      const sw = document.createElement("span");
      sw.className = "colour-swatch colour-swatch-sm";
      sw.style.backgroundColor = COLOUR_HEX[(p.colour || "").toLowerCase()] || "#d8d2c7";
      specs.appendChild(sw);

      const spText = document.createElement("span");
      spText.textContent =
        capWord(p.colour) + " · " + (p.size ? "Size " + p.size : "One Size");
      specs.appendChild(spText);

      const price = document.createElement("div");
      price.className = "alt-price";
      price.textContent = "Rs. " + p.price;

      const diff = document.createElement("div");
      diff.className = "alt-diff";
      diff.textContent = alt.diffs.join(", ");

      card.appendChild(badge);
      card.appendChild(brand);
      card.appendChild(title);
      card.appendChild(specs);
      card.appendChild(price);
      card.appendChild(diff);
      altsGrid.appendChild(card);
    });
    altsBox.classList.remove("hidden");
  }

  function clearResult(showEmpty) {
    if (showEmpty) {
      emptyEl.classList.remove("hidden");
    } else {
      emptyEl.classList.add("hidden");
    }
    entryEl.classList.add("hidden");
    entryEarlyEl.classList.add("hidden");
    liveMatchesBox.classList.add("hidden");
    liveMatchesGrid.textContent = "";
    statusBox.classList.add("hidden");
    statusMsg.textContent = "";
    typosEl.classList.add("hidden");
    altsBox.classList.add("hidden");
    altsGrid.textContent = "";
  }

  function renderStepState(data, isFinal) {
    renderUnderstoodChips(data.filters, data.candidates);
    renderFunnel(data.funnel, data.gate_status, data.matching_count, data.total_count);
    clearResult(false);

    if (data.gate_status === "COMMIT" && data.committed_product) {
      const isEarly = !isFinal || (data.final && data.final.decided_when && data.final.decided_when.indexOf("committed at word") === 0);
      renderCatalogueEntry(data.committed_product, isEarly, data.commit_reasons);
    } else if (data.gate_status === "NO_MATCH") {
      const reason = data.no_match_reason || (data.final && data.final.reason) || "";
      statusMsg.textContent = reason
        ? "No exact match: " + reason
        : "No valid product matches all current constraints. Try adjusting colour, size, brand, or budget.";
      statusBox.classList.remove("hidden");
      const alts = (data.alternatives && data.alternatives.length > 0)
        ? data.alternatives
        : (data.final && data.final.alternatives) || [];
      if (alts.length > 0) renderAlternatives(alts);
    } else if (data.gate_status === "NOT_UNDERSTOOD") {
      const unk = data.unknown_words || [];
      if (unk.length > 0) {
        statusMsg.textContent =
          "Could not understand " + unk.map((w) => "'" + w + "'").join(", ") +
          ". Try mentioning a category (e.g. sneakers, t-shirt, kurta, watch), colour, size, brand, or budget.";
      } else {
        statusMsg.textContent = data.no_match_reason || "Please clarify your request.";
      }
      statusBox.classList.remove("hidden");
    } else {
      // WAITING
      if (data.matches && data.matches.length > 0) {
        renderLiveMatches(data.matches, data.matching_count);
      } else if (isFinal && data.final && data.final.follow_up) {
        statusMsg.textContent = data.final.follow_up;
        statusBox.classList.remove("hidden");
      } else {
        emptyEl.classList.remove("hidden");
      }
    }

    const typos = data.typo_fixes || (data.final && data.final.typo_fixes) || [];
    if (typos.length > 0) {
      typosEl.textContent =
        "Corrected spelling: " + typos.map((p) => p[0] + " → " + p[1]).join(", ");
      typosEl.classList.remove("hidden");
      statusBox.classList.remove("hidden");
    }
  }

  async function resetSession() {
    if (sessionId) {
      await fetch("/api/reset", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId }),
      });
    }
    sessionId = null;
    sentWords = [];
  }

  async function syncWords(words, seq) {
    if (seq !== requestSeq) return;
    if (words.length === 0) {
      lastDispatchedKey = "";
      await resetSession();
      clearResult(true);
      renderUnderstoodChips({}, []);
      renderFunnel([], "WAITING", totalCatalogueCount, totalCatalogueCount);
      return;
    }

    const key = words.join(" ");
    if (key === lastDispatchedKey && sessionId !== null) {
      return;
    }

    const isPrefix =
      sessionId !== null &&
      sentWords.length <= words.length &&
      sentWords.every((w, i) => w === words[i]);

    if (!isPrefix) {
      await resetSession();
      if (seq !== requestSeq) return;
      const res = await fetch("/api/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: "" }),
      });
      const data = await res.json();
      if (seq !== requestSeq) return;
      sessionId = data.session_id;
    }

    for (let i = sentWords.length; i < words.length; i++) {
      if (seq !== requestSeq) return;
      const word = words[i];
      const res = await fetch("/api/step", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sessionId,
          word: word,
          history: sentWords,
          is_last: false,
        }),
      });
      const stepData = await res.json();
      if (stepData.error || seq !== requestSeq) return;
      sentWords.push(word);
      lastDispatchedKey = sentWords.join(" ");
      renderStepState(stepData, false);
    }
  }

  function runFullSearch(text) {
    clearTimeout(debounceTimer);
    const seq = ++requestSeq;
    return enqueue(async () => {
      if (seq !== requestSeq) return;
      const res = await fetch("/api/finish", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, text: text }),
      });
      const data = await res.json();
      if (data.error || seq !== requestSeq) return;
      sessionId = data.session_id;
      sentWords = data.words_so_far || text.split(/\s+/);
      lastDispatchedKey = sentWords.join(" ");
      renderStepState(data, true);
    });
  }

  inputEl.addEventListener("input", () => {
    clearTimeout(debounceTimer);
    const raw = inputEl.value;
    const hasTrailingSpace = /\s$/.test(raw);
    const parts = raw.trim() ? raw.trim().split(/\s+/) : [];
    const completed = hasTrailingSpace ? parts : parts.slice(0, -1);

    const seq = ++requestSeq;

    // Immediately process all completed words (space-separated)
    if (completed.length === 0 && parts.length === 0) {
      enqueue(() => syncWords([], seq));
      return;
    }

    if (completed.length > 0 && (hasTrailingSpace || completed.join(" ") !== lastDispatchedKey)) {
      enqueue(() => syncWords(completed, seq));
    }

    // If the user pauses briefly on a word without a trailing space, process the full input too
    if (!hasTrailingSpace && parts.length > 0) {
      debounceTimer = setTimeout(() => {
        const currentSeq = ++requestSeq;
        enqueue(() => syncWords(parts, currentSeq));
      }, 220);
    }
  });

  formEl.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const text = inputEl.value.trim();
    if (!text) return;
    runFullSearch(text);
  });

  clearBtn.addEventListener("click", () => {
    clearTimeout(debounceTimer);
    inputEl.value = "";
    const seq = ++requestSeq;
    enqueue(() => syncWords([], seq)).then(() => inputEl.focus());
  });

  document.querySelectorAll(".sample-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const text = btn.getAttribute("data-text") || "";
      inputEl.value = text;
      runFullSearch(text);
    });
  });

  renderUnderstoodChips({}, []);
  renderFunnel([], "WAITING", totalCatalogueCount, totalCatalogueCount);
  clearResult(true);
})();
