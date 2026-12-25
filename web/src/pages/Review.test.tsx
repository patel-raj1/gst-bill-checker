import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { aBill, fakeApi, open, totalProblem } from "../test/helpers";

const withImage = (rest: Parameters<typeof fakeApi>[0]) => fakeApi({ "GET /bills/7/image": {}, "GET /bills": { body: [] }, ...rest });

async function edit(value: string) {
  const total = await screen.findByLabelText("Total");
  await userEvent.clear(total);
  await userEvent.type(total, value);
}

test("a problem is shown beside its own field and read out with it", async () => {
  withImage({ "GET /bills/7": { body: aBill({ problems: [totalProblem] }) } });
  open("/bills/7");
  const total = await screen.findByLabelText("Total");
  expect(total).toHaveValue("5,406.00");
  expect(total).toHaveAccessibleDescription(totalProblem.message);
  expect(total).toHaveAttribute("aria-invalid", "true");
  expect(screen.getByLabelText("CGST")).not.toHaveAttribute("aria-invalid", "true");
});

test("a correction is saved and clears the problem without a reload", async () => {
  const calls = withImage({
    "GET /bills/7": { body: aBill({ problems: [totalProblem] }) },
    "PATCH /bills/7": { body: aBill({}, { total: "4956.00" }) },
  });
  open("/bills/7");
  const total = await screen.findByLabelText("Total");
  await userEvent.clear(total);
  await userEvent.type(total, "4,956{Enter}");
  await waitFor(() => expect(screen.queryByText(totalProblem.message)).not.toBeInTheDocument());
  expect(calls.find((c) => c.method === "PATCH")!.body).toEqual({ changes: { total: "4,956" } });
  expect(total).toHaveValue("4,956.00");
});

test("a refused value keeps what was typed and says why", async () => {
  withImage({
    "GET /bills/7": { body: aBill() },
    "PATCH /bills/7": { status: 422, body: { detail: { field: "total", message: "Type a number, for example 1,250.50" } } },
  });
  open("/bills/7");
  const total = await screen.findByLabelText("Total");
  await userEvent.clear(total);
  await userEvent.type(total, "abc{Enter}");
  expect(await screen.findByText("Type a number, for example 1,250.50")).toBeInTheDocument();
  expect(total).toHaveValue("abc");
});

test("leaving a field unchanged saves nothing", async () => {
  const calls = withImage({ "GET /bills/7": { body: aBill() } });
  open("/bills/7");
  await userEvent.click(await screen.findByLabelText("Total"));
  await userEvent.tab();
  expect(calls.some((c) => c.method === "PATCH")).toBe(false);
});

test("approving with an error asks for a reason", async () => {
  const calls = withImage({
    "GET /bills/7": { body: aBill({ problems: [totalProblem] }) },
    "POST /bills/7/approve": { body: aBill({ status: "approved", approve_reason: "Supplier confirmed", problems: [totalProblem] }) },
  });
  open("/bills/7");
  await userEvent.click(await screen.findByRole("button", { name: "Approve" }));
  expect(calls.some((c) => c.path.endsWith("/approve"))).toBe(false);
  await userEvent.type(screen.getByLabelText(/Why approve it with a problem/), "Supplier confirmed");
  await userEvent.click(screen.getByRole("button", { name: "Approve anyway" }));
  expect(await screen.findByText("Approved")).toBeInTheDocument();
  expect(calls.find((c) => c.path.endsWith("/approve"))!.body).toEqual({ reason: "Supplier confirmed" });
  expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
});

test("approve waits for a correction that is still being saved", async () => {
  let finish = () => {};
  const saved = new Promise<{ body: unknown }>((done) => (finish = () => done({ body: aBill({}, { total: "4956.00" }) })));
  const calls = withImage({
    "GET /bills/7": { body: aBill() },
    "PATCH /bills/7": () => saved as Promise<never>,
    "POST /bills/7/approve": { body: aBill({ status: "approved" }) },
  });
  open("/bills/7");
  await edit("4,956");
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  expect(calls.some((c) => c.path.endsWith("/approve"))).toBe(false);
  finish();
  expect(await screen.findByText("Approved")).toBeInTheDocument();
});

test("a correction that brings a new error stops the approval and asks for a reason", async () => {
  const calls = withImage({ "GET /bills/7": { body: aBill() }, "PATCH /bills/7": { body: aBill({ problems: [totalProblem] }, { total: "1.00" }) } });
  open("/bills/7");
  await edit("1");
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  expect(await screen.findByLabelText(/Why approve it with a problem/)).toBeInTheDocument();
  expect(calls.some((c) => c.path.endsWith("/approve"))).toBe(false);
});

