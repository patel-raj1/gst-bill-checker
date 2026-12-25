import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useBlocker, useParams } from "react-router";

import { api, ApiError } from "../api";
import { ApproveBar } from "../components/ApproveBar";
import { BillImage } from "../components/BillImage";
import { FieldRow, type Save, type Unsaved } from "../components/FieldRow";
import { LinesTable } from "../components/LinesTable";
import { LoadError, Waiting } from "../components/Waiting";
import { download } from "../download";
import { amount } from "../format";
import type { Bill, BillRow } from "../types";
import { NotFound } from "./NotFound";

export function Review() {
  const { id = "" } = useParams();
  const bill = useQuery({ queryKey: ["bill", id], queryFn: () => api.get<Bill>(`/bills/${id}`) });

  const [notABill, setNotABill] = useState("");

  if (notABill === id) return <NotFound title="This does not look like a bill" text="The AI found no bill in this file, so the file was removed. You can add another picture or PDF, or go on with your other bills." />;
  if (bill.isPending) return <Page><Waiting what="Getting the bill" /></Page>;
  if (bill.error instanceof ApiError && [404, 422].includes(bill.error.status)) {
    return <NotFound title="This bill is not in your copy of the demo" text="A private copy lasts 24 hours. If you were working on this bill, that copy has ended and your changes in it are gone. A new copy with fresh sample bills is ready." />;
  }
  if (bill.isError) return <Page><LoadError error={bill.error} retry={() => void bill.refetch()} /></Page>;
  return <Page><Desk key={id} id={id} bill={bill.data} removed={() => setNotABill(id)} /></Page>;
}

function Page({ children }: { children: React.ReactNode }) {
  return <div className="mx-auto max-w-[84rem] px-4 pt-6 sm:px-8">{children}</div>;
}

