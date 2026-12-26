import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileUp } from "lucide-react";
import { useId, useState } from "react";
import { Link, useNavigate } from "react-router";

import { api } from "../api";
import type { Bill, Limits } from "../types";
import { Scanning } from "./Waiting";

const MAX_BYTES = 5 * 1024 * 1024;

export function UploadBox() {
  const id = useId();
  const go = useNavigate();
  const client = useQueryClient();
  const [refused, setRefused] = useState("");
  const [over, setOver] = useState(false);
  const limits = useQuery({ queryKey: ["limits"], queryFn: () => api.get<Limits>("/limits"), staleTime: 0 });

  const upload = useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return api.post<Bill>("/bills", form);
    },
    onSuccess: (bill) => {
      client.setQueryData(["bill", String(bill.id)], bill);
      void client.invalidateQueries({ queryKey: ["bills"] });
      void go(`/bills/${bill.id}`);
    },
    onError: () => client.invalidateQueries({ queryKey: ["limits"] }),
  });

  const usedUp = limits.data?.left_for_you === 0 ? "You have used your uploads for today." : limits.data?.left_today === 0 ? "The free AI limit for today is used up. Come back tomorrow." : "";
  const off = Boolean(usedUp) || upload.isPending;
  const message = refused || upload.error?.message;

  function choose(file: File | undefined) {
    if (!file || off) return;
    upload.reset();
    if (file.size > MAX_BYTES) return setRefused("This file is larger than 5 MB. Choose a smaller one.");
    setRefused("");
    upload.mutate(file);
  }

  return (
    <section
      aria-labelledby={`${id}-title`}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        choose(e.dataTransfer.files[0]);
      }}
      className={`rounded-lg border-2 border-dashed p-5 sm:p-7 ${over ? "border-carbon bg-white" : "border-rule bg-white/60"}`}
    >
      <h2 id={`${id}-title`} className="text-2xl font-semibold">
        Check a bill of your own
      </h2>
      <p id={`${id}-note`} className="mt-2 max-w-[62ch] font-medium">
        This is a public demo. The bill is sent to Google's free AI service, which may use it to improve its products. Please don't upload private bills.
      </p>
      <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2">
        <label
          htmlFor={id}
          className={`btn has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-carbon ${off ? "cursor-not-allowed border-rule text-soft" : "cursor-pointer"}`}
        >
          <FileUp aria-hidden size={20} />
          {upload.isPending ? "Reading the bill" : "Choose a bill"}
          <input
            id={id}
            type="file"
            aria-label="Choose a bill"
            aria-describedby={`${id}-note ${id}-help`}
            accept="image/jpeg,image/png,application/pdf"
            disabled={off}
            className="sr-only"
            onChange={(e) => {
              choose(e.target.files?.[0]);
              e.target.value = ""; // so the same file can be chosen again
            }}
          />
        </label>
        <p id={`${id}-help`} className="text-soft">
          JPG, PNG or PDF, up to 5 MB and 3 pages.
          {limits.data && !usedUp && ` ${Math.min(limits.data.left_for_you, limits.data.left_today)} uploads left.`}
        </p>
      </div>
      {upload.isPending && (
        <div className="mt-5 flex items-center gap-4">
          <Scanning className="h-16 w-12 shrink-0" />
          <p role="status">The AI is reading your bill. This can take up to a minute, so keep this page open.</p>
        </div>
      )}
      {usedUp && (
        <p className="mt-4">
          {usedUp}{" "}
          <Link to="/bills" className="font-semibold text-carbon underline underline-offset-4">
            Use the sample bills
          </Link>
        </p>
      )}
      {message && (
        <p role="alert" className="mt-4 font-semibold text-pencil">
          {message}
        </p>
      )}
    </section>
  );
}