test("a bill cannot be approved while a typed value was refused", async () => {
  const calls = withImage({
    "GET /bills/7": { body: aBill() },
    "PATCH /bills/7": { status: 422, body: { detail: { field: "total", message: "Type a number" } } },
    "POST /bills/7/approve": { body: aBill({ status: "approved" }) },
  });
  open("/bills/7");
  await edit("abc");
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  expect(await screen.findByText("Your change to the total is not saved. Correct it, or press Escape in the field to undo it.")).toBeInTheDocument();
  expect(calls.some((c) => c.path.endsWith("/approve"))).toBe(false);
  await userEvent.type(screen.getByLabelText("Total"), "{Escape}");
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  expect(await screen.findByText("Approved")).toBeInTheDocument();
});

test("typing more while a value is being saved is kept", async () => {
  let finish = () => {};
  const saved = new Promise<{ body: unknown }>((done) => (finish = () => done({ body: aBill({}, { supplier_name: "First" }) })));
  withImage({ "GET /bills/7": { body: aBill() }, "PATCH /bills/7": () => saved as Promise<never> });
  open("/bills/7");
  const supplier = await screen.findByLabelText("Supplier");
  await userEvent.clear(supplier);
  await userEvent.type(supplier, "First{Enter} Second");
  finish();
  await screen.findByRole("heading", { level: 1, name: "First" });
  expect(supplier).toHaveValue("First Second");
});

test("after removing an item, a refused value does not move to another item", async () => {
  const two = aBill();
  const [item] = two.data.lines;
  two.data.lines = [item!, { ...item!, description: "Second" }];
  withImage({
    "GET /bills/7": { body: two },
    "PATCH /bills/7": { status: 422, body: { detail: { field: "lines.0.rate", message: "Type a number" } } },
    "DELETE /bills/7/lines/0": { body: aBill({}, { lines: [{ ...item!, description: "Second" }] }) },
  });
  open("/bills/7");
  const first = await screen.findByRole("group", { name: "Item 1" });
  await userEvent.type(within(first).getByLabelText("Rate"), "x{Enter}");
  await screen.findByText("Type a number");
  await userEvent.click(screen.getByRole("button", { name: "Remove item 1" }));
  await waitFor(() => expect(screen.queryByRole("group", { name: "Item 2" })).not.toBeInTheDocument());
  expect(within(screen.getByRole("group", { name: "Item 1" })).getByLabelText("Rate")).toHaveValue("84");
});

test("a good GST number says what the check does not prove", async () => {
  withImage({ "GET /bills/7": { body: aBill() } });
  open("/bills/7");
  expect(await screen.findByText("The number is well formed. This does not prove it is registered.")).toBeInTheDocument();
});

test("a problem in an item is shown in that item", async () => {
  withImage({ "GET /bills/7": { body: aBill({ problems: [{ field: "lines.0.tax_rate", level: "warning", message: "12% is not a GST rate on 17-12-2026" }] }) } });
  open("/bills/7");
  const item = await screen.findByRole("group", { name: "Item 1" });
  expect(within(item).getByLabelText("GST %")).toHaveAccessibleDescription("12% is not a GST rate on 17-12-2026");
});

test("an unread bill offers another try or typing", async () => {
  const calls = withImage({
    "GET /bills/7": { body: aBill({ status: "unreadable", sample: null }) },
    "POST /bills/7/lines": { body: aBill({ sample: null }, { supplier_name: null }) },
  });
  open("/bills/7");
  expect(await screen.findByRole("button", { name: "Try again" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Type it in" }));
  expect(await screen.findByLabelText("Supplier")).toHaveValue("");
  expect(calls.some((c) => c.path === "/bills/7/lines")).toBe(true);
});

test("a bill that is gone points back to the list", async () => {
  withImage({ "GET /bills/7": { status: 404, body: { detail: "Bill not found" } } });
  open("/bills/7");
  expect(await screen.findByText("This bill is not in your copy of the demo")).toBeInTheDocument();
});

test("the PDF report is saved under the bill number", async () => {
  const names: string[] = [];
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    names.push(this.download);
  });
  const calls = withImage({ "GET /bills/7": { body: aBill({}, { bill_number: "ST/26-27/118" }) }, "GET /bills/7/report.pdf": {} });
  open("/bills/7");
  await userEvent.click(await screen.findByRole("button", { name: "Download PDF" }));
  await waitFor(() => expect(names).toEqual(["bill-report-ST-26-27-118.pdf"]));
  expect(calls.some((c) => c.path === "/bills/7/report.pdf")).toBe(true);
  click.mockRestore();
});

test("no PDF report while a correction is not saved", async () => {
  const calls = withImage({
    "GET /bills/7": { body: aBill() },
    "PATCH /bills/7": { status: 422, body: { detail: { field: "total", message: "Type a number, for example 1,250.50" } } },
  });
  open("/bills/7");
  await edit("abc");
  await userEvent.click(screen.getByRole("button", { name: "Download PDF" }));
  expect(await screen.findByText(/Your change to the total is not saved/)).toBeInTheDocument();
  expect(calls.some((c) => c.path.endsWith("/report.pdf"))).toBe(false);
});

test("the items link goes to the message about missing items", async () => {
  withImage({ "GET /bills/7": { body: aBill({ problems: [{ field: "lines", level: "error", message: "No items could be read" }] }, { lines: [] }) } });
  open("/bills/7");
  await userEvent.click(await screen.findByRole("button", { name: "items" }));
  expect(screen.getByText("No items could be read")).toHaveFocus();
});

test("a correction after the copy has ended says that the copy is over", async () => {
  localStorage.setItem("workspace", "old");
  withImage({
    "GET /bills/7": (c) => (c.token === "old" ? { body: aBill() } : { status: 404, body: { detail: "Bill not found" } }),
    "PATCH /bills/7": (c) => (c.token === "old" ? { status: 401, body: { detail: "expired" } } : { status: 404, body: { detail: "Bill not found" } }),
  });
  open("/bills/7");
  await edit("4,956{Enter}");
  expect(await screen.findByText(/that copy has ended/)).toBeInTheDocument();
  expect(screen.queryByText("Bill not found")).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "See all bills" })).toBeInTheDocument();
});

