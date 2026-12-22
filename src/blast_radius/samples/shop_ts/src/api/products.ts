import { getJson } from "@lib/http";
import { applyDiscount } from "@lib/money";

export interface Product { id: string; name: string; cents: number }

export async function listProducts(): Promise<Product[]> {
  const items = await getJson<Product[]>("/api/products");
  return items.map((p) => ({ ...p, cents: applyDiscount(p.cents, 10) }));
}
