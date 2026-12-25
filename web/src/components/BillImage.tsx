import { useQuery } from "@tanstack/react-query";
import { ZoomIn, ZoomOut } from "lucide-react";
import { useEffect, useState } from "react";

import { api } from "../api";
import type { Bill } from "../types";

export function BillImage({ bill }: { bill: Bill }) {
  const [large, setLarge] = useState(false);
  const [url, setUrl] = useState("");
  const file = useQuery({ queryKey: ["image", bill.id], queryFn: () => api.file(`/bills/${bill.id}/image`), staleTime: Infinity });

  useEffect(() => {
    if (!file.data) return;
    const next = URL.createObjectURL(file.data);
    setUrl(next);
    return () => URL.revokeObjectURL(next);
  }, [file.data]);

  if (file.isError) return <p role="alert">The picture of this bill could not be loaded.</p>;
  if (!url) return <div className="aspect-[4/5] w-full bg-white/60" />;
  if (bill.image_type === "application/pdf") {
    return (
      <div>
        <iframe src={url} title="Your bill" className="h-[70dvh] w-full bg-white max-wide:h-[45dvh]" />
        <a href={url} target="_blank" rel="noreferrer" className="mt-2 inline-block font-semibold text-carbon underline underline-offset-4">
          Open the PDF in a new tab
        </a>
      </div>
    );
  }
  return (
    <div className="relative">
      <div tabIndex={0} role="region" aria-label="Picture of the bill" className="max-h-[calc(100dvh-7rem)] overflow-auto bg-white max-wide:max-h-[60dvh]">
        <img src={url} alt="The bill as it was uploaded" className={large ? "w-[180%] max-w-none" : "w-full"} />
      </div>
      <button type="button" onClick={() => setLarge(!large)} className="btn absolute right-3 bottom-3">
        {large ? <ZoomOut aria-hidden size={18} /> : <ZoomIn aria-hidden size={18} />}
        {large ? "Smaller" : "Larger"}
      </button>
    </div>
  );
}
