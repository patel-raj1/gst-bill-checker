import { QueryClient } from "@tanstack/react-query";
import { Link, Outlet, type RouteObject, ScrollRestoration } from "react-router";

import { ApiError } from "./api";
import { Bills } from "./pages/Bills";
import { Home } from "./pages/Home";
import { NotFound } from "./pages/NotFound";
import { Review } from "./pages/Review";

export function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      // Our own server's answers are final. Only a lost connection is worth another try by itself.
      queries: { staleTime: 10_000, retry: (count, e) => e instanceof ApiError && e.status === 0 && count < 1 },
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