test("a file that turns out not to be a bill is explained", async () => {
  let gone = false;
  withImage({
    "GET /bills/7": () => (gone ? { status: 404, body: { detail: "Bill not found" } } : { body: aBill({ status: "unreadable", sample: null }) }),
    "POST /bills/7/retry": () => {
      gone = true;
      return { status: 422, body: { detail: "This does not look like a bill, so it was not saved." } };
    },
  });
  open("/bills/7");
  await userEvent.click(await screen.findByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("heading", { name: "This does not look like a bill" })).toBeInTheDocument();
  expect(screen.queryByText(/not in your copy/)).not.toBeInTheDocument();
});

test("each change says which version it was made on", async () => {
  const urls: string[] = [];
  withImage({ "GET /bills/7": { body: aBill() }, "PATCH /bills/7": { body: aBill({ version: "v2" }, { total: "1.00" }) }, "POST /bills/7/approve": { body: aBill({ status: "approved" }) } });
  const fake = globalThis.fetch;
  vi.stubGlobal("fetch", (url: string, init: RequestInit) => {
    if (init.method !== "GET") urls.push(url.split("/api")[1]!);
    return fake(url, init);
  });
  open("/bills/7");
  await edit("1{Enter}");
  await userEvent.click(screen.getByRole("button", { name: "Approve" }));
  await screen.findByText("Approved");
  expect(urls.filter((u) => u !== "/workspaces")).toEqual(["/bills/7?version=v1", "/bills/7/approve?version=v2"]);
});

test("an old tab says so and shows the latest bill", async () => {
  const words = "This bill was changed in another tab, so this was not saved.";
  let changed = false;
  withImage({
    "GET /bills/7": () => ({ body: changed ? aBill({ version: "v2" }, { supplier_name: "Changed elsewhere", lines: [] }) : aBill() }),
    "PATCH /bills/7": () => {
      changed = true;
      return { status: 409, body: { detail: words } };
    },
  });
  open("/bills/7");
  const item = await screen.findByRole("group", { name: "Item 1" });
  await userEvent.type(within(item).getByLabelText("Rate"), "9{Enter}");
  expect(await screen.findByRole("heading", { level: 1, name: "Changed elsewhere" })).toBeInTheDocument();
  expect(screen.queryByRole("group", { name: "Item 1" })).not.toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent(words); // the field is gone, the message is not
});

describe("leaving a bill", () => {
  const refused = { status: 422, body: { detail: { field: "round_off", message: "Type a number" } } };

  async function typeRoundOff(value: string) {
    await userEvent.type(await screen.findByLabelText("Round off"), value);
    await userEvent.click(screen.getByRole("link", { name: "All bills" }));
  }

  test("a refused value is not lost without asking", async () => {
    const ask = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    withImage({ "GET /bills/7": { body: aBill() }, "PATCH /bills/7": refused });
    const router = open("/bills/7");
    await typeRoundOff("12x");
    await waitFor(() => expect(ask).toHaveBeenCalledWith("Your change to the round off is not saved. Leave this bill and lose it?"));
    expect(router.state.location.pathname).toBe("/bills/7");
    expect(screen.getByLabelText("Round off")).toHaveValue("12x");
    await userEvent.click(screen.getByRole("link", { name: "All bills" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/bills"));
    ask.mockRestore();
  });

  test("a good value is saved first and nothing is asked", async () => {
    const ask = vi.spyOn(window, "confirm");
    const calls = withImage({ "GET /bills/7": { body: aBill() }, "PATCH /bills/7": { body: aBill({}, { round_off: "0.40" }) } });
    const router = open("/bills/7");
    await typeRoundOff("0.40");
    await waitFor(() => expect(router.state.location.pathname).toBe("/bills"));
    expect(calls.some((c) => c.method === "PATCH")).toBe(true);
    expect(ask).not.toHaveBeenCalled();
    ask.mockRestore();
  });
});
