const BASE = (import.meta.env.VITE_API_URL ?? "http://localhost:8020") + "/api";
const KEY = "workspace";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly field?: string,
  ) {
    super(message);
  }
}

let starting: Promise<string> | null = null;

/** The visitor's private copy of the demo. Requests that begin together share one. */
function workspace(): Promise<string> {
  const saved = localStorage.getItem(KEY);
  if (saved) return Promise.resolve(saved);
  starting ??= send("POST", "/workspaces", null)
    .then(async (r) => {
      const { token } = (await r.json()) as { token: string };
      localStorage.setItem(KEY, token);
      return token;
    })
    .finally(() => {
      starting = null;
    });
  return starting;
}

export function forgetWorkspace() {
  localStorage.removeItem(KEY);
}

async function send(method: string, path: string, token: string | null, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {};
  if (token) headers["X-Workspace"] = token;
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(BASE + path, { method, headers, body: isForm ? body : body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "Could not reach the server. Check your connection and try again.");
  }
  if (!response.ok) throw await toError(response);
  return response;
}

async function toError(response: Response): Promise<ApiError> {
  const detail = await response.json().then(
    (b) => b?.detail,
    () => null,
  );
  if (typeof detail === "string") return new ApiError(response.status, detail);
  if (detail?.message) return new ApiError(response.status, detail.message, detail.field);
  return new ApiError(response.status, "Something went wrong on the server. Try again in a moment.");
}

async function request(method: string, path: string, body?: unknown): Promise<Response> {
  const token = await workspace();
  try {
    return await send(method, path, token, body);
  } catch (e) {
    if (!(e instanceof ApiError && e.status === 401)) throw e;
    if (localStorage.getItem(KEY) === token) forgetWorkspace(); // another request may have replaced it already
    return send(method, path, await workspace(), body);
  }
}

const json = <T>(r: Promise<Response>) => r.then((x) => x.json() as Promise<T>);

export const api = {
  get: <T>(path: string) => json<T>(request("GET", path)),
  post: <T>(path: string, body?: unknown) => json<T>(request("POST", path, body)),
  patch: <T>(path: string, body: unknown) => json<T>(request("PATCH", path, body)),
  remove: <T>(path: string) => json<T>(request("DELETE", path)),
  file: (path: string) => request("GET", path).then((r) => r.blob()),
};
