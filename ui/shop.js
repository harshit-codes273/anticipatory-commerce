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

  const formEl = document.getElementById("shop-form");
  const inputEl = document.getElementById("request-input");
  const clearBtn = document.getElementById("btn-clear");

  const emptyEl = document.getElementById("shop-empty");
  const readingEl = document.getElementById("shop-reading");
  const entryEl = document.getElementById("catalogue-entry");
  const entryBrandEl = document.getElementById("entry-brand");
  const entryEarlyEl = document.getElementById("entry-early-note");
  const entryTitleEl = document.getElementById("entry-title");
  const entrySwatchEl = document.getElementById("entry-swatch");
  const entryColourEl = document.getElementById("entry-colour");
  const entrySizeEl = document.getElementById("entry-size");
  const entryPriceEl = document.getElementById("entry-price");

  const statusBox = document.getElementById("shop-status-box");
  const statusMsg = document.getElementById("shop-status-msg");
  const typosEl = document.getElementById("shop-typos");
  const altsBox = document.getElementById("shop-alts-box");
  const altsGrid = document.getElementById("shop-alts-grid");

  const understoodSection = document.getElementById("understood-section");
  const understoodChips = document.getElementById("understood-chips");

  let sessionId = null;
  let sentWords = [];
  let committedEarly = false;
  let queue = Promise.resolve();

  function enqueue(fn) {
    queue = queue.then(fn, fn);
    return queue;
  }

  function capWord(s) {
    if (!s) return "";
    return s.charAt(0).toUpperCase() + s.slice(1);
  }

  function renderUnderstoodChips(filters) {
    const f = filters || {};
    const labels = [];
    if (f.category) labels.push(capWord(f.category));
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

  function renderCatalogueEntry(p, isEarly) {
    entryBrandEl.textContent = p.brand;
    entryTitleEl.textContent = p.title;
    entryColourEl.textContent = capWord(p.colour);
    entrySwatchEl.style.backgroundColor = COLOUR_HEX[(p.colour || "").toLowerCase()] || "#d8d2c7";
    entrySizeEl.textContent = p.size ? "Size " + p.size : "One Size";
    entryPriceEl.textContent = "Rs. " + p.price;

    if (isEarly) {
      entryEarlyEl.classList.remove("hidden");
    } else {
      entryEarlyEl.classList.add("hidden");
    }
    entryEl.classList.remove("hidden");
  }

  function clearResult(showEmpty) {
    if (showEmpty) {
      emptyEl.classList.remove("hidden");
      readingEl.classList.add("hidden");
    } else {
      emptyEl.classList.add("hidden");
      readingEl.classList.remove("hidden");
    }
    entryEl.classList.add("hidden");
    entryEarlyEl.classList.add("hidden");
    statusBox.classList.add("hidden");
    statusMsg.textContent = "";
    typosEl.classList.add("hidden");
    altsBox.classList.add("hidden");
    altsGrid.textContent = "";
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
    committedEarly = false;
  }

  async function ensurePrefixSession(completedWords) {
    const isPrefix =
      sessionId !== null &&
      sentWords.length <= completedWords.length &&
      sentWords.every((w, i) => w === completedWords[i]);

    if (!isPrefix) {
      await resetSession();
      clearResult(completedWords.length === 0);
      renderUnderstoodChips({});
      if (completedWords.length === 0) return;

      const res = await fetch("/api/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: "" }),
      });
      const data = await res.json();
      sessionId = data.session_id;
    }

    for (let i = sentWords.length; i < completedWords.length; i++) {
      const word = completedWords[i];
      const res = await fetch("/api/step", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, word: word, is_last: false }),
      });
      const stepData = await res.json();
      if (stepData.error) break;
      sentWords.push(word);
      renderUnderstoodChips(stepData.filters);
      if (stepData.committed_product) {
        committedEarly = true;
        readingEl.classList.add("hidden");
        emptyEl.classList.add("hidden");
        renderCatalogueEntry(stepData.committed_product, true);
      }
    }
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

  function renderFinal(data) {
    renderUnderstoodChips(data.filters);
    const finalData = data.final;
    if (!finalData) return;

    emptyEl.classList.add("hidden");
    readingEl.classList.add("hidden");
    statusBox.classList.add("hidden");
    typosEl.classList.add("hidden");
    altsBox.classList.add("hidden");
    altsGrid.textContent = "";

    const wasEarly =
      committedEarly ||
      (finalData.decided_when && finalData.decided_when.indexOf("committed at word") === 0);

    if (finalData.status === "exact match" && finalData.selected_product) {
      renderCatalogueEntry(finalData.selected_product, wasEarly);
    } else if (finalData.status === "several matches") {
      entryEl.classList.add("hidden");
      statusMsg.textContent =
        "I found a few options that match. " + (finalData.follow_up || "");
      statusBox.classList.remove("hidden");
      if (finalData.selected_product) {
        renderCatalogueEntry(finalData.selected_product, false);
      }
    } else if (finalData.status === "not understood") {
      // Never show a product as matched for "not understood"
      entryEl.classList.add("hidden");
      const unk = finalData.unknown_words || [];
      const reason = finalData.reason || "";
      const catsMarker = "available categories: ";
      const catsIdx = reason.indexOf(catsMarker);
      const catsText = catsIdx >= 0 ? reason.slice(catsIdx + catsMarker.length) : "";

      if (unk.length > 0) {
        const quoted = unk.map((w) => "'" + w + "'").join(", ");
        const noun = unk.length === 1 ? "word " : "words ";
        let msg =
          "I did not understand the " +
          noun +
          quoted +
          ". Please say only what you want, for example: white sneakers under 3000.";
        if (catsText) {
          msg += " We carry: " + catsText + ".";
        }
        statusMsg.textContent = msg;
      } else if (catsText) {
        statusMsg.textContent =
          "Please tell me what kind of item you are looking for. We carry: " + catsText + ".";
      } else {
        statusMsg.textContent =
          "I did not understand your request. Please say only what you want, for example: white sneakers under 3000.";
      }
      statusBox.classList.remove("hidden");
    } else {
      // "no exact match": never show a product as matched
      entryEl.classList.add("hidden");
      const reason = finalData.reason || "";
      statusMsg.textContent = reason
        ? "I could not find an exact match: " + reason + "."
        : "I could not find an exact match. Please try changing one of your details.";
      statusBox.classList.remove("hidden");
    }

    if (finalData.typo_fixes && finalData.typo_fixes.length > 0) {
      typosEl.textContent =
        "Corrected spelling: " +
        finalData.typo_fixes.map((p) => p[0] + " -> " + p[1]).join(", ");
      typosEl.classList.remove("hidden");
      statusBox.classList.remove("hidden");
    }

    if (finalData.alternatives && finalData.alternatives.length > 0) {
      renderAlternatives(finalData.alternatives);
    }
  }

  function runFullSearch(text) {
    return enqueue(async () => {
      const res = await fetch("/api/finish", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, text: text }),
      });
      const data = await res.json();
      if (data.error) return;
      sessionId = data.session_id;
      sentWords = data.words_so_far || text.split(/\s+/);
      renderFinal(data);
    });
  }

  inputEl.addEventListener("input", () => {
    const raw = inputEl.value;
    const hasTrailingSpace = /\s$/.test(raw);
    const parts = raw.trim() ? raw.trim().split(/\s+/) : [];
    const completed = hasTrailingSpace ? parts : parts.slice(0, -1);

    enqueue(async () => {
      if (completed.length === 0) {
        await resetSession();
        clearResult(true);
        renderUnderstoodChips({});
        return;
      }
      if (!committedEarly) {
        emptyEl.classList.add("hidden");
        readingEl.classList.remove("hidden");
      }
      await ensurePrefixSession(completed);
    });
  });

  formEl.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const text = inputEl.value.trim();
    if (!text) return;
    runFullSearch(text);
  });

  clearBtn.addEventListener("click", () => {
    inputEl.value = "";
    enqueue(async () => {
      await resetSession();
      clearResult(true);
      renderUnderstoodChips({});
      inputEl.focus();
    });
  });

  document.querySelectorAll(".sample-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const text = btn.getAttribute("data-text") || "";
      inputEl.value = text;
      enqueue(async () => {
        await resetSession();
        clearResult(false);
        renderUnderstoodChips({});
      });
      runFullSearch(text);
    });
  });

  renderUnderstoodChips({});
  clearResult(true);
})();
