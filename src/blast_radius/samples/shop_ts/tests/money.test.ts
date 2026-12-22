import { applyDiscount, formatPrice } from "../src/lib/money";

test("discount", () => { expect(applyDiscount(1000, 10)).toBe(900); });
test("format", () => { expect(formatPrice(1234)).toBe("$12.34"); });
