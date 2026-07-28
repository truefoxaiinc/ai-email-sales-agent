import { describe, expect, it } from "vitest";
import {
  validateCustomer,
  validateLogin,
  validatePrice,
  validateProduct,
  validateRegistration,
  validateReply,
} from "./validation";

describe("main form validation", () => {
  it("validates login", () => expect(validateLogin({ email: "bad", password: "" })).toHaveProperty("email"));
  it("validates registration", () => expect(validateRegistration({ organization_name: "", full_name: "", email: "bad", password: "short" })).toHaveProperty("organization_name"));
  it("validates customer creation", () => expect(validateCustomer({ company_name: "", customer_code: "" })).toHaveProperty("customer_code"));
  it("validates product creation", () => expect(validateProduct({ sku: "", name: "", unit: "" })).toHaveProperty("sku"));
  it("validates product prices", () => expect(validatePrice({ currency: "US", unit_price: "-1", minimum_quantity: 0, effective_from: "2026-07-27" })).toHaveProperty("unit_price"));
  it("validates manual email replies", () => expect(validateReply({ recipients: [], subject: "", text_body: "" })).toHaveProperty("recipients"));
});
