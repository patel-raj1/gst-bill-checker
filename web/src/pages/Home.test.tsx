import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { fakeApi, open } from "../test/helpers";

test("home says what it does and offers samples and upload, before the server answers", () => {
  fakeApi({ "GET /limits": new Promise<never>(() => {}) });
  open("/");
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Check a purchase bill before you pay it");
  expect(screen.getByRole("link", { name: "Try the sample bills" })).toHaveAttribute("href", "/bills");
  expect(screen.getByLabelText("Choose a bill")).toBeEnabled();
});

test("the sample button opens the list", async () => {
  fakeApi({ "GET /limits": { body: { left_for_you: 3, left_today: 20 } }, "GET /bills": { body: [] } });
  const router = open("/");
  await userEvent.click(screen.getByRole("link", { name: "Try the sample bills" }));
  expect(router.state.location.pathname).toBe("/bills");
});
