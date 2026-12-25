import { useState } from "react";
import { Link } from "react-router";

import type { Bill } from "../types";

type Props = { bill: Bill; busy: boolean; error?: string; ready: () => Promise<Bill | null>; approve: (reason: string | null) => void; reject: () => void; next: number | null };

const withError = (bill: Bill) => bill.problems.some((p) => p.level === "error");

export function ApproveBar({ bill, busy, error, ready, approve, reject, next }: Props) {
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState("");
  const hasError = withError(bill);
  const decided = bill.status === "approved" || bill.status === "rejected";

  /** Corrections still on their way are saved and checked first. */
  async function tryToApprove(why: string | null) {
    const latest = await ready();
    if (!latest) return;
    if (withError(latest) && !why) setAsking(true);
    else approve(why);
  }

  return (
    <div className="sticky bottom-0 z-10 -mx-4 border-t-2 border-carbon bg-desk px-4 py-4 sm:-mx-1 sm:px-1">
      {decided ? (
        <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
          <p role="status" className={`stamp ${bill.status === "approved" ? "text-good" : "text-pencil"}`}>
            {bill.status === "approved" ? "Approved" : "Rejected"}
          </p>
          {bill.approve_reason && <p className="min-w-0 flex-1 basis-60 break-words">Reason: {bill.approve_reason}</p>}
          <Link to={next ? `/bills/${next}` : "/bills"} className="btn btn-main ml-auto">
            {next ? "Next bill" : "See all bills"}
          </Link>
        </div>
      ) : asking && hasError ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void tryToApprove(reason.trim());
          }}
        >
          <label htmlFor="reason" className="font-semibold">
            Why approve it with a problem still open?
          </label>
          <input id="reason" autoFocus required maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} className="mt-1 h-11 w-full rounded border-[1.5px] border-rule bg-white px-3" />
          <div className="mt-3 flex flex-wrap gap-3">
            <button className="btn btn-main" disabled={busy || !reason.trim()}>
              Approve anyway
            </button>
            <button type="button" className="btn" onClick={() => setAsking(false)}>
              Go back
            </button>
          </div>
        </form>
      ) : (
        <div className="flex flex-wrap gap-3">
          <button className="btn btn-main min-w-36" disabled={busy} onClick={() => void tryToApprove(null)}>
            Approve
          </button>
          <button className="btn" disabled={busy} onClick={reject}>
            Reject
          </button>
        </div>
      )}
      {error && (
        <p role="alert" className="mt-3 font-semibold text-pencil">
          {error}
        </p>
      )}
    </div>
  );
}
