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

test("a sleeping server is explained after 3 seconds", async () => {
  vi.useFakeTimers();
  fakeApi({ "GET /bills": new Promise<never>(() => {}) });
  open("/bills");
  const words = "Waking up the free server. This can take up to a minute.";
  expect(screen.queryByText(words)).not.toBeInTheDocument();
  await act(() => vi.advanceTimersByTimeAsync(3100));
  expect(screen.getByText(words)).toBeInTheDocument();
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
