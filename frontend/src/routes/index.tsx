import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  finishQuery,
  resetSession,
  startSession,
  stepWord,
  type AlternativeItem,
  type FinalResult,
  type StepResponse,
} from "@/lib/api";
import {
  buildFunnelFromFilters,
  filterCatalogue,
  hueForProduct,
  loadCatalogue,
  type BackendFilters,
  type GateState,
  type Product,
} from "@/lib/catalogue";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Anticipatory Commerce" },
      { name: "description", content: "The future of shopping starts before the search ends." },
    ],
  }),
  component: Index,
});

const DEMOS = [
  "I want black Pacevo running shoes size nine under four thousand",
  "black sneakers",
  "white sneakers",
  "black shoes chahiye",
  "red colour ka t-shirt",
  "black Strydo running shoes size 9 under 500",
];

type IntentChip = {
  key: string;
  cssClass: string;
  label: string;
  value: string;
};

function filtersToChips(filters: BackendFilters, candidates: string[]): IntentChip[] {
  const chips: IntentChip[] = [];
  if (filters.category) {
    chips.push({ key: "cat", cssClass: "c-category", label: "category", value: filters.category });
  } else if (candidates.length > 0) {
    chips.push({
      key: "cands",
      cssClass: "c-category",
      label: "category",
      value: candidates.join(" / "),
    });
  }
  if (filters.colour) {
    chips.push({ key: "col", cssClass: "c-colour", label: "colour", value: filters.colour });
  }
  if (filters.size) {
    chips.push({ key: "sz", cssClass: "c-size", label: "size", value: filters.size });
  }
  if (filters.brand) {
    chips.push({ key: "br", cssClass: "c-brand", label: "brand", value: filters.brand });
  }
  if (filters.min_price != null && filters.max_price != null) {
    chips.push({
      key: "pr",
      cssClass: "c-max_price",
      label: "budget",
      value: `₹${filters.min_price}–₹${filters.max_price}`,
    });
  } else if (filters.max_price != null) {
    chips.push({
      key: "maxp",
      cssClass: "c-max_price",
      label: "max price",
      value: `₹${filters.max_price}`,
    });
  } else if (filters.min_price != null) {
    chips.push({
      key: "minp",
      cssClass: "c-min_price",
      label: "min price",
      value: `₹${filters.min_price}`,
    });
  }
  return chips;
}

