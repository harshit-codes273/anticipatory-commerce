import { describe, it, expect } from "vitest";
import { buildFunnelFromFilters, filterCatalogue, type Product } from "@/lib/catalogue";

const SAMPLE: Product[] = [
  {
    product_id: "P0001",
    title: "Pacevo Runner",
    brand: "Pacevo",
    category: "running shoes",
    colour: "black",
    size: "9",
    price: 3500,
    description: "Cushioned running shoe.",
  },
  {
    product_id: "P0002",
    title: "Pacevo Runner",
    brand: "Pacevo",
    category: "running shoes",
    colour: "white",
    size: "9",
    price: 3500,
    description: "Cushioned running shoe.",
  },
  {
    product_id: "P0003",
    title: "Strydo Sandal",
    brand: "Strydo",
    category: "sandals",
    colour: "olive",
    size: "9",
    price: 900,
    description: "Outdoor sandal.",
  },
];

describe("real catalogue filtering and funnel", () => {
  it("filters using search.py exact case-insensitive semantics", () => {
    const res = filterCatalogue(SAMPLE, { category: "running shoes", colour: "black", max_price: 4000 });
    expect(res).toHaveLength(1);
    expect(res[0].product_id).toBe("P0001");
  });

  it("supports candidate categories for broad terms like shoes", () => {
    const res = filterCatalogue(SAMPLE, { size: "9" }, ["running shoes", "sneakers"]);
    expect(res).toHaveLength(2);
  });

  it("builds narrowing funnel stages from backend filters", () => {
    const { stages, results } = buildFunnelFromFilters(SAMPLE, {
      category: "running shoes",
      colour: "black",
    });
    expect(stages.map((s) => s.count)).toEqual([3, 2, 1]);
    expect(results).toHaveLength(1);
  });
});
