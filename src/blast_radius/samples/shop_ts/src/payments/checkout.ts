import { Product } from "../api/products";
import { formatPrice } from "@lib/money";
import * as http from "@lib/http";

export class Checkout {
  private items: Product[] = [];
  add(p: Product) { this.items.push(p); }
  total(): number { return this.items.reduce((s, p) => s + p.cents, 0); }
  summary(): string { return `Total ${formatPrice(this.total())}`; }
  async pay(token: string) { return http.getJson(`/api/pay?token=${token}&amount=${this.total()}`); }
}
