import { QueryClient } from "@tanstack/react-query";
import { Link, Outlet, type RouteObject, ScrollRestoration } from "react-router";

import { ApiError } from "./api";
import { Bills } from "./pages/Bills";
import { Home } from "./pages/Home";
import { NotFound } from "./pages/NotFound";
import { Review } from "./pages/Review";

/** No answer, or an answer from the proxy in front of a server that is still starting. Our own server's answers are final. */
const NOT_REACHED = [0, 502, 503, 504];

export function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 10_000,
        networkMode: "always", // without a connection, say so instead of waiting for one
        retry: (count, e) => navigator.onLine && e instanceof ApiError && NOT_REACHED.includes(e.status) && count < 8,
        retryDelay: (count) => Math.min(1000 * 2 ** count, 10_000), // 8 tries again within about a minute
      },
    },
  });
}

function Frame() {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="bg-carbon text-white">
        <nav aria-label="Main" className="mx-auto flex w-full max-w-[84rem] items-center justify-between gap-4 px-4 py-3 sm:px-8">
          <Link to="/" className="text-xl font-semibold wide">
            GST bill checker
          </Link>
          <Link to="/bills" className="rounded px-2 py-1 underline-offset-4 hover:underline">
            All bills
          </Link>
        </nav>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
      <ScrollRestoration />
    </div>
  );
}

export const routes: RouteObject[] = [
  {
    element: <Frame />,
    children: [
      { path: "/", element: <Home /> },
      { path: "/bills", element: <Bills /> },
      { path: "/bills/:id", element: <Review /> },
      { path: "*", element: <NotFound /> },
    ],
  },
];
