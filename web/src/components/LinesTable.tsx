import { Plus, Trash2 } from "lucide-react";

import { amount, plainNumber } from "../format";
import type { Bill } from "../types";
import { FieldRow, type Save, type Unsaved } from "./FieldRow";

type Props = { bill: Bill; save: Save; unsaved: Unsaved; locked: boolean; busy: boolean; add: () => void; remove: (index: number) => void };

export function LinesTable({ bill, save, unsaved, locked, busy, add, remove }: Props) {
  const shared = { problems: bill.problems, save, unsaved, locked };
  const missing = bill.problems.find((p) => p.field === "lines");
  return (
    <section aria-labelledby="items-title">
      <h2 id="items-title" className="text-2xl font-bold narrow">
        Items
      </h2>
      {missing && (
        <p data-path="lines" tabIndex={-1} /* so the link in the problem list can bring you here */ className="mt-1 font-semibold text-pencil">
          {missing.message}
        </p>
      )}
      <div className="mt-2 divide-y divide-rule border-y border-rule">
        {bill.data.lines.map((line, i) => {
          const at = `lines.${i}`;
          return (
            <fieldset key={`${bill.data.lines.length}-${i}`} /* new rows after adding or removing, so nothing typed moves to another item */ className="@container grid gap-3 py-4">
              <legend className="sr-only">Item {i + 1}</legend>
              <div className="grid grid-cols-[1fr_6.5rem_auto] items-start gap-3">
                <FieldRow {...shared} label="Item" path={`${at}.description`} shown={line.description ?? ""} />
                <FieldRow {...shared} label="HSN" path={`${at}.hsn`} shown={line.hsn ?? ""} />
                {!locked && (
                  <button type="button" disabled={busy} aria-label={`Remove item ${i + 1}`} title="Remove item" onClick={() => remove(i)} className="mt-[1.6rem] grid size-11 place-items-center rounded text-soft hover:bg-pink-copy hover:text-pencil">
                    <Trash2 aria-hidden size={18} />
                  </button>
                )}
              </div>
              <div className="grid grid-cols-2 items-start gap-3 @md:grid-cols-[1fr_1.2fr_1fr_0.8fr_1.5fr]">
                <FieldRow {...shared} numeric label="Quantity" path={`${at}.quantity`} shown={plainNumber(line.quantity)} />
                <FieldRow {...shared} numeric label="Rate" path={`${at}.rate`} shown={amount(plainNumber(line.rate))} />
                <FieldRow {...shared} numeric label="Discount" path={`${at}.discount`} shown={amount(line.discount)} />
                <FieldRow {...shared} numeric label="GST %" path={`${at}.tax_rate`} shown={plainNumber(line.tax_rate)} />
                <FieldRow {...shared} numeric label="Amount" path={`${at}.taxable`} shown={amount(line.taxable)} checked="" />
              </div>
            </fieldset>
          );
        })}
      </div>
      {!locked && (
        <button type="button" disabled={busy} onClick={add} className="btn mt-3">
          <Plus aria-hidden size={18} />
          Add an item
        </button>
      )}
    </section>
  );
}