function Desk({ id, bill, removed }: { id: string; bill: Bill; removed: () => void }) {
  const client = useQueryClient();
  const all = useQuery({ queryKey: ["bills"], queryFn: () => api.get<BillRow[]>("/bills") });

  const reload = () => client.invalidateQueries({ queryKey: ["bill", id] });
  /** 404: the 24 hours are most likely over. 409: the bill was changed in another tab. Loading it again shows what is true now. */
  const checkGone = (e: Error) => {
    if (e instanceof ApiError && [404, 409].includes(e.status)) void reload();
  };
  const send = {
    mutationFn: (request: () => Promise<Bill>) => request(),
    scope: { id: `bill-${id}` }, // requests go one after the other, so an old answer never wins
    onSuccess: (fresh: Bill) => {
      client.setQueryData(["bill", id], fresh);
      void client.invalidateQueries({ queryKey: ["bills"] });
      void client.invalidateQueries({ queryKey: ["bill"], predicate: (q) => q.queryKey[1] !== id });
    },
    onError: checkGone,
  };
  const change = useMutation(send);
  const items = useMutation(send);
  const decide = useMutation({
    ...send,
    onError: (e) => {
      if (bill.status === "unreadable" && e instanceof ApiError && e.status === 422) {
        removed(); // the server deletes a file that is not a bill
        void client.invalidateQueries({ queryKey: ["bills"] });
      } else void reload();
    },
  });

  const report = useMutation({
    mutationFn: async () => {
      const latest = await ready(); // the report shows what is saved, so wait for corrections first
      if (latest) download(await api.file(`${url}/report.pdf`), `bill-report-${fileName(latest.data.bill_number ?? id)}.pdf`);
    },
    onError: checkGone,
  });

  const url = `/bills/${id}`;
  /** Says which version this tab shows, so that an old tab cannot change the wrong item. Called when the request is sent, not when it is queued. */
  const at = (path = "") => `${url}${path}?version=${client.getQueryData<Bill>(["bill", id])?.version ?? bill.version}`;
  const busy = items.isPending || decide.isPending;
  const saving = useRef(new Set<Promise<unknown>>());
  const notSaved = useRef(new Set<string>());
  const [blocked, setBlocked] = useState("");

  const save: Save = (path, value) => {
    const sent = change.mutateAsync(() => api.patch<Bill>(at(), { changes: { [path]: value } }));
    saving.current.add(sent);
    return sent.finally(() => saving.current.delete(sent));
  };
  const unsaved: Unsaved = useCallback((path, yes) => {
    if (yes) notSaved.current.add(path);
    else notSaved.current.delete(path);
    setBlocked("");
  }, []);

  /** Waits for corrections on their way. Null when one of them was not saved: what is approved must be what is shown. */
  async function ready(): Promise<Bill | null> {
    while (saving.current.size > 0) await Promise.allSettled([...saving.current]);
    await new Promise((done) => setTimeout(done)); // lets each field note that it was saved
    const [first] = notSaved.current;
    setBlocked(first ? `Your change to the ${name(first)} is not saved. Correct it, or press Escape in the field to undo it.` : "");
    return first ? null : (client.getQueryData<Bill>(["bill", id]) ?? bill);
  }
  // Leaving the page would throw away a value that was refused. A value still on its way is given a moment to be saved first.
  const leaving = useBlocker(useCallback(() => notSaved.current.size > 0, []));
  useEffect(() => {
    if (leaving.state !== "blocked") return;
    let stay = false;
    void Promise.race([Promise.allSettled([...saving.current]), new Promise((done) => setTimeout(done, 3000))])
      .then(() => new Promise((done) => setTimeout(done))) // lets each field note that it was saved
      .then(() => {
        if (stay) return;
        const [first] = notSaved.current;
        if (!first || saving.current.size > 0 || window.confirm(`Your change to the ${name(first)} is not saved. Leave this bill and lose it?`)) leaving.proceed();
        else leaving.reset();
      });
    return () => {
      stay = true;
    };
  }, [leaving]);
  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      if (notSaved.current.size > 0) e.preventDefault(); // the browser asks in its own words
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, []);

  /** Also shown at the bottom, because the field it belongs to may be gone from the latest version. */
  const outdated = change.error instanceof ApiError && change.error.status === 409 ? change.error : null;
  const next = all.data?.find((b) => b.id !== bill.id && b.status === "needs_review")?.id ?? null;

  return (
    <div className="grid items-start gap-8 wide-up:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <div className="wide-up:sticky wide-up:top-4 wide-up:pb-6">
        <BillImage bill={bill} />
      </div>
      {bill.status === "unreadable" ? (
        <Unread busy={busy} retrying={decide.isPending} error={decide.error?.message ?? items.error?.message} retry={() => decide.mutate(() => api.post<Bill>(`${url}/retry`))} type={() => items.mutate(() => api.post<Bill>(at("/lines")))} />
      ) : (
        <div className="grid min-w-0 gap-7">
          <div>
            <Heading bill={bill} />
            <button type="button" className="btn mt-4" disabled={busy || report.isPending} onClick={() => report.mutate()}>
              <Download aria-hidden size={18} />
              Download PDF
            </button>
            {report.error && (
              <p role="alert" className="mt-3 font-semibold text-pencil">
                {report.error.message}
              </p>
            )}
          </div>
          <Fields bill={bill} save={save} unsaved={unsaved} />
          <LinesTable bill={bill} save={save} unsaved={unsaved} locked={bill.status !== "needs_review"} busy={busy} add={() => items.mutate(() => api.post<Bill>(at("/lines")))} remove={(i) => items.mutate(() => api.remove<Bill>(at(`/lines/${i}`)))} />
          <Totals bill={bill} save={save} unsaved={unsaved} />
          <ApproveBar bill={bill} busy={busy} next={next} error={blocked || (decide.error ?? items.error ?? outdated)?.message} ready={ready} approve={(reason) => decide.mutate(() => api.post<Bill>(at("/approve"), { reason }))} reject={() => decide.mutate(() => api.post<Bill>(at("/reject")))} />
        </div>
      )}
    </div>
  );
}

function Heading({ bill }: { bill: Bill }) {
  const { problems } = bill;
  return (
    <div>
      <h1 className="text-4xl leading-tight font-bold break-words text-carbon narrow">{bill.data.supplier_name ?? "Supplier not read"}</h1>
      <div role="status" className="mt-2">
        {problems.length === 0 ? (
          <p className="font-semibold text-good">No problems found. Compare it with the picture, then decide.</p>
        ) : (
          <p>
            {problems.length === 1 ? "1 thing to look at: " : `${problems.length} things to look at: `}
            {problems.map((p, i) => (
              <span key={p.field + p.message}>
                {i > 0 && ", "}
                <button type="button" className="font-semibold text-carbon underline underline-offset-4" onClick={() => document.querySelector<HTMLElement>(`[data-path="${p.field}"]`)?.focus()}>
                  {name(p.field)}
                </button>
              </span>
            ))}
          </p>
        )}
      </div>
    </div>
  );
}