function Index() {
  const [cat, setCat] = useState<Product[]>([]);
  const [catError, setCatError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [filters, setFilters] = useState<BackendFilters>({});
  const [candidates, setCandidates] = useState<string[]>([]);
  const [committedProduct, setCommittedProduct] = useState<Product | null>(null);
  const [commitReasons, setCommitReasons] = useState<string[]>([]);
  const [finalResult, setFinalResult] = useState<FinalResult | null>(null);
  const [backendSearches, setBackendSearches] = useState(0);
  const [backendAction, setBackendAction] = useState("IDLE");
  const [apiError, setApiError] = useState<string | null>(null);
  const [selectedProduct, setSelectedProduct] = useState<{
    product: Product;
    diffs?: string[];
    isCommitted?: boolean;
  } | null>(null);

  const root = useRef<HTMLDivElement>(null);
  const sessionIdRef = useRef<string | null>(null);
  const sentWordsRef = useRef<string[]>([]);
  const lastDispatchedRef = useRef<string>("");
  const requestSeqRef = useRef<number>(0);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const queueRef = useRef<Promise<void>>(Promise.resolve());
  const filterOrderRef = useRef<string[]>([]);

  useEffect(() => {
    loadCatalogue()
      .then((items) => {
        setCat(items);
        setCatError(null);
      })
      .catch((err) => {
        setCatError(err instanceof Error ? err.message : "Failed to load catalogue");
      });
  }, []);

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const move = (e: PointerEvent) => {
      el.style.setProperty("--mx", String(e.clientX / innerWidth - 0.5));
      el.style.setProperty("--my", String(e.clientY / innerHeight - 0.5));
    };
    addEventListener("pointermove", move);
    const io = new IntersectionObserver(
      (es) => es.forEach((x) => x.isIntersecting && x.target.classList.add("in")),
      { threshold: 0.15 }
    );
    el.querySelectorAll(".reveal").forEach((n) => io.observe(n));
    return () => {
      removeEventListener("pointermove", move);
      io.disconnect();
    };
  }, []);

  const enqueue = (fn: () => Promise<void>) => {
    queueRef.current = queueRef.current.then(fn, fn);
    return queueRef.current;
  };

  const applyStepResponse = (data: StepResponse) => {
    setApiError(null);
    setFilters(data.filters || {});
    setCandidates(data.candidates || []);
    setBackendSearches(data.searches ?? 0);
    setBackendAction(data.action || (data.is_done ? "FINAL" : "WAIT"));

    if (data.final) {
      setFinalResult(data.final);
      if (data.final.status === "exact match" && data.final.selected_product) {
        setCommittedProduct(data.final.selected_product);
        setCommitReasons(data.commit_reasons || []);
      } else {
        setCommittedProduct(null);
        setCommitReasons([]);
      }
    } else {
      setFinalResult(null);
      if (data.commit_id && data.committed_product) {
        setCommittedProduct(data.committed_product);
        setCommitReasons(data.commit_reasons || []);
      } else {
        setCommittedProduct(null);
        setCommitReasons([]);
      }
    }
  };

  const clearBackendState = () => {
    setFilters({});
    setCandidates([]);
    setCommittedProduct(null);
    setCommitReasons([]);
    setFinalResult(null);
    setBackendSearches(0);
    setBackendAction("IDLE");
    setApiError(null);
    filterOrderRef.current = [];
  };

  const syncWords = async (words: string[], seq: number) => {
    if (seq !== requestSeqRef.current) return;

    if (words.length === 0) {
      lastDispatchedRef.current = "";
      if (sessionIdRef.current) {
        const oldSid = sessionIdRef.current;
        sessionIdRef.current = null;
        sentWordsRef.current = [];
        await resetSession(oldSid);
      }
      if (seq === requestSeqRef.current) clearBackendState();
      return;
    }

    const key = words.join(" ");
    if (key === lastDispatchedRef.current && sessionIdRef.current !== null) return;

    const isPrefix =
      sessionIdRef.current !== null &&
      sentWordsRef.current.length <= words.length &&
      sentWordsRef.current.every((w, i) => w === words[i]);

    try {
      if (!isPrefix) {
        if (sessionIdRef.current) {
          const oldSid = sessionIdRef.current;
          sessionIdRef.current = null;
          sentWordsRef.current = [];
          await resetSession(oldSid);
        }
        if (seq !== requestSeqRef.current) return;
        setCommittedProduct(null);
        setFinalResult(null);
        const started = await startSession("");
        if (seq !== requestSeqRef.current) return;
        sessionIdRef.current = started.session_id;
        sentWordsRef.current = [];
      }

      for (let i = sentWordsRef.current.length; i < words.length; i++) {
        if (seq !== requestSeqRef.current) return;
        const word = words[i];
        let stepData: StepResponse;
        try {
          stepData = await stepWord(sessionIdRef.current!, word, false);
        } catch (err) {
          // Handle expired session (404) by restarting and replaying cleanly
          const status = (err as Error & { status?: number }).status;
          if (status === 404) {
            const restarted = await startSession("");
            if (seq !== requestSeqRef.current) return;
            sessionIdRef.current = restarted.session_id;
            sentWordsRef.current = [];
            for (let j = 0; j <= i; j++) {
              stepData = await stepWord(sessionIdRef.current, words[j], false);
              if (seq !== requestSeqRef.current) return;
              sentWordsRef.current.push(words[j]);
            }
          } else {
            throw err;
          }
        }
        if (seq !== requestSeqRef.current) return;
        if (sentWordsRef.current.length === i) {
          sentWordsRef.current.push(word);
        }
        lastDispatchedRef.current = sentWordsRef.current.join(" ");
        applyStepResponse(stepData!);
      }
    } catch (err) {
      if (seq === requestSeqRef.current) {
        setApiError(err instanceof Error ? err.message : "Backend request failed");
      }
    }
  };

  const handleInputChange = (raw: string) => {
    setQ(raw);
    if (debounceRef.current) clearTimeout(debounceRef.current);

    const hasTrailingSpace = /\s$/.test(raw);
    const parts = raw.trim() ? raw.trim().split(/\s+/) : [];
    const completed = hasTrailingSpace ? parts : parts.slice(0, -1);
    const seq = ++requestSeqRef.current;

    if (parts.length === 0) {
      enqueue(() => syncWords([], seq));
      return;
    }

    if (completed.length > 0 && (hasTrailingSpace || completed.join(" ") !== lastDispatchedRef.current)) {
      enqueue(() => syncWords(completed, seq));
    }

    if (!hasTrailingSpace && parts.length > 0) {
      debounceRef.current = setTimeout(() => {
        const currentSeq = ++requestSeqRef.current;
        enqueue(() => syncWords(parts, currentSeq));
      }, 240);
    }
  };

  const handleFinish = (textToRun?: string) => {
    const text = (textToRun ?? q).trim();
    if (!text) return;
    if (debounceRef.current) clearTimeout(debounceRef.current);
    const seq = ++requestSeqRef.current;

    enqueue(async () => {
      if (seq !== requestSeqRef.current) return;
      try {
        const data = await finishQuery(sessionIdRef.current, text);
        if (seq !== requestSeqRef.current) return;
        if (data.session_id) sessionIdRef.current = data.session_id;
        sentWordsRef.current = data.words_so_far || text.split(/\s+/);
        lastDispatchedRef.current = sentWordsRef.current.join(" ");
        applyStepResponse(data);
      } catch (err) {
        if (seq === requestSeqRef.current) {
          setApiError(err instanceof Error ? err.message : "Failed to finish search");
        }
      }
    });
  };

  const handleReset = () => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    setQ("");
    const seq = ++requestSeqRef.current;
    enqueue(() => syncWords([], seq));
  };

  const chips = useMemo(() => filtersToChips(filters, candidates), [filters, candidates]);

  const { stages, results } = useMemo(() => {
    const out = buildFunnelFromFilters(cat, filters, candidates, filterOrderRef.current);
    filterOrderRef.current = out.stages.filter((s) => s.key !== "all").map((s) => s.key);
    return out;
  }, [cat, filters, candidates]);

  // Entailment Gate strictly reflects the backend agent state
  const gate: GateState = useMemo(() => {
    if (!q.trim()) return "IDLE";
    if (committedProduct) return "COMMIT";
    if (
      finalResult &&
      (finalResult.status === "no exact match" || finalResult.status === "not understood")
    ) {
      return "NO MATCH";
    }
    return "WAIT";
  }, [q, committedProduct, finalResult]);

  const alternatives: AlternativeItem[] = useMemo(() => {
    if (gate === "NO MATCH" && finalResult?.alternatives) {
      return finalResult.alternatives;
    }
    return [];
  }, [gate, finalResult]);

  const shownProducts = useMemo(() => {
    if (!q.trim()) return cat.slice(0, 24);
    if (gate === "COMMIT" && committedProduct) return [committedProduct];
    if (gate === "NO MATCH") return [];
    return results.slice(0, 24);
  }, [q, cat, gate, committedProduct, results]);

  const totalMatchesCount = !q.trim() ? cat.length : gate === "COMMIT" ? 1 : gate === "NO MATCH" ? 0 : results.length;

  return (
    <div ref={root} className="ac">
      <div className="trails" aria-hidden>
        <i />
        <i />
        <i />
        <i />
      </div>
      <div className="orb o1" aria-hidden />
      <div className="orb o2" aria-hidden />
      <div className="orb o3" aria-hidden />

      <header className="mx-auto flex max-w-7xl items-center justify-between px-6 py-6 text-xs tracking-[0.3em] uppercase">
        <span className="font-bold">
          Anticipatory<span className="text-acc-lime">/</span>Commerce
        </span>
        <a href="#search" className="opacity-70 hover:opacity-100">
          Try it ↓
        </a>
      </header>

      <section className="relative mx-auto max-w-7xl px-6 pt-10 pb-24">
        <p className="mb-6 font-mono text-xs uppercase tracking-[0.4em] text-acc-orange">
          Intent engine — {cat.length.toLocaleString()} real products
        </p>
        <h1 className="hero">
          <span style={{ ["--d" as string]: "0s" }}>The future</span>
          <span style={{ ["--d" as string]: ".12s" }} className="ml-[8vw]">
            of shopping <em>starts</em>
          </span>
          <span style={{ ["--d" as string]: ".24s" }}>before the</span>
          <span style={{ ["--d" as string]: ".36s" }} className="ml-[16vw] grad">
            search ends.
          </span>
        </h1>
      </section>

      <section id="search" className="reveal relative mx-auto max-w-7xl px-6 pb-16">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleFinish();
          }}
          className={`searchbox ${q ? "live" : ""}`}
        >
          <span className="font-mono text-acc-lime">›</span>
          <input
            aria-label="Search the catalogue"
            value={q}
            onChange={(e) => handleInputChange(e.target.value)}
            placeholder="Describe what you want… (e.g. black Pacevo running shoes size 9)"
          />
          <button type="submit" className="reset" style={{ borderColor: "var(--color-acc-orange)", color: "var(--color-acc-orange)" }}>
            Find
          </button>
          <button type="button" onClick={handleReset} className="reset">
            Reset
          </button>
        </form>

        {(apiError || catError) && (
          <p className="mt-3 font-mono text-xs text-acc-orange">
            {apiError || catError}
          </p>
        )}

        <div className="mt-5 flex flex-wrap gap-2">
          {DEMOS.map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => {
                setQ(d);
                handleFinish(d);
              }}
              className="demo"
            >
              {d}
            </button>
          ))}
        </div>

        <div className="mt-8 min-h-12 flex flex-wrap gap-3">
          <span className="self-center font-mono text-[10px] uppercase tracking-[0.3em] opacity-50">
            Detected intent
          </span>
          {chips.length === 0 && <span className="self-center text-sm opacity-40">— none yet</span>}
          {chips.map((it) => (
            <span key={it.key + it.value} className={`chip ${it.cssClass}`}>
              <b>{it.label}</b>
              {it.value}
            </span>
          ))}
        </div>
      </section>

      <section className="reveal relative mx-auto grid max-w-7xl gap-12 px-6 pb-24 lg:grid-cols-[1.3fr_1fr]">
        <div>
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-4">
            <h2 className="label mb-0!">Catalogue narrowing</h2>
            <span className="font-mono text-xs opacity-60">
              Candidate count: <b>{totalMatchesCount}</b> · Backend searches: <b>{backendSearches}</b>
            </span>
          </div>
          <div className="space-y-3">
            {stages.map((s, i) => (
              <div
                key={s.key}
                className="stage"
                style={{
                  width: `${cat.length > 0 ? Math.max(14, (s.count / cat.length) * 100) : 100}%`,
                  ["--h" as string]: 25 + i * 55,
                }}
              >
                <span className="truncate uppercase">
                  {s.key === "all" ? "catalogue" : `${s.label}: ${s.value}`}
                </span>
                <b>{s.count}</b>
              </div>
            ))}
          </div>
        </div>

        <div>
          <div className="mb-4 flex items-baseline justify-between gap-4">
            <h2 className="label mb-0!">Entailment gate</h2>
            <span className="font-mono text-xs opacity-50">{backendAction}</span>
          </div>
          <div key={gate} className={`gate g-${gate.replace(" ", "")}`}>
            <span className="text-[clamp(2.8rem,6.5vw,5.5rem)] leading-none font-black">{gate}</span>
            <p className="mt-4 text-sm opacity-85">
              {gate === "IDLE" && "Start typing to open the gate."}
              {gate === "WAIT" &&
                (finalResult?.follow_up
                  ? `${totalMatchesCount} matching products — ${finalResult.follow_up}`
                  : `${totalMatchesCount} candidate products remain — waiting for backend commitment.`)}
              {gate === "COMMIT" &&
                `Backend committed ${committedProduct?.product_id}: ${committedProduct?.title} (₹${committedProduct?.price}).`}
              {gate === "NO MATCH" &&
                (finalResult?.reason || "No product in the catalogue satisfies this intent.")}
            </p>
            {gate === "COMMIT" && commitReasons.length > 0 && (
              <ul className="mt-3 space-y-1 text-xs font-mono opacity-80">
                {commitReasons.map((r) => (
                  <li key={r}>✓ {r}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </section>

      <section className="reveal relative mx-auto max-w-7xl px-6 pb-32">
        <div className="mb-5 flex flex-wrap items-baseline justify-between gap-4">
          <h2 className="label mb-0!">
            {gate === "NO MATCH"
              ? `Closest alternatives · ${alternatives.length}`
              : q.trim()
                ? `Matching products · ${totalMatchesCount}${totalMatchesCount > shownProducts.length ? ` (showing ${shownProducts.length})` : ""}`
                : `Full catalogue · ${cat.length} (showing ${shownProducts.length})`}
          </h2>
        </div>

        <div className="products">
          {gate !== "NO MATCH" &&
            shownProducts.map((p, i) => (
              <article
                key={p.product_id}
                onClick={() => setSelectedProduct({ product: p, isCommitted: gate === "COMMIT" })}
                className={`prod cursor-pointer ${gate === "COMMIT" ? "commit" : ""}`}
                style={{ ["--hue" as string]: hueForProduct(p), ["--i" as string]: Math.min(i, 12) }}
              >
                <div className="art">
                  <span>{p.category}</span>
                </div>
                <div className="flex items-end justify-between gap-2 p-4">
                  <div className="min-w-0">
                    <p className="font-mono text-[10px] uppercase tracking-widest opacity-50">
                      {p.product_id} · {p.brand}
                    </p>
                    <h3 className="truncate text-lg font-bold">{p.title}</h3>
                    <p className="text-xs uppercase tracking-widest opacity-60">
                      {p.colour} · {p.size ? `Size ${p.size}` : "One Size"}
                    </p>
                  </div>
                  <b className="font-mono text-acc-lime shrink-0">₹{p.price}</b>
                </div>
              </article>
            ))}

          {gate === "NO MATCH" &&
            alternatives.map((alt, i) => (
              <article
                key={alt.product.product_id}
                onClick={() => setSelectedProduct({ product: alt.product, diffs: alt.diffs })}
                className="prod cursor-pointer"
                style={{ ["--hue" as string]: hueForProduct(alt.product), ["--i" as string]: i }}
              >
                <div className="art">
                  <span>{alt.product.category}</span>
                </div>
                <div className="p-4">
                  <div className="flex items-end justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-mono text-[10px] uppercase tracking-widest text-acc-orange">
                        Alternative — not an exact match
                      </p>
                      <h3 className="truncate text-lg font-bold">{alt.product.title}</h3>
                      <p className="text-xs uppercase tracking-widest opacity-60">
                        {alt.product.brand} · {alt.product.colour} ·{" "}
                        {alt.product.size ? `Size ${alt.product.size}` : "One Size"}
                      </p>
                    </div>
                    <b className="font-mono text-acc-lime shrink-0">₹{alt.product.price}</b>
                  </div>
                  {alt.diffs.length > 0 && (
                    <p className="mt-2 font-mono text-xs text-acc-orange">
                      Differs: {alt.diffs.join(", ")}
                    </p>
                  )}
                </div>
              </article>
            ))}

          {gate === "NO MATCH" && alternatives.length === 0 && (
            <p className="opacity-50">No matching products or alternatives found. Try adjusting your query.</p>
          )}
        </div>
      </section>

      {selectedProduct && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-md"
          onClick={() => setSelectedProduct(null)}
        >
          <div
            className="max-w-lg w-full border border-white/20 bg-[oklch(0.15_0.04_265)] p-6 text-white shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="font-mono text-xs uppercase tracking-widest text-acc-orange">
                  {selectedProduct.product.product_id} · {selectedProduct.product.brand} ·{" "}
                  {selectedProduct.product.category}
                </p>
                <h3 className="mt-1 text-2xl font-bold">{selectedProduct.product.title}</h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedProduct(null)}
                className="border border-white/20 px-2.5 py-1 font-mono text-xs uppercase hover:border-acc-lime hover:text-acc-lime"
              >
                Close
              </button>
            </div>
            <p className="mt-4 text-sm opacity-80">{selectedProduct.product.description}</p>
            <div className="mt-5 grid grid-cols-3 gap-3 border-t border-white/10 pt-4 font-mono text-xs">
              <div>
                <span className="block opacity-50">COLOUR</span>
                <span className="uppercase">{selectedProduct.product.colour}</span>
              </div>
              <div>
                <span className="block opacity-50">SIZE</span>
                <span>{selectedProduct.product.size || "One Size"}</span>
              </div>
              <div>
                <span className="block opacity-50">PRICE</span>
                <span className="text-base font-bold text-acc-lime">
                  ₹{selectedProduct.product.price}
                </span>
              </div>
            </div>
            {selectedProduct.diffs && selectedProduct.diffs.length > 0 && (
              <p className="mt-4 font-mono text-xs text-acc-orange">
                Differs from query: {selectedProduct.diffs.join(", ")}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
