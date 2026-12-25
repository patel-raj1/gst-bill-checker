import { amount, day, plainNumber } from "./format";

test("amounts use Indian commas and never lose a paisa", () => {
  expect(amount("1234567.50")).toBe("12,34,567.50");
  expect(amount("99999999999.99")).toBe("99,99,99,99,999.99");
  expect(amount("-0.20")).toBe("-0.20");
  expect(amount("950.00")).toBe("950.00");
  expect(amount(null)).toBe("");
});

test("quantities and rates drop the empty decimals", () => {
  expect(plainNumber("50.000")).toBe("50");
  expect(plainNumber("1.250")).toBe("1.25");
  expect(plainNumber("100")).toBe("100");
  expect(plainNumber(null)).toBe("");
});

test("dates are shown day first", () => {
  expect(day("2026-12-09")).toBe("09-12-2026");
  expect(day(null)).toBe("");
});
