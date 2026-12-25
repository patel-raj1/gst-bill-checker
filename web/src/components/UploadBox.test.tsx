import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { aBill, fakeApi, open } from "../test/helpers";

const LIMITS = { "GET /limits": { body: { left_for_you: 3, left_today: 20 } } };
const NOTE = "This is a public demo. The bill is sent to Google's free AI service, which may use it to improve its products. Please don't upload private bills.";
const choose = (file: File) => userEvent.upload(screen.getByLabelText("Choose a bill"), file, { applyAccept: false });

test("the privacy note is visible before choosing a file", () => {
  fakeApi(LIMITS);
  open("/");
  expect(screen.getByText(NOTE)).toBeInTheDocument();
});

test("a chosen bill is sent and then opened", async () => {
  const calls = fakeApi({ ...LIMITS, "POST /bills": { status: 201, body: aBill({ id: 31 }) }, "GET /bills/31": { body: aBill({ id: 31 }) }, "GET /bills/31/image": {}, "GET /bills": { body: [] } });
  const router = open("/");
  await choose(new File(["x"], "bill.jpg", { type: "image/jpeg" }));
  expect(await screen.findByLabelText("Total")).toBeInTheDocument();
  expect(router.state.location.pathname).toBe("/bills/31");
  expect(calls.find((c) => c.method === "POST" && c.path === "/bills")!.body).toBeInstanceOf(FormData);
});

test("a file over 5 MB is refused without sending it", async () => {
  const calls = fakeApi(LIMITS);
  open("/");
  await choose(new File([new Uint8Array(5 * 1024 * 1024 + 1)], "big.jpg", { type: "image/jpeg" }));
  expect(screen.getByRole("alert")).toHaveTextContent("larger than 5 MB");
  expect(calls.some((c) => c.path === "/bills")).toBe(false);
});

test("the server's own words are shown when it refuses", async () => {
  fakeApi({ ...LIMITS, "POST /bills": { status: 400, body: { detail: "This PDF has a password. Please upload it without one." } } });
  open("/");
  await choose(new File(["x"], "bill.pdf", { type: "application/pdf" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("This PDF has a password");
});

test("at the limit the box is off and points to the samples", async () => {
  fakeApi({ "GET /limits": { body: { left_for_you: 0, left_today: 5 } } });
  open("/");
  expect(await screen.findByText(/You have used your uploads/)).toBeInTheDocument();
  expect(screen.getByLabelText("Choose a bill")).toBeDisabled();
});
