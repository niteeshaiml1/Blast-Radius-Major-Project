import React from "react";
import { Checkout } from "../payments/checkout";
import ProductList from "./ProductList";

const checkout = new Checkout();

export function Cart() {
  return (<div><ProductList /><p>{checkout.summary()}</p><button onClick={() => checkout.pay("t")}>Pay</button></div>);
}