/** "ST/26-27/118" -> "ST-26-27-118", because a file name cannot hold a slash. */
const fileName = (text: string) => text.replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "") || "bill";

const NAMES: Record<string, string> = {
  supplier_name: "supplier", supplier_gstin: "supplier's GST number", buyer_gstin: "buyer's GST number", place_of_supply: "customer's state",
  bill_number: "bill number", bill_date: "bill date", lines: "items", taxable: "taxable amount", cgst: "CGST", sgst: "SGST", igst: "IGST", round_off: "round off", total: "total",
  description: "name", hsn: "HSN", quantity: "quantity", rate: "rate", discount: "discount", tax_rate: "GST %",
};

function name(field: string): string {
  const [first = "", index, part = ""] = field.split(".");
  if (index === undefined) return NAMES[first] ?? first;
  return `item ${Number(index) + 1} ${part === "taxable" ? "amount" : (NAMES[part] ?? part)}`;
}

function Fields({ bill, save, unsaved }: { bill: Bill; save: Save; unsaved: Unsaved }) {
  const { data: d, problems } = bill;
  const shared = { problems, save, unsaved, locked: bill.status !== "needs_review" };
  return (
    <div className="grid items-start gap-4 sm:grid-cols-2">
      <FieldRow {...shared} label="Supplier" path="supplier_name" shown={d.supplier_name ?? ""} />
      <FieldRow {...shared} label="Supplier's GST number" path="supplier_gstin" shown={d.supplier_gstin ?? ""} checked="The number is well formed. This does not prove it is registered." />
      <FieldRow {...shared} label="Bill number" path="bill_number" shown={d.bill_number ?? ""} checked="" />
      <FieldRow {...shared} type="date" label="Bill date" path="bill_date" shown={d.bill_date ?? ""} />
      <FieldRow {...shared} label="Buyer's GST number" path="buyer_gstin" shown={d.buyer_gstin ?? ""} checked="" />
      <FieldRow {...shared} label="Customer's state code" path="place_of_supply" shown={d.place_of_supply ?? ""} hint="Two digits, for example 24 for Gujarat" />
    </div>
  );
}

function Totals({ bill, save, unsaved }: { bill: Bill; save: Save; unsaved: Unsaved }) {
  const { data: d, problems } = bill;
  const shared = { problems, save, unsaved, locked: bill.status !== "needs_review", numeric: true };
  return (
    <section aria-labelledby="totals-title">
      <h2 id="totals-title" className="mb-2 text-2xl font-bold narrow">
        Tax and total
      </h2>
      <div className="grid grid-cols-2 items-start gap-4 sm:grid-cols-3">
        <FieldRow {...shared} label="Taxable amount" path="taxable" shown={amount(d.taxable)} checked="" />
        <FieldRow {...shared} label="CGST" path="cgst" shown={amount(d.cgst)} checked="" />
        <FieldRow {...shared} label="SGST" path="sgst" shown={amount(d.sgst)} checked="" />
        <FieldRow {...shared} label="IGST" path="igst" shown={amount(d.igst)} checked="" />
        <FieldRow {...shared} label="Round off" path="round_off" shown={amount(d.round_off)} />
        <FieldRow {...shared} label="Total" path="total" shown={amount(d.total)} checked="" />
      </div>
    </section>
  );
}

function Unread({ busy, retrying, error, retry, type }: { busy: boolean; retrying: boolean; error?: string; retry: () => void; type: () => void }) {
  return (
    <div className="bg-yellow-copy p-6 sm:p-8">
      <h1 className="text-3xl font-bold narrow">This bill could not be read</h1>
      <p className="mt-2 max-w-[56ch]">The free AI service may be busy, or the picture may be unclear. Your bill is saved, so you can try once more or type the details yourself.</p>
      <div className="mt-5 flex flex-wrap gap-3">
        <button className="btn btn-main" disabled={busy} onClick={retry}>
          Try again
        </button>
        <button className="btn" disabled={busy} onClick={type}>
          Type it in
        </button>
      </div>
      <div role="status" className="mt-3">
        {retrying && "Reading the bill. This can take up to a minute."}
      </div>
      {error && (
        <p role="alert" className="mt-3 font-semibold text-pencil">
          {error}
        </p>
      )}
    </div>
  );
}
