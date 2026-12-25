import { api, ApiError } from "./api";
import { fakeApi } from "./test/helpers";

test("starts one private copy, even when two requests begin together", async () => {
  const calls = fakeApi({ "GET /bills": { body: [] }, "GET /limits": { body: {} } });
  await Promise.all([api.get("/bills"), api.get("/limits")]);
  expect(calls.filter((c) => c.path === "/workspaces")).toHaveLength(1);
  expect(calls.filter((c) => c.path !== "/workspaces").every((c) => c.token === "new-token")).toBe(true);
  expect(localStorage.getItem("workspace")).toBe("new-token");
});

test("an expired copy is replaced and the request is sent again", async () => {
  localStorage.setItem("workspace", "old");
  fakeApi({ "GET /bills": (c) => (c.token === "old" ? { status: 401 } : { body: ["fresh"] }) });
  expect(await api.get("/bills")).toEqual(["fresh"]);
  expect(localStorage.getItem("workspace")).toBe("new-token");
});

test("a refused field carries its name and message", async () => {
  fakeApi({ "PATCH /bills/7": { status: 422, body: { detail: { field: "total", message: "Type a number" } } } });
  const error = await api.patch("/bills/7", {}).catch((e) => e);
  expect(error).toBeInstanceOf(ApiError);
  expect(error).toMatchObject({ status: 422, field: "total", message: "Type a number" });
});

test("no connection gives words a person understands", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  await expect(api.get("/bills")).rejects.toThrow("Could not reach the server");
});
