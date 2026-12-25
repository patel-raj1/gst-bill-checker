import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { vi } from "vitest";

import { makeQueryClient, routes } from "../app";
import type { Bill } from "../types";

type Answer = { status?: number; body?: unknown } | Promise<never>;
type Call = { method: string; path: string; body: unknown; token: string | null };

/** Answers fetch by "METHOD /path". A function answer is called each time. */
export function fakeApi(answers: Record<string, Answer | ((call: Call) => Answer)>) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const path = new URL(url).pathname.replace("/api", "");
      const headers = new Headers(init.headers);
      const call = {
        method: init.method ?? "GET",
        path,
        body: typeof init.body === "string" ? JSON.parse(init.body) : init.body,
        token: headers.get("X-Workspace"),
      };
      calls.push(call);
      const key = `${call.method} ${path}`;
      const found = answers[key] ?? (key === "POST /workspaces" ? { body: { token: "new-token" } } : undefined);
      if (!found) throw new TypeError(`no answer for ${key}`);
      const answer = await (typeof found === "function" ? found(call) : found);
      return new Response(JSON.stringify(answer.body ?? {}), { status: answer.status ?? 200, headers: { "Content-Type": "application/json" } });
    }),
  );
  return calls;
}

export function open(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(
    <QueryClientProvider client={makeQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

export function aBill(changes: Partial<Bill> = {}, data: Partial<Bill["data"]> = {}): Bill {
  return {
    id: 7,
    version: "v1",
    status: "needs_review",
    sample: "wrong-total",
    image_type: "image/png",
    approve_reason: null,
    problems: [],
    ...changes,
    data: {
      supplier_name: "Sample Hardware Mart",
      supplier_gstin: "24FGHIJ5678K1Z7",
      buyer_gstin: "24PQRST4321L1ZS",
      place_of_supply: "24",
      bill_number: "SHM-0461",
      bill_date: "2026-12-12",
      lines: [{ description: "Paint brush", hsn: "9603", quantity: "50.000", rate: "84.0000", discount: null, taxable: "4200.00", tax_rate: "18.00" }],
      taxable: "4200.00",
      cgst: "378.00",
      sgst: "378.00",
      igst: null,
      round_off: null,
      total: "5406.00",
      ...data,
    },
  };
}

export const totalProblem = { field: "total", level: "error" as const, message: "Total should be 4,956.00, the bill says 5,406.00" };
