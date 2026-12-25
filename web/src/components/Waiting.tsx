import { useEffect, useState } from "react";

/** Shown while a page loads. The free server sleeps when nobody uses it, so a long wait is explained. */
export function Waiting({ what }: { what: string }) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), 3000);
    return () => clearTimeout(timer);
  }, []);
  return (
    <p role="status" className="py-12 text-soft">
      {slow ? "Waking up the free server. This can take up to a minute." : what}
    </p>
  );
}

export function LoadError({ error, retry }: { error: Error; retry: () => void }) {
  return (
    <div role="alert" className="py-12">
      <p className="mb-4">{error.message}</p>
      <button className="btn" onClick={retry}>
        Try again
      </button>
    </div>
  );
}
