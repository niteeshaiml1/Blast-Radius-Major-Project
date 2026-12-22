import React, { useEffect, useState } from "react";
import { listProducts, Product } from "@/api/products";
import { formatPrice } from "@lib/money";

export default function ProductList() {
  const [items, setItems] = useState<Product[]>([]);
  useEffect(() => { listProducts().then(setItems); }, []);
  return <ul>{items.map((p) => <li key={p.id}>{p.name} {formatPrice(p.cents)}</li>)}</ul>;
}
