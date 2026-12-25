import { Check, CircleX, TriangleAlert } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

import type { Problem } from "../types";

export type Save = (path: string, value: string) => Promise<unknown>;
/** Tells the page whether this field holds something that is not saved. */
export type Unsaved = (path: string, unsaved: boolean) => void;

type Props = {
  label: string;
  path: string;
  shown: string;
  problems: Problem[];
  save: Save;
  unsaved: Unsaved;
  locked: boolean;
  checked?: string; // words shown when this field was checked and is fine
  hint?: string;
  type?: "text" | "date";
  numeric?: boolean;
};

export function FieldRow({ label, path, shown, problems, save, unsaved, locked, checked, hint, type = "text", numeric }: Props) {
  const id = useId();
  const [draft, setDraft] = useState<string | null>(null); // null means: nothing typed that is not saved
  const [refused, setRefused] = useState("");
  const typed = useRef<string | null>(null); // the same as draft, but never a render behind
  const sending = useRef<string | null>(null);
  useEffect(() => () => unsaved(path, false), [path, unsaved]);

  function change(next: string | null) {
    typed.current = next === shown ? null : next;
    setDraft(typed.current);
    unsaved(path, typed.current !== null);
  }

  async function commit() {
    const value = typed.current;
    if (value === null || value === sending.current) return;
    sending.current = value;
    setRefused("");
    try {
      await save(path, value);
      if (typed.current === value) change(null); // if more was typed meanwhile, keep it
    } catch (e) {
      setRefused((e as Error).message);
    } finally {
      if (sending.current === value) sending.current = null;
    }
  }

  const mine = problems.filter((p) => p.field === path);
  const notes: { level: Problem["level"]; message: string }[] = refused ? [{ level: "error", message: refused }] : mine;
  const bad = notes.some((n) => n.level === "error");
  const good = notes.length === 0 && checked !== undefined && shown !== "";
  const description = notes.length ? `${id}-notes` : good && checked ? `${id}-good` : hint ? `${id}-hint` : undefined;

  return (
    <div className="min-w-0">
      <label htmlFor={id} className={`block text-soft ${numeric ? "text-right" : ""}`}>
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          data-path={path}
          type={type}
          value={draft ?? shown}
          readOnly={locked}
          placeholder={locked ? "none" : undefined}
          autoComplete="off"
          spellCheck={false}
          inputMode={numeric ? "decimal" : undefined}
          aria-invalid={bad || undefined}
          aria-describedby={description}
          onChange={(e) => change(e.target.value)}
          onBlur={() => void commit()}
          onKeyDown={(e) => {
            if (e.key === "Enter") void commit();
            if (e.key === "Escape") {
              change(null);
              setRefused("");
            }
          }}
          className={`h-11 w-full rounded border-[1.5px] px-3 font-medium read-only:border-transparent read-only:bg-transparent read-only:px-0 ${numeric ? "text-right" : ""} ${good && !locked ? (numeric ? "pl-9" : "pr-9") : ""} ${bad ? "border-pencil bg-white" : notes.length ? "border-caution bg-yellow-copy" : "border-rule bg-white"}`}
        />
        {good && !locked && <Check aria-hidden size={18} className={`absolute top-3 text-good ${numeric ? "left-3" : type === "date" ? "hidden" : "right-3"}`} />}
      </div>
      {notes.length > 0 && (
        <div id={`${id}-notes`} className="mt-1 space-y-1">
          {notes.map((n) => (
            <p key={n.message} className={`flex gap-1.5 leading-snug font-semibold ${n.level === "error" ? "text-pencil" : "text-caution"}`}>
              {n.level === "error" ? <CircleX aria-hidden size={18} className="mt-0.5 shrink-0" /> : <TriangleAlert aria-hidden size={18} className="mt-0.5 shrink-0" />}
              <span>{n.message}</span>
            </p>
          ))}
        </div>
      )}
      {good && checked && (
        <p id={`${id}-good`} className="mt-1 leading-snug text-good">
          {checked}
        </p>
      )}
      {!notes.length && !(good && checked) && hint && (
        <p id={`${id}-hint`} className="mt-1 leading-snug text-soft">
          {hint}
        </p>
      )}
    </div>
  );
}
