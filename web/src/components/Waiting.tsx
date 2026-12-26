import { useEffect, useState } from "react";

/** Shown while a page loads. Lost connections are tried again behind it, see makeQueryClient. */
export function Waiting({ what }: { what: string }) {
  const [long, setLong] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setLong(true), 10_000);
    return () => clearTimeout(timer);
  }, []);
  return (
    <div className="grid justify-items-center gap-6 py-20">
      <Scanning className="h-24 w-[4.5rem]" />
      <p role="status" className="text-lg font-medium text-soft">
        {long ? "Still loading" : what}
      </p>
    </div>
  );
}

/** A bill with a line moving over it, as if it is being read. */
export function Scanning({ className }: { className: string }) {
  return (
    <svg viewBox="0 0 72 96" aria-hidden className={className}>
      <path d="M12 12h60v84H12z" className="fill-pink-copy" />
      <path d="M6 6h60v84H6z" className="fill-yellow-copy" />
      <path d="M0 0h60v84H0z" className="fill-white" />
      <path d="M8 12h26M8 26h44M8 36h44M8 46h44M34 62h18M28 72h24" className="stroke-rule" strokeWidth="4" />
      <path d="M0 4h60" className="scan-line stroke-carbon" strokeWidth="4" />
    </svg>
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
