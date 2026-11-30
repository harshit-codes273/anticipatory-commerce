export type Product = {
  product_id: string;
  title: string;
  brand: string;
  category: string;
  colour: string;
  size: string;
  price: number;
  description: string;
};

export type BackendFilters = {
  category?: string | null;
  colour?: string | null;
  size?: string | null;
  brand?: string | null;
  max_price?: number | null;
  min_price?: number | null;
};

export type FunnelStage = {
  key: string;
  label: string;
  value: string;
  count: number;
};

export type GateState = "IDLE" | "WAIT" | "COMMIT" | "NO MATCH";

const CATEGORY_HUE: Record<string, number> = {
  "running shoes": 25,
  sneakers: 40,
  sandals: 55,
  shirts: 210,
  "t-shirts": 140,
  kurtas: 320,
  dresses: 300,
  hoodies: 240,
  jackets: 270,
  jeans: 225,
  "track pants": 195,
  backpacks: 260,
  caps: 85,
  watches: 48,
  wallets: 32,
  headphones: 285,
};

export function hueForProduct(p: Product): number {
  return CATEGORY_HUE[p.category.toLowerCase()] ?? 240;
}

/**
 * Filter catalogue using the exact case-insensitive semantics of Python `search.py`.
 */
export function filterCatalogue(
  products: Product[],
  filters: BackendFilters,
  candidates: string[] = []
): Product[] {
  const cat = filters.category?.toLowerCase() ?? null;
  const col = filters.colour?.toLowerCase() ?? null;
  const sz = filters.size?.toLowerCase() ?? null;
  const br = filters.brand?.toLowerCase() ?? null;
  const candSet = !cat && candidates.length > 0 ? new Set(candidates.map((c) => c.toLowerCase())) : null;

  return products.filter((p) => {
    if (cat && p.category.toLowerCase() !== cat) return false;
    if (candSet && !candSet.has(p.category.toLowerCase())) return false;
    if (col && p.colour.toLowerCase() !== col) return false;
    if (sz && p.size.toLowerCase() !== sz) return false;
    if (br && p.brand.toLowerCase() !== br) return false;
    if (filters.max_price != null && p.price > filters.max_price) return false;
    if (filters.min_price != null && p.price < filters.min_price) return false;
    return true;
  });
}

export function buildFunnelFromFilters(
  products: Product[],
  filters: BackendFilters,
  candidates: string[] = [],
  order: string[] = []
): { stages: FunnelStage[]; results: Product[] } {
  const presentKeys: string[] = [];
  if (filters.category) presentKeys.push("category");
  else if (candidates.length > 0) presentKeys.push("category_group");
  if (filters.colour) presentKeys.push("colour");
  if (filters.size) presentKeys.push("size");
  if (filters.brand) presentKeys.push("brand");
  if (filters.max_price != null || filters.min_price != null) presentKeys.push("price");

  const ordered = [
    ...order.filter((k) => presentKeys.includes(k)),
    ...presentKeys.filter((k) => !order.includes(k)),
  ];

  const stages: FunnelStage[] = [
    { key: "all", label: "catalogue", value: "all products", count: products.length },
  ];

  const cumulative: BackendFilters = {};
  let useCands: string[] = [];
  let current = products;

  for (const k of ordered) {
    let label = k;
    let value = "";
    if (k === "category_group") {
      useCands = candidates;
      label = "category";
      value = candidates.join(" / ");
    } else if (k === "category") {
      useCands = [];
      cumulative.category = filters.category;
      label = "category";
      value = filters.category ?? "";
    } else if (k === "price") {
      if (filters.max_price != null) cumulative.max_price = filters.max_price;
      if (filters.min_price != null) cumulative.min_price = filters.min_price;
      label = "budget";
      if (filters.min_price != null && filters.max_price != null) {
        value = `₹${filters.min_price}–₹${filters.max_price}`;
      } else if (filters.max_price != null) {
        value = `≤ ₹${filters.max_price}`;
      } else if (filters.min_price != null) {
        value = `≥ ₹${filters.min_price}`;
      }
    } else if (k === "colour") {
      cumulative.colour = filters.colour;
      label = "colour";
      value = filters.colour ?? "";
    } else if (k === "size") {
      cumulative.size = filters.size;
      label = "size";
      value = filters.size ?? "";
    } else if (k === "brand") {
      cumulative.brand = filters.brand;
      label = "brand";
      value = filters.brand ?? "";
    }

    current = filterCatalogue(products, cumulative, useCands);
    stages.push({ key: k, label, value, count: current.length });
  }

  return { stages, results: current };
}

export async function loadCatalogue(): Promise<Product[]> {
  const url = (import.meta.env["VITE_CATALOGUE_URL"] as string | undefined) || "/api/catalogue";
  const r = await fetch(url);
  if (!r.ok) {
    throw new Error(`Failed to load catalogue (${r.status})`);
  }
  const data = await r.json();
  return Array.isArray(data) ? (data as Product[]) : ((data.products ?? []) as Product[]);
}
