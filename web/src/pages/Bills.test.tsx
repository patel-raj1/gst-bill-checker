import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { fakeApi, open } from "../test/helpers";

const row = { id: 7, status: "needs_review", sample: "wrong-total", supplier_name: "Sample Hardware Mart", bill_number: "SHM-0461", bill_date: "2026-12-12", total: "9064.00", errors: 1, warnings: 1 };

test("each bill shows its status and number of problems", async () => {
  fakeApi({ "GET /bills": { body: [row, { ...row, id: 8, supplier_name: "Test Kitchen Foods", status: "approved", errors: 0, warnings: 0 }, { ...row, id: 9, sample: null, supplier_name: null, status: "unreadable", errors: 0, warnings: 0 }] } });
  open("/bills");
  const first = (await screen.findByText("Sample Hardware Mart")).closest("tr")!;
  expect(within(first).getByText("2 problems")).toBeInTheDocument();
  expect(within(first).getByText("9,064.00")).toBeInTheDocument();
  expect(within(screen.getByText("Test Kitchen Foods").closest("tr")!).getByText("Approved")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Uploaded bill" })).toHaveAttribute("href", "/bills/9");
  expect(screen.getByText("Could not read")).toBeInTheDocument();
});

test("a long wait shows only the loader", async () => {
  vi.useFakeTimers();
  fakeApi({ "GET /bills": new Promise<never>(() => {}) });
  open("/bills");
  expect(screen.getByRole("status")).toHaveTextContent("Getting the bills");
  await act(() => vi.advanceTimersByTimeAsync(50_000));
  expect(screen.getByRole("status")).toHaveTextContent("Still loading");
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

test("a server that is still starting is tried again behind the loader", async () => {
  vi.useFakeTimers();
  let tries = 0;
  fakeApi({ "GET /bills": () => (++tries < 4 ? { status: 503 } : { body: [row] }) });
  open("/bills");
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(screen.getByRole("status")).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  await act(() => vi.advanceTimersByTimeAsync(6000));
  expect(screen.getByText("Sample Hardware Mart")).toBeInTheDocument();
});

test("the message comes only after about a minute of trying", async () => {
  vi.useFakeTimers();
  const calls = fakeApi({ "GET /bills": { status: 503 } });
  open("/bills");
  await act(() => vi.advanceTimersByTimeAsync(50_000));
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  await act(() => vi.advanceTimersByTimeAsync(10_000));
  expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong on the server");
  expect(calls.filter((c) => c.path === "/bills")).toHaveLength(9);
});

test("without a connection the message comes at once", async () => {
  vi.spyOn(navigator, "onLine", "get").mockReturnValue(false);
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  open("/bills");
  expect(await screen.findByRole("alert")).toHaveTextContent("Could not reach the server");
});

test("export is off until a bill is approved", async () => {
  fakeApi({ "GET /bills": { body: [row] } });
  open("/bills");
  await screen.findByText("Sample Hardware Mart");
  expect(screen.getByRole("button", { name: "Download Excel" })).toBeDisabled();
  expect(screen.getByText("Approve a bill to download it.")).toBeInTheDocument();
});

test("export is on after one approval", async () => {
  fakeApi({ "GET /bills": { body: [{ ...row, status: "approved" }] } });
  open("/bills");
  await screen.findByText("Sample Hardware Mart");
  expect(screen.getByRole("button", { name: "Download Excel" })).toBeEnabled();
});

test("a failed load offers another try", async () => {
  let fail = true;
  fakeApi({ "GET /bills": () => (fail ? { status: 500 } : { body: [row] }) });
  open("/bills");
  const again = await screen.findByRole("button", { name: "Try again" });
  fail = false;
  await userEvent.click(again);
  expect(await screen.findByText("Sample Hardware Mart")).toBeInTheDocument();
});
