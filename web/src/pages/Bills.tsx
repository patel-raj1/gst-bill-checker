import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, CircleX, Download, TriangleAlert } from "lucide-react";
import { Link } from "react-router";

import { api, forgetWorkspace } from "../api";
import { LoadError, Waiting } from "../components/Waiting";
import { download } from "../download";
import { amount, day } from "../format";
import type { BillRow } from "../types";

const COPY = { needs_review: "bg-white", approved: "bg-white", rejected: "bg-pink-copy", unreadable: "bg-yellow-copy" };

export function Bills() {
  const client = useQueryClient();
  const bills = useQuery({ queryKey: ["bills"], queryFn: () => api.get<BillRow[]>("/bills") });
  const excel = useMutation({
    mutationFn: () => api.file("/export.xlsx"),
    onSuccess: (file) => download(file, "approved-bills.xlsx"),
  });

  function startAgain() {
    if (!window.confirm("Start again with fresh sample bills? Your corrections, approvals and uploads will be gone.")) return;
    forgetWorkspace();
    client.clear();
    void bills.refetch();
  }

  const rows = bills.data ?? [];
  const open = rows.filter((b) => b.status === "needs_review" || b.status === "unreadable").length;
  const anyApproved = rows.some((b) => b.status === "approved");

  return (
    <div className="mx-auto max-w-[84rem] px-4 py-10 sm:px-8">
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-5">
        <div>
          <h1 className="text-4xl font-bold text-carbon narrow">Purchase bills</h1>
          {bills.data && <p className="mt-1">{open === 0 ? "Every bill is decided." : `${open} of ${rows.length} still to decide.`}</p>}
          {rows.some((b) => b.sample?.startsWith("decided-")) && <p className="mt-1 max-w-[62ch] text-soft">The last four sample bills are already decided. Open one to see a correction or a reason, and to download its PDF report.</p>}
        </div>
        {bills.data && (
          <div className="flex flex-wrap items-center gap-3">
            {!anyApproved && (
              <p id="export-help" className="text-soft">
                Approve a bill to download it.
              </p>
            )}
            <button className="btn" disabled={!anyApproved || excel.isPending} aria-describedby={anyApproved ? undefined : "export-help"} onClick={() => excel.mutate()}>
              <Download aria-hidden size={18} />
              Download Excel
            </button>
            <Link to="/" className="btn">
              Add a bill
            </Link>
          </div>
        )}
      </div>
      {excel.error && (
        <p role="alert" className="mt-4 font-semibold text-pencil">
          {excel.error.message}
        </p>
      )}
      {bills.isPending && <Waiting what="Getting the bills" />}
      {bills.isError && <LoadError error={bills.error} retry={() => void bills.refetch()} />}
      {bills.data && (
        <>
          <table className="mt-7 w-full border-separate border-spacing-y-1.5 text-left max-md:block">
            <thead className="text-soft max-md:sr-only">
              <tr>
                <th className="px-4 font-medium">Supplier</th>
                <th className="px-4 font-medium">Bill number</th>
                <th className="px-4 font-medium">Date</th>
                <th className="px-4 text-right font-medium">Total (Rs)</th>
                <th className="px-4 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="max-md:block">
              {rows.map((b) => (
                <tr key={b.id} className={`relative has-[a:hover]:outline-2 has-[a:hover]:outline-carbon max-md:mb-2 max-md:grid max-md:grid-cols-[1fr_auto] max-md:gap-x-4 max-md:p-4 ${COPY[b.status]}`}>
                  <td className="md:px-4 md:py-3">
                    <Link to={`/bills/${b.id}`} className="font-semibold after:absolute after:inset-0">
                      {b.supplier_name ?? (b.sample ? "Supplier not read" : "Uploaded bill")}
                    </Link>
                  </td>
                  <td className="max-md:order-3 max-md:text-soft md:px-4 md:py-3">{b.bill_number}</td>
                  <td className="whitespace-nowrap max-md:order-4 max-md:text-right max-md:text-soft md:px-4 md:py-3">{day(b.bill_date)}</td>
                  <td className="text-right whitespace-nowrap max-md:order-2 md:px-4 md:py-3">{amount(b.total)}</td>
                  <td className="max-md:order-5 max-md:col-span-2 max-md:mt-1 md:w-48 md:px-4 md:py-3">
                    <State bill={b} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <button className="mt-6 font-semibold text-carbon underline underline-offset-4" onClick={startAgain}>
            Start again with fresh samples
          </button>
        </>
      )}
    </div>
  );
}

function State({ bill }: { bill: BillRow }) {
  const problems = bill.errors + bill.warnings;
  if (bill.status === "approved") return <Mark icon={Check} text="Approved" tone="text-good" />;
  if (bill.status === "rejected") return <Mark icon={CircleX} text="Rejected" tone="text-pencil" />;
  if (bill.status === "unreadable") return <Mark icon={TriangleAlert} text="Could not read" tone="text-caution" />;
  if (problems === 0) return <span>Ready to approve</span>;
  const words = `${problems} ${problems === 1 ? "problem" : "problems"}`;
  return bill.errors ? <Mark icon={CircleX} text={words} tone="text-pencil" /> : <Mark icon={TriangleAlert} text={words} tone="text-caution" />;
}

function Mark({ icon: Icon, text, tone }: { icon: typeof Check; text: string; tone: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-semibold ${tone}`}>
      <Icon aria-hidden size={18} />
      <span>{text}</span>
    </span>
  );
}
